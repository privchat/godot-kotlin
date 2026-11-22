#!/usr/bin/env python3
"""Navigate a property whose line moved in a different unsaved CodeEdit tab."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

import editor_tooling as probe


CASES = ("dirty", "saved", "dirty-no-compiler", "saved-no-compiler",
         "clean-no-compiler", "clean-crlf-no-compiler")
DRIVER = r"""
@tool
extends EditorPlugin

const CALLER := "res://scripts/chain_middle.kt"
const TARGET := "res://scripts/debug_store.kt"

func _enter_tree() -> void:
	_run.call_deferred()

func _frames(count: int) -> void:
	for i in count:
		await get_tree().process_frame

func _run() -> void:
	await _frames(24)
	ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", true)
	var case := OS.get_environment("GODOT_KOTLIN_DIRTY_PROPERTY_CASE")
	var interface := get_editor_interface()
	var scripts := interface.get_script_editor()
	interface.edit_script(load(TARGET), 1, 0, false)
	await _frames(12)
	var target := scripts.get_current_editor().get_base_editor() as CodeEdit
	var target_original := target.text
	var original_line := 0
	for line in target_original.split("\n"):
		if "@Export var count:" in line:
			break
		original_line += 1
	var moved := case.begins_with("dirty")
	var compiler := case in ["dirty", "saved"]
	var target_text := "\n".repeat(14) + target_original if moved else target_original
	if moved:
		target.text = target_text
	var expected_line := original_line + (14 if moved else 0)

	interface.edit_script(load(CALLER), 1, 0, false)
	await _frames(12)
	var caller := scripts.get_current_editor().get_base_editor() as CodeEdit
	var caller_original := caller.text
	var caller_text := "package test.project\nclass ChainMiddle : ChainBase() {\n    fun inspect(value: DebugStore): Long {\n        return value.count\n    }\n}\n"
	caller.text = caller_text
	caller.set_caret_line(0, false)
	var dirty := TARGET in scripts.get_unsaved_files()
	caller.symbol_lookup.emit("count", 3, caller.get_line(3).find(".count") + 2)
	var deadline := Time.get_ticks_msec() + (22000 if compiler else 500)
	var arrived := false
	while Time.get_ticks_msec() < deadline:
		await get_tree().process_frame
		var current := scripts.get_current_script()
		if current != null and current.resource_path == TARGET:
			arrived = true
			break
	var actual := target.get_caret_line()
	var target_preserved := target.text == target_text
	var caller_preserved := caller.text == caller_text
	var refused := not arrived and scripts.get_current_script().resource_path == CALLER and caller.get_caret_line() == 0
	var exact := arrived and actual == expected_line and "@Export var count:" in target.get_line(actual)
	var passed := dirty == moved and target_preserved and caller_preserved and DisplayServer.get_name() == "headless"
	passed = passed and (refused if case in ["dirty-no-compiler", "saved-no-compiler"] else exact)
	print("KOTLIN_DIRTY_PROPERTY case=", case, " dirty=", dirty, " arrived=", arrived, " exact=", exact,
		" refused=", refused, " caller_preserved=", caller_preserved, " target_preserved=", target_preserved,
		" line=", actual + 1, " expected=", expected_line + 1, " compiled=", original_line + 1)

	caller.text = caller_original
	if moved:
		target.text = target_original
	await _frames(3)
	caller.tag_saved_version()
	target.tag_saved_version()
	passed = scripts.close_file(CALLER) == OK and passed
	passed = scripts.close_file(TARGET) == OK and passed
	await _frames(3)
	print("KOTLIN_DIRTY_PROPERTY_RESULT failures=", 0 if passed else 1)
	get_tree().quit(0 if passed else 1)
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", action="append", choices=CASES)
    parser.add_argument("--log-dir", type=Path, default=probe.ROOT / "logs/development")
    args = parser.parse_args()
    args.log_dir.mkdir(parents=True, exist_ok=True)
    records = []
    for case in args.case or CASES:
        with tempfile.TemporaryDirectory(prefix="godot-kotlin-dirty-property-") as directory:
            scratch = Path(directory).resolve()
            app = scratch / "Godot.app"
            subprocess.run(["cp", "-cR", probe.ROOT / "tools/Godot.app", app], check=True)
            (scratch / "_sc_").touch()
            project = scratch / "project"
            probe.prepare_analysis_project(project)
            (project / "addons/kotlin-editor-probe/probe.gd").write_text(DRIVER)
            saved = [project / "scripts" / name for name in ("chain_middle.kt", "debug_store.kt")]
            if case.startswith("saved"):
                saved[1].write_bytes(b"\n" * 14 + saved[1].read_bytes())
            if case == "clean-crlf-no-compiler":
                saved[1].write_bytes(saved[1].read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
            hashes = [hashlib.sha256(path.read_bytes()).hexdigest() for path in saved]
            env = {key: value for key, value in os.environ.items() if not key.startswith("GODOT_KOTLIN_COMPLETION_")}
            env["GODOT_KOTLIN_DIRTY_PROPERTY_CASE"] = case
            if case in ("dirty", "saved"):
                env.update(GODOT_KOTLIN_COMPLETION_HOST=str(probe.ROOT / "binding/compiler-tools/editor-completion/host.py"),
                           GODOT_KOTLIN_COMPLETION_BUILD_DIR=str(probe.ROOT / "binding/build"))
            result = subprocess.run([app / "Contents/MacOS/Godot", "--headless", "--editor", "--path", project],
                                    capture_output=True, text=True, env=env, timeout=60)
            output = result.stdout + result.stderr
            restored = hashes == [hashlib.sha256(path.read_bytes()).hexdigest() for path in saved]
        log = args.log_dir / f"editor-dirty-property-{case}.log"
        log.write_text(output + f"\n[exit {result.returncode}]\n")
        markers = [line for line in output.splitlines() if line.startswith("KOTLIN_DIRTY_PROPERTY ")]
        unexpected = any("ERROR:" in line or "leaked at exit" in line or "Leaked instance" in line
                         for line in output.splitlines())
        passed = (result.returncode == 0 and restored and len(markers) == 1 and not unexpected
                  and "KOTLIN_DIRTY_PROPERTY_RESULT failures=0" in output)
        records.append({"case": case, "passed": passed, "engine_exit": result.returncode,
                        "disk_preserved": restored, "witness": markers,
                        "log": log.name, "sha256": hashlib.sha256(log.read_bytes()).hexdigest()})
        print(f"DIRTY_PROPERTY_NAVIGATION case={case} passed={passed}", flush=True)
    passed = all(record["passed"] for record in records)
    (args.log_dir / "editor-dirty-property-navigation.json").write_text(
        json.dumps({"passed": passed, "headless": True, "records": records}, indent=2) + "\n")
    return not passed


if __name__ == "__main__":
    raise SystemExit(main())
