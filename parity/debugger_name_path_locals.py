#!/usr/bin/env python3
"""Check stock terminal watches for native name and path dictionary keys."""

import argparse
import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from debugger_member_watches import ENGINE, EXT, LIB, ROOT

SCRIPT = "scripts/kotlin_native_resource_groups.kt"
DRIVER = """extends SceneTree

func _initialize() -> void:
    var store = load("res://scripts/kotlin_native_resource_groups.kt").new()
    var box := StyleBoxFlat.new()
    var scene := PackedScene.new()
    var initial := {&"Panel": {&"normal": box}}
    store.set(&"skins", initial)
    var detached: bool = store.call(&"test_detached_map")
    var collision_preserved: bool = store.call(&"test_path_collisions", scene)
    var boundary: bool = store.call(&"test_debug_key_preview") if store.has_method(&"test_debug_key_preview") else true
    var kept: bool = detached and collision_preserved and boundary and store.get(&"skins") == initial
    store = null
    box = null
    scene = null
    print("DEBUG_NAME_PATH_LOCALS runtime_preserved=", kept)
    quit(0 if kept else 1)
"""
WATCHES = (
    ("test_detached_map", "skins = groups", (
        ("p typeof(groups)", "27"),
        ("p typeof(groups.keys()[0])", "21"),
        ('p typeof(groups["Button"].keys()[0])', "21"),
        ('p groups["Button"]["normal"].get_class()', "StyleBoxFlat"),
    )),
    ("test_path_collisions", 'scenes = mapOf(NodePath("Rooms") to slot', (
        ("p typeof(slot)", "27"),
        ("p typeof(slot.keys()[0])", "22"),
        ('p slot[NodePath("Slot")].get_class()', "PackedScene"),
    )),
)

BOUNDARIES = (
    "test_debug_key_preview", "return nameAlias.size", (
        ("p nameAlias", "<collection unavailable>"),
        ("p pathAlias", "<collection unavailable>"),
        ("p overBudget", "<collection exceeds debug limit>"),
        ("p distinctCase.size()", "2"),
        ('p distinctCase["Slot"]', "4"),
        ('p distinctCase[StringName("slot")]', "5"),
        ("p distinctType.size()", "2"),
        ('p distinctType["Slot"]', "6"),
        ('p distinctType[NodePath("Slot")]', "7"),
    )
)


def verify(workspace: Path, log: Path, baseline: bool) -> None:
    source = (workspace / "test-project" / SCRIPT).read_text().splitlines()
    points = []
    for method, statement, watches in WATCHES + (() if baseline else (BOUNDARIES,)):
        line, = [index for index, text in enumerate(source, 1) if text.strip().startswith(statement)]
        points.append((f"res://{SCRIPT}:{line}", method, watches))
    with tempfile.TemporaryDirectory(prefix="godot-kotlin-debug-name-path-") as folder:
        project = Path(folder)
        for relative in (EXT, LIB, SCRIPT):
            target = project / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(workspace / "test-project" / relative, target)
        (project / ".godot").mkdir()
        (project / ".godot/extension_list.cfg").write_text(f"res://{EXT}\n")
        (project / "project.godot").write_text("config_version=5\n[debug]\nfile_logging/enable_file_logging=false\n")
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
    observed = output.split("Debugger Break, Reason: 'Breakpoint'")[1:]
    if (result.returncode or "ERROR:" in output or "ObjectDB instances were leaked" in output
            or lock["engine_commit"][:9] not in output or "DEBUG_NAME_PATH_LOCALS runtime_preserved=true" not in output
            or len(observed) != len(points)):
        raise RuntimeError(f"Wrong engine build, stop count or runtime result; see {log}")
    for stop, (anchor, method, watches) in zip(observed, points, strict=True):
        frame = f"*Frame 0 - {anchor} in function '{method}'"
        rows = re.findall(r"^debug> (.*)$", stop, re.M)[:len(watches)]
        if frame not in stop or rows != [value for _, value in watches]:
            raise RuntimeError(f"Wrong author frame or dictionary preview in {frame}: {rows}; see {log}")
    print(f"DEBUG_NAME_PATH_CONTRACT engine_exit=0 stops={len(observed)} "
          f"watches={sum(len(rows) for _, _, rows in points)} name_type=true path_type=true "
          f"alias_refused={str(not baseline).lower()} budget_refused={str(not baseline).lower()} runtime_preserved=true")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, default=ROOT)
    parser.add_argument("--log", type=Path, required=True)
    parser.add_argument("--baseline", action="store_true", help="replay the existing author stops before the boundary fixture was added")
    args = parser.parse_args()
    verify(args.workspace.resolve(), args.log, args.baseline)
