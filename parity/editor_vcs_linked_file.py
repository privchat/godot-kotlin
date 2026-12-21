#!/usr/bin/env python3
"""Exercise verified different-tree Pull from Godot's linked worktree menu."""

import argparse
import hashlib
import json
import os
import time
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from xml.sax.saxutils import quoteattr

from editor_vcs import ROOT, git, prepare, run
from editor_vcs_buffer_panel import ADDON, PROJECT

sys.path.insert(0, str(ROOT))
from linked_pull_recovery import (
    EXPANDED_SCHEMA, EXPANDED_FILE_LIMIT, EXPANDED_PARENT_LIMIT, LARGER_FILE_LIMIT,
    LARGER_PARENT_LIMIT, LARGER_SCHEMA, MAX_EXPANDED_PAYLOAD, journal_files,
)

PROBE = r'''@tool
extends EditorPlugin

const PREVIEW := "Preview Linked Git Pull"
const APPLY := "Verify and Apply Linked Git Files"
const APPLY_EXPANDED := "Verify and Apply Expanded Linked Git Files"
const APPLY_LARGER := "Verify and Apply Larger Linked Git Files"

func _enter_tree() -> void:
	_run.call_deferred()

func _action(label: String, invoke: bool = false) -> bool:
	for child in EditorInterface.get_base_control().find_children("*", "PopupMenu", true, false):
		var menu := child as PopupMenu
		for index in menu.item_count:
			if menu.get_item_text(index) == label:
				if invoke:
					menu.index_pressed.emit(index)
				return true
	return false

func _open_buffer(path: String) -> CodeEdit:
	var script: Script = load("res://" + path)
	if script == null:
		return null
	EditorInterface.edit_script(script, 0, 0, false)
	var tab := EditorInterface.get_script_editor().get_current_editor()
	return tab.get_base_editor() as CodeEdit if tab != null else null

func _open_text(path: String) -> CodeEdit:
	var editor := EditorInterface.get_script_editor()
	for control in EditorInterface.get_base_control().find_children("*", "", true, false):
		if not control.has_signal(&"result_selected"):
			continue
		for connection in control.get_signal_connection_list(&"result_selected"):
			if connection.callable.get_object() == editor:
				control.emit_signal(&"result_selected", "res://" + path, 1, 0, 0)
				var tab := editor.get_current_editor()
				return tab.get_base_editor() as CodeEdit if tab != null else null
	return null

func _verify_unsaved_history(reader: CodeEdit, saved: String, draft: String, undone_draft: String,
		version: int, late: bool) -> bool:
	var kept: bool
	if late:
		kept = reader.text.contains("late user draft C") and reader.has_undo()
		reader.undo()
		kept = kept and reader.text == draft and reader.has_redo()
		reader.redo()
		kept = kept and reader.text.contains("late user draft C")
		reader.undo()
	else:
		kept = reader.text == draft and reader.has_undo() and reader.has_redo() \
			and reader.get_version() == version and reader.get_version() != reader.get_saved_version()
		reader.redo()
		kept = kept and reader.text == undone_draft and reader.has_undo()
		reader.undo()
		kept = kept and reader.text == draft and reader.has_redo()
	reader.undo()
	kept = kept and reader.text == saved and reader.get_version() == reader.get_saved_version()
	reader.redo()
	return kept and reader.text == draft

func _run() -> void:
	for frame in 15:
		await get_tree().process_frame
	EditorInterface.set_plugin_enabled("kotlin-buffer-diff", true)
	var facts: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://commits.json"))
	var mode: String = facts.mode
	var test_managed_build := mode.ends_with("-build-active-reader")
	var failed_managed_build := mode.ends_with("-failed-build-active-reader")
	var clean_managed_build := "-clean-failed-build-" in mode
	var managed_reader: Node
	var reader_assembly_epoch := 0
	var reader_runtime_id := 0
	var leaf: String = facts.leaf
	var code: CodeEdit
	var target: CodeEdit
	var second: CodeEdit
	var reader: CodeEdit
	var reader_original := ""
	var document_filter: LineEdit
	const filtered_query := "no-matching-document-zzzz"
	var script: Script
	var json_asset: JSON
	var json_old_text := ""
	var targeted_json := mode.begins_with("tab-json-local-")
	var manual_only := "-no-auto-" in mode
	var pristine_reader := "-pristine-active-reader" in mode
	var help_reader := "-help-active-reader" in mode
	var help_switch := help_reader and mode.ends_with("-switch-help")
	var help_tabs: TabContainer
	var help_view: Control
	var help_scroll: ScrollBar
	var help_value := 0.0
	var late_json_target := mode == "tab-json-local-late-target" or "-late-target-" in mode
	if manual_only:
		EditorInterface.get_editor_settings().set_setting("text_editor/behavior/files/auto_reload_scripts_on_external_change", false)
	var targeted_kotlin := mode.begins_with("tab-kt-local-")
	var targeted_csharp := mode.begins_with("tab-cs-local-")
	var mixed_local := mode.begins_with("tab-kt-local-mixed") or mode.begins_with("tab-cs-local-mixed")
	var active_reader := "-active-reader" in mode
	var active_reader_switch := mode.ends_with("-active-reader-switch")
	var unsaved_reader := "-unsaved-active-reader" in mode or "-invalid-draft" in mode
	var unsaved_late := mode.ends_with("-unsaved-active-reader-late")
	var unsaved_late_disk := mode.ends_with("-unsaved-active-reader-disk")
	const late_reader_disk := "late external bytes\n"
	var reader_unsaved := ""
	var reader_redo := ""
	var reader_caret := Vector2i.ZERO
	var config_reader := mode.begins_with("tab-json-local-batch-config-")
	var config_late_disk := config_reader and mode.ends_with("-late-disk")
	var config_resource: Resource
	var embedded_reader := "-builtin-unsaved-active-reader" in mode
	var embedded_late_scene := embedded_reader and mode.ends_with("-late-scene")
	var embedded_saved_cache := embedded_reader and mode.ends_with("-saved-cache")
	var embedded_cache_race := embedded_reader and mode.ends_with("-late-cache")
	var embedded_script: GDScript
	const embedded_scene_path := "res://offline.tscn"
	const embedded_late_bytes := "; late scene edit\n"
	var embedded_scene_text := ""
	var json_history_reader := mode.begins_with("tab-json-local-batch-json-")
	var json_draft_cached := mode.ends_with("-cache-draft")
	var json_invalid_draft := "-invalid-draft" in mode
	var json_data_reset := mode.ends_with("-invalid-draft")
	var json_reader_before_history := ""
	var json_data_before_history: Variant
	var json_error_before_history := ""
	var json_line_before_history := -1
	var late_json_draft := ""
	var json_history_resource: JSON
	var native_kotlin_reader := mode.contains("-native-kotlin-")
	var native_csharp_reader := mode.contains("-native-csharp-")
	var native_gdscript_reader := mode.contains("-native-gdscript-")
	var native_reader := native_kotlin_reader or native_csharp_reader or native_gdscript_reader
	var native_late_disk := native_reader and (mode.ends_with("-late-disk") or unsaved_late_disk)
	const late_native_edit := "// late disk edit\n"
	var script_reader := native_reader or ((mixed_local or targeted_csharp) and not unsaved_reader)
	var native_reader_script: Script
	var native_cached_source := ""
	var reader_path := String(facts.native_reader) if native_reader else ("unrelated.gd" if script_reader else "unrelated.txt")
	if json_history_reader:
		reader_path = "unrelated.json"
	if config_reader:
		reader_path = "unrelated.yaml" if unsaved_reader else "unrelated.cfg"
	var prior_reader_text := "extends Node\n# older saved text\n" if script_reader else "older saved text\n"
	var extra_tabs: Dictionary = {}
	var original_runtime_id := 0
	var original_assembly_epoch := 0
	var batch_json := mode.begins_with("tab-json-local-batch")
	var second_json: JSON
	var second_target_id := 0
	const second_json_path := "res://profiles/stats.json"
	var original_target_id := 0
	var reader_version := 0
	var live_script: Node
	var attached_script: Script
	var attached_original := ""
	var kotlin_script := mode.begins_with("tab-kt-")
	var csharp_script := mode.begins_with("tab-cs-")
	var scene_script := mode.begins_with("tab-gd-scene")
	var filtered_kotlin_scene := mode.begins_with("tab-kt-local-csharp-scene-")
	var filtered_scene := filtered_kotlin_scene or mode.begins_with("tab-cs-local-kotlin-scene-")
	var filtered_scene_json := filtered_scene and "-json-" in mode
	var filtered_scene_redo := filtered_scene and "-redo-" in mode
	var attached_path: String = facts.get("attached_path", "attached.gd")
	var marked_suffix := ("//" if attached_path.ends_with(".kt") or attached_path.ends_with(".cs") else "#") + " unrelated in-memory witness\n"
	if scene_script or filtered_scene:
		if filtered_scene:
			EditorInterface.get_editor_settings().set_setting("text_editor/behavior/files/open_dominant_script_on_scene_change", false)
			ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", true)
		EditorInterface.open_scene_from_path("res://scope_scene.tscn")
		await get_tree().process_frame
		var scene := EditorInterface.get_edited_scene_root()
		var unrelated := scene.get_node_or_null("Independent") if scene != null else null
		attached_script = unrelated.get_script() as Script if unrelated != null else null
		if attached_script == null:
			get_tree().quit(17)
			return
		attached_original = attached_script.source_code
	if mode.begins_with("tab-"):
		if mode.begins_with("tab-gd-"):
			script = load("res://" + leaf) as GDScript
			target = _open_buffer(leaf)
			live_script = script.call("new") as Node if script != null else null
			if live_script == null or live_script.call("revision") != 1:
				get_tree().quit(12)
				return
		elif csharp_script:
			var settings := EditorInterface.get_editor_settings()
			settings.set_setting("dotnet/editor/external_editor", 0)
			settings.set_setting("text_editor/external/use_external_editor", false)
			script = load("res://" + leaf) as Script
			target = _open_buffer(leaf)
			if script == null or script.get_class() != "CSharpScript" or not ClassDB.class_exists(&"CSharpScript"):
				get_tree().quit(22)
				return
			if targeted_csharp:
				live_script = Node.new()
				live_script.set_script(script)
				if not live_script.has_method("Revision") or live_script.call("Revision") != 1:
					live_script.free()
					get_tree().quit(40)
					return
				original_assembly_epoch = live_script.call("AssemblyEpoch")
				if original_assembly_epoch <= 0:
					live_script.free()
					get_tree().quit(41)
					return
		elif mode.begins_with("tab-json-"):
			json_asset = load("res://" + leaf) as JSON
			if json_asset != null:
				EditorInterface.edit_resource(json_asset)
				var tab := EditorInterface.get_script_editor().get_current_editor()
				if tab != null and tab.get_class() == "TextEditor":
					target = tab.get_base_editor() as CodeEdit
				json_old_text = json_asset.get_parsed_text()
		elif kotlin_script:
			script = load("res://" + leaf) as Script
			target = _open_buffer(leaf)
			live_script = script.call("new") as Node if script != null else null
			if live_script == null or live_script.call("kotlin_state") != "script=KotlinResourcePickerProbe":
				get_tree().quit(15)
				return
			if script.has_method(&"kotlin_compiled_source_digest"):
				var compiled: String = script.call(&"kotlin_compiled_source_digest", "res://" + leaf)
				var wrong_path: String = script.call(&"kotlin_compiled_source_digest", "res://wrong.kt")
				if compiled.length() != 64 or not wrong_path.is_empty() or (compiled == facts.incoming_sha) == (mode in ["tab-kt-mismatch", "tab-kt-local-mismatch"]):
					get_tree().quit(16)
					return
		else:
			target = _open_text("unrelated.txt" if mode == "tab-unrelated" else leaf)
		if target == null:
			get_tree().quit(8)
			return
		if targeted_json or targeted_kotlin or targeted_csharp:
			if (targeted_json and json_asset == null) or target.has_undo() or target.has_redo():
				get_tree().quit(24)
				return
			original_target_id = target.get_instance_id()
			if targeted_kotlin or targeted_csharp:
				original_runtime_id = live_script.get_instance_id()
			target.set_caret_column(3)
			if mode == "tab-json-local-target-history":
				target.text = '{"version":0}\n'
				target.text = json_old_text
				target.tag_saved_version()
			if targeted_csharp and mode == "tab-cs-local-target-history":
				target.text = "// existing target history\n" + target.text
				target.undo()
				target.tag_saved_version()
			if mixed_local or (filtered_scene and (not filtered_kotlin_scene or filtered_scene_json)):
				var extras := ["res://scripts/button_virtuals.kt", second_json_path]
				if filtered_scene:
					extras = [second_json_path] if filtered_scene_json else ["res://Neighbor.cs"]
				for path in extras:
					var resource: Resource = load(path)
					if resource is Script:
						EditorInterface.edit_script(resource, -1, 0, false)
					elif resource is JSON:
						EditorInterface.edit_resource(resource)
					var shown := EditorInterface.get_script_editor().get_current_editor()
					var control := shown.get_base_editor() as CodeEdit if shown != null else null
					if control == null or control == target or control.has_undo() or control.has_redo():
						get_tree().quit(39)
						return
					control.set_caret_column(4)
					extra_tabs[path] = [resource, control.get_instance_id(), control.text]
					if filtered_scene_redo:
						control.insert_text_at_caret("pending C# redo")
						control.undo()
						if not control.has_redo():
							get_tree().quit(53)
							return
			if batch_json:
				second_json = load(second_json_path) as JSON
				if second_json == null:
					get_tree().quit(28)
					return
				EditorInterface.edit_resource(second_json)
				var other := EditorInterface.get_script_editor().get_current_editor()
				second = other.get_base_editor() as CodeEdit if other != null else null
				if second == null or second == target or second.has_undo() or second.has_redo():
					get_tree().quit(29)
					return
				second_target_id = second.get_instance_id()
				second.set_caret_column(5)
			if embedded_reader:
				var packed := load(embedded_scene_path) as PackedScene
				var instance := packed.instantiate() if packed != null else null
				embedded_script = instance.get_script() as GDScript if instance != null else null
				if embedded_script == null or not embedded_script.is_built_in():
					get_tree().quit(55)
					return
				EditorInterface.edit_script(embedded_script, -1, 0, false)
				instance.free()
				var current := EditorInterface.get_script_editor().get_current_editor()
				reader = current.get_base_editor() as CodeEdit if current != null else null
				reader_path = embedded_script.resource_path.trim_prefix("res://")
				embedded_scene_text = FileAccess.get_file_as_string(embedded_scene_path)
				prior_reader_text = "# earlier embedded draft\n" + embedded_script.source_code
			elif json_history_reader:
				json_history_resource = load("res://" + reader_path) as JSON
				if json_history_resource == null:
					get_tree().quit(51)
					return
				EditorInterface.edit_resource(json_history_resource)
				var current := EditorInterface.get_script_editor().get_current_editor()
				reader = current.get_base_editor() as CodeEdit if current != null else null
				prior_reader_text = '{"reader":"older saved text"}\n'
			else:
				reader = _open_buffer(reader_path) if script_reader else _open_text(reader_path)
			if reader == null or reader == target:
				get_tree().quit(25)
				return
			reader_original = reader.text
			if config_reader:
				config_resource = ResourceLoader.get_cached_ref("res://" + reader_path)
				if config_resource == null or config_resource.get_class() != "TextFile":
					get_tree().quit(54)
					return
			if native_reader:
				prior_reader_text = ("# " if native_gdscript_reader else "// ") + "older saved text\n" + reader_original
				native_reader_script = ResourceLoader.get_cached_ref("res://" + reader_path) as Script
				if native_reader_script == null:
					get_tree().quit(44)
					return
				if test_managed_build:
					managed_reader = Node.new()
					managed_reader.set_script(native_reader_script)
					if not managed_reader.has_method("AssemblyEpoch"):
						get_tree().quit(45)
						return
					reader_assembly_epoch = managed_reader.call("AssemblyEpoch")
					reader_runtime_id = managed_reader.get_instance_id()
			if not pristine_reader:
				reader.text = prior_reader_text
				reader.text = reader_original
				reader.tag_saved_version()
				reader.set_caret_column(4)
				reader.insert_text_at_caret("older draft")
				reader.undo()
				if reader.text != reader_original or not reader.has_undo() or not reader.has_redo():
					get_tree().quit(26)
					return
			else:
				reader.set_caret_column(4)
			if unsaved_reader:
				if native_reader or embedded_reader:
					reader.set_caret_line(0)
					reader.set_caret_column(0)
				if json_history_reader:
					reader.set_caret_column(reader.get_line(0).length() if json_data_reset else (0 if json_invalid_draft else 12))
				reader.begin_complex_operation()
				var draft_prefix := "# " if native_gdscript_reader or embedded_reader else "// "
				reader.insert_text_at_caret(draft_prefix + "unrelated draft A \n" if native_reader or embedded_reader else "unrelated draft A ")
				reader.end_complex_operation()
				reader_unsaved = reader.text
				reader.begin_complex_operation()
				reader.insert_text_at_caret(draft_prefix + "unrelated redo B \n" if native_reader or embedded_reader else "unrelated redo B ")
				reader.end_complex_operation()
				reader_redo = reader.text
				reader.undo()
				if reader.text != reader_unsaved or reader.get_version() == reader.get_saved_version() \
						or not reader.has_undo() or not reader.has_redo():
					get_tree().quit(43)
					return
			reader_version = reader.get_version()
			if embedded_reader:
				if embedded_saved_cache or embedded_cache_race:
					var native_saved := embedded_script.source_code == reader_original and embedded_script.source_code != reader_unsaved
					print("VCS_LINKED_EMBEDDED_CACHE case=", mode, " cached_saved=", native_saved)
					if not native_saved:
						get_tree().quit(56)
						return
				else:
					embedded_script.source_code = reader_unsaved
			if json_history_reader and unsaved_reader:
				var initial_cache := reader_unsaved if json_draft_cached else reader_original
				var expected_cache_status := ERR_PARSE_ERROR if json_invalid_draft and json_draft_cached else OK
				if json_history_resource.parse(initial_cache, true) != expected_cache_status:
					get_tree().quit(52)
					return
			if native_reader and unsaved_reader:
				if mode.ends_with("-cache-draft"):
					native_reader_script.source_code = reader_unsaved
				native_cached_source = native_reader_script.source_code
			reader_caret = Vector2i(reader.get_caret_column(), reader.get_caret_line())
			# A global scan of this same-byte retime loses the unrelated redo branch.
			var disk_path := embedded_scene_path if embedded_reader else "res://" + reader_path
			var same_text := FileAccess.open(disk_path, FileAccess.READ_WRITE if native_reader or json_history_reader or manual_only or config_reader else FileAccess.WRITE)
			same_text.store_string(embedded_scene_text if embedded_reader else reader_original)
			same_text.close()
			if not active_reader:
				if targeted_kotlin or targeted_csharp:
					EditorInterface.edit_script(script, -1, 0, false)
				else:
					EditorInterface.edit_resource(json_asset)
			var expected_active := reader if active_reader else target
			var scripts := EditorInterface.get_script_editor()
			if scripts.get_current_editor().get_base_editor() != expected_active:
				get_tree().quit(27)
				return
			if help_reader:
				help_tabs = scripts.get_current_editor().get_parent() as TabContainer
				scripts.goto_help("class_name:Node")
				for frame in 10:
					await get_tree().process_frame
				help_view = help_tabs.get_current_tab_control() if help_tabs != null else null
				if help_view == null or help_view.get_class() != "EditorHelp" or scripts.get_current_editor() != null:
					get_tree().quit(56)
					return
				for node in help_view.find_children("*", "RichTextLabel", true, false):
					help_scroll = (node as RichTextLabel).get_v_scroll_bar()
					break
				if help_scroll == null or help_scroll.max_value - help_scroll.page < 16:
					get_tree().quit(57)
					return
				# Wait for asynchronous documentation layout and deferred anchor scrolling.
				var stable_frames := 0
				var previous_max := -1.0
				var until := Time.get_ticks_msec() + 5000
				while stable_frames < 5 and Time.get_ticks_msec() < until:
					await get_tree().process_frame
					if help_scroll.max_value != previous_max or help_scroll.value != 16:
						previous_max = help_scroll.max_value
						help_scroll.value = 16
						stable_frames = 0
					else:
						stable_frames += 1
				if stable_frames < 5:
					get_tree().quit(58)
					return
				help_value = help_scroll.value
		if mode.begins_with("tab-reader-"):
			reader = _open_text("unrelated.txt")
			if reader == null or reader == target:
				get_tree().quit(23)
				return
			reader_original = reader.text
			reader.set_caret_column(4)
			if mode == "tab-reader-retime":
				var same_text := FileAccess.open("res://unrelated.txt", FileAccess.WRITE)
				same_text.store_string(reader_original)
				same_text.close()
			elif mode == "tab-reader-redo":
				reader.insert_text_at_caret("draft")
				reader.undo()
			elif mode == "tab-reader-undo":
				reader.text = "older saved text\n"
				reader.text = reader_original
				reader.tag_saved_version()
		if mode == "tab-global-redo-boundary":
			var unrelated_tab := _open_text("unrelated.txt")
			if unrelated_tab == null or unrelated_tab == target:
				get_tree().quit(19)
				return
			var old_text := unrelated_tab.text
			unrelated_tab.insert_text_at_caret("discarded draft")
			unrelated_tab.undo()
			var redo_before := unrelated_tab.has_redo() and unrelated_tab.text == old_text \
				and unrelated_tab.get_version() == unrelated_tab.get_saved_version()
			var disk := FileAccess.open("res://unrelated.txt", FileAccess.WRITE)
			disk.store_string(old_text)
			disk.close()
			EditorInterface.get_script_editor().reload_open_files()
			var outcome := redo_before and not unrelated_tab.has_redo() and unrelated_tab.text == old_text
			print("VCS_GLOBAL_RELOAD_SAME_BYTES unrelated_redo_before=", redo_before, " unrelated_redo_after=", unrelated_tab.has_redo())
			EditorInterface.set_plugin_enabled("kotlin-buffer-diff", false)
			await get_tree().process_frame
			print("VCS_LINKED_FILE case=", mode, " outcome=", outcome, " undo=true cleanup=true ok=", outcome)
			get_tree().quit(int(not outcome))
			return
		if mode == "tab-multi":
			second = _open_text("docs/notes.txt")
			if second == null or second == target:
				get_tree().quit(10)
				return
		if mode == "tab-filtered" or "-gdscript-filtered-" in mode:
			for filter in EditorInterface.get_script_editor().find_children("*", "LineEdit", true, false):
				if filter.get_parent().get_class() == "DocumentList":
					document_filter = filter
					filter.text = filtered_query
					filter.caret_column = 5
					filter.select(2, 7)
					filter.text_changed.emit(filter.text)
			if document_filter == null:
				get_tree().quit(57)
				return
		if mode in ["tab-gd-undo", "tab-kt-undo", "tab-cs-undo"]:
			var previous := target.text
			target.text = ("// prior saved history\n" if kotlin_script or csharp_script else "# prior saved history\n") + previous
			target.text = previous
			target.tag_saved_version()
			if not target.has_undo() or target.has_redo() or script.source_code != previous:
				get_tree().quit(13)
				return
		if mode == "tab-json-undo":
			target.text = '{"version":0}\n'
			target.text = json_old_text
			target.tag_saved_version()
			if not target.has_undo() or target.has_redo():
				get_tree().quit(20)
				return
		if mode == "tab-undo":
			target.text = "older draft\n"
			target.text = "original notes\n"
			target.tag_saved_version()
			if not target.has_undo() or target.has_redo():
				get_tree().quit(11)
				return
		if mode in ["tab-redo", "tab-gd-redo", "tab-kt-redo", "tab-json-redo", "tab-cs-redo"]:
			target.insert_text_at_caret("draft")
			target.undo()
		if mode == "tab-unrelated":
			code = target
		elif mode == "tab-builtin-dirty":
			var scene: PackedScene = load("res://offline.tscn")
			var node := scene.instantiate()
			EditorInterface.edit_script(node.get_script(), 0, 0, false)
			code = EditorInterface.get_script_editor().get_current_editor().get_base_editor() as CodeEdit
			node.free()
			if code == null:
				get_tree().quit(9)
				return
		elif mode == "tab-other-dirty":
			code = _open_buffer("unrelated.gd")
			if code == null:
				get_tree().quit(9)
				return
	if scene_script or filtered_scene:
		var scene := EditorInterface.get_edited_scene_root()
		if scene_script and scene.get_script() != script:
			get_tree().quit(18)
			return
		# Same bytes on disk with a new modification time. The unrelated resource has
		# an in-memory override so an unexpected external-editor reload is observable.
		attached_script.source_code = attached_original + marked_suffix
		var disk := FileAccess.open("res://" + attached_path, FileAccess.WRITE)
		disk.store_string(attached_original)
		disk.close()
		EditorInterface.get_editor_settings().set_setting("text_editor/external/use_external_editor", mode == "tab-gd-scene-external")
		if filtered_kotlin_scene:
			EditorInterface.get_editor_settings().set_setting("dotnet/editor/external_editor", 1)
		elif filtered_scene:
			ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", false)
	var original := ""
	var drafted := ""
	if mode in ["apply", "mixed", "deep-set", "deep-mixed", "deep-large-mixed", "open", "open-batch", "deep-open",
			"expanded-max", "expanded-open", "larger-max", "larger-open", "larger-case-rename", "larger-unicode-rename", "larger-case-rename-open", "larger-new-dir"]:
		code = _open_buffer(leaf if mode in ["open", "open-batch", "deep-open", "expanded-open", "larger-open", "larger-case-rename-open"] else "unrelated.gd")
		if code == null:
			get_tree().quit(2)
			return
	if code != null:
		original = code.text
		code.set_caret_line(0)
		code.set_caret_column(0)
		code.insert_text_at_caret("# unsaved draft\n")
		drafted = code.text
	var base := EditorInterface.get_base_control()
	if not _action(PREVIEW, true):
		get_tree().quit(3)
		return
	var preview := base.find_child("KotlinGitPullPreview", true, false) as ConfirmationDialog
	var input := preview.find_child("KotlinGitTrackerInput", true, false) as LineEdit
	input.text = "refs/remotes/origin/linked"
	preview.get_ok_button().pressed.emit()
	var apply_menu: String = facts.apply_menu
	if not _action(apply_menu, true):
		print("VCS_LINKED_FILE_MISSING_ACTION ", apply_menu)
		get_tree().quit(4)
		return
	var panel := base.find_child("KotlinGitBufferDiff", true, false) as TextEdit
	var dialog := base.find_child("KotlinGitApplyFile", true, false) as ConfirmationDialog
	var outcome := false
	var expected: String = facts.expected
	if mode == "tab-cs-local-no-auto-oversized":
		var exposed := dialog != null and dialog.visible
		if exposed:
			dialog.get_ok_button().pressed.emit()
		var disk_sha := FileAccess.get_sha256("res://" + leaf)
		print("VCS_LINKED_SCOPED_OVERSIZED preview_exposed=", exposed,
			" published=", disk_sha == facts.incoming_sha, " tab_stale=", target.text.sha256_text() != disk_sha)
	if bool(facts.refused):
		outcome = dialog == null and expected in panel.text
	elif dialog != null and dialog.visible and dialog.title == apply_menu and str(facts.new) in dialog.dialog_text:
		var paths := dialog.find_child("KotlinGitApplyPaths", true, false) as TextEdit
		var selection_ok := paths != null and not paths.editable and paths.text.split("\n").size() == int(facts.changes.size())
		if mode == "larger-retain-last-dir":
			selection_ok = selection_ok and not "Remove directory" in dialog.dialog_text
		elif mode in ["larger-new-dir", "larger-mixed-new-dir", "larger-multi-new-dir"]:
			selection_ok = selection_ok and "Create directory: levels" in dialog.dialog_text
			if mode == "larger-multi-new-dir":
				selection_ok = selection_ok and "Create directory: quests" in dialog.dialog_text
		elif mode == "larger-missing-parent":
			selection_ok = selection_ok and "Create directory: empty" in dialog.dialog_text
		elif mode == "larger-mixed-nested-dir":
			selection_ok = selection_ok and "Create directory: outer" in dialog.dialog_text and "Create directory: stable/sub" in dialog.dialog_text
		for change: String in facts.changes:
			selection_ok = selection_ok and change in paths.text
		if mode == "larger-folded-batch":
			selection_ok = selection_ok and "Delete assets/shirt.gd\nAdd assets/Shirt.gd" in paths.text
			selection_ok = selection_ok and "Delete maps/Café.txt\nAdd maps/Café.txt" in paths.text
		if mode == "cancel":
			dialog.get_cancel_button().pressed.emit()
			await get_tree().process_frame
			outcome = selection_ok and not dialog.visible
		else:
			if mode in ["late-open", "expanded-late-open"]:
				code = _open_buffer(leaf)
				if code == null:
					get_tree().quit(5)
					return
				original = code.text
				code.set_caret_line(0)
				code.set_caret_column(0)
				code.insert_text_at_caret("# unsaved draft\n")
				drafted = code.text
			elif mode in ["late-disk", "deep-late-disk", "expanded-late-disk"]:
				var file := FileAccess.open("res://" + leaf, FileAccess.WRITE)
				file.store_string("outside editor\n")
				file.close()
			if mode == "tab-json-late-data":
				json_asset.data["version"] = 99
			if json_history_reader and mode.ends_with("-late-cache"):
				json_history_resource.data["reader"] = "concurrent cached data"
			if late_json_target:
				target.insert_text_at_caret("unsaved JSON draft")
			if mode == "tab-kt-local-late-edit":
				target.insert_text_at_caret("unsaved Kotlin draft")
			if mode == "tab-kt-local-late-external":
				ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", false)
			if mode == "tab-kt-local-mixed-late-second":
				var changed_tab := instance_from_id(extra_tabs["res://scripts/button_virtuals.kt"][1]) as CodeEdit
				changed_tab.insert_text_at_caret("late Kotlin draft")
			if mode == "tab-cs-local-late-edit":
				target.insert_text_at_caret("late C# source draft")
			if native_reader and mode.ends_with("-late-setting"):
				if native_kotlin_reader:
					ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", false)
				else:
					EditorInterface.get_editor_settings().set_setting("dotnet/editor/external_editor", 1)
			if mode.ends_with("-cache-race"):
				native_reader_script.source_code = reader_original + "// concurrent cached source\n"
				native_cached_source = native_reader_script.source_code
			if embedded_cache_race:
				embedded_script.source_code = reader_original + "# later cached source\n"
			if embedded_late_scene:
				var edited_scene := FileAccess.open(embedded_scene_path, FileAccess.READ_WRITE)
				edited_scene.seek_end()
				edited_scene.store_string(embedded_late_bytes)
				edited_scene.close()
			if native_late_disk or config_late_disk:
				var external_draft := FileAccess.open("res://" + reader_path, FileAccess.READ_WRITE)
				external_draft.seek_end()
				external_draft.store_string(late_native_edit)
				external_draft.close()
			if mode == "tab-json-local-batch-late-second":
				second.insert_text_at_caret("unsaved second JSON draft")
			if mode == "tab-json-local-batch-switch":
				EditorInterface.edit_resource(second_json)
			if active_reader_switch:
				EditorInterface.edit_resource(json_asset)
			if help_switch:
				EditorInterface.get_script_editor().goto_help("class_name:Resource")
				var newer_help := help_tabs.get_current_tab_control()
				if newer_help == help_view or newer_help == null or newer_help.get_class() != "EditorHelp":
					get_tree().quit(58)
					return
				help_view = newer_help
			if unsaved_late_disk and not native_reader:
				var disk := FileAccess.open("res://" + reader_path, FileAccess.WRITE)
				disk.store_string(late_reader_disk)
				disk.close()
			if unsaved_late:
				reader.begin_complex_operation()
				reader.insert_text_at_caret("late user draft C ")
				reader.end_complex_operation()
				if json_history_reader:
					late_json_draft = reader.text
			if mode in ["tab-reader-late-edit", "tab-json-local-late-reader"]:
				reader.insert_text_at_caret("late draft")
			if mode == "tab-cs-late-external":
				EditorInterface.get_editor_settings().set_setting("dotnet/editor/external_editor", 1)
			if mode in ["tab-late-edit", "tab-gd-late-edit", "tab-kt-late-edit", "tab-cs-late-edit"]:
				var edit := "// late edit\n" if kotlin_script or csharp_script else "# late edit\n" if mode == "tab-gd-late-edit" else "late edit "
				target.insert_text_at_caret(edit)
			dialog.get_ok_button().pressed.emit()
			outcome = selection_ok and expected in panel.text
	if mode.begins_with("tab-"):
		await get_tree().process_frame
		while EditorInterface.get_resource_filesystem().is_scanning():
			await get_tree().process_frame
	if (not outcome or embedded_saved_cache or embedded_cache_race) and panel != null:
		print("VCS_LINKED_FILE_OUTPUT ", panel.text)
	if mode in ["tab-replace", "tab-builtin-dirty", "tab-multi", "tab-undo"]:
		outcome = outcome and target.text == "incoming notes\n" and target.get_version() == target.get_saved_version() and not "Verify the open text tab" in panel.text
		if mode == "tab-builtin-dirty":
			outcome = outcome and EditorInterface.get_script_editor().get_current_editor().get_base_editor() == code
		if mode == "tab-undo":
			target.undo()
			outcome = outcome and target.text == "original notes\n" and target.has_undo()
			target.undo()
			outcome = outcome and target.text == "older draft\n" and target.has_redo()
			target.redo()
			outcome = outcome and target.text == "original notes\n" and target.has_redo()
			target.redo()
			outcome = outcome and target.text == "incoming notes\n" and target.get_version() == target.get_saved_version()
		if mode == "tab-multi":
			outcome = outcome and second.text == "incoming second\n" and second.get_version() == second.get_saved_version()
	elif mode == "tab-late-edit":
		outcome = outcome and target.text.begins_with("late edit") and target.has_undo()
		target.undo()
		outcome = outcome and target.text == "original notes\n" and target.has_redo()
	elif mode == "tab-redo":
		outcome = outcome and target.has_redo() and target.text == "original notes\n"
	if targeted_json:
		if json_history_reader:
			json_reader_before_history = json_history_resource.get_parsed_text()
			var data: Variant = json_history_resource.data
			json_data_before_history = data.duplicate(true) if data is Dictionary else data
			json_error_before_history = json_history_resource.get_error_message()
			json_line_before_history = json_history_resource.get_error_line()
		var editor := EditorInterface.get_script_editor()
		var active := editor.get_current_editor()
		var shown := active.get_base_editor() as CodeEdit if active != null else null
		var embedded_cache_after_pull := embedded_script.source_code if embedded_reader else ""
		var active_correct := shown != null and ((shown.get_instance_id() == second_target_id) == (mode == "tab-json-local-batch-switch"))
		if active_reader:
			var kept_caret := unsaved_late or (reader.get_caret_column() == reader_caret.x and reader.get_caret_line() == reader_caret.y)
			active_correct = kept_caret and shown == (target if active_reader_switch else reader)
			if help_reader:
				active_correct = (kept_caret and shown == null and help_tabs.get_current_tab_control() == help_view
					and (help_switch or (help_value > 0 and help_scroll.value == help_value)))
				print("VCS_LINKED_HELP_READER case=", mode, " native_tab_retained=", active_correct,
					" scroll_retained=", not help_switch and help_scroll.value == help_value)
			print("VCS_LINKED_ACTIVE_READER case=", mode, " retained=", active_correct)
			EditorInterface.edit_resource(json_asset)
			shown = editor.get_current_editor().get_base_editor() as CodeEdit
		if mode == "tab-json-local-batch-switch":
			shown = target
		var source := FileAccess.get_file_as_string("res://" + leaf)
		var incoming := mode in ["tab-json-local-redo-reader", "tab-json-local-batch", "tab-json-local-batch-active-reader",
			"tab-json-local-batch-unsaved-active-reader", "tab-json-local-batch-json-active-reader",
			"tab-json-local-batch-json-unsaved-active-reader", "tab-json-local-batch-json-unsaved-active-reader-cache-draft",
			"tab-json-local-batch-no-auto-unsaved-active-reader", "tab-json-local-batch-no-auto-pristine-active-reader",
			"tab-json-local-batch-json-invalid-draft-active-reader", "tab-json-local-batch-json-invalid-draft-active-reader-cache-draft",
			"tab-json-local-batch-config-active-reader", "tab-json-local-batch-config-unsaved-active-reader",
			"tab-json-local-batch-no-auto-builtin-unsaved-active-reader", "tab-json-local-batch-no-auto-builtin-unsaved-active-reader-saved-cache",
			"tab-json-local-batch-no-auto-help-active-reader"]
		var correct_text := shown != null and shown.text == source and shown.get_version() == shown.get_saved_version()
		if late_json_target:
			correct_text = (shown != null and shown.text.contains("unsaved JSON draft")
				and shown.get_version() != shown.get_saved_version() and shown.has_undo())
		var refreshed: bool = (correct_text and json_asset == ResourceLoader.get_cached_ref("res://" + leaf)
			and json_asset.get_parsed_text() == source and json_asset.data["version"] == (2 if incoming else 1)
			and not "Verify the open text tab" in panel.text and not "Verify the unrelated text tabs" in panel.text)
		if incoming:
			refreshed = (refreshed and shown.get_instance_id() != original_target_id and shown.get_caret_column() == 3
				and not shown.has_undo() and not shown.has_redo() and source.sha256_text() == facts.incoming_sha)
		else:
			refreshed = refreshed and shown.get_instance_id() == original_target_id and source == json_old_text
			if mode == "tab-json-local-target-history":
				var original_history := shown.has_undo()
				shown.undo()
				original_history = original_history and shown.text == '{"version":0}\n' and shown.has_redo()
				shown.redo()
				refreshed = refreshed and original_history and shown.text == json_old_text
			elif late_json_target:
				shown.undo()
				refreshed = refreshed and shown.text == json_old_text and shown.has_redo()
		if batch_json:
			var second_ok := active_correct
			var second_source := FileAccess.get_file_as_string(second_json_path)
			if incoming:
				EditorInterface.edit_resource(second_json)
				var other := editor.get_current_editor()
				var reloaded := other.get_base_editor() as CodeEdit if other != null else null
				second_ok = (second_ok and reloaded != null and reloaded.get_instance_id() != second_target_id
					and reloaded.text == second_source and reloaded.get_caret_column() == 5
					and reloaded.get_version() == reloaded.get_saved_version()
					and not reloaded.has_undo() and not reloaded.has_redo()
					and second_json.get_parsed_text() == second_source and second_json.data["rating"] == 9
					and ResourceLoader.get_cached_ref(second_json_path) == second_json)
				EditorInterface.edit_resource(json_asset)
				second_ok = second_ok and editor.get_current_editor().get_base_editor() == shown
			else:
				second_ok = (second_ok and second.get_instance_id() == second_target_id
					and second_json.data["rating"] == 3 and second_json.get_parsed_text() == second_source)
				if mode == "tab-json-local-batch-late-second":
					second_ok = second_ok and second.text.contains("unsaved second JSON draft") and second.has_undo()
					second.undo()
					second_ok = second_ok and second.text == second_source and second.has_redo()
				else:
					second_ok = second_ok and second.text == second_source and not second.has_undo()
			print("VCS_LINKED_JSON_BATCH case=", mode, " all_tabs=", refreshed and second_ok, " active_preserved=", active_correct)
			refreshed = refreshed and second_ok
		var kept_history := (reader.text == reader_original and reader.has_undo() and reader.has_redo()
			and reader.get_version() == reader_version)
		if pristine_reader:
			kept_history = reader.text == reader_original and not reader.has_undo() and not reader.has_redo() \
				and reader.get_version() == reader_version
		elif unsaved_reader:
			var expected_disk := late_reader_disk if unsaved_late_disk else reader_original
			var disk_preserved := FileAccess.get_file_as_string("res://" + reader_path) == expected_disk if not embedded_reader else (
				FileAccess.get_file_as_string(embedded_scene_path) == embedded_scene_text + (embedded_late_bytes if embedded_late_scene else ""))
			var cache_retained := not embedded_reader or embedded_cache_after_pull == reader_unsaved
			if embedded_saved_cache:
				cache_retained = embedded_cache_after_pull in [reader_original, reader_unsaved]
				print("VCS_LINKED_EMBEDDED_CACHE_TRANSITION saved_to_draft=", embedded_cache_after_pull == reader_unsaved)
			elif embedded_cache_race:
				cache_retained = embedded_cache_after_pull == reader_original + "# later cached source\n"
			var retained_embedded := (not embedded_reader or (ResourceLoader.get_cached_ref("res://" + reader_path) == embedded_script
				and cache_retained))
			kept_history = _verify_unsaved_history(reader, reader_original, reader_unsaved, reader_redo, reader_version, unsaved_late)
			kept_history = kept_history and disk_preserved and retained_embedded
			if embedded_reader:
				print("VCS_LINKED_EMBEDDED_READER case=", mode, " same_script=", retained_embedded, " scene_retained=", disk_preserved,
					" history_retained=", kept_history)
			print("VCS_LINKED_UNSAVED_READER case=", mode, " preserved=", kept_history, " disk=", disk_preserved)
		elif mode == "tab-json-local-late-reader":
			kept_history = reader.text.contains("late draft") and reader.has_undo()
			reader.undo()
			kept_history = kept_history and reader.text == reader_original
		else:
			reader.redo()
			kept_history = kept_history and reader.text.contains("older draft")
			reader.undo()
			kept_history = kept_history and reader.text == reader_original and reader.has_redo()
			reader.undo()
			kept_history = kept_history and reader.text == prior_reader_text
			reader.redo()
			kept_history = kept_history and reader.text == reader_original and reader.get_version() == reader_version
		if json_history_reader:
			var expected_data := "concurrent cached data" if mode.ends_with("-late-cache") else "unchanged"
			var cached_text := json_reader_before_history
			var cache_matches := cached_text == reader_original
			if unsaved_reader and not json_invalid_draft:
				cache_matches = (cached_text == reader_unsaved or cached_text == late_json_draft
					or (not json_draft_cached and cached_text == reader_original))
				var parsed: Variant = JSON.parse_string(cached_text)
				expected_data = str(parsed.get("reader", "")) if parsed is Dictionary else ""
			var correct_resource := ResourceLoader.get_cached_ref("res://" + reader_path) == json_history_resource
			var data_verified: bool = json_data_before_history is Dictionary and json_data_before_history.get("reader") == expected_data
			var saved: bool = correct_resource and cache_matches and data_verified
			if json_invalid_draft:
				var model := JSON.new()
				var replay_status := model.parse(reader_original, true)
				if cached_text == reader_unsaved:
					replay_status = model.parse(reader_unsaved, true)
				var error_verified := ((cached_text == reader_original and replay_status == OK)
					or (cached_text == reader_unsaved and replay_status == ERR_PARSE_ERROR)) \
					and json_error_before_history == model.get_error_message() and json_line_before_history == model.get_error_line()
				saved = correct_resource and error_verified and (json_data_before_history == null if json_data_reset else data_verified)
				print("VCS_LINKED_INVALID_JSON_READER case=", mode, " error_preserved=", error_verified,
					" data_retained=", data_verified, " data_cleared=", json_data_before_history == null)
			print("VCS_LINKED_JSON_READER case=", mode, " cached_resource_preserved=", saved,
				" disk_cache=", cached_text == reader_original, " draft_cache=", cached_text == reader_unsaved,
				" late_cache=", not late_json_draft.is_empty() and cached_text == late_json_draft)
			kept_history = kept_history and saved
		if config_reader:
			var untouched := ResourceLoader.get_cached_ref("res://" + reader_path) == config_resource
			var expected_disk := reader_original + late_native_edit if config_late_disk else reader_original
			var disk_kept := FileAccess.get_file_as_string("res://" + reader_path) == expected_disk
			print("VCS_LINKED_CONFIG_READER case=", mode, " resource_retained=", untouched,
				" history_retained=", kept_history, " disk_retained=", disk_kept)
			kept_history = kept_history and untouched and disk_kept
		print("VCS_LINKED_JSON_LOCAL case=", mode, " refreshed=", refreshed, " preserved_reader_history=", kept_history)
		outcome = outcome and refreshed and kept_history
	if targeted_kotlin or targeted_csharp:
		var editor := EditorInterface.get_script_editor()
		var active := editor.get_current_editor()
		var shown := active.get_base_editor() as CodeEdit if active != null else null
		var resource_path := "res://" + leaf
		var source := FileAccess.get_file_as_string(resource_path)
		var applied := not (filtered_scene_json or filtered_scene_redo) and (mode in ["tab-kt-local-redo-reader", "tab-kt-local-mixed", "tab-cs-local-redo-reader", "tab-cs-local-mixed"] or mode.ends_with("-active-reader") or mode.ends_with("-cache-draft"))
		if native_reader and mode.ends_with("-late-setting"):
			if native_kotlin_reader:
				ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", true)
			else:
				EditorInterface.get_editor_settings().set_setting("dotnet/editor/external_editor", 0)
		var retained_cached_source := native_reader_script.source_code if native_reader and unsaved_reader else ""
		var kept_active := true
		if active_reader:
			kept_active = shown == reader and (unsaved_late or
				(reader.get_caret_column() == reader_caret.x and reader.get_caret_line() == reader_caret.y))
			print("VCS_LINKED_ACTIVE_READER case=", mode, " retained=", kept_active)
			EditorInterface.edit_script(script, -1, 0, false)
			shown = editor.get_current_editor().get_base_editor() as CodeEdit
		var retained_instance: bool = is_instance_valid(live_script) and live_script.get_instance_id() == original_runtime_id \
			and live_script.get_script() == script
		if targeted_csharp:
			retained_instance = retained_instance and live_script.call("Revision") == 1 \
				and live_script.call("AssemblyEpoch") == original_assembly_epoch
		else:
			retained_instance = retained_instance and live_script.call("kotlin_state") == "script=KotlinResourcePickerProbe"
		if test_managed_build:
			var library_path := "res://.godot/mono/temp/bin/Debug/LinkedPullProbe.dll"
			var old_library_sha := FileAccess.get_sha256(library_path)
			# The old assembly timestamp must differ for the stock editor watcher.
			while FileAccess.get_modified_time(library_path) >= int(Time.get_unix_time_from_system()):
				await get_tree().create_timer(0.05).timeout
			var build_output := []
			var build_args := PackedStringArray(["build", "--no-restore", "LinkedPullProbe.csproj"])
			if clean_managed_build:
				build_args.append("--no-incremental")
			var build_exit := OS.execute(OS.get_environment("GODOT_KOTLIN_FIXTURE_BUILD_DOTNET"), build_args, build_output, true)
			print("VCS_LINKED_EXPLICIT_MANAGED_BUILD case=", mode, " exit=", build_exit)
			print("VCS_LINKED_EXPLICIT_BUILD_OUTPUT ", String(build_output[0]) if not build_output.is_empty() else "")
			var deadline := Time.get_ticks_msec() + (1400 if failed_managed_build else 10000)
			while Time.get_ticks_msec() < deadline and (failed_managed_build or not live_script.has_method("Revision") or live_script.call("Revision") != 2):
				await get_tree().create_timer(0.05).timeout
			var library_exists := FileAccess.file_exists(library_path)
			var source_library_changed := FileAccess.get_sha256(library_path) != old_library_sha and not old_library_sha.is_empty()
			var affected_reloaded: bool = live_script.has_method("Revision") and live_script.call("Revision") == 2 \
				and live_script.call("AssemblyEpoch") != original_assembly_epoch
			var unaffected_reloaded: bool = managed_reader.has_method("AssemblyEpoch") \
				and managed_reader.call("AssemblyEpoch") != reader_assembly_epoch
			var managed_instances_kept: bool = live_script.get_instance_id() == original_runtime_id and live_script.get_script() == script \
				and managed_reader.get_instance_id() == reader_runtime_id and managed_reader.get_script() == native_reader_script
			var expected_build := build_exit == 0 and library_exists and source_library_changed and affected_reloaded and unaffected_reloaded
			if failed_managed_build:
				expected_build = build_exit != 0 and not affected_reloaded and not unaffected_reloaded \
					and live_script.call("Revision") == 1 and live_script.call("AssemblyEpoch") == original_assembly_epoch \
					and "error CS1525" in String(build_output[0])
				expected_build = expected_build and (not library_exists if clean_managed_build else (library_exists and not source_library_changed))
			print("VCS_LINKED_NATIVE_MANAGED_WATCHER case=", mode, " dll_exists=", library_exists, " dll_changed=", source_library_changed,
				" affected_reloaded=", affected_reloaded, " unrelated_reloaded=", unaffected_reloaded,
				" existing_nodes_retained=", managed_instances_kept, " result=", expected_build)
			retained_instance = retained_instance and expected_build and managed_instances_kept
			managed_reader.free()
		var refreshed: bool = shown != null and script == ResourceLoader.get_cached_ref(resource_path) and script.source_code == source
		if applied:
			refreshed = (refreshed and shown.get_instance_id() != original_target_id and shown.text == source
				and shown.get_caret_column() == 3 and not shown.has_undo() and not shown.has_redo()
				and shown.get_version() == shown.get_saved_version() and source.sha256_text() == facts.incoming_sha
				and (targeted_csharp or script.call("kotlin_compiled_source_digest", resource_path) == facts.incoming_sha)
				and not "Verify the open text tab" in panel.text and not "Verify the unrelated text tabs" in panel.text)
		else:
			refreshed = refreshed and shown.get_instance_id() == original_target_id
			if mode == "tab-kt-local-late-edit":
				refreshed = refreshed and shown.text.contains("unsaved Kotlin draft") and shown.has_undo()
				shown.undo()
				refreshed = refreshed and shown.text == source and shown.has_redo()
			elif mode == "tab-cs-local-late-edit":
				refreshed = refreshed and shown.text.contains("late C# source draft") and shown.has_undo()
				shown.undo()
				refreshed = refreshed and shown.text == source and shown.has_redo()
			elif mode == "tab-cs-local-target-history":
				refreshed = refreshed and shown.has_redo() and shown.text == source
			else:
				refreshed = refreshed and shown.text == source
		if mixed_local:
			print("VCS_MIXED_FIRST refreshed=", refreshed, " panel=", panel.text)
		for path in extra_tabs:
			var fact: Array = extra_tabs[path]
			var doc: Resource = fact[0]
			var before: String = fact[2]
			var on_disk := FileAccess.get_file_as_string(path)
			if doc is Script:
				EditorInterface.edit_script(doc, -1, 0, false)
			else:
				EditorInterface.edit_resource(doc)
			var extra := editor.get_current_editor().get_base_editor() as CodeEdit
			refreshed = refreshed and extra != null and ResourceLoader.get_cached_ref(path) == doc
			if applied:
				refreshed = refreshed and extra.get_instance_id() != fact[1] and extra.text == on_disk \
					and extra.get_caret_column() == 4 and extra.get_version() == extra.get_saved_version() \
					and not extra.has_undo() and not extra.has_redo() and on_disk != before
				if doc is Script:
					refreshed = refreshed and doc.source_code == on_disk
					if path.ends_with(".kt"):
						refreshed = refreshed and doc.call("kotlin_compiled_source_digest", path) == on_disk.sha256_text()
				else:
					refreshed = refreshed and doc.get_parsed_text() == on_disk and doc.data["rating"] == 9
			else:
				refreshed = refreshed and extra.get_instance_id() == fact[1] and on_disk == before
				if mode == "tab-kt-local-mixed-late-second" and path.ends_with(".kt"):
					refreshed = refreshed and extra.text.contains("late Kotlin draft") and extra.has_undo()
					extra.undo()
					refreshed = refreshed and extra.text == before and extra.has_redo()
				else:
					refreshed = refreshed and extra.text == before
				if filtered_scene_redo:
					refreshed = refreshed and extra.has_redo()
					extra.redo()
					refreshed = refreshed and extra.text.contains("pending C# redo")
					extra.undo()
					refreshed = refreshed and extra.text == before and extra.has_redo()
			print("VCS_MIXED_TAB path=", path, " pass=", refreshed, " caret=", extra.get_caret_column(),
				" changed_buffer=", extra.get_instance_id() != fact[1], " disk=", extra.text == on_disk)
			var closed := editor.close_file(path)
			refreshed = refreshed and closed == OK
		EditorInterface.edit_script(script, -1, 0, false)
		refreshed = refreshed and editor.get_current_editor().get_base_editor() == shown
		var preserved := false
		if unsaved_reader:
			var disk_preserved := FileAccess.get_file_as_string("res://" + reader_path) == (reader_original + late_native_edit if native_late_disk else reader_original)
			var cache_validated := native_cached_source == reader_original and retained_cached_source == reader.text
			var cached_preserved := not native_reader or (ResourceLoader.get_cached_ref("res://" + reader_path) == native_reader_script
				and (retained_cached_source == native_cached_source or cache_validated))
			preserved = _verify_unsaved_history(reader, reader_original, reader_unsaved, reader_redo, reader_version, unsaved_late)
			preserved = preserved and disk_preserved and cached_preserved
			if native_reader:
				print("VCS_LINKED_NATIVE_DRAFT case=", mode, " cached_source_retained=", cached_preserved,
					" cached_was_draft=", native_cached_source == reader_unsaved,
					" cache_completed_with_draft=", retained_cached_source == reader_unsaved)
			print("VCS_LINKED_UNSAVED_READER case=", mode, " preserved=", preserved, " disk=", disk_preserved)
		else:
			preserved = reader.text == reader_original and reader.has_undo() and reader.has_redo()
			reader.redo()
			preserved = preserved and reader.text.contains("older draft")
			reader.undo()
			reader.undo()
			preserved = preserved and reader.text == prior_reader_text
			reader.redo()
			preserved = preserved and reader.text == reader_original and reader.get_version() == reader_version
		if filtered_scene:
			var root := EditorInterface.get_edited_scene_root()
			var child := root.get_node_or_null("Independent") if root != null else null
			var scene_retained: bool = (child != null and child.get_script() == attached_script
				and attached_script.source_code == attached_original + marked_suffix
				and FileAccess.get_file_as_string("res://" + attached_path) == attached_original)
			var other_language_external: bool = (EditorInterface.get_editor_settings().get_setting("dotnet/editor/external_editor") != 0
				if filtered_kotlin_scene else not ProjectSettings.get_setting("godot_kotlin/editor/use_builtin_editor"))
			print("VCS_LINKED_FILTERED_SCENE case=", mode, " scene_retained=", scene_retained,
				" other_language_external=", other_language_external)
			preserved = preserved and other_language_external
			if filtered_kotlin_scene:
				EditorInterface.get_editor_settings().set_setting("dotnet/editor/external_editor", 0)
			preserved = preserved and scene_retained
		ProjectSettings.set_setting("godot_kotlin/editor/use_builtin_editor", true)
		print("VCS_LINKED_TARGETED_SCRIPT case=", mode, " refreshed=", refreshed, " runtime=", retained_instance,
			" preserved_reader_history=", preserved)
		outcome = outcome and refreshed and retained_instance and preserved and kept_active
	if mode == "tab-json-undo":
		var incoming := FileAccess.get_file_as_string("res://" + leaf)
		outcome = outcome and incoming.sha256_text() == facts.incoming_sha and target.text == incoming \
			and target.get_version() == target.get_saved_version() and target.has_undo() and not target.has_redo() \
			and json_asset == ResourceLoader.get_cached_ref("res://" + leaf) \
			and json_asset.get_parsed_text() == incoming and json_asset.data["version"] == 2
		target.undo()
		outcome = outcome and target.text == json_old_text and target.has_undo() and target.has_redo()
		target.undo()
		outcome = outcome and target.text == '{"version":0}\n' and target.has_redo()
		target.redo()
		outcome = outcome and target.text == json_old_text and target.has_redo()
		target.redo()
		outcome = outcome and target.text == incoming and target.get_version() == target.get_saved_version()
	elif mode == "tab-json-late-data":
		outcome = outcome and target.text == json_old_text and json_asset.get_parsed_text() == json_old_text \
			and json_asset.data["version"] == 99
	elif mode in ["tab-json-invalid", "tab-json-redo", "tab-json-budget"]:
		outcome = outcome and target.text == json_old_text and json_asset.data["version"] == 1 \
			and target.has_redo() == (mode == "tab-json-redo")
	if mode == "tab-gd-undo":
		var expected_source := FileAccess.get_file_as_string("res://" + leaf)
		outcome = outcome and expected_source.contains("return 2") and target.text == expected_source \
			and target.get_version() == target.get_saved_version() and target.has_undo() and not target.has_redo() \
			and script == ResourceLoader.get_cached_ref("res://" + leaf) and script.source_code == expected_source \
			and live_script.call("revision") == 2
		target.undo()
		outcome = outcome and target.text.contains("return 1") and target.has_undo() and target.has_redo()
		target.undo()
		outcome = outcome and target.text.begins_with("# prior saved history") and target.has_redo()
		target.redo()
		outcome = outcome and target.text.contains("return 1") and target.has_redo()
		target.redo()
		outcome = outcome and target.text == expected_source and target.get_version() == target.get_saved_version()
	elif mode == "tab-gd-redo":
		outcome = outcome and target.has_redo() and target.text.contains("return 1") and live_script.call("revision") == 1
	elif mode == "tab-gd-late-edit":
		outcome = outcome and target.text.contains("# late edit") and target.has_undo()
		target.undo()
		outcome = outcome and target.text.contains("return 1") and target.has_redo() and live_script.call("revision") == 1
	if scene_script:
		outcome = outcome and attached_script.source_code.ends_with(marked_suffix) \
			and FileAccess.get_file_as_string("res://" + attached_path) == attached_original \
			and EditorInterface.get_edited_scene_root().get_script() == script
		if mode in ["tab-gd-scene", "tab-gd-scene-kotlin"]:
			var incoming := FileAccess.get_file_as_string("res://" + leaf)
			outcome = outcome and incoming.contains("return 2") and target.text == incoming and script.source_code == incoming \
				and target.get_version() == target.get_saved_version() and live_script.call("revision") == 2
			target.undo()
			outcome = outcome and target.text.contains("return 1") and target.has_redo()
			target.redo()
			outcome = outcome and target.text == incoming and target.get_version() == target.get_saved_version()
		else:
			outcome = outcome and target.text.contains("return 1") and live_script.call("revision") == 1
		EditorInterface.get_editor_settings().set_setting("text_editor/external/use_external_editor", false)
	if reader != null:
		if mode == "tab-reader-retime":
			print("VCS_READER_RETIME target=", target.text.sha256_text(), " caret=", reader.get_caret_column(),
				" undo=", reader.has_undo(), " redo=", reader.has_redo(), " panel=", panel.text)
			outcome = outcome and target.text == "incoming notes\n" and not "Verify the unrelated" in panel.text \
				and not "changed before refresh" in panel.text and reader.text == reader_original \
				and reader.get_caret_column() == 4 and not reader.has_undo() and not reader.has_redo()
		elif mode == "tab-reader-redo":
			outcome = outcome and reader.text == reader_original and reader.has_redo()
			reader.redo()
			outcome = outcome and reader.text.contains("draft")
			reader.undo()
		elif mode == "tab-reader-undo":
			outcome = outcome and reader.text == reader_original and reader.has_undo()
			reader.undo()
			outcome = outcome and reader.text == "older saved text\n"
			reader.redo()
		elif mode == "tab-reader-late-edit":
			outcome = outcome and reader.text.contains("late draft") and reader.has_undo()
			reader.undo()
			outcome = outcome and reader.text == reader_original and reader.has_redo()
		var expected_disk := late_reader_disk if unsaved_late_disk and not native_reader else reader_original
		if native_late_disk or config_late_disk:
			expected_disk += late_native_edit
		if embedded_reader:
			reader.tag_saved_version()
		else:
			outcome = outcome and FileAccess.get_file_as_string("res://" + reader_path) == expected_disk
		var reader_closed := EditorInterface.get_script_editor().close_file("res://" + reader_path)
		outcome = outcome and reader_closed == OK
	if targeted_csharp:
		var closed := EditorInterface.get_script_editor().close_file("res://" + leaf)
		outcome = outcome and closed == OK
	if csharp_script and not targeted_csharp:
		var incoming := FileAccess.get_file_as_string("res://" + leaf)
		outcome = outcome and script == ResourceLoader.get_cached_ref("res://" + leaf) and script.source_code == incoming \
			and not "Verify the reloaded script" in panel.text and not "Verify the open text tab" in panel.text
		if mode == "tab-cs-undo":
			outcome = outcome and incoming.sha256_text() == facts.incoming_sha and target.text == incoming \
				and target.get_version() == target.get_saved_version() and target.has_undo() and not target.has_redo()
			target.undo()
			outcome = outcome and target.text.contains("=> 1;") and target.has_undo() and target.has_redo()
			target.undo()
			outcome = outcome and target.text.begins_with("// prior saved history") and target.has_redo()
			target.redo()
			outcome = outcome and target.text.contains("=> 1;") and target.has_redo()
			target.redo()
			outcome = outcome and target.text == incoming and target.get_version() == target.get_saved_version()
		elif mode == "tab-cs-redo":
			outcome = outcome and target.has_redo() and target.text == incoming and incoming.contains("=> 1;")
		elif mode == "tab-cs-late-edit":
			outcome = outcome and target.text.contains("// late edit") and target.has_undo()
			target.undo()
			outcome = outcome and target.text == incoming and target.has_redo()
		else:
			outcome = outcome and target.text == incoming and incoming.contains("=> 1;")
			EditorInterface.get_editor_settings().set_setting("dotnet/editor/external_editor", 0)
		outcome = outcome and EditorInterface.get_script_editor().close_file("res://" + leaf) == OK
	if mode == "tab-kt-undo":
		var expected_source := FileAccess.get_file_as_string("res://" + leaf)
		outcome = outcome and expected_source.sha256_text() == facts.incoming_sha and target.text == expected_source \
			and target.get_version() == target.get_saved_version() and target.has_undo() and not target.has_redo() \
			and script == ResourceLoader.get_cached_ref("res://" + leaf) and script.source_code == expected_source \
			and script.call(&"kotlin_compiled_source_digest", "res://" + leaf) == facts.incoming_sha
		target.undo()
		outcome = outcome and target.text.contains("script=stale-source") and target.has_undo() and target.has_redo()
		target.undo()
		outcome = outcome and target.text.begins_with("// prior saved history") and target.has_redo()
		target.redo()
		outcome = outcome and target.text.contains("script=stale-source") and target.has_redo()
		target.redo()
		outcome = outcome and target.text == expected_source and target.get_version() == target.get_saved_version()
	elif mode == "tab-kt-redo":
		outcome = outcome and target.has_redo() and target.text.contains("script=stale-source")
	elif mode == "tab-kt-late-edit":
		outcome = outcome and target.text.contains("// late edit") and target.has_undo()
		target.undo()
		outcome = outcome and target.text.contains("script=stale-source") and target.has_redo()
	elif mode == "tab-kt-mismatch":
		outcome = outcome and target.text.contains("script=KotlinResourcePickerProbe") and not target.has_redo()
	if kotlin_script:
		outcome = outcome and live_script.call("kotlin_state") == "script=KotlinResourcePickerProbe"
		# Native editor shutdown can auto-format and save open files. The assertions above
		# see the live tab, then the disposable fixture closes it without any save.
		var closed := EditorInterface.get_script_editor().close_file("res://" + leaf)
		outcome = outcome and closed == OK
	if live_script != null:
		live_script.free()
	var undo := true
	if code != null:
		undo = drafted != original and code.text == drafted and code.has_undo()
		code.undo()
		undo = undo and code.text == original and code.has_redo()
		code.redo()
		undo = undo and code.text == drafted
		code.undo()
	EditorInterface.set_plugin_enabled("kotlin-buffer-diff", false)
	await get_tree().process_frame
	var cleanup := not is_instance_valid(panel) and not is_instance_valid(preview) and not is_instance_valid(dialog)
	cleanup = cleanup and base.find_child("KotlinGitApplyPaths", true, false) == null
	cleanup = cleanup and not _action(APPLY) and not _action(APPLY_EXPANDED) and not _action(APPLY_LARGER) and not _action(PREVIEW)
	if manual_only:
		var setting_unchanged: bool = EditorInterface.get_editor_settings().get_setting("text_editor/behavior/files/auto_reload_scripts_on_external_change") == false
		print("VCS_LINKED_MANUAL_ONLY case=", mode, " setting_retained=", setting_unchanged)
		outcome = outcome and setting_unchanged
		if mode == "tab-no-auto-replace":
			outcome = outcome and target != null and target.text == "original notes\n" \
				and not target.has_undo() and not target.has_redo()
	if mode == "tab-config-affected":
		outcome = outcome and target != null and target.text == "[reader]\nsetting=unchanged\n" \
			and not target.has_undo() and not target.has_redo()
	if document_filter != null:
		var rows := document_filter.get_parent().find_children("*", "ItemList", false, false)
		var filter_kept := (rows.size() == 1 and (rows[0] as ItemList).item_count == 0
			and document_filter.text == filtered_query and document_filter.caret_column == 5
			and document_filter.get_selection_from_column() == 2 and document_filter.get_selection_to_column() == 7)
		print("VCS_LINKED_FILTERED_DOCUMENTS case=", mode, " filter_retained=", filter_kept)
		outcome = outcome and filter_kept
	var ok := outcome and undo and cleanup
	print("VCS_LINKED_FILE case=", mode, " outcome=", outcome, " undo=", undo, " cleanup=", cleanup, " ok=", ok)
	get_tree().quit(int(not ok))
'''

