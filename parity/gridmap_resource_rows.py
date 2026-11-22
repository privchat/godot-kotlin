#!/usr/bin/env python3
"""Exercise stock GridMap resource rows and Kotlin leases in official headless Godot."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parents[1]
ADDON = "addons/godot-kotlin"
EXTENSION = "godot_kotlin.gdextension"
LIBRARY = "bin/debug/libgodot_kotlin_binding.dylib"
STORE = "scripts/gridmap_resource_rows_store.kt"
EXPECTED = {
    ("GridMap", "get_meshes"): (3995934104, 0),
    ("GridMap", "get_bake_meshes"): (2915620761, 0),
    ("MeshLibrary", "get_item_shapes"): (663333327, 1),
}
STOCK = "GRIDMAP_STOCK_RESOURCE_ROWS factory_only=true empty=true source=true baked=true collision=true strong_rows_release=true"
KOTLIN = (
    "GRIDMAP_KOTLIN_RESOURCE_ROWS empty=true exact_ids_and_transforms=true retained_after_engine_drop=true "
    "independent_shape_and_mesh_leases=true explicit_bake_release=true owner_cleanup=true"
)
RESULT = "GRIDMAP_RESOURCE_ROWS_RESULT display=headless failures=0"


def digest(path):
    with path.open("rb") as input_file:
        return hashlib.file_digest(input_file, "sha256").hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", type=Path)
    parser.add_argument("--extension-dir", type=Path, default=ROOT / "test-project" / ADDON)
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--stock-only", action="store_true")
    args = parser.parse_args()
    engine = (args.engine or ROOT / "tools/Godot.app/Contents/MacOS/Godot").resolve(strict=True)
    lock = json.loads((ROOT / "tools.lock.json").read_text())
    api = json.loads((ROOT / "godot-api" / lock["godot_release"] / "extension_api.json").read_text())
    actual = {(entry["name"], method["name"]): (method["hash"], len(method.get("arguments", [])))
              for entry in api["classes"] for method in entry.get("methods", [])
              if (entry["name"], method["name"]) in EXPECTED and method.get("return_value") == {"type": "Array"}}
    if actual != EXPECTED:
        raise RuntimeError(f"GridMap resource placement signatures drifted: {actual}")
    evidence = args.evidence.resolve()
    evidence.parent.mkdir(parents=True, exist_ok=True)
    log = evidence.with_suffix(".log")
    with tempfile.TemporaryDirectory(prefix="godot-gridmap-placements-") as directory:
        scratch = Path(directory)
        home = scratch / "home"
        home.mkdir()
        (scratch / "project.godot").write_text(
            'config_version=5\n[application]\nconfig/name="GridMap resource placements"\n'
            '[network]\ntls/certificate_bundle_override="/etc/ssl/cert.pem"\n'
        )
        shutil.copy2(ROOT / "parity/gridmap-resource-rows/probe.gd", scratch / "probe.gd")
        library_sha = None
        if not args.stock_only:
            for relative in (EXTENSION, LIBRARY):
                target = scratch / ADDON / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(args.extension_dir / relative, target)
            library_sha = digest(scratch / ADDON / LIBRARY)
            (scratch / STORE).parent.mkdir()
            shutil.copy2(ROOT / "test-project" / STORE, scratch / STORE)
            (scratch / ".godot").mkdir()
            (scratch / ".godot/extension_list.cfg").write_text(f"res://{ADDON}/{EXTENSION}\n")
        env = dict(os.environ, HOME=str(home), XDG_DATA_HOME=str(home), XDG_CONFIG_HOME=str(home),
                   XDG_CACHE_HOME=str(home))
        command = [str(engine), "--headless", "--disable-crash-handler", "--log-file", str(scratch / "engine.log"),
                   "--path", str(scratch), "--script", "res://probe.gd"]
        result = subprocess.run(command, env=env, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=25)
        output = result.stdout
        log.write_text(output)
    component = f"v{lock['godot_release'].replace('-', '.')}.official.{lock['engine_commit'][:9]}"
    markers = [component, STOCK, RESULT] + ([] if args.stock_only else [KOTLIN])
    if result.returncode != 0 or "ERROR:" in output or not all(marker in output for marker in markers):
        raise RuntimeError(f"GridMap placement proof failed with exit {result.returncode}. See {log}")
    evidence.write_text(json.dumps({
        "exit": result.returncode, "engine_commit": lock["engine_commit"], "engine_sha256": digest(engine),
        "library_sha256": library_sha, "stock_only": args.stock_only, "markers": markers,
        "method_binds": {f"{owner}.{name}": list(shape) for (owner, name), shape in actual.items()},
    }, indent=2) + "\n")
    print(STOCK)
    if not args.stock_only:
        print(KOTLIN)
    print(RESULT)


if __name__ == "__main__":
    main()
