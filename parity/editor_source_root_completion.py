#!/usr/bin/env python3
"""Verify precise completion from the complete, authorized Native source model."""
import argparse
import hashlib
import json
import os
import shutil
from pathlib import Path
import subprocess
import tempfile

import editor_tooling as probe


WORKFLOWS = {
    "tab-type": {"parameter", "alias", "type", "dirty", "completion", "dispatch", "preserved", "closed", "recovered"},
    "dirty-pair": {"parameter", "alias", "both_dirty", "discard_old", "fresh", "confirm", "undo", "reverse", "closed0", "closed1"},
    "helper-budget": {"parameter", "alias", "open", "exact", "overflow", "recovered", "eight", "nine", "restored", "clean", "closed"},
    "script-tail": {"generic", "nullable", "raw", "multi_raw", "raw_open", "raw_scope", "indexed", "lambda", "interpolate", "escape_scope", "open_string", "call", "comment", "broken", "unclosed", "parameter", "alias", "apply", "reverse", "undo", "cancel", "changed", "refuse", "boundary", "partial", "released"},
    "script-keys": {"parameter", "alias", "keyboard", "cancel", "lost_focus", "multiline", "pending_focus", "pending_return", "pending_cancel", "placement", "released"},
    "script-template": {"parameter", "alias", "extension_call", "extension_alias", "stale_caret", "stale_text", "expired", "old_menu", "selection", "released"},
    "helper-self": {"extension_call", "extension_alias", "middle", "template", "braced", "quoted", "stale", "parameter", "alias", "open", "local", "confirm", "undo", "jump", "external", "preview", "untouched", "closed"},
    "stock": {"parameter", "reference", "direct", "alias"},
    "gradle": {"parameter", "reference", "direct", "alias", "caret", "revision"},
    "workspace": {"parameter", "alias"},
    "ungranted": {"alias"},
    "incomplete": {"parameter", "alias"},
}
WORKFLOWS["helper-pair"] = WORKFLOWS["dirty-pair"] | {"jump", "released", "disk_again", "stale_jump"}
TOOLS = """package sdk.game
fun launchRoute(level: Int): String = level.toString()
fun launchRoute(name: String): Int = name.length
fun launchText(label: String): Int = label.length
fun discardRoute(level: String): String = level
"""
GATE = r"""#!/usr/bin/env python3
import os
from pathlib import Path
import subprocess
import sys
import time

if any(arg.startswith("--lookup=") for arg in sys.argv):
    with Path(os.environ["P0_SOURCE_COMPLETION_GATE"]).with_suffix(".requests").open("a") as stream:
        stream.write("lookup\n")
if "--prefix=tabPro" in sys.argv:
    Path(os.environ["P0_SOURCE_COMPLETION_GATE"]).with_suffix(".dispatch").touch()
status = subprocess.call([os.environ["P0_SOURCE_COMPLETION_REAL_HOST"], *sys.argv[1:]])
gate = Path(os.environ["P0_SOURCE_COMPLETION_GATE"])
if status == 0 and "--prefix=ceremony" in sys.argv and not gate.exists():
    source, answer = map(Path, sys.argv[1:3])
    if answer.is_file() and any(row.startswith("1 ceremonyReady ") for row in answer.read_text().splitlines()):
        gate.write_text("verified compiler candidate")
        release = gate.with_suffix(".release")
        deadline = time.monotonic() + 4
        while source.is_file() and not release.exists() and time.monotonic() < deadline:
            time.sleep(.02)
        gate.with_suffix(".finished").write_text("done")
lookup = gate.with_suffix(".lookup")
if status == 0 and any(arg.startswith("--lookup=") for arg in sys.argv) and not lookup.exists():
    source, answer = map(Path, sys.argv[1:3])
    if answer.is_file() and b" overlay-0.kt " in answer.read_bytes():
        lookup.write_text("selected helper")
        deadline = time.monotonic() + 4
        while source.is_file() and not gate.with_suffix(".resume").exists() and time.monotonic() < deadline:
            time.sleep(.02)
        gate.with_suffix(".delivered").write_text("done")
raise SystemExit(status)
"""
DRIVER = r"""
@tool
extends EditorPlugin

const PATH := "res://scripts/debug_store.kt"

func _enter_tree() -> void:
	_run.call_deferred()

func _frames(n: int) -> void:
	for i in n:
		await get_tree().process_frame

func _until(check: Callable, timeout: int) -> bool:
	var deadline := Time.get_ticks_msec() + timeout
	while Time.get_ticks_msec() < deadline:
		if check.call():
			return true
		await get_tree().process_frame
	return check.call()

func _options(editor: CodeEdit) -> Array:
	return editor.get_code_completion_options().map(func(option): return str(option.get("insert_text", "")))

func _request(editor: CodeEdit, source: String, row: int, prefix: String) -> void:
	editor.cancel_code_completion()
	editor.text = source
	editor.set_caret_line(row)
	editor.set_caret_column(editor.get_line(row).find(prefix) + prefix.length())
	editor.request_code_completion(true)

func _expect(editor: CodeEdit, source: String, row: int, prefix: String, names: Array) -> bool:
	_request(editor, source, row, prefix)
	var answered := await _until(func(): return not _options(editor).is_empty(), 14000 if not names.is_empty() else 5000)
	return editor.text == source and (not answered if names.is_empty() else _options(editor) == names)

func _dirty_pair(scripts: ScriptEditor, editor: CodeEdit, results: Dictionary, helper: bool) -> void:
	var paths := ["res://scripts/chain_base.kt", "res://scripts/chain_middle.kt"]
	var plugin = Engine.get_meta("godot_kotlin_plugin") if helper else null
	if helper:
		paths[0] = "res://scripts/Helper.kt"
	var tabs: Array[CodeEdit] = []
	var originals: Array[String] = []
	for path in paths:
		if helper and path == paths[0]:
			if not plugin.edit_helper_source(path):
				return
			tabs.append(plugin._source_code)
			originals.append(plugin._source_code.text)
			continue
		var script := load(path) as Script
		if script == null:
			results["loaded"] = false
			return
		get_editor_interface().edit_script(script, 1, 0, false)
		await _frames(8)
		var tab := scripts.get_current_editor().get_base_editor() as CodeEdit
		tabs.append(tab)
		originals.append(tab.text)
	get_editor_interface().edit_script(load(PATH), 1, 0, false)
	await _frames(8)
	var first := "package sdk.pair\nfun firstRoute(level: Int): String = level.toString()\n"
	var second := "package sdk.pair\nfun secondRoute(level: String): String = level.toString()\n"
	tabs[0].text = first
	tabs[1].text = second
	await _frames(5)
	results["both_dirty"] = paths.all(func(path): return (helper and path == paths[0] and not plugin._get_unsaved_status("").is_empty()) or path in scripts.get_unsaved_files())
	var src := "package test.project\nimport sdk.pair.firstRoute as ceremonyReady\nimport sdk.pair.secondRoute as ceremonyChanged\nfun inspect(): String = ceremony(level = 7)\n"
	var gate := OS.get_environment("P0_SOURCE_COMPLETION_GATE")
	_request(editor, src, 3, "ceremony")
	var caret := Vector2i(editor.get_caret_column(), editor.get_caret_line())
	var ready := await _until(func(): return FileAccess.file_exists(gate), 16000)
	tabs[0].text = first.replace("level: Int", "\n    level: String\n")
	tabs[1].text = second.replace("level: String", "\n    level: Int\n")
	await _frames(3)
	var release := FileAccess.open(gate.get_basename() + ".release", FileAccess.WRITE)
	release.store_string("release")
	release.close()
	var finished := await _until(func(): return FileAccess.file_exists(gate.get_basename() + ".finished"), 2000)
	var stale := await _until(func(): return "ceremonyReady" in _options(editor), 1700)
	results["discard_old"] = ready and finished and not stale and editor.text == src and (
		Vector2i(editor.get_caret_column(), editor.get_caret_line()) == caret and scripts.get_current_script().resource_path == PATH)
	editor.cancel_code_completion()
	editor.request_code_completion(true)
	var answered := await _until(func(): return not _options(editor).is_empty(), 16000)
	results["fresh"] = answered and _options(editor) == ["ceremonyChanged"] and editor.text == src
	print("PAIR_TRACE ready=", ready, " finished=", finished, " stale=", stale, " options=", _options(editor))
	if results["fresh"]:
		editor.confirm_code_completion(true)
		await _frames(3)
		results["confirm"] = editor.text == src.replace("= ceremony(", "= ceremonyChanged(")
		editor.undo()
		await _frames(3)
		results["undo"] = editor.text == src
		print("PAIR_EDIT confirm=", results["confirm"], " undo=", results["undo"])
	editor.cancel_code_completion()
	editor.set_caret_line(caret.y)
	editor.set_caret_column(caret.x)
	tabs[0].text = first
	tabs[1].text = second
	await _frames(5)
	editor.request_code_completion(true)
	answered = await _until(func(): return not _options(editor).is_empty(), 16000)
	results["reverse"] = answered and _options(editor) == ["ceremonyReady"] and editor.text == src
	editor.cancel_code_completion()
	if helper:
		var lookup := src.replace("= ceremony(", "= ceremonyReady(")
		editor.text = lookup
		tabs[0].set_caret_line(0)
		editor.symbol_lookup.emit("ceremonyReady", 3, editor.get_line(3).find("ceremonyReady") + 1)
		var held := await _until(func(): return FileAccess.file_exists(gate.get_basename() + ".lookup"), 16000)
		tabs[0].text = first.replace("level: Int", "level: String")
		tabs[1].text = second.replace("level: String", "level: Int")
		tabs[0].set_caret_line(0)
		var resume := FileAccess.open(gate.get_basename() + ".resume", FileAccess.WRITE)
		resume.close()
		var done := await _until(func(): return FileAccess.file_exists(gate.get_basename() + ".delivered"), 2000)
		var moved := await _until(func(): return tabs[0].get_caret_line() != 0, 1800)
		results["stale_jump"] = held and done and not moved and editor.text == lookup and scripts.get_current_script().resource_path == PATH
		tabs[0].text = first
		tabs[1].text = second
		tabs[0].set_caret_line(0)
		await _frames(4)
		editor.symbol_lookup.emit("ceremonyReady", 3, editor.get_line(3).find("ceremonyReady") + 1)
		results["jump"] = await _until(func(): return tabs[0].get_caret_line() == 1, 16000)
		results["jump"] = results["jump"] and tabs[0].text == first and editor.text == lookup
		plugin._release_helper()
		await _frames(4)
		results["released"] = not Engine.has_meta("godot_kotlin_helper_editor") and not Engine.has_meta("godot_kotlin_helper_path")
		results["closed0"] = not is_instance_valid(tabs[0])
		var disk_src := src.replace("import sdk.pair.secondRoute as ceremonyChanged", "import sdk.pair.diskRoute as ceremonyDisk")
		results["disk_again"] = await _expect(editor, disk_src, 3, "ceremony", ["ceremonyDisk"])
	for i in paths.size():
		if helper and i == 0:
			continue
		tabs[i].text = originals[i]
		await _frames(3)
		tabs[i].tag_saved_version()
		results["closed%d" % i] = scripts.close_file(paths[i]) == OK
		await _frames(3)

func _helper_budget(editor: CodeEdit, results: Dictionary) -> void:
	var plugin = Engine.get_meta("godot_kotlin_plugin")
	editor.cancel_code_completion()
	editor.text = "package test.project\nfun openDependency(): Int = 42\n"
	await _frames(4)
	results["open"] = plugin.edit_helper_source("res://scripts/Helper.kt")
	if not results["open"]:
		return
	await _frames(8)
	var code := plugin._source_code as CodeEdit
	var button := plugin._source_window.find_child("KotlinLookup", true, false) as Button
	var base := EditorInterface.get_base_control()
	var requests := OS.get_environment("P0_SOURCE_COMPLETION_GATE").get_basename() + ".requests"
	var call := "package sdk.pair\nimport sdk.game.launchRoute as chooseRoute\nfun inspect() = chooseRoute(level = 7)\n"
	code.text = call
	code.set_caret_line(2)
	code.set_caret_column(18)
	# Kotlin budgets count UTF-16 units across the query and unsaved dependencies.
	var dep := editor.text + "//🎮"
	var remaining := 256000 - ((dep + call).to_utf16_buffer().size() >> 1)
	var padded := dep + "x".repeat(int(remaining))
	var scripts := EditorInterface.get_script_editor()
	var tabs: Array[CodeEdit] = []
	var originals: Array[String] = []
	var paths := OS.get_environment("P0_BUDGET_TABS").split(",")
	for key in ["exact", "overflow", "recovered", "eight", "nine", "restored"]:
		var reject: bool = key in ["overflow", "nine"]
		if key in ["eight", "nine"]:
			editor.text = dep
			for i in range(tabs.size(), 7 if key == "eight" else 8):
				EditorInterface.edit_script(load(paths[i]), 1, 0, false)
				await _frames(8)
				var tab := scripts.get_current_editor().get_base_editor() as CodeEdit
				tabs.append(tab)
				originals.append(tab.text)
				tab.text = "package sdk.budget\nfun dirty%d() = 42\n" % i
		elif key == "restored":
			tabs[7].text = originals[7]
			tabs[7].tag_saved_version()
		else:
			editor.text = padded + ("x" if key == "overflow" else "")
		await _frames(5)
		var before := FileAccess.get_file_as_string(requests) if FileAccess.file_exists(requests) else ""
		button.pressed.emit()
		var arrived := await _until(func():
			var dialog := base.find_child("KotlinCompletionSource", true, false) as AcceptDialog
			return dialog != null and dialog.visible
		, 2500 if reject else 18000)
		var after := FileAccess.get_file_as_string(requests) if FileAccess.file_exists(requests) else ""
		var valid := false
		if arrived:
			var preview := base.find_child("KotlinCompletionSource", true, false) as AcceptDialog
			var view := preview.get_node("KotlinSourceCode") as CodeEdit
			valid = preview.title.ends_with("scripts/Tools.kt") and not view.editable and view.get_line(view.get_caret_line()).begins_with("fun launchRoute(level: Int)")
			preview.hide()
		var count := scripts.get_unsaved_files().size()
		var expected_count := 9 if key == "nine" else (8 if key in ["eight", "restored"] else 1)
		var units := (editor.text + code.text).to_utf16_buffer().size() >> 1
		for i in range(expected_count - 1):
			units += tabs[i].text.to_utf16_buffer().size() >> 1
		print("HELPER_BUDGET ", key, " units=", units, " dirty=", count, " requests=", after.count("lookup") - before.count("lookup"), " preview=", arrived)
		var size_ok := expected_count > 1 or units == (256001 if reject else 256000)
		results[key] = count == expected_count and size_ok and code.text == call and ((not arrived and before == after) if reject else (valid and after != before))
	results["clean"] = true
	for i in tabs.size():
		tabs[i].text = originals[i]
		tabs[i].tag_saved_version()
		results["clean"] = scripts.close_file(paths[i]) == OK and results["clean"]
		await _frames(3)
	plugin._release_helper()
	await _frames(5)
	results["closed"] = not is_instance_valid(code) and not Engine.has_meta("godot_kotlin_helper_ranges")

func _helper_self(editor: CodeEdit, results: Dictionary) -> void:
	var plugin = Engine.get_meta("godot_kotlin_plugin")
	editor.cancel_code_completion()
	# The preceding alias test leaves a deliberately unresolved call. K2 checks every overlay.
	editor.text = "package test.project\nfun openDependency(): Int = 42\n"
	await _frames(3)
	var prior := editor.text
	results["open"] = plugin.edit_helper_source("res://scripts/Helper.kt")
	if not results["open"]:
		return
	await _frames(8)
	var code := plugin._source_code as CodeEdit
	var button := plugin._source_window.find_child("KotlinLookup", true, false) as Button
	var local := "package sdk.pair\nfun helperName(level: Int): Int = level\nfun inspect() = helperN(7)\n"
	results["local"] = await _expect(code, local, 2, "helperN", ["helperName"])
	if results["local"]:
		code.confirm_code_completion(true)
		await _frames(3)
		results["confirm"] = code.text == local.replace("helperN(", "helperName(")
		code.undo()
		await _frames(3)
		results["undo"] = code.text == local
	code.cancel_code_completion()
	for key in ["middle", "template", "braced", "quoted", "stale"]:
		var draft := local.replace("helperN(", "/*🎮*/helperNJunk(")
		if key in ["template", "braced"]:
			var token := "$helperNJunk" if key == "template" else "${helperNJunk}"
			draft = 'package sdk.pair\nval helperName = "demo"\nfun inspect() = "🎮 ' + token + ' tail"\n'
		if key == "quoted":
			draft = 'package sdk.pair\nfun take(`first helperName`: Int) = 1\nfun inspect() = take(`first helperNJunk` = 7)\n'
		results[key] = false
		if await _expect(code, draft, 2, "helperN", ["helperName"]):
			if key == "stale":
				code.set_caret_column(code.get_caret_column() - 1)
				code.confirm_code_completion(true)
				results[key] = code.text == draft
			else:
				code.confirm_code_completion(false)
				var replaced := code.text == draft.replace("helperNJunk", "helperName")
				code.undo()
				results[key] = replaced and code.text == draft
		code.cancel_code_completion()
	for item in [["extension_call", "String", ".", "descri", "()", "describePlayer"],
			["extension_alias", "String?", "?.", "heroNick", "", "heroNickname"]]:
		var draft := "package game\nimport helpers.describePlayer\nimport helpers.playerNickname as heroNickname\n"
		draft += "fun probe(x:%s) = \"🧪 ${x%s%sJunk%s} tail\"\n" % [item[1], item[2], item[3], item[4]]
		results[item[0]] = false
		if await _expect(code, draft, 3, item[3], [item[5]]):
			code.confirm_code_completion(false)
			var replaced := code.text == draft.replace(item[3] + "Junk", item[5])
			code.undo()
			results[item[0]] = replaced and code.text == draft
		code.cancel_code_completion()
	code.text = local.replace("helperN(", "helperName(")
	code.set_caret_line(2)
	code.set_caret_column(18)
	button.pressed.emit()
	results["jump"] = await _until(func(): return code.get_caret_line() == 1, 15000)
	var external := "package sdk.pair\nimport sdk.game.launchRoute as chooseRoute\nfun inspect() = chooseR(level = 7)\n"
	results["external"] = await _expect(code, external, 2, "chooseR", ["chooseRoute"])
	code.cancel_code_completion()
	code.text = external.replace("chooseR(", "chooseRoute(")
	code.set_caret_line(2)
	code.set_caret_column(18)
	button.pressed.emit()
	var base := EditorInterface.get_base_control()
	var arrived := await _until(func():
		var dialog := base.find_child("KotlinCompletionSource", true, false) as AcceptDialog
		return dialog != null and dialog.visible
	, 15000)
	results["preview"] = false
	if arrived:
		var preview := base.find_child("KotlinCompletionSource", true, false) as AcceptDialog
		var view := preview.get_node("KotlinSourceCode") as CodeEdit
		results["preview"] = preview.title.ends_with("scripts/Tools.kt") and not view.editable and view.get_line(view.get_caret_line()).begins_with("fun launchRoute(level: Int)")
		preview.hide()
	results["untouched"] = editor.text == prior
	plugin._release_helper()
	await _frames(5)
	results["closed"] = not is_instance_valid(code)

func _template_press(editor: CodeEdit, key: Key) -> void:
	for down in [true, false]:
		var event := InputEventKey.new()
		event.keycode = key
		event.pressed = down
		editor.get_viewport().push_input(event, true)
	await _frames(3)

func _script_tail(editor: CodeEdit, results: Dictionary) -> void:
	var plugin = Engine.get_meta("godot_kotlin_plugin")
	EditorInterface.set_main_screen_editor("Script")
	await _frames(5)
	var head := 'package game\nclass Actor(val playerName: String)\nfun inspect(actor: Actor) = \"\"\"🧪 ${actor.player'
	var tail := "Old\n    .obsolete\n    .suffix"
	var rest := '} keep\"\"\"\n'
	var draft := head + tail + rest
	var col := head.get_slice("\n", 2).length()
	for action in ["apply", "reverse", "cancel", "changed", "refuse"]:
		editor.text = draft
		editor.grab_focus()
		editor.set_caret_line(2 if action == "reverse" else 4)
		editor.set_caret_column(col if action == "reverse" else 11)
		editor.select(2, col, 4, 11)
		await _frames(3)
		var selected := editor.get_selected_text() == tail
		plugin._template_complete(action != "refuse")
		print("REQUEST ", action, " ", plugin._template_stamp, " cell=", editor.get_rect_at_line_column(2, col), " selection=", editor.has_selection())
		results[action] = false
		if action == "refuse":
			results[action] = selected and plugin._template_editor == null and editor.get_selected_text() == tail
		elif await _until(func(): return is_instance_valid(plugin._template_choices) or plugin._template_editor == null, 18000) and is_instance_valid(plugin._template_choices):
			await _frames(3)
			if action == "cancel":
				await _template_press(editor, KEY_ESCAPE)
				results[action] = selected and editor.text == draft and editor.get_selected_text() == tail and editor.get_caret_line() == 4 and editor.get_caret_column() == 11
			elif action == "changed":
				editor.text = draft + "// newer"
				plugin._template_choices.item_activated.emit(0)
				results[action] = editor.text == draft + "// newer" and not editor.has_selection()
			else:
				await _template_press(editor, KEY_ENTER)
				results[action] = selected and editor.text == head + "Name" + rest
				editor.undo()
				results["undo"] = results.get("undo", true) and editor.text == draft
		print("TAIL ", action, " selected=", selected, " passed=", results[action])
		plugin._template_reset()
		editor.deselect()
		await _frames(3)
	for action in ["generic", "nullable", "raw", "multi_raw", "raw_open", "raw_scope", "indexed", "lambda", "interpolate", "escape_scope", "open_string", "call", "comment", "broken", "unclosed"]:
		var fragment := {
			"generic": "Old\n    ?.map { it.name }",
			"nullable": "Old\n    .obsolete(1)",
			"raw": 'Old\n    .map { \"\"\"line ) } /*\n${format(\"\"\"${it.name}\"\"\")}\nend\"\"\" }',
			"multi_raw": 'Old\n    .format($$\"\"\"literal ${\n$${"nested ${it}"}\"\"\")',
			"raw_open": 'Old\n    .map { \"\"\"missing\nend }',
			"raw_scope": 'Old\n    .map { \"\"\"x\"\"\" }}\"\"\" trailing ${next',
			"indexed": "Old\n    .map { it.name }",
			"lambda": "Old\n    ?.mapIndexed(1) { i, item ->\n        item.map { it[i] }\n    }\n    .suffix",
			"interpolate": 'Old\n    .map { "${format("${it.name}", list[0])}" }',
			"escape_scope": 'Old\n    .map { it }} trailing ${next',
			"open_string": 'Old\n    .map { "${it.name" }',
			"call": 'Old(1)\n    ?.obsolete(\n        nested(items[0], ")/"), 2)',
			"comment": "Old // old\n    /* a /* b */ c */\n    .obsolete(1 /* ) */)\n    .suffix",
			"broken": "Old\n    .obsolete(items[0)",
			"unclosed": "Old\n    .obsolete(/* pending)",
		}[action] as String
		var prefix := head.replace("actor.player", "listOf(actor)[0].player") if action == "indexed" else head
		if action == "generic":
			prefix = head.replace("actor.player", "listOf<List<Actor>>(listOf(actor)).firstOrNull()?.getOrNull(0)?.player")
		elif action == "nullable":
			prefix = head.replace("actor.player", "mapOf<String, Actor?>(\"k\" to actor)[\"k\"]?.player")
		var source := prefix + fragment + rest
		editor.text = source
		editor.grab_focus()
		var last := 2 + fragment.count("\n")
		var finish := fragment.split("\n")[-1].length()
		editor.set_caret_line(last)
		editor.set_caret_column(finish)
		editor.select(2, prefix.get_slice("\n", 2).length(), last, finish)
		await _frames(3)
		plugin._template_complete(true)
		if action in ["raw_open", "raw_scope", "broken", "unclosed", "escape_scope", "open_string"]:
			results[action] = plugin._template_editor == null and editor.get_selected_text() == fragment and editor.text == source
		else:
			results[action] = false
			if await _until(func(): return is_instance_valid(plugin._template_choices) or plugin._template_editor == null, 18000) and is_instance_valid(plugin._template_choices):
				await _frames(3)
				await _template_press(editor, KEY_ENTER)
				results[action] = editor.text == prefix + "Name" + rest
				editor.undo()
				results[action] = results[action] and editor.text == source
		plugin._template_reset()
		editor.deselect()
		await _frames(3)
	for check in ["boundary", "partial"]:
		editor.text = draft
		editor.select(2, col, 4, 12 if check == "boundary" else 10)
		var original := editor.get_selected_text()
		plugin._template_complete(true)
		results[check] = plugin._template_editor == null and not original.is_empty() and editor.get_selected_text() == original and editor.text == draft
		editor.deselect()
	results["released"] = not editor.has_meta("godot_kotlin_template_request") and not editor.has_meta("godot_kotlin_template_answer") and not editor.has_meta("godot_kotlin_template_tail")

func _script_keys(editor: CodeEdit, results: Dictionary) -> void:
	var plugin = Engine.get_meta("godot_kotlin_plugin")
	EditorInterface.set_main_screen_editor("Script")
	await _frames(5)
	for action in ["keyboard", "cancel", "lost_focus", "multiline", "pending_focus", "pending_return", "pending_cancel", "placement"]:
		var draft := "package game\nclass Actor(val playerName: String, val playerRank: Int)\n"
		var row := 2
		if action == "multiline":
			draft += 'fun inspect(actor: Actor?) = \"\"\"🧪 ${\n actor\n ?.playerJunk ?: 0\n} tail\"\"\"\n'
			row = 4
		else:
			draft += 'fun inspect(actor: Actor) = "🧪 ${actor.playerJunk} tail"\n'
		if action == "placement":
			draft = draft.replace("fun inspect", "// spacer\n".repeat(150) + "fun inspect") + "// tail\n".repeat(150)
			row += 150
		editor.text = draft
		editor.set_caret_line(row)
		var column := editor.get_line(row).find("Junk")
		editor.set_caret_column(column)
		editor.grab_focus()
		if action == "placement":
			editor.set_line_as_last_visible(row)
		await _frames(2)
		plugin._template_complete()
		results[action] = false
		if action.begins_with("pending_"):
			var other := LineEdit.new()
			EditorInterface.get_base_control().add_child(other)
			var started := editor.has_meta("godot_kotlin_template_request") and plugin._template_choices == null
			if action == "pending_cancel":
				await _template_press(editor, KEY_ESCAPE)
			else:
				other.grab_focus()
				started = started and other.has_focus()
				if action == "pending_return":
					editor.grab_focus()
			var stopped := plugin._template_editor == null and not editor.get_viewport().gui_focus_changed.is_connected(plugin._template_focus_changed)
			await get_tree().create_timer(1.0).timeout
			var retained := other.has_focus() if action == "pending_focus" else editor.has_focus()
			results[action] = started and stopped and retained and editor.text == draft and plugin._template_choices == null and plugin._template_editor == null and not editor.has_meta("godot_kotlin_template_request") and not editor.has_meta("godot_kotlin_template_answer")
			print("KEYS ", action, " started=", started, " retained=", retained, " closed=", plugin._template_editor == null)
			plugin._template_reset()
			other.queue_free()
			await _frames(3)
			continue
		if await _until(func(): return is_instance_valid(plugin._template_choices), 18000):
			var choices := plugin._template_choices as ItemList
			await _frames(3)
			var valid := choices.has_focus() and choices.item_count == 2 and choices.get_item_text(0) == "playerName" and choices.get_item_text(1) == "playerRank"
			if action == "placement":
				var placed := valid
				var initial := editor.size
				for edge in ["bottom", "top", "resize", "hidden"]:
					if edge == "top":
						editor.set_line_as_first_visible(row)
					elif edge == "resize":
						editor.size = Vector2(390, 100)
						editor.set_line_as_first_visible(row)
						editor.adjust_viewport_to_caret()
					elif edge == "hidden":
						editor.size = initial
						editor.set_line_as_first_visible(0)
					await _frames(5)
					var cell := editor.get_rect_at_line_column(row, column)
					var menu := choices.get_rect() if is_instance_valid(choices) else Rect2()
					print("PLACEMENT ", edge, " cell=", cell, " menu=", menu, " bounds=", editor.size)
					if edge == "resize":
						placed = placed and editor.size != initial and menu.size.y < 76 and menu.size.y >= editor.get_line_height()
					if edge == "hidden":
						placed = placed and plugin._template_choices == null and editor.has_focus()
					else:
						placed = placed and cell.position.y >= 0 and menu.has_area() and Rect2(Vector2.ZERO, editor.size).encloses(menu)
						placed = placed and (menu.end.y <= cell.position.y if edge == "bottom" else menu.position.y >= cell.end.y)
				results[action] = placed and editor.text == draft
			elif action == "cancel":
				await _template_press(editor, KEY_ESCAPE)
				results[action] = valid and editor.has_focus() and editor.text == draft and editor.get_caret_column() == column
			elif action == "lost_focus":
				editor.grab_focus()
				await _frames(3)
				results[action] = valid and plugin._template_choices == null and editor.text == draft
			else:
				await _template_press(editor, KEY_DOWN)
				var moved := is_instance_valid(choices) and choices.is_selected(1)
				await _template_press(editor, KEY_ENTER)
				var exact := editor.text == draft.replace("playerJunk", "playerRank")
				print("KEYS moved=", moved, " exact=", exact, " focus=", editor.has_focus())
				if exact:
					editor.undo()
				results[action] = valid and moved and exact and editor.has_focus() and editor.text == draft
			print("KEYS ", action, " valid=", valid, " focus=", editor.has_focus(), " closed=", plugin._template_choices == null)
		plugin._template_reset()
		await _frames(3)
	results["released"] = not editor.has_meta("godot_kotlin_template_request") and not editor.has_meta("godot_kotlin_template_answer")

func _script_template(editor: CodeEdit, results: Dictionary) -> void:
	EditorInterface.set_main_screen_editor("Script")
	editor.grab_focus()
	await _frames(5)
	var plugin = Engine.get_meta("godot_kotlin_plugin")
	for item in [["extension_call", "String", ".", "descri", "()", "describePlayer"],
			["extension_alias", "String?", "?.", "heroNick", "", "heroNickname"],
			["stale_caret", "String", ".", "descri", "()", "describePlayer"],
			["stale_text", "String", ".", "descri", "()", "describePlayer"],
			["expired", "String", ".", "descri", "()", "describePlayer"]]:
		var draft := "package game\nimport helpers.describePlayer\nimport helpers.playerNickname as heroNickname\n"
		draft += "fun probe(x:%s) = \"🧪 角色 ${x%s%sJunk%s} tail\"\n" % [item[1], item[2], item[3], item[4]]
		editor.text = draft
		editor.set_caret_line(3)
		editor.set_caret_column(editor.get_line(3).find(item[3]) + len(item[3]))
		editor.adjust_viewport_to_caret()
		await _frames(3)
		print("TEMPLATE_CELL ", item[0], " ", editor.get_rect_at_line_column(3, editor.get_caret_column()), " bounds=", editor.size)
		plugin._template_complete()
		results[item[0]] = false
		if await _until(func(): return is_instance_valid(plugin._template_choices), 18000):
			var choices := plugin._template_choices as ItemList
			if choices.item_count == 1 and choices.get_item_text(0) == item[5]:
				if item[0] == "extension_call":
					var previous := ItemList.new()
					plugin._template_dismiss(previous.get_instance_id())
					plugin._template_apply(0, previous)
					previous.free()
					results["old_menu"] = plugin._template_choices == choices and editor.text == draft
				if item[0] == "stale_text":
					editor.text = draft + "// revised"
					choices.item_activated.emit(0)
					results[item[0]] = editor.text == draft + "// revised"
				elif item[0] == "expired":
					plugin._template_deadline = 0
					choices.item_activated.emit(0)
					results[item[0]] = editor.text == draft
				elif item[0] == "stale_caret":
					editor.set_caret_column(1)
					choices.item_activated.emit(0)
					results[item[0]] = editor.text == draft
				else:
					choices.item_activated.emit(0)
					var replaced := editor.text == draft.replace(item[3] + "Junk", item[5])
					editor.undo()
					results[item[0]] = replaced and editor.text == draft
		plugin._template_reset()
		await _frames(3)
	editor.select(3, 0, 3, 2)
	plugin._template_complete()
	results["selection"] = editor.has_selection() and plugin._template_editor == null
	editor.deselect()
	results["released"] = not editor.has_meta("godot_kotlin_template_request") and not editor.has_meta("godot_kotlin_template_answer")

func _run() -> void:
	await _frames(24)
	ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", true)
	var interface := get_editor_interface()
	var scripts := interface.get_script_editor()
	interface.edit_script(load(PATH), 1, 0, false)
	await _frames(12)
	var editor := scripts.get_current_editor().get_base_editor() as CodeEdit
	var original := editor.text
	var profile := OS.get_environment("P0_SOURCE_COMPLETION_PROFILE")
	var limited := profile in ["ungranted", "incomplete"]
	var results := {}
	if profile != "ungranted":
		var parameter := "package test.project\nfun inspect(inputChoice: String): String {\n    return inputCh\n}\n"
		results["parameter"] = await _expect(editor, parameter, 2, "inputCh", [] if limited else ["inputChoice"])
	if profile in ["stock", "gradle"]:
		var reference := "package test.project\nfun projectAction(): String = \"ok\"\nfun use(): () -> String = ::projectAc\n"
		results["reference"] = await _expect(editor, reference, 2, "projectAc", ["projectAction"])
		var direct := "package test.project\nimport sdk.game.launchRoute\nfun inspect(): String = launchR(level = 7)\n"
		results["direct"] = await _expect(editor, direct, 2, "launchR", ["launchRoute"])
	var alias := "package test.project\nimport sdk.game.launchRoute as routeReady\nimport sdk.game.discardRoute as routeWrong\nfun inspect(): String = route(level = 7)\n"
	results["alias"] = await _expect(editor, alias, 3, "route", [] if limited else ["routeReady"])
	if profile == "tab-type":
		editor.cancel_code_completion()
		var path := "res://scripts/chain_base.kt"
		get_editor_interface().edit_script(load(path), 1, 0, false)
		await _frames(8)
		var tab := scripts.get_current_editor()
		var dirty := tab.get_base_editor() as CodeEdit
		var saved := dirty.text
		var edit := "package proof\nfun tabProof(level: Int): String = level.toString()\n"
		var unknown := OS.get_environment("P0_TAB_TYPE") == "ProbeScriptTab"
		print("TAB_TYPE ", tab.get_class(), " path=", scripts.get_current_script().resource_path)
		results["type"] = tab.get_class() == OS.get_environment("P0_TAB_TYPE") and scripts.get_current_script().resource_path == path
		dirty.text = edit
		get_editor_interface().edit_script(load(PATH), 1, 0, false)
		await _frames(8)
		results["dirty"] = path in scripts.get_unsaved_files() and scripts.get_current_editor().get_base_editor() == editor
		var draft := "package game\nimport proof.tabProof as tabProbe\nfun inspect(): String = tabPro(level = 7)\n"
		results["completion"] = await _expect(editor, draft, 2, "tabPro", [] if unknown else ["tabProbe"])
		var dispatched := FileAccess.file_exists(OS.get_environment("P0_SOURCE_COMPLETION_GATE").get_basename() + ".dispatch")
		print("TAB_REQUEST dispatched=", dispatched, " options=", JSON.stringify(_options(editor)))
		results["dispatch"] = dispatched != unknown
		results["preserved"] = dirty.text == edit and path in scripts.get_unsaved_files() and editor.text == draft
		editor.cancel_code_completion()
		dirty.text = saved
		dirty.tag_saved_version()
		results["closed"] = scripts.close_file(path) == OK
		await _frames(5)
		results["recovered"] = await _expect(editor, alias, 3, "route", ["routeReady"])
	if profile == "helper-budget":
		await _helper_budget(editor, results)
	if profile == "script-tail":
		await _script_tail(editor, results)
	if profile == "script-keys":
		await _script_keys(editor, results)
	if profile == "script-template":
		await _script_template(editor, results)
	if profile == "helper-self":
		await _helper_self(editor, results)
	if profile in ["dirty-pair", "helper-pair"]:
		await _dirty_pair(scripts, editor, results, profile == "helper-pair")
	if profile == "gradle":
		var old_source := "package test.project\nimport sdk.game.launchRoute as ceremonyReady\nimport sdk.game.launchText as ceremonyChanged\nfun inspect(): String = ceremony(level = 7)\n"
		var gate := OS.get_environment("P0_SOURCE_COMPLETION_GATE")
		_request(editor, old_source, 3, "ceremony")
		var gate_ready := await _until(func(): return FileAccess.file_exists(gate), 16000)
		editor.set_caret_line(0)
		editor.set_caret_column(0)
		var release := FileAccess.open(gate.get_basename() + ".release", FileAccess.WRITE)
		release.store_string("release")
		release.close()
		var finished := await _until(func(): return FileAccess.file_exists(gate.get_basename() + ".finished"), 2000)
		var late := await _until(func(): return "ceremonyReady" in _options(editor), 1700)
		results["caret"] = gate_ready and finished and not late and editor.get_caret_line() == 0 and editor.text == old_source
		var revised := old_source.replace("inspect(): String = ceremony(level = 7)", "inspect(): Int = ceremony(label = \"ok\")")
		results["revision"] = await _expect(editor, revised, 3, "ceremony", ["ceremonyChanged"])
	editor.cancel_code_completion()
	editor.text = original
	await _frames(3)
	editor.tag_saved_version()
	var closed := scripts.close_file(PATH) == OK
	await _frames(3)
	print("SOURCE_ROOT_COMPLETION ", JSON.stringify(results))
	var passed := closed and DisplayServer.get_name() == "headless"
	for result in results.values():
		passed = passed and result
	get_tree().quit(0 if passed else 1)
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", action="append", choices=WORKFLOWS)
    parser.add_argument("--log-dir", type=Path, default=probe.ROOT / "logs/development")
    parser.add_argument("--host", type=Path, default=probe.ROOT / "binding/compiler-tools/editor-completion/host.py")
    parser.add_argument("--tab-host", type=Path)
    parser.add_argument("--tab-control", action="store_true", help="Expect a standard tab in the unmodified local host")
    args = parser.parse_args()
    if args.tab_control and not args.tab_host:
        parser.error("--tab-control requires --tab-host")
    if args.tab_host and args.case != ["tab-type"]:
        parser.error("--tab-host requires --case tab-type")
    args.log_dir.mkdir(parents=True, exist_ok=True)
    records = []
    with tempfile.TemporaryDirectory(prefix="godot-kotlin-source-roots-") as directory:
        scratch = Path(directory).resolve()
        app = scratch / "Godot.app"
        subprocess.run(["cp", "-cR", probe.ROOT / "tools/Godot.app", app], check=True)
        if args.tab_host:
            shutil.copy2(args.tab_host, app / "Contents/MacOS/Godot")
        (scratch / "_sc_").touch()
        # A driver parse failure otherwise leaves the editor waiting until timeout.
        driver = scratch / "source_completion.gd"
        driver.write_text(DRIVER)
        subprocess.run([app / "Contents/MacOS/Godot", "--headless", "--check-only", "--script", driver],
                       cwd=scratch, check=True, timeout=20)
        wrapper = scratch / "host-gate.py"
        wrapper.write_text(GATE)
        wrapper.chmod(0o755)
        for profile in args.case or WORKFLOWS:
            project = scratch / profile
            probe.prepare_analysis_project(project)
            (project / "addons/kotlin-editor-probe/probe.gd").write_text(DRIVER)
            target = project / "scripts/debug_store.kt"
            before = hashlib.sha256(target.read_bytes()).hexdigest()
            env = {key: value for key, value in os.environ.items() if not key.startswith("GODOT_KOTLIN_COMPLETION_")}
            env.update(P0_SOURCE_COMPLETION_PROFILE=profile,
                       P0_SOURCE_COMPLETION_GATE=str(scratch / (profile + ".gate")),
                       P0_SOURCE_COMPLETION_REAL_HOST=str(args.host.resolve()),
                       GODOT_KOTLIN_COMPLETION_HOST=str(wrapper),
                       GODOT_KOTLIN_COMPLETION_BUILD_DIR=str(probe.ROOT / "binding/build"))
            root = project / "scripts"
            if profile == "gradle":
                root = project / "src-extra"
                (project / ".godot/kotlin-source-roots.txt").write_text(
                    "godot-kotlin-source-roots-v1\nCOMPILATION\tmain\nsrc-extra\n")
            if profile == "incomplete":
                external = [scratch / f"incomplete-external-{index}" for index in range(9)]
                for directory in external:
                    directory.mkdir()
                env.update(GODOT_KOTLIN_COMPLETION_EXTERNAL_PROJECT=str(project),
                           GODOT_KOTLIN_COMPLETION_EXTERNAL_SOURCE_ROOTS=os.pathsep.join(map(str, external)))
            if profile in ("workspace", "ungranted"):
                root = scratch / (profile + "-src")
                env.update(GODOT_KOTLIN_COMPLETION_EXTERNAL_SOURCE_ROOTS=str(root),
                           GODOT_KOTLIN_COMPLETION_EXTERNAL_PROJECT=str(project if profile == "workspace" else scratch))
            root.mkdir(exist_ok=True)
            (root / "Tools.kt").write_text(TOOLS)
            if profile in ("helper-pair", "helper-self", "helper-budget", "script-template", "script-keys", "script-tail"):
                cfg = project / "project.godot"
                cfg.write_text(cfg.read_text().replace("PackedStringArray(", 'PackedStringArray("res://addons/godot-kotlin/plugin.cfg", '))
                (root / "Helper.kt").write_text("package sdk.pair\nfun firstRoute(level: String): String = level\nfun diskRoute(level: Int): String = level.toString()\n")
            if profile in ("helper-self", "script-template"):
                noise = "".join(f"fun describeOther{i}() = {i}\nval heroNickOther{i} = {i}\n" for i in range(10))
                (root / "Helpers.kt").write_text("package helpers\nval String.playerNickname: String get() = this\n"
                                                 "fun String.describePlayer() = this\n" + noise)
            if profile == "helper-budget":
                names = "animation_store api_store array_store bind_store chain_base chain_child chain_middle callable_store".split()
                for name in names:
                    (root / (name + ".kt")).write_text(f"package sdk.budget\nfun disk_{name}() = 1\n")
                env["P0_BUDGET_TABS"] = ",".join(f"res://scripts/{name}.kt" for name in names)
            if profile == "tab-type":
                env["P0_TAB_TYPE"] = "ProbeScriptTab" if args.tab_host and not args.tab_control else "ScriptTextEditor"
            if profile in ("dirty-pair", "tab-type"):
                shutil.copy2(probe.ROOT / "test-project/scripts/chain_base.kt", root)
            inputs = {path: path.read_bytes() for path in root.glob("*.kt")}
            result = subprocess.run([app / "Contents/MacOS/Godot", "--headless", "--editor", "--max-fps", "60", "--path", project],
                                    env=env, capture_output=True, text=True, timeout=345 if os.environ.get("GITHUB_ACTIONS") == "true" else 115)
            output = result.stdout + result.stderr
            log = args.log_dir / f"editor-source-root-completion-{profile}.log"
            log.write_text(output + f"\n[exit {result.returncode}]\n")
            reports = [json.loads(line.split(" ", 1)[1]) for line in output.splitlines()
                       if line.startswith("SOURCE_ROOT_COMPLETION ")]
            clean = hashlib.sha256(target.read_bytes()).hexdigest() == before
            clean = clean and all(path.read_bytes() == data for path, data in inputs.items())
            errors = [line for line in output.splitlines() if "ERROR:" in line or "leaked at exit" in line]
            passed = (result.returncode == 0 and len(reports) == 1 and set(reports[0]) == WORKFLOWS[profile]
                      and all(reports[0].values()) and clean and not errors)
            records.append({"profile": profile, "passed": passed, "editor_exit": result.returncode,
                            "disk_preserved": clean, "workflows": reports, "log": log.name})
            print(f"SOURCE_ROOT_COMPLETION profile={profile} passed={passed} outcomes={reports}", flush=True)
    passed = all(row["passed"] for row in records)
    (args.log_dir / "editor-source-root-completion.json").write_text(
        json.dumps({"passed": passed, "records": records}, indent=2) + "\n")
    return not passed


if __name__ == "__main__":
    raise SystemExit(main())
