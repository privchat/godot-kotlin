#!/usr/bin/env python3
"""Verify compiled property shortcuts and exact lookup in real CodeEdit tabs."""
import argparse
import hashlib
import json
import os
import shutil
from pathlib import Path
import subprocess
import tempfile

import editor_tooling as probe


CROSS_FILE_CASES = ("dirty", "saved", "dirty-no-compiler", "saved-no-compiler",
                    "clean-no-compiler", "clean-crlf-no-compiler")
SAME_FILE_CASES = tuple(f"samefile-{case}" for case in CROSS_FILE_CASES)
OVERLOAD_CASES = tuple("dirty-" + part for part in ("limit", "over", "wide", "wide-cycle", "projected", "star", "inner-error", "inner-cycle", "alias", "shadow", "broken", "cycle", "diamond", "broad", "smart", "nested", "ambiguous", "private", "missing"))
CASES = CROSS_FILE_CASES + SAME_FILE_CASES + OVERLOAD_CASES + ("closed",)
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
	if case.begins_with("samefile-"):
		await _run_samefile(case)
		return
	var interface := get_editor_interface()
	var scripts := interface.get_script_editor()
	if case == "closed":
		interface.edit_script(load(CALLER), 1, 0, false)
		await _frames(12)
		var code := scripts.get_current_editor().get_base_editor() as CodeEdit
		var saved := code.text
		var draft := "package test.project\nfun inspect(value: DebugStore): Long = value.count\n"
		code.text = draft
		var initial := FileAccess.get_file_as_string(TARGET)
		var swap := OS.get_environment("TEST_DISK_WRITE") == "1"
		var late := OS.get_environment("TEST_LATE_WRITE") == "1"
		var valid := not scripts.get_open_scripts().any(func(item): return item.resource_path == TARGET)
		code.symbol_lookup.emit("count", 1, code.get_line(1).find(".count") + 2)
		var until := Time.get_ticks_msec() + 22000
		var line := 0
		while Time.get_ticks_msec() < until:
			await get_tree().process_frame
			if scripts.get_current_script().resource_path == TARGET:
				var opened := scripts.get_current_editor().get_base_editor() as CodeEdit
				if late:
					await _frames(30)
					valid = valid and scripts.get_current_script().resource_path == TARGET
					print("TAB_SNAPSHOT initial=", initial.sha256_text(), " editor=", opened.text.sha256_text(),
						" resource=", scripts.get_current_script().source_code.sha256_text(), " disk=", FileAccess.get_file_as_string(TARGET).sha256_text())
					valid = valid and scripts.get_current_script().source_code == initial
				line = opened.get_caret_line() + 1
				valid = valid and opened.text == initial and "@Export var count:" in opened.get_line(line - 1)
				break
		var disk := FileAccess.get_file_as_string(TARGET)
		valid = valid and disk == ("// replaced\n" + initial if swap else initial) and code.text == draft
		valid = valid and (line == 0 and scripts.get_current_script().resource_path == CALLER if swap else line > 0)
		if swap:
			valid = valid and not scripts.get_open_scripts().any(func(item): return item.resource_path == TARGET)
		print("KOTLIN_DIRTY_PROPERTY case=closed swap=", swap, " line=", line, " preserved=", code.text == draft, " valid=", valid)
		if line > 0:
			scripts.close_file(TARGET)
		code.text = saved
		code.tag_saved_version()
		valid = scripts.close_file(CALLER) == OK and valid
		await _frames(4)
		print("KOTLIN_DIRTY_PROPERTY_RESULT failures=", 0 if valid else 1)
		get_tree().quit(0 if valid else 1)
		return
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
	var compiler := case in ["dirty", "saved"] or (case.begins_with("dirty-") and case != "dirty-no-compiler")
	var target_text := "\n".repeat(14) + target_original if moved else target_original
	if moved:
		target.text = target_text
	var expected_line := original_line + (14 if moved else 0)

	interface.edit_script(load(CALLER), 1, 0, false)
	await _frames(12)
	var caller := scripts.get_current_editor().get_base_editor() as CodeEdit
	var caller_original := caller.text
	var caller_text := "package test.project\nclass ChainMiddle : ChainBase() {\n    fun inspect(value: DebugStore): Long {\n        return value.count\n    }\n}\n"
	var symbol := "count"
	var declaration := "@Export var count:"
	var row := 3
	if moved and compiler and case != "dirty":
		symbol = "resolveRoute"
		var root := "package test.project\ninterface Root<T> {\n    fun resolveRoute(value: Any): Int = 1\n"
		declaration = "fun resolveRoute(value: T): Int = 2"
		var body := "return listOf(receiver).firstOrNull()?.resolveRoute(7) ?: 0"
		if case == "dirty-broad":
			body = "return receiver.resolveRoute(arg)"
		elif case == "dirty-smart":
			body = "if (arg !is Int) return 0\n    return receiver.resolveRoute(arg)"
		elif case == "dirty-nested":
			body = "fun local(arg: Int): Int = receiver.resolveRoute(arg)\n    return local(7)"
		elif case == "dirty-ambiguous":
			root = "package test.project\ninterface Root<T> {\n    fun resolveRoute(value: String?): Int = 1\n"
			declaration = "fun resolveRoute(value: T?): Int = 2"
			body = "return receiver.resolveRoute(null)"
		elif case == "dirty-private":
			root = "package test.project\ninterface Root<T> {\n"
			declaration = "private fun resolveRoute(value: T): Int = 2"
		elif case == "dirty-missing":
			body = "return receiver.resolveRoute()"
		expected_line = root.count("\n")
		target_text = root + "    " + declaration + "\n}\ninterface Left<T> : Root<T>\ninterface Right<T> : Root<T>\nclass Leaf : Left<Int>, Right<Int>\n"
		if case == "dirty-broad":
			expected_line -= 1
			declaration = "fun resolveRoute(value: Any): Int = 1"
		target.text = target_text
		caller_text = "package test.project\nfun inspect(receiver: Leaf, arg: Any): Int {\n    " + body + "\n}\n"
		if case in ["dirty-projected", "dirty-star", "dirty-inner-error", "dirty-inner-cycle", "dirty-wide", "dirty-wide-cycle", "dirty-limit", "dirty-over", "dirty-alias", "dirty-shadow", "dirty-broken", "dirty-cycle"]:
			var imports := "" if case == "dirty-shadow" else "import bridge.Payload as InputKey\n"
			target_text = "package test.project\nclass Router {\n    fun resolveRoute(value: Any) = 1\n    fun resolveRoute(value: Int) = 2\n}\n"
			target.text = target_text
			caller_text = "package test.project\n" + imports + "fun inspect(receiver: Router, key: InputKey): Int = receiver.resolveRoute(key)\n"
			if case in ["dirty-projected", "dirty-star", "dirty-inner-error", "dirty-inner-cycle"]:
				var key_type := "Map<String, Array<*>>" if case == "dirty-star" else "Map<String, Array<out InputKey>>"
				caller_text = caller_text.replace("key: InputKey", "key: " + key_type)
				target_text = target_text.replace("value: Int", "value: Map<String, Array<*>>")
				target.text = target_text
			if case in ["dirty-limit", "dirty-over"]:
				var nested := "Int"
				for i in 11:
					nested = "Pair<" + nested + "," + nested + ">"
				nested = "List<" + nested + ">"
				if case == "dirty-over":
					nested = "List<" + nested + ">"
				caller_text = caller_text.replace("key: InputKey", "key: " + nested)
				target_text = target_text.replace("value: Int", "value: List<*>")
				target.text = target_text
			expected_line = 2 if case == "dirty-shadow" else 3
			declaration = target_text.get_slice("\n", expected_line).strip_edges()
		row = caller_text.left(caller_text.find(symbol)).count("\n")
	caller.text = caller_text
	caller.set_caret_line(0, false)
	var dirty := TARGET in scripts.get_unsaved_files()
	caller.symbol_lookup.emit(symbol, row, caller.get_line(row).find(symbol) + 1)
	var deadline := Time.get_ticks_msec() + (22000 if compiler else 500)
	var arrived := false
	while Time.get_ticks_msec() < deadline:
		await get_tree().process_frame
		var current := scripts.get_current_script()
		if current != null and current.resource_path == TARGET:
			arrived = true
			break
	var actual := target.get_caret_line()
	var race := OS.get_environment("TEST_TAB_WRITE") == "1"
	if race:
		expected_line += 1
		target_text = "// concurrently edited\n" + target_text
	var target_preserved := target.text == target_text
	var caller_preserved := caller.text == caller_text
	var refused := not arrived and scripts.get_current_script().resource_path == CALLER and caller.get_caret_line() == 0
	var exact := arrived and actual == expected_line and declaration in target.get_line(actual)
	var passed := dirty == moved and target_preserved and caller_preserved and DisplayServer.get_name() == "headless"
	passed = passed and (refused if case in ["dirty-no-compiler", "saved-no-compiler", "dirty-inner-error", "dirty-inner-cycle", "dirty-over", "dirty-wide-cycle", "dirty-broken", "dirty-cycle", "dirty-ambiguous", "dirty-private", "dirty-missing"] else exact)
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