NATIVE_KOTLIN_READERS = ("tab-kt-local-native-kotlin-active-reader", "tab-kt-local-native-kotlin-active-reader-late-setting",
                         "tab-kt-local-native-kotlin-active-reader-late-disk")
NATIVE_CSHARP_READERS = ("tab-cs-local-native-csharp-active-reader", "tab-cs-local-native-csharp-active-reader-late-setting",
                         "tab-cs-local-native-csharp-active-reader-late-disk")
CROSS_NATIVE_READERS = ("tab-cs-local-mixed-native-kotlin-active-reader",
                        "tab-cs-local-mixed-native-kotlin-active-reader-late-setting")
DRAFT_KOTLIN_READERS = ("tab-kt-local-native-kotlin-unsaved-active-reader",
                         "tab-kt-local-native-kotlin-unsaved-active-reader-cache-draft",
                         "tab-kt-local-native-kotlin-unsaved-active-reader-late",
                         "tab-kt-local-native-kotlin-unsaved-active-reader-disk",
                         "tab-kt-local-native-gdscript-unsaved-active-reader",
                         "tab-kt-local-native-kotlin-unsaved-active-reader-cache-race")
DRAFT_CSHARP_READERS = ("tab-cs-local-native-csharp-unsaved-active-reader",
                         "tab-cs-local-native-csharp-unsaved-active-reader-late")
