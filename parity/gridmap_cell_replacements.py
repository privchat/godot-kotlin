#!/usr/bin/env python3
"""Verify the optional native GridMap replacement menu and the official fallback."""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

from csharp_reference import LOCK, ROOT, prefixed, run, sha256
from macos_passive import FIXTURES, require_dedicated_desktop, require_passive_observation, PASSIVE

SCRIPT = "kotlin_grid_map_replacement_probe.kt"
PROBE = ROOT / "parity/gridmap-cell-replacements/probe.gd"
LEDGER_KEYS = ("instance_create", "instance_free", "instances_alive", "pending_release",
               "owned_live", "conn_live", "conn_handout_live", "cb_held_live")


def prepare(project):
    addon = project / "addons/gridmap_replacements"
    addon.mkdir(parents=True)
    deployed = ROOT / "test-project"
    subprocess.run(["cp", "-cR", deployed / "addons/godot-kotlin", project / "addons/godot-kotlin"], check=True)
    (project / "scripts").mkdir()
    shutil.copy2(deployed / "scripts" / SCRIPT, project / "scripts")
    (project / "fixture.tscn").write_text('[gd_scene format=3]\n\n[node name="GridMapFixture" type="Node3D"]\n')
    (project / "project.godot").write_text(
        'config_version=5\n[application]\nconfig/name="GridMap replacement probe"\n'
        '[editor_plugins]\nenabled=PackedStringArray("res://addons/gridmap_replacements/plugin.cfg")\n'
    )
    (addon / "plugin.cfg").write_text('[plugin]\nname="GridMap replacement probe"\nscript="probe.gd"\n')
    shutil.copy2(PROBE, addon / "probe.gd")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", type=Path, required=True)
    parser.add_argument("--logs", type=Path, required=True)
    args = parser.parse_args()
    require_dedicated_desktop()
    engine = args.engine.resolve(strict=True)
    logs = args.logs.resolve()
    logs.mkdir(parents=True, exist_ok=True)
    official = ROOT / "tools/Godot.app/Contents/MacOS/Godot"
    release = LOCK["godot_release"].replace("-", ".")
    commit = LOCK["engine_commit"][:9]
    versions = {"official": f"{release}.official.{commit}", "window": f"{release}.kotlin_passive.{commit}"}
    for name, executable in (("official", official), ("window", engine)):
        version = subprocess.check_output([executable, "--headless", "--version"], text=True).strip()
        if version != versions[name]:
            raise SystemExit(f"Expected {versions[name]}, got {version!r}")
    binary = engine.read_bytes()
    if any(token not in binary for token in (PASSIVE.encode(), b"GODOT_KOTLIN_PASSIVE_POINTER", b"add_cell_replacement")):
        raise SystemExit("The engine lacks the passive and GridMap replacement patches")

    results = {}
    with tempfile.TemporaryDirectory(prefix="godot-gridmap-replacement-") as directory:
        scratch = Path(directory)
        watcher = scratch / "watch"
        subprocess.run(["xcrun", "swiftc", "-module-cache-path", scratch / "swift-cache",
                        FIXTURES / "watch.swift", "-o", watcher], check=True)
        home = scratch / "home"
        home.mkdir()
        env = dict(os.environ, HOME=str(home), **{PASSIVE: "1"})
        env.pop("GODOT_KOTLIN_MANUAL_LOADER", None)
        for name in ("official", "window"):
            project = scratch / name
            prepare(project)
            frames = logs / name
            frames.mkdir(exist_ok=True)
            common = ["--editor", "--path", project, "--quit-after", "2400", "--disable-crash-handler", "res://fixture.tscn"]
            if name == "official":
                command = [official, "--headless", *common]
            else:
                command = [watcher, "50", engine, *common, "--rendering-method", "mobile",
                           "--rendering-driver", "metal", "--max-fps", "60", "--audio-driver", "Dummy"]
            trial = dict(env, GODOT_KOTLIN_PASSIVE_POINTER=str(int(name == "window")),
                         GODOT_KOTLIN_GRIDMAP_OFFICIAL=str(int(name == "official")), GODOT_KOTLIN_SHOT_DIR=str(frames))
            code, output, _ = run(command, logs / f"{name}.log", env=trial, timeout=65)
            observed = require_passive_observation(output, name, code) if name != "official" else None
            trace = prefixed(output, "GRIDMAP_REGISTRY_")
            counters = prefixed(output, "[godot-kotlin] script counters: ")
            ledger = dict(re.findall(r"\b(\w+)=(\d+)\b", counters[0])) if len(counters) == 1 else {}
            balanced = (int(ledger.get("instance_create", 0)) > 0
                        and ledger.get("instance_create") == ledger.get("instance_free")
                        and all(ledger.get(key) == "0" for key in LEDGER_KEYS[2:]))
            passed = (code == 0 and balanced and "GRIDMAP_REGISTRY_RESULT failures=0" in trace
                      and not re.search(r"ERROR:|Leaked instance|leaked at exit", output, re.I))
            images = {}
            if name == "official":
                passed = passed and "GRIDMAP_REGISTRY_OFFICIAL api_absent=true calls=0" in trace
            else:
                files = [frames / f"{label}.png" for label in ("replacement-menu", "before", "after", "undo", "redo")]
                images = {path.name: sha256(path) for path in files if path.is_file()}
                passed = bool(passed and len(images) == len(files) and observed and prefixed(output, "Metal ")
                              and "GRIDMAP_REGISTRY_NATIVE offered=true replaced=true undo=true redo=true cleaned=true" in trace
                              and "GRIDMAP_REGISTRY_LIFETIME selection_closed=true last_expired=true" in trace
                              and any(line.startswith("GRIDMAP_REGISTRY_METAL rendered=true") for line in trace))
            results[name] = {"passed": passed, "exit": code, "trace": trace, "images_sha256": images,
                             "kotlin_ledger": {key: ledger.get(key) for key in LEDGER_KEYS},
                             "window_observation": observed[0] if observed else None}
            print(f"{name}: {'passed' if passed else 'failed'} ({code})")
    passed = all(row["passed"] for row in results.values())
    report = {"passed": passed, "versions": versions,
              "binary_sha256": {"window": sha256(engine), "official": sha256(official)}, "runs": results}
    (logs / "result.json").write_text(json.dumps(report, indent=2) + "\n")
    return int(not passed)


if __name__ == "__main__":
    raise SystemExit(main())
