#!/usr/bin/env python3
"""Check the stock Godot terminal debugger's Color keys against the DPITexture API."""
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
DRIVER = """extends SceneTree

func _initialize() -> void:
    var store = load("res://scripts/api_store.kt").new()
    get_root().add_child(store)
    var graph := GraphEdit.new()
    var texture := DPITexture.new()
    graph.call("set_type_names", {"bad": "not an integer"})
    var authored: bool = store.call(&"api_typed_dictionaries", graph.get_instance_id(), texture.get_instance_id())
    var boundaries := true
    if store.has_method(&"api_debug_color_key_preview"):
        boundaries = store.call(&"api_debug_color_key_preview")
    var colors := texture.get_color_map()
    var preserved := authored and boundaries and colors.get_typed_key_builtin() == TYPE_COLOR
    preserved = preserved and colors == {Color.RED: Color.BLUE, Color.WHITE: Color.BLACK}
    preserved = preserved and graph.get_type_names() == {2: "Output", -7: "Input"}
    graph.free()
    store.free()
    texture = null
    print("DEBUG_COLOR_KEYS preserved=", preserved)
    quit(0 if preserved else 1)
"""
BASE = ("api_typed_dictionaries", "texture.colorMap = replacements", (
    ("p typeof(replacements)", "27"),
    ("p typeof(replacements.keys()[0])", "20"),
    ("p replacements[Color(1, 0, 0, 1)].b", "1.0"),
    ("p replacements[Color(1, 1, 1, 1)].r", "0.0"),
    ('p names[2]', 'Output'),
))
BOUNDARIES = ("api_debug_color_key_preview", "return nativeDistinct.size", (
    ("p nativeDistinct.size()", "3"),
    ("p nativeDistinct[Color(0.5, 0.25, 0.75, 1)]", "11"),
    ("p nativeDistinct[Color(0.5, 0.25, 0.75, 0.5)]", "12"),
    ('p nativeDistinct["color"]', '13'),
    ("p roundedAlias", "<collection unavailable>"),
    ("p zeroAlias", "<collection unavailable>"),
    ("p nanKey", "<collection unavailable>"),
    ("p overflowKey", "<collection unavailable>"),
))

def verify(workspace: Path, log: Path, baseline: bool) -> None:
    source = (workspace / "test-project" / SCRIPT).read_text().splitlines()
    points = []
    for method, marker, watches in (BASE,) if baseline else (BASE, BOUNDARIES):
        line, = [i for i, text in enumerate(source, 1) if text.strip().startswith(marker)]
        points.append((f"res://{SCRIPT}:{line}", method, watches))
    with tempfile.TemporaryDirectory(prefix="godot-kotlin-debug-color-keys-") as folder:
        project = Path(folder)
        for relative in (EXT, LIB, SCRIPT):
            target = project / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(workspace / "test-project" / relative, target)
        (project / ".godot").mkdir()
        (project / ".godot/extension_list.cfg").write_text(f"res://{EXT}\n")
        (project / "project.godot").write_text("config_version=5\n")
        (project / "driver.gd").write_text(DRIVER)
        commands = "".join("".join(command + "\n" for command, _ in rows) + "c\n" for _, _, rows in points)
        result = subprocess.run(
            [workspace / ENGINE, "--headless", "--disable-crash-handler", "-d", "-b",
             ",".join(anchor for anchor, _, _ in points), "--path", project,
             "--log-file", project / "engine.log", "--script", "res://driver.gd"],
            input=commands, capture_output=True, text=True, timeout=45,
        )
    output = result.stdout + result.stderr
    log.write_text(output + f"\n[engine_exit {result.returncode}]\n")
    lock = json.loads((workspace / "tools.lock.json").read_text())
    with log.with_suffix(".sha256").open("w") as hashes:
        for path in (workspace / ENGINE, workspace / "test-project" / LIB):
            with path.open("rb") as stream:
                hashes.write(f"{hashlib.file_digest(stream, 'sha256').hexdigest()}  {path}\n")
    stops = output.split("Debugger Break, Reason: 'Breakpoint'")[1:]
    if (result.returncode or "ERROR:" in output or "ObjectDB instances were leaked" in output
            or lock["engine_commit"][:9] not in output or "DEBUG_COLOR_KEYS preserved=true" not in output
            or len(stops) != len(points)):
        raise RuntimeError(f"Wrong engine build, stop count or runtime result; see {log}")
    for stop, (anchor, method, watches) in zip(stops, points, strict=True):
        frame = f"*Frame 0 - {anchor} in function '{method}'"
        rows = re.findall(r"^debug> (.*)$", stop, re.M)[:len(watches)]
        expected = [value for _, value in watches]
        if frame not in stop or rows != expected:
            raise RuntimeError(f"Wrong color key snapshot in {frame}: {rows}; expected {expected}; see {log}")
    count = sum(len(watches) for _, _, watches in points)
    print(f"DEBUG_COLOR_KEYS_CONTRACT engine_exit=0 stops={len(stops)} watches={count} runtime_preserved=true")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, default=ROOT)
    parser.add_argument("--log", type=Path, required=True)
    parser.add_argument("--baseline", action="store_true", help="test the existing API breakpoint before boundary fixture deployment")
    args = parser.parse_args()
    verify(args.workspace.resolve(), args.log, args.baseline)