ASSEMBLY_BUILD_CASES = ("tab-cs-local-native-csharp-build-active-reader",
                        "tab-cs-local-native-csharp-failed-build-active-reader",
                        "tab-cs-local-native-csharp-clean-failed-build-active-reader")
NATIVE_READERS = (*ASSEMBLY_BUILD_CASES, *NATIVE_KOTLIN_READERS, *NATIVE_CSHARP_READERS, *CROSS_NATIVE_READERS,
                  *DRAFT_KOTLIN_READERS, *DRAFT_CSHARP_READERS)


FILTERED_SCENE_CASES = ("tab-cs-local-kotlin-scene-active-reader", "tab-cs-local-kotlin-scene-json-active-reader",
                        "tab-cs-local-kotlin-scene-redo-active-reader")
FILTERED_KOTLIN_SCENE_CASES = ("tab-kt-local-csharp-scene-active-reader",
                               "tab-kt-local-csharp-scene-json-active-reader")
MANUAL_SCOPE_KOTLIN = "tab-kt-local-no-auto-active-reader"
FILTERED_SCRIPT_TABS = "tab-kt-local-native-gdscript-filtered-unsaved-active-reader"
MANUAL_SCOPE_CSHARP = "tab-cs-local-no-auto-active-reader"
OVERSIZED_OPEN_CSHARP = "tab-cs-local-no-auto-oversized"
OVERSIZED_CLOSED_CSHARP = "expanded-closed-csharp-over-budget"
CSHARP_TAB_CASES = (OVERSIZED_OPEN_CSHARP, MANUAL_SCOPE_CSHARP, *FILTERED_SCENE_CASES, *FILTERED_KOTLIN_SCENE_CASES, "tab-cs-undo", "tab-cs-redo", "tab-cs-late-edit", "tab-cs-late-external",
                    "tab-cs-local-redo-reader", "tab-cs-local-target-history", "tab-cs-local-late-edit", "tab-cs-local-mixed",
                    "tab-cs-local-mixed-active-reader", "tab-cs-local-mixed-unsaved-active-reader", *NATIVE_CSHARP_READERS, *CROSS_NATIVE_READERS, *DRAFT_CSHARP_READERS, *ASSEMBLY_BUILD_CASES)