func _run_samefile(case: String) -> void:
	const PATH := TARGET
	const SYMBOL := "count"
	var interface := get_editor_interface()
	var scripts := interface.get_script_editor()
	interface.edit_script(load(PATH), 1, 0, false)
	await _frames(12)
	var editor := scripts.get_current_editor().get_base_editor() as CodeEdit
	var original := editor.text
	var moved := case.begins_with("samefile-dirty")
	if moved:
		editor.text = "\n".repeat(14) + original
	var expected_text := editor.text
	var declared := -1
	var used := -1
	var lines := expected_text.split("\n")
	for row in lines.size():
		if "@Export var count:" in lines[row]:
			declared = row
		if "return this.count" in lines[row]:
			used = row
	if declared < 0 or used < 0:
		print("KOTLIN_DIRTY_PROPERTY_RESULT failures=1")
		get_tree().quit(1)
		return
	editor.set_caret_line(0, false)
	var dirty := PATH in scripts.get_unsaved_files()
	editor.symbol_lookup.emit(SYMBOL, used, editor.get_line(used).find(".count") + 2)
	var compiler := case in ["samefile-dirty", "samefile-saved"]
	var deadline := Time.get_ticks_msec() + (22000 if compiler else 500)
	while editor.get_caret_line() == 0 and Time.get_ticks_msec() < deadline:
		await get_tree().process_frame
	var actual := editor.get_caret_line()
	var active := scripts.get_current_script().resource_path == PATH
	var intact := editor.text == expected_text
	var refused := active and actual == 0
	var exact := active and actual == declared and "@Export var count:" in editor.get_line(actual)
	var should_refuse := case in ["samefile-dirty-no-compiler", "samefile-saved-no-compiler"]
	var passed := dirty == moved and intact and DisplayServer.get_name() == "headless"
	passed = passed and (refused if should_refuse else exact)
	print("KOTLIN_DIRTY_PROPERTY case=", case, " dirty=", dirty, " arrived=", actual != 0, " exact=", exact,
		" refused=", refused, " caller_preserved=", intact, " target_preserved=", intact,
		" line=", actual + 1, " expected=", declared + 1, " scope=same-file")
	if moved:
		editor.text = original
	await _frames(3)
	editor.tag_saved_version()
	passed = scripts.close_file(PATH) == OK and passed
	await _frames(3)
	print("KOTLIN_DIRTY_PROPERTY_RESULT failures=", 0 if passed else 1)
	get_tree().quit(0 if passed else 1)
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", action="append", choices=CASES)
    parser.add_argument("--log-dir", type=Path, default=probe.ROOT / "logs/development")
    parser.add_argument("--control-engine", type=Path)
    parser.add_argument("--race-engine", type=Path, help="Instrumented local editor with TEST_TAB_WRITE hook")
    parser.add_argument("--disk-swap", action="store_true")
    parser.add_argument("--late-swap", action="store_true", help="Inject after validation, just before signal delivery")
    args = parser.parse_args()
    if args.late_swap:
        args.disk_swap = True
    if args.disk_swap and (args.case != ["closed"] or not args.control_engine):
        parser.error("Use --case closed with an instrumented --control-engine")
    if args.race_engine and args.control_engine:
        parser.error("Choose one editor")
    if args.race_engine and args.case != ["dirty"]:
        parser.error("Race injection requires --case dirty")
    args.log_dir.mkdir(parents=True, exist_ok=True)
    records = []
    for case in args.case or CASES:
        with tempfile.TemporaryDirectory(prefix="godot-kotlin-dirty-property-") as directory:
            scratch = Path(directory).resolve()
            app = scratch / "Godot.app"
            subprocess.run(["cp", "-cR", probe.ROOT / "tools/Godot.app", app], check=True)
            if args.race_engine or args.control_engine:
                shutil.copy2(args.race_engine or args.control_engine, app / "Contents/MacOS/Godot")
            (scratch / "_sc_").touch()
            project = scratch / "project"
            probe.prepare_analysis_project(project)
            (project / "addons/kotlin-editor-probe/probe.gd").write_text(DRIVER)
            same_file = case in SAME_FILE_CASES
            workflow = case.removeprefix("samefile-")
            saved = [project / "scripts" / name for name in ("chain_middle.kt", "debug_store.kt")]
            target = saved[1]
            if workflow.startswith("saved"):
                target.write_bytes(b"\n" * 14 + target.read_bytes())
            if workflow == "clean-crlf-no-compiler":
                target.write_bytes(target.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
            if case in {"dirty-projected", "dirty-star", "dirty-inner-error", "dirty-inner-cycle", "dirty-wide", "dirty-wide-cycle", "dirty-limit", "dirty-over", "dirty-alias", "dirty-shadow", "dirty-broken", "dirty-cycle"}:
                definition = {"dirty-wide-cycle": "bridge.Payload", "dirty-inner-error": "Unavailable", "dirty-inner-cycle": "bridge.Payload", "dirty-cycle": "bridge.Payload", "dirty-broken": "Unavailable"}.get(case, "Int")
                for name, source in {
                    "Key.kt": f"package model\ntypealias Identifier = {definition}\n",
                    "Bridge.kt": "package bridge\nimport model.Identifier as RemoteKey\ntypealias Payload = RemoteKey\n",
                    "Local.kt": "package test.project\ntypealias InputKey = String\n",
                }.items():
                    path = project / "scripts" / name
                    path.write_text(source)
                    saved.append(path)
            if case in {"dirty-wide", "dirty-wide-cycle"}:
                for i in range(800):
                    path = project / "scripts" / f"Noise{i}.kt"
                    path.write_text(f"package test.project\nclass Noise{i}\n")
                    saved.append(path)
            if args.race_engine:
                old_line = next(i for i, line in enumerate(target.read_text().splitlines(), 15)
                                if "@Export var count:" in line)
            hashes = [hashlib.sha256(path.read_bytes()).hexdigest() for path in saved]
            env = {key: value for key, value in os.environ.items() if not key.startswith("GODOT_KOTLIN_COMPLETION_")}
            env["GODOT_KOTLIN_DIRTY_PROPERTY_CASE"] = case
            env["TEST_LATE_WRITE"] = "1" if args.late_swap else "0"
            env["TEST_DISK_WRITE"] = "1" if args.disk_swap else "0"
            if args.disk_swap:
                expected_line = next(i for i, line in enumerate(target.read_text().splitlines(), 1)
                                     if "@Export var count:" in line)
                replacement = b"// replaced\n" + target.read_bytes()
                (project / "race.pending").write_bytes(replacement)
                hashes[1] = hashlib.sha256(replacement).hexdigest()
            env["TEST_TAB_WRITE"] = "1" if args.race_engine else "0"
            if workflow in ("dirty", "saved", "closed") or case in OVERLOAD_CASES:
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
        disk_ok = True
        if args.late_swap:
            events = [line.split() for line in output.splitlines() if line.startswith("LATE_")]
            disk_ok = (len(events) == 2 and events[0] == ["LATE_SWAP", "0"]
                       and events[1] == ["LATE_OPEN", str(expected_line)] and "swap=true line=0 " in output)
        elif args.disk_swap:
            disk_ok = (sum(line.split() == ["DISK_SWAP", "0"] for line in output.splitlines()) == 1
                       and "DISK_DECISION reject " in output and "DISK_DECISION open " not in output)
        passed = (disk_ok and output.splitlines().count("TEST_TAB_WRITE after_load") == int(bool(args.race_engine))
                  and (not args.race_engine or [line for line in output.splitlines() if line.startswith("TAB_DECISION ")]
                       == [f"TAB_DECISION reject {old_line}", f"TAB_DECISION open {old_line + 1}"])
                  and result.returncode == 0 and restored and len(markers) == 1 and not unexpected
                  and "KOTLIN_DIRTY_PROPERTY_RESULT failures=0" in output)
        records.append({"case": case, "passed": passed, "engine_exit": result.returncode,
                        "disk_preserved": restored, "witness": markers,
                        "scope": "same-file" if same_file else "cross-file",
                        "log": log.name, "sha256": hashlib.sha256(log.read_bytes()).hexdigest()})
        print(f"DIRTY_PROPERTY_NAVIGATION case={case} passed={passed}", flush=True)
    passed = all(record["passed"] for record in records)
    (args.log_dir / "editor-dirty-property-navigation.json").write_text(
        json.dumps({"passed": passed, "headless": True, "records": records}, indent=2) + "\n")
    return not passed


if __name__ == "__main__":
    raise SystemExit(main())
