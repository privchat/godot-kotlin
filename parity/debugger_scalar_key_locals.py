#!/usr/bin/env python3
"""Read floating point mesh LOD keys through the stock Godot terminal debugger."""

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from debugger_member_watches import ENGINE, EXT, LIB, ROOT

SCRIPT = "scripts/api_store.kt"
LOD_BREAK = "mesh.addSurfaceFromArrays(Mesh.PrimitiveType.TRIANGLES, surface, lods = lods)"
DRIVER = """extends SceneTree

func _initialize() -> void:
    var store = load("res://scripts/api_store.kt").new()
    get_root().add_child(store)
    var mesh := ArrayMesh.new()
    var importer := ImporterMesh.new()
    var ogg := OggPacketSequence.new()
    var authored: bool = store.call(&"api_array_rows", mesh.get_instance_id(), importer.get_instance_id(), ogg.get_instance_id())
    var boundary: bool = store.call(&"api_debug_scalar_key_preview") if store.has_method(&"api_debug_scalar_key_preview") else true
    var preserved := authored and boundary and mesh.get_surface_count() == 1 and importer.get_surface_lod_size(0, 0) == 2.5
    store.free()
    mesh = null
    importer = null
    ogg = null
    print("DEBUG_DECIMAL_KEYS preserved=", preserved)
    quit(0 if preserved else 1)
"""
LOD_WATCHES = (
    ("p typeof(lods)", "27"),
    ("p typeof(lods.keys()[0])", "3"),
    ("p lods.keys()[0]", "2.5"),
    ("p typeof(lods[2.5])", "30"),
    ("p lods[2.5][1]", "1"),
)

BOUNDARY_BREAK = "return mixedKeys.size == 9"
BOUNDARY_WATCHES = (
    ("p mixedKeys.size()", "9"),
    ("p typeof(mixedKeys.keys()[0])", "0"),
    ("p typeof(mixedKeys.keys()[1])", "1"),
    ("p typeof(mixedKeys.keys()[2])", "2"),
    ("p typeof(mixedKeys.keys()[3])", "3"),
    ("p mixedKeys[null]", "6"),
    ("p mixedKeys[false]", "7"),
    ("p mixedKeys[0]", "8"),
    ("p mixedKeys[0.0]", "9"),
    ("p mixedKeys[true]", "10"),
    ("p mixedKeys[1]", "11"),
    ("p mixedKeys[1.0]", "12"),
    ("p mixedKeys[1.5]", "13"),
    ("p mixedKeys[1.0000000000000002]", "14"),
    ("p floatAliases", "<collection unavailable>"),
    ("p zeroAliases", "<collection unavailable>"),
    ("p nanKey", "<collection unavailable>"),
    ("p infiniteKey", "<collection unavailable>"),
)


def verify(workspace: Path, log: Path, baseline: bool) -> None:
    source = (workspace / "test-project" / SCRIPT).read_text().splitlines()
    line, = [index for index, text in enumerate(source, 1) if text.strip() == LOD_BREAK]
    points = [(f"res://{SCRIPT}:{line}", "api_array_rows", LOD_WATCHES)]
    if not baseline:
        boundary, = [index for index, text in enumerate(source, 1) if text.strip().startswith(BOUNDARY_BREAK)]
        points.append((f"res://{SCRIPT}:{boundary}", "api_debug_scalar_key_preview", BOUNDARY_WATCHES))
    with tempfile.TemporaryDirectory(prefix="godot-kotlin-debug-decimal-keys-") as folder:
        project = Path(folder)
        for relative in (EXT, LIB, SCRIPT):
            target = project / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(workspace / "test-project" / relative, target)
        (project / ".godot").mkdir()
        (project / ".godot/extension_list.cfg").write_text(f"res://{EXT}\n")
        (project / "project.godot").write_text('config_version=5\n[rendering]\nrenderer/rendering_method="gl_compatibility"\n')
        (project / "driver.gd").write_text(DRIVER)
        commands = "".join("".join(command + "\n" for command, _ in rows) + "c\n" for _, _, rows in points)
        result = subprocess.run(
            [workspace / ENGINE, "--headless", "--disable-crash-handler", "-d", "-b",
             ",".join(anchor for anchor, _, _ in points), "--path", project, "--log-file", project / "engine.log", "--script", "res://driver.gd"],
            input=commands, capture_output=True, text=True, timeout=45,
        )
    output = result.stdout + result.stderr
    log.write_text(output + f"\n[engine_exit {result.returncode}]\n")
    lock = json.loads((workspace / "tools.lock.json").read_text())
    engine = workspace / ENGINE
    library = workspace / "test-project" / LIB
    log.with_suffix(".sha256").write_text("".join(
        f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {path}\n" for path in (engine, library)
    ))
    observed = output.split("Debugger Break, Reason: 'Breakpoint'")[1:]
    if (result.returncode or "ERROR:" in output or "ObjectDB instances were leaked" in output
            or lock["engine_commit"][:9] not in output or "DEBUG_DECIMAL_KEYS preserved=true" not in output
            or len(observed) != len(points)):
        raise RuntimeError(f"Wrong engine build, stop count or runtime result; see {log}")
    for stop, (anchor, method, watches) in zip(observed, points, strict=True):
        frame = f"*Frame 0 - {anchor} in function '{method}'"
        rows = re.findall(r"^debug> (.*)$", stop, re.M)[:len(watches)]
        if frame not in stop or rows != [value for _, value in watches]:
            raise RuntimeError(f"Wrong author frame or dictionary preview in {frame}: {rows}; see {log}")
    print(f"DEBUG_DECIMAL_KEYS_CONTRACT engine_exit=0 stops={len(observed)} "
          f"watches={sum(len(rows) for _, _, rows in points)} lod_preserved=true")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, default=ROOT)
    parser.add_argument("--log", type=Path, required=True)
    parser.add_argument("--baseline", action="store_true")
    args = parser.parse_args()
    verify(args.workspace.resolve(), args.log, args.baseline)