FOLDED_DIRECTORY_NAMES = {"larger-dir-rename-case": ("Levels", "levels"),
                          "larger-dir-rename-unicode": ("Café", "Cafe\u0301")}

JSON_DRAFT_READERS = ("tab-json-local-batch-json-unsaved-active-reader",
                      "tab-json-local-batch-json-unsaved-active-reader-cache-draft",
                      "tab-json-local-batch-json-unsaved-active-reader-late",
                      "tab-json-local-batch-json-invalid-draft")
MALFORMED_JSON_READERS = ("tab-json-local-batch-json-invalid-draft-active-reader",
                          "tab-json-local-batch-json-invalid-draft-active-reader-cache-draft",
                          "tab-json-local-batch-json-invalid-draft-active-reader-late-cache")
JSON_HISTORY_READERS = ("tab-json-local-batch-json-active-reader", "tab-json-local-batch-json-active-reader-late-cache",
                        *JSON_DRAFT_READERS, *MALFORMED_JSON_READERS)

MANUAL_REFRESH_CASES = ("tab-json-local-batch-no-auto-unsaved-active-reader",
                        "tab-json-local-batch-no-auto-pristine-active-reader",
                        "tab-json-local-batch-no-auto-late-target-active-reader", "tab-no-auto-replace")
HELP_READER_CASES = ("tab-json-local-batch-no-auto-help-active-reader",
                      "tab-json-local-batch-no-auto-help-active-reader-switch-help")
