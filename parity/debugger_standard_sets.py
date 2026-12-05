#!/usr/bin/env python3
"""Inspect a real Kotlin scene plan's resolved Set under the stock terminal debugger."""
import argparse
import hashlib
import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from debugger_member_watches import ENGINE, EXT, LIB, ROOT

SCRIPT = "scripts/kotlin_path_keyed_sprite_textures.kt"
DRIVER = """extends SceneTree

func _initialize() -> void:
	_probe.call_deferred()

func _apply(count: int) -> bool:
	var scene := Node.new()
	var holder := load("res://scripts/kotlin_path_keyed_sprite_textures.kt").new() as Resource
	var texture := GradientTexture2D.new()
	var targets: Array[Sprite2D] = []
	var mapping: Dictionary[NodePath, Texture2D] = {}
	for i in range(count):
		var target := Sprite2D.new()
		target.name = "Sprite%d" % i
		scene.add_child(target)
		targets.append(target)
		mapping[NodePath(target.name)] = texture
	if count == 2:
		print("DEBUG_SET_IDS ", targets[0].get_instance_id(), " ", targets[1].get_instance_id())
	holder.call("replace_textures", mapping)
	var passed: bool = holder.call("apply_textures", scene)
	for target in targets:
		passed = passed and target.texture == texture
	scene.free()
	return passed

func _probe() -> void:
	var small := _apply(2)
	var large := _apply(65)
	print("DEBUG_SET_RUNTIME small=", small, " large=", large)
	quit(0 if small and large else 1)
"""
GROUPS = (
    (("p typeof(resolved)", "28"), ("p resolved.size()", "2"),
     ("p typeof(resolved[0])", "2"), ("p resolved[0]", "ID0"), ("p resolved[1]", "ID1"),
     ("p resolved.has(resolved[0])", "true")),
    (("p resolved", "<collection exceeds debug limit>"), ("p resolved[0]", ""),
     ("p typeof(resolved)", "")),
)

def verify(workspace: Path, log: Path) -> None:
    source = (workspace / "test-project" / SCRIPT).read_text().splitlines()
    line, = [i for i, text in enumerate(source, 1) if text.strip() == "return true"]
    anchor = f"res://{SCRIPT}:{line}"
    with tempfile.TemporaryDirectory(prefix="godot-kotlin-debug-standard-set-") as folder:
        project = Path(folder)
        for relative in (EXT, LIB, SCRIPT):
            target = project / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(workspace / "test-project" / relative, target)
        (project / ".godot").mkdir()
        (project / ".godot/extension_list.cfg").write_text(f"res://{EXT}\n")
        (project / "project.godot").write_text("config_version=5\n")
        (project / "driver.gd").write_text(DRIVER)
        commands = "".join("".join(command + "\n" for command, _ in watches) + "c\n" for watches in GROUPS)
        result = subprocess.run(
            [workspace / ENGINE, "--headless", "--disable-crash-handler", "-d", "-b", anchor,
             "--path", project, "--log-file", project / "engine.log", "--script", "res://driver.gd"],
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
    ids = re.findall(r"DEBUG_SET_IDS (\d+) (\d+)", output)
    if (result.returncode or "ERROR:" in output or "ObjectDB instances were leaked" in output
            or lock["engine_commit"][:9] not in output or "DEBUG_SET_RUNTIME small=true large=true" not in output
            or len(stops) != 2 or len(ids) != 1 or ids[0][0] == ids[0][1]):
        raise RuntimeError(f"Wrong engine build, stop count or texture application; see {log}")
    dynamic = {"ID0": ids[0][0], "ID1": ids[0][1]}
    frame = f"*Frame 0 - {anchor} in function 'apply_textures'"
    for stop, watches in zip(stops, GROUPS, strict=True):
        actual = re.findall(r"^debug> (.*)$", stop, re.M)[:len(watches)]
        expected = [dynamic.get(answer, answer) for _, answer in watches]
        if frame not in stop or actual != expected:
            raise RuntimeError(f"Wrong Set snapshot in {frame}: {actual}; expected {expected}; see {log}")
    print("DEBUG_STANDARD_SET_CONTRACT engine_exit=0 stops=2 watches=9 texture_application_preserved=true")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, default=ROOT)
    parser.add_argument("--log", type=Path, required=True)
    args = parser.parse_args()
    verify(args.workspace.resolve(), args.log)