EMBEDDED_READER_CASES = ("tab-json-local-batch-no-auto-builtin-unsaved-active-reader",
                          "tab-json-local-batch-no-auto-builtin-unsaved-active-reader-late-scene",
                          "tab-json-local-batch-no-auto-builtin-unsaved-active-reader-saved-cache",
                          "tab-json-local-batch-no-auto-builtin-unsaved-active-reader-late-cache")
CONFIG_READER_CASES = ("tab-json-local-batch-config-active-reader", "tab-json-local-batch-config-unsaved-active-reader",
                        "tab-json-local-batch-config-active-reader-late-disk")
CONFIG_AFFECTED_CASE = "tab-config-affected"
CASES = (FILTERED_SCRIPT_TABS, OVERSIZED_CLOSED_CSHARP, *HELP_READER_CASES, *EMBEDDED_READER_CASES, *CONFIG_READER_CASES, CONFIG_AFFECTED_CASE, MANUAL_SCOPE_KOTLIN, *MANUAL_REFRESH_CASES, *JSON_HISTORY_READERS, "tab-json-local-batch-unsaved-active-reader", "tab-json-local-batch-unsaved-active-reader-late",
         "tab-json-local-batch-unsaved-active-reader-disk", *NATIVE_KOTLIN_READERS, *DRAFT_KOTLIN_READERS, "tab-kt-local-mixed-unsaved-active-reader", "tab-json-local-batch-active-reader", "tab-json-local-batch-active-reader-switch", "tab-kt-local-mixed-active-reader", "tab-kt-local-mixed", "tab-kt-local-mixed-late-second", "tab-kt-local-redo-reader", "tab-kt-local-late-edit", "tab-kt-local-late-external", "tab-kt-local-mismatch", "tab-json-local-batch", "tab-json-local-batch-late-second", "tab-json-local-batch-switch", "tab-json-local-redo-reader", "tab-json-local-late-reader", "tab-json-local-late-target", "tab-json-local-target-history", "tab-reader-retime", "tab-reader-redo", "tab-reader-undo", "tab-reader-late-edit", "json-closed", "tab-json-undo", "tab-json-invalid", "tab-json-redo", "tab-json-budget", "tab-json-late-data", "tab-kt-undo", "tab-kt-redo", "tab-kt-late-edit", "tab-kt-mismatch", "tab-gd-undo", "tab-gd-redo", "tab-gd-late-edit", "tab-gd-scene", "tab-gd-scene-external", "tab-gd-scene-kotlin", "tab-gd-scene-kotlin-external", "tab-filtered", "tab-undo", "tab-multi", "tab-crlf", "tab-builtin-dirty", "tab-replace", "tab-other-dirty", "tab-unrelated", "tab-redo", "tab-global-redo-boundary", "tab-late-edit", "tab-timestamp", "apply", "cancel", "open", "late-open", "dirty", "late-disk", "no-tool", "foreign-tool", "aliased-tool",
         "no-grant", "mixed", "small-set", "wide-set", "extended-set", "full-root-set", "open-batch",
         "over-limit", "nested-large-mixed", "new-parent", "unsupported-type",
         "deep-set", "deep-open", "deep-late-disk", "deep-over-depth", "deep-mixed", "deep-large-mixed",
         "deep-remove-parent", "expanded-max", "expanded-legacy-limit", "expanded-over-count", "expanded-over-depth",
         "expanded-open", "expanded-late-open", "expanded-late-disk", "expanded-no-grant",
         "expanded-payload", "expanded-payload-over", "larger-max", "larger-open",
         "larger-empty-parent", "larger-underscore-parent", "larger-last-file", "larger-missing-parent", "larger-mixed-nested-dir",
         "larger-case-rename", "larger-unicode-rename", "larger-case-rename-open", "larger-folded-batch", *FOLDED_DIRECTORY_NAMES,
         "larger-new-dir", "larger-mixed-new-dir", "larger-multi-new-dir", "larger-dir-collision", "larger-retain-last-dir", "larger-keep-dir")
SERIAL_CASES = {"full-root-set", "nested-large-mixed", "deep-set", "deep-large-mixed", "expanded-max", "larger-max"}
APPLIED = {FILTERED_SCRIPT_TABS, OVERSIZED_CLOSED_CSHARP, HELP_READER_CASES[0], EMBEDDED_READER_CASES[0], EMBEDDED_READER_CASES[2], *CONFIG_READER_CASES[:2], *MALFORMED_JSON_READERS[:2], MANUAL_SCOPE_KOTLIN, MANUAL_SCOPE_CSHARP, *MANUAL_REFRESH_CASES[:2], FILTERED_SCENE_CASES[0], FILTERED_KOTLIN_SCENE_CASES[0], JSON_HISTORY_READERS[0], *JSON_DRAFT_READERS[:2], *ASSEMBLY_BUILD_CASES, DRAFT_KOTLIN_READERS[0], DRAFT_KOTLIN_READERS[1], DRAFT_KOTLIN_READERS[4], DRAFT_CSHARP_READERS[0],
           NATIVE_KOTLIN_READERS[0], NATIVE_CSHARP_READERS[0], CROSS_NATIVE_READERS[0], "tab-json-local-batch-unsaved-active-reader", "tab-kt-local-mixed-unsaved-active-reader",
           "tab-cs-local-mixed-unsaved-active-reader", "tab-json-local-batch-active-reader", "tab-kt-local-mixed-active-reader", "tab-cs-local-mixed-active-reader", "tab-kt-local-mixed", "tab-cs-local-redo-reader", "tab-cs-local-mixed", "tab-kt-local-redo-reader", "tab-json-local-batch", "tab-json-local-redo-reader", "tab-reader-retime", "tab-cs-undo", "json-closed", "tab-json-undo", "tab-kt-undo", "tab-gd-undo", "tab-gd-scene", "tab-gd-scene-kotlin", "tab-undo", "tab-multi", "tab-builtin-dirty", "tab-replace", "tab-unrelated", "apply", "mixed", "small-set", "wide-set", "extended-set", "full-root-set", "deep-set",
           "deep-mixed", "deep-large-mixed", "nested-large-mixed", "expanded-max", "expanded-payload", "larger-max", "larger-empty-parent",
           "larger-underscore-parent", "larger-last-file", "larger-missing-parent", "larger-mixed-nested-dir", "larger-case-rename", "larger-unicode-rename", "larger-folded-batch", "larger-new-dir", "larger-mixed-new-dir", "larger-multi-new-dir", "larger-retain-last-dir", "larger-keep-dir"}
REFUSED = set((*CASES, *CSHARP_TAB_CASES)) - APPLIED - set(NATIVE_READERS) - {HELP_READER_CASES[1], EMBEDDED_READER_CASES[1], EMBEDDED_READER_CASES[3], CONFIG_READER_CASES[2], MALFORMED_JSON_READERS[2], MANUAL_REFRESH_CASES[2], JSON_HISTORY_READERS[1], JSON_DRAFT_READERS[2], "tab-json-local-batch-unsaved-active-reader-disk", "tab-json-local-batch-unsaved-active-reader-late", "tab-json-local-batch-active-reader-switch", "tab-kt-local-mixed-late-second", "tab-cs-local-late-edit", "tab-kt-local-late-edit", "tab-kt-local-late-external", "tab-json-local-batch-late-second", "tab-json-local-batch-switch", "tab-json-local-late-reader", "tab-json-local-late-target", "tab-reader-late-edit", "tab-cs-late-edit", "tab-cs-late-external", "tab-json-late-data", "tab-late-edit", "tab-gd-late-edit", "tab-kt-late-edit", "cancel", "late-open", "late-disk", "deep-late-disk",
                                 "expanded-late-open", "expanded-late-disk"}
AUTHOR = ("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid")
OLD = "extends Node\n# original\n"
NEW = "extends Node\n# incoming\n"
REF = "refs/remotes/origin/linked"
EXPECTED = {
    OVERSIZED_OPEN_CSHARP: "too large for scoped editor refresh",
    CONFIG_READER_CASES[2]: "after verification",
    CONFIG_AFFECTED_CASE: "Only regular non-executable project text and script files",
    EMBEDDED_READER_CASES[1]: "after verification",
    EMBEDDED_READER_CASES[3]: "after verification",
    HELP_READER_CASES[1]: "after verification",
    MANUAL_REFRESH_CASES[2]: "after verification",
    MANUAL_REFRESH_CASES[3]: "Close the affected file",
    MALFORMED_JSON_READERS[2]: "after verification",
    FILTERED_SCENE_CASES[1]: "Close the affected file",
    FILTERED_KOTLIN_SCENE_CASES[1]: "Close the affected file",
    FILTERED_SCENE_CASES[2]: "Close the affected file",
    JSON_HISTORY_READERS[1]: "after verification",
    JSON_DRAFT_READERS[2]: "after verification",
    JSON_DRAFT_READERS[3]: "Close the affected file",
    **{case: "after verification" for case in NATIVE_READERS if case.endswith(("-late-setting", "-late-disk", "-unsaved-active-reader-late", "-unsaved-active-reader-disk", "-cache-race"))},
    **{case: "aliased target path" for case in FOLDED_DIRECTORY_NAMES},
    "tab-json-local-batch-unsaved-active-reader-disk": "after verification",
    "tab-json-local-batch-unsaved-active-reader-late": "after verification",
    "tab-json-local-batch-active-reader-switch": "after verification",
    "tab-kt-local-late-edit": "after verification",
    "tab-kt-local-late-external": "after verification",
    "tab-kt-local-mismatch": "Close the affected file",
    "tab-json-local-batch-late-second": "after verification",
    "tab-json-local-batch-switch": "after verification",
    "tab-json-local-late-reader": "after verification",
    "tab-json-local-late-target": "after verification",
    "tab-json-local-target-history": "Close the affected file",
    "tab-reader-redo": "Close the affected file",
    "tab-reader-undo": "Close the affected file",
    "tab-reader-late-edit": "after verification",
    "tab-cs-redo": "Close the affected file",
    "tab-cs-local-target-history": "Close the affected file",
    "tab-cs-local-late-edit": "after verification",
    "tab-kt-local-mixed-late-second": "after verification",
    "tab-cs-late-edit": "after verification",
    "tab-cs-late-external": "after verification",
    "tab-json-late-data": "after verification",
    "tab-json-invalid": "Close the affected file",
    "tab-json-redo": "Close the affected file",
    "tab-json-budget": "Close the affected file",
    "tab-kt-redo": "Close the affected file", "tab-kt-late-edit": "after verification",
    "tab-kt-mismatch": "Close the affected file",
    "tab-gd-scene-external": "Close the affected file",
    "tab-gd-scene-kotlin-external": "Close the affected file",
    "tab-gd-redo": "Close the affected file", "tab-gd-late-edit": "after verification",
    "tab-filtered": "Close the affected file", "tab-crlf": "Close the affected file", "tab-other-dirty": "Close the affected file", "tab-redo": "Close the affected file",
    "tab-timestamp": "Close the affected file", "tab-late-edit": "after verification",
    "open": "Close the affected file",
    "open-batch": "Close the affected file",
    "late-open": "after verification",
    "dirty": "has local contents",
    "late-disk": "has local contents",
    "no-tool": "Configure the trusted linked Pull tool",
    "foreign-tool": "Configure the trusted linked Pull tool",
    "aliased-tool": "Configure the trusted linked Pull tool",
    "no-grant": "grants are required",
    "over-limit": "one to 64 changed files",
    "deep-open": "Close the affected file",
    "deep-late-disk": "has local contents",
    "deep-over-depth": "supported ordinary path",
    "deep-remove-parent": "a Git tree has an aliased target path",
    "new-parent": "a Git tree has an aliased target path",
    "unsupported-type": "Only regular non-executable project text and script files",
    "expanded-legacy-limit": "one to 64 changed files",
    "expanded-over-count": "changed file count does not match the selected transaction mode",
    "expanded-over-depth": "supported ordinary path",
    "expanded-open": "Close the affected file",
    "larger-open": "Close the affected file",
    "larger-case-rename-open": "Close the affected file",
    "larger-dir-collision": "overwrite a local file",
    "expanded-late-open": "after verification",
    "expanded-late-disk": "has local contents",
    "expanded-no-grant": "grants are required",
    "expanded-payload-over": "incoming blob exceeds the size limit",
}


def targeted_refresh_companions():
    source = (ROOT / "binding/src/scripts/kotlin/button_virtuals.kt").read_text()
    return {
        "scripts/button_virtuals.kt": (source + "\n// stale source\n", source),
        "profiles/stats.json": ('{"rating":3}\n', '{"rating":9,"name":"杭州"}\n'),
    }


def changes_for(case):
    if case in (OVERSIZED_OPEN_CSHARP, OVERSIZED_CLOSED_CSHARP):
        original, incoming = changes_for(MANUAL_SCOPE_CSHARP)["Target.cs"]
        size = 1024 * 1024 + 1
        line = "// " + "x" * 60 + "\n"
        padding = size - len(incoming) - 2
        full_lines, tail = divmod(padding, len(line))
        incoming += line * full_lines + "//" + "x" * tail
        assert len(incoming.encode("utf-8")) == size
        return {"Target.cs": (original, incoming)}
    if case == CONFIG_AFFECTED_CASE:
        original = "[reader]\nsetting=unchanged\n"
        return {"settings.cfg": (original, original.replace("unchanged", "incoming"))}
    if case in FOLDED_DIRECTORY_NAMES:
        original, incoming = FOLDED_DIRECTORY_NAMES[case]
        return {f"assets/{original}/tracked.txt": ("track the same bytes", None),
                f"assets/{incoming}/tracked.txt": (None, "track the same bytes")}
    if case == "json-closed" or case.startswith("tab-json-"):
        incoming = '{"version":2,"labels":["café","✓"]}\n'
        if case == "tab-json-invalid":
            incoming = '{"version": }\n'
        elif case == "tab-json-budget":
            incoming = '{"version":2,"data":"' + 'a' * (16 * 1024) + '"}\n'
        changes = {"config.json": ('{"version":1}\n', incoming)}
        if case.startswith("tab-json-local-batch"):
            changes["profiles/stats.json"] = ('{"rating":3}\n', '{"rating":9,"name":"杭州"}\n')
        return changes
    if case.startswith("tab-kt-"):
        filename = "kotlin_resource_picker_probe.kt"
        compiled = (ROOT / "binding/src/scripts/kotlin" / filename).read_text()
        original = compiled.replace("script=KotlinResourcePickerProbe", "script=stale-source")
        if case in ("tab-kt-mismatch", "tab-kt-local-mismatch"):
            return {f"scripts/{filename}": (compiled, compiled.replace("script=KotlinResourcePickerProbe", "script=uncompiled-incoming"))}
        changes = {f"scripts/{filename}": (original, compiled)}
        if case.startswith("tab-kt-local-mixed"):
            changes.update(targeted_refresh_companions())
        if case == FILTERED_KOTLIN_SCENE_CASES[1]:
            changes["profiles/stats.json"] = ('{"rating":3}\n', '{"rating":9}\n')
        return changes
    if case.startswith("tab-cs-"):
        original = "using Godot;\npublic partial class Target : Node { public int Revision() => 1; }\n"
        if case.startswith("tab-cs-local-"):
            original = ("using Godot;\n[Tool]\npublic partial class Target : Node {\n"
                        "    private static readonly long Epoch = System.DateTime.UtcNow.Ticks;\n"
                        "    public long AssemblyEpoch() => Epoch;\n"
                        "    public int Revision() => 1;\n}\n")
        replacement = "=> ;" if case in ASSEMBLY_BUILD_CASES[1:] else "=> 2;"
        changes = {"Target.cs": (original, original.replace("=> 1;", replacement))}
        if case.startswith("tab-cs-local-mixed"):
            changes.update(targeted_refresh_companions())
        if case == FILTERED_SCENE_CASES[1]:
            changes["profiles/stats.json"] = ('{"rating":3}\n', '{"rating":9}\n')
        elif case in FILTERED_SCENE_CASES:
            neighbor = "using Godot;\npublic partial class Neighbor : Node { public int Value() => 3; }\n"
            changes["Neighbor.cs"] = (neighbor, neighbor.replace("=> 3", "=> 9"))
        return changes
    if case.startswith("tab-gd-"):
        original = "extends Node\nfunc revision() -> int:\n\treturn 1\n"
        return {"target.gd": (original, original.replace("return 1", "return 2"))}
    if case == "tab-multi":
        return {"notes.txt": ("original notes\n", "incoming notes\n"),
                "docs/notes.txt": ("original second\n", "incoming second\n")}
    if case == "tab-crlf":
        return {"notes.txt": ("original notes\n", "incoming notes\r\n")}
    if case.startswith("tab-"):
        return {"notes.txt": ("original notes\n", "incoming notes\n")}
    if case in ("larger-retain-last-dir", "larger-keep-dir"):
        return {"levels/intro.txt": ("introduction", None), "levels/outro.txt": ("epilogue", None)}
    if case == "larger-multi-new-dir":
        return {**changes_for("larger-mixed-new-dir"), "quests/start.txt": (None, "quest")}
    if case == "larger-mixed-new-dir":
        return {"levels/intro.txt": (None, "introduction"), "levels/outro.txt": (None, "epilogue"),
                "retired.txt": ("previous", None), "stable/notes.txt": ("before", "after"),
                "stable/added.txt": (None, "new note")}
    if case in ("larger-new-dir", "larger-dir-collision"):
        return {"levels/intro.txt": (None, "introduction"), "levels/outro.txt": (None, "epilogue")}
    if case == "larger-folded-batch":
        return {"assets/shirt.gd": (OLD, None), "assets/Shirt.gd": (None, NEW),
                "maps/Café.txt": ("old name", None), "maps/Cafe\u0301.txt": (None, "new name"),
                "stable.txt": ("before", "after"), "nested/new/note.txt": (None, "new note")}
    if case in ("larger-case-rename", "larger-case-rename-open"):
        return {"assets/shirt.gd": (OLD, None), "assets/Shirt.gd": (None, NEW)}
    if case == "larger-unicode-rename":
        return {"assets/Café.txt": (OLD, None), "assets/Cafe\u0301.txt": (None, NEW)}
    if case == "larger-underscore-parent":
        return {"_empty/_nested/_asset.txt": (None, "first tracked leaf\n")}
    if case in ("larger-empty-parent", "larger-missing-parent"):
        return {"empty/nested/asset.txt": (None, "first tracked leaf\n")}
    if case == "larger-mixed-nested-dir":
        return {"outer/deep/notes.txt": (None, "fresh root"), "stable/sub/arena/new.txt": (None, "fresh child"),
                "stable/original.txt": ("old note", "updated note")}
    if case == "larger-last-file":
        return {"empty/nested/asset.txt": ("last tracked leaf\n", None)}
    if case.startswith(("expanded-", "larger-")):
        larger = case.startswith("larger-")
        count = LARGER_FILE_LIMIT if larger else EXPANDED_FILE_LIMIT + (case == "expanded-over-count")
        depth = LARGER_PARENT_LIMIT if larger else EXPANDED_PARENT_LIMIT + (case == "expanded-over-depth")
        if case in ("expanded-open", "expanded-late-open", "expanded-late-disk", "expanded-no-grant",
                    "expanded-over-depth", "larger-open"):
            count = 2
        parent = "/".join(f"p{i}" for i in range(depth))
        changes = {f"{parent}/victim.gd": (OLD, NEW)}
        if case in ("expanded-payload", "expanded-payload-over"):
            excess = case == "expanded-payload-over"
            changes[f"{parent}/large.txt"] = ("a" * MAX_EXPANDED_PAYLOAD, "b" * (MAX_EXPANDED_PAYLOAD + excess))
            return changes
        if count > 2:
            changes[f"{parent}/retired.txt"] = ("preserved in archive\n", None)
            changes[f"{parent}/added.txt"] = (None, "added via menu\n")
        changes.update({f"{parent}/notes {i:03}.txt": (f"before={i}\n", f"after={i}\n")
                        for i in range(count - len(changes))})
        return changes
    if case == "mixed":
        return {
            "story notes.txt": (OLD, NEW),
            "maps/zone/level/旧 notes.md": ("old translated notes\n", "new translated notes\n"),
            "maps/zone/level/retired.md": ("archived chapter\n", None),
            "maps/zone/level/new.md": (None, "new chapter\n"),
        }
    counts = {"small-set": 2, "wide-set": 5, "extended-set": 9, "full-root-set": 64, "over-limit": 65,
              "nested-large-mixed": 33}
    if case in counts:
        prefix = "maps/" if case == "nested-large-mixed" else ""
        files = {f"{prefix}notes {n:02}.txt": (f"original {n}\n", f"incoming {n}\n")
                 for n in range(counts[case])}
        if case == "nested-large-mixed":
            files[f"{prefix}notes 00.txt"] = (None, "added\n")
        return files
    if case.startswith("deep-"):
        depth = 9 if case == "deep-over-depth" else 8
        parent = "/".join(f"layer-{i}" for i in range(depth))
        if case == "deep-set":
            return {f"{parent}/notes {i:02}.txt": (f"original {i}\n", f"incoming {i}\n") for i in range(64)}
        changes = {f"{parent}/victim.gd": (OLD, NEW)}
        if case == "deep-remove-parent":
            return {f"{parent}/victim.gd": (OLD, None)}
        if case in ("deep-mixed", "deep-large-mixed"):
            changes[f"{parent}/added.txt"] = (None, "added\n")
            changes[f"{parent}/retired.txt"] = ("retired\n", None)
            if case == "deep-large-mixed":
                changes.update({f"{parent}/more {i:02}.txt": (f"original {i}\n", f"incoming {i}\n")
                                for i in range(61)})
        return changes
    if case == "new-parent":
        return {"maps/new.txt": (None, "new chapter\n")}
    if case == "unsupported-type":
        return {"asset.data": ("old\n", "new\n")}
    if case == "open-batch":
        return {"victim.gd": (OLD, NEW), "notes.txt": ("original notes\n", "incoming notes\n")}
    if case in ("open", "late-open"):
        return {"victim.gd": (OLD, NEW)}
    return {"story notes.txt": (OLD, NEW)}


def write_paths(root, contents):
    for path, value in sorted(contents.items(), key=lambda item: item[1] is not None):
        target = root / path
        if value is None:
            target.unlink(missing_ok=True)
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(value)


def read_paths(root, paths, *, exact_parents=False):
    result = {}
    for path in paths:
        target = root / path
        exact = target.parent.is_dir() and any(entry.name == target.name for entry in target.parent.iterdir())
        if exact and exact_parents:
            exact = all(parent.name in os.listdir(parent.parent) for parent in target.parents if parent != root and root in parent.parents)
        result[path] = target.read_bytes().decode() if exact else None
    return result

def build_csharp_fixture(engine, project, root, dotnet, launch):
    assembly = "LinkedPullProbe"
    (project / (assembly + ".csproj")).write_text(
        '<Project Sdk="Godot.NET.Sdk/4.8.0">\n'
        '<PropertyGroup><TargetFramework>net10.0</TargetFramework>'
        '<EnableDynamicLoading>true</EnableDynamicLoading></PropertyGroup>\n</Project>\n')
    packages = engine.parents[1] / "Resources/GodotSharp/Tools/nupkgs"
    assert (packages / "Godot.NET.Sdk.4.8.0.nupkg").is_file()
    (project / "NuGet.Config").write_text(
        f'<configuration><packageSources><clear/><add key="Godot" value={quoteattr(str(packages))}/>'
        '</packageSources></configuration>\n')
    with (project / "project.godot").open("a") as settings:
        settings.write(f'\n[dotnet]\nproject/assembly_name="{assembly}"\n')
    env = dict(os.environ, **launch)
    env["NUGET_PACKAGES"] = str(root / "nuget-packages")
    compiled = subprocess.run([str(dotnet), "build", "--no-incremental"], cwd=project, env=env,
                              text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=120)
    print(compiled.stdout, end="")
    assert compiled.returncode == 0, compiled.stdout
    dll = project / ".godot/mono/temp/bin/Debug" / (assembly + ".dll")
    assert dll.is_file()
    return dll


def check(case, engine, extension_dir):
    with tempfile.TemporaryDirectory(prefix="godot-linked-file-editor-") as work:
        root = Path(work).resolve()
        (root / "home").mkdir()
        primary = root / "primary"
        primary.mkdir()
        git(primary, "init", "-qb", "main")
        git(primary, "config", "core.precomposeunicode", "false")
        changes = changes_for(case)
        leaf = next(iter(changes))
        before = {path: pair[0] for path, pair in changes.items()}
        after = {path: pair[1] for path, pair in changes.items()}
        write_paths(primary, before)
        if case == "tab-builtin-dirty" or case in EMBEDDED_READER_CASES:
            saved_script = "extends Node\n"
            if case in EMBEDDED_READER_CASES[2:]:
                saved_script += r'# Quotes \"Godot\" and a backslash \\ remain part of the source.' + "\n"
            (primary / "offline.tscn").write_text(
                '[gd_scene load_steps=2 format=3]\n[sub_resource type="GDScript" id="GDScript_buffer"]\n'
                f'script/source = "{saved_script}"\n[node name="Offline" type="Node"]\n'
                'script = SubResource("GDScript_buffer")\n')
        attached_path = "attached.gd"
        if case in FILTERED_KOTLIN_SCENE_CASES:
            attached_path = "Independent.cs"
            (primary / attached_path).write_text(
                "using Godot;\n[Tool]\npublic partial class Independent : Node {}\n")
            (primary / "scope_scene.tscn").write_text(
                '[gd_scene load_steps=2 format=3]\n'
                '[ext_resource type="Script" path="res://Independent.cs" id="1"]\n'
                '[node name="Scope" type="Node"]\n'
                '[node name="Independent" type="Node" parent="."]\nscript = ExtResource("1")\n')
        elif case.startswith("tab-gd-scene") or case in FILTERED_SCENE_CASES:
            if case.startswith("tab-gd-scene-kotlin") or case in FILTERED_SCENE_CASES:
                attached_path = "scripts/tool_store.kt"
                (primary / "scripts").mkdir(exist_ok=True)
                source = ROOT / "binding/src/scripts/kotlin/tool_store.kt"
                (primary / attached_path).write_bytes(source.read_bytes())
            else:
                (primary / attached_path).write_text("extends Node\n# separate scene resource\n")
            (primary / "scope_scene.tscn").write_text(
                '[gd_scene load_steps=3 format=3]\n'
                f'[ext_resource type="Script" path="res://{leaf}" id="1"]\n'
                f'[ext_resource type="Script" path="res://{attached_path}" id="2"]\n'
                '[node name="Scope" type="Node"]\nscript = ExtResource("1")\n'
                '[node name="Independent" type="Node" parent="."]\nscript = ExtResource("2")\n')
        if case in ("tab-unrelated", "tab-global-redo-boundary") or case.startswith(("tab-reader-", "tab-json-local-", "tab-kt-local-", "tab-cs-local-")):
            (primary / "unrelated.txt").write_text("unrelated text\n")
        if case in JSON_HISTORY_READERS:
            (primary / "unrelated.json").write_text('{"reader":"unchanged"}\n')
        config_reader = None
        if case in CONFIG_READER_CASES:
            config_reader = "unrelated.yaml" if case == CONFIG_READER_CASES[1] else "unrelated.cfg"
            text = "setting: unchanged\n" if config_reader.endswith(".yaml") else "[reader]\nsetting=unchanged\n"
            (primary / config_reader).write_text(text)
        (primary / "unrelated.gd").write_text("extends Node\n# original unrelated\n")
        native_reader = None
        if "-native-gdscript-" in case:
            native_reader = "unrelated.gd"
        elif case in (*NATIVE_KOTLIN_READERS, *CROSS_NATIVE_READERS, *DRAFT_KOTLIN_READERS):
            filename = "tool_store.kt" if case in CROSS_NATIVE_READERS else "button_virtuals.kt"
            native_reader = "scripts/" + filename
            (primary / native_reader).write_bytes((ROOT / "binding/src/scripts/kotlin" / filename).read_bytes())
        elif case in (*NATIVE_CSHARP_READERS, *DRAFT_CSHARP_READERS, *ASSEMBLY_BUILD_CASES):
            native_reader = "Reader.cs"
            contents = "using Godot;\npublic partial class Reader : Node {}\n"
            if case in ASSEMBLY_BUILD_CASES:
                contents = ("using Godot;\n[Tool]\npublic partial class Reader : Node {\n"
                            "    private static readonly long Epoch = System.DateTime.UtcNow.Ticks;\n"
                            "    public long AssemblyEpoch() => Epoch;\n}\n")
            (primary / native_reader).write_text(contents)
        git(primary, "add", "-A")
        git(primary, *AUTHOR, "commit", "-qm", "base")
        old = git(primary, "rev-parse", "HEAD").strip()
        if case in FOLDED_DIRECTORY_NAMES:
            original, incoming = FOLDED_DIRECTORY_NAMES[case]
            git(primary, "mv", f"assets/{original}", "assets/intermediate")
            git(primary, "mv", "assets/intermediate", f"assets/{incoming}")
        elif case in ("larger-case-rename", "larger-case-rename-open", "larger-unicode-rename", "larger-folded-batch"):
            renamed = list(changes)[:4] if case == "larger-folded-batch" else list(changes)
            for previous, incoming in zip(renamed[::2], renamed[1::2], strict=True):
                temporary = str(Path(previous).with_name("intermediate"))
                git(primary, "mv", previous, temporary)
                git(primary, "mv", temporary, incoming)
                (primary / incoming).write_text(after[incoming])
            write_paths(primary, {path: value for path, value in after.items() if path not in renamed})
        else:
            write_paths(primary, after)
        git(primary, "add", "-A")
        git(primary, *AUTHOR, "commit", "-qm", "incoming")
        new = git(primary, "rev-parse", "HEAD").strip()
        git(primary, "update-ref", REF, new)
        linked = root / 'linked $literal'
        git(primary, "worktree", "add", "-qb", "checked-out", str(linked), old)
        admin = Path(git(linked, "rev-parse", "--absolute-git-dir").strip())
        prepare(linked, extension_dir, False)
        shutil.copytree(ROOT / "editor-addons" / ADDON, linked / "addons" / ADDON)
        (linked / "project.godot").write_text(PROJECT)
        (linked / "addons/probe/probe.gd").write_text(PROBE)
        (linked / "commits.json").write_text(json.dumps({
            "mode": case, "leaf": leaf, "new": new, "refused": case in REFUSED,
            "incoming_sha": hashlib.sha256(str(after[leaf]).encode()).hexdigest(),
            "attached_path": attached_path, "native_reader": native_reader,
            "apply_menu": "Verify and Apply Larger Linked Git Files" if case.startswith("larger-") else
            "Verify and Apply Expanded Linked Git Files" if (case.startswith("expanded-") or case == OVERSIZED_OPEN_CSHARP) and
            case != "expanded-legacy-limit" else "Verify and Apply Linked Git Files",
            "expected": "Applied verified linked Pull" if case in APPLIED else EXPECTED.get(case, ""),
            "changes": [f"{'Add' if pair[0] is None else 'Delete' if pair[1] is None else 'Replace'} {path}"
                        for path, pair in changes.items()],
        }))
        tool_home = linked if case in ("foreign-tool", "aliased-tool") else root / 'tools $literal "quoted"'
        tool_home.mkdir(exist_ok=True)
        for source in ("linked_pull_apply.py", "linked_pull_recovery.py"):
            shutil.copy2(ROOT / source, tool_home / source)
        tool = tool_home / "linked_pull_apply.py"
        if case == "aliased-tool":
            alias = root / "aliased"
            alias.symlink_to(tool_home, target_is_directory=True)
            tool = alias / tool.name
        launch = {"GODOT_KOTLIN_LINKED_PULL_PYTHON": str(Path(sys.executable).resolve())}
        managed_library = None
        using_dotnet = case.startswith("tab-cs-") or case in FILTERED_KOTLIN_SCENE_CASES
        if using_dotnet:
            dotnet = Path(shutil.which("dotnet") or "/usr/local/share/dotnet/dotnet").resolve()
            launch.update(DOTNET_ROOT=str(dotnet.parent), DOTNET_CLI_HOME=str(root / "dotnet-home"),
                          DOTNET_CLI_TELEMETRY_OPTOUT="1", DOTNET_NOLOGO="1")
            if case.startswith("tab-cs-local-") or case in FILTERED_KOTLIN_SCENE_CASES:
                managed_library = build_csharp_fixture(engine, linked, root, dotnet, launch)
                managed_digest = hashlib.sha256(managed_library.read_bytes()).hexdigest()
            if case in ASSEMBLY_BUILD_CASES:
                launch["GODOT_KOTLIN_FIXTURE_BUILD_DOTNET"] = str(dotnet)
                launch["NUGET_PACKAGES"] = str(root / "nuget-packages")
        if case.startswith(("tab-kt-", "tab-cs-local-mixed")) or case == "tab-gd-scene-kotlin":
            launch["GODOT_KOTLIN_EDITOR_LAUNCHER"] = "1"
        elif case == "tab-gd-scene-kotlin-external":
            launch["GODOT_KOTLIN_EDITOR_LAUNCHER"] = "0"
        if case != "no-tool":
            launch["GODOT_KOTLIN_LINKED_PULL_TOOL"] = str(tool)
        if case not in ("no-grant", "expanded-no-grant"):
            launch["GODOT_KOTLIN_VCS_SWITCH_WORKTREE_ROOT"] = str(linked)
        live = linked / leaf
        if case in ("larger-empty-parent", "larger-underscore-parent"):
            live.parent.mkdir(parents=True)
            (live.parent / "personal.txt").write_text("untracked sibling\n")
        directory_before = (live.parent.stat().st_dev, live.parent.stat().st_ino) if live.parent.is_dir() else None
        if case == "larger-keep-dir":
            (live.parent / "personal.txt").write_text("mine")
        if case in FOLDED_DIRECTORY_NAMES:
            personal = live.parent / "personal.txt"
            personal.write_text("untracked directory content")
            stable_inodes = {path: path.lstat().st_ino for path in (live.parent, live, personal, admin / "index")}
        if case == "larger-dir-collision":
            live.parent.mkdir()
            live.write_text("user-owned content")
            before[leaf] = "user-owned content"
        if case == "dirty":
            live.write_text("outside editor\n")
        if case.startswith("tab-"):
            stamp = int(time.time()) + (600 if case == "tab-timestamp" else -60)
            for path in changes:
                os.utime(linked / path, (stamp, stamp))
            if case.startswith("tab-gd-scene") or case in (*FILTERED_SCENE_CASES, *FILTERED_KOTLIN_SCENE_CASES):
                os.utime(linked / attached_path, (stamp, stamp))
            if case == "tab-global-redo-boundary" or case.startswith(("tab-reader-", "tab-json-local-", "tab-kt-local-", "tab-cs-local-")):
                scripted_reader = case.startswith(("tab-kt-local-mixed", "tab-cs-local-")) and "-unsaved-active-reader" not in case
                reader_path = native_reader or ("unrelated.gd" if scripted_reader else "unrelated.txt")
                if case in JSON_HISTORY_READERS:
                    reader_path = "unrelated.json"
                if case in EMBEDDED_READER_CASES:
                    reader_path = "offline.tscn"
                os.utime(linked / (config_reader or reader_path), (stamp, stamp))
        refs = git(primary, "show-ref")
        primary_index = (primary / ".git/index").read_bytes()
        linked_index = (admin / "index").read_bytes()
        unrelated = (linked / "unrelated.gd").read_bytes()
        reader_witness = "unrelated.json" if case in JSON_HISTORY_READERS else native_reader
        if case in (*MANUAL_REFRESH_CASES[:3], MANUAL_SCOPE_KOTLIN):
            reader_witness = "unrelated.txt"
        if case == MANUAL_SCOPE_CSHARP:
            reader_witness = "unrelated.gd"
        reader_witness = config_reader or reader_witness
        if case in EMBEDDED_READER_CASES:
            reader_witness = "offline.tscn"
        reader_file = linked / reader_witness if reader_witness else None
        if reader_file:
            attributes = reader_file.lstat()
            reader_before = reader_file.read_bytes(), attributes.st_ino, attributes.st_mtime_ns
        timeout = 240 if case in ("expanded-max", "larger-max") else (120 if case in SERIAL_CASES else 45)
        version = {"expected_version": "4.8.stable.mono.official.6b1d9928d"} if using_dotnet else {}
        result = run(engine, linked, "--editor", write=True, launch_options=launch, timeout=timeout, **version)["output"]
        assert f"VCS_LINKED_FILE case={case} outcome=true undo=true cleanup=true ok=true" in result
        if case == OVERSIZED_OPEN_CSHARP:
            assert "VCS_LINKED_SCOPED_OVERSIZED preview_exposed=false published=false tab_stale=false" in result
        factory = "factory: allocated=0 freed=0 live=0" if case == "tab-global-redo-boundary" else "factory: allocated=1 freed=1 live=0"
        assert "ERROR:" not in result and factory in result
        if managed_library is not None:
            if case == ASSEMBLY_BUILD_CASES[2]:
                assert not managed_library.exists()
                print(f"VCS_LINKED_CSHARP_ASSEMBLY case={case} missing=true", flush=True)
            else:
                observed_digest = hashlib.sha256(managed_library.read_bytes()).hexdigest()
                unchanged = observed_digest == managed_digest
                assert unchanged == (case != ASSEMBLY_BUILD_CASES[0])
                print(f"VCS_LINKED_CSHARP_ASSEMBLY case={case} unchanged={str(unchanged).lower()} "
                      f"sha256={observed_digest}", flush=True)
        assert (primary / ".git/index").read_bytes() == primary_index
        exact_parents = case in FOLDED_DIRECTORY_NAMES
        assert read_paths(primary, changes, exact_parents=exact_parents) == after
        assert (linked / "unrelated.gd").read_bytes() == unrelated
        if reader_file:
            before_bytes, reader_inode, reader_mtime = reader_before
            expected_bytes = before_bytes + b"// late disk edit\n" if case.endswith(("-late-disk", "-unsaved-active-reader-disk")) else before_bytes
            if case == EMBEDDED_READER_CASES[1]:
                expected_bytes = before_bytes + b"; late scene edit\n"
            attributes = reader_file.lstat()
            assert (reader_file.read_bytes(), attributes.st_ino) == (expected_bytes, reader_inode)
            assert attributes.st_mtime_ns > reader_mtime
            print(f"VCS_LINKED_NATIVE_READER_DISK case={case} same_inode=true retimed=true "
                  f"late_edit_retained={str(expected_bytes != before_bytes).lower()}", flush=True)
        if case in APPLIED:
            assert read_paths(linked, changes) == after
            assert git(linked, "diff", "--name-only") == "" and git(linked, "diff", "--cached", "--name-only") == ""
            refs = refs.replace(f"{old} refs/heads/checked-out\n", f"{new} refs/heads/checked-out\n")
            archive = admin / "kotlin-pull-completed"
            manifest = json.loads((archive / "manifest.json").read_text())
            if case == "deep-set":
                assert manifest["schema"] == "godot-kotlin-linked-pull-9" and len(manifest["parents"]) == 8
            if case in ("deep-mixed", "deep-large-mixed", "nested-large-mixed"):
                assert manifest["schema"] == "godot-kotlin-linked-pull-10"
                assert len(manifest["parents"]) == (1 if case == "nested-large-mixed" else 8)
            if case == "expanded-max":
                assert manifest["schema"] == EXPANDED_SCHEMA and len(manifest["parents"]) == EXPANDED_PARENT_LIMIT
                assert len(manifest["paths"]) == EXPANDED_FILE_LIMIT
            if case == "larger-max":
                assert manifest["schema"] == LARGER_SCHEMA and len(manifest["parents"]) == LARGER_PARENT_LIMIT
                assert len(manifest["paths"]) == LARGER_FILE_LIMIT
            if case == "expanded-payload":
                assert manifest["schema"] == EXPANDED_SCHEMA
                assert max(record[4] for _, _, pair in journal_files(manifest) for record in pair) == MAX_EXPANDED_PAYLOAD
            originals = {path: (archive / slot).read_text() if (archive / slot).is_file() else None
                         for path, slot, _ in journal_files(manifest)}
            assert originals == before
        else:
            if case in ("dirty", "late-disk", "deep-late-disk", "expanded-late-disk"):
                before[leaf] = "outside editor\n"
            assert read_paths(linked, changes, exact_parents=exact_parents) == before
            assert (admin / "index").read_bytes() == linked_index
            assert not list(admin.glob("kotlin-pull-*"))
        if exact_parents:
            assert {path: path.lstat().st_ino for path in stable_inodes} == stable_inodes
            assert personal.read_text() == "untracked directory content"
        if case == "larger-retain-last-dir":
            assert live.parent.is_dir() and not list(live.parent.iterdir())
        if case == "larger-keep-dir":
            assert (live.parent / "personal.txt").read_text() == "mine"
        if case == "new-parent":
            assert not (linked / "maps").exists()
        if case == "larger-missing-parent":
            assert (linked / "empty/nested/asset.txt").is_file()
        if case in ("larger-empty-parent", "larger-underscore-parent", "larger-last-file"):
            assert (live.parent.stat().st_dev, live.parent.stat().st_ino) == directory_before
        if case in ("larger-empty-parent", "larger-underscore-parent"):
            assert (live.parent / "personal.txt").read_text() == "untracked sibling\n"
        if case == "larger-last-file":
            assert not list(live.parent.iterdir())
        assert git(primary, "show-ref") == refs and not list((primary / ".git").rglob("*.lock"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", type=Path, default=ROOT / "tools/Godot.app/Contents/MacOS/Godot")
    parser.add_argument("--extension-dir", type=Path, default=ROOT / "test-project/addons/godot-kotlin")
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--case", choices=(*CASES, *CSHARP_TAB_CASES), action="append")
    selection.add_argument("--shard", type=int, choices=range(1, 5),
                           help="select one of four round-robin groups excluding the serial cases")
    selection.add_argument("--serial-heavy", action="store_true",
                           help="select the large verified file batches for a separate serial phase")
    args = parser.parse_args()
    cases = args.case or CASES
    if args.shard is not None:
        parallel = tuple(case for case in CASES if case not in SERIAL_CASES)
        cases = parallel[args.shard - 1::4]
    elif args.serial_heavy:
        cases = [case for case in CASES if case in SERIAL_CASES]
    for case in cases:
        check(case, args.engine, args.extension_dir)
        print(f"VCS_LINKED_FILE_CASE case={case} passed", flush=True)
    print(f"VCS_LINKED_FILE_RESULT cases={len(cases)} failures=0")


if __name__ == "__main__":
    main()
