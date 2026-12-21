#!/usr/bin/env python3
"""Exercise the native Kotlin Git status adapter through Godot's headless editor startup."""

import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
EXTENSION = "res://addons/godot-kotlin/godot_kotlin.gdextension"
EXPECTED_VERSION = "4.8.stable.official.6b1d9928d"
SHELL_MARKER = "P5_220_SHELL_MARKER"
FILE_SHELL_MARKER = "P5_264_FILE_SHELL_MARKER"
FILTER_MARKER = "P5_220_FILTER_MARKER"
PROJECT = """config_version=5
[application]
config/name="{name}"
[editor]
version_control/plugin_name="KotlinGitStatus"
version_control/autoload_on_startup=true
[editor_plugins]
enabled=PackedStringArray("res://addons/probe/plugin.cfg")
"""
EDITOR_PROBE = r'''@tool
extends EditorPlugin

func _enter_tree() -> void:
	_run.call_deferred()

func _run() -> void:
	await get_tree().process_frame
	await get_tree().process_frame
	var positive := FileAccess.file_exists("res://positive")
	var native := ClassDB.get_parent_class(&"KotlinGitStatus") == &"EditorVCSInterface"
	var discoverable := "KotlinGitStatus" in ClassDB.get_inheriters_from_class(&"EditorVCSInterface")
	var temporary := ClassDB.instantiate(&"KotlinGitStatus") as KotlinGitStatus
	var constructed := temporary != null and temporary.get_class() == "KotlinGitStatus"
	var buffer_diff_ok := temporary != null and _indexed_buffer_probe(temporary, positive)
	if temporary != null and positive and FileAccess.file_exists("res://large-buffer.txt"):
		buffer_diff_ok = _large_indexed_buffer_probe(temporary) and buffer_diff_ok
	if temporary != null:
		temporary.free()
	var trees: Array[Dictionary] = []
	var stage_button: Button
	var unstage_button: Button
	var refresh_button: Button
	var commit_button: Button
	var commit_message: TextEdit
	var file_tree: Tree
	var file_item: TreeItem
	var history_ok := false
	var rename_tree: Tree
	var rename_item: TreeItem
	var delete_tree: Tree
	var delete_item: TreeItem
	var copy_tree: Tree
	var copy_item: TreeItem
	var gitlink_tree: Tree
	var gitlink_item: TreeItem
	var branch_ok := false
	for node in _descendants(get_editor_interface().get_base_control()):
		if node is Tree and node.get_root() != null:
			var rows := {}
			for item in node.get_root().get_children():
				if item.has_meta(&"file_path"):
					rows[item.get_meta(&"file_path")] = item.get_meta(&"change_type")
					if item.get_meta(&"file_path") == "shared.txt" and item.get_button_count(0) == 2:
						file_tree = node
						file_item = item
				var history = item.get_metadata(0)
				if history is Dictionary and history.get(&"commit_title") == "Rename committed files":
					rename_tree = node
					rename_item = item
				if history is Dictionary and history.get(&"commit_title") == "Delete committed files":
					delete_tree = node
					delete_item = item
				if history is Dictionary and history.get(&"commit_title") == "Copy committed files":
					copy_tree = node
					copy_item = item
				if history is Dictionary and history.get(&"commit_title") == "Change committed Git links":
					gitlink_tree = node
					gitlink_item = item
				if history is Dictionary and history.get(&"commit_title") == "Isolated baseline":
					history_ok = history.get(&"commit_author") == "Parity Probe"
					history_ok = history_ok and history.get(&"commit_subtitle") == "Parity commit body"
			if not rows.is_empty():
				trees.append(rows)
		elif node is Button and node.accessibility_name == "Stage all changes":
			stage_button = node
		elif node is Button and node.accessibility_name == "Unstage all changes":
			unstage_button = node
		elif node is Button and node.tooltip_text == "Detect new changes":
			refresh_button = node
		elif node is Button and node.text == "Commit Changes":
			commit_button = node
		elif node is TextEdit and node.accessibility_name == "Commit Message":
			commit_message = node
		elif node is OptionButton and node.tooltip_text == "Branches" and node.selected >= 0:
			branch_ok = node.get_item_text(node.selected) == "parity-main"
	var staged := {"new.txt": 0, "shared.txt": 1}
	var unstaged := {'含引号 "quoted".txt': 1, "shared.txt": 1}
	var rows_ok := trees.size() == 2 and staged in trees and unstaged in trees
	var diff_ok := false
	if positive and file_item != null:
		file_item.select(0)
		file_tree.item_selected.emit()
		for node in _descendants(get_editor_interface().get_base_control()):
			if node is RichTextLabel:
				var text: String = node.get_parsed_text()
				if "File: shared.txt" in text and "unstaged too" in text and "staged" in text:
					diff_ok = true
	var rename_ok := false
	var metadata_ok := false
	if positive and rename_item != null:
		rename_item.select(0)
		rename_tree.item_selected.emit()
		for node in _descendants(get_editor_interface().get_base_control()):
			if node is RichTextLabel:
				var history_diff: String = node.get_parsed_text()
				if 'File: moved "純".txt' in history_diff and 'File: moved edit.txt' in history_diff:
					rename_ok = "File: /dev/null" not in history_diff and "@@" in history_diff
					rename_ok = rename_ok and "original content" in history_diff and "updated content" in history_diff
					rename_ok = rename_ok and "unchanged outside hunk" not in history_diff and "pure payload" not in history_diff
					metadata_ok = history_diff.count('File: mode "純".sh') == 1
					metadata_ok = metadata_ok and history_diff.count("File: data b/nested binary.bin") == 1
					metadata_ok = metadata_ok and history_diff.count("File: added empty.txt") == 1
					metadata_ok = metadata_ok and history_diff.count("@@") == 2 and "binary payload" not in history_diff
	var delete_ok := false
	if positive and delete_item != null:
		delete_item.select(0)
		delete_tree.item_selected.emit()
		for node in _descendants(get_editor_interface().get_base_control()):
			if node is RichTextLabel:
				var deletion_diff: String = node.get_parsed_text()
				if 'File: deleted "旧".bin' in deletion_diff:
					delete_ok = deletion_diff.count('File: deleted "旧".bin') == 1
					delete_ok = delete_ok and deletion_diff.count("File: deleted empty.txt") == 1
					delete_ok = delete_ok and deletion_diff.count("File: deleted text.txt") == 1
					delete_ok = delete_ok and "File: /dev/null" not in deletion_diff
					delete_ok = delete_ok and "removed text payload" in deletion_diff and "deleted binary payload" not in deletion_diff
					delete_ok = delete_ok and deletion_diff.count("@@") == 2
	var copy_ok := false
	if positive and copy_item != null:
		copy_item.select(0)
		copy_tree.item_selected.emit()
		for node in _descendants(get_editor_interface().get_base_control()):
			if node is RichTextLabel:
				var copy_diff: String = node.get_parsed_text()
				if 'File: copied "複".txt' in copy_diff and "File: copied edit.txt" in copy_diff:
					copy_ok = copy_diff.count('File: copied "複".txt') == 1
					copy_ok = copy_ok and copy_diff.count("File: copied edit.txt") == 1
					copy_ok = copy_ok and "copy original content" in copy_diff and "copy updated content" in copy_diff
					copy_ok = copy_ok and "copy unchanged outside hunk" not in copy_diff and "copy source payload" not in copy_diff
					copy_ok = copy_ok and copy_diff.count("@@") == 2
	var gitlink_requested := FileAccess.file_exists("res://gitlink_history")
	var gitlink_ok := false
	var eof_ok := false
	if positive and gitlink_item != null:
		gitlink_item.select(0)
		gitlink_tree.item_selected.emit()
		for node in _descendants(get_editor_interface().get_base_control()):
			if node is RichTextLabel:
				var link_diff: String = node.get_parsed_text()
				if 'File: modules/added "新"' in link_diff:
					gitlink_ok = link_diff.count('File: modules/added "新"') == 1
					gitlink_ok = gitlink_ok and link_diff.count("File: modules/changed") == 1
					gitlink_ok = gitlink_ok and link_diff.count("File: modules/deleted") == 1
					gitlink_ok = gitlink_ok and "File: /dev/null" not in link_diff
					gitlink_ok = gitlink_ok and link_diff.count("Subproject commit ") == 4
					for digit in ["1", "2", "3", "4"]:
						gitlink_ok = gitlink_ok and ("Subproject commit " + digit.repeat(40)) in link_diff
					eof_ok = link_diff.count("File: eof newline.txt") == 1 and link_diff.count("File: eof no newline.txt") == 1
					eof_ok = eof_ok and link_diff.count("same final content") == 2 and link_diff.count("second final content") == 2
					eof_ok = eof_ok and link_diff.count("No newline at end of file") == 2
	var mode := FileAccess.get_file_as_string("res://mutation_mode") if FileAccess.file_exists("res://mutation_mode") else ""
	var reload_ok := false
	var local_actions_ok := false
	var mutation_requested := false
	if positive and rows_ok and stage_button != null:
		if mode == "write" and refresh_button != null and unstage_button != null and commit_button != null and commit_message != null:
			reload_ok = GDExtensionManager.reload_extension("res://addons/godot-kotlin/godot_kotlin.gdextension") == GDExtensionManager.LOAD_STATUS_OK
			refresh_button.pressed.emit()
			unstage_button.pressed.emit()
			stage_button.pressed.emit()
			commit_message.text = "Headless editor commit\n\nExplicit local write"
			commit_message.text_changed.emit()
			commit_button.pressed.emit()
			local_actions_ok = _local_actions()
			mutation_requested = true
		elif mode != "write":
			stage_button.pressed.emit()
			mutation_requested = true
	var result := DisplayServer.get_name() == "headless" and native and discoverable and constructed and buffer_diff_ok
	result = result and (rows_ok and branch_ok and history_ok and diff_ok and rename_ok and metadata_ok and delete_ok and copy_ok and (not gitlink_requested or (gitlink_ok and eof_ok)) and mutation_requested if positive else trees.is_empty())
	result = result and (mode != "write" or (reload_ok and local_actions_ok))
	print("VCS_EDITOR positive=", positive, " native=", native, " discoverable=", discoverable,
		" constructed=", constructed, " rows=", JSON.stringify(trees), " branch=", branch_ok,
		" history=", history_ok, " diff=", diff_ok, " mode=", mode, " reload=", reload_ok,
		" mutation_requested=", mutation_requested, " local_actions=", local_actions_ok, " history_rename=", rename_ok, " history_metadata=", metadata_ok, " history_delete=", delete_ok, " history_copy=", copy_ok, " history_gitlinks=", gitlink_ok, " history_eof=", eof_ok, " ok=", result)
	get_tree().quit(int(not result))

func _indexed_buffer_probe(adapter: KotlinGitStatus, positive: bool) -> bool:
	var editor_buffer := TextEdit.new()
	editor_buffer.text = "editor buffer"
	var direct: Dictionary = adapter.indexed_buffer_diff("res://shared.txt", editor_buffer.text)
	var dynamic: Dictionary = adapter.call(&"indexed_buffer_diff", "shared.txt", editor_buffer.text)
	editor_buffer.free()
	var refused_paths := ["../shared.txt", "absent.txt", "binary.bin", ".git/config"]
	var refusal_ok := true
	for path in refused_paths:
		var refused: Dictionary = adapter.indexed_buffer_diff(path, "new")
		refusal_ok = refusal_ok and refused.get("ok") == false and refused.get("hunks") == []
	var unchanged: Dictionary = adapter.indexed_buffer_diff("shared.txt", "staged")
	var clean_ok: bool = unchanged.get("ok") == positive and unchanged.get("hunks") == []
	var rows_ok := false
	var hunks: Array = direct.get("hunks", [])
	if positive and direct.get("ok") == true and hunks.size() == 1:
		var hunk: Dictionary = hunks[0]
		var lines: Array = hunk.get("diff_lines", [])
		var expected := [
			{"old_line_no": 1, "new_line_no": -1, "content": "staged", "status": "-"},
			{"old_line_no": -1, "new_line_no": 1, "content": "editor buffer", "status": "+"},
		]
		rows_ok = hunk.get("old_start") == 1 and hunk.get("new_start") == 1
		rows_ok = rows_ok and hunk.get("old_lines") == 1 and hunk.get("new_lines") == 1
		rows_ok = rows_ok and hunks.get_typed_builtin() == TYPE_DICTIONARY
		rows_ok = rows_ok and lines.get_typed_builtin() == TYPE_DICTIONARY and lines == expected
	elif not positive:
		rows_ok = direct.get("ok") == false and hunks.is_empty()
	var disk_unchanged := not positive or FileAccess.get_file_as_string("res://shared.txt") == "unstaged too"
	var ok: bool = direct == dynamic and clean_ok and rows_ok and refusal_ok and disk_unchanged
	print("VCS_BUFFER_DIFF positive=", positive, " identical_dispatch=", direct == dynamic, " rows=", rows_ok,
		" clean=", clean_ok, " refused=", refusal_ok, " disk_unchanged=", disk_unchanged, " ok=", ok)
	return ok

func _large_indexed_buffer_probe(adapter: KotlinGitStatus) -> bool:
	var path := "large-buffer.txt"
	var saved := FileAccess.get_file_as_string("res://" + path)
	var edit := TextEdit.new()
	edit.text = saved.replace("line 1501\n", "changed 1501\n")
	var changed: Dictionary = adapter.indexed_buffer_diff(path, edit.text)
	var typed: Dictionary = adapter.call(&"indexed_buffer_diff", path, edit.text)
	edit.free()
	var hunks: Array = changed.get("hunks", [])
	var local_edit: bool = changed.get("ok") == true and hunks.size() == 1
	if local_edit:
		var hunk: Dictionary = hunks[0]
		local_edit = hunk.get("old_start") == 1501 and hunk.get("new_start") == 1501
		local_edit = local_edit and hunk.get("old_lines") == 1 and hunk.get("new_lines") == 1
		local_edit = local_edit and hunk.get("diff_lines") == [
			{"old_line_no": 1501, "new_line_no": -1, "content": "line 1501", "status": "-"},
			{"old_line_no": -1, "new_line_no": 1501, "content": "changed 1501", "status": "+"},
		]
	var newline: Dictionary = adapter.indexed_buffer_diff(path, saved.trim_suffix("\n"))
	var newline_hunks: Array = newline.get("hunks", [])
	var eof: bool = newline.get("ok") == true and newline_hunks.size() == 1
	if eof:
		var hunk: Dictionary = newline_hunks[0]
		eof = hunk.get("old_start") == 3000 and hunk.get("new_start") == 3000
		eof = eof and hunk.get("diff_lines") == [
			{"old_line_no": 3000, "new_line_no": -1, "content": "line 3000", "status": "-"},
			{"old_line_no": -1, "new_line_no": 3000, "content": "line 3000", "status": "+"},
		]
	edit = TextEdit.new()
	edit.text = saved.replace("line 5\n", "").replace("line 2990\n", "inserted\nline 2990\n").trim_suffix("\n")
	var sparse: Dictionary = adapter.indexed_buffer_diff(path, edit.text)
	edit.free()
	var sparse_hunks: Array = sparse.get("hunks", [])
	var sparse_ok: bool = sparse.get("ok") == true and sparse_hunks.size() == 3
	if sparse_ok:
		var expected := [
			[5, 4, 1, 0, [{"old_line_no": 5, "new_line_no": -1, "content": "line 5", "status": "-"}]],
			[2989, 2989, 0, 1, [{"old_line_no": -1, "new_line_no": 2989, "content": "inserted", "status": "+"}]],
			[3000, 3000, 1, 1, [
				{"old_line_no": 3000, "new_line_no": -1, "content": "line 3000", "status": "-"},
				{"old_line_no": -1, "new_line_no": 3000, "content": "line 3000", "status": "+"},
			]],
		]
		for index in range(expected.size()):
			var hunk: Dictionary = sparse_hunks[index]
			sparse_ok = sparse_ok and [
				hunk.get("old_start"), hunk.get("new_start"), hunk.get("old_lines"),
				hunk.get("new_lines"), hunk.get("diff_lines"),
			] == expected[index]
	var adjacent: Dictionary = adapter.indexed_buffer_diff(
		path, saved.replace("line 2999\n", "changed 2999\n").trim_suffix("\n"))
	var adjacent_hunks: Array = adjacent.get("hunks", [])
	var adjacent_ok: bool = adjacent.get("ok") == true and adjacent_hunks.size() == 2
	if adjacent_ok:
		for index in range(2):
			var hunk: Dictionary = adjacent_hunks[index]
			var row := 2999 + index
			adjacent_ok = adjacent_ok and hunk.get("old_start") == row and hunk.get("new_start") == row
			adjacent_ok = adjacent_ok and hunk.get("old_lines") == 1 and hunk.get("new_lines") == 1
	# Preserve both matching edges, then show every old and new line in the dense window.
	var revised := "line 1\n" + "replacement\n".repeat(2998) + "line 3000\n"
	var broad: Dictionary = adapter.indexed_buffer_diff(path, revised)
	var broad_hunks: Array = broad.get("hunks", [])
	var dense_ok: bool = broad.get("ok") == true and broad_hunks.size() == 1
	if dense_ok:
		var hunk: Dictionary = broad_hunks[0]
		var rows: Array = hunk.get("diff_lines", [])
		dense_ok = hunk.get("old_start") == 2 and hunk.get("new_start") == 2 \
			and hunk.get("old_lines") == 2998 and hunk.get("new_lines") == 2998 and rows.size() == 5996
		if dense_ok:
			for index in range(2998):
				var line := index + 2
				dense_ok = rows[index] == {
					"old_line_no": line, "new_line_no": -1, "content": "line %d" % line, "status": "-",
				} and rows[index + 2998] == {
					"old_line_no": -1, "new_line_no": line, "content": "replacement", "status": "+",
				}
				if not dense_ok:
					break
	var oversized: Dictionary = adapter.indexed_buffer_diff(path, "replacement\n".repeat(6000))
	var refused: bool = oversized.get("ok") == false and oversized.get("hunks") == []
	var row_limit := _buffer_row_limit(adapter, path, saved)
	var disk_unchanged := FileAccess.get_file_as_string("res://" + path) == saved
	var ok: bool = local_edit and eof and sparse_ok and adjacent_ok and dense_ok and refused \
		and row_limit and disk_unchanged and changed == typed
	print("VCS_LARGE_BUFFER_DIFF local_edit=", local_edit, " eof=", eof, " sparse=", sparse_ok, " adjacent=", adjacent_ok,
		" dense=", dense_ok, " refused=", refused, " row_limit=", row_limit, " disk_unchanged=", disk_unchanged,
		" identical_dispatch=", changed == typed, " ok=", ok)
	return ok

func _buffer_row_limit(adapter: KotlinGitStatus, path: String, saved: String) -> bool:
	var at_limit: Dictionary = adapter.indexed_buffer_diff(path, saved + "appended\n".repeat(8192))
	var over_limit: Dictionary = adapter.indexed_buffer_diff(path, saved + "appended\n".repeat(8193))
	var deletion_path := "large-buffer-delete.txt"
	var deletion: Dictionary = adapter.indexed_buffer_diff(deletion_path, "deleted\n")
	var over_deletion: Dictionary = adapter.indexed_buffer_diff(deletion_path, "")
	var added: Array = at_limit.get("hunks", [])
	var removed: Array = deletion.get("hunks", [])
	if at_limit.get("ok") != true or deletion.get("ok") != true or added.size() != 1 or removed.size() != 1:
		return false
	return added[0].get("new_start") == 3001 and added[0].get("new_lines") == 8192 \
		and added[0].get("diff_lines", []).size() == 8192 \
		and removed[0].get("old_start") == 2 and removed[0].get("old_lines") == 8192 \
		and removed[0].get("diff_lines", []).size() == 8192 \
		and over_limit.get("ok") == false and over_limit.get("hunks") == [] \
		and over_deletion.get("ok") == false and over_deletion.get("hunks") == [] \
		and FileAccess.get_file_as_string("res://" + deletion_path) == "deleted\n".repeat(8193)

func _local_actions() -> bool:
	var branch_dialog: AcceptDialog
	var remote_dialog: AcceptDialog
	var remote_remove: AcceptDialog
	var branch_name: LineEdit
	var remote_name: LineEdit
	var remote_url: LineEdit
	var branches: OptionButton
	var extra: MenuButton
	for node in _descendants(get_editor_interface().get_base_control()):
		if node is AcceptDialog:
			if node.title == "Create New Branch":
				branch_dialog = node
			elif node.title == "Create New Remote":
				remote_dialog = node
			elif node.title == "Remove Remote":
				remote_remove = node
		elif node is LineEdit:
			if node.accessibility_name == "Branch Name":
				branch_name = node
			elif node.accessibility_name == "Remote Name":
				remote_name = node
			elif node.accessibility_name == "Remote URL":
				remote_url = node
		elif node is OptionButton and node.tooltip_text == "Branches":
			branches = node
		elif node is MenuButton and node.accessibility_name == "Extra options":
			extra = node
	if branch_dialog == null or remote_dialog == null or remote_remove == null or extra == null:
		return false
	if branch_name == null or remote_name == null or remote_url == null or branches == null:
		return false
	branch_name.text = "parity-next"
	branch_dialog.get_ok_button().pressed.emit()
	var branch_ok := branches.selected >= 0 and branches.get_item_text(branches.selected) == "parity-next"
	remote_name.text = "blocked"
	remote_url.text = "https://example.invalid/never-contact"
	remote_dialog.get_ok_button().pressed.emit()
	remote_name.text = "disposable"
	remote_url.text = FileAccess.get_file_as_string("res://remote_uri")
	remote_dialog.get_ok_button().pressed.emit()
	var popup := extra.get_popup()
	popup.about_to_popup.emit()
	for index in popup.item_count:
		if popup.get_item_text(index) != "Remove Remote":
			continue
		var submenu := popup.get_item_submenu_node(index)
		if submenu == null or submenu.item_count != 1 or submenu.get_item_text(0) != "disposable":
			return false
		submenu.id_pressed.emit(submenu.get_item_id(0))
		remote_remove.get_ok_button().pressed.emit()
		return branch_ok
	return false

func _descendants(root: Node) -> Array[Node]:
	var nodes: Array[Node] = [root]
	for child in root.get_children(true):
		nodes.append_array(_descendants(child))
	return nodes
'''
RUNTIME_PROBE = """extends SceneTree

func _initialize() -> void:
	var extension_loaded := GDExtensionManager.is_extension_loaded("%s")
	var adapter_exists := ClassDB.class_exists(&"KotlinGitStatus")
	var ok := DisplayServer.get_name() == "headless" and extension_loaded and not adapter_exists
	print("VCS_RUNTIME extension=", extension_loaded, " adapter=", adapter_exists, " ok=", ok)
	quit(int(not ok))
""" % EXTENSION


UNTRACKED_PROBE = r'''@tool
extends EditorPlugin

func _enter_tree() -> void:
    _run.call_deferred()

func _run() -> void:
    await get_tree().process_frame
    await get_tree().process_frame
    var mode := FileAccess.get_file_as_string("res://preview_case")
    var expected := mode != "hide" and mode != "unstage"
    var visible := false
    var refused := true
    var diff_ok := false
    var file_tree: Tree
    var file_item: TreeItem
    var unstage_button: Button
    var path := FileAccess.get_file_as_string("res://preview_path")
    var check_other := FileAccess.file_exists("res://preview_other")
    var other := FileAccess.get_file_as_string("res://preview_other") if check_other else ""
    var other_expected := FileAccess.file_exists("res://preview_other_visible")
    var matches := 0
    var other_matches := 0
    for node in _descendants(get_editor_interface().get_base_control()):
        if node is Tree and node.get_root() != null:
            for item in node.get_root().get_children():
                var name: String = item.get_meta(&"file_path", "")
                if name == path:
                    matches += 1
                    visible = true
                    file_tree = node
                    file_item = item
                if check_other and name == other:
                    other_matches += 1
                if name in ["preview-symlink.txt", "preview-ignored.txt", "preview-large.txt", "preview-folder/"] \
                    or (name == "preview-folder/sibling.txt" and mode != "unstage") \
                    or (name.begins_with("approved-dir/") and name != path and name != other):
                    refused = false
        elif node is Button and node.accessibility_name == "Unstage all changes":
            unstage_button = node
    if visible and expected:
        file_item.select(0)
        file_tree.item_selected.emit()
        for node in _descendants(get_editor_interface().get_base_control()):
            if node is RichTextLabel:
                var text: String = node.get_parsed_text()
                if path in text and "preview line one" in text and "preview line two" in text:
                    diff_ok = true
        if mode == "discard":
            file_tree.button_clicked.emit(file_item, 0, 1, MOUSE_BUTTON_LEFT)
        else:
            file_tree.item_activated.emit()
    elif mode == "unstage" and unstage_button != null:
        unstage_button.pressed.emit()
    var preserved := FileAccess.file_exists("res://" + path)
    var visibility_ok := visible if mode == "unstage" else visible == expected
    var other_ok := not check_other or other_matches == int(other_expected)
    var ok := visibility_ok and diff_ok == expected and refused and unstage_button != null and preserved and matches <= 1 and other_ok
    if check_other:
        print("VCS_MULTI_UNTRACKED primary_rows=", matches, " secondary_rows=", other_matches, " ok=", ok)
    print("VCS_UNTRACKED_PREVIEW mode=", mode, " visible=", visible, " diff=", diff_ok,
        " filtered=", refused, " preserved=", preserved, " ok=", ok)
    get_tree().quit(int(not ok))

func _descendants(root: Node) -> Array[Node]:
    var nodes: Array[Node] = [root]
    for child in root.get_children(true):
        nodes.append_array(_descendants(child))
    return nodes
'''


DISCARD_PROBE = r'''@tool
extends EditorPlugin

func _enter_tree() -> void:
    _run.call_deferred()

func _run() -> void:
    await get_tree().process_frame
    await get_tree().process_frame
    var path := FileAccess.get_file_as_string("res://discard_path")
    var dirty_path := "res://discard-unsaved.gd"
    var scripts := EditorInterface.get_script_editor()
    var code: CodeEdit
    var dirty := FileAccess.file_exists(dirty_path)
    var dirty_observed := false
    var original := "extends Node\n"
    var unsaved := original + "# unsaved\n"
    if dirty:
        EditorInterface.edit_script(load(dirty_path), 1, 1)
        await get_tree().process_frame
        await get_tree().process_frame
        var editor := scripts.get_current_editor()
        if editor != null:
            code = editor.get_base_editor() as CodeEdit
        if code == null:
            get_tree().quit(1)
            return
        code.text = unsaved
        dirty_observed = dirty_path in scripts.get_unsaved_files()
    var rows := 0
    var discard_rows := 0
    var discard_tree: Tree
    var discard_item: TreeItem
    for node in _descendants(get_editor_interface().get_base_control()):
        if node is Tree and node.get_root() != null:
            for item in node.get_root().get_children():
                if str(item.get_meta(&"file_path", "")) != path:
                    continue
                rows += 1
                # Only the unstaged area carries the discard button; a staged row would open the file instead.
                if item.get_button_count(0) >= 2 and item.get_button_id(0, 1) == 1:
                    discard_rows += 1
                    discard_tree = node
                    discard_item = item
    var clicked := false
    if discard_item != null and (not dirty or dirty_observed):
        discard_item.select(0)
        discard_tree.item_selected.emit()
        discard_tree.button_clicked.emit(discard_item, 0, 1, MOUSE_BUTTON_LEFT)
        clicked = true
    var preserved := true
    if dirty:
        preserved = code.text == unsaved and FileAccess.get_file_as_string(dirty_path) == original
        code.text = original
        code.tag_saved_version()
        scripts.close_file(dirty_path)
    var ok := discard_rows == 1 and clicked and preserved
    print("VCS_DISCARD discard_rows=", discard_rows, " clicked=", clicked, " dirty=", dirty_observed,
        " preserved=", preserved, " ok=", ok, " rows=", rows)
    get_tree().quit(int(not ok))

func _descendants(root: Node) -> Array[Node]:
    var nodes: Array[Node] = [root]
    for child in root.get_children(true):
        nodes.append_array(_descendants(child))
    return nodes
'''


# The three fixture commits, spelled the same way the probe looks them up by and the harness counts them with.
RENAME_TITLES = (
    "Rename committed files below similarity threshold",
    "Rename committed files within rename detection budget",
    "Rename committed files beyond rename detection budget",
)

# The adapter asks Git for one commit as a patch with these arguments; repeating the query is the second opinion
# on what Git was willing to pair, because a rename is decided inside the patch the adapter then parses.
RENAME_QUERY_FLAGS = (
    "-c", "core.quotePath=true", "--literal-pathspecs",
    "show", "--format=", "--root", "--diff-merges=first-parent", "--ignore-submodules=none", "--submodule=short",
    "--unified=3", "--dirstat=changes,0", "--no-color", "--no-ext-diff", "--no-textconv", "--src-prefix=a/",
    "--dst-prefix=b/", "--no-relative", "--line-prefix=", "--patch-with-stat", "--find-renames=50%",
    "--find-copies=50%", "--find-copies-harder", "--color=never", "--output-indicator-context= ", "-l256",
)

RENAME_BUDGET_PROBE = (
    r'''@tool
extends EditorPlugin

func _enter_tree() -> void:
    _run.call_deferred()

func _run() -> void:
    await get_tree().process_frame
    await get_tree().process_frame
    var adapter := ClassDB.instantiate(&"KotlinGitStatus") as KotlinGitStatus
    var titles := []
    var commits := {}
    var base := get_editor_interface().get_base_control()
    var budget_tree: Tree
    var below_item: TreeItem
    for node in _descendants(base):
        if not (node is Tree) or node.get_root() == null:
            continue
        for item in node.get_root().get_children():
            var history = item.get_metadata(0)
            if not (history is Dictionary) or not history.has(&"commit_id"):
                continue
            var title := String(history.get(&"commit_title"))
            commits[title] = String(history.get(&"commit_id"))
            if title == titles[0]:
                budget_tree = node
                below_item = item
    var shapes := []
    for title in titles:
        shapes.append(_shape(adapter.commit_history_diff(String(commits.get(title, "")))))
    var refused := true
    for bad in ["", "not-a-commit", "0".repeat(40), "res://rename_budget_history"]:
        var answer: Dictionary = adapter.commit_history_diff(bad)
        refused = refused and not bool(answer.get("ok")) and _files(answer).is_empty()
    adapter.free()
    var expected := [{"ok": true, "entries": 6, "paired": 0, "added": 3, "removed": 3, "hunks": 6, "lines": 120}, {"ok": true, "entries": 16, "paired": 16, "added": 0, "removed": 0, "hunks": 16, "lines": 128}, {"ok": true, "entries": 600, "paired": 0, "added": 300, "removed": 300, "hunks": 600, "lines": 12000}]
    var budget := shapes == expected
    var panel := false
    if below_item != null and budget_tree != null:
        below_item.select(0)
        budget_tree.item_selected.emit()
        panel = _panel(base)
    print("VCS_RENAME_BUDGET shapes=", budget, " panel=", panel, " refused=", refused)
    print("VCS_RENAME_BUDGET ", JSON.stringify(shapes), " ok=", budget and panel and refused)
    get_tree().quit(int(not (budget and panel and refused)))

# Git pairs one deletion with one addition into a rename entry, so the two path columns say which shape arrived.
func _shape(answer: Dictionary) -> Dictionary:
    var rows := _files(answer)
    var shape := {"ok": bool(answer.get("ok")), "entries": rows.size(), "paired": 0, "added": 0, "removed": 0, "hunks": 0, "lines": 0}
    for row in rows:
        var before := String(row.get("old_file", ""))
        var after := String(row.get("new_file", ""))
        if before == after:
            shape["removed"] += 1
        elif before == "/dev/null":
            shape["added"] += 1
        else:
            shape["paired"] += 1
        var hunks: Array = row.get("diff_hunks", [])
        shape["hunks"] += hunks.size()
        for hunk in hunks:
            shape["lines"] += (hunk.get("diff_lines", []) as Array).size()
    return shape

func _files(answer: Dictionary) -> Array:
    var rows = answer.get("files", [])
    return rows if rows is Array else []

func _panel(base: Node) -> bool:
    var shown := ""
    for node in _descendants(base):
        if node is RichTextLabel:
            var text := String(node.get_parsed_text())
            if "File: tiny-after/target-000.txt" in text:
                shown = text
    var rows := shown.count("File: ")
    var placeholders := shown.count("File: /dev/null")
    var halves := ("File: tiny-before/source-000.txt" in shown) and ("File: tiny-after/target-000.txt" in shown)
    var contents := ("tiny target 000 row 0 content" in shown) and ("tiny source 002 row 19 content" in shown)
    var scoped := not ("File: beyond-after/source-000.txt" in shown)
    print("VCS_RENAME_PANEL rows=", rows, " placeholders=", placeholders, " halves=", halves,
        " contents=", contents, " scoped=", scoped)
    return rows == 6 and placeholders == 0 and halves and contents and scoped

func _descendants(root: Node) -> Array[Node]:
    var nodes: Array[Node] = [root]
    for child in root.get_children(true):
        nodes.append_array(_descendants(child))
    return nodes
'''.replace(
        "    var titles := []",
        "    var titles := [" + ", ".join(f'"{title}"' for title in RENAME_TITLES) + "]",
    )
)


TRANSPORT_PROBE = r'''@tool
extends EditorPlugin

func _enter_tree() -> void:
	_run.call_deferred()

func _run() -> void:
	await get_tree().process_frame
	await get_tree().process_frame
	var action := FileAccess.get_file_as_string("res://transport_action")
	var button: Button
	var menu: PopupMenu
	var remotes: OptionButton
	for node in _descendants(get_editor_interface().get_base_control()):
		if node is Button and node.tooltip_text == action:
			button = node
		elif node is OptionButton and node.tooltip_text == "Remotes":
			remotes = node
		elif node is MenuButton and node.accessibility_name == "Extra options":
			menu = node.get_popup()
	var ready := remotes != null and remotes.selected >= 0 and remotes.get_item_text(remotes.selected) == "transfer"
	var invoked := false
	if ready and action == "Force Push" and menu != null:
		for index in menu.item_count:
			if menu.get_item_text(index) == action:
				menu.id_pressed.emit(menu.get_item_id(index))
				invoked = true
	elif ready and button != null:
		button.pressed.emit()
		invoked = true
	print("VCS_TRANSPORT action=", action, " invoked=", invoked)
	get_tree().quit(int(not invoked))

func _descendants(root: Node) -> Array[Node]:
	var nodes: Array[Node] = [root]
	for child in root.get_children(true):
		nodes.append_array(_descendants(child))
	return nodes
'''


def git(project: Path, *args: str) -> str:
    env = {"PATH": "/usr/bin:/bin", "LC_ALL": "C", "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null"}
    return subprocess.check_output(["/usr/bin/git", "--no-optional-locks", "-C", str(project), *args], text=True, env=env)


def prepare(project: Path, extension_dir: Path, positive: bool, *, gitlink_history=False,
            rename_budget_history=False) -> None:
    addon = project / "addons/probe"
    addon.mkdir(parents=True)
    ext = project / "addons/godot-kotlin"
    lib = ext / "bin/debug"
    lib.mkdir(parents=True)
    shutil.copy2(extension_dir / Path(EXTENSION).name, ext)
    shutil.copy2(extension_dir / "bin/debug/libgodot_kotlin_binding.dylib", lib)
    (project / ".godot").mkdir()
    (project / ".godot/extension_list.cfg").write_text(EXTENSION + "\n")
    (project / "project.godot").write_text(PROJECT.format(name=f"{project.parent.name}-{positive}"))
    (project / "runtime.gd").write_text(RUNTIME_PROBE)
    (addon / "plugin.cfg").write_text('[plugin]\nname="VCS parity probe"\nscript="probe.gd"\n')
    (addon / "probe.gd").write_text(EDITOR_PROBE)
    if not positive:
        return
    git(project, "init", "-q", "-b", "parity-main")
    (project / "positive").touch()
    if gitlink_history:
        (project / "gitlink_history").touch()
        (project / "large-buffer.txt").write_text("".join(f"line {n}\n" for n in range(1, 3001)))
        (project / "large-buffer-delete.txt").write_text("deleted\n" * 8193)
        git(project, "add", "--", "large-buffer.txt", "large-buffer-delete.txt")
        (project / "eof newline.txt").write_bytes(b"same final content")
        (project / "eof no newline.txt").write_bytes(b"second final content\n")
        git(project, "add", "--", "eof newline.txt", "eof no newline.txt")
        for name, digit in (("modules/changed", "1"), ("modules/deleted", "2")):
            git(project, "update-index", "--add", "--cacheinfo", "160000", digit * 40, name)
    (project / "shared.txt").write_text("baseline")
    quoted = project / '含引号 "quoted".txt'
    quoted.write_text("baseline")
    (project / "binary.bin").write_bytes(b"before\0after")
    copy_source = project / 'copy "原".txt'
    copy_source.write_text("copy source payload\n")
    copy_edited = project / "copy before edit.txt"
    copy_initial = "copy unchanged outside hunk\n" + "".join(f"copy preserved line {i}\n" for i in range(24))
    copy_edited.write_text(copy_initial + "copy original content\n")
    git(project, "add", "--", copy_source.name, copy_edited.name)
    removed_files = {
        'deleted "旧".bin': b"deleted binary payload\0before",
        "deleted empty.txt": b"",
        "deleted text.txt": b"removed text payload\n",
    }
    for name, contents in removed_files.items():
        (project / name).write_bytes(contents)
    git(project, "add", "--", *removed_files)
    mode_file = project / 'mode "純".sh'
    mode_file.write_text("#!/bin/sh\n")
    binary = project / "data b/nested binary.bin"
    binary.parent.mkdir()
    binary.write_bytes(b"binary payload\0before")
    pure = project / "pure.txt"
    pure.write_text("pure payload\n")
    edited = project / "before edit.txt"
    initial = "unchanged outside hunk\n" + "".join(f"preserved line {i}\n" for i in range(24))
    edited.write_text(initial + "original content\n")
    git(project, "add", "--", "shared.txt", quoted.name, "binary.bin", mode_file.name, str(binary.relative_to(project)), pure.name, edited.name)
    git(project, "-c", "user.name=Parity Probe", "-c", "user.email=parity@example.invalid",
        "commit", "-qm", "Isolated baseline", "-m", "Parity commit body")
    pure.rename(project / 'moved "純".txt')
    moved = project / "moved edit.txt"
    edited.rename(moved)
    moved.write_text(initial + "updated content\n")
    mode_file.chmod(0o755)
    binary.write_bytes(b"binary payload\0after")
    empty = project / "added empty.txt"
    empty.touch()
    git(project, "add", "-A", "--", pure.name, 'moved "純".txt', edited.name, moved.name,
        mode_file.name, str(binary.relative_to(project)), empty.name)
    git(project, "-c", "user.name=Parity Probe", "-c", "user.email=parity@example.invalid",
        "commit", "-qm", "Rename committed files")
    for name in removed_files:
        (project / name).unlink()
    git(project, "add", "-u", "--", *removed_files)
    git(project, "-c", "user.name=Parity Probe", "-c", "user.email=parity@example.invalid",
        "commit", "-qm", "Delete committed files")
    shutil.copyfile(copy_source, project / 'copied "複".txt')
    (project / "copied edit.txt").write_text(copy_initial + "copy updated content\n")
    git(project, "add", "--", 'copied "複".txt', "copied edit.txt")
    git(project, "-c", "user.name=Parity Probe", "-c", "user.email=parity@example.invalid",
        "commit", "-qm", "Copy committed files")
    if rename_budget_history:
        (project / "rename_budget_history").touch()

        def record(message: str) -> None:
            git(project, "-c", "user.name=Parity Probe", "-c", "user.email=parity@example.invalid",
                "commit", "-qm", message)

        def budget_lines(tag: str, index: int, edited: bool = False) -> str:
            # The group, the file and the row appear in every line, so no two blobs in the project match exactly.
            return "".join(
                f"{tag} {index:03d} row {row} edited marker\n" if edited and row == 7
                else f"{tag} {index:03d} row {row} content\n"
                for row in range(20)
            )

        def write_group(directory: str, prefix: str, tag: str, count: int, edited: bool = False) -> None:
            (project / directory).mkdir(exist_ok=True)
            for index in range(count):
                (project / directory / f"{prefix}-{index:03d}.txt").write_bytes(
                    budget_lines(tag, index, edited).encode()
                )

        write_group("tiny-before", "source", "tiny source", 3)
        write_group("within-before", "source", "within source", 16)
        write_group("beyond-before", "source", "beyond source", 300)
        git(project, "add", "-A", "--", "tiny-before", "within-before", "beyond-before")
        record("Rename budget baseline")
        # Below half similarity Git prints one addition and one deletion, however few candidates there are.
        for index in range(3):
            (project / "tiny-before" / f"source-{index:03d}.txt").unlink()
        write_group("tiny-after", "target", "tiny target", 3)
        git(project, "add", "-A", "--", "tiny-before", "tiny-after")
        record(RENAME_TITLES[0])
        # Sixteen pairs stay inside the 256 comparisons the adapter budgets with -l256, so the edits pair up.
        for index in range(16):
            (project / "within-before" / f"source-{index:03d}.txt").unlink()
        write_group("within-after", "source", "within source", 16, edited=True)
        git(project, "add", "-A", "--", "within-before", "within-after")
        record(RENAME_TITLES[1])
        # Three hundred pairs would cost 90,000 comparisons, so detection is skipped and only the shapes arrive.
        for index in range(300):
            (project / "beyond-before" / f"source-{index:03d}.txt").unlink()
        write_group("beyond-after", "source", "beyond source", 300, edited=True)
        git(project, "add", "-A", "--", "beyond-before", "beyond-after")
        record(RENAME_TITLES[2])
    if gitlink_history:
        (project / "eof newline.txt").write_bytes(b"same final content\n")
        (project / "eof no newline.txt").write_bytes(b"second final content")
        git(project, "add", "--", "eof newline.txt", "eof no newline.txt")
        git(project, "update-index", "--force-remove", "--", "modules/deleted")
        for name, digit in (("modules/changed", "3"), ('modules/added "新"', "4")):
            git(project, "update-index", "--add", "--cacheinfo", "160000", digit * 40, name)
        git(project, "-c", "user.name=Parity Probe", "-c", "user.email=parity@example.invalid",
            "commit", "-qm", "Change committed Git links")
        git(project, "config", "diff.submodule", "log")
        git(project, "config", "diff.ignoreSubmodules", "all")
    (project / "shared.txt").write_text("staged")
    (project / "new.txt").write_text("new staged file")
    git(project, "add", "--", "shared.txt", "new.txt")
    (project / "shared.txt").write_text("unstaged too")
    quoted.write_text("unstaged")


def run(engine: Path, project: Path, *args: str, write: bool = False, remote_root: Path | None = None,
        launch_options: dict | None = None, timeout: int = 45, expected_version: str = EXPECTED_VERSION) -> dict:
    env = dict(os.environ, HOME=str(project.parent / "home"), LANG="en_US.UTF-8", LC_ALL="en_US.UTF-8")
    env = {key: value for key, value in env.items() if not key.startswith("GODOT_KOTLIN_VCS_")}
    env.update(launch_options or {})
    if write:
        env["GODOT_KOTLIN_VCS_WRITABLE_ROOT"] = str(project.resolve())
    if remote_root is not None:
        env["GODOT_KOTLIN_VCS_FILE_REMOTE_ROOT"] = str(remote_root.resolve())
    # Preserve multiline fixture inputs on single-line environment launchers.
    if env.get("GITHUB_ACTIONS") == "true":
        for name in ("SHOW_UNTRACKED_FILES", "FILE_REMOTE_ROOT", "SUBMODULE_HTTPS_REMOTE_URLS", "SUBMODULE_SSH_REMOTE_URLS",
                     "SUBMODULE_PRIVATE_GIT_REMOTE_URLS", "SUBMODULE_GIT_REMOTE_SOURCES", "SUBMODULE_GIT_REMOTE_TARGETS"):
            key = "GODOT_KOTLIN_VCS_" + name
            if "\n" in env.get(key, "") or "\r" in env.get(key, ""):
                env[key] = "b64:" + base64.b64encode(env[key].encode("utf-8")).decode("ascii")
    try:
        result = subprocess.run(
            [str(engine), "--headless", "--path", str(project), *args], cwd=project,
            env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=timeout)
    except subprocess.TimeoutExpired as error:
        # TimeoutExpired captures bytes even when subprocess.run uses text mode.
        print((error.output or b"").decode(errors="replace"), end="", flush=True)
        raise RuntimeError(f"Headless Godot timed out in {project.name}") from error
    print(result.stdout, end="")
    if result.returncode or expected_version not in result.stdout or "ObjectDB instances leaked" in result.stdout:
        raise RuntimeError(f"Unexpected Godot run result ({result.returncode})")
    return {"exit": result.returncode, "output": result.stdout}


LINKED_WORKTREE_PROBE = r'''@tool
extends EditorPlugin

func _enter_tree() -> void:
    _run.call_deferred()

func _run() -> void:
    for frame in 8:
        await get_tree().process_frame
    var expected := FileAccess.get_file_as_string("res://linked-expected.txt")
    var accepted := expected == "visible"
    var base := get_editor_interface().get_base_control()
    var rows := []
    var patches := []
    var history := false
    for tree in base.find_children("*", "Tree", true, false):
        if tree.get_root() == null:
            continue
        for item in tree.get_root().get_children():
            if item.has_meta(&"file_path"):
                var path: String = item.get_meta(&"file_path")
                rows.append(path)
                if path == "shared.txt":
                    item.select(0)
                    tree.item_selected.emit()
                    for label in base.find_children("*", "RichTextLabel", true, false):
                        var diff: String = label.get_parsed_text()
                        if "File: shared.txt" not in diff or "Linked index payload" not in diff:
                            continue
                        if "Linked head payload" in diff:
                            patches.append("staged")
                        if "Linked disk payload" in diff:
                            patches.append("unstaged")
            var metadata = item.get_metadata(0)
            if metadata is Dictionary and metadata.get(&"commit_title") == "Linked-only revision":
                history = true
    var branch := false
    for button in base.find_children("*", "OptionButton", true, false):
        if button.tooltip_text == "Branches" and button.selected >= 0:
            branch = button.get_item_text(button.selected) == "linked-topic"
    var adapter := ClassDB.instantiate(&"KotlinGitStatus") as KotlinGitStatus
    var diff: Dictionary = adapter.indexed_buffer_diff("shared.txt", "Unsaved buffer payload\n")
    var lines: Array = diff.hunks[0].diff_lines if diff.ok and diff.hunks.size() == 1 else []
    var buffer: bool = lines.size() == 2 and lines[0].content == "Linked index payload" and lines[1].content == "Unsaved buffer payload"
    var commit_id := FileAccess.get_file_as_string("res://linked-head.txt")
    var commit: Dictionary = adapter.commit_history_diff(commit_id)
    var commit_patch: bool = commit.ok == true and commit.files.size() == 1 and commit.files[0].new_file == "shared.txt"
    var write_refused := not adapter.checkout_worktree_branch("parity-main")
    adapter.free()
    var stage_attempt := false
    if accepted and rows.size() == 2:
        for button in base.find_children("*", "Button", true, false):
            if button.accessibility_name == "Stage all changes":
                button.pressed.emit()
                stage_attempt = true
                break
    patches.sort()
    var visible: bool = rows == ["shared.txt", "shared.txt"] and patches == ["staged", "unstaged"] and history and branch and buffer and commit_patch and stage_attempt
    var hidden: bool = rows.is_empty() and patches.is_empty() and not history and not branch and not diff.ok and not commit.ok
    var ok: bool = DisplayServer.get_name() == "headless" and write_refused and (visible if accepted else hidden)
    print("VCS_LINKED_WORKTREE case=", expected, " rows=", rows.size(), " patches=", patches.size(), " history=", history,
        " branch=", branch, " buffer=", buffer, " commit=", commit_patch,
        " stage_attempt=", stage_attempt, " write_refused=", write_refused, " ok=", ok)
    get_tree().quit(int(not ok))
'''


def verify_linked_worktree(engine, scratch, extension_dir,
                           *, cases=("visible", "foreign-backlink", "configured-filter", "symlink-backlink")):
    primary = scratch.resolve() / "primary-repository"
    primary.mkdir()
    git(primary, "init", "-q", "-b", "parity-main")
    (primary / "shared.txt").write_text("Primary head payload\n")
    git(primary, "add", "--", "shared.txt")
    author = ("-c", "user.name=Parity Probe", "-c", "user.email=probe@example.invalid")
    git(primary, *author, "commit", "-qm", "Primary revision")
    (primary / "shared.txt").write_text("Primary index payload\n")
    git(primary, "add", "--", "shared.txt")
    (primary / "shared.txt").write_text("Primary disk payload\n")
    (primary / "private.txt").write_text("Primary untracked file\n")
    evidence = {}
    for case in cases:
        project = scratch.resolve() / f"linked-{case}"
        git(primary, "worktree", "add", "-qb", "linked-topic", str(project), "HEAD")
        prepare(project, extension_dir, False)
        (project / "addons/probe/probe.gd").write_text(LINKED_WORKTREE_PROBE)
        (project / "linked-expected.txt").write_text(case)
        shared = project / "shared.txt"
        shared.write_text("Linked head payload\n")
        git(project, "add", "--", "shared.txt")
        git(project, *author, "commit", "-qm", "Linked-only revision")
        (project / "linked-head.txt").write_text(git(project, "rev-parse", "HEAD").strip())
        shared.write_text("Linked index payload\n")
        git(project, "add", "--", "shared.txt")
        shared.write_text("Linked disk payload\n")
        admin = Path(git(project, "rev-parse", "--absolute-git-dir").strip())
        marker = project / ".git"
        backlink = admin / "gitdir"
        saved_backlink = backlink.with_suffix(".saved")
        if case == "symlink-backlink":
            backlink.rename(saved_backlink)
            backlink.symlink_to(saved_backlink)
        if case == "foreign-backlink":
            backlink.write_text(str(primary / ".git") + "\n")
        if case == "configured-filter":
            git(project, "config", "extensions.worktreeConfig", "true")
            git(project, "config", "--worktree", "filter.blocked.clean", f"touch {FILTER_MARKER}")
            (project / ".gitattributes").write_text("shared.txt filter=blocked\n")
        observed = [marker, backlink, admin / "HEAD", admin / "index", primary / ".git/index",
                    primary / ".git/refs/heads/parity-main", primary / ".git/refs/heads/linked-topic",
                    primary / "shared.txt", shared]
        before = {path: path.read_bytes() for path in observed}
        result = run(engine, project, "--editor", write=case != "visible",
                     launch_options={"GODOT_KOTLIN_VCS_SHOW_UNTRACKED_ROOT": str(project)})
        assert all(path.read_bytes() == contents for path, contents in before.items()), case
        assert not list(project.rglob(FILTER_MARKER)), case
        marker_line = next(line for line in result["output"].splitlines() if line.startswith("VCS_LINKED_WORKTREE "))
        assert marker_line.endswith("ok=true"), marker_line
        if case == "visible":
            assert "KotlinGitStatus initialized" in result["output"]
            assert "KotlinGitStatus shut down" in result["output"]
            assert "KotlinGitStatus refused stage" in result["output"]
        else:
            assert "KotlinGitStatus refused initialization" in result["output"]
        evidence[case] = {"exit": result["exit"], "witness": marker_line, "tracked_and_git_metadata_unchanged": True}
        if case == "foreign-backlink":
            backlink.write_text(str(marker) + "\n")
        if case == "symlink-backlink":
            assert backlink.readlink() == saved_backlink
            saved_backlink.replace(backlink)
        git(primary, "worktree", "remove", "--force", str(project))
        git(primary, "branch", "-D", "linked-topic")
    return evidence


STAGED_GITLINKS_PROBE = r'''@tool
extends EditorPlugin

func _enter_tree() -> void:
    _run.call_deferred()

func _run() -> void:
    for frame in 8:
        await get_tree().process_frame
    var expected: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://gitlinks-probe.json"))
    var root := get_editor_interface().get_base_control()
    var found := {}
    var ignored := true
    var patches := true
    for tree in root.find_children("*", "Tree", true, false):
        if tree.get_root() == null:
            continue
        for item in tree.get_root().get_children():
            if not item.has_meta(&"file_path"):
                continue
            var path: String = item.get_meta(&"file_path")
            if path == "modules/worktree-only":
                ignored = false
            if not expected.has(path):
                continue
            if found.has(path):
                patches = false
            found[path] = item.get_meta(&"change_type")
            item.select(0)
            tree.item_selected.emit()
            var rendered := false
            for label in root.find_children("*", "RichTextLabel", true, false):
                var text: String = label.get_parsed_text()
                if text.count("Subproject commit ") != expected[path].oids.size():
                    continue
                if expected[path].oids.all(func(oid: String): return "Subproject commit " + oid in text):
                    rendered = true
                    break
            patches = patches and rendered
    var statuses := {}
    for path in expected:
        statuses[path] = int(expected[path].status)
    var ok := DisplayServer.get_name() == "headless" and found == statuses and patches and ignored
    print("VCS_STAGED_GITLINKS rows=", found.size(), " statuses=", found == statuses,
        " short_patches=", patches, " worktree_ignored=", ignored, " ok=", ok)
    get_tree().quit(int(not ok))
'''


def verify_staged_gitlinks(engine, scratch, extension_dir, *, cases=("unborn", "existing-head")):
    outcomes = {}
    for case in cases:
        project = scratch / f"staged-gitlinks-{case}"
        prepare(project, extension_dir, False)
        git(project, "init", "-q", "-b", "parity-main")
        (project / "addons/probe/probe.gd").write_text(STAGED_GITLINKS_PROBE)
        added = 'modules/added "新"'
        expected = {added: {"status": 0, "oids": ["4" * 40]}}
        if case == "existing-head":
            # Give Git a real nested checkout with a commit newer than the staged pointer.
            nested = project / "modules/worktree-only"
            nested.mkdir(parents=True)
            git(nested, "init", "-q")
            author = ("-c", "user.name=Parity Probe", "-c", "user.email=parity@example.invalid")
            git(nested, *author, "commit", "--allow-empty", "-qm", "Nested baseline")
            nested_head = git(nested, "rev-parse", "HEAD").strip()
            for path, oid in (("modules/updated", "1" * 40), ("modules/deleted", "2" * 40),
                              ("modules/worktree-only", nested_head)):
                git(project, "update-index", "--add", "--cacheinfo", "160000", oid, path)
            git(project, *author, "commit", "-qm", "Committed gitlinks")
            git(nested, *author, "commit", "--allow-empty", "-qm", "Unstaged nested tip")
            git(project, "update-index", "--force-remove", "--", "modules/deleted")
            git(project, "update-index", "--add", "--cacheinfo", "160000", "3" * 40, "modules/updated")
            expected.update({"modules/updated": {"status": 1, "oids": ["1" * 40, "3" * 40]},
                             "modules/deleted": {"status": 3, "oids": ["2" * 40]}})
        git(project, "update-index", "--add", "--cacheinfo", "160000", "4" * 40, added)
        git(project, "config", "diff.ignoreSubmodules", "all")
        git(project, "config", "diff.submodule", "log")
        git(project, "config", "color.diff", "always")
        (project / "gitlinks-probe.json").write_text(json.dumps(expected, ensure_ascii=False))
        protected = [project / ".git/index", project / ".git/HEAD", project / ".git/config"]
        if case == "existing-head":
            protected += [nested / ".git/index", nested / ".git/HEAD", nested / ".git/config"]
        originals = [file.read_bytes() if file.exists() else None for file in protected]
        result = run(engine, project, "--editor")
        witness = [line for line in result["output"].splitlines() if line.startswith("VCS_STAGED_GITLINKS ")]
        assert witness == [f"VCS_STAGED_GITLINKS rows={len(expected)} statuses=true short_patches=true worktree_ignored=true ok=true"], result
        assert "ERROR:" not in result["output"] and "KotlinGitStatus factory: allocated=1 freed=1 live=0" in result["output"], result
        assert originals == [file.read_bytes() if file.exists() else None for file in protected]
        assert not (project / ".git/modules").exists(), "read-only diffs initialized a submodule"
        outcomes[case] = {"exit": result["exit"], "witness": witness, "expected": expected}
    return outcomes


UNBORN_UNSTAGE_PROBE = r'''@tool
extends EditorPlugin

func _enter_tree() -> void:
    _run.call_deferred()

func _run() -> void:
    await get_tree().process_frame
    await get_tree().process_frame
    var target := FileAccess.get_file_as_string("res://unstage_target")
    var mode := FileAccess.get_file_as_string("res://unstage_mode")
    var staged_tree: Tree
    var staged_item: TreeItem
    var unstage_all: Button
    for node in _descendants(get_editor_interface().get_base_control()):
        if node is Tree and node.get_root() != null:
            for item in node.get_root().get_children():
                if item.has_meta(&"file_path") and str(item.get_meta(&"file_path")) == target and item.get_button_count(0) == 1:
                    staged_tree = node
                    staged_item = item
        elif node is Button and node.accessibility_name == "Unstage all changes":
            unstage_all = node
    var requested := staged_item != null and unstage_all != null
    if requested and FileAccess.file_exists("res://unstage_bad_ref"):
        var ref := FileAccess.open("res://.git/refs/heads/parity-main", FileAccess.WRITE)
        if ref == null:
            requested = false
        else:
            ref.store_string(FileAccess.get_file_as_string("res://unstage_bad_ref"))
            ref.close()
    if requested:
        if mode == "single":
            staged_item.select(0)
            staged_tree.item_activated.emit()
        else:
            unstage_all.pressed.emit()
    print("VCS_UNBORN_UNSTAGE mode=", mode, " requested=", requested)
    get_tree().quit(int(not requested))

func _descendants(root: Node) -> Array[Node]:
    var result: Array[Node] = [root]
    for child in root.get_children(true):
        result.append_array(_descendants(child))
    return result
'''


def verify_unborn_unstage(engine, scratch, extension_dir):
    """A newly initialized repository has an index and a symbolic HEAD, but no commit to reset to."""
    results = {}
    for case in ("no-grant", "index-lock", "single", "all", "committed-single", "malformed-head", "missing-head-object"):
        project = scratch / ("unborn-unstage-" + case)
        prepare(project, extension_dir, False)
        git(project, "init", "-q", "-b", "parity-main")
        (project / "addons/probe/probe.gd").write_text(UNBORN_UNSTAGE_PROBE)
        path = 'new "初".txt'
        other = "other.txt"
        (project / path).write_bytes(b"staged version\n")
        (project / other).write_bytes(b"other staged version\n")
        git(project, "add", "--", path, other)
        if case == "committed-single":
            git(project, "-c", "user.name=Parity Probe", "-c", "user.email=parity@example.invalid",
                "commit", "-qm", "Existing HEAD control")
            (project / path).write_bytes(b"new staged version\n")
            git(project, "add", "--", path)
            committed_ref = (project / ".git/refs/heads/parity-main").read_bytes()
        # The current worktree differs from the index. Unstaging must preserve this user version too.
        (project / path).write_bytes(b"worktree version after staging\n")
        (project / "unstage_target").write_text(path)
        (project / "unstage_mode").write_text("all" if case == "all" else "single")
        index = project / ".git/index"
        original_index = index.read_bytes()
        sibling = git(project, "ls-files", "--stage", "--", other)
        head = project / ".git/HEAD"
        original_head = head.read_bytes()
        lock = project / ".git/index.lock"
        if case == "index-lock":
            lock.write_bytes(b"another writer owns this lock")
        if case in ("malformed-head", "missing-head-object"):
            ref = project / ".git/refs/heads/parity-main"
            original_ref = b"invalid-commit\n" if case == "malformed-head" else b"1" * 40 + b"\n"
            if case == "malformed-head":
                ref.write_bytes(original_ref)
            else:
                # Keep the staged row visible, then corrupt HEAD between the UI refresh and its action.
                (project / "unstage_bad_ref").write_bytes(original_ref)
        result = run(engine, project, "--editor", write=case != "no-grant")
        assert "VCS_UNBORN_UNSTAGE" in result["output"] and "requested=true" in result["output"], result
        assert "ERROR:" not in result["output"] and "KotlinGitStatus factory: allocated=1 freed=1 live=0" in result["output"], result
        if case in ("single", "all", "committed-single"):
            if case == "committed-single":
                assert git(project, "show", ":0:" + path) == "staged version\n"
            else:
                assert git(project, "ls-files", "--", path) == "", (case, "target remains staged")
            assert git(project, "ls-files", "--stage", "--", other) == ("" if case == "all" else sibling)
            assert "refused unstage" not in result["output"]
        else:
            assert index.read_bytes() == original_index, case
            assert "KotlinGitStatus refused unstage:" in result["output"], case
        if case == "index-lock":
            assert lock.read_bytes() == b"another writer owns this lock"
        assert head.read_bytes() == original_head
        assert (project / path).read_bytes() == b"worktree version after staging\n"
        assert (project / other).read_bytes() == b"other staged version\n"
        if case == "committed-single":
            assert (project / ".git/refs/heads/parity-main").read_bytes() == committed_ref
        elif case not in ("malformed-head", "missing-head-object"):
            assert not (project / ".git/refs/heads/parity-main").exists()
        else:
            assert ref.read_bytes() == original_ref
        results[case] = {"exit": result["exit"], "worktree_preserved": True,
                         "index_before_sha256": hashlib.sha256(original_index).hexdigest(),
                         "index_after_sha256": hashlib.sha256(index.read_bytes()).hexdigest(),
                         "sibling_index_preserved": case != "all",
                         "index": "unchanged" if case not in ("single", "all", "committed-single") else case + " unstaged",
                         "witness": [line for line in result["output"].splitlines()
                                     if "VCS_UNBORN_UNSTAGE" in line or "refused unstage" in line]}
    return results


def verify_gitlink_unstage(engine, scratch, extension_dir,
                           *, cases=("unborn", "update", "delete", "no-grant", "index-lock")):
    """Unstage the selected superproject entry without entering the nested checkout."""
    results = {}
    author = ("-c", "user.name=Parity Probe", "-c", "user.email=parity@example.invalid")
    for case in cases:
        project = scratch / f"gitlink-unstage-{case}"
        prepare(project, extension_dir, False)
        git(project, "init", "-q", "-b", "parity-main")
        (project / "addons/probe/probe.gd").write_text(UNBORN_UNSTAGE_PROBE)
        path = 'modules/child, "新"'
        nested = project / path
        nested.mkdir(parents=True)
        git(nested, "init", "-q", "-b", "inner")
        file = nested / "preserve.txt"
        file.write_text("committed nested baseline\n")
        git(nested, "add", "--", file.name)
        git(nested, *author, "commit", "-qm", "Nested baseline")
        old_oid = git(nested, "rev-parse", "HEAD").strip()
        git(project, "update-index", "--add", "--cacheinfo", "160000", old_oid, path)

        if case != "unborn":
            git(project, *author, "commit", "-qm", "Committed gitlink")
        file.write_text("new nested commit\n")
        git(nested, "add", "--", file.name)
        git(nested, *author, "commit", "-qm", "Moved nested HEAD")
        nested_oid = git(nested, "rev-parse", "HEAD").strip()
        file.write_text("uncommitted nested content\n")
        if case == "delete":
            git(project, "update-index", "--force-remove", "--", path)
        else:
            git(project, "update-index", "--add", "--cacheinfo", "160000", nested_oid, path)

        sibling = project / "sibling.txt"
        sibling.write_text("leave this addition staged\n")
        git(project, "add", "--", sibling.name)
        sibling_row = git(project, "ls-files", "--stage", "--", sibling.name)
        (project / "unstage_target").write_text(path)
        (project / "unstage_mode").write_text("single")
        index = project / ".git/index"
        lock = index.with_suffix(".lock")
        if case == "index-lock":
            lock.write_bytes(b"another index writer")
        index_before = index.read_bytes()

        protected = [project / ".git/HEAD", project / ".git/config", project / ".git/refs/heads/parity-main",
                     file, *sorted(p for p in (nested / ".git").rglob("*") if p.is_file())]
        snapshots = {p: p.read_bytes() if p.is_file() else None for p in protected}
        result = run(engine, project, "--editor", write=case != "no-grant")
        output = result["output"]
        assert "VCS_UNBORN_UNSTAGE mode=single requested=true" in output, (case, output)
        assert "KotlinGitStatus factory: allocated=1 freed=1 live=0" in output and "ERROR:" not in output, (case, output)
        assert snapshots == {p: p.read_bytes() if p.is_file() else None for p in protected}
        assert set(p for p in (nested / ".git").rglob("*") if p.is_file()) == {p for p in protected if nested / ".git" in p.parents}
        assert git(project, "ls-files", "--stage", "--", sibling.name) == sibling_row
        refused = case in ("no-grant", "index-lock")
        if refused:
            assert index.read_bytes() == index_before and "refused unstage:" in output, (case, output)
        else:
            row = git(project, "ls-files", "--stage", "--", path)
            assert row.split()[0:3] == ([] if case == "unborn" else ["160000", old_oid, "0"]), (case, row, output)
            assert "refused unstage:" not in output, (case, output)
        if case == "index-lock":
            assert lock.read_bytes() == b"another index writer"
        assert not (project / ".git/modules").exists()
        results[case] = {"exit": result["exit"], "refused": refused, "nested_files_unchanged": True,
                         "sibling_index_unchanged": True, "head_unchanged": True,
                         "index_before_sha256": hashlib.sha256(index_before).hexdigest(),
                         "index_after_sha256": hashlib.sha256(index.read_bytes()).hexdigest(),
                         "witness": [line for line in output.splitlines()
                                     if "VCS_UNBORN_UNSTAGE" in line or "refused unstage" in line]}
    return results


GITLINK_STAGE_PROBE = r'''@tool
extends EditorPlugin

func _enter_tree() -> void:
    _run.call_deferred()

func _stage_row(path: String) -> Array:
    for tree in EditorInterface.get_base_control().find_children("*", "Tree", true, false):
        if tree.get_root() == null:
            continue
        for item in tree.get_root().get_children():
            if item.has_meta(&"file_path") and item.get_meta(&"file_path") == path:
                return [tree, item]
    return []

func _shows_pointer_patch(tree, item, old: String, head: String) -> bool:
    item.select(0)
    tree.item_selected.emit()
    for label in EditorInterface.get_base_control().find_children("*", "RichTextLabel", true, false):
        var text: String = label.get_parsed_text()
        if ("Subproject commit " + old) in text and ("Subproject commit " + head) in text:
            return true
    return false

func _run() -> void:
    for frame in 5:
        await get_tree().process_frame
    var plan: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://gitlink-stage.json"))
    var entry := _stage_row(plan.path)
    var visible := not entry.is_empty()
    var preview := visible and _shows_pointer_patch(entry[0], entry[1], plan.old, plan.head)
    if visible:
        entry[1].select(0)
        entry[0].item_activated.emit()
    for frame in 2:
        await get_tree().process_frame
    print("VCS_GITLINK_STAGE visible=", visible, " preview=", preview, " requested=", visible)
    get_tree().quit(int(visible != plan.visible or preview != plan.visible))
'''


def verify_gitlink_stage(engine, scratch, extension_dir,
                         *, cases=("embedded", "managed", "uninitialized", "dirty-only", "no-grant",
                                   "index-lock", "outside-admin")):
    results = {}
    author = ("-c", "user.name=Parity Probe", "-c", "user.email=parity@example.invalid")
    for case in cases:
        project = scratch / f"gitlink-stage-{case}"
        prepare(project, extension_dir, False)
        git(project, "init", "-q", "-b", "parity-main")
        (project / "addons/probe/probe.gd").write_text(GITLINK_STAGE_PROBE)
        path = 'modules/child, "新"'
        nested = project / path
        nested.mkdir(parents=True)
        git(nested, "init", "-q", "-b", "child")
        worktree = nested / "data.txt"
        worktree.write_text("old nested content\n")
        git(nested, "add", "--", worktree.name)
        git(nested, *author, "commit", "-qm", "Nested baseline")
        old_oid = git(nested, "rev-parse", "HEAD").strip()
        git(project, "update-index", "--add", "--cacheinfo", "160000", old_oid, path)
        git(project, "config", "-f", ".gitmodules", "submodule.nested.path", path)
        git(project, "config", "-f", ".gitmodules", "submodule.nested.url", "../fixture.git")
        git(project, "add", "--", ".gitmodules")
        git(project, *author, "commit", "-qm", "Initial gitlink")
        worktree.write_text("second nested content\n")
        if case != "dirty-only":
            git(nested, "add", "--", worktree.name)
            git(nested, *author, "commit", "-qm", "Moved nested HEAD")
        nested_oid = git(nested, "rev-parse", "HEAD").strip()
        worktree.write_text("preserve dirty nested content\n")
        admin = nested / ".git"
        if case in ("managed", "uninitialized"):
            git(project, "submodule", "absorbgitdirs", "--", path)
            admin = project / ".git/modules/nested"
            assert (nested / ".git").is_file() and admin.is_dir()
            if case == "uninitialized":
                worktree.unlink()
                (nested / ".git").unlink()
        elif case == "outside-admin":
            admin = scratch / "unrelated-git-admin"
            (nested / ".git").rename(admin)
            (nested / ".git").write_text(f"gitdir: {admin}\n")
        sibling = project / "sibling.txt"
        sibling.write_text("keep this top-level staged file\n")
        git(project, "add", "--", sibling.name)
        sibling_row = git(project, "ls-files", "--stage", "--", sibling.name)
        index = project / ".git/index"
        index_before = index.read_bytes()
        lock = index.with_suffix(".lock")
        if case == "index-lock":
            lock.write_bytes(b"owned by another writer")
        visible = case in ("embedded", "managed", "index-lock")
        (project / "gitlink-stage.json").write_text(json.dumps({"path": path, "old": old_oid,
                                                               "head": nested_oid, "visible": visible}))
        protected = [project / ".git/HEAD", project / ".git/config", project / ".git/refs/heads/parity-main",
                     *sorted(p for p in admin.rglob("*") if p.is_file())]
        if worktree.is_file():
            protected.append(worktree)
        if (nested / ".git").is_file():
            protected.append(nested / ".git")
        snapshots = {p: p.read_bytes() for p in protected}
        result = run(engine, project, "--editor", write=case != "no-grant")
        output = result["output"]
        wanted = str(visible).lower()
        assert f"VCS_GITLINK_STAGE visible={wanted} preview={wanted} requested={wanted}" in output, (case, output)
        assert "KotlinGitStatus factory: allocated=1 freed=1 live=0" in output and "ERROR:" not in output, (case, output)
        assert snapshots == {p: p.read_bytes() for p in protected}
        if case == "uninitialized":
            assert not any(nested.iterdir()), "the editor populated a missing submodule checkout"
        assert set(p for p in admin.rglob("*") if p.is_file()) == {p for p in protected if admin in p.parents}
        assert git(project, "ls-files", "--stage", "--", sibling.name) == sibling_row
        staged = case in ("embedded", "managed")
        expected_oid = nested_oid if staged else old_oid
        assert git(project, "ls-files", "--stage", "--", path).split()[0:3] == ["160000", expected_oid, "0"]
        assert (index.read_bytes() != index_before) == staged
        if case == "index-lock":
            assert "KotlinGitStatus refused stage:" in output and lock.read_bytes() == b"owned by another writer"
        results[case] = {"exit": result["exit"], "visible": visible, "staged": staged,
                         "nested_files_unchanged": True, "sibling_index_unchanged": True,
                         "index_before_sha256": hashlib.sha256(index_before).hexdigest(),
                         "index_after_sha256": hashlib.sha256(index.read_bytes()).hexdigest(),
                         "witness": [line for line in output.splitlines() if "VCS_GITLINK_STAGE" in line or "refused stage" in line]}
    return results


SUBMODULE_INIT_PROBE = r'''@tool
extends EditorPlugin

func _enter_tree() -> void:
    _run.call_deferred()

func _run() -> void:
    var plan: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://submodule-init.json"))
    var vcs := ClassDB.instantiate(&"KotlinGitStatus") as Object
    if vcs == null or not vcs.has_method(&"initialize_submodule"):
        if vcs != null:
            vcs.free()
        get_tree().quit(1)
        return
    var rejected := not bool(vcs.call("initialize_submodule", "../outside")) \
        and not bool(vcs.call("initialize_submodule", "modules")) \
        and not bool(vcs.call("initialize_submodule", "missing"))
    var initialized := bool(vcs.call("initialize_submodule", plan.path))
    var repeated := bool(vcs.call("initialize_submodule", plan.path))
    vcs.free()
    print("VCS_SUBMODULE_INIT rejected=", rejected, " initialized=", initialized, " repeated=", repeated)
    get_tree().quit(int(not rejected or initialized != plan.expected or repeated != plan.expected))
'''


def verify_submodule_init(engine, scratch, extension_dir):
    author = ("-c", "user.name=Parity Probe", "-c", "user.email=parity@example.invalid")
    results = {}
    for case in ("authorized", "no-grant", "dirty-metadata", "hidden-metadata-change"):
        project = scratch / f"submodule-init-{case}"
        prepare(project, extension_dir, False)
        git(project, "init", "-q", "-b", "parity-main")
        path = 'modules/-选, [1]'
        sibling = 'modules/untouched'
        url = "https://example.invalid/selected.git"
        modules = project / ".gitmodules"
        modules.write_text(
            f'[submodule "selected"]\n\tpath = {path}\n\turl = {url}\n'
            f'[submodule "untouched"]\n\tpath = {sibling}\n\turl = https://example.invalid/untouched.git\n'
        )
        git(project, "add", "--", modules.name)
        for name in (path, sibling):
            (project / name).mkdir(parents=True)
            git(project, "update-index", "--add", "--cacheinfo", "160000", "1" * 40, name)
        git(project, *author, "commit", "-qm", "Recorded gitlinks and module metadata")
        if case in ("dirty-metadata", "hidden-metadata-change"):
            if case == "hidden-metadata-change":
                git(project, "update-index", "--assume-unchanged", "--", modules.name)
            modules.write_text(modules.read_text().replace("selected.git", "local-change.git"))
            if case == "hidden-metadata-change":
                assert git(project, "diff", "HEAD", "--", modules.name) == ""
        index = project / ".git/index"
        snapshot = {item: item.read_bytes() for item in (index, modules, project / ".git/HEAD")}
        expected = case == "authorized"
        (project / "submodule-init.json").write_text(json.dumps({"path": path, "expected": expected}, ensure_ascii=False))
        (project / "addons/probe/probe.gd").write_text(SUBMODULE_INIT_PROBE)
        config = project / ".git/config"
        config_before = config.read_bytes()
        run_result = run(engine, project, "--editor", write=case != "no-grant")
        output = run_result["output"]
        flag = str(expected).lower()
        assert f"VCS_SUBMODULE_INIT rejected=true initialized={flag} repeated={flag}" in output, (case, output)
        assert "KotlinGitStatus factory: allocated=2 freed=2 live=0" in output and "ERROR:" not in output, (case, output)
        assert snapshot == {item: item.read_bytes() for item in snapshot}
        assert not any((project / path).iterdir()) and not any((project / sibling).iterdir())
        assert not (project / ".git/modules").exists()
        if expected:
            assert git(project, "config", "--local", "--get", "submodule.selected.url").strip() == url
            assert f"{url}\n" in config.read_text()
            assert "untouched.git" not in config.read_text()
            assert config_before != config.read_bytes()
        else:
            assert config_before == config.read_bytes()
        results[case] = {
            "exit": run_result["exit"], "initialized": expected, "index_unchanged": True,
            "metadata_unchanged": True, "checkout_unchanged": True,
        }
    return results


SUBMODULE_CHECKOUT_PROBE = r'''@tool
extends EditorPlugin

func _enter_tree() -> void:
    _run.call_deferred()

func _run() -> void:
    var plan: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://submodule-checkout.json"))
    var updating: bool = plan.get("update", false)
    var restoring: bool = plan.get("restore", false)
    var method := &"update_local_submodule" if updating else &"checkout_unpopulated_submodule"
    var label := "VCS_SUBMODULE_UPDATE" if updating else "VCS_SUBMODULE_CHECKOUT"
    if plan.get("detach_attached", false):
        method = &"update_attached_local_submodule"
        label = "VCS_SUBMODULE_DETACH_UPDATE"
    if restoring:
        method = &"restore_local_submodule"
        label = "VCS_SUBMODULE_RESTORE"
    var vcs := ClassDB.instantiate(&"KotlinGitStatus") as Object
    if vcs == null or not vcs.has_method(method):
        if vcs != null:
            vcs.free()
        get_tree().quit(1)
        return
    var refused := not bool(vcs.call(method, "modules")) \
        and not bool(vcs.call(method, "../outside"))
    if plan.get("detach_attached", false) or (restoring and plan.get("forward_refused", false)):
        refused = refused and not bool(vcs.call(&"update_local_submodule", plan.path))
    var checked_out := bool(vcs.call(method, plan.path))
    var repeated := bool(vcs.call(method, plan.path))
    vcs.free()
    print(label, " refused=", refused, " checkout=", checked_out, " repeated=", repeated)
    get_tree().quit(int(not refused or checked_out != plan.expected or repeated != ((updating or restoring) and plan.expected)))
'''


def verify_submodule_checkout(engine, scratch, extension_dir, *, cases=None):
    author = ("-c", "user.name=Parity Probe", "-c", "user.email=parity@example.invalid")
    source = scratch / "submodule-checkout-source"
    source.mkdir()
    git(source, "init", "-q", "-b", "child")
    asset = source / "content.txt"
    asset.write_text("indexed revision\n")
    git(source, "add", "--", asset.name)
    git(source, *author, "commit", "-qm", "Indexed revision")
    indexed = git(source, "rev-parse", "HEAD").strip()
    asset.write_text("newer remote revision\n")
    git(source, "add", "--", asset.name)
    git(source, *author, "commit", "-qm", "Tip differs from indexed revision")
    alias = submodule_alias_commit(source, indexed, ("Library/one.txt", "library/two.txt"), author,
                                    blob_path=asset.name)
    git(source, "update-ref", "refs/heads/aliased-checkout", alias)
    remote = scratch / "submodule checkout 源.git"
    git(source, "clone", "--bare", "-q", str(source), str(remote))
    wrong_remote = scratch / "submodule checkout other.git"
    git(source, "clone", "--bare", "-q", str(source), str(wrong_remote))
    results = {}
    if cases is None:
        cases = ("approved-empty", "approved-missing", "approved-absolute", "approved-relative",
                 "relative-noncanonical", "relative-wrong-grant",
                 "nested-admin", "nested-admin-symlink", "nested-admin-repository", "nested-admin-overlap",
                 "no-file-grant", "no-worktree-grant", "hidden-existing", "url-rewritten", "hidden-metadata-change", "remote-tree-alias")
    for case in cases:
        project = scratch / f"submodule-checkout-{case}"
        prepare(project, extension_dir, False)
        git(project, "init", "-q", "-b", "parity-main")
        path = "modules/child 选"
        child = project / path
        child.parent.mkdir()
        if case != "approved-missing":
            child.mkdir()
        sentinel = child / ".keep"
        if case == "hidden-existing":
            sentinel.write_bytes(b"existing content\n")
        sibling = child.parent / "other"
        sibling.mkdir()
        modules = project / ".gitmodules"
        name = "vendor/engine/terrain" if case.startswith("nested-admin") else "selected"
        sibling_name = "vendor" if case == "nested-admin-overlap" else "other"
        url = str(remote.resolve()) if case == "approved-absolute" else remote.resolve().as_uri()
        modules.write_text(f'[submodule "{name}"]\n\tpath = {path}\n\turl = {url}\n'
                           f'[submodule "{sibling_name}"]\n\tpath = modules/other\n\turl = {url}\n')
        git(project, "add", "--", modules.name)
        target = alias if case == "remote-tree-alias" else indexed
        git(project, "update-index", "--add", "--cacheinfo", "160000", target, path)
        git(project, "update-index", "--add", "--cacheinfo", "160000", indexed, "modules/other")
        git(project, *author, "commit", "-qm", "Parent records old child revision")
        git(project, "submodule", "init", "--", path)
        if case in ("approved-relative", "relative-noncanonical", "relative-wrong-grant"):
            relative = "../" + remote.name
            if case == "relative-noncanonical":
                relative = ".././" + remote.name
            git(project, "config", "--local", f"submodule.{name}.url", relative)
        if case == "url-rewritten":
            git(project, "config", "--local", "url.file:///unapproved.insteadOf", url)
        if case == "hidden-metadata-change":
            git(project, "update-index", "--assume-unchanged", "--", modules.name)
            modules.write_text(modules.read_text().replace("path = modules/other", "path = modules/uncommitted"))
            assert git(project, "diff", "HEAD", "--", modules.name) == ""
        prefix = project / ".git/modules/vendor"
        outside = scratch / "outside-module-admin"
        protected = {}
        if case == "nested-admin-symlink":
            outside.mkdir()
            (outside / "keep").write_bytes(b"preserve external folder")
            prefix.parent.mkdir()
            prefix.symlink_to(outside, target_is_directory=True)
            protected[outside / "keep"] = (outside / "keep").read_bytes()
        elif case == "nested-admin-repository":
            prefix.mkdir(parents=True)
            git(prefix, "init", "--bare", "-q")
            protected = {file: file.read_bytes() for file in prefix.rglob("*") if file.is_file()}
        expected = case in ("approved-empty", "approved-missing", "approved-absolute", "approved-relative", "nested-admin")
        (project / "submodule-checkout.json").write_text(json.dumps({"path": path, "expected": expected}, ensure_ascii=False))
        (project / "addons/probe/probe.gd").write_text(SUBMODULE_CHECKOUT_PROBE)
        watched = (project / ".git/index", project / ".git/config", project / ".git/HEAD", modules)
        snapshot = {item: item.read_bytes() for item in watched}
        options = {"GODOT_KOTLIN_VCS_SWITCH_WORKTREE_ROOT": str(project.resolve())} if case != "no-worktree-grant" else {}
        grant = None if case == "no-file-grant" else wrong_remote if case == "relative-wrong-grant" else remote
        result = run(engine, project, "--editor", write=True, remote_root=grant, launch_options=options)
        output = result["output"]
        assert f"VCS_SUBMODULE_CHECKOUT refused=true checkout={str(expected).lower()} repeated=false" in output, (case, output)
        assert "KotlinGitStatus factory: allocated=2 freed=2 live=0" in output and "ERROR:" not in output, (case, output)
        assert snapshot == {item: item.read_bytes() for item in watched}
        assert not any(sibling.iterdir()) and not (project / ".git/modules/other").exists()
        assert protected == {file: file.read_bytes() for file in protected}
        if expected:
            assert Path(git(child, "rev-parse", "--absolute-git-dir").strip()) == (
                project / ".git/modules" / name).resolve()
            assert (child / asset.name).read_text() == "indexed revision\n"
            assert git(child, "rev-parse", "HEAD").strip() == target
            assert git(child, "branch", "--show-current").strip() == ""
        else:
            if case == "nested-admin-symlink":
                assert prefix.is_symlink() and sorted(outside.iterdir()) == [outside / "keep"]
            elif case == "nested-admin-repository":
                assert set(protected) == {file for file in prefix.rglob("*") if file.is_file()}
                assert not (prefix / "engine").exists()
            else:
                assert not (project / ".git/modules").exists()
            assert sorted(item.name for item in child.iterdir()) == ([sentinel.name] if sentinel.is_file() else [])
            if sentinel.is_file():
                assert sentinel.read_bytes() == b"existing content\n"
        print(f"VCS_SUBMODULE_INITIAL_CHECKOUT case={case} checkout={str(expected).lower()} preserved=true",
              flush=True)
        results[case] = {"exit": result["exit"], "checked_out": expected,
                         "parent_index_unchanged": True, "sibling_unchanged": True}
    return results


ATTACHED_UPDATE_CASES = ("detach-forward", "detach-aligned", "detach-dirty", "detach-reverse",
                         "detach-missing", "detach-no-worktree-grant")


def submodule_alias_commit(repository, base, paths, author, *, blob_path="asset.txt"):
    """Build an exact duplicate-spelling tree without writing aliased checkout paths."""
    blob = git(repository, "rev-parse", f"{base}:{blob_path}").strip()
    with tempfile.TemporaryDirectory(prefix="godot-submodule-alias-index-") as scratch:
        env = {"PATH": "/usr/bin:/bin", "LC_ALL": "C", "GIT_CONFIG_NOSYSTEM": "1",
               "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_INDEX_FILE": str(Path(scratch) / "index")}

        def index(*args):
            return subprocess.check_output(
                ["/usr/bin/git", "-C", str(repository), "-c", "core.ignorecase=false",
                 "-c", "core.precomposeUnicode=false", *args],
                text=True, env=env,
            ).strip()

        index("read-tree", base)
        for path in paths:
            index("update-index", "--add", "--cacheinfo", "100644", blob, path)
        tree = index("write-tree")
    commit = git(repository, *author, "-c", "commit.gpgSign=false", "commit-tree", tree, "-p", base,
                 "-m", "Selected submodule tree aliases checkout names").strip()
    actual = git(repository, "ls-tree", "-r", "-z", "--name-only", commit).split("\0")
    assert set(paths).issubset(actual), (paths, actual)
    return commit


SUBMODULE_ALIAS_CASES = ("local-case-alias", "local-unicode-alias")


def verify_submodule_update(engine, scratch, extension_dir, *, cases=None):
    source = scratch / "submodule-update-source"
    source.mkdir()
    git(source, "init", "-q", "-b", "child")
    author = ("-c", "user.name=Parity Probe", "-c", "user.email=parity@example.invalid")
    revisions = {}
    data = source / "asset.txt"
    for label in ("initial", "forward", "nonregular"):
        data.write_text(label + "\n")
        if label == "nonregular":
            (source / "alias").symlink_to(data.name)
        git(source, "add", "--", ".")
        git(source, *author, "commit", "-qm", label)
        revisions[label] = git(source, "rev-parse", "HEAD").strip()
    for case, paths in zip(SUBMODULE_ALIAS_CASES, (
        ("Capital/one.txt", "capital/two.txt"), ("Café.txt", "Cafe\u0301.txt"),
    ), strict=True):
        revisions[case] = submodule_alias_commit(source, revisions["initial"], paths, author)
        git(source, "update-ref", f"refs/heads/{case}", revisions[case])
    results = {}
    if cases is None:
        cases = ("forward", "reverse", "dirty", "ignored", "attached", "missing",
                 "sparse", "assume-unchanged", "nonregular", "no-worktree-grant",
                 *SUBMODULE_ALIAS_CASES, *ATTACHED_UPDATE_CASES)
    for case in cases:
        attach = case.startswith("detach-")
        variant = case.removeprefix("detach-")
        project = scratch / f"submodule-update-{case}"
        prepare(project, extension_dir, False)
        git(project, "init", "-q", "-b", "parity-main")
        path = "modules/child"
        child = project / path
        modules = project / ".gitmodules"
        modules.write_text(f'[submodule "selected"]\n\tpath = {path}\n\turl = {source.as_uri()}\n')
        start = revisions["forward"] if variant == "reverse" else revisions["initial"]
        git(project, "add", "--", modules.name)
        git(project, "update-index", "--add", "--cacheinfo", "160000", start, path)
        git(project, *author, "commit", "-qm", "Recorded starting submodule revision")
        git(project, "-c", "protocol.file.allow=always", "submodule", "update", "--init", "--checkout", "--", path)
        admin = project / ".git/modules/selected"
        if attach or case == "attached":
            git(child, "switch", "-qc", "user-branch")
        if variant == "dirty":
            (child / data.name).write_text("user edit\n")
        elif case == "ignored":
            (admin / "info/exclude").write_text(".keep\n")
            (child / ".keep").write_bytes(b"ignored user file")
        elif case == "sparse":
            git(child, "config", "core.sparseCheckout", "true")
        elif case == "assume-unchanged":
            git(child, "update-index", "--assume-unchanged", "--", data.name)
            (child / data.name).write_text("hidden user edit\n")
        if variant in ("reverse", "aligned"):
            target = revisions["initial"]
        elif variant == "missing":
            target = "1" * 40
        else:
            target = revisions[case] if case in ("nonregular", *SUBMODULE_ALIAS_CASES) else revisions["forward"]
        git(project, "update-index", "--cacheinfo", "160000", target, path)
        expected = variant in ("forward", "aligned")
        (project / "submodule-checkout.json").write_text(json.dumps(
            {"path": path, "expected": expected, "update": True, "detach_attached": attach}))
        (project / "addons/probe/probe.gd").write_text(SUBMODULE_CHECKOUT_PROBE)
        watched = (project / ".git/index", project / ".git/config", project / ".git/HEAD", modules, child / ".git", admin / "config")
        parent_snapshot = {item: item.read_bytes() for item in watched}
        child_snapshot = {item: item.read_bytes() for item in (admin / "index", admin / "HEAD", child / data.name)}
        refs = git(child, "for-each-ref", "--format=%(refname) %(objectname)")
        opts = {} if variant == "no-worktree-grant" else {"GODOT_KOTLIN_VCS_SWITCH_WORKTREE_ROOT": str(project.resolve())}
        result = run(engine, project, "--editor", write=True, launch_options=opts)
        output = result["output"]
        flag = str(expected).lower()
        marker = "VCS_SUBMODULE_DETACH_UPDATE" if attach else "VCS_SUBMODULE_UPDATE"
        assert f"{marker} refused=true checkout={flag} repeated={flag}" in output, (case, output)
        assert "KotlinGitStatus factory: allocated=2 freed=2 live=0" in output and "ERROR:" not in output, (case, output)
        assert parent_snapshot == {item: item.read_bytes() for item in watched}
        assert git(child, "rev-parse", "HEAD").strip() == (target if expected else start)
        assert not (child / "alias").is_symlink()
        assert git(child, "for-each-ref", "--format=%(refname) %(objectname)") == refs, case
        if expected and variant != "aligned":
            assert (child / data.name).read_text() == "forward\n"
            assert git(child, "branch", "--show-current").strip() == ""
        else:
            assert child_snapshot == {item: item.read_bytes() for item in child_snapshot}
        if case == "ignored":
            assert (child / ".keep").read_bytes() == b"ignored user file"
        if case == "attached" or (attach and (not expected or variant == "aligned")):
            assert git(child, "branch", "--show-current").strip() == "user-branch"
        if case in SUBMODULE_ALIAS_CASES:
            assert {item.name for item in child.iterdir()} == {".git", data.name}, case
        print(f"VCS_SUBMODULE_UPDATE_WORKFLOW case={case} updated={flag} preserved=true", flush=True)
        results[case] = {"exit": result["exit"], "updated": expected, "parent_unchanged": True,
                         "child_edits_preserved": True}
    return results



def verify_submodule_restore(engine, scratch, extension_dir):
    source = scratch / "submodule-restore-source"
    source.mkdir()
    git(source, "init", "-q", "-b", "child")
    author = ("-c", "user.name=Parity Probe", "-c", "user.email=parity@example.invalid")
    asset = "asset.txt"
    revisions = {}
    for label in ("ancestor", "detached", "tip"):
        (source / asset).write_bytes(label.encode() + b"\x00\r\n")
        git(source, "add", "--", asset)
        git(source, *author, "commit", "-qm", label)
        revisions[label] = git(source, "rev-parse", "HEAD").strip()

    results = {}
    for case in ("branch", "tag", "embedded", "no-retaining-ref", "dirty", "attached", "no-discard-grant",
                 "no-switch-grant", "no-write-grant", "lock", "mismatched-worktree", "forward"):
        project = scratch / f"submodule-restore-{case}"
        prepare(project, extension_dir, False)
        git(project, "init", "-q", "-b", "parity-main")
        child_path = "modules/child 选"
        child = project / child_path
        declarations = project / ".gitmodules"
        declarations.write_text(f'[submodule "selected"]\n\tpath = {child_path}\n\turl = {source.as_uri()}\n')
        current, target = (revisions["detached"], revisions["ancestor"]) if case != "forward" else (
            revisions["ancestor"], revisions["detached"])
        git(project, "add", "--", declarations.name)
        git(project, "update-index", "--add", "--cacheinfo", "160000", current, child_path)
        git(project, *author, "commit", "-qm", "Record the present revision")
        if case == "embedded":
            child.parent.mkdir()
            git(project, "clone", "--no-hardlinks", "-q", str(source), child_path)
            git(child, "switch", "-q", "--detach", current)
            admin = child / ".git"
        else:
            git(project, "-c", "protocol.file.allow=always", "submodule", "update", "--init", "--checkout", "--", child_path)
            admin = project / ".git/modules/selected"
        if case == "tag":
            git(child, *author, "tag", "-a", "retain-detached", "-m", "retain the checkout", current)
        if case in ("tag", "no-retaining-ref"):
            git(child, "update-ref", "-d", "refs/heads/child")
        if case == "dirty":
            (child / asset).write_bytes(b"existing\x00user\xffedit\r\n")
        if case == "attached":
            git(child, "switch", "-qc", "other-local-branch")
        if case == "lock":
            (admin / "index.lock").write_bytes(b"other writer")
        if case == "mismatched-worktree":
            git(child, "config", "core.worktree", "../../../wrong-worktree")
        git(project, "update-index", "--cacheinfo", "160000", target, child_path)
        allowed = case in ("branch", "tag", "embedded")
        (project / "submodule-checkout.json").write_text(json.dumps({
            "path": child_path, "expected": allowed, "restore": True, "forward_refused": allowed,
        }))
        (project / "addons/probe/probe.gd").write_text(SUBMODULE_CHECKOUT_PROBE)
        protected = (project / ".git/index", project / ".git/config", project / ".git/HEAD", declarations,
                     admin / "config", admin / "FETCH_HEAD", admin / "index.lock")
        snapshot = lambda paths: {item: item.read_bytes() if item.is_file() else None for item in paths}
        preservation = snapshot(protected)
        before = snapshot((child / asset, admin / "index", admin / "HEAD"))
        child_git = lambda *args: git(project, f"--git-dir={admin}", f"--work-tree={child}", *args)
        refs = child_git("for-each-ref", "--format=%(refname) %(objectname)")
        retained = child_git("for-each-ref", f"--contains={current}", "--format=%(refname)", "refs/heads", "refs/tags")
        assert bool(retained) == (case != "no-retaining-ref"), (case, refs)
        objects = child_git("cat-file", "--batch-all-objects", "--batch-check=%(objectname)")
        options = {
            option: str(project.resolve()) for grant, option in (
                ("no-switch-grant", "GODOT_KOTLIN_VCS_SWITCH_WORKTREE_ROOT"),
                ("no-discard-grant", "GODOT_KOTLIN_VCS_DISCARD_ROOT"),
            ) if case != grant
        }
        result = run(engine, project, "--editor", write=case != "no-write-grant", launch_options=options)
        output = result["output"]
        flag = str(allowed).lower()
        witness = f"VCS_SUBMODULE_RESTORE refused=true checkout={flag} repeated={flag}"
        assert witness in output and "ERROR:" not in output, (case, output)
        assert "KotlinGitStatus factory: allocated=2 freed=2 live=0" in output, (case, output)
        assert snapshot(protected) == preservation, case
        assert child_git("for-each-ref", "--format=%(refname) %(objectname)") == refs, case
        assert child_git("cat-file", "--batch-all-objects", "--batch-check=%(objectname)") == objects, case
        assert child_git("rev-parse", "HEAD").strip() == (target if allowed else current), case
        if allowed:
            assert (child / asset).read_bytes() == b"ancestor\x00\r\n", case
            assert child_git("branch", "--show-current").strip() == "", case
        else:
            assert snapshot(before) == before, case
        results[case] = {"exit": result["exit"], "restored": allowed, "parent_unchanged": True,
                         "child_refs_config_and_objects_unchanged": True, "witness": witness}
    return results


ATTACHED_FETCH_UPDATE_CASES = (
    "attached-remote", "attached-embedded-remote", "attached-no-file-grant",
    "attached-wrong-file-grant", "attached-no-worktree-grant", "attached-no-write-grant",
    "attached-dirty", "attached-child-url-rewritten", "attached-unrelated",
    "attached-nonregular", "attached-missing",
)


def verify_submodule_fetch_update(engine, scratch, extension_dir, *, cases=None):
    # Match the canonical file-remote grant when macOS TMPDIR spells /private/var as /var.
    scratch = scratch.resolve()
    author = ("-c", "user.name=Parity Probe", "-c", "user.email=parity@example.invalid")
    source = scratch / "submodule-fetch-source"
    source.mkdir()
    git(source, "init", "-q", "-b", "child")
    asset = source / "asset.txt"
    asset.write_text("initial\n")
    git(source, "add", "--", asset.name)
    git(source, *author, "commit", "-qm", "Initial child revision")
    initial = git(source, "rev-parse", "HEAD").strip()
    seed = scratch / "submodule-fetch-seed.git"
    git(source, "clone", "--bare", "-q", str(source), str(seed))

    revisions = {}
    for label in ("indexed", "tip", "nonregular"):
        asset.write_text(label + "\n")
        if label == "nonregular":
            (source / "alias").symlink_to(asset.name)
        git(source, "add", "--", ".")
        git(source, *author, "commit", "-qm", label)
        revisions[label] = git(source, "rev-parse", "HEAD").strip()
    git(source, "switch", "--orphan", "unrelated")
    asset.write_text("unrelated\n")
    git(source, "add", "--", asset.name)
    git(source, *author, "commit", "-qm", "Unrelated child revision")
    revisions["unrelated"] = git(source, "rev-parse", "HEAD").strip()
    git(source, "switch", "child")
    remote = scratch / "submodule update % 源.git"
    git(source, "clone", "--bare", "-q", str(source), str(remote))
    rewritten = scratch / "submodule update unapproved.git"
    git(source, "clone", "--bare", "-q", str(source), str(rewritten))

    results = {}
    if cases is None:
        cases = ("approved", "approved-absolute", "approved-relative", "relative-noncanonical",
                 "relative-wrong-grant", "relative-child-url-rewritten", "nested-admin", "no-file-grant", "wrong-file-grant",
                 "no-write-grant", "no-worktree-grant", "dirty", "child-url-rewritten", "missing", "nonregular", "unrelated", *ATTACHED_FETCH_UPDATE_CASES)
    for case in cases:
        attached = case.startswith("attached-")
        shape = case.removeprefix("attached-")
        embedded = shape == "embedded-remote"
        project = scratch / f"submodule-fetch-{case}"
        prepare(project, extension_dir, False)
        git(project, "init", "-q", "-b", "parity-main")
        path = "modules/child"
        child = project / path
        modules = project / ".gitmodules"
        name = "vendor/engine/terrain" if case == "nested-admin" else "selected"
        endpoint = str(remote) if case == "approved-absolute" else remote.as_uri()
        modules.write_text(f'[submodule "{name}"]\n\tpath = {path}\n\turl = {endpoint}\n')
        git(project, "add", "--", modules.name)
        git(project, "update-index", "--add", "--cacheinfo", "160000", initial, path)
        git(project, *author, "commit", "-qm", "Record child revision already checked out")
        # Initial checkout has only 'initial'. The configured authorized remote now
        # contains the requested object and a different tip.
        git(project, "submodule", "init", "--", path)
        if embedded:
            child.parent.mkdir()
            git(project, "clone", "--no-hardlinks", "-q", str(seed), path)
        else:
            git(project, "-c", "protocol.file.allow=always", "-c", f"submodule.{name}.url={seed.as_uri()}",
                "submodule", "update", "--checkout", "--", path)
        if attached:
            git(child, "switch", "-qc", "keep-local-branch")
        git(child, "remote", "set-url", "origin", remote.as_uri())
        if case.startswith("relative-") or case == "approved-relative":
            relative = "../" + remote.name
            if case == "relative-noncanonical":
                relative = ".././" + remote.name
            git(project, "config", "--local", f"submodule.{name}.url", relative)
        admin = child / ".git" if embedded else project / ".git/modules" / name
        if shape == "dirty":
            (child / asset.name).write_bytes(b"uncommitted child edit\n")
        if shape in ("child-url-rewritten", "relative-child-url-rewritten"):
            git(child, "config", "--local", f"url.{rewritten.as_uri()}.insteadOf", remote.as_uri())
        target = "1" * 40 if shape == "missing" else revisions.get(shape, revisions["indexed"])
        git(project, "update-index", "--cacheinfo", "160000", target, path)
        expected = shape in ("approved", "approved-absolute", "approved-relative", "nested-admin",
                             "remote", "embedded-remote")
        (project / "submodule-checkout.json").write_text(json.dumps({
            "path": path, "expected": expected, "update": True, "detach_attached": attached,
        }))
        (project / "addons/probe/probe.gd").write_text(SUBMODULE_CHECKOUT_PROBE)

        watched = (project / ".git/index", project / ".git/config", project / ".git/HEAD", modules,
                   child / ".git", admin / "config", admin / "FETCH_HEAD")
        snapshot = {item: item.read_bytes() if item.is_file() else None for item in watched}
        child_snapshot = {item: item.read_bytes() for item in (admin / "index", admin / "HEAD", child / asset.name)}
        local_objects = git(child, "cat-file", "--batch-all-objects", "--batch-check=%(objectname)").splitlines()
        assert target not in local_objects, case
        refs = git(child, "for-each-ref", "--format=%(refname) %(objectname)")
        options = {} if shape == "no-worktree-grant" else {"GODOT_KOTLIN_VCS_SWITCH_WORKTREE_ROOT": str(project.resolve())}
        grant = None if shape == "no-file-grant" else seed if shape in ("wrong-file-grant", "relative-wrong-grant") else remote
        result = run(engine, project, "--editor", write=shape != "no-write-grant", remote_root=grant, launch_options=options)
        flag = str(expected).lower()
        output = result["output"]
        marker = "VCS_SUBMODULE_DETACH_UPDATE" if attached else "VCS_SUBMODULE_UPDATE"
        assert f"{marker} refused=true checkout={flag} repeated={flag}" in output, (case, output)
        assert "KotlinGitStatus factory: allocated=2 freed=2 live=0" in output and "ERROR:" not in output, (case, output)
        assert snapshot == {item: item.read_bytes() if item.is_file() else None for item in watched}, case
        assert git(child, "for-each-ref", "--format=%(refname) %(objectname)") == refs, case
        assert git(child, "rev-parse", "HEAD").strip() == (target if expected else initial), case
        if expected:
            assert (child / asset.name).read_text() == "indexed\n"
            assert git(child, "branch", "--show-current").strip() == ""
            if attached:
                assert git(child, "rev-parse", "refs/heads/keep-local-branch").strip() == initial
            assert revisions["tip"] not in git(child, "cat-file", "--batch-all-objects",
                                               "--batch-check=%(objectname)").splitlines(), case
        else:
            assert child_snapshot == {item: item.read_bytes() for item in child_snapshot}, case
            assert git(child, "cat-file", "--batch-all-objects", "--batch-check=%(objectname)").splitlines() == local_objects, case
        results[case] = {"exit": result["exit"], "updated": expected, "indexed_object_initially_absent": True,
                         "parent_unchanged": True, "child_refs_and_fetch_head_unchanged": True,
                         "attached": attached, "embedded": embedded}
    return results


SUBMODULE_PREFLIGHT_PROBE = r'''@tool
extends EditorPlugin

func _enter_tree() -> void:
    _run.call_deferred()

func _run() -> void:
    var plan: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://submodule-checkout.json"))
    var adapter := ClassDB.instantiate(&"KotlinGitStatus") as KotlinGitStatus
    if adapter == null:
        get_tree().quit(1)
        return
    var paths := PackedStringArray(plan.paths)
    var ready := adapter.preflight_local_submodule_updates(paths)
    var dynamic: bool = adapter.call(&"preflight_local_submodule_updates", paths)
    var too_many := PackedStringArray()
    for index in 17:
        too_many.append("module" + str(index))
    var invalid := not adapter.preflight_local_submodule_updates(PackedStringArray()) \
        and not adapter.preflight_local_submodule_updates(PackedStringArray([paths[0], paths[0]])) \
        and not adapter.preflight_local_submodule_updates(PackedStringArray([plan.owner, paths[0]])) \
        and not adapter.preflight_local_submodule_updates(PackedStringArray([plan.owner])) \
        and not adapter.preflight_local_submodule_updates(PackedStringArray([paths[0], "../outside"])) \
        and not adapter.preflight_local_submodule_updates(too_many)
    var expected_local: bool = plan.get("expected_local", plan.expected)
    var ok := ready == expected_local and dynamic == ready and invalid
    if plan.get("authorized", false):
        var authorization_ready := adapter.preflight_authorized_submodule_updates(paths)
        var authorization_dynamic: bool = adapter.call(&"preflight_authorized_submodule_updates", paths)
        print("VCS_SUBMODULE_AUTHORIZED_PREFLIGHT local=", ready, " ready=", authorization_ready,
            " variant=", authorization_dynamic, " invalid_refused=", invalid)
        ok = ok and authorization_ready == plan.expected and authorization_dynamic == authorization_ready
    else:
        print("VCS_SUBMODULE_GROUP_PREFLIGHT ready=", ready, " variant=", dynamic, " invalid_refused=", invalid)
    adapter.free()
    get_tree().quit(int(not ok))
'''


SUBMODULE_PREFLIGHT_MENU_PROBE = r'''@tool
extends EditorPlugin

const ADDON := "kotlin-buffer-diff"
const ACTION := "Preflight Local Git Submodule Updates"

func _enter_tree() -> void:
    _run.call_deferred()

func _menu_action(invoke: bool = false) -> bool:
    for menu in EditorInterface.get_base_control().find_children("*", "PopupMenu", true, false):
        for index in menu.item_count:
            if menu.get_item_text(index) == ACTION:
                if invoke:
                    menu.index_pressed.emit(index)
                return true
    return false

func _run() -> void:
    await get_tree().process_frame
    EditorInterface.set_plugin_enabled(ADDON, true)
    var plan: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://submodule-checkout.json"))
    var case: String = plan.case
    var base := EditorInterface.get_base_control()
    var menu := _menu_action(true)
    var dialog := base.find_child("KotlinGitSubmodulePreflight", true, false) as ConfirmationDialog
    if not menu or dialog == null or not dialog.visible:
        get_tree().quit(1)
        return
    var paths := dialog.find_child("SubmodulePaths", true, false) as TextEdit
    var authorized := dialog.find_child("IncludeAuthorizedLocalBare", true, false) as CheckBox
    if paths == null or authorized == null or authorized.button_pressed or dialog.get_ok_button().text != "Preflight":
        get_tree().quit(2)
        return
    var expected_paths := "\n".join(PackedStringArray(plan.paths))
    paths.text = expected_paths
    authorized.button_pressed = plan.get("authorized", false)
    var cancelled := case == "dialog-cancel"
    var result := false
    var panel: TextEdit
    if cancelled:
        dialog.get_cancel_button().pressed.emit()
        await get_tree().process_frame
        var closed := not dialog.visible
        var no_result := base.find_child("KotlinGitBufferDiff", true, false) == null
        var reopened := _menu_action(true)
        await get_tree().process_frame
        result = closed and no_result and reopened and dialog.visible and paths.text.is_empty() and not authorized.button_pressed
        if not result:
            print("VCS_SUBMODULE_MENU_CANCEL closed=", closed, " no_result=", no_result, " reopened=", reopened,
                " visible=", dialog.visible, " empty=", paths.text.is_empty())
        dialog.get_cancel_button().pressed.emit()
    else:
        var expected := "Git refused the selected submodule group."
        if plan.expected:
            expected = "%d local submodule checkouts passed preflight." % plan.paths.size()
            if authorized.button_pressed:
                expected = "%d submodule checkouts passed local or authorized-source preflight." % plan.paths.size()
        if case == "dialog-empty":
            paths.clear()
            expected_paths = ""
            expected = "Enter between 1 and 16 submodule paths."
        elif case == "dialog-over-count":
            var repeated := PackedStringArray()
            for index in 17:
                repeated.append("modules/" + str(index))
            paths.text = "\n".join(repeated)
            expected_paths = ""
            expected = "Enter between 1 and 16 submodule paths."
        elif case == "dialog-duplicate":
            expected_paths = plan.paths[0] + "\n" + plan.paths[0]
            paths.text = expected_paths
        var expected_text := expected if expected_paths.is_empty() else expected + "\n" + expected_paths
        dialog.get_ok_button().pressed.emit()
        panel = base.find_child("KotlinGitBufferDiff", true, false) as TextEdit
        result = not dialog.visible and panel != null and not panel.editable and panel.text == expected_text
        if not result and panel != null:
            print("VCS_SUBMODULE_MENU_TEXT ", panel.text)
    EditorInterface.set_plugin_enabled(ADDON, false)
    await get_tree().process_frame
    var cleanup := not _menu_action() and not is_instance_valid(dialog) and not is_instance_valid(panel)
    print("VCS_SUBMODULE_PREFLIGHT_MENU case=", case, " ready=", bool(plan.expected), " cancelled=", cancelled,
        " result=", result, " cleanup=", cleanup)
    get_tree().quit(int(not result or not cleanup))
'''


SUBMODULE_LOCAL_PLAN_PROBE = r'''@tool
extends EditorPlugin

const ADDON := "kotlin-buffer-diff"
const ACTION := "Inspect Local Git Submodule Update Plan"

func _enter_tree() -> void:
    _run.call_deferred()

func _menu_plan(paths: PackedStringArray) -> String:
    var base := EditorInterface.get_base_control()
    for menu in base.find_children("*", "PopupMenu", true, false):
        for index in menu.item_count:
            if menu.get_item_text(index) != ACTION:
                continue
            menu.index_pressed.emit(index)
            var dialog := base.find_child("KotlinGitSubmodulePreflight", true, false) as ConfirmationDialog
            if dialog == null or not dialog.visible or dialog.get_ok_button().text != "Inspect Plan":
                return ""
            var source := dialog.find_child("IncludeAuthorizedLocalBare", true, false) as CheckBox
            var input := dialog.find_child("SubmodulePaths", true, false) as TextEdit
            if source == null or source.visible or input == null:
                return ""
            input.text = "\n".join(paths)
            dialog.get_ok_button().pressed.emit()
            var panel := base.find_child("KotlinGitBufferDiff", true, false) as TextEdit
            return panel.text if panel != null and not panel.editable else ""
    return ""

func _replace(path: String, contents: PackedByteArray) -> bool:
    var file := FileAccess.open(path, FileAccess.WRITE)
    if file == null:
        return false
    file.store_buffer(contents)
    var ok := file.get_error() == OK
    file.close()
    return ok

func _run() -> void:
    await get_tree().process_frame
    EditorInterface.set_plugin_enabled(ADDON, true)
    var plan: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://submodule-checkout.json"))
    var adapter := ClassDB.instantiate(&"KotlinGitStatus") as KotlinGitStatus
    if adapter == null:
        get_tree().quit(1)
        return
    var paths := PackedStringArray(plan.paths)
    var baseline := adapter.inspect_local_submodule_update_plan(paths)
    var dynamic: Dictionary = adapter.call(&"inspect_local_submodule_update_plan", paths)
    var ready: bool = baseline.get("ok", false)
    var ok: bool = ready == plan.expected and baseline == dynamic
    var changed := false
    var stable := false
    var menu := _menu_plan(paths)
    if ready:
        var entries: Array = baseline.entries
        var repos: Array = baseline.repositories
        stable = entries.size() == 2 and repos.size() == 4 and baseline.root == repos[0] \
            and baseline.root.get("commit", "") == plan.root_commit
        for index in entries.size():
            var entry: Dictionary = entries[index]
            stable = stable and entry.path == paths[index] and entry.current == plan.currents[index] \
                and entry.target == plan.target and entry.checked_out == (plan.currents[index] == plan.target)
        for repository: Dictionary in repos:
            var metadata: Dictionary = repository.metadata
            stable = stable and str(repository.get("commit", "")).length() == 40 \
                and str(repository.checkout_identity).contains(":") and str(repository.administration_identity).contains(":") \
                and str(metadata.HEAD).length() == 64 and str(metadata.index).length() == 64 and str(metadata.config).length() == 64
        var reversed := adapter.inspect_local_submodule_update_plan(PackedStringArray([paths[1], paths[0]]))
        stable = stable and reversed.get("ok", false) and reversed.entries[0].path == paths[1] and reversed != baseline \
            and _menu_plan(paths).contains("Plan unchanged since the last inspection.")
        ok = ok and stable and menu.begins_with("Local submodule update plan") and plan.currents[0] in menu \
            and plan.currents[1] in menu and plan.target in menu
        if plan.has("alternate_root"):
            var reference := "res://.git/refs/heads/main"
            var original := FileAccess.get_file_as_bytes(reference)
            if _replace(reference, (str(plan.alternate_root) + "\n").to_utf8_buffer()):
                var updated := adapter.inspect_local_submodule_update_plan(paths)
                changed = updated.get("ok", false) and updated.entries == baseline.entries \
                    and updated.root.get("commit", "") == plan.alternate_root and updated != baseline \
                    and _menu_plan(paths).contains("Plan changed since the last inspection.")
                ok = _replace(reference, original) and ok and changed
                var restored := adapter.inspect_local_submodule_update_plan(paths)
                ok = ok and restored == baseline
    else:
        ok = ok and baseline.size() == 1 and "could not verify a local update plan" in menu
    adapter.free()
    EditorInterface.set_plugin_enabled(ADDON, false)
    await get_tree().process_frame
    var cleanup := EditorInterface.get_base_control().find_child("KotlinGitSubmodulePreflight", true, false) == null
    print("VCS_SUBMODULE_LOCAL_PLAN case=", plan.case, " ready=", ready, " stable=", stable, " changed=", changed,
        " cleanup=", cleanup, " ok=", ok)
    get_tree().quit(int(not ok or not cleanup))
'''


SUBMODULE_PLAN_PROGRESS_PROBE = r'''@tool
extends EditorPlugin

const ADDON := "kotlin-buffer-diff"
const INSPECT := "Inspect Local Git Submodule Update Plan"
const PROGRESS := "Check Local Git Submodule Plan Progress"
const APPLY := "Apply Next Local Git Submodule Plan Step"
const RESUME := "Resume Saved Local Git Submodule Plan"
const RECORD := "Apply Next Submodule Step with Recovery Record"
const RECEIPT := "Inspect Latest Submodule Step Recovery Record"
const RETRY := "Retry Recorded Local Submodule Step"
const GROUP_CONTINUE := "Continue Recorded Local Submodule Group"
const GROUP_UNDO := "Restore Previous Recorded Submodule in Group"
const GROUP_UNDO_ALL := "Restore All Verified Recorded Submodules"
const GROUP_APPLY_ALL := "Apply Verified Local Submodule Group"
const GROUP_CONTINUE_ALL := "Continue Verified Local Submodule Group"
const ROLLBACK := "Restore Original Recorded Submodule Checkout"
const FINISH_PARTIAL := "Finish Interrupted Detached Submodule Checkout"
const FINISH_WHOLE := "Finish Complete Interrupted Submodule Step"
const RESTORE_WHOLE := "Restore Complete Interrupted Submodule Step"
const REWIND_PARTIAL := "Restore Detached Submodule HEAD for Original Files"
const RESTORE_INDEX := "Restore Recorded Submodule Index for Original Files"
const FINISH_INDEX := "Finish Recorded Submodule Index for Target Files"
const REPAIR_INDEX := "Repair Mixed Recorded Submodule Index"
const RECOVER_SHARED_INDEX := "Recover Missing Submodule Shared Index"
const RESTORE_SHARED_INDEX_BACKUP := "Restore Submodule Shared Index from Backup"
const EXPORT_MIXED := "Export Mixed Recorded Submodule Files"
const RECEIPT_TOOL := preload("res://addons/kotlin-buffer-diff/linked_pull.gd")

func _enter_tree() -> void:
    _run.call_deferred()

func _menu(action: String, invoke: bool = false) -> bool:
    for menu in EditorInterface.get_base_control().find_children("*", "PopupMenu", true, false):
        for index in menu.item_count:
            if menu.get_item_text(index) == action:
                if invoke:
                    menu.index_pressed.emit(index)
                return true
    return false

func _panel() -> String:
    var panel := EditorInterface.get_base_control().find_child("KotlinGitBufferDiff", true, false) as TextEdit
    return panel.text if panel != null and not panel.editable else ""

func _progress() -> String:
    return _panel() if _menu(PROGRESS, true) else ""

func _inspect(paths: PackedStringArray) -> bool:
    if not _menu(INSPECT, true):
        return false
    var dialog := EditorInterface.get_base_control().find_child("KotlinGitSubmodulePreflight", true, false) as ConfirmationDialog
    if dialog == null or not dialog.visible:
        return false
    var input := dialog.find_child("SubmodulePaths", true, false) as TextEdit
    if input == null:
        return false
    input.text = "\n".join(paths)
    dialog.get_ok_button().pressed.emit()
    return _panel().begins_with("Local submodule update plan")

func _replace(path: String, data: PackedByteArray) -> bool:
    var file := FileAccess.open(path, FileAccess.WRITE)
    if file == null:
        return false
    file.store_buffer(data)
    var ok := file.get_error() == OK
    file.close()
    return ok

func _confirm_one(path: String, current: String, target: String, action: String = APPLY) -> ConfirmationDialog:
    if not _menu(action, true):
        return null
    var dialog := EditorInterface.get_base_control().find_child("KotlinGitSubmodulePlanStep", true, false) as ConfirmationDialog
    if dialog != null and dialog.visible and dialog.get_ok_button().text == "Apply One Step" \
            and path in dialog.dialog_text and current in dialog.dialog_text and target in dialog.dialog_text:
        return dialog
    return null

func _apply_plan(plan: Dictionary, paths: PackedStringArray) -> void:
    var ok := _inspect(paths)
    var result := ""
    if plan.case == "apply-bad-witness":
        var adapter := ClassDB.instantiate(&"KotlinGitStatus") as KotlinGitStatus
        if adapter == null:
            get_tree().quit(1)
            return
        var inspected := adapter.inspect_local_submodule_update_plan(paths)
        var entry: Dictionary = inspected.entries[0]
        var leaf: Dictionary = entry.checkout
        var witness := PackedStringArray([entry.path, entry.current, entry.target, inspected.root.commit,
            entry.parent.metadata.index, leaf.checkout_identity, leaf.administration_identity,
            leaf.metadata.HEAD, leaf.metadata.index, "1".repeat(64)])
        ok = not adapter.apply_planned_local_submodule_step(witness) and ok
        witness[9] = leaf.metadata.config
        witness[3] = "2".repeat(40)
        ok = not bool(adapter.call(&"apply_planned_local_submodule_step", witness)) and ok
        adapter.free()
        result = _progress()
    else:
        for index: int in plan.confirm_steps:
            var dialog := _confirm_one(paths[index], plan.current, plan.target)
            if dialog == null:
                get_tree().quit(2)
                return
            if plan.case == "apply-cancel":
                dialog.get_cancel_button().pressed.emit()
                await get_tree().process_frame
                ok = not dialog.visible and ok
            elif plan.case == "apply-dirty-late" or plan.case == "apply-root-late":
                var file: String = plan.changed_path
                var saved := FileAccess.get_file_as_bytes(file)
                ok = _replace(file, str(plan.changed_contents).to_utf8_buffer()) and ok
                dialog.get_ok_button().pressed.emit()
                ok = "changed after confirmation opened" in _panel() and ok
                ok = _replace(file, saved) and ok
            else:
                dialog.get_ok_button().pressed.emit()
                ok = _panel() == "Updated the planned submodule: " + paths[index] and ok
        result = _progress()
        if plan.case == "apply-complete":
            ok = _menu(APPLY, true) and _panel() == "Every selected submodule already matches its target." and ok
    ok = result == plan.progress and ok
    EditorInterface.set_plugin_enabled(ADDON, false)
    await get_tree().process_frame
    var cleanup := not _menu(APPLY) \
        and EditorInterface.get_base_control().find_child("KotlinGitSubmodulePlanStep", true, false) == null
    print("VCS_SUBMODULE_APPLY_STEP case=", plan.case, " progress=", result, " cleanup=", cleanup, " ok=", ok)
    get_tree().quit(int(not cleanup or not ok))


func _retry_step(plan: Dictionary, paths: PackedStringArray) -> bool:
    if plan.case in ["receipt-before", "receipt-before-cancel", "receipt-before-late", "receipt-before-receipt-rewrite"]:
        var dialog := _confirm_one(paths[0], plan.current, plan.target, RETRY)
        if dialog == null or plan.record_name not in dialog.dialog_text:
            return false
        if plan.case == "receipt-before-cancel":
            dialog.get_cancel_button().pressed.emit()
            await get_tree().process_frame
            return not dialog.visible
        if plan.case == "receipt-before-late" or plan.case == "receipt-before-receipt-rewrite":
            var file: String = plan.record_path if plan.case == "receipt-before-receipt-rewrite" else "res://" + paths[0] + "/asset.txt"
            var saved := FileAccess.get_file_as_bytes(file)
            var replacement := saved.duplicate()
            replacement.append_array("\nfixture change during retry confirmation\n".to_utf8_buffer())
            if not _replace(file, replacement):
                return false
            dialog.get_ok_button().pressed.emit()
            var expected := "recovery record changed after confirmation opened" if plan.case == "receipt-before-receipt-rewrite" \
                else "submodule plan changed after confirmation opened"
            var refused := expected in _panel()
            return _replace(file, saved) and refused
        dialog.get_ok_button().pressed.emit()
        return _panel().begins_with("Updated the planned submodule: " + paths[0]) \
            and plan.record_name in _panel() and _menu(RETRY, true) \
            and _panel() == "The recorded submodule step already matches its target."
    if not _menu(RETRY, true):
        return false
    return _panel().begins_with(plan.expected_retry) \
        and EditorInterface.get_base_control().find_child("KotlinGitSubmodulePlanStep", true, false) == null


func _rollback_step(plan: Dictionary, paths: PackedStringArray) -> bool:
    if not _menu(ROLLBACK, true):
        return false
    var dialog := EditorInterface.get_base_control().find_child("KotlinGitSubmodulePlanStep", true, false) as ConfirmationDialog
    if plan.case in ["receipt-before", "receipt-foreign", "receipt-tampered"]:
        var refusal := "Git could not read a verified submodule recovery record." if plan.case == "receipt-tampered" \
            else "The current state does not match a completed recorded submodule step."
        return dialog == null and _panel().begins_with(refusal)
    if dialog == null or not dialog.visible or dialog.get_ok_button().text != "Restore Original Checkout" \
        or paths[0] not in dialog.dialog_text or plan.record_name not in dialog.dialog_text \
        or ("%s → %s" % [plan.target, plan.current]) not in dialog.dialog_text:
        return false
    if plan.case == "receipt-rollback-late-edit":
        var file := "res://" + paths[0] + "/asset.txt"
        var saved := FileAccess.get_file_as_bytes(file)
        if not _replace(file, "late editor change".to_utf8_buffer()):
            return false
        dialog.get_ok_button().pressed.emit()
        return _replace(file, saved) and "changed after confirmation opened" in _panel()
    dialog.get_ok_button().pressed.emit()
    if plan.case in ["receipt-rollback-stale-branch", "receipt-rollback-reflog"]:
        return _panel().begins_with("Git refused to restore the original submodule checkout.")
    return _panel().begins_with("Restored the original submodule checkout: " + paths[0]) \
        and plan.record_name in _panel() and _menu(ROLLBACK, true) \
        and _panel() == "The current state does not match a completed recorded submodule step." and not dialog.visible


func _finish_partial_step(plan: Dictionary, paths: PackedStringArray) -> bool:
    var rewind: bool = plan.get("rewind", false)
    var restage: bool = plan.get("restage", false)
    var finish_index: bool = plan.get("finish_index", false)
    var repair_index: bool = plan.get("repair_index", false)
    var menu_label := REWIND_PARTIAL if rewind else FINISH_PARTIAL
    var success := "Restored the original detached HEAD: " if rewind else "Finished the interrupted detached checkout: "
    var refusal := "Git refused to restore the original detached HEAD." if rewind else "Git refused to finish the interrupted checkout."
    var prompt := "Only Git HEAD will move back." if rewind else "Only Git HEAD will advance."
    if repair_index:
        menu_label = REPAIR_INDEX
        success = "Repaired the mixed submodule index: "
        refusal = "Git refused to repair the mixed submodule index."
        prompt = "Only the Git index will change."
    elif restage:
        menu_label = RESTORE_INDEX
        success = "Restored the original submodule index entries: "
        refusal = "Git refused to restore the original submodule index."
        prompt = "Only the Git index will change."
    elif finish_index:
        menu_label = FINISH_INDEX
        success = "Finished the target submodule index entries: "
        refusal = "Git refused to finish the target submodule index."
        prompt = "Only the Git index will change."
    if not _menu(menu_label, true):
        return false
    var dialog := EditorInterface.get_base_control().find_child("KotlinGitSubmodulePlanStep", true, false) as ConfirmationDialog
    if (plan.case in ["receipt-before-partial-mixed", "receipt-before-partial-attached", "receipt-before-partial-untracked",
        "receipt-before-partial-stale-reflog", "receipt-before-partial-changed-index", "receipt-before-partial-live-branch",
        "receipt-before-partial-missing-file", "receipt-before-partial-retained-file", "receipt-before-partial-case-spelling",
        "receipt-before-partial-foreign-index", "receipt-before-partial-intent-to-add", "receipt-before-partial-unmerged"]
        or plan.get("split_refusal", false)):
        var reason: String = plan.get("refusal_reason", "")
        return dialog == null and _panel().begins_with(refusal) and (reason.is_empty() or reason in _panel())
    var reverse := rewind or restage or (repair_index and not finish_index)
    var from: String = plan.target if reverse else plan.current
    var to: String = plan.current if reverse else plan.target
    if dialog == null or not dialog.visible or paths[0] not in dialog.dialog_text or plan.record_name not in dialog.dialog_text \
        or prompt not in dialog.dialog_text or ("%s → %s" % [from, to]) not in dialog.dialog_text:
        return false
    if restage and dialog.get_ok_button().text != "Restore Original Index":
        return false
    if repair_index:
        var chosen: String = plan.target if finish_index else plan.current
        if dialog.get_ok_button().text != "Repair Index" or ("detached HEAD " + chosen) not in dialog.dialog_text:
            return false
    elif finish_index and dialog.get_ok_button().text != "Finish Target Index":
        return false
    if restage:
        var detached: String = plan.target if plan.get("rewind_after_index", false) else plan.current
        if "Detached HEAD stays at " + detached + "." not in dialog.dialog_text:
            return false
        if plan.get("rewind_after_index", false) and REWIND_PARTIAL not in dialog.dialog_text:
            return false
    if finish_index and not repair_index:
        var detached: String = plan.current if plan.get("index_before_head", false) else plan.target
        if "Detached HEAD stays at " + detached + "." not in dialog.dialog_text:
            return false
        if plan.get("index_before_head", false) and FINISH_PARTIAL not in dialog.dialog_text:
            return false
    if plan.case == "receipt-before-partial-detached-switch":
        var head: String = plan.head_path
        var reflog: String = plan.reflog_path
        var saved_head := FileAccess.get_file_as_bytes(head)
        var had_reflog := FileAccess.file_exists(reflog)
        var saved_reflog := FileAccess.get_file_as_bytes(reflog) if had_reflog else PackedByteArray()
        if not _replace(head, Marshalls.base64_to_raw(plan.late_head)) \
            or not _replace(reflog, Marshalls.base64_to_raw(plan.late_reflog)):
            return false
        dialog.get_ok_button().pressed.emit()
        var refused := _panel().begins_with(refusal) and "changed after confirmation opened" in _panel()
        var restored_head := _replace(head, saved_head)
        var restored_reflog := _replace(reflog, saved_reflog) if had_reflog else DirAccess.remove_absolute(reflog) == OK
        return refused and restored_head and restored_reflog
    if plan.get("split_late_file", false):
        var file := "res://" + paths[0] + "/asset.txt"
        var saved := FileAccess.get_file_as_bytes(file)
        var python := OS.get_environment("GODOT_KOTLIN_LINKED_PULL_PYTHON")
        var writer := "from pathlib import Path; import base64, sys; Path(sys.argv[1]).write_bytes(base64.b64decode(sys.argv[2]))"
        var args := ["-I", "-S", "-c", writer, ProjectSettings.globalize_path(file)]
        var late := "late edit".to_utf8_buffer()
        if OS.execute(python, args + [Marshalls.raw_to_base64(late)]) != 0:
            return false
        dialog.get_ok_button().pressed.emit()
        var preserved := FileAccess.get_file_as_bytes(file) == late and _panel().begins_with(refusal)
        return OS.execute(python, args + [Marshalls.raw_to_base64(saved)]) == 0 and preserved
    if plan.case == "receipt-before-partial-late":
        var file := "res://" + paths[0] + "/asset.txt"
        var saved := FileAccess.get_file_as_bytes(file)
        if not _replace(file, "late edit".to_utf8_buffer()):
            return false
        dialog.get_ok_button().pressed.emit()
        return _replace(file, saved) and _panel().begins_with(refusal)
    if plan.has("late_split_source"):
        var python := OS.get_environment("GODOT_KOTLIN_LINKED_PULL_PYTHON")
        var writer := "import os, sys; os.replace(sys.argv[1], sys.argv[2])"
        if OS.execute(python, ["-I", "-S", "-c", writer, plan.late_split_source, plan.late_split_destination]) != 0:
            return false
        dialog.get_ok_button().pressed.emit()
        return _panel().begins_with(refusal) and "changed after confirmation opened" in _panel()
    var split_preview := "The existing shared index stays in place." in dialog.dialog_text
    dialog.get_ok_button().pressed.emit()
    if plan.case == "receipt-before-partial-locked" or plan.get("split_locked", false):
        return _panel().begins_with(refusal)
    if plan.get("split_case", false):
        print("VCS_SUBMODULE_SPLIT_REPAIR_UI preview=", split_preview,
            " success=", "The shared index stayed in place." in _panel())
    return _panel().begins_with(success + paths[0]) and plan.record_name in _panel() \
        and _menu(menu_label, true) and _panel().begins_with(refusal) and not dialog.visible


func _reverse_group_receipt(plan: Dictionary, paths: PackedStringArray) -> bool:
    if not _menu(GROUP_UNDO, true):
        return false
    var dialog := EditorInterface.get_base_control().find_child("KotlinGitSubmodulePlanStep", true, false) as ConfirmationDialog
    if plan.undo_refused:
        return dialog == null and _panel().begins_with("Git could not verify the previous recorded submodule checkout.")
    if dialog == null or not dialog.visible or dialog.get_ok_button().text != "Restore Original Checkout" \
        or paths[plan.undo_index] not in dialog.dialog_text or plan.undo_record not in dialog.dialog_text \
        or ("%s → %s" % [plan.target, plan.current]) not in dialog.dialog_text:
        return false
    if plan.case == "receipt-after-group-undo-late":
        var path := "res://" + paths[1 - int(plan.undo_index)] + "/asset.txt"
        var original := FileAccess.get_file_as_bytes(path)
        if not _replace(path, "late edit in other checkout".to_utf8_buffer()):
            return false
        dialog.get_ok_button().pressed.emit()
        return _replace(path, original) and "changed after confirmation opened" in _panel()
    dialog.get_ok_button().pressed.emit()
    var restored: bool = _panel().begins_with("Restored the original submodule checkout: " + paths[plan.undo_index]) \
        and plan.undo_record in _panel()
    if plan.receipt_phase == "group-undo-last":
        return restored and _menu(GROUP_UNDO, true) and _panel() == "Every recorded checkout is at its original state."
    return restored


func _continue_group_receipt(plan: Dictionary, paths: PackedStringArray) -> bool:
    if plan.receipt_phase == "group-inspect":
        if not _menu(RECEIPT, true):
            return false
        if plan.case == "receipt-after-group-ancestor":
            return _panel().begins_with("Git could not read a verified submodule recovery record.") \
                and _menu(GROUP_CONTINUE, true) and _panel().begins_with("Git could not read a verified submodule recovery record.")
        if "Recorded group checkpoints (2):" not in _panel() or plan.record_name not in _panel() or plan.second_record not in _panel():
            return false
        if plan.case == "receipt-after-group-retry":
            if not _panel().begins_with("The checkout still matches the state before the recorded submodule step."):
                return false
            var retry := _confirm_one(paths[1], plan.current, plan.target, RETRY)
            if retry == null or plan.second_record not in retry.dialog_text:
                return false
            retry.get_ok_button().pressed.emit()
            if not _panel().begins_with("Updated the planned submodule: " + paths[1]):
                return false
        return _menu(GROUP_CONTINUE, true) and _panel() == "Every recorded submodule already matches its target."
    if plan.case == "receipt-after-group-dirty":
        return _menu(GROUP_CONTINUE, true) and _panel() == "The current state does not match a completed recorded submodule step."
    var dialog := _confirm_one(paths[1], plan.current, plan.target, GROUP_CONTINUE)
    if dialog == null or plan.record_name not in dialog.dialog_text:
        return false
    if plan.case == "receipt-after-group-late":
        var path := "res://" + paths[1] + "/asset.txt"
        var original := FileAccess.get_file_as_bytes(path)
        if not _replace(path, "unrelated user edit".to_utf8_buffer()):
            return false
        dialog.get_ok_button().pressed.emit()
        return _replace(path, original) and "changed after confirmation opened" in _panel()
    if plan.case in ["receipt-after-group-retry", "receipt-after-group-undo-pending"]:
        var adapter := ClassDB.instantiate(&"KotlinGitStatus") as KotlinGitStatus
        if adapter == null:
            return false
        var plan_after_first := adapter.inspect_local_submodule_update_plan(paths)
        adapter.free()
        var checkpoint := RECEIPT_TOOL.submodule_step_receipt(plan_after_first, plan.record_name)
        return str(checkpoint.get("record", "")).length() == 64
    dialog.get_ok_button().pressed.emit()
    return _panel().begins_with("Updated the planned submodule: " + paths[1]) and "Recovery record:" in _panel()


func _export_mixed_files(plan: Dictionary, paths: PackedStringArray) -> bool:
    if not _menu(EXPORT_MIXED, true):
        return false
    var dialog := EditorInterface.get_base_control().find_child("KotlinGitSubmoduleFileExport", true, false) as ConfirmationDialog
    if plan.get("structural_refusal", false):
        return dialog == null and _panel().begins_with("Mixed submodule export refused.")
    if plan.case in ["receipt-before-mixed-export-dirty", "receipt-before-mixed-export-untracked",
        "receipt-before-mixed-export-pure", "receipt-before-mixed-export-missing", "receipt-before-mixed-export-case-spelling",
        "receipt-before-mixed-export-staged-foreign", "receipt-before-mixed-export-staged-hidden",
        "receipt-before-mixed-export-staged-split-foreign", "receipt-before-mixed-export-staged-split-hidden"]:
        return dialog == null and _panel().begins_with("Mixed submodule export refused.")
    if dialog == null or not dialog.visible or dialog.get_ok_button().text != "Export ZIP Copy" \
        or plan.record_name not in dialog.dialog_text or paths[0] not in dialog.dialog_text:
        print("VCS_MIXED_EXPORT_PREVIEW ", _panel())
        return false
    var location := dialog.find_child("SubmoduleExportDirectory", true, false) as LineEdit
    if location == null:
        return false
    location.text = plan.export_path
    if plan.get("differing_paths", false) and not "Verified absent paths in the manifest (1)." in dialog.dialog_text:
        return false
    if "and 3 staged files" not in dialog.dialog_text and plan.get("staged_fixture", false):
        return false
    if plan.has("late_export_shard"):
        var python := OS.get_environment("GODOT_KOTLIN_LINKED_PULL_PYTHON")
        var writer := "import os, sys; os.replace(sys.argv[1], sys.argv[2])"
        if OS.execute(python, ["-I", "-S", "-c", writer, plan.late_export_shard, plan.live_export_shard]) != 0:
            return false
        dialog.get_ok_button().pressed.emit()
        print("VCS_MIXED_EXPORT_LATE_SHARD ", _panel())
        return "mixed submodule snapshot changed after confirmation opened" in _panel()
    if plan.case == "receipt-before-mixed-export-staged-late":
        var index_path: String = plan.late_index_path
        var original_index := FileAccess.get_file_as_bytes(index_path)
        if not _replace(index_path, Marshalls.base64_to_raw(plan.late_index)):
            return false
        dialog.get_ok_button().pressed.emit()
        return _replace(index_path, original_index) and "mixed submodule snapshot changed after confirmation opened" in _panel()
    if plan.case == "receipt-before-mixed-export-late-absence":
        var deleted := "res://" + paths[0] + "/fresh/new.txt"
        var data := FileAccess.get_file_as_bytes(deleted)
        if DirAccess.remove_absolute(ProjectSettings.globalize_path(deleted)) != OK:
            return false
        dialog.get_ok_button().pressed.emit()
        return _replace(deleted, data) and "mixed submodule snapshot changed after confirmation opened" in _panel()
    if plan.case == "receipt-before-mixed-export-cancel":
        dialog.get_cancel_button().pressed.emit()
        await get_tree().process_frame
        return not dialog.visible
    if plan.get("structural_parent_replaced", false):
        var source := ProjectSettings.globalize_path("res://" + paths[0] + "/reshape")
        var parked: String = plan.parked_directory
        if DirAccess.rename_absolute(source, parked) != OK or DirAccess.make_dir_absolute(source) != OK:
            return false
        var moved := true
        for entry in ["deep", "second.bin"]:
            moved = (DirAccess.rename_absolute(parked.path_join(entry), source.path_join(entry)) == OK) and moved
        if moved:
            dialog.get_ok_button().pressed.emit()
        var refused := moved and "mixed submodule snapshot changed after confirmation opened" in _panel()
        var restored := true
        for entry in ["deep", "second.bin"]:
            restored = (DirAccess.rename_absolute(source.path_join(entry), parked.path_join(entry)) == OK) and restored
        var removed := DirAccess.remove_absolute(source) == OK
        return (DirAccess.rename_absolute(parked, source) == OK) and restored and removed and refused
    if plan.get("structural_late", false):
        var source := ProjectSettings.globalize_path("res://" + paths[0] + "/reshape")
        var parked: String = plan.parked_directory
        if DirAccess.rename_absolute(source, parked) != OK:
            return false
        var data := Marshalls.base64_to_raw(plan.structural_blob)
        var replaced := _replace(source, data)
        if replaced:
            dialog.get_ok_button().pressed.emit()
        var refused := replaced and FileAccess.get_file_as_bytes(source) == data \
            and "mixed submodule snapshot changed after confirmation opened" in _panel()
        var removed := DirAccess.remove_absolute(source) == OK
        var restored := DirAccess.rename_absolute(parked, source) == OK
        return refused and removed and restored
    if plan.case == "receipt-before-mixed-export-late":
        var path := "res://" + paths[0] + "/"
        var asset := FileAccess.get_file_as_bytes(path + "asset.txt")
        var variant := FileAccess.get_file_as_bytes(path + "variant.txt")
        if not _replace(path + "asset.txt", Marshalls.base64_to_raw(plan.late_asset)) \
            or not _replace(path + "variant.txt", Marshalls.base64_to_raw(plan.late_variant)):
            return false
        dialog.get_ok_button().pressed.emit()
        return _replace(path + "asset.txt", asset) and _replace(path + "variant.txt", variant) \
            and "mixed submodule snapshot changed after confirmation opened" in _panel()
    dialog.get_ok_button().pressed.emit()
    if plan.case in ["receipt-before-mixed-export-existing", "receipt-before-mixed-export-inside"]:
        return _panel().begins_with("Mixed submodule export refused.")
    return _panel().begins_with("Mixed submodule export complete.\n") and plan.export_path in _panel()


func _refuse_replaced_witness_parent(submodule_path: String, parent_path: String, path: String,
        dialog: ConfirmationDialog, refusal: String, file_present: bool = false) -> bool:
    var parent := ProjectSettings.globalize_path("res://" + submodule_path + "/" + parent_path)
    var parked := parent + "-fixture-parked"
    var python := OS.get_environment("GODOT_KOTLIN_LINKED_PULL_PYTHON")
    var replace_parent := "import os, sys; src, dst = sys.argv[1:]; os.rename(src, dst); os.mkdir(src); [os.rename(dst + '/' + name, src + '/' + name) for name in os.listdir(dst)]"
    var restore_parent := "import os, sys; src, dst = sys.argv[1:]; [os.rename(src + '/' + name, dst + '/' + name) for name in os.listdir(src)]; os.rmdir(src); os.rename(dst, src)"
    if OS.execute(python, ["-I", "-S", "-c", replace_parent, parent, parked]) != 0:
        return false
    dialog.get_ok_button().pressed.emit()
    var refused := (FileAccess.file_exists(path) == file_present and not DirAccess.dir_exists_absolute(ProjectSettings.globalize_path(path))
        and _panel().begins_with(refusal)
        and "changed after confirmation opened" in _panel())
    return OS.execute(python, ["-I", "-S", "-c", restore_parent, parent, parked]) == 0 and refused


func _recover_missing_target(plan: Dictionary, paths: PackedStringArray) -> bool:
    var side := "Original" if plan.get("restore_original_file", false) else "Target"
    if not _menu("Recover Missing Submodule " + side + " File", true):
        return false
    var dialog := EditorInterface.get_base_control().find_child("KotlinGitSubmodulePlanStep", true, false) as ConfirmationDialog
    var refusal := "Git refused to recover the missing %s file." % side.to_lower()
    if plan.get("recovery_refused_at_preview", false):
        return dialog == null and _panel().begins_with(refusal)
    var missing: String = plan.missing_file
    if dialog == null or not dialog.visible or dialog.get_ok_button().text != "Create Missing File" \
        or plan.record_name not in dialog.dialog_text or "Missing file: " + missing not in dialog.dialog_text:
        print("VCS_MISSING_FILE_PREVIEW ", _panel())
        return false
    if plan.get("expect_grouped_missing_count", false):
        var remaining := int(plan.recover_more_missing)
        if "Missing files remaining after this confirmation: %d." % remaining not in dialog.dialog_text:
            return false
    if plan.get("expect_leaf_mixed_staging", false) and "Verified mixed staging stays unchanged." not in dialog.dialog_text:
        return false
    if plan.has("pending_structural") and String(plan.pending_structural) not in dialog.dialog_text:
        return false
    if plan.has("follow_up_recovery") and String(plan.follow_up_recovery) not in dialog.dialog_text:
        return false
    if plan.get("require_no_structural_follow_up", false) and "verified file/directory replacement" in dialog.dialog_text.to_lower():
        return false
    var path := "res://" + paths[0] + "/" + missing
    if plan.has("late_recovery_directory"):
        var other := "res://" + paths[0] + "/" + str(plan.late_recovery_directory)
        var absolute := ProjectSettings.globalize_path(other)
        var original := "late user's directory data".to_utf8_buffer()
        if DirAccess.make_dir_absolute(absolute) != OK or not _replace(other + "/kept.txt", original):
            return false
        dialog.get_ok_button().pressed.emit()
        var kept := _panel().begins_with(refusal) and not FileAccess.file_exists(path) \
            and FileAccess.get_file_as_bytes(other + "/kept.txt") == original
        return DirAccess.remove_absolute(absolute + "/kept.txt") == OK and DirAccess.remove_absolute(absolute) == OK and kept
    if plan.has("late_trusted_parent"):
        return _refuse_replaced_witness_parent(paths[0], plan.late_trusted_parent, path, dialog, refusal)
    if plan.has("late_opposite_file"):
        var other := ProjectSettings.globalize_path("res://" + paths[0] + "/" + String(plan.late_opposite_file))
        var user_content := "user edit after structural preview".to_utf8_buffer()
        var python := OS.get_environment("GODOT_KOTLIN_LINKED_PULL_PYTHON")
        var writer := "from pathlib import Path; import sys; Path(sys.argv[1]).write_bytes(b'user edit after structural preview')"
        if OS.execute(python, ["-I", "-S", "-c", writer, other]) != 0:
            return false
        dialog.get_ok_button().pressed.emit()
        return not FileAccess.file_exists(path) and FileAccess.get_file_as_bytes(other) == user_content \
            and _panel().begins_with(refusal)
    if plan.has("late_recovery_index"):
        var replacement := FileAccess.get_file_as_bytes(plan.late_recovery_index)
        var python := OS.get_environment("GODOT_KOTLIN_LINKED_PULL_PYTHON")
        var writer := "import os, sys; os.replace(sys.argv[1], sys.argv[2])"
        if replacement.is_empty() or OS.execute(python, ["-I", "-S", "-c", writer, plan.late_recovery_index, plan.live_recovery_index]) != 0:
            return false
        dialog.get_ok_button().pressed.emit()
        return not FileAccess.file_exists(path) and FileAccess.get_file_as_bytes(plan.live_recovery_index) == replacement \
            and _panel().begins_with(refusal) and "changed after confirmation opened" in _panel()
    if plan.case.ends_with("-parent-replaced"):
        var original := ProjectSettings.globalize_path(path.get_base_dir())
        var parked := original + "-fixture-parked"
        if DirAccess.rename_absolute(original, parked) != OK or DirAccess.make_dir_absolute(original) != OK:
            return false
        dialog.get_ok_button().pressed.emit()
        var refused := not FileAccess.file_exists(path) and not FileAccess.file_exists(parked + "/" + missing.get_file()) \
            and _panel().begins_with(refusal) and "changed after confirmation opened" in _panel()
        var removed := DirAccess.remove_absolute(original) == OK
        var restored := DirAccess.rename_absolute(parked, original) == OK
        return refused and removed and restored
    if plan.case.ends_with("-late"):
        var user_path := path
        if plan.has("late_partial_file"):
            user_path = "res://" + paths[0] + "/" + str(plan.late_partial_file)
        var user_bytes := "late user file".to_utf8_buffer()
        if not _replace(user_path, user_bytes):
            return false
        dialog.get_ok_button().pressed.emit()
        var preserved := (FileAccess.get_file_as_bytes(user_path) == user_bytes
            and (user_path == path or not FileAccess.file_exists(path)))
        var removed := DirAccess.remove_absolute(ProjectSettings.globalize_path(user_path)) == OK
        return preserved and removed and _panel().begins_with(refusal)
    dialog.get_ok_button().pressed.emit()
    if plan.case.ends_with("-locked"):
        return _panel().begins_with(refusal)
    if plan.case.begins_with("receipt-before-absent-structural-"):
        print("VCS_ABSENT_STRUCTURAL_PANEL ", _panel())
    var follow_up: int = 1 if "One verified file still needs exchanging." in _panel() else 0
    for count in range(2, 97):
        if ("\n%d verified files still need exchanging." % count) in _panel():
            follow_up = count
            break
    var missing_more: int = 1 if "One verified missing file remains." in _panel() else 0
    for count in range(2, 64):
        if ("\n%d verified missing files remain." % count) in _panel():
            missing_more = count
            break
    return _panel().begins_with("Recovered the missing %s file in %s/%s" % [side.to_lower(), paths[0], missing]) \
        and follow_up == int(plan.get("recover_then_exchange", 0)) and missing_more == int(plan.get("recover_more_missing", 0)) \
        and (not plan.has("pending_structural") or String(plan.pending_structural) in _panel()) \
        and (not plan.has("follow_up_recovery") or String(plan.follow_up_recovery) in _panel()) \
        and (not plan.get("require_no_structural_follow_up", false) or "verified file/directory replacement" not in _panel().to_lower())


func _recover_missing_directory(plan: Dictionary, paths: PackedStringArray) -> bool:
    var side := "Original" if plan.get("restore_original_directory", false) else "Target"
    if plan.get("refuse_file_below_missing_parent", false):
        if not _menu("Recover Missing Submodule " + side + " File", true):
            return false
        if "use the directory recovery action for a missing structural directory" not in _panel():
            return false
    if not _menu("Recover Missing Submodule " + side + " Directory", true):
        return false
    var refusal := "Git refused to recover the missing %s directory." % side.to_lower()
    var dialog := EditorInterface.get_base_control().find_child("KotlinGitSubmodulePlanStep", true, false) as ConfirmationDialog
    if plan.get("recovery_refused_at_preview", false):
        var detail := String(plan.get("expected_recovery_refusal", ""))
        var panel := _panel()
        var refused := dialog == null and panel.begins_with(refusal) and (detail.is_empty() or detail in panel)
        if not refused:
            print("VCS_MISSING_DIRECTORY_REFUSAL dialog_present=", dialog != null,
                " expected=", detail, " observed=", panel)
        return refused
    var chosen: String = plan.missing_directory
    var expected := "Missing directory: %s (%d files)" % [chosen, plan.expected_file_count]
    if dialog == null or not dialog.visible or dialog.get_ok_button().text != "Create Missing Directory" \
        or plan.record_name not in dialog.dialog_text or expected not in dialog.dialog_text:
        print("VCS_MISSING_DIRECTORY_PREVIEW ", _panel())
        return false
    if plan.get("mixed_staging", false) and "Verified mixed staging stays unchanged." not in dialog.dialog_text:
        return false
    if plan.has("late_recovery_index"):
        var replacement := FileAccess.get_file_as_bytes(plan.late_recovery_index)
        var python := OS.get_environment("GODOT_KOTLIN_LINKED_PULL_PYTHON")
        var writer := "import os, sys; os.replace(sys.argv[1], sys.argv[2])"
        if replacement.is_empty() or OS.execute(python, ["-I", "-S", "-c", writer, plan.late_recovery_index, plan.live_recovery_index]) != 0:
            return false
        dialog.get_ok_button().pressed.emit()
        return not DirAccess.dir_exists_absolute(ProjectSettings.globalize_path("res://" + paths[0] + "/" + chosen)) \
            and FileAccess.get_file_as_bytes(plan.live_recovery_index) == replacement \
            and _panel().begins_with(refusal) and "changed after confirmation opened" in _panel()
    if plan.has("follow_up_recovery") and String(plan.follow_up_recovery) not in dialog.dialog_text:
        return false
    if plan.has("pending_structural") and String(plan.pending_structural) not in dialog.dialog_text:
        return false
    if plan.get("require_no_structural_follow_up", false) and "verified file/directory replacement" in dialog.dialog_text.to_lower():
        return false
    if plan.has("late_trusted_parent"):
        var path := "res://" + paths[0] + "/" + chosen
        return _refuse_replaced_witness_parent(paths[0], plan.late_trusted_parent, path, dialog, refusal)
    if plan.has("late_partial_file"):
        var late_path := "res://" + paths[0] + "/" + str(plan.late_partial_file)
        var selected := ProjectSettings.globalize_path("res://" + paths[0] + "/" + chosen)
        var content := "late user's partial file".to_utf8_buffer()
        if not _replace(late_path, content):
            return false
        dialog.get_ok_button().pressed.emit()
        var refused := _panel().begins_with(refusal) and not DirAccess.dir_exists_absolute(selected) \
            and FileAccess.get_file_as_bytes(late_path) == content
        return DirAccess.remove_absolute(ProjectSettings.globalize_path(late_path)) == OK and refused
    if plan.has("late_recovery_directory"):
        var other := ProjectSettings.globalize_path("res://" + paths[0] + "/" + str(plan.late_recovery_directory))
        var selected := ProjectSettings.globalize_path("res://" + paths[0] + "/" + chosen)
        if DirAccess.make_dir_absolute(other) != OK:
            return false
        dialog.get_ok_button().pressed.emit()
        var refused := _panel().begins_with(refusal) and not DirAccess.dir_exists_absolute(selected) \
            and DirAccess.dir_exists_absolute(other) and DirAccess.get_files_at(other).is_empty() \
            and DirAccess.get_directories_at(other).is_empty()
        var removed := DirAccess.remove_absolute(other) == OK
        return refused and removed
    if plan.get("late_ancestor_identity", false):
        var selected := ProjectSettings.globalize_path("res://" + paths[0] + "/" + chosen)
        var enclosing := selected.get_base_dir()
        var parked := enclosing + "-fixture-parked"
        if DirAccess.rename_absolute(enclosing, parked) != OK or DirAccess.make_dir_absolute(enclosing) != OK:
            return false
        var witness: String = plan.get("late_ancestor_witness", "")
        if not witness.is_empty() and DirAccess.rename_absolute(parked.path_join(witness), enclosing.path_join(witness)) != OK:
            return false
        dialog.get_ok_button().pressed.emit()
        var refused := (_panel().begins_with(refusal) and "changed after confirmation opened" in _panel()
            and not DirAccess.dir_exists_absolute(selected) and not DirAccess.dir_exists_absolute(parked + "/" + chosen.get_file()))
        if not witness.is_empty():
            print("VCS_LATE_WITNESSED_ANCESTOR ", _panel())
            if DirAccess.rename_absolute(enclosing.path_join(witness), parked.path_join(witness)) != OK:
                return false
        return DirAccess.remove_absolute(enclosing) == OK and DirAccess.rename_absolute(parked, enclosing) == OK and refused
    if plan.case.ends_with("-late"):
        var path := "res://" + paths[0] + "/" + chosen
        var absolute := ProjectSettings.globalize_path(path)
        var content := "late user's directory contents".to_utf8_buffer()
        if DirAccess.make_dir_absolute(absolute) != OK or not _replace(path + "/user.txt", content):
            return false
        dialog.get_ok_button().pressed.emit()
        var preserved := DirAccess.get_files_at(absolute) == PackedStringArray(["user.txt"]) \
            and DirAccess.get_directories_at(absolute).is_empty() \
            and FileAccess.get_file_as_bytes(path + "/user.txt") == content and _panel().begins_with(refusal)
        var file_removed := DirAccess.remove_absolute(absolute + "/user.txt") == OK
        var directory_removed := DirAccess.remove_absolute(absolute) == OK
        return preserved and file_removed and directory_removed
    dialog.get_ok_button().pressed.emit()
    if plan.case.ends_with("-locked"):
        return _panel().begins_with(refusal)
    if plan.case.begins_with("receipt-before-absent-structural-"):
        print("VCS_ABSENT_STRUCTURAL_PANEL ", _panel())
    var follow_up: int = 1 if "One verified file still needs exchanging." in _panel() else 0
    for count in range(2, 97):
        if ("\n%d verified files still need exchanging." % count) in _panel():
            follow_up = count
            break
    return _panel().begins_with("Recovered the missing %s directory in %s/%s" % [side.to_lower(), paths[0], chosen]) \
        and follow_up == int(plan.get("recover_then_exchange", 0)) \
        and (not plan.has("follow_up_recovery") or String(plan.follow_up_recovery) in _panel()) \
        and (not plan.has("pending_structural") or String(plan.pending_structural) in _panel()) \
        and (not plan.get("require_no_structural_follow_up", false) or "verified file/directory replacement" not in _panel().to_lower())


func _complete_mixed_file(plan: Dictionary, paths: PackedStringArray) -> bool:
    var reversing: bool = plan.get("reverse_mixed_file", false)
    var menu := "Restore Interrupted Submodule Original File" if reversing else "Complete Interrupted Submodule Target File"
    if not _menu(menu, true):
        return false
    var dialog := EditorInterface.get_base_control().find_child("KotlinGitSubmodulePlanStep", true, false) as ConfirmationDialog
    var refusal := "Git refused to restore the interrupted original file." if reversing else "Git refused to complete the interrupted target file."
    var label := "Restore Original File" if reversing else "Complete Target File"
    if plan.get("recovery_refused_at_preview", false):
        return dialog == null and _panel().begins_with(refusal)
    var selected: String = plan.get("mixed_next_file", "asset.txt")
    var structural: bool = plan.get("structural_recovery", false)
    var prefix := "File to retain and remove from the working tree: " if plan.get("retire_file", false) else "File to exchange: "
    if structural:
        label = "Restore Original Layout" if reversing else "Complete Target Layout"
        prefix = "Path to exchange: "
    if dialog == null or not dialog.visible or dialog.get_ok_button().text != label \
        or plan.record_name not in dialog.dialog_text or (prefix + selected) not in dialog.dialog_text:
        print("VCS_STRUCTURAL_COMPLETION_PREVIEW ", _panel())
        return false
    var expected_remaining := int(plan.get("mixed_remaining", int(plan.get("mixed_more", false))))
    var more_text := "Verified file/directory replacements remaining after this confirmation: %d." if structural else "Verified files remaining after this confirmation: %d."
    if expected_remaining > 0 and more_text % expected_remaining not in dialog.dialog_text:
        return false
    if ("Verified mixed staging stays unchanged." in dialog.dialog_text) != bool(plan.get("mixed_stage_preserved", false)):
        return false
    if ("Verified split staging stays unchanged." in dialog.dialog_text) != bool(plan.get("split_stage_preserved", false)):
        return false
    if plan.has("late_exchange_parent"):
        return _refuse_replaced_witness_parent(paths[0], plan.late_exchange_parent,
            "res://" + paths[0] + "/" + selected, dialog, refusal, true)
    if plan.has("late_stage_file"):
        var python := OS.get_environment("GODOT_KOTLIN_LINKED_PULL_PYTHON")
        var writer := "import os, sys; os.replace(sys.argv[1], sys.argv[2])"
        if OS.execute(python, ["-I", "-S", "-c", writer, plan.late_stage_file, plan.live_stage_file]) != 0:
            return false
        dialog.get_ok_button().pressed.emit()
        return _panel().begins_with(refusal) and "changed after confirmation opened" in _panel()
    if structural and plan.case.ends_with("-late-preview"):
        var path := ProjectSettings.globalize_path("res://" + paths[0] + "/" + String(plan.structure_late_path))
        var python := OS.get_environment("GODOT_KOTLIN_LINKED_PULL_PYTHON")
        var writer := "import sys; f = open(sys.argv[1], 'wb'); f.write(b'late structural preview edit'); f.close()"
        if OS.execute(python, ["-I", "-S", "-c", writer, path]) != 0:
            return false
        dialog.get_ok_button().pressed.emit()
        return FileAccess.get_file_as_bytes(path) == "late structural preview edit".to_utf8_buffer() and _panel().begins_with(refusal)
    if structural and plan.case.ends_with("-late-parent"):
        var path := ProjectSettings.globalize_path("res://" + paths[0] + "/" + selected)
        var python := OS.get_environment("GODOT_KOTLIN_LINKED_PULL_PYTHON")
        var writer := "import os, sys; src, dst = sys.argv[1:]; os.rename(src, dst); os.mkdir(src); [os.rename(dst + '/' + entry, src + '/' + entry) for entry in os.listdir(dst)]"
        if OS.execute(python, ["-I", "-S", "-c", writer, path, plan.structure_parked_root]) != 0:
            return false
        dialog.get_ok_button().pressed.emit()
        return _panel().begins_with(refusal) and "changed after confirmation opened" in _panel()
    if plan.case.ends_with("-late-preview"):
        var path := "res://" + paths[0] + "/" + selected
        var saved := FileAccess.get_file_as_bytes(path)
        var change := "late preview edit".to_utf8_buffer()
        if plan.get("retire_file", false):
            var python := OS.get_environment("GODOT_KOTLIN_LINKED_PULL_PYTHON")
            var writer := "import sys; f = open(sys.argv[1], 'wb'); f.write(b'late preview edit'); f.close()"
            if OS.execute(python, ["-I", "-S", "-c", writer, ProjectSettings.globalize_path(path)]) != 0:
                return false
            dialog.get_ok_button().pressed.emit()
            return FileAccess.get_file_as_bytes(path) == change and _panel().begins_with(refusal)
        if not _replace(path, change):
            return false
        dialog.get_ok_button().pressed.emit()
        return FileAccess.get_file_as_bytes(path) == change and _replace(path, saved) and _panel().begins_with(refusal)
    dialog.get_ok_button().pressed.emit()
    if plan.case.ends_with("-swap-boundary"):
        return _panel().begins_with(refusal) and "See retained structural recovery slots at " in _panel()
    if plan.case.ends_with("-race"):
        return _panel().begins_with(refusal) and "the later file was restored" in _panel()
    if plan.case.ends_with("-locked"):
        return _panel().begins_with(refusal)
    var success := "Restored the interrupted original file in " if reversing else "Completed the interrupted target file in "
    var retained := "Retained target:" if reversing else "Retained original:"
    var remaining := "1 verified file remains." if expected_remaining == 1 else "%d verified files remain." % expected_remaining
    if structural:
        remaining = "%d verified file/directory replacements remain." % expected_remaining
        success = "Restored the recorded original layout in " if reversing else "Completed the recorded target layout in "
    return _panel().begins_with(success + paths[0] + "/" + selected) and retained in _panel() \
        and (remaining in _panel() if expected_remaining > 0 else "Run this action again to review it." not in _panel()) \
        and (not plan.get("split_stage_preserved", false) or "Verified split staging stayed unchanged." in _panel()) \
        and (not plan.get("structure_then_regular", false) or "review the next verified ordinary file" in _panel())


func _export_retained_exchange(plan: Dictionary) -> bool:
    var exact: bool = plan.get("exact_receipt", false)
    if exact:
        if not _menu("Find Retained Submodule File by Receipt", true):
            return false
        var request := EditorInterface.get_base_control().find_child("KotlinGitSubmoduleRetainedReceipt", true, false) as ConfirmationDialog
        if request == null or request.get_ok_button().text != "Find Retained Files":
            return false
        var input := request.find_child("RetainedExchangeReceiptId", true, false) as LineEdit
        if input == null:
            return false
        input.text = plan.selected_receipt
        request.get_ok_button().pressed.emit()
        await get_tree().process_frame
    elif not _menu("Export Retained Submodule Exchange File", true):
        return false
    var dialog := EditorInterface.get_base_control().find_child("KotlinGitSubmoduleRetainedExchange", true, false) as ConfirmationDialog
    if exact and plan.case.ends_with("-bad-id"):
        return dialog == null and "Enter the complete 64-character recovery receipt ID." in _panel()
    if exact and plan.case.ends_with("-unknown-id"):
        return dialog == null and _panel().begins_with("Retained submodule export refused.")
    if plan.case.ends_with("-mixed-file-race") or (not exact and plan.case.ends_with("-independent")):
        return dialog == null and _panel() == "The verified recovery history has no displaced file to export."
    if exact and plan.case.ends_with("-other"):
        return dialog == null and _panel() == "The selected recovery receipt has no displaced file to export."
    if plan.get("retained_structural_prepared", false):
        return dialog == null and _panel() == "The verified recovery history has no displaced file to export."
    if plan.case.ends_with("-ancestor"):
        var refusal := "Retained submodule export refused." if exact else "Git could not read a verified submodule recovery record."
        return dialog == null and _panel().begins_with(refusal)
    if plan.get("retained_structural_refusal", false) or plan.case.ends_with("-foreign") or plan.case.ends_with("-tampered"):
        return dialog == null and _panel().begins_with("Retained submodule export refused.")
    if dialog == null or not dialog.visible:
        return false
    var choices := dialog.find_child("RetainedExchangeArchive", true, false) as OptionButton
    var destination := dialog.find_child("RetainedExchangeOutput", true, false) as LineEdit
    if choices == null or choices.item_count != int(plan.get("expected_archive_count", 1)) or destination == null:
        return false
    var selected_index := -1
    for index in choices.item_count:
        if choices.get_item_metadata(index).get("archive") == plan.archive:
            if selected_index != -1:
                return false
            selected_index = index
    if selected_index == -1:
        return false
    choices.select(selected_index)
    choices.item_selected.emit(selected_index)
    var directory: bool = plan.get("retained_directory", false)
    if dialog.get_ok_button().text != ("Export ZIP Copy" if directory else "Export File Copy"):
        return false
    var selected: Dictionary = choices.get_item_metadata(selected_index)
    if selected.get("archive") != plan.archive or selected.get("side") != plan.retained_side \
        or selected.get("receipt") != plan.source_checkpoint or selected.get("submodule") != plan.paths[0] \
        or selected.get("path") != plan.get("retained_relative_path", "asset.txt") \
        or selected.get("directory", false) != directory or selected.get("edited", false) != plan.get("retained_edited", true):
        return false
    destination.text = plan.output
    if plan.case.ends_with("-forged"):
        selected["receipt"] = "e".repeat(64)
        choices.set_item_metadata(selected_index, selected)
    if plan.case.ends_with("-stale"):
        var python := OS.get_environment("GODOT_KOTLIN_LINKED_PULL_PYTHON")
        var script := "import sys; f = open(sys.argv[1], 'r+b'); f.write(b'late archived save'); f.truncate(); f.close()"
        if OS.execute(python, ["-I", "-S", "-c", script, plan.retained_path]) != 0:
            return false
    dialog.get_ok_button().pressed.emit()
    if plan.case.ends_with("-stale"):
        var stale := "retained bytes changed after confirmation opened" in _panel()
        if not stale:
            print("VCS_RETAINED_STALE_FAILURE panel=", _panel())
        return stale
    if plan.case.ends_with("-forged"):
        return "outside the verified recovery chain" in _panel()
    if plan.case.ends_with("-existing") or plan.case.ends_with("-inside"):
        return _panel().begins_with("Retained submodule export refused.")
    var kind := "directory" if directory else "file"
    var suffix := ".zip" if directory else ".bin"
    var exported: bool = _panel().begins_with("Retained submodule %s exported." % kind) and plan.archive + suffix in _panel()
    if exported and plan.get("retained_structural", false):
        print("VCS_RETAINED_STRUCTURAL ", _panel().replace("\n", " "))
    return exported


func _recover_missing_shared_index(plan: Dictionary, paths: PackedStringArray) -> bool:
    if plan.has("backup_shard"):
        if not _menu(RESTORE_SHARED_INDEX_BACKUP, true):
            print("VCS_SHARED_INDEX_BACKUP_TOOLS missing registered backup menu")
            return false
        var backup_dialog := EditorInterface.get_base_control().find_child("KotlinGitSubmoduleSharedIndexBackup", true, false) as ConfirmationDialog
        if backup_dialog == null or not backup_dialog.visible or backup_dialog.get_ok_button().text != "Verify Backup":
            return false
        var path := backup_dialog.find_child("SharedIndexBackupPath", true, false) as LineEdit
        if path == null:
            return false
        path.text = plan.backup_shard
        backup_dialog.get_ok_button().pressed.emit()
    elif not _menu(RECOVER_SHARED_INDEX, true):
        return false
    var dialog := EditorInterface.get_base_control().find_child("KotlinGitSubmodulePlanStep", true, false) as ConfirmationDialog
    var refusal := "Git refused to recover the missing shared index."
    if plan.has("shard_preview_refusal"):
        return dialog == null and _panel().begins_with(refusal) and String(plan.shard_preview_refusal) in _panel()
    if dialog == null or not dialog.visible or dialog.get_ok_button().text != "Restore Shared Index" \
            or plan.record_name not in dialog.dialog_text or paths[0] not in dialog.dialog_text \
            or ("Shared index: " + String(plan.shard_name)) not in dialog.dialog_text \
            or ("SHA-256: " + String(plan.shard_digest)) not in dialog.dialog_text \
            or ("Verified stage-zero entries: %d" % int(plan.shard_entries)) not in dialog.dialog_text \
            or (plan.has("backup_shard") and ("Backup: " + String(plan.backup_shard)) not in dialog.dialog_text) \
            or FileAccess.file_exists(plan.shard_path):
        print("VCS_SHARED_INDEX_PREVIEW ", _panel())
        return false
    if plan.get("cancel_shard", false):
        dialog.get_cancel_button().pressed.emit()
        await get_tree().process_frame
        return not dialog.visible and not FileAccess.file_exists(plan.shard_path)
    if plan.has("late_shard_source"):
        var python := OS.get_environment("GODOT_KOTLIN_LINKED_PULL_PYTHON")
        var writer := "import os, sys; os.replace(sys.argv[1], sys.argv[2])"
        if OS.execute(python, ["-I", "-S", "-c", writer, plan.late_shard_source, plan.late_shard_destination]) != 0:
            return false
        dialog.get_ok_button().pressed.emit()
        return _panel().begins_with(refusal) and String(plan.late_shard_refusal) in _panel()
    dialog.get_ok_button().pressed.emit()
    return _panel().begins_with("Recovered the missing submodule shared index: " + paths[0]) \
        and String(plan.shard_name) in _panel() and String(plan.shard_digest) in _panel() \
        and String(plan.record_name) in _panel() and FileAccess.file_exists(plan.shard_path)


func _apply_reviewed_group(plan: Dictionary, paths: PackedStringArray) -> bool:
    var resumed: bool = plan.get("forward_resume", false)
    if not resumed and not _inspect(paths):
        return false
    if not _menu(GROUP_CONTINUE_ALL if resumed else GROUP_APPLY_ALL, true):
        print("VCS_GROUP_FORWARD_MENU missing verified group action")
        return false
    var dialog := EditorInterface.get_base_control().find_child("KotlinGitSubmodulePlanStep", true, false) as ConfirmationDialog
    if plan.get("forward_done", false):
        return dialog == null and "Every recorded submodule already matches its target" in _panel()
    if plan.has("forward_preview_refusal"):
        return dialog == null and String(plan.forward_preview_refusal) in _panel()
    var sequence := dialog.find_child("KotlinGitSubmoduleStepPaths", true, false) as TextEdit if dialog != null else null
    if dialog == null or not dialog.visible or dialog.get_ok_button().text != "Apply Verified Group" \
            or sequence == null or not sequence.visible or sequence.editable \
            or ("%s → %s" % [plan.current, plan.target]) not in sequence.text:
        print("VCS_GROUP_FORWARD_PREVIEW panel=", _panel())
        return false
    var previous := -1
    for index in plan.forward_steps:
        var position := sequence.text.find(paths[int(index)] + "\n")
        if position <= previous:
            return false
        previous = position
    if plan.has("forward_record") and String(plan.forward_record) not in dialog.dialog_text:
        return false
    if plan.get("forward_cancel", false):
        dialog.get_cancel_button().pressed.emit()
        await get_tree().process_frame
        return not dialog.visible
    if plan.has("forward_late_edit") and not _replace("res://" + paths[1] + "/asset.txt", String(plan.forward_late_edit).to_utf8_buffer()):
        return false
    if plan.get("forward_late_tip", false):
        var adapter := ClassDB.instantiate(&"KotlinGitStatus") as KotlinGitStatus
        var observed := adapter.inspect_local_submodule_update_plan(paths)
        adapter.free()
        var raced := RECEIPT_TOOL.submodule_step_receipt(observed)
        if String(raced.get("record", "")).length() != 64:
            return false
    dialog.get_ok_button().pressed.emit()
    return String(plan.forward_expected_message) in _panel()


func _restore_reviewed_group(plan: Dictionary, paths: PackedStringArray) -> bool:
    if not _menu(GROUP_UNDO_ALL, true):
        print("VCS_GROUP_BATCH_MENU missing verified group action")
        return false
    var dialog := EditorInterface.get_base_control().find_child("KotlinGitSubmodulePlanStep", true, false) as ConfirmationDialog
    if plan.has("batch_preview_refusal"):
        return dialog == null and String(plan.batch_preview_refusal) in _panel()
    var sequence := dialog.find_child("KotlinGitSubmoduleStepPaths", true, false) as TextEdit if dialog != null else null
    if dialog == null or not dialog.visible or dialog.get_ok_button().text != "Restore Verified Group" \
            or sequence == null or not sequence.visible or sequence.editable \
            or ("%s → %s" % [plan.target, plan.current]) not in sequence.text:
        print("VCS_GROUP_BATCH_PREVIEW panel=", _panel())
        return false
    var observed := -1
    for row: Array in plan.batch_expected:
        var position := sequence.text.find(paths[int(row[0])] + "\n")
        if position <= observed or String(row[1]) not in sequence.text:
            return false
        observed = position
    if plan.get("batch_cancel", false):
        dialog.get_cancel_button().pressed.emit()
        await get_tree().process_frame
        return not dialog.visible
    if plan.has("batch_late_edit") and not _replace("res://" + paths[0] + "/asset.txt", String(plan.batch_late_edit).to_utf8_buffer()):
        return false
    dialog.get_ok_button().pressed.emit()
    return String(plan.batch_expected_message) in _panel()


func _finish_whole_checkout(plan: Dictionary, paths: PackedStringArray) -> bool:
    var restoring: bool = plan.receipt_phase == "restore-whole-checkout"
    if not _menu(RESTORE_WHOLE if restoring else FINISH_WHOLE, true):
        print("VCS_WHOLE_MENU missing registered ", "restore" if restoring else "finish", " complete-step menu")
        return false
    var dialog := EditorInterface.get_base_control().find_child("KotlinGitSubmodulePlanStep", true, false) as ConfirmationDialog
    var refusal := "Git refused to %s the complete interrupted submodule step." % ("restore" if restoring else "finish")
    if plan.has("whole_preview_refusal"):
        return dialog == null and _panel().begins_with(refusal) and String(plan.whole_preview_refusal) in _panel()
    var prompt := "Only detached HEAD will advance." if plan.get("whole_staged", false) else "finish staging, then advance detached HEAD"
    var commit_pair := "%s → %s" % [plan.current, plan.target]
    if restoring:
        commit_pair = "%s → %s" % [plan.target, plan.current]
        if plan.get("whole_index_only", false):
            prompt = "Only the exact original index will be restored."
        elif plan.get("whole_staged", false):
            prompt = "Only detached HEAD will move back."
        else:
            prompt = "restore the exact original index, then move detached HEAD back."
    if dialog == null or not dialog.visible or dialog.get_ok_button().text != ("Restore Original Checkout" if restoring else "Finish Checkout") \
            or plan.record_name not in dialog.dialog_text or paths[0] not in dialog.dialog_text \
            or commit_pair not in dialog.dialog_text or prompt not in dialog.dialog_text \
            or String(plan.whole_archive) not in dialog.dialog_text:
        print("VCS_FINISH_WHOLE_PREVIEW ", _panel())
        return false
    if plan.get("whole_cancel", false):
        dialog.get_cancel_button().pressed.emit()
        await get_tree().process_frame
        return not dialog.visible and FileAccess.file_exists(plan.whole_archive) == restoring
    if plan.has("whole_late_edit") and not _replace("res://" + paths[0] + "/asset.txt", String(plan.whole_late_edit).to_utf8_buffer()):
        return false
    if plan.has("whole_archive_replacement"):
        var python := OS.get_environment("GODOT_KOTLIN_LINKED_PULL_PYTHON")
        if OS.execute(python, ["-I", "-S", "-c", "import os, sys; os.replace(sys.argv[1], sys.argv[2])",
                plan.whole_archive_replacement, plan.whole_archive]) != 0:
            return false
    dialog.get_ok_button().pressed.emit()
    if plan.has("whole_apply_refusal"):
        return _panel().begins_with(refusal) and String(plan.whole_apply_refusal) in _panel()
    return _panel().begins_with(("Restored" if restoring else "Finished") + " the interrupted submodule index and detached HEAD: " + paths[0]) \
        and String(plan.record_name) in _panel() and String(plan.whole_archive) in _panel()


func _step_receipt(plan: Dictionary, paths: PackedStringArray) -> void:
    var ok := true
    var displayed := ""
    if plan.receipt_phase == "record-after-exchange":
        var adapter := ClassDB.instantiate(&"KotlinGitStatus") as KotlinGitStatus
        if adapter == null:
            get_tree().quit(6)
            return
        var current := adapter.inspect_local_submodule_update_plan(paths)
        adapter.free()
        var previous: String = "" if plan.get("exact_receipt", false) or plan.case.ends_with("-independent") else plan.record_name
        var checkpoint := RECEIPT_TOOL.submodule_step_receipt(current, previous)
        ok = str(checkpoint.get("record", "")).length() == 64 and checkpoint["record"] != plan.record_name
    elif plan.receipt_phase == "export-retained":
        ok = await _export_retained_exchange(plan)
        displayed = _panel()
    elif plan.receipt_phase == "recover-shared-index":
        ok = await _recover_missing_shared_index(plan, paths)
        displayed = _panel()
    elif plan.receipt_phase in ["finish-whole-checkout", "restore-whole-checkout"]:
        ok = await _finish_whole_checkout(plan, paths)
        displayed = _panel()
    elif plan.receipt_phase in ["complete-target-file", "complete-original-file"]:
        ok = _complete_mixed_file(plan, paths)
        displayed = _panel()
    elif plan.receipt_phase in ["recover-target-directory", "recover-original-directory"]:
        ok = _recover_missing_directory(plan, paths)
        displayed = _panel()
    elif plan.receipt_phase in ["recover-target-file", "recover-original-file"]:
        ok = _recover_missing_target(plan, paths)
        displayed = _panel()
    elif plan.receipt_phase == "export-mixed":
        ok = await _export_mixed_files(plan, paths)
        displayed = _panel()
    elif plan.receipt_phase == "group-batch-forward":
        ok = await _apply_reviewed_group(plan, paths)
        displayed = _panel()
    elif plan.receipt_phase == "group-batch-reverse":
        ok = await _restore_reviewed_group(plan, paths)
        displayed = _panel()
    elif plan.receipt_phase.begins_with("group-undo-"):
        ok = _reverse_group_receipt(plan, paths)
        if ok and plan.receipt_phase == "group-undo-first" and not plan.undo_refused and plan.case != "receipt-after-group-undo-late":
            OS.kill(OS.get_process_id())
        displayed = _panel()
    elif plan.receipt_phase.begins_with("group-"):
        ok = _continue_group_receipt(plan, paths)
        if ok and plan.receipt_phase == "group-continue" and plan.case not in ["receipt-after-group-dirty", "receipt-after-group-late"]:
            OS.kill(OS.get_process_id())
        displayed = _panel()
    elif plan.receipt_phase == "inspect":
        ok = _menu(RECEIPT, true)
        displayed = _panel()
        if plan.get("retry", false):
            ok = await _retry_step(plan, paths) and ok
        if plan.get("rollback", false):
            ok = _rollback_step(plan, paths) and ok
            if not ok:
                print("VCS_SUBMODULE_ROLLBACK_FAILURE case=", plan.case, " panel=", _panel())
        if plan.get("partial", false):
            ok = _finish_partial_step(plan, paths) and ok
            if not ok:
                print("VCS_SUBMODULE_PARTIAL_FAILURE case=", plan.case, " panel=", _panel())
    elif plan.case.begins_with("receipt-before") or plan.case == "receipt-tampered":
        var adapter := ClassDB.instantiate(&"KotlinGitStatus") as KotlinGitStatus
        if adapter == null:
            get_tree().quit(6)
            return
        var baseline := adapter.inspect_local_submodule_update_plan(paths)
        adapter.free()
        var published := RECEIPT_TOOL.submodule_step_receipt(baseline)
        ok = str(published.get("record", "")).length() == 64
    else:
        ok = _inspect(paths)
        var dialog := _confirm_one(paths[0], plan.current, plan.target, RECORD)
        if dialog == null:
            get_tree().quit(7)
            return
        dialog.get_ok_button().pressed.emit()
        displayed = _panel()
        if plan.case == "receipt-no-tool":
            ok = "could not save the submodule recovery record" in displayed and ok
        else:
            ok = displayed.begins_with("Updated the planned submodule: " + paths[0]) \
                and "Recovery record:" in displayed and ok
    if plan.receipt_phase == "interruption" and plan.case != "receipt-no-tool":
        if ok:
            OS.kill(OS.get_process_id())
        get_tree().quit(8)
        return
    ok = displayed.begins_with(plan.expected_receipt) and ok
    EditorInterface.set_plugin_enabled(ADDON, false)
    await get_tree().process_frame
    var cleanup := not _menu(RECEIPT) and not _menu(RECORD) and not _menu(RETRY) and not _menu(GROUP_CONTINUE) and not _menu(GROUP_UNDO) and not _menu(ROLLBACK) and not _menu(FINISH_PARTIAL) and not _menu(REWIND_PARTIAL) and not _menu(RESTORE_INDEX) and not _menu(FINISH_INDEX) and not _menu(REPAIR_INDEX) and not _menu(RECOVER_SHARED_INDEX) and not _menu(EXPORT_MIXED) and not _menu("Export Retained Submodule Exchange File") and not _menu("Find Retained Submodule File by Receipt") \
        and EditorInterface.get_base_control().find_child("KotlinGitSubmoduleRetainedReceipt", true, false) == null \
        and EditorInterface.get_base_control().find_child("KotlinGitSubmoduleFileExport", true, false) == null \
        and EditorInterface.get_base_control().find_child("KotlinGitSubmoduleRetainedExchange", true, false) == null
    cleanup = cleanup and not _menu(GROUP_APPLY_ALL) and not _menu(GROUP_CONTINUE_ALL)
    print("VCS_SUBMODULE_RECEIPT case=", plan.case, " phase=", plan.receipt_phase, " cleanup=", cleanup, " ok=", ok)
    get_tree().quit(int(not cleanup or not ok))


func _resume_plan(plan: Dictionary, paths: PackedStringArray) -> void:
    var ok := true
    var result := ""
    if plan.resume_phase == "store":
        ok = _inspect(paths)
        if plan.advance_before_exit:
            var dialog := _confirm_one(paths[0], plan.current, plan.target)
            if dialog == null:
                get_tree().quit(3)
                return
            dialog.get_ok_button().pressed.emit()
            ok = _panel() == "Updated the planned submodule: " + paths[0] and ok
        result = _progress()
    elif plan.case in ["resume-prefix", "resume-cancel", "resume-late-change"]:
        ok = _menu(APPLY, true) and "in this editor session first" in _panel()
        var resume := _confirm_one(paths[1], plan.current, plan.target, RESUME)
        if resume == null:
            get_tree().quit(4)
            return
        ok = "Verified 1 completed plan steps." in resume.dialog_text and ok
        if plan.case == "resume-cancel":
            resume.get_cancel_button().pressed.emit()
            await get_tree().process_frame
            ok = not resume.visible and _menu(APPLY, true) and "in this editor session first" in _panel() and ok
        elif plan.case == "resume-late-change":
            var file := "res://" + paths[1] + "/asset.txt"
            var original := FileAccess.get_file_as_bytes(file)
            ok = _replace(file, "unrelated edit after resume confirmation".to_utf8_buffer()) and ok
            resume.get_ok_button().pressed.emit()
            ok = "changed after confirmation opened" in _panel() and ok
            ok = _replace(file, original) and ok
        else:
            resume.get_ok_button().pressed.emit()
            ok = _panel() == "Updated the planned submodule: " + paths[1] and ok
        result = _progress()
    else:
        ok = _menu(RESUME, true)
        result = _panel()
        ok = EditorInterface.get_base_control().find_child("KotlinGitSubmodulePlanStep", true, false) == null and ok
    ok = result == plan.expected_progress and ok
    EditorInterface.set_plugin_enabled(ADDON, false)
    await get_tree().process_frame
    var cleanup := not _menu(RESUME) and not _menu(APPLY) \
        and EditorInterface.get_base_control().find_child("KotlinGitSubmodulePlanStep", true, false) == null
    print("VCS_SUBMODULE_RESUME case=", plan.case, " phase=", plan.resume_phase, " progress=", result,
        " cleanup=", cleanup, " ok=", ok)
    get_tree().quit(int(not cleanup or not ok))


func _persistence(plan: Dictionary, paths: PackedStringArray) -> void:
    var ok := false
    var displayed := ""
    if plan.persistence_phase == "store":
        ok = _inspect(paths)
        var settings := EditorInterface.get_editor_settings()
        var raw: String = settings.get_project_metadata("godot_kotlin_vcs", "local_submodule_plan", "")
        var stored: Variant = JSON.parse_string(raw) if not raw.is_empty() else null
        ok = ok and stored is Dictionary and stored.get("schema") == "godot-kotlin-submodule-plan-v1"
        if ok:
            match plan.case:
                "persistence-schema":
                    stored["schema"] = "future-version"
                "persistence-foreign":
                    stored["plan"]["root"]["checkout"] = "/different/project"
                "persistence-alias":
                    stored["plan"]["entries"][0]["path"] = "modules/../outside"
                "persistence-oversize":
                    stored["extra"] = "x".repeat(270000)
            var encoded := JSON.stringify(stored)
            if plan.case == "persistence-duplicate-key":
                encoded = encoded.trim_suffix("}") + ',"schema":"godot-kotlin-submodule-plan-v1"}'
            settings.set_project_metadata("godot_kotlin_vcs", "local_submodule_plan", encoded)
    else:
        displayed = _panel() if plan.case == "persistence-step-no-live" and _menu(APPLY, true) else _progress()
        ok = displayed == plan.expected_progress
    EditorInterface.set_plugin_enabled(ADDON, false)
    await get_tree().process_frame
    var clean := not _menu(PROGRESS) and not _menu(INSPECT)
    print("VCS_SUBMODULE_PLAN_PERSIST case=", plan.case, " phase=", plan.persistence_phase,
        " displayed=", displayed, " cleanup=", clean, " ok=", ok)
    get_tree().quit(int(not ok or not clean))


func _run() -> void:
    await get_tree().process_frame
    EditorInterface.set_plugin_enabled(ADDON, true)
    var plan: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://submodule-checkout.json"))
    var paths := PackedStringArray(plan.paths)
    if plan.has("receipt_phase"):
        await _step_receipt(plan, paths)
        return
    if plan.has("resume_phase"):
        await _resume_plan(plan, paths)
        return
    if plan.has("persistence_phase"):
        await _persistence(plan, paths)
        return
    if plan.has("confirm_steps"):
        await _apply_plan(plan, paths)
        return
    var no_plan := _progress() == "Inspect a local Git submodule update plan first."
    var ok := no_plan
    var actual := ""
    if plan.case != "progress-no-plan":
        var starting := "0 of %d pending submodules reached their target in plan order." % plan.pending_at_start
        ok = _inspect(paths) and _progress() == starting and ok
        var adapter := ClassDB.instantiate(&"KotlinGitStatus") as KotlinGitStatus
        if adapter == null:
            get_tree().quit(1)
            return
        for index: int in plan.steps:
            ok = adapter.update_attached_local_submodule(paths[index]) and ok
        adapter.free()
        var snapshots := {}
        for file: String in plan.protected_after_update:
            snapshots[file] = FileAccess.get_sha256(file)
            ok = str(snapshots[file]).length() == 64 and ok
        if plan.case == "progress-foreign-config":
            var old := FileAccess.get_file_as_bytes(plan.config)
            var edited := old.duplicate()
            edited.append_array("\n# unexpected user configuration\n".to_utf8_buffer())
            if _replace(plan.config, edited):
                actual = _progress()
                ok = _replace(plan.config, old) and ok
                ok = _progress() == "1 of 2 pending submodules reached their target in plan order." and ok
            else:
                ok = false
        else:
            actual = _progress()
            ok = _progress() == actual and ok
        for file: String in snapshots:
            ok = FileAccess.get_sha256(file) == snapshots[file] and ok
        ok = actual == plan.progress and ok
    EditorInterface.set_plugin_enabled(ADDON, false)
    await get_tree().process_frame
    var base := EditorInterface.get_base_control()
    var clean := not _menu(PROGRESS) and not _menu(INSPECT) \
        and base.find_child("KotlinGitSubmodulePreflight", true, false) == null \
        and base.find_child("KotlinGitBufferDiff", true, false) == null
    print("VCS_SUBMODULE_PLAN_PROGRESS case=", plan.case, " no_plan=", no_plan, " actual=", actual,
        " cleanup=", clean, " ok=", ok)
    get_tree().quit(int(not ok or not clean))
'''


def verify_saved_submodule_plan(engine, root, payload, child, target, git_snapshot):
    case = payload["case"]
    options = {"GODOT_KOTLIN_VCS_SWITCH_WORKTREE_ROOT": str(root)}
    probe_input = root / "submodule-checkout.json"
    before = git_snapshot()
    payload["persistence_phase"] = "store"
    probe_input.write_text(json.dumps(payload))
    stored = run(engine, root, "--editor", write=True, launch_options=options, timeout=60)
    assert f"case={case} phase=store displayed= cleanup=true ok=true" in stored["output"]
    assert "KotlinGitStatus factory: allocated=2 freed=2 live=0" in stored["output"] and "ERROR:" not in stored["output"]
    assert git_snapshot() == before, case
    metadata = root / ".godot/editor/project_metadata.cfg"
    assert b"local_submodule_plan" in metadata.read_bytes(), case

    if case == "persistence-prefix":
        git(child, "switch", "-q", "--detach", target)
        assert git(child, "rev-parse", "HEAD").strip() == target
        expected = "1 of 2 pending submodules reached their target in plan order."
    elif case == "persistence-no-grant":
        options.clear()
        expected = "The selected submodule state could not be matched to the inspected plan."
    elif case == "persistence-step-no-live":
        expected = "Inspect the local Git submodule update plan in this editor session first."
    elif case == "persistence-aliased-cache":
        cache = metadata.parent
        fixture_cache = root.parent / "persistence-real-editor-cache"
        cache.rename(fixture_cache)
        cache.symlink_to(fixture_cache, target_is_directory=True)
        expected = "Inspect a local Git submodule update plan first."
    else:
        expected = "Inspect a local Git submodule update plan first."
    before = git_snapshot()
    payload.update(persistence_phase="reload", expected_progress=expected)
    probe_input.write_text(json.dumps(payload))
    reloaded = run(engine, root, "--editor", write=True, launch_options=options, timeout=60)
    assert f"case={case} phase=reload displayed={expected} cleanup=true ok=true" in reloaded["output"]
    calls = 2 if case in ("persistence-prefix", "persistence-no-grant") else 1
    assert f"KotlinGitStatus factory: allocated={calls} freed={calls} live=0" in reloaded["output"]
    assert "ERROR:" not in reloaded["output"] and git_snapshot() == before, case
    return {"store_exit": stored["exit"], "reload_exit": reloaded["exit"], "displayed": expected,
            "metadata_flushed_on_exit": True, "all_repositories_preserved": True}


def verify_resumed_submodule_plan(engine, root, payload, repositories, admins, git_snapshot, author):
    case = payload["case"]
    child, sibling = repositories[2:4]
    target = payload["target"]
    options = {"GODOT_KOTLIN_VCS_SWITCH_WORKTREE_ROOT": str(root)}
    probe_input = root / "submodule-checkout.json"

    def verify_diff(before, owned_changes):
        after = git_snapshot()
        assert before[1:] == after[1:], case
        changed = {path for path in before[0] if before[0][path] != after[0][path]}
        assert changed <= owned_changes, (case, changed - owned_changes)

    def checkout_changes(path, admin):
        return {path / "asset.txt", admin / "HEAD", admin / "index", admin / "logs/HEAD"}

    advance = case not in ("resume-no-progress", "resume-out-of-order", "resume-already-aligned")
    waiting = 0 if case == "resume-already-aligned" else 2
    pending = f"{int(advance)} of {waiting} pending submodules reached their target in plan order."
    payload.update(resume_phase="store", advance_before_exit=advance, expected_progress=pending)
    probe_input.write_text(json.dumps(payload))
    before = git_snapshot()
    stored = run(engine, root, "--editor", write=True, launch_options=options, timeout=90)
    assert f"case={case} phase=store progress={pending} cleanup=true ok=true" in stored["output"]
    assert "ERROR:" not in stored["output"]
    verify_diff(before, checkout_changes(child, admins[2]) if advance else set())
    assert b"local_submodule_plan" in (root / ".godot/editor/project_metadata.cfg").read_bytes()
    assert git(child, "rev-parse", "HEAD").strip() == (target if advance else payload["current"])
    assert git(sibling, "rev-parse", "HEAD").strip() == payload["current"]

    if case == "resume-out-of-order":
        git(sibling, "switch", "-q", "--detach", target)
    elif case == "resume-root-stale":
        git(root, *author, "commit", "--allow-empty", "-qm", "A different root after restart")
    elif case == "resume-missing-grant":
        options.clear()
    expected = {
        "resume-prefix": "2 of 2 pending submodules reached their target in plan order.",
        "resume-cancel": "1 of 2 pending submodules reached their target in plan order.",
        "resume-late-change": "1 of 2 pending submodules reached their target in plan order.",
        "resume-no-progress": "Inspect the plan in this session to start its first pending step.",
        "resume-already-aligned": "Every selected submodule already matches its target.",
    }.get(case, "Inspect the submodule plan again before applying another step.")
    payload.update(resume_phase="reload", expected_progress=expected)
    probe_input.write_text(json.dumps(payload))
    before = git_snapshot()
    resumed = run(engine, root, "--editor", write=True, launch_options=options, timeout=90)
    assert f"case={case} phase=reload progress={expected} cleanup=true ok=true" in resumed["output"]
    assert "ERROR:" not in resumed["output"]
    verify_diff(before, checkout_changes(sibling, admins[3]) if case == "resume-prefix" else set())
    assert git(sibling, "rev-parse", "HEAD").strip() == (target if case in ("resume-prefix", "resume-out-of-order")
                                                       else payload["current"])
    return {"store_exit": stored["exit"], "resume_exit": resumed["exit"], "displayed": expected,
            "named_refs_objects_and_unselected_state_preserved": True}


def verify_batch_reversed_group(engine, root, payload, child, sibling, admins, git_snapshot, options, env, saved, second):
    case = payload["case"].removeprefix("receipt-after-group-undo-batch-")
    original, target = payload["current"], payload["target"]
    input_file = root / "submodule-checkout.json"
    reports = []
    receipts = {item: (item.lstat().st_ino, item.read_bytes()) for item in (saved, second)}

    def menu(expected_steps, expected_message, **flags):
        input_file.write_text(json.dumps({**payload, "receipt_phase": "group-batch-reverse", "batch_expected": expected_steps,
                                         "batch_expected_message": expected_message, **flags}))
        result = run(engine, root, "--editor", write=True, launch_options=options, timeout=90)
        assert "phase=group-batch-reverse cleanup=true ok=true" in result["output"], case
        assert "ERROR:" not in result["output"], case
        reports.append(result["exit"])

    def protected(before, allowed=(), late_path=None):
        after = git_snapshot()
        assert after[1:] == before[1:] and set(after[0]) == set(before[0]), case
        permitted = {late_path} if late_path else set()
        for index in allowed:
            repo, admin = (child, admins[2]) if index == 0 else (sibling, admins[3])
            permitted.update({repo / "asset.txt", admin / "HEAD", admin / "logs/HEAD", admin / "index"})
            assert git(repo, "rev-parse", "HEAD").strip() == original, case
            branch = "keep-leaf-branch" if index == 0 else "keep-sibling-branch"
            assert (admin / "HEAD").read_text() == f"ref: refs/heads/{branch}\n", case
            assert (repo / "asset.txt").read_bytes() == b"before\x00", case
        assert {path for path in before[0] if before[0][path] != after[0][path]} <= permitted, case
        assert {item: (item.lstat().st_ino, item.read_bytes()) for item in receipts} == receipts, case

    if case == "foreign-log":
        with (admins[2] / "logs/HEAD").open("ab") as stream:
            stream.write(b"not the recorded checkout transition\n")
    before = git_snapshot()
    all_steps = [[1, second.name], [0, saved.name]]
    if case == "cancel":
        menu(all_steps, "", batch_cancel=True)
        protected(before)
        return {"cancelled": True, "reversed": [], "editor_exits": reports, "preserved": True}
    if case == "late":
        late = "original user's late working edit"
        menu(all_steps, "Restored 0 of 2 reviewed submodule checkouts.", batch_late_edit=late)
        asset = child / "asset.txt"
        assert asset.read_bytes() == late.encode(), case
        protected(before, late_path=asset)
        return {"late_refused": True, "reversed": [], "editor_exits": reports, "preserved": True}
    if case == "foreign-log":
        menu(all_steps, "", batch_preview_refusal="verified native checkout transition")
        protected(before)
        return {"foreign_reflog_refused": True, "reversed": [], "editor_exits": reports, "preserved": True}
    if case in ("interrupted", "mid"):
        addon = root / "addons/kotlin-buffer-diff/plugin.gd"
        source = addon.read_text()
        marker = "\t\tcompleted += 1\n"
        assert source.count(marker) == 1, case
        late_path = None
        if case == "interrupted":
            addon.write_text(source.replace(marker, marker + "\t\tOS.kill(OS.get_process_id())\n"))
            input_file.write_text(json.dumps({**payload, "receipt_phase": "group-batch-reverse", "batch_expected": all_steps,
                                             "batch_expected_message": "unreachable after interruption"}))
            killed = subprocess.run([str(engine), "--headless", "--path", str(root), "--editor"], cwd=root,
                                    env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=90)
            print(killed.stdout, end="")
            assert killed.returncode == -signal.SIGKILL and EXPECTED_VERSION in killed.stdout and "ERROR:" not in killed.stdout, case
        else:
            late_path = child / "asset.txt"
            original_target = late_path.read_bytes()
            injected = ('\t\tif completed == 1:\n'
                        '\t\t\tvar outside_edit := FileAccess.open("res://" + paths[0] + "/asset.txt", FileAccess.WRITE)\n'
                        '\t\t\toutside_edit.store_string("user edit between confirmed checkout steps")\n'
                        '\t\t\toutside_edit.close()\n')
            addon.write_text(source.replace(marker, marker + injected))
            menu(all_steps, "Restored 1 of 2 reviewed submodule checkouts.")
            assert late_path.read_bytes() == b"user edit between confirmed checkout steps", case
        addon.write_text(source)
        protected(before, (1,), late_path=late_path)
        assert git(child, "rev-parse", "HEAD").strip() == target, case
        if late_path is not None:
            late_path.write_bytes(original_target)
        before = git_snapshot()
        menu([[0, saved.name]], "Restored 1 of 1 reviewed submodule checkouts.")
        protected(before, (0,))
    else:
        menu(all_steps, "Restored 2 of 2 reviewed submodule checkouts.")
        protected(before, (0, 1))
    menu([], "", batch_preview_refusal="Every recorded checkout is at its original state.")
    return {"reversed": [1, 0], "interrupted_exit": -signal.SIGKILL if case == "interrupted" else None,
            "editor_exits": reports, "mid_batch_edit_preserved": case == "mid", "preserved": True}


def verify_reversed_group(engine, root, payload, child, sibling, admins, git_snapshot, options, env, saved, second):
    case = payload["case"]
    if "-undo-batch-" in case:
        return verify_batch_reversed_group(engine, root, payload, child, sibling, admins, git_snapshot, options, env, saved, second)
    first_bytes, second_bytes = saved.read_bytes(), second.read_bytes()
    original = payload["current"]
    input_file = root / "submodule-checkout.json"

    def protected_after(before, index=None):
        after = git_snapshot()
        assert after[1:] == before[1:], case
        permitted = set()
        if index is not None:
            repo, admin = (child, admins[2]) if index == 0 else (sibling, admins[3])
            permitted = {repo / "asset.txt", admin / "HEAD", admin / "logs/HEAD", admin / "index"}
            assert git(repo, "rev-parse", "HEAD").strip() == original
            branch = "keep-leaf-branch" if index == 0 else "keep-sibling-branch"
            assert (admin / "HEAD").read_bytes() == f"ref: refs/heads/{branch}\n".encode()
            assert (repo / "asset.txt").read_bytes() == b"before\x00"
            assert git(repo, "status", "--porcelain", "--untracked-files=all") == ""
        assert {path for path in before[0] if before[0][path] != after[0][path]} <= permitted, case
        assert saved.read_bytes() == first_bytes and second.read_bytes() == second_bytes, case

    if case == "receipt-after-group-undo-dirty":
        (child / "asset.txt").write_bytes(b"unsaved user's working file")
    pending = case == "receipt-after-group-undo-pending"
    refused = case == "receipt-after-group-undo-dirty"
    before = git_snapshot()
    payload.update(receipt_phase="group-undo-last" if pending else "group-undo-first",
                   undo_index=0 if pending else 1, undo_record=saved.name if pending else second.name,
                   undo_refused=refused)
    input_file.write_text(json.dumps(payload))
    if pending or refused or case == "receipt-after-group-undo-late":
        result = run(engine, root, "--editor", write=True, launch_options=options, timeout=90)
        assert f"case={case} phase={payload['receipt_phase']} cleanup=true ok=true" in result["output"], case
        protected_after(before, 0 if pending else None)
        return {"reversed": [0] if pending else [], "final_exit": result["exit"], "preserved": True,
                "skipped_pending_checkpoint": pending}

    killed = subprocess.run([str(engine), "--headless", "--path", str(root), "--editor"], cwd=root,
                            env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=90)
    print(killed.stdout, end="")
    assert killed.returncode == -signal.SIGKILL and EXPECTED_VERSION in killed.stdout and "ERROR:" not in killed.stdout, case
    protected_after(before, 1)
    wrong_log = case == "receipt-after-group-undo-reflog"
    if wrong_log:
        with (admins[3] / "logs/HEAD").open("ab") as stream:
            stream.write(b"not the recorded reverse transition\n")
    before = git_snapshot()
    payload.update(receipt_phase="group-undo-last", undo_index=0, undo_record=saved.name, undo_refused=wrong_log)
    input_file.write_text(json.dumps(payload))
    result = run(engine, root, "--editor", write=True, launch_options=options, timeout=90)
    assert f"case={case} phase=group-undo-last cleanup=true ok=true" in result["output"], case
    protected_after(before, None if wrong_log else 0)
    return {"reversed": [1] if wrong_log else [1, 0], "first_undo_exit": killed.returncode,
            "final_exit": result["exit"], "preserved": True, "unexpected_reflog_refused": wrong_log}


def verify_batch_group_forward(engine, root, payload, child, sibling, admins, git_snapshot, options, env):
    case = payload["case"].removeprefix("receipt-after-group-apply-batch-")
    input_file = root / "submodule-checkout.json"
    directory = admins[0] / "kotlin-submodule-step-receipts"
    original, target = payload["current"], payload["target"]
    before = git_snapshot()
    runs = []

    def configure(steps, expected, **flags):
        input_file.write_text(json.dumps({**payload, "receipt_phase": "group-batch-forward", "expected_receipt": "",
                                          "forward_steps": steps, "forward_expected_message": expected, **flags}))

    def menu(steps, expected, **flags):
        configure(steps, expected, **flags)
        result = run(engine, root, "--editor", write=True, launch_options=options, timeout=90)
        assert "phase=group-batch-forward cleanup=true ok=true" in result["output"] and "ERROR:" not in result["output"], case
        runs.append(result["exit"])

    def custody(completed=(), late=None):
        now = git_snapshot()
        assert now[1:] == before[1:] and set(now[0]) == set(before[0]), case
        changed = {late} if late is not None else set()
        for index, checkout in enumerate((child, sibling)):
            committed = index in completed
            assert git(checkout, "rev-parse", "HEAD").strip() == (target if committed else original), case
            if committed:
                admin = admins[index + 2]
                changed.update((checkout / "asset.txt", admin / "HEAD", admin / "logs/HEAD", admin / "index"))
                assert (admin / "HEAD").read_text() == target + "\n" and (checkout / "asset.txt").read_bytes() == b"after\x00", case
        assert {path for path, data in before[0].items() if now[0][path] != data} <= changed, case

    def record_chain(size):
        if not directory.exists():
            assert size == 0, case
            return []
        records = sorted(directory.iterdir(), key=lambda record: record.stat().st_mtime_ns)
        assert len(records) == size, case
        for index, path in enumerate(records):
            content = path.read_bytes()
            assert hashlib.sha256(content).hexdigest() == path.name, case
            receipt = json.loads(content)
            assert receipt.get("previous") == (records[index - 1].name if index else None), case
            assert [row["checked_out"] for row in receipt["plan"]["entries"]] == [index == 1, False], case
            assert [row["target"] for row in receipt["plan"]["entries"]] == [target, target], case
        return records

    if case == "capacity":
        directory.mkdir(mode=0o700)
        for number in range(63):
            (directory / f".pending-fixture-{number}").write_bytes(str(number).encode())
        occupants = {path: (path.lstat().st_ino, path.read_bytes()) for path in directory.iterdir()}
        menu([], "", forward_preview_refusal="cannot hold every reviewed checkpoint")
        assert {path: (path.lstat().st_ino, path.read_bytes()) for path in directory.iterdir()} == occupants
        custody()
        return {"applied": [], "preserved": True, "capacity_refused_before_review": True,
                "preserved_occupants": len(occupants), "editor_exits": runs}

    if case in ("cancel", "late", "late-tip"):
        if case == "cancel":
            menu([0, 1], "", forward_cancel=True)
            custody()
            record_chain(0)
        elif case == "late":
            late = "a user's edit after group review"
            menu([0, 1], "Updated 0 of 2 reviewed", forward_late_edit=late)
            asset = sibling / "asset.txt"
            assert asset.read_text() == late, case
            custody(late=asset)
            record_chain(0)
        else:
            menu([0, 1], "latest recovery record changed", forward_late_tip=True)
            custody()
            first, = record_chain(1)
            witness = first.lstat().st_ino, first.read_bytes()
            tool = Path(options["GODOT_KOTLIN_LINKED_PULL_TOOL"]).with_name("submodule_step_receipt.py")
            encoded = base64.b64encode(witness[1]).decode()
            stale = subprocess.run([sys.executable, "-B", str(tool), str(root), "--stage", encoded, "--expect-tip="],
                                   env=env, capture_output=True, text=True, timeout=20)
            reason = json.loads(stale.stdout).get("reason", "")
            print("VCS_GROUP_EXPECTED_TIP", stale.returncode, reason)
            assert stale.returncode == 1 and "latest submodule receipt changed" in reason and (first.lstat().st_ino, first.read_bytes()) == witness
        return {"applied": [], "refusal_or_cancel": case, "tip_compare_and_swap_refused": case == "late-tip",
                "editor_exits": runs, "preserved": True}

    interrupted = case in ("interrupted", "pending", "foreign-log")
    old_receipts = {}
    if interrupted or case == "mid":
        addon = root / "addons/kotlin-buffer-diff/plugin.gd"
        source = addon.read_text()
        marker = "\t\tadvanced += 1\n" if case != "pending" else '\t\tvar adapter := _git_adapter(&"apply_planned_local_submodule_step")\n'
        assert source.count(marker) == 1, case
        if interrupted:
            hook = "\t\tOS.kill(OS.get_process_id())\n"
            replacement = marker + hook if case != "pending" else "\t\tif advanced == 1:\n\t\t\tOS.kill(OS.get_process_id())\n" + marker
            addon.write_text(source.replace(marker, replacement))
            configure([0, 1], "unreachable after SIGKILL")
            killed = subprocess.run([str(engine), "--headless", "--path", str(root), "--editor"], cwd=root,
                                    env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=90)
            print(killed.stdout, end="")
            assert killed.returncode == -signal.SIGKILL and EXPECTED_VERSION in killed.stdout and "ERROR:" not in killed.stdout, case
            custody((0,))
        else:
            asset = sibling / "asset.txt"
            original_bytes = asset.read_bytes()
            hook = ('\t\tif advanced == 1:\n'
                    '\t\t\tvar outside_edit := FileAccess.open("res://" + paths[1] + "/asset.txt", FileAccess.WRITE)\n'
                    '\t\t\toutside_edit.store_string("user edit between reviewed updates")\n'
                    '\t\t\toutside_edit.close()\n')
            addon.write_text(source.replace(marker, marker + hook))
            menu([0, 1], "Updated 1 of 2 reviewed")
            assert asset.read_bytes() == b"user edit between reviewed updates", case
            custody((0,), late=asset)
            asset.write_bytes(original_bytes)
        addon.write_text(source)
        checkpoint = record_chain(2 if case == "pending" else 1)
        old_receipts = {path: (path.lstat().st_ino, path.read_bytes()) for path in checkpoint}
        if case == "foreign-log":
            reflog = admins[2] / "logs/HEAD"
            previous_log = reflog.read_bytes()
            lines = previous_log.splitlines(keepends=True)
            assert b"checkout: moving from " in lines[-1]
            lines[-1] = lines[-1].replace(b"checkout: moving from ", b"unrelated reflog action ")
            reflog.write_bytes(b"".join(lines))
            foreign_state = git_snapshot()
            menu([], "", forward_resume=True, forward_preview_refusal="lacks its verified native checkout transition")
            assert git_snapshot() == foreign_state and {
                path: (path.lstat().st_ino, path.read_bytes()) for path in record_chain(1)
            } == old_receipts, case
            reflog.write_bytes(previous_log)
        menu([1], "Updated 1 of 1 reviewed", forward_resume=True, forward_record=checkpoint[-1].name)
    else:
        menu([0, 1], "Updated 2 of 2 reviewed")
    custody((0, 1))
    records = record_chain(2)
    assert {path: (path.lstat().st_ino, path.read_bytes()) for path in old_receipts} == old_receipts, case
    final_receipts = {path: (path.lstat().st_ino, path.read_bytes()) for path in records}
    menu([], "", forward_resume=True, forward_done=True)
    assert {path: (path.lstat().st_ino, path.read_bytes()) for path in records} == final_receipts, case
    return {"applied": [0, 1], "preserved": True, "receipts": [path.name for path in records],
            "interrupted_exit": -signal.SIGKILL if interrupted else None, "mid_edit_preserved": case == "mid",
            "reused_pending_checkpoint": case == "pending", "foreign_reflog_refused": case == "foreign-log",
            "editor_exits": runs}


def verify_recorded_group_continuation(engine, root, payload, child, sibling, admins, git_snapshot, options, env, saved):
    case = payload["case"]
    records = saved.parent
    input_file = root / "submodule-checkout.json"
    original, target = payload["current"], payload["target"]
    initial_record = saved.read_bytes()
    if case == "receipt-after-group-dirty":
        (sibling / "asset.txt").write_bytes(b"unrelated user edit before continue")
    before = git_snapshot()
    payload.update(receipt_phase="group-continue", record_name=saved.name, expected_receipt="")
    input_file.write_text(json.dumps(payload))
    if case in ("receipt-after-group-dirty", "receipt-after-group-late"):
        refused = run(engine, root, "--editor", write=True, launch_options=options, timeout=90)
        assert f"case={case} phase=group-continue cleanup=true ok=true" in refused["output"], case
        assert git_snapshot() == before and list(records.iterdir()) == [saved] and saved.read_bytes() == initial_record, case
        return {"first_exit": -9, "confirm_exit": refused["exit"], "new_record": False, "preserved": True}

    interrupted = subprocess.run([str(engine), "--headless", "--path", str(root), "--editor"], cwd=root,
                                 env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=90)
    print(interrupted.stdout, end="")
    assert interrupted.returncode == -signal.SIGKILL and EXPECTED_VERSION in interrupted.stdout and "ERROR:" not in interrupted.stdout, case
    sibling_moved = case not in ("receipt-after-group-retry", "receipt-after-group-undo-pending")
    second, = [path for path in records.iterdir() if path != saved]
    second_bytes = second.read_bytes()
    assert hashlib.sha256(second_bytes).hexdigest() == second.name, case
    continuation = json.loads(second_bytes)
    assert continuation["schema"] == "godot-kotlin-submodule-step-v2" and continuation["previous"] == saved.name, case
    assert [entry["checked_out"] for entry in continuation["plan"]["entries"]] == [True, False], case
    assert saved.read_bytes() == initial_record and git(child, "rev-parse", "HEAD").strip() == target, case
    assert git(sibling, "rev-parse", "HEAD").strip() == (target if sibling_moved else original), case
    allowed = {sibling / "asset.txt", admins[3] / "HEAD", admins[3] / "index", admins[3] / "logs/HEAD"}

    def assert_only_second_step_changed(start, end, moved):
        assert end[1:] == start[1:], case
        files_changed = {path for path in start[0] if start[0][path] != end[0][path]}
        assert files_changed <= (allowed if moved else set()), case

    assert_only_second_step_changed(before, git_snapshot(), sibling_moved)
    if case.startswith("receipt-after-group-undo-"):
        return verify_reversed_group(engine, root, payload, child, sibling, admins, git_snapshot, options, env, saved, second)
    if case == "receipt-after-group-ancestor":
        saved.write_bytes(initial_record + b"\n")
    before = git_snapshot()
    payload.update(receipt_phase="group-inspect", second_record=second.name)
    input_file.write_text(json.dumps(payload))
    reopened = run(engine, root, "--editor", write=True, launch_options=options, timeout=90)
    assert f"case={case} phase=group-inspect cleanup=true ok=true" in reopened["output"] and "ERROR:" not in reopened["output"], case
    assert_only_second_step_changed(before, git_snapshot(), not sibling_moved)
    assert git(sibling, "rev-parse", "HEAD").strip() == target, case
    assert (sibling / "asset.txt").read_bytes() == b"after\x00", case
    assert second.read_bytes() == second_bytes and len(list(records.iterdir())) == 2, case
    return {"first_exit": -9, "continuation_exit": interrupted.returncode, "reopened_exit": reopened["exit"],
            "records": [saved.name, second.name], "resumed_pending_checkpoint": not sibling_moved,
            "tampered_ancestor_refused": case == "receipt-after-group-ancestor", "preserved": True}


def verify_mixed_submodule_export(engine, root, payload, child, admins, git_snapshot, options, receipt, *, differing_paths=False, staged_fixture=False):
    import base64
    from zipfile import ZipFile

    case = payload["case"]
    old, new = payload["current"], payload["target"]
    split_fixture = "-export-staged-split-" in case
    staged_target = staged_fixture and case.endswith("-target")
    new_shape = (differing_paths and case != "receipt-before-mixed-export-target") or staged_target
    working_paths = ("asset.txt", "fresh/new.txt", "retired/old.txt") if new_shape else ("asset.txt",)
    late_index = ""
    index_path = admins[2] / "index"
    if staged_fixture:
        if staged_target:
            git(child, "restore", f"--source={new}", "--worktree", "--", "variant.txt", *working_paths)
            git(child, "update-ref", "--no-deref", "-m", "fixture published HEAD", "HEAD", new, old)
        git(child, "restore", f"--source={new}", "--staged", "--", "asset.txt")
        if case.endswith("-foreign"):
            unrelated = git(child, "hash-object", "-w", "--", "variant.txt").strip()
            git(child, "update-index", "--cacheinfo", "100644", unrelated, "asset.txt")
        elif case.endswith("-hidden"):
            git(child, "update-index", "--skip-worktree", "asset.txt")
        elif case.endswith("-late") and not split_fixture:
            saved_index = index_path.read_bytes()
            git(child, "restore", f"--source={old}", "--staged", "--", "asset.txt")
            git(child, "restore", f"--source={new}", "--staged", "--", "variant.txt")
            late_index = base64.b64encode(index_path.read_bytes()).decode()
            index_path.write_bytes(saved_index)
    else:
        git(child, "restore", f"--source={new}", "--worktree", "--", *working_paths)
        if case == "receipt-before-mixed-export-target":
            git(child, "update-ref", "--no-deref", "-m", "fixture published HEAD", "HEAD", new, old)
        elif case == "receipt-before-mixed-export-dirty":
            (child / "asset.txt").write_bytes(b"user edit outside both trees")
        elif case == "receipt-before-mixed-export-untracked":
            (child / "extra.txt").write_bytes(b"user untracked edit")
        elif case == "receipt-before-mixed-export-pure":
            git(child, "restore", f"--source={new}", "--worktree", "--", "variant.txt")
    assert (child / "variant.txt").is_file(), case
    if case == "receipt-before-mixed-export-missing":
        (child / "variant.txt").unlink()
    elif case == "receipt-before-mixed-export-case-spelling":
        file = child / "fresh/new.txt"
        alternate = file.with_name("fixture-spelling.tmp")
        file.rename(alternate)
        alternate.rename(file.with_name("NEW.TXT"))
    parent = root if case == "receipt-before-mixed-export-inside" else root.parent
    destination = parent / (root.name + "-destination")
    destination.mkdir(mode=0o700, exist_ok=True)
    output = destination / "godot-kotlin-mixed-submodule-files.zip"
    if case == "receipt-before-mixed-export-existing":
        output.write_bytes(b"existing user's archive")
    if split_fixture:
        git(child, "update-index", "--split-index")
        name = git(child, "rev-parse", "--shared-index-path").strip()
        assert name, case
        shard = (child / name).resolve()
        shard_identity = shard.stat().st_ino
        shard_bytes = shard.read_bytes()
        shards = set(admins[2].glob("sharedindex.*"))
        if case.endswith("-late"):
            incoming = admins[2] / "late-shard-fixture"
            incoming.write_bytes(shard_bytes)
            payload.update(late_export_shard=str(incoming), live_export_shard=str(shard))
    before = git_snapshot()
    old_receipt = receipt.read_bytes()
    env = dict(options)
    env.pop("GODOT_KOTLIN_VCS_SWITCH_WORKTREE_ROOT")
    payload.update(receipt_phase="export-mixed", record_name=receipt.name, export_path=str(destination),
                   expected_receipt="", differing_paths=differing_paths or staged_fixture, staged_fixture=staged_fixture,
                   late_index=late_index, late_index_path=str(index_path), late_asset=base64.b64encode(b"before\x00").decode(),
                   late_variant=base64.b64encode(b"target second side\x00").decode())
    (root / "submodule-checkout.json").write_text(json.dumps(payload))
    checked = run(engine, root, "--editor", launch_options=env, timeout=90)
    assert f"case={case} phase=export-mixed cleanup=true ok=true" in checked["output"] and "ERROR:" not in checked["output"], case
    assert git_snapshot() == before and receipt.read_bytes() == old_receipt, case
    if split_fixture:
        assert shard.read_bytes() == shard_bytes and set(admins[2].glob("sharedindex.*")) == shards, case
        assert (shard.stat().st_ino != shard_identity) == case.endswith("-late"), case
    exported = case.endswith(("-original", "-target"))
    files = {}
    staged = {}
    archive_sha256 = None
    if exported:
        with ZipFile(output) as archive:
            expected_members = ["files/asset.txt", "files/variant.txt", "manifest.json"]
            overlay = ("fresh/new.txt", "target") if new_shape else ("retired/old.txt", "original")
            path_set = differing_paths or staged_fixture
            if path_set:
                expected_members.append("files/" + overlay[0])
            staged_oids = {}
            for row in git(child, "ls-files", "--stage").splitlines():
                fields, path = row.split("\t", 1)
                staged_oids[path] = fields.split()[1]
                expected_members.append("staged/" + path)
            assert sorted(archive.namelist()) == sorted(expected_members), case
            manifest = json.loads(archive.read("manifest.json"))
            assert manifest["schema"] == "godot-kotlin-mixed-submodule-files-v2", case
            assert manifest["receipt"] == receipt.name and manifest["index_sha256"] == hashlib.sha256(index_path.read_bytes()).hexdigest()
            if split_fixture:
                assert manifest["shared_index_sha256"] == {shard.name: hashlib.sha256(shard_bytes).hexdigest()}, case
            else:
                assert "shared_index_sha256" not in manifest, case
            assert manifest["submodule"] == payload["paths"][0] and manifest["original"] == old and manifest["target"] == new
            assert manifest["head"] == (new if case.endswith("-target") else old)
            expected_files = [("asset.txt", "target"), ("variant.txt", "original")]
            if staged_fixture:
                expected_files = [(path, "target" if staged_target else "original") for path, _ in expected_files]
            if path_set:
                expected_files.append(overlay)
            for path, side in expected_files:
                data = archive.read("files/" + path)
                assert data == (child / path).read_bytes()
                files[path] = {"side": side, "sha256": hashlib.sha256(data).hexdigest()}
            if path_set:
                absent = "retired/old.txt" if new_shape else "fresh/new.txt"
                assert not (child / absent).exists()
                files[absent] = {"side": "target" if new_shape else "original", "sha256": None, "present": False}
                staged["fresh/new.txt"] = {"side": "original", "sha256": None, "present": False}
            for path, oid in staged_oids.items():
                content = archive.read("staged/" + path)
                assert content == git(child, "cat-file", "blob", oid).encode(), case
                side = "target" if staged_fixture and path == "asset.txt" else "original"
                staged[path] = {"side": side, "mode": "100644", "object": oid, "sha256": hashlib.sha256(content).hexdigest()}
            assert manifest["staged"] == staged, case
            assert manifest["files"] == files
        assert list(destination.iterdir()) == [output], case
        archive_sha256 = hashlib.sha256(output.read_bytes()).hexdigest()
        if split_fixture:
            print(f"VCS_MIXED_EXPORT_SPLIT_ARCHIVE case={case} sha256={archive_sha256}", flush=True)
    elif case == "receipt-before-mixed-export-existing":
        assert output.read_bytes() == b"existing user's archive" and list(destination.iterdir()) == [output], case
    else:
        assert not list(destination.iterdir()), case
    if case == "receipt-before-mixed-export-untracked":
        assert (child / "extra.txt").read_bytes() == b"user untracked edit", case
    return {"interrupted_exit": -9, "editor_exit": checked["exit"], "exported": exported, "files": files, "staged": staged,
            "git_checkout_preserved": True, "write_grant_required": False, "archive_sha256": archive_sha256,
            "same_split_shard_bytes": split_fixture, "late_shard_replaced_by_fixture": split_fixture and case.endswith("-late")}


STRUCTURAL_ORIGINAL = {
    "reshape": b"original shape file\x00",
    "flatten/deep/first.bin": b"original nested leaf\x00",
    "flatten/second.bin": b"original second leaf\x00",
}
STRUCTURAL_TARGET = {
    "reshape/deep/first.bin": b"target nested leaf\x00",
    "reshape/second.bin": b"target second leaf\x00",
    "flatten": b"target flattened file\x00",
}

STRUCTURAL_EXTRA_ORIGINAL = {"tail-shape": b"third original shape file\x00"}
STRUCTURAL_EXTRA_TARGET = {"tail-shape/deep/leaf.bin": b"third target shape leaf\x00"}
STRUCTURAL_VAULT_ORIGINAL = {"vault/side.bin": b"fourth original shape leaf\x00"}
STRUCTURAL_VAULT_TARGET = {"vault": b"fourth target shape file\x00"}

STRUCTURAL_PARTIAL_PAIR_ORIGINAL = {
    **STRUCTURAL_EXTRA_ORIGINAL,
    **STRUCTURAL_VAULT_ORIGINAL,
    "vault/keep.bin": b"preserved original vault witness\x00",
}
STRUCTURAL_PARTIAL_PAIR_TARGET = {
    **STRUCTURAL_EXTRA_TARGET,
    **STRUCTURAL_VAULT_TARGET,
    "tail-shape/deep/keep.bin": b"preserved target tail witness\x00",
}

STRUCTURAL_PARENT_CHAINS = {"reshape": "levels/arena", "flatten": "prefabs/source"}


def nested_structural_path(path):
    return STRUCTURAL_PARENT_CHAINS[path.partition("/")[0]] + "/" + path


def nested_structural_fixture(contents, review):
    result = {nested_structural_path(path): data for path, data in contents.items()}
    if review:
        for path, value in contents.items():
            stem, sep, rest = path.partition("/")
            result[nested_structural_path(stem) + "-second" + sep + rest] = value
    return result


SHARED_ANCESTOR_ORIGINAL = {
    "levels/witness.bin": b"recorded outside sibling\x00",
    "levels/arena/notes/deep/first.bin": b"original ordinary leaf\x00",
    "levels/arena/notes/second.bin": b"shared ordinary leaf\x00",
}
SHARED_ANCESTOR_TARGET = {
    **SHARED_ANCESTOR_ORIGINAL,
    "levels/arena/notes/deep/first.bin": b"target ordinary leaf\x00",
}


STRUCTURAL_NEIGHBOR = {
    "neighbor/deep/first.bin": b"original ordinary first leaf\x00",
    "neighbor/deep/second.bin": b"shared ordinary second leaf\x00",
    "neighbor/keep.bin": b"shared ordinary sibling\x00",
}
STRUCTURAL_NEIGHBOR_TARGET = {
    **STRUCTURAL_NEIGHBOR,
    "neighbor/deep/first.bin": b"target ordinary first leaf\x00",
}


STRUCTURAL_TRUSTED_SECOND_PARENT = {
    "neighbor/sibling/first.bin": b"original ordinary second-parent leaf\x00",
    "neighbor/sibling/witness.bin": b"unchanged tracked second-parent witness\x00",
}
STRUCTURAL_TRUSTED_SECOND_PARENT_TARGET = {
    **STRUCTURAL_TRUSTED_SECOND_PARENT,
    "neighbor/sibling/first.bin": b"target ordinary second-parent leaf\x00",
}



ORDINARY_DIRECTORY_ORIGINAL = {
    "records/witness.bin": b"recorded witness of existing parent\x00",
    "records/notes/deep/step.bin": b"original ordinary deep leaf\x00",
    "records/notes/summary.bin": b"shared ordinary summary\x00",
}
ORDINARY_DIRECTORY_TARGET = {
    **ORDINARY_DIRECTORY_ORIGINAL,
    "records/notes/deep/step.bin": b"target ordinary deep leaf\x00",
}


def structural_interior_files(directory, count):
    return {f"{directory}/deep/leaf-{index:02}.bin": f"tracked leaf {index}\0".encode()
            for index in range(count - 1)}


def verify_missing_submodule_structural_slot(engine, root, payload, child, admin, git_snapshot, options, receipt):
    case = payload["case"]
    kind = case.removeprefix("receipt-before-absent-structural-")
    reverse = kind.startswith("reverse")
    leaf_destination = "-leaf" in kind
    interior_subtree = "-interior" in kind
    prerequisite_first = "-prerequisite-" in kind
    neighboring = "-neighbor-" in kind
    opposite = "-opposite-" in kind
    partial_pair = "-partial-pair-opposite-" in kind
    whole_partial = "-whole-partial-pair-opposite-" in kind
    mixed_partial_ordinary = "-partial-pair-opposite-mixed-ordinary-dir-" in kind
    partial_opposite = "-partial-opposite-" in kind or partial_pair
    ordinary_directory = "-ordinary-dir-" in kind
    ordinary_directory_after_file = "-file-ordinary-dir-" in kind
    multiple_opposite = "-multi-opposite-" in kind
    multiple_missing = "-multi-missing-" in kind
    trusted_leaf = "-trusted-ordinary-" in kind or ordinary_directory_after_file or mixed_partial_ordinary
    trusted_batch = "-trusted-ordinary-batch-" in kind
    parent_chain = "-parent-chain-" in kind
    chain_review = "-parent-chain-review-" in kind
    shared_ancestor = "-parent-chain-ordinary-" in kind
    file_shape = parent_chain and "-file-shape" in kind
    file_destination = not parent_chain and (
        kind.endswith("-file") or leaf_destination or "-neighbor-file" in kind or "-opposite-file-" in kind)
    old, new = payload["current"], payload["target"]
    desired, other = (old, new) if reverse else (new, old)
    if reverse:
        git(child, "update-ref", "--no-deref", "-m", "fixture published HEAD", "HEAD", new, old)
    git(child, "read-tree", "--reset", "-u", desired)
    git(child, "restore", "--staged", f"--source={other}", "--", "asset.txt")
    assert git(child, "diff", "--cached", "--name-only", old).strip(), case
    assert git(child, "diff", "--cached", "--name-only", new).strip(), case
    expected_tree = STRUCTURAL_ORIGINAL if reverse else STRUCTURAL_TARGET
    if multiple_opposite or multiple_missing:
        expected_tree = expected_tree | (STRUCTURAL_EXTRA_ORIGINAL if reverse else STRUCTURAL_EXTRA_TARGET)
    if multiple_missing:
        expected_tree = expected_tree | (STRUCTURAL_VAULT_ORIGINAL if reverse else STRUCTURAL_VAULT_TARGET)
    if partial_pair:
        expected_tree |= STRUCTURAL_PARTIAL_PAIR_ORIGINAL if reverse else STRUCTURAL_PARTIAL_PAIR_TARGET
    if parent_chain:
        expected_tree = nested_structural_fixture(expected_tree, chain_review)
        if shared_ancestor:
            expected_tree |= SHARED_ANCESTOR_ORIGINAL if reverse else SHARED_ANCESTOR_TARGET
            if kind.endswith("-one-sided"):
                expected_tree["levels/arena/notes/target-only.bin"] = b"only present in target\x00"

    if ordinary_directory:
        expected_tree |= ORDINARY_DIRECTORY_ORIGINAL if reverse else ORDINARY_DIRECTORY_TARGET
    directory = "flatten" if reverse else "reshape"
    if "-interior-large" in kind:
        expected_tree = expected_tree | structural_interior_files(directory, 32)
    if neighboring:
        expected_tree = expected_tree | (STRUCTURAL_NEIGHBOR if reverse else STRUCTURAL_NEIGHBOR_TARGET) | {
            "asset.txt": b"before\x00" if reverse else b"after\x00"}
        stem = "asset.txt" if file_destination else "neighbor/deep"
    elif parent_chain:
        slot = ("reshape" if reverse else "flatten") if file_shape else directory
        nested_slot = nested_structural_path(slot)
        stem = nested_slot.rpartition("/")[0] if "-inner-" in kind else nested_slot.partition("/")[0]
    elif whole_partial:
        stem = "tail-shape" if reverse else "vault"
    elif leaf_destination:
        stem = directory + ("/deep/first.bin" if kind.endswith("-parent-replaced") or kind.endswith("-missing-parent") else "/second.bin")
    elif interior_subtree:
        stem = directory + "/deep"
    else:
        stem = ("reshape" if reverse else "flatten") if file_destination else directory
    expected = {path: data for path, data in expected_tree.items() if path == stem or path.startswith(stem + "/")}
    actual = child / stem
    if kind == "forward-leaf-missing-parent":
        actual.unlink()
        actual.parent.rmdir()
    elif file_destination:
        actual.unlink()
        if kind == "forward-leaf-edited":
            (child / directory / "deep/first.bin").write_bytes(b"user edit in structural directory")
    elif kind == "forward-partial":
        (actual / "second.bin").unlink()
    elif kind == "forward-other-shape":
        git(child, "restore", f"--source={other}", "--worktree", "--", directory)
    else:
        shutil.rmtree(actual)
        if kind in ("forward-interior-edited", "forward-interior-large-edited"):
            (child / directory / "second.bin").write_bytes(b"user edit in structural directory")
        if kind.endswith("-scattered") and not trusted_leaf:
            (child / "variant.txt").unlink()
    foreign_directory = None
    if partial_opposite and kind.endswith("-destination-extra"):
        other_root = ("vault" if reverse else "tail-shape") if partial_pair else directory
        foreign_directory = child / other_root / "user-empty"
        foreign_directory.mkdir()
        foreign_inode = foreign_directory.stat().st_ino
    if shared_ancestor and kind.endswith("-no-witness"):
        (child / "levels/witness.bin").unlink()
    if kind == "forward-neighbor-file-structural-edited":
        (child / directory / "deep/first.bin").write_bytes(b"unrecorded change in structural slot")
    if kind == "forward-neighbor-file-structural-absent":
        shutil.rmtree(child / directory)
    if kind == "forward-hidden":
        git(child, "update-index", "--skip-worktree", "--", "asset.txt")
    if kind == "forward-untracked":
        (child / "user-ordinary.txt").write_bytes(b"user kept")
    independent = None
    independent_files = {}
    if prerequisite_first:
        independent = "asset.txt" if file_destination else "ahead"
        if file_destination:
            independent_files = {independent: (child / independent).read_bytes()}
            (child / independent).unlink()
        else:
            independent_files = {path.relative_to(child).as_posix(): path.read_bytes()
                                 for path in (child / independent).rglob("*") if path.is_file()}
            shutil.rmtree(child / independent)
        assert independent < stem and independent_files, case
    index = admin / "index"
    opposite_paths = []
    next_missing = None
    next_is_file = not file_destination
    if partial_pair:
        next_missing = "vault/side.bin" if reverse else "tail-shape/deep/leaf.bin"
        next_is_file = True
        second_target = child / next_missing
        second_target.unlink()
        second_parent = second_target.parent.stat()
        second_parent_identity = second_parent.st_dev, second_parent.st_ino
        if whole_partial:
            first_partial = directory + "/second.bin"
            first_target = child / first_partial
            first_target.unlink()
            first_parent = first_target.parent.stat()
            first_parent_identity = first_parent.st_dev, first_parent.st_ino
        elif mixed_partial_ordinary:
            first_partial = next_missing
            first_target = second_target
            first_parent_identity = second_parent_identity
    if ordinary_directory:
        next_missing = "records/notes"
        next_is_file = False
        shutil.rmtree(child / next_missing)
        ordinary_parent = (child / "records").stat()
        ordinary_identity = (ordinary_parent.st_dev, ordinary_parent.st_ino)
        if kind.endswith("-no-witness"):
            (child / "records/witness.bin").unlink()
    if opposite:
        opposite_root = directory if file_destination or file_shape else ("reshape" if reverse else "flatten")
        if partial_opposite:
            opposite_root = "reshape" if reverse else "flatten"
        if parent_chain:
            opposite_root = nested_structural_path(opposite_root)
        opposite_paths = [opposite_root, "tail-shape"] if multiple_opposite else [opposite_root]
        if multiple_missing:
            next_missing = opposite_root
            opposite_paths = ["tail-shape"] if "-single-" in kind else ["tail-shape", "vault"]
            if "-same-" in kind:
                next_is_file = file_destination
                next_missing = "tail-shape" if reverse == file_destination else "vault"
                opposite_paths = sorted({opposite_root, "tail-shape", "vault"} - {next_missing})
            next_path = child / next_missing
            if next_is_file:
                next_path.unlink()
            else:
                shutil.rmtree(next_path)
        git(child, "restore", f"--source={other}", "--worktree", "--", *opposite_paths)
        if not multiple_missing:
            assert (child / opposite_root).is_file() == ((file_destination or file_shape) and not partial_opposite), case
        if kind.endswith("-edited"):
            edited = child / opposite_paths[-1]
            if edited.is_dir():
                edited = next(path for path in edited.rglob("*") if path.is_file())
            edited.write_bytes(b"user edit to opposite-side file")
        if kind.endswith("-foreign"):
            foreign = next(child / path for path in opposite_paths if (child / path).is_dir())
            (foreign / "untracked-empty").mkdir()
    ordinary_leaves = {}
    if trusted_leaf:
        ordinary_tree = STRUCTURAL_NEIGHBOR if reverse else STRUCTURAL_NEIGHBOR_TARGET
        ordinary_leaf = "solo/only.bin" if kind.endswith("-unbound") else "neighbor/deep/first.bin"
        ordinary_paths = [ordinary_leaf]
        if trusted_batch:
            ordinary_tree = ordinary_tree | (STRUCTURAL_TRUSTED_SECOND_PARENT if reverse else STRUCTURAL_TRUSTED_SECOND_PARENT_TARGET)
            ordinary_paths.append("neighbor/sibling/first.bin")
        for path in ordinary_paths:
            actual_leaf = child / path
            content = actual_leaf.read_bytes()
            if path in ordinary_tree:
                assert content == ordinary_tree[path], case
            actual_leaf.unlink()
            parent = actual_leaf.parent.stat()
            ordinary_leaves[path] = (content, (parent.st_dev, parent.st_ino))
        if kind.endswith("-scattered"):
            (child / "neighbor/keep.bin").unlink()
        if kind.endswith("-unknown"):
            (child / "neighbor/deep/second.bin").write_bytes(b"unrecorded sibling bytes")
        if kind.endswith("-no-second-witness"):
            (child / "neighbor/sibling/witness.bin").unlink()
    stage = index.read_bytes(), index.stat().st_ino
    witness = receipt.read_bytes()
    head_paths = (admin / "HEAD", admin / "logs/HEAD")
    head_state = [(path.read_bytes(), path.stat().st_ino) for path in head_paths]
    is_positive = prerequisite_first or (opposite and kind.endswith(("-file", "-directory", "-file-shape", "-directory-shape"))) or kind in (
                           "forward-directory", "reverse-directory", "forward-file", "reverse-file",
                           "forward-leaf", "reverse-leaf", "forward-interior", "reverse-interior",
                           "forward-interior-large", "reverse-interior-large",
                           "forward-neighbor-file", "reverse-neighbor-file",
                           "forward-neighbor-directory", "reverse-neighbor-directory")
    late = kind.endswith(("-late", "-parent-replaced"))
    phase = "recover-" + ("original" if reverse else "target") + ("-file" if file_destination else "-directory")
    payload.update(receipt_phase=phase, record_name=receipt.name, expected_receipt="", missing_file=stem, missing_directory=stem,
                   expected_file_count=len(expected), restore_original_file=reverse, restore_original_directory=reverse,
                   mixed_staging=True, expect_leaf_mixed_staging=leaf_destination or neighboring,
                   recovery_refused_at_preview=not is_positive and not late,
                   recover_more_missing=int(prerequisite_first and file_destination))
    late_path = None
    if opposite and (is_positive or late):
        label = "Restore Interrupted Submodule Original File" if reverse else "Complete Interrupted Submodule Target File"
        if len(opposite_paths) > 1:
            pending = f"2 verified file/directory replacements remain. Run {label} to review {opposite_paths[0]} next."
        else:
            pending = f"Verified file/directory replacement remains at {opposite_paths[0]}. Run {label}"
        payload["expect_leaf_mixed_staging"] = True
        if multiple_missing or trusted_leaf or ordinary_directory or partial_pair:
            title = "Original" if reverse else "Target"
            next_label = f"Recover Missing Submodule {title} File"
            file_follow_up = (f"2 verified missing files remain under existing parents. Run {next_label}."
                              if trusted_batch else f"1 verified missing file remains under an existing parent. Run {next_label}.")
            if whole_partial:
                follow_up = f"2 verified missing files remain under existing parents. Run Recover Missing Submodule {title} File."
            elif mixed_partial_ordinary:
                follow_up = file_follow_up
            elif ordinary_directory_after_file:
                follow_up = f"1 verified missing directory remains. Run Recover Missing Submodule {title} Directory to review the next subtree."
            elif ordinary_directory:
                follow_up = "1 verified missing directory remains. Run this action again to review the next subtree."
            elif not multiple_missing:
                follow_up = file_follow_up
            elif next_is_file:
                next_label = f"Recover Missing Submodule {title} File"
                follow_up = (f"2 verified missing files remain under existing parents. Run {next_label}."
                             if trusted_leaf else file_follow_up)
            elif file_destination:
                next_label = f"Recover Missing Submodule {title} Directory"
                follow_up = f"1 verified missing directory remains. Run {next_label} to review the next subtree."
            else:
                follow_up = "1 verified missing directory remains. Run this action again to review the next subtree."
            payload.update(follow_up_recovery=follow_up, require_no_structural_follow_up=True)
        else:
            payload["pending_structural"] = pending
        payload["refuse_file_below_missing_parent"] = file_shape and is_positive
        if (chain_review or shared_ancestor) and kind.endswith("-parent-replaced"):
            payload["late_ancestor_identity"] = True
            if shared_ancestor:
                payload["late_ancestor_witness"] = "witness.bin"
        if late and trusted_leaf and kind.endswith("-parent-replaced"):
            payload["late_trusted_parent"] = ordinary_leaf.rpartition("/")[0]
        elif late and ordinary_directory:
            payload["late_recovery_directory"] = next_missing
        elif late and partial_pair:
            payload["late_partial_file"] = next_missing
        elif late and not parent_chain and not partial_opposite:
            late_path = "neighbor/deep/second.bin" if trusted_leaf else opposite_paths[-1]
            if (child / late_path).is_dir():
                late_path = next(path.relative_to(child).as_posix() for path in (child / late_path).rglob("*") if path.is_file())
            payload["late_opposite_file"] = late_path
    if prerequisite_first and not file_destination:
        payload["follow_up_recovery"] = "1 verified missing directory remains."
    (root / "submodule-checkout.json").write_text(json.dumps(payload))
    before = git_snapshot()
    def custody():
        return {path.relative_to(child).as_posix(): (path.lstat().st_ino, path.read_bytes())
                for path in child.rglob("*") if path.is_file()}
    unaffected = custody()
    ancestor_identity = ((actual.parent.lstat().st_dev, actual.parent.lstat().st_ino) if parent_chain else None)
    opposite_directories = {path: (path.stat().st_dev, path.stat().st_ino) for slot in opposite_paths
                            for path in [child / slot, *(child / slot).rglob("*")] if path.is_dir()}
    preserved_directory = leaf_destination or interior_subtree or (neighboring and (child / directory).is_dir())
    parent_inode = (child / directory).lstat().st_ino if preserved_directory else None
    neighbor_parent_inode = actual.parent.lstat().st_ino if neighboring else None
    checked = run(engine, root, "--editor", write=True, launch_options=options, timeout=90)
    assert f"case={case} phase={phase} cleanup=true ok=true" in checked["output"] and "ERROR:" not in checked["output"], case
    after = git_snapshot()
    assert before[1:] == after[1:] and receipt.read_bytes() == witness, case
    assert (index.read_bytes(), index.stat().st_ino) == stage, case
    assert [(path.read_bytes(), path.stat().st_ino) for path in head_paths] == head_state, case
    if parent_chain:
        assert (actual.parent.lstat().st_dev, actual.parent.lstat().st_ino) == ancestor_identity, case
    if neighboring:
        assert actual.parent.lstat().st_ino == neighbor_parent_inode, case
    for path, (_, parent_identity) in ordinary_leaves.items():
        assert not (child / path).exists(), case
        parent = (child / path).parent.stat()
        assert (parent.st_dev, parent.st_ino) == parent_identity, case
    observed = custody()
    assert all(observed.get(path) == item for path, item in unaffected.items() if path != late_path), case
    assert all((path.stat().st_dev, path.stat().st_ino) == identity
               for path, identity in opposite_directories.items()), case
    if is_positive:
        assert (actual.is_file() if file_destination else actual.is_dir()), case
        assert set(observed) - set(unaffected) == set(expected), case
        if preserved_directory:
            assert (child / directory).lstat().st_ino == parent_inode, case
        assert {path: observed[path][1] for path in expected} == expected, case
    elif opposite and late:
        assert before == after and set(observed) == set(unaffected), case
        if late_path is not None:
            assert observed[late_path] == (unaffected[late_path][0], b"user edit after structural preview"), case
    else:
        assert before == after and observed == unaffected, case
    if ordinary_directory:
        parent = (child / "records").stat()
        assert (parent.st_dev, parent.st_ino) == ordinary_identity and not (child / next_missing).exists(), case
    if foreign_directory is not None:
        assert foreign_directory.stat().st_ino == foreign_inode and not list(foreign_directory.iterdir()), case
    result = {"editor_exit": checked["exit"], "recovered": is_positive, "protected_index_refs_and_receipt": True,
              "protected_unaffected_files": True, "published_paths": sorted(expected) if is_positive else []}
    if partial_opposite:
        result.update(protected_partial_root=directory, protected_foreign_directory=foreign_directory is not None)
    if partial_pair:
        parent = second_target.parent.stat()
        assert (parent.st_dev, parent.st_ino) == second_parent_identity and not second_target.exists(), case
    if parent_chain:
        result.update(recovered_ancestor=stem if is_positive else None, protected_existing_ancestor=True)
        if shared_ancestor:
            result["ordinary_files_published_with_structure"] = sorted(
                path for path in expected if "/notes/" in path
            ) if is_positive else []
    if whole_partial or mixed_partial_ordinary:
        parent = first_target.parent.stat()
        assert (parent.st_dev, parent.st_ino) == first_parent_identity and not first_target.exists(), case
        if is_positive:
            follow_up = (f"1 verified missing directory remains. Run Recover Missing Submodule {title} Directory to review the next subtree."
                         if mixed_partial_ordinary else file_follow_up)
            payload.update(missing_file=first_partial, follow_up_recovery=follow_up)
            (root / "submodule-checkout.json").write_text(json.dumps(payload))
            resumed = run(engine, root, "--editor", write=True, launch_options=options, timeout=90)
            assert f"case={case} phase={phase} cleanup=true ok=true" in resumed["output"], case
            assert "ERROR:" not in resumed["output"], case
            assert git_snapshot()[1:] == before[1:] and receipt.read_bytes() == witness, case
            assert (index.read_bytes(), index.stat().st_ino) == stage, case
            assert [(path.read_bytes(), path.stat().st_ino) for path in head_paths] == head_state, case
            parent = first_target.parent.stat()
            assert (parent.st_dev, parent.st_ino) == first_parent_identity, case
            restored = custody()
            assert all(restored.get(path) == data for path, data in observed.items()), case
            assert set(restored) - set(observed) == {first_partial}, case
            assert restored[first_partial][1] == expected_tree[first_partial], case
            observed = restored
            result.update(first_partial_leaf=first_partial, first_partial_exit=resumed["exit"],
                          protected_first_partial_parent=True)
    if next_missing is not None and is_positive:
        assert not (child / next_missing).exists(), case
        payload.pop("follow_up_recovery")
        payload.pop("require_no_structural_follow_up")
        follow_up_paths = {path: data for path, data in expected_tree.items()
                           if path == next_missing or path.startswith(next_missing + "/")}
        payload.update(receipt_phase=phase.rsplit("-", 1)[0] + ("-file" if next_is_file else "-directory"),
                       missing_file=next_missing, missing_directory=next_missing, expected_file_count=len(follow_up_paths))
        if trusted_leaf:
            payload.update(follow_up_recovery=file_follow_up, require_no_structural_follow_up=True)
        else:
            payload["pending_structural"] = pending
        (root / "submodule-checkout.json").write_text(json.dumps(payload))
        resumed = run(engine, root, "--editor", write=True, launch_options=options, timeout=90)
        assert f"case={case} phase={payload['receipt_phase']} cleanup=true ok=true" in resumed["output"], case
        assert "ERROR:" not in resumed["output"], case
        assert git_snapshot()[1:] == before[1:] and receipt.read_bytes() == witness, case
        assert (index.read_bytes(), index.stat().st_ino) == stage, case
        assert [(path.read_bytes(), path.stat().st_ino) for path in head_paths] == head_state, case
        restored = custody()
        assert all(restored.get(path) == data for path, data in observed.items()), case
        assert set(restored) - set(observed) == set(follow_up_paths), case
        assert {path: restored[path][1] for path in follow_up_paths} == follow_up_paths, case
        assert all((path.stat().st_dev, path.stat().st_ino) == identity
                   for path, identity in opposite_directories.items()), case
        observed = restored
        result.update(follow_up_exit=resumed["exit"], follow_up_published_paths=sorted(follow_up_paths))
        if partial_pair:
            parent = second_target.parent.stat()
            assert (parent.st_dev, parent.st_ino) == second_parent_identity, case
            result.update(protected_second_partial_parent=True)
        if ordinary_directory:
            parent = (child / "records").stat()
            assert (parent.st_dev, parent.st_ino) == ordinary_identity, case
            result.update(ordinary_directory_recovered=next_missing, preserved_ordinary_parent=True)
    if ordinary_leaves and is_positive:
        payload.pop("follow_up_recovery")
        payload.pop("require_no_structural_follow_up")
        completed_leaves = {}
        for step, (path, (content, parent_identity)) in enumerate(ordinary_leaves.items(), 1):
            assert not (child / path).exists(), case
            remaining = len(ordinary_leaves) - step
            payload.update(receipt_phase=phase.rsplit("-", 1)[0] + "-file", missing_file=path,
                           recover_more_missing=0)
            if remaining:
                payload.update(require_no_structural_follow_up=True,
                               follow_up_recovery=f"1 verified missing file remains under an existing parent. Run Recover Missing Submodule {title} File.")
            else:
                payload.pop("follow_up_recovery", None)
                payload.pop("require_no_structural_follow_up", None)
                payload["pending_structural"] = pending
            late_other_parent = step == 1 and "-late-other-parent-" in kind
            if late_other_parent:
                payload["late_trusted_parent"] = list(ordinary_leaves)[-1].rpartition("/")[0]
            (root / "submodule-checkout.json").write_text(json.dumps(payload))
            resumed = run(engine, root, "--editor", write=True, launch_options=options, timeout=90)
            assert f"case={case} phase={payload['receipt_phase']} cleanup=true ok=true" in resumed["output"], case
            assert "ERROR:" not in resumed["output"], case
            assert git_snapshot()[1:] == before[1:] and receipt.read_bytes() == witness, case
            assert (index.read_bytes(), index.stat().st_ino) == stage, case
            assert [(path.read_bytes(), path.stat().st_ino) for path in head_paths] == head_state, case
            restored = custody()
            for trusted_path, (_, trusted_parent_identity) in ordinary_leaves.items():
                parent = (child / trusted_path).parent.stat()
                assert (parent.st_dev, parent.st_ino) == trusted_parent_identity, case
            assert all((path.stat().st_dev, path.stat().st_ino) == identity
                       for path, identity in opposite_directories.items()), case
            if late_other_parent:
                assert observed == restored, case
                return {**result, "refused_late_other_parent": True, "protected_ordinary_parents": True}
            assert all(restored.get(item) == data for item, data in observed.items()), case
            assert set(restored) - set(observed) == {path} and restored[path][1] == content, case
            observed = restored
            completed_leaves[path] = resumed["exit"]
        if trusted_batch:
            result.update(ordinary_leaves=completed_leaves, protected_ordinary_parents=True)
        else:
            [(path, exit_code)] = completed_leaves.items()
            result.update(ordinary_leaf_exit=exit_code, ordinary_leaf=path, protected_ordinary_parent=True)
    if opposite and is_positive:
        exchanges = {}
        for step, slot in enumerate(opposite_paths, 1):
            archives = set(admin.glob("kotlin-submodule-structure-*"))
            opposite_inode = (child / slot).lstat().st_ino
            payload.update(receipt_phase="complete-original-file" if reverse else "complete-target-file",
                           reverse_mixed_file=reverse, mixed_next_file=slot, structural_recovery=True,
                           mixed_stage_preserved=True, mixed_remaining=len(opposite_paths) - step)
            (root / "submodule-checkout.json").write_text(json.dumps(payload))
            resumed = run(engine, root, "--editor", write=True, launch_options=options, timeout=90)
            assert f"case={case} phase={payload['receipt_phase']} cleanup=true ok=true" in resumed["output"], case
            assert "ERROR:" not in resumed["output"], case
            [archive] = set(admin.glob("kotlin-submodule-structure-*")) - archives
            retained = archive / "retained"
            assert retained.lstat().st_ino == opposite_inode, case
            prefix = slot + "/"
            retained_paths = [retained, *retained.rglob("*")]
            assert {slot if path == retained else prefix + path.relative_to(retained).as_posix():
                    (path.lstat().st_ino, path.read_bytes()) for path in retained_paths if path.is_file()} == {
                        path: data for path, data in unaffected.items() if path == slot or path.startswith(prefix)}, case
            assert {child / slot / path.relative_to(retained): (path.stat().st_dev, path.stat().st_ino)
                    for path in retained_paths if path.is_dir()} == {
                        path: identity for path, identity in opposite_directories.items()
                        if path == child / slot or child / slot in path.parents}, case
            finished = custody()
            assert {path: data for path, data in finished.items() if path != slot and not path.startswith(prefix)} == {
                path: data for path, data in observed.items() if path != slot and not path.startswith(prefix)}, case
            assert {path: data[1] for path, data in finished.items() if path == slot or path.startswith(prefix)} == {
                path: data for path, data in expected_tree.items() if path == slot or path.startswith(prefix)}, case
            assert git_snapshot()[1:] == before[1:] and receipt.read_bytes() == witness, case
            assert (index.read_bytes(), index.stat().st_ino) == stage, case
            assert [(path.read_bytes(), path.stat().st_ino) for path in head_paths] == head_state, case
            if parent_chain:
                assert (actual.parent.lstat().st_dev, actual.parent.lstat().st_ino) == ancestor_identity, case
            observed = finished
            exchanges[slot] = resumed["exit"]
        result.update(retained_opposite_slots=exchanges, protected_opposite_directory_identities=True)
    if prerequisite_first:
        assert not (child / independent).exists(), case
        payload.update(missing_file=independent, missing_directory=independent, expected_file_count=len(independent_files),
                       expect_leaf_mixed_staging=True, recover_more_missing=0)
        payload.pop("follow_up_recovery", None)
        (root / "submodule-checkout.json").write_text(json.dumps(payload))
        resumed = run(engine, root, "--editor", write=True, launch_options=options, timeout=90)
        assert f"case={case} phase={phase} cleanup=true ok=true" in resumed["output"] and "ERROR:" not in resumed["output"], case
        restored = custody()
        assert all(restored.get(path) == item for path, item in observed.items()), case
        assert set(restored) - set(observed) == set(independent_files), case
        assert {path: restored[path][1] for path in independent_files} == independent_files, case
        assert git_snapshot()[1:] == before[1:] and receipt.read_bytes() == witness, case
        assert (index.read_bytes(), index.stat().st_ino) == stage, case
        result.update(resumed_exit=resumed["exit"], independent_paths=sorted(independent_files))
    return result


def verify_archived_empty_structural_directory(engine, root, payload, child, admin, git_snapshot, options,
                                               receipt, reverse, completed):
    case = payload["case"]
    side = "original" if reverse else "target"
    stem = "flatten" if reverse else "reshape"
    directory = child / stem
    deep = directory / "deep"
    archive = next(path for path in sorted(admin.glob("kotlin-submodule-structure-*"))
                   if json.loads((path / "record.json").read_text())["path"] == stem)
    record = archive / "record.json"
    proof = json.loads(record.read_bytes())
    assert proof["prepared_directories"][stem][1] == directory.stat().st_ino and proof["destination"] == side, case
    known = {path: path.read_bytes() for path in (deep / "first.bin", directory / "second.bin")}
    ordinary = sorted(path for name in GROUPED_DIRECTORY_ROOTS for path in (child / name).glob("asset-*.bin"))
    assert len(ordinary) == len(GROUPED_DIRECTORY_ROOTS) * GROUPED_DIRECTORY_FILE_COUNT, case
    for path in (*known, *ordinary):
        path.unlink()
    if not reverse:
        deep.rmdir()
    late_proof = case.endswith("-late-proof")
    blocked = case.endswith(("-no-archive", "-moved", "-proof", "-late-user"))
    if case.endswith("-no-archive"):
        archive.rename(root.parent / "parked-valid-archive")
    elif case.endswith("-moved"):
        directory.rename(root.parent / "parked-valid-directory")
        directory.mkdir()
    elif case.endswith("-proof") and not late_proof:
        proof["prepared_files"][str((deep / "first.bin").relative_to(child))][-1] = "0" * 64
        record.write_text(json.dumps(proof))
    live_identity = directory.lstat().st_dev, directory.lstat().st_ino
    if reverse:
        deep_identity = deep.lstat().st_dev, deep.lstat().st_ino
    metadata = (admin / "index", admin / "HEAD", admin / "logs/HEAD", receipt)
    if archive.exists():
        metadata += (record, archive / "retained")
    assert all(path.is_file() for path in metadata), case

    def custody():
        return {path: (path.lstat().st_ino, path.lstat().st_mtime_ns, path.read_bytes()) for path in metadata}

    protected = custody()
    if late_proof:
        replacement = admin / "fixture-late-archive-record"
        replacement.write_bytes(record.read_bytes())
        replacement.chmod(0o600)
        payload.update(late_recovery_index=str(replacement), live_recovery_index=str(record))
        expected_record = replacement.lstat().st_ino, replacement.lstat().st_mtime_ns, replacement.read_bytes()
    before = git_snapshot()
    steps = (deep / "first.bin", directory / "second.bin") if reverse else (deep, directory / "second.bin")
    recovered = {}
    exits = []
    for index, selected in enumerate(steps):
        relative = selected.relative_to(child).as_posix()
        phase = f"recover-{side}-directory" if selected == deep else f"recover-{side}-file"
        payload.update(receipt_phase=phase, expected_receipt="", record_name=receipt.name,
                       missing_file=relative, missing_directory=relative, expected_file_count=1,
                       restore_original_directory=reverse, restore_original_file=reverse,
                       recovery_refused_at_preview=blocked and not case.endswith(("-late-user", "-late-proof")))
        if case.endswith("-no-archive"):
            payload["expected_recovery_refusal"] = "no verified remaining file"
        elif case.endswith("-moved"):
            payload["expected_recovery_refusal"] = "destination directory inode changed"
        elif case.endswith("-proof"):
            payload["expected_recovery_refusal"] = "does not match a recorded Git blob"
        if case.endswith("-late-user"):
            payload["late_partial_file"] = f"{stem}/second.bin"
        if not blocked:
            payload["follow_up_recovery"] = ("1 verified missing file remains under an existing parent." if index == 0
                                             else f"{len(ordinary)} verified missing files remain under existing parents.")
        (root / "submodule-checkout.json").write_text(json.dumps(payload))
        result = run(engine, root, "--editor", write=True, launch_options=options, timeout=90)
        assert f"case={case} phase={phase} cleanup=true ok=true" in result["output"] and "ERROR:" not in result["output"], case
        exits.append(result["exit"])
        after = git_snapshot()
        if late_proof:
            protected[record] = expected_record
        assert after[1:3] == before[1:3] and custody() == protected, case
        assert (directory.lstat().st_dev, directory.lstat().st_ino) == live_identity, case
        if reverse:
            assert (deep.lstat().st_dev, deep.lstat().st_ino) == deep_identity, case
        if blocked:
            assert after == before and not any(path.exists() for path in (*known, *ordinary)), case
            break
        leaf = deep / "first.bin" if selected == deep else selected
        assert leaf.read_bytes() == known[leaf] and not any(path.exists() for path in ordinary), case
        assert {path for path in before[0] if before[0][path] != after[0][path]} <= {leaf}, case
        recovered[leaf.relative_to(child).as_posix()] = hashlib.sha256(leaf.read_bytes()).hexdigest()
        before = after
    return {"prior_structural_exchanges": completed, "restored": recovered, "target_directory_inode": live_identity[1],
            "index_refs_objects_receipt_preserved": True, "editor_exits": exits, "interruption_exit": -9,
            "refused": blocked, "other_missing_files": len(ordinary)}


def verify_structural_submodule_completion(engine, root, payload, child, admin, git_snapshot, options, receipt, *, export_retained=False, ordinary=False):
    case = payload["case"]
    prefix = ("receipt-before-ordinary-completion-" if ordinary else
              "receipt-before-structural-retained-" if export_retained else "receipt-before-structural-completion-")
    kind = case.removeprefix(prefix)
    archived_custody = kind.startswith("custody-")
    repair_after_restore = kind == "mixed-stage-restore-repair"
    reverse = kind == "custody-reverse" or kind in ("reverse", "file", "mixed-stage-reverse", "mixed-stage-split-reverse") or repair_after_restore
    run_series = archived_custody or kind in ("forward", "reverse", "mixed-stage-forward", "mixed-stage-reverse", "mixed-stage-split",
                          "mixed-stage-split-reverse") or repair_after_restore
    old, new = payload["current"], payload["target"]
    if reverse:
        git(child, "read-tree", "--reset", "-u", new)
        if repair_after_restore:
            git(child, "read-tree", "--reset", old)
        else:
            git(child, "update-ref", "--no-deref", "-m", "fixture published HEAD", "HEAD", new, old)
        git(child, "restore", f"--source={old}", "--worktree", "--", "variant.txt")
    else:
        git(child, "restore", f"--source={new}", "--worktree", "--", "asset.txt")
    if archived_custody:
        git(child, "restore", f"--source={old if reverse else new}", "--worktree", "--", *GROUPED_DIRECTORY_ROOTS)
    mixed_staging = kind.startswith("mixed-stage-")
    late_stage_bytes = None
    shared = None
    late_shared = kind == "mixed-stage-split-late"
    corrupt_shared = kind == "mixed-stage-split-corrupt"
    if mixed_staging:
        stage = admin / "index"
        starting_index = git(child, "ls-files", "--stage")
        stage_target = not reverse or repair_after_restore
        git(child, "restore", "--staged", f"--source={new if stage_target else old}", "--", "asset.txt" if ordinary else "flatten")
        recorded_stage = git(child, "ls-files", "--stage")
        assert recorded_stage != starting_index and git(child, "diff", "--cached", "--name-only").splitlines(), case
        if ordinary:
            asset, variant = recorded_stage.splitlines()
            assert asset.split()[1] == git(child, "rev-parse", f"{new if stage_target else old}:asset.txt").strip(), case
            assert variant.split()[1] == git(child, "rev-parse", f"{old if stage_target else new}:variant.txt").strip(), case
        else:
            assert ("\tflatten\n" in recorded_stage) == stage_target and ("\treshape\n" in recorded_stage) == stage_target, case
        if kind == "mixed-stage-foreign":
            unknown = child / "foreign-stage.tmp"
            unknown.write_bytes(b"a user's unrelated staged bytes")
            oid = git(child, "hash-object", "-w", str(unknown)).strip()
            unknown.unlink()
            git(child, "update-index", "--cacheinfo", "100644", oid, "asset.txt")
        elif kind == "mixed-stage-hidden":
            git(child, "update-index", "--assume-unchanged", "--", "asset.txt")
        elif kind.startswith("mixed-stage-split"):
            git(child, "update-index", "--split-index")
            shared_name = git(child, "rev-parse", "--shared-index-path").strip()
            assert shared_name, case
            shared = (child / shared_name).resolve()
            if corrupt_shared:
                shared.write_bytes(shared.read_bytes()[:-1] + bytes([shared.read_bytes()[-1] ^ 0xff]))
            shared_bytes = shared.read_bytes()
            shared_inode = shared.stat().st_ino
            shared_mtime = shared.stat().st_mtime_ns
            if late_shared:
                late_stage = admin / "fixture-prepared-late-shared-index"
                late_stage.write_bytes(shared_bytes)
                payload.update(late_stage_file=str(late_stage), live_stage_file=str(shared))
        elif kind == "mixed-stage-late":
            original = stage.read_bytes()
            git(child, "restore", "--staged", f"--source={new}", "--", "variant.txt" if ordinary else "asset.txt")
            late_stage_bytes = stage.read_bytes()
            assert late_stage_bytes != original, case
            stage.write_bytes(original)
            late_stage = admin / "fixture-prepared-late-index"
            late_stage.write_bytes(late_stage_bytes)
            payload.update(late_stage_file=str(late_stage), live_stage_file=str(stage))
    if kind == "partial":
        (child / "flatten/deep/first.bin").unlink()
    elif kind == "untracked":
        (child / "flatten/untracked.bin").write_bytes(b"user content")
    elif kind == "edited":
        (child / "flatten/deep/first.bin").write_bytes(b"local edited bytes")
    elif kind == "locked":
        (admin / "index.lock").write_bytes(b"existing user lock")
    elif kind == "swap-boundary":
        tool = Path(options["GODOT_KOTLIN_LINKED_PULL_TOOL"]).with_name("submodule_step_receipt.py")
        source = tool.read_text()
        injection = """
_real_rename = MacFiles.rename
def _rename_after_verified_shape(self, source, source_name, destination, destination_name, operation):
    if operation == 2 and source_name == "flatten" and destination_name == "retained":
        root = os.open(source_name, DIR_FLAGS, dir_fd=source)
        try:
            nested = os.open("deep", DIR_FLAGS, dir_fd=root)
            try:
                fd = os.open("first.bin", os.O_WRONLY | os.O_TRUNC | os.O_NOFOLLOW, dir_fd=nested)
                try:
                    os.write(fd, b"save after last verification")
                    os.fsync(fd)
                finally:
                    os.close(fd)
            finally:
                os.close(nested)
        finally:
            os.close(root)
    return _real_rename(self, source, source_name, destination, destination_name, operation)
MacFiles.rename = _rename_after_verified_shape

"""
        tool.write_text(source.replace('if __name__ == "__main__":', injection + 'if __name__ == "__main__":'))

    def custody(path):
        info = path.lstat()
        contents = {entry.name: custody(entry) for entry in sorted(path.iterdir())} if path.is_dir() else path.read_bytes()
        return info.st_dev, info.st_ino, info.st_mode, contents

    def leaves(path, prefix):
        if path.is_file():
            return {prefix: path.read_bytes()}
        return {f"{prefix}/{file.relative_to(path)}": file.read_bytes() for file in path.rglob("*") if file.is_file()}

    desired = {} if ordinary else STRUCTURAL_ORIGINAL if reverse else STRUCTURAL_TARGET
    regular = "asset.txt" if reverse else "variant.txt"
    regular_content = b"before\x00" if reverse else b"target second side\x00"
    stage_bytes = (admin / "index").read_bytes()
    stage_inode = (admin / "index").stat().st_ino
    receipt_bytes = receipt.read_bytes()
    refused_at_preview = kind in ("no-grant", "partial", "untracked", "edited", "mixed-stage-foreign",
                                  "mixed-stage-hidden", "mixed-stage-split-corrupt")
    completed = []
    exchanges = (regular,) if ordinary else ("flatten", "reshape", regular) if run_series else ("flatten",)
    for index, name in enumerate(exchanges):
        is_structural = name != regular
        prefix = "kotlin-submodule-structure-*" if is_structural else "kotlin-submodule-exchange-*"
        before_git = git_snapshot()
        before = {entry.name: custody(entry) for entry in child.iterdir()}
        archives = set(admin.glob(prefix))
        run_options = dict(options)
        if kind == "no-grant":
            run_options.pop("GODOT_KOTLIN_VCS_SWITCH_WORKTREE_ROOT")
        payload.update(receipt_phase="complete-original-file" if reverse else "complete-target-file",
                       reverse_mixed_file=reverse, mixed_next_file=name, structural_recovery=is_structural,
                       mixed_remaining=int(is_structural and index == 0), recovery_refused_at_preview=refused_at_preview,
                       mixed_stage_preserved=mixed_staging, split_stage_preserved=shared is not None,
                       structure_then_regular=run_series and index == 1,
                       structure_late_path="flatten/deep/first.bin", record_name=receipt.name, expected_receipt="",
                       structure_parked_root=str(root.parent / (root.name + "-parked-structural-root")))
        (root / "submodule-checkout.json").write_text(json.dumps(payload))
        result = run(engine, root, "--editor", write=True, launch_options=run_options, timeout=90)
        assert f"case={case} phase={payload['receipt_phase']} cleanup=true ok=true" in result["output"], case
        assert "ERROR:" not in result["output"], case
        assert (admin / "index").read_bytes() == (late_stage_bytes if late_stage_bytes is not None else stage_bytes), case
        assert ((admin / "index").stat().st_ino == stage_inode) == (late_stage_bytes is None), case
        if shared is not None:
            assert shared.read_bytes() == shared_bytes, case
            assert (shared.stat().st_ino == shared_inode) == (not late_shared), case
            if not late_shared:
                assert shared.stat().st_mtime_ns == shared_mtime, case
        assert receipt.read_bytes() == receipt_bytes, case
        after_git = git_snapshot()
        assert after_git[1:] == before_git[1:], case
        changed = {path for path in before_git[0] if before_git[0][path] != after_git[0][path]}
        assert changed == ({admin / "index"} if late_stage_bytes is not None
                           else set() if is_structural or refused_at_preview else {child / regular}), (case, changed)
        assert all(custody(child / field) == state for field, state in before.items() if field != name), case
        if refused_at_preview or kind in ("late-preview", "late-parent", "locked", "mixed-stage-late", "mixed-stage-split-late"):
            assert set(admin.glob(prefix)) == archives, case
            if kind in ("mixed-stage-late", "mixed-stage-split-late"):
                assert custody(child / name) == before[name] and not late_stage.exists(), case
            elif kind == "late-preview":
                assert (child / "flatten/deep/first.bin").read_bytes() == b"late structural preview edit", case
                assert custody(child / name)[:3] == before[name][:3], case
                assert (child / "flatten/deep/first.bin").stat().st_ino == before[name][3]["deep"][3]["first.bin"][1], case
            elif kind == "late-parent":
                parked = Path(payload["structure_parked_root"])
                assert custody(parked) == (*before[name][:3], {}), case
                replacement = custody(child / name)
                assert replacement[1] != before[name][1] and replacement[3] == before[name][3], case
            else:
                assert custody(child / name) == before[name] and git_snapshot() == before_git, case
            continue
        archive, = set(admin.glob(prefix)) - archives
        retained = archive / "retained"
        expected_leaves = ({path: data for path, data in desired.items() if path == name or path.startswith(name + "/")}
                           if is_structural else {name: regular_content})
        assert leaves(child / name, name) == expected_leaves, case
        if kind == "swap-boundary":
            assert (retained / "deep/first.bin").read_bytes() == b"save after last verification", case
            assert (retained / "deep/first.bin").stat().st_ino == before[name][3]["deep"][3]["first.bin"][1], case
            assert custody(retained)[:3] == before[name][:3], case
        else:
            assert custody(retained) == before[name], case
        record = json.loads((archive / "record.json").read_text())
        schema = "godot-kotlin-submodule-structural-swap-v1" if is_structural else "godot-kotlin-submodule-file-exchange-v2"
        assert record["schema"] == schema and record["path"] == name and record["receipt"] == receipt.name, case
        completed.append({"path": name, "structural": is_structural, "editor_exit": result["exit"],
                          "retained_original_inode": retained.stat().st_ino, "installed_inode": (child / name).stat().st_ino,
                          "late_edit_retained": kind == "swap-boundary"})
        if export_retained:
            return verify_retained_structural_export(engine, root, payload, child, admin, git_snapshot,
                                                     options, receipt, archive, kind, reverse, custody, leaves)
    if kind == "locked":
        assert (admin / "index.lock").read_bytes() == b"existing user lock", case
    if archived_custody:
        return verify_archived_empty_structural_directory(engine, root, payload, child, admin, git_snapshot,
                                                         options, receipt, reverse, completed)
    if run_series:
        expected_worktree = {**desired, "asset.txt": b"before\x00" if reverse else b"after\x00",
                             "variant.txt": b"original second side\x00" if reverse else b"target second side\x00"}
        files = {path.relative_to(child).as_posix(): path.read_bytes()
                 for path in child.rglob("*") if path.is_file() and path != child / ".git"}
        assert files == expected_worktree, case
    repair = None
    if repair_after_restore:
        protected = custody(child)
        before_git = git_snapshot()
        payload.update(receipt_phase="inspect", partial=True, repair_index=True, finish_index=False,
                       record_name=receipt.name)
        (root / "submodule-checkout.json").write_text(json.dumps(payload))
        repaired = run(engine, root, "--editor", write=True, launch_options=options, timeout=90)
        assert f"case={case} phase=inspect cleanup=true ok=true" in repaired["output"], case
        assert "ERROR:" not in repaired["output"] and receipt.read_bytes() == receipt_bytes, case
        after_git = git_snapshot()
        assert {path for path in before_git[0] if before_git[0][path] != after_git[0][path]} == {admin / "index"}, case
        assert after_git[1:] == before_git[1:] and custody(child) == protected, case
        assert git(child, "write-tree").strip() == git(child, "rev-parse", f"{old}^{{tree}}").strip(), case
        repair = {"editor_exit": repaired["exit"], "only_index_changed": True,
                  "index_sha256": hashlib.sha256((admin / "index").read_bytes()).hexdigest()}
    return {"editor_exit": result["exit"], "interrupted_exit": -9, "direction": "original" if reverse else "target",
            "refused": not run_series, "exchanges": completed, "mixed_stage_zero": mixed_staging, "separate_repair": repair,
            "protected_index_sha256": hashlib.sha256(late_stage_bytes if late_stage_bytes is not None else stage_bytes).hexdigest(),
            "protected_shared_index_sha256": hashlib.sha256(shared_bytes).hexdigest() if shared is not None else None,
            "shared_index_identity_changed_by_fixture_only": late_shared,
            "index_changed_by_fixture_only": late_stage_bytes is not None, "receipt_preserved": True,
            "unchanged_siblings_index_and_refs": True}


def verify_retained_structural_export(engine, root, payload, child, admin, git_snapshot,
                                      options, receipt, archive, kind, reverse, custody, leaves):
    from zipfile import ZipFile

    case = payload["case"]
    retained = archive / "retained"
    witness = archive / "record.json"
    if kind == "foreign":
        parked = root.parent / (root.name + "-retained-foreign")
        retained.rename(parked)
        shutil.copytree(parked, retained)
    elif kind == "foreign-child":
        item = retained / "deep/first.bin"
        replacement = item.with_name("copy.bin")
        replacement.write_bytes(item.read_bytes())
        replacement.replace(item)
    elif kind == "added":
        (retained / "untracked.txt").write_bytes(b"other saved bytes")
    elif kind in ("removed", "symlink"):
        item = retained / "deep/first.bin"
        item.unlink()
        if kind == "symlink":
            external = root.parent / (root.name + "-retained-symlink")
            external.write_bytes(b"unrelated bytes outside the archive")
            item.symlink_to(external)
    elif kind == "prepared":
        temporary = archive / "fixture-unswapped"
        retained.rename(temporary)
        (child / "flatten").rename(retained)
        temporary.rename(child / "flatten")
    elif kind == "tampered":
        data = json.loads(witness.read_text())
        data["prepared_files"]["flatten"][-1] = "e" * 64
        witness.write_text(json.dumps(data))

    output = (root if kind == "inside" else root.parent) / (root.name + "-retained-structural-output")
    output.mkdir(mode=0o700)
    bundle = output / (archive.name + (".bin" if reverse else ".zip"))
    if kind == "existing":
        bundle.write_bytes(b"existing user destination")
    current = leaves(retained, "flatten")
    retained_child = retained if reverse else retained / "deep/first.bin"
    refused_by_archive = kind in ("foreign", "foreign-child", "added", "removed", "symlink", "tampered")
    payload.update(receipt_phase="export-retained", retained_directory=not reverse, exact_receipt=kind == "exact",
                   retained_edited=kind == "swap-boundary", archive=archive.name, retained_path=str(retained_child),
                   retained_side="target" if reverse else "original", retained_relative_path="flatten",
                   output=str(output), source_checkpoint=receipt.name, selected_receipt=receipt.name,
                   retained_structural=True, retained_structural_refusal=refused_by_archive,
                   retained_structural_prepared=kind == "prepared")
    (root / "submodule-checkout.json").write_text(json.dumps(payload))
    before_git = git_snapshot()
    before_worktree = custody(child)
    before_archive = custody(archive)
    before_receipt = receipt.read_bytes()
    before_head = (admin / "HEAD").read_bytes()
    before_index = (admin / "index").read_bytes()
    read_only = dict(options)
    read_only.pop("GODOT_KOTLIN_VCS_SWITCH_WORKTREE_ROOT")
    exported = run(engine, root, "--editor", launch_options=read_only, timeout=90)
    assert f"case={case} phase=export-retained cleanup=true ok=true" in exported["output"], case
    assert "ERROR:" not in exported["output"], case
    assert git_snapshot() == before_git and custody(child) == before_worktree, case
    assert receipt.read_bytes() == before_receipt and (admin / "HEAD").read_bytes() == before_head and \
        (admin / "index").read_bytes() == before_index, case
    if kind == "stale":
        assert leaves(retained, "flatten") == {**current, "flatten/deep/first.bin": b"late archived save"}
        assert retained_child.stat().st_ino == before_archive[3]["retained"][3]["deep"][3]["first.bin"][1]
        assert witness.read_bytes() == before_archive[3]["record.json"][3]
    else:
        assert custody(archive) == before_archive, case
    copied = kind in ("directory", "file", "exact", "swap-boundary")
    rows = {}
    if copied:
        assert bundle.stat().st_mode & 0o777 == 0o600
        if reverse:
            assert bundle.read_bytes() == current["flatten"]
        else:
            with ZipFile(bundle) as source:
                assert set(source.namelist()) == {"manifest.json", *("files/" + name for name in current)}
                manifest = json.loads(source.read("manifest.json"))
                assert manifest["schema"] == "godot-kotlin-retained-submodule-directory-v1"
                assert (manifest["receipt"], manifest["archive"], manifest["path"], manifest["side"]) == (
                    receipt.name, archive.name, "flatten", "original")
                rows = {name: {"size": len(content), "sha256": hashlib.sha256(content).hexdigest(),
                               "edited": kind == "swap-boundary" and name == "flatten/deep/first.bin"}
                        for name, content in current.items()}
                assert manifest["files"] == rows and all(source.read("files/" + name) == content
                                                        for name, content in current.items()), case
        assert hashlib.sha256(bundle.read_bytes()).hexdigest() in exported["output"], case
    elif kind == "existing":
        assert bundle.read_bytes() == b"existing user destination", case
    else:
        assert not list(output.iterdir()), case
    return {"editor_exit": exported["exit"], "raw_copy" if reverse else "zip_copy": copied,
            "contents": rows, "retained_original_inode": retained.stat().st_ino, "protected_state_preserved": True,
            "read_only_without_write_or_switch_grants": True}


def verify_structural_submodule_export(engine, root, payload, child, admins, git_snapshot, options, receipt):
    import base64
    from zipfile import ZipFile

    case = payload["case"]
    kind = case.removeprefix("receipt-before-structural-export-")
    old, new = payload["current"], payload["target"]
    working_target = kind != "original-shape"
    index = admins[2] / "index"
    if working_target:
        probe = root.parent / (root.name + "-materialize")
        probe.write_bytes(index.read_bytes())
        subprocess.run(["/usr/bin/git", "-C", str(child), "read-tree", "--reset", "-u", new],
                       env=dict(os.environ, GIT_INDEX_FILE=str(probe)), timeout=10, check=True)
        probe.unlink()
        git(child, "restore", f"--source={old}", "--worktree", "--", "variant.txt")
        git(child, "update-ref", "--no-deref", "-m", "fixture published HEAD", "HEAD", new, old)
        git(child, "restore", f"--source={new}", "--staged", "--", "asset.txt")
    else:
        git(child, "restore", f"--source={new}", "--worktree", "--", "asset.txt")
        git(child, "read-tree", new)
        git(child, "restore", f"--source={old}", "--staged", "--", "variant.txt")
    leaf = child / "reshape/deep/first.bin"
    if kind == "edited":
        leaf.write_bytes(b"user content outside both trees\x00")
    elif kind == "partial":
        leaf.unlink()
    elif kind == "untracked":
        (child / "reshape/deep/untracked.bin").write_bytes(b"user untracked content\x00")
    elif kind in ("empty", "symlink"):
        shutil.rmtree(child / "reshape")
        if kind == "empty":
            (child / "reshape").mkdir()
        else:
            outside = root.parent / f"{root.name}-outside"
            (outside / "deep").mkdir(parents=True)
            for path, content in STRUCTURAL_TARGET.items():
                if path.startswith("reshape/"):
                    (outside / path.removeprefix("reshape/")).write_bytes(content)
            (child / "reshape").symlink_to(outside, target_is_directory=True)

    def custody():
        state = {}
        for base, dirs, files in os.walk(child, followlinks=False):
            for name in (*dirs, *files):
                path = Path(base) / name
                info = path.lstat()
                payload = (os.readlink(path) if path.is_symlink() else
                           path.read_bytes() if path.is_file() else None)
                state[path.relative_to(child).as_posix()] = (info.st_dev, info.st_ino, info.st_mode, payload)
        return state

    before = git_snapshot()
    custody_before = custody()
    receipt_before = receipt.read_bytes()
    index_sha = hashlib.sha256(index.read_bytes()).hexdigest()
    location = root.parent / (root.name + "-output")
    location.mkdir(mode=0o700)
    output = location / "godot-kotlin-mixed-submodule-files.zip"
    archived = kind in ("target-shape", "original-shape")
    options = {key: value for key, value in options.items() if key != "GODOT_KOTLIN_VCS_SWITCH_WORKTREE_ROOT"}
    payload.update(receipt_phase="export-mixed", record_name=receipt.name, export_path=str(location),
                   expected_receipt="", structural_refusal=not archived and kind not in ("late", "late-parent"),
                   structural_late=kind == "late", structural_parent_replaced=kind == "late-parent",
                   parked_directory=str(root.parent / (root.name + "-parked")),
                   structural_blob=base64.b64encode(STRUCTURAL_ORIGINAL["reshape"]).decode())
    (root / "submodule-checkout.json").write_text(json.dumps(payload))
    result = run(engine, root, "--editor", launch_options=options, timeout=90)
    assert f"case={case} phase=export-mixed cleanup=true ok=true" in result["output"] and "ERROR:" not in result["output"], case
    assert git_snapshot() == before and receipt.read_bytes() == receipt_before and custody() == custody_before, case
    manifest = {}
    archive_sha = None
    if archived:
        historical_paths = STRUCTURAL_ORIGINAL.keys() | STRUCTURAL_TARGET.keys()
        present_worktree = (STRUCTURAL_TARGET if working_target else STRUCTURAL_ORIGINAL) | {
            "asset.txt": b"after\x00", "variant.txt": b"original second side\x00",
        }
        present_index = (STRUCTURAL_ORIGINAL if working_target else STRUCTURAL_TARGET) | {
            "asset.txt": b"after\x00", "variant.txt": b"original second side\x00",
        }
        working_side, index_side = ("target", "original") if working_target else ("original", "target")
        def sides(path, favored):
            return "target" if path == "asset.txt" else "original" if path == "variant.txt" else favored

        stage = {}
        for row in git(child, "ls-files", "--stage").splitlines():
            fields, path = row.split("\t", 1)
            stage[path] = fields.split()[1]
        with ZipFile(output) as archive:
            expected_names = {"manifest.json", *("files/" + path for path in present_worktree),
                              *("staged/" + path for path in present_index)}
            assert len(archive.namelist()) == len(expected_names) and set(archive.namelist()) == expected_names, case
            manifest = json.loads(archive.read("manifest.json"))
            assert manifest["schema"] == "godot-kotlin-mixed-submodule-files-v2" and manifest["receipt"] == receipt.name, case
            assert (manifest["head"], manifest["original"], manifest["target"]) == (new if working_target else old, old, new), case
            assert manifest["index_sha256"] == index_sha, case
            for label, content, side in (("files", present_worktree, working_side), ("staged", present_index, index_side)):
                assert set(manifest[label]) == historical_paths | content.keys(), case
                for path, data in content.items():
                    assert archive.read(f"{label}/{path}") == data, case
                    entry = {"side": sides(path, side), "sha256": hashlib.sha256(data).hexdigest()}
                    if label == "staged":
                        entry.update(mode="100644", object=stage[path])
                    assert manifest[label][path] == entry, (case, path)
                for path in historical_paths - content.keys():
                    assert manifest[label][path] == {"side": side, "sha256": None, "present": False}, (case, path)
        archive_sha = hashlib.sha256(output.read_bytes()).hexdigest()
        assert list(location.iterdir()) == [output], case
    else:
        assert not list(location.iterdir()), case
    return {"editor_exit": result["exit"], "interrupted_exit": -9, "exported": archived,
            "worktree_shape": "target" if working_target else "original", "archive_sha256": archive_sha,
            "index_sha256": index_sha, "manifest": manifest, "write_grant_required": False,
            "working_bytes_and_inodes_preserved": True, "repositories_and_receipt_preserved": True}


def verify_missing_submodule_target(engine, root, payload, child, admin, git_snapshot, options, receipt, *, original_file=False):
    case, target, old = payload["case"], payload["target"], payload["current"]
    private_index = root.parent / "fixture-materialize-target-index"
    if case.endswith("-target"):
        index_args = ("read-tree", target) if original_file else ("read-tree", "--reset", "-u", target)
        git(child, *index_args)
        git(child, "update-ref", "--no-deref", "-m", "fixture interrupted worktree publication", "HEAD", target, old)
    elif not original_file:
        private_index.write_bytes((admin / "index").read_bytes())
        subprocess.run(["/usr/bin/git", "-C", str(child), "read-tree", "--reset", "-u", target], check=True,
                       env=dict(os.environ, GIT_INDEX_FILE=str(private_index)), timeout=10)
        private_index.unlink()
    nested = "-nested-" in case or (original_file and case.endswith(("-target", "-parent-absent", "-late")))
    deep = nested and any(case.endswith("-" + name) for name in ("target", "parent-absent", "parent-symlink", "parent-replaced"))
    if original_file:
        relative = "retired/old.txt" if nested else "asset.txt"
    else:
        relative = ("fresh/deep/child.bin" if deep else "fresh/new.txt") if nested else "asset.txt"
    missing = child / relative
    if case.endswith("-alias") and not case.endswith("-parent-alias"):
        intermediate = missing.with_name("fixture-alias.tmp")
        missing.rename(intermediate)
        intermediate.rename(missing.with_name(missing.name.upper()))
    else:
        missing.unlink()
    if case.endswith("-parent-absent"):
        missing.parent.rmdir()
    elif case.endswith("-parent-alias"):
        intermediate = missing.parent.with_name("fixture-parent.tmp")
        missing.parent.rename(intermediate)
        intermediate.rename(missing.parent.with_name(missing.parent.name.upper()))
    elif case.endswith("-parent-symlink"):
        outside = root.parent / "unowned-fixture-target"
        outside.mkdir()
        missing.parent.rmdir()
        missing.parent.symlink_to(outside, target_is_directory=True)
    if case.endswith("-too-many"):
        (child / "variant.txt").unlink()
        (child / ("retired/old.txt" if original_file else "fresh/new.txt")).unlink()
        for name in batch_fixture_files(30):
            (child / name).unlink()
    if case.endswith("-edited"):
        (child / "variant.txt").write_bytes(b"protected user edit")
    if case.endswith("-hidden"):
        git(child, "update-index", "--skip-worktree", "--", "variant.txt")
    if case.endswith("-locked"):
        (admin / "index.lock").write_bytes(b"other user's lock")
    input_file = root / "submodule-checkout.json"
    refused_at_preview = case.endswith(("-too-many", "-edited", "-hidden", "-alias", "-parent-absent", "-parent-alias", "-parent-symlink"))
    phase = "recover-original-file" if original_file else "recover-target-file"
    payload.update(receipt_phase=phase, record_name=receipt.name, expected_receipt="",
                   missing_file=relative, recovery_refused_at_preview=refused_at_preview, restore_original_file=original_file)
    input_file.write_text(json.dumps(payload))
    before = git_snapshot()
    unaffected = {path: (path.lstat().st_ino, path.lstat().st_mtime_ns)
                  for path in (child / "asset.txt", child / "variant.txt", child / "fresh/new.txt", child / "fresh/deep/child.bin")
                  if path != missing and path.is_file()}
    witness = receipt.read_bytes()
    checked = run(engine, root, "--editor", write=True, launch_options=options, timeout=90)
    assert f"case={case} phase={phase} cleanup=true ok=true" in checked["output"] and "ERROR:" not in checked["output"], case
    after = git_snapshot()
    recovered = case.endswith(("-original", "-target"))
    changed = {path for path in before[0] if before[0][path] != after[0][path]}
    expected_names = dict(before[3])
    if recovered and nested:
        parent = missing.parent.relative_to(child).as_posix()
        expected_names[parent] = sorted([*expected_names[parent], missing.name])
    published_paths = {path for path in after[0] if recovered and path.is_file() and os.path.samefile(path, missing)}
    assert changed == published_paths and after[1:3] == before[1:3] and after[3] == expected_names, (case, changed, published_paths)
    assert {path: (path.lstat().st_ino, path.lstat().st_mtime_ns) for path in unaffected} == unaffected, case
    assert not list(admin.glob("kotlin-submodule-file-*")), case
    if case.endswith("-parent-symlink"):
        assert missing.parent.is_symlink() and not list(outside.iterdir()), case
    result = {"interrupted_exit": -9, "editor_exit": checked["exit"], "recovered": recovered, "protected_git_state_preserved": True}
    if recovered:
        tree_bytes = ({"asset.txt": b"before\x00", "retired/old.txt": b"original tracked path\x00"} if original_file
                      else {"asset.txt": b"after\x00", "fresh/new.txt": b"target tracked path\x00",
                            "fresh/deep/child.bin": b"deep tracked binary\x00"})
        expected_bytes = tree_bytes[relative]
        assert missing.read_bytes() == expected_bytes and not missing.stat().st_mode & 0o111, case
        result["restored_path"] = relative
        restored_identity = (missing.stat().st_ino, missing.stat().st_mtime_ns)
        result["restored_sha256"] = hashlib.sha256(missing.read_bytes()).hexdigest()
        if case.endswith("-target" if original_file else "-original"):
            payload.update(case="receipt-before-partial-complete", receipt_phase="inspect",
                           expected_receipt="The current state does not match the recorded submodule step.",
                           partial=True, finish_index=not original_file, index_before_head=not original_file,
                           restage=original_file, rewind_after_index=original_file)
            input_file.write_text(json.dumps(payload))
            indexed = run(engine, root, "--editor", write=True, launch_options=options, timeout=90)
            assert "phase=inspect cleanup=true ok=true" in indexed["output"] and "ERROR:" not in indexed["output"], case
            staged = git_snapshot()
            assert staged[1:] == after[1:] and {path for path in after[0] if after[0][path] != staged[0][path]} == {admin / "index"}, case
            payload.update(finish_index=False, index_before_head=False, restage=False, rewind_after_index=False, rewind=original_file)
            input_file.write_text(json.dumps(payload))
            finished = run(engine, root, "--editor", write=True, launch_options=options, timeout=90)
            assert "phase=inspect cleanup=true ok=true" in finished["output"] and "ERROR:" not in finished["output"], case
            final = git_snapshot()
            allowed = {admin / "HEAD", admin / "logs/HEAD"}
            advanced = {path for path in staged[0] if staged[0][path] != final[0][path]}
            assert final[1:] == staged[1:] and admin / "HEAD" in advanced and advanced <= allowed, case
            assert (missing.stat().st_ino, missing.stat().st_mtime_ns) == restored_identity, case
            result.update(index_editor_exit=indexed["exit"], head_editor_exit=finished["exit"])
        assert git(child, "rev-parse", "HEAD").strip() == (old if original_file else target), case
        assert git(child, "status", "--porcelain", "--untracked-files=all") == "", case
    assert receipt.read_bytes() == witness, case
    return result


def verify_missing_submodule_directory(engine, root, payload, child, admin, git_snapshot, options, receipt, *,
                                       original=False, mixed=False, mixed_staging=False):
    case, target, old = payload["case"], payload["target"], payload["current"]
    index = admin / "index"
    if case.endswith("-target"):
        index_args = ("read-tree", target) if original else ("read-tree", "--reset", "-u", target)
        git(child, *index_args)
        git(child, "update-ref", "--no-deref", "-m", "fixture interrupted worktree publication", "HEAD", target, old)
    elif not original:
        private_index = root.parent / "fixture-materialize-target-index"
        private_index.write_bytes(index.read_bytes())
        subprocess.run(["/usr/bin/git", "-C", str(child), "read-tree", "--reset", "-u", target], check=True,
                       env=dict(os.environ, GIT_INDEX_FILE=str(private_index)), timeout=10)
        private_index.unlink()
    if case.endswith(("-two", "-roots-and-loose", "-late-other-root")):
        return verify_sequential_missing_submodule_directories(
            engine, root, payload, child, admin, git_snapshot, options, receipt, original=original)
    if mixed:
        opposite = target if original else old
        paths = ("asset.txt", "variant.txt", "variant-extra.txt")
        two = case.endswith(("-two-original", "-two-target"))
        paths = (*paths, *batch_fixture_files(30)) if case.endswith("-too-mixed") else paths[:2 if two else 1]
        git(child, "restore", f"--source={opposite}", "--worktree", "--", *paths)
        if two:
            return verify_sequential_missing_submodule_directories(
                engine, root, payload, child, admin, git_snapshot, options, receipt,
                original=original, exchange_paths=paths)
        if case.endswith("-untracked"):
            (child / "user-extra.txt").write_bytes(b"protected untracked directory recovery data")
    subtree = "retired" if original else "fresh"
    filename = "old.txt" if original else "new.txt"
    another = "previous" if original else "branch"
    chosen = f"{subtree}/deep" if case.endswith("-target") else subtree
    expected = {
        f"{subtree}/deep/child.bin": b"original deep binary\x00" if original else b"deep tracked binary\x00",
        f"{subtree}/deep/lower/more.bin": b"original lower binary\x00" if original else b"another tracked binary\x00",
    }
    if chosen == subtree:
        expected[f"{subtree}/{filename}"] = b"original tracked path\x00" if original else b"target tracked path\x00"
    if case.endswith("-partial"):
        (child / subtree / filename).unlink()
    else:
        shutil.rmtree(child / chosen)
    if case.endswith("-alias"):
        (child / chosen.upper()).mkdir()
    if case.endswith("-hidden") and not mixed_staging:
        git(child, "update-index", "--skip-worktree", "--", "variant.txt")
    if case.endswith("-locked"):
        (admin / "index.lock").write_bytes(b"other user's lock")
    if case.endswith("-edited"):
        (child / "variant.txt").write_bytes(b"protected user edit")
    late_stage = None
    if mixed_staging:
        # The detached HEAD and checked-out bytes already follow the existing fixture.
        # Mix one stage-zero path from each recorded side without changing those bytes.
        git(child, "restore", "--staged", f"--source={target}", "--", "asset.txt")
        git(child, "restore", "--staged", f"--source={old}", "--", "variant.txt")
        assert git(child, "diff", "--cached", "--name-only", old).strip(), case
        assert git(child, "diff", "--cached", "--name-only", target).strip(), case
        if case.endswith("-stage-foreign"):
            oid = git(child, "rev-parse", f"{old}:variant.txt").strip()
            git(child, "update-index", "--cacheinfo", "100644", oid, "asset.txt")
        elif case.endswith("-hidden"):
            git(child, "update-index", "--skip-worktree", "--", "variant.txt")
        elif case.endswith("-stage-split"):
            git(child, "update-index", "--split-index")
            assert git(child, "rev-parse", "--shared-index-path").strip(), case
        elif case.endswith("-stage-late"):
            late_stage = admin / "fixture-late-index"
            late_stage.write_bytes(index.read_bytes())
            subprocess.run(["/usr/bin/git", "-C", str(child), "restore", "--staged", f"--source={target}", "--",
                            "variant.txt"], check=True, env=dict(os.environ, GIT_INDEX_FILE=str(late_stage)), timeout=10)
            assert late_stage.read_bytes() != index.read_bytes(), case
            payload.update(late_recovery_index=str(late_stage), live_recovery_index=str(index))
    expected_index = index.read_bytes(), index.stat().st_ino
    late_bytes = late_stage.read_bytes() if late_stage else None
    input_file = root / "submodule-checkout.json"
    phase = "recover-original-directory" if original else "recover-target-directory"
    payload.update(receipt_phase=phase, record_name=receipt.name, expected_receipt="",
                   missing_directory=chosen, expected_file_count=len(expected), restore_original_directory=original,
                   mixed_staging=mixed_staging,
                   recovery_refused_at_preview=case.endswith(("-partial", "-alias", "-hidden", "-edited",
                                                             "-untracked", "-too-mixed", "-stage-foreign", "-stage-split")),
                   recover_then_exchange=mixed and case.endswith(("-original", "-target")))
    input_file.write_text(json.dumps(payload))
    before = git_snapshot()
    unaffected = {path: (path.lstat().st_ino, path.lstat().st_mtime_ns)
                  for path in (child / "asset.txt", child / "variant.txt", child / another / "another.txt", child / subtree / filename)
                  if path.is_file() and path.relative_to(child).as_posix() not in expected}
    witness = receipt.read_bytes()
    checked = run(engine, root, "--editor", write=True, launch_options=options, timeout=90)
    assert f"case={case} phase={phase} cleanup=true ok=true" in checked["output"] and "ERROR:" not in checked["output"], case
    after = git_snapshot()
    if late_stage:
        assert after[1:] == before[1:] and index.read_bytes() == late_bytes and receipt.read_bytes() == witness, case
        assert not late_stage.exists() and not (child / chosen).exists(), case
        # Git snapshot watches only staged-file paths, children and trust metadata; no product
        # path may change except the test's deliberately atomically replaced index.
        assert all(after[0][path] == value for path, value in before[0].items() if path != index), case
        return {"interrupted_exit": -9, "editor_exit": checked["exit"], "recovered": False,
                "stage_replaced_by_fixture_only": True, "protected_git_state_preserved": True}
    if mixed_staging:
        assert (index.read_bytes(), index.stat().st_ino) == expected_index, case
    recovered = case.endswith(("-original", "-target"))
    changed = {path for path in before[0] if before[0][path] != after[0][path]}
    published = {path for path in after[0] if recovered and path.is_file()
                 and any(os.path.samefile(path, child / name) for name in expected)}
    assert changed == published and after[1:3] == before[1:3], case
    assert {path: (path.lstat().st_ino, path.lstat().st_mtime_ns) for path in unaffected} == unaffected, case
    assert not list(admin.glob("kotlin-submodule-tree-*")), case
    result = {"interrupted_exit": -9, "editor_exit": checked["exit"], "recovered": recovered, "protected_git_state_preserved": True}
    if recovered:
        entire_tree = {path.relative_to(child).as_posix(): path.read_bytes()
                       for path in (child / chosen).rglob("*") if path.is_file()}
        assert entire_tree == expected and after[3].keys() >= before[3].keys(), case
        directory_shape = {subtree: ["deep", filename], f"{subtree}/deep": ["child.bin", "lower"],
                           f"{subtree}/deep/lower": ["more.bin"]}
        assert after[3] == before[3] | directory_shape, case
        before_head_identities = {name: (child / name).stat().st_ino for name in expected}
        result.update(recovered_root=chosen, files={name: hashlib.sha256(data).hexdigest() for name, data in expected.items()})
        if mixed:
            live = child / "asset.txt"
            before_swap = live.read_bytes(), live.stat().st_ino
            payload.update(receipt_phase="complete-original-file" if original else "complete-target-file",
                           reverse_mixed_file=original, mixed_stage_preserved=mixed_staging)
            input_file.write_text(json.dumps(payload))
            exchanged = run(engine, root, "--editor", write=True, launch_options=options, timeout=90)
            assert "cleanup=true ok=true" in exchanged["output"] and "ERROR:" not in exchanged["output"], case
            final = git_snapshot()
            assert {path for path in after[0] if final[0][path] != after[0][path]} == {live} and final[1:] == after[1:], case
            retained, = admin.glob("kotlin-submodule-exchange-*")
            parked = retained / "retained"
            assert (parked.read_bytes(), parked.stat().st_ino) == before_swap, case
            commit = old if original else target
            assert live.read_bytes() == git(child, "cat-file", "blob", f"{commit}:asset.txt").encode(), case
            assert {name: (child / name).stat().st_ino for name in expected} == before_head_identities, case
            if mixed_staging:
                assert (index.read_bytes(), index.stat().st_ino) == expected_index, case
            result.update(exchange_exit=exchanged["exit"], restored_tree_preserved=True, displaced_inode_preserved=True)
        elif case.endswith("-target" if original else "-original"):
            payload.update(case="receipt-before-partial-complete", receipt_phase="inspect",
                           expected_receipt="The current state does not match the recorded submodule step.",
                           partial=True, finish_index=not original, index_before_head=not original,
                           restage=original, rewind_after_index=original)
            input_file.write_text(json.dumps(payload))
            staged = run(engine, root, "--editor", write=True, launch_options=options, timeout=90)
            assert "phase=inspect cleanup=true ok=true" in staged["output"] and "ERROR:" not in staged["output"], case
            staged_state = git_snapshot()
            assert staged_state[1:] == after[1:] and {path for path in after[0] if after[0][path] != staged_state[0][path]} == {index}, case
            payload.update(finish_index=False, index_before_head=False, restage=False, rewind_after_index=False, rewind=original)
            input_file.write_text(json.dumps(payload))
            finished = run(engine, root, "--editor", write=True, launch_options=options, timeout=90)
            assert "phase=inspect cleanup=true ok=true" in finished["output"] and "ERROR:" not in finished["output"], case
            final = git_snapshot()
            allowed = {admin / "HEAD", admin / "logs/HEAD"}
            advanced = {path for path in staged_state[0] if staged_state[0][path] != final[0][path]}
            assert final[1:] == staged_state[1:] and admin / "HEAD" in advanced and advanced <= allowed, case
            assert {name: (child / name).stat().st_ino for name in expected} == before_head_identities, case
            result.update(index_editor_exit=staged["exit"], head_editor_exit=finished["exit"])
        if not mixed:
            assert git(child, "rev-parse", "HEAD").strip() == (old if original else target) and not git(child, "status", "--porcelain"), case
    else:
        assert before == after, case
        if case.endswith("-untracked"):
            assert (child / "user-extra.txt").read_bytes() == b"protected untracked directory recovery data", case
    assert receipt.read_bytes() == witness, case
    return result


GROUPED_DIRECTORY_ROOTS = ("witness-a/content", "witness-b/content")
GROUPED_ADDITIONAL_ROOTS = ("witness-c/content", "witness-d/content", "witness-e/content")
GROUPED_DIRECTORY_FILE_COUNT = 20
GROUPED_SINGLE_PARENT_COUNTS = {"single-target": 33, "single-original": 64, "single-overflow": 65,
                                "single-no-witness": 33, "single-parent-replaced": 33,
                                "single-structure-target": 33, "single-structure-original": 34,
                                "single-structure-opposite": 33, "single-structure-edited": 33,
                                "single-structure-parent-replaced": 33,
                                "single-structure-partial-target": 33, "single-structure-partial-original": 33,
                                "single-structure-partial-no-witness": 33, "single-structure-partial-edited": 33,
                                "single-structure-partial-late": 33,
                                "single-structure-whole-file-target": 33,
                                "single-structure-whole-file-original": 33,
                                "single-structure-whole-dir-target": 33,
                                "single-structure-whole-dir-original": 33,
                                "single-structure-whole-mixed-target": 33,
                                "single-structure-whole-ancestor-target": 33,
                                "single-structure-whole-dir-no-witness": 33,
                                "single-structure-whole-dir-late": 33,
                                "single-structure-whole-dir-overflow": 63,
                                "single-structure-whole-and-partial-target": 33,
                                "single-structure-whole-and-partial-original": 61,
                                "single-structure-whole-and-partial-no-witness": 33,
                                "single-structure-whole-and-partial-edited": 33,
                                "single-structure-whole-and-partial-unwitnessed": 33,
                                "single-structure-whole-and-partial-late": 33,
                                "single-structure-whole-and-partial-parent-replaced": 33,
                                "single-structure-whole-and-partial-overflow": 62,
                                "single-structure-whole-and-interior-target": 33,
                                "single-structure-whole-and-interior-original": 34,
                                "single-structure-whole-and-interior-late": 33,
                                "single-structure-whole-and-interior-parent-replaced": 33,
                                "single-structure-whole-and-interior-unwitnessed": 33,
                                "single-structure-whole-and-interior-overflow": 62,
                                "single-structure-whole-and-ancestor-target": 33,
                                "single-structure-whole-and-ancestor-original": 34,
                                "single-structure-whole-and-ancestor-missing-anchor-witness": 33,
                                "single-structure-retained-interior-target": 33,
                                "single-structure-retained-interior-original": 34,
                                "single-structure-retained-interior-edited": 33,
                                "single-structure-retained-interior-parent-replaced": 33,
                                "single-structure-retained-interior-no-witness": 33,
                                "single-structure-retained-interior-multiple": 33,
                                "single-structure-retained-interior-triple-original": 34,
                                "single-structure-retained-interior-triple-parent-replaced": 33,
                                "single-structure-retained-interior-triple-edited": 33,
                                "single-structure-retained-interior-triple-slot-limit": 33,
                                "single-structure-retained-interior-overflow": 62,
                                "single-structure-retained-interior-double-target": 33,
                                "single-structure-retained-interior-double-original": 34,
                                "single-structure-retained-interior-double-edited": 33,
                                "single-structure-retained-interior-double-parent-replaced": 33,
                                "single-shared-parent-target": 33,
                                "single-structure-whole-and-interior-shared-parent-target": 33,
                                "single-structure-whole-and-interior-shared-parent-original": 34,
                                "single-structure-whole-and-interior-shared-parent-late": 33,
                                "single-structure-whole-and-interior-shared-parent-parent-replaced": 33,
                                "single-structure-whole-and-interior-shared-parent-no-witness": 33,
                                "single-structure-whole-and-interior-shared-parent-different-parent": 33,
                                "single-structure-whole-and-interior-shared-parent-one-sided": 33,
                                "single-structure-whole-and-interior-shared-parent-overflow": 59,
                                "single-shared-parent-pair-target": 33,
                                "single-shared-parent-pair-original": 34,
                                "single-shared-parent-pair-late": 33,
                                "single-shared-parent-pair-parent-replaced": 33,
                                "single-shared-parent-pair-no-witness": 33,
                                "single-shared-parent-pair-overflow": 60,
                                "single-shared-parent-pair-third-parent": 33,
                                "single-structure-whole-and-interior-shared-parent-pair-original": 34,
                                "single-structure-retained-interior-double-shared-parent-pair-target": 33,
                                "single-structure-retained-interior-double-shared-parent-pair-original": 34,
                                "single-structure-retained-interior-double-shared-parent-pair-late": 33,
                                "single-structure-retained-interior-double-shared-parent-pair-parent-replaced": 33,
                                "single-structure-retained-interior-double-shared-parent-pair-no-witness": 33,
                                "single-structure-retained-interior-double-shared-parent-pair-edited": 33,
                                "single-structure-retained-interior-double-shared-parent-pair-multiple": 33,
                                "single-structure-retained-interior-double-shared-parent-wide-target": 33,
                                "single-structure-retained-interior-double-shared-parent-wide-original": 34,
                                "single-structure-retained-interior-double-shared-parent-wide-late": 33,
                                "single-structure-retained-interior-double-shared-parent-wide-parent-replaced": 33,
                                "single-structure-retained-interior-double-shared-parent-wide-no-witness": 33,
                                "single-structure-retained-interior-double-shared-parent-wide-parent-limit": 33,
                                "single-structure-retained-interior-double-shared-parent-wide-nested-parent": 33,
                                "single-shared-parent-wide-nested-target": 33,
                                "single-structure-retained-interior-double-shared-parent-wide-nested-original": 34,
                                "single-structure-retained-interior-double-shared-parent-wide-nested-late": 33,
                                "single-structure-retained-interior-double-shared-parent-wide-nested-parent-replaced": 33,
                                "single-structure-retained-interior-double-shared-parent-wide-nested-ancestor-parent-replaced": 33,
                                "single-structure-retained-interior-double-shared-parent-wide-nested-no-witness": 33,
                                "single-structure-retained-interior-double-shared-parent-wide-nested-foreign": 33}
GROUPED_COMBINED_CAP_FILE_COUNT = 16
GROUPED_STRUCTURAL_ANCESTOR = "world/arena"
GROUPED_MIXED_ORIGINAL_ROOT = "z-original"
GROUPED_MIXED_TARGET_ROOT = "z-target"

GROUPED_SHARED_PARENT_SUBTREES = ("z-fragments-a", "z-fragments-b")


def grouped_extra_parents(fixture):
    if "-shared-parent-wide-" in fixture:
        if "-wide-nested-" in fixture:
            nested = GROUPED_DIRECTORY_ROOTS[0] + "/nested-parent"
            return (nested, nested + "/nested-child")
        return GROUPED_ADDITIONAL_ROOTS[:3 if fixture.endswith("-parent-limit") else 2]
    return GROUPED_ADDITIONAL_ROOTS[:1] if fixture.endswith("-third-parent") else ()


def shared_parent_subtrees(foreign_parent, extra=()):
    first, second = GROUPED_DIRECTORY_ROOTS
    return (f"{first}/{GROUPED_SHARED_PARENT_SUBTREES[0]}",
            f"{second if foreign_parent else first}/{GROUPED_SHARED_PARENT_SUBTREES[1]}",
            *(f"{parent}/z-fragments-{index}" for index, parent in enumerate(extra, 3)))



def verify_grouped_missing_submodule_files(engine, root, payload, child, admin, git_snapshot, options, receipt, *, original):
    case = payload["case"]
    late = case.endswith("-late")
    phase = "recover-original-file" if original else "recover-target-file"
    fixture = case.removeprefix("receipt-before-missing-grouped-file-").removesuffix("-original-direction")
    single_count = GROUPED_SINGLE_PARENT_COUNTS.get(fixture)
    shared_parent_group = "-shared-parent-" in fixture
    wide = "-shared-parent-wide-" in fixture
    multiple_parents = "-shared-parent-pair-" in fixture or wide
    foreign_parent = multiple_parents or fixture.endswith("-different-parent")
    extra_parents = grouped_extra_parents(fixture)
    shared_roots = (tuple(sorted(child / path for path in shared_parent_subtrees(foreign_parent, extra_parents if wide else ())))
                    if shared_parent_group else ())
    parent_dirs = GROUPED_DIRECTORY_ROOTS[:1] if single_count and not foreign_parent else GROUPED_DIRECTORY_ROOTS
    parent_dirs += extra_parents
    parents = [(child / directory) for directory in parent_dirs]
    structural = fixture.startswith("single-structure-")
    partial = fixture.startswith("single-structure-partial-")
    whole = fixture.removeprefix("single-structure-whole-") if fixture.startswith("single-structure-whole-") else ""
    retain_other_slot = fixture.startswith("single-structure-retained-interior-")
    ordinary_with_opposite = fixture == "single-structure-opposite"
    retained_name = (("vault" if original else GROUPED_MIXED_ORIGINAL_ROOT) if retain_other_slot else
                     "reshape" if ordinary_with_opposite else None)
    retained_path = child / retained_name if retained_name else None
    three_retained_slots = retain_other_slot and ("-triple-" in fixture or fixture.endswith("-multiple"))
    retain_tail = retain_other_slot and ("-double-" in fixture or three_retained_slots)
    slot_limit = fixture.endswith("-triple-slot-limit")
    retained_layouts = {}
    whole_and_ancestor = whole.startswith("and-ancestor-")
    whole_and_interior = whole.startswith("and-interior-") or whole_and_ancestor or retain_other_slot
    whole_and_partial = whole.startswith("and-partial-") or whole_and_interior
    refused_at_preview = fixture in ("single-overflow", "single-no-witness",
                                     "single-structure-edited", "single-structure-partial-no-witness",
                                     "single-structure-partial-edited") or fixture.endswith((
                                         "-no-witness", "-overflow", "-edited", "-unwitnessed", "-missing-anchor-witness", "-different-parent", "-one-sided", "-parent-limit", "-slot-limit", "-nested-foreign"))
    parent_replaced = fixture.endswith("-parent-replaced")
    if ordinary_with_opposite:
        shutil.rmtree(retained_path)
        retained_path.write_bytes(STRUCTURAL_ORIGINAL["reshape"])
        retained_layouts[retained_name] = {name: data for name, data in STRUCTURAL_TARGET.items()
                                          if name.startswith(retained_name + "/")}
    elif fixture == "single-structure-edited":
        (child / "reshape/deep/first.bin").write_bytes(b"protected unrecorded structural edit")
    ancestor = whole.startswith("ancestor-") or whole_and_ancestor
    structural_paths = ((child / GROUPED_STRUCTURAL_ANCESTOR,) if ancestor else
                        tuple(child / name for name in ("reshape", "flatten")) if structural else ())
    if whole_and_partial:
        structural_paths += tuple(child / name for name in (GROUPED_MIXED_ORIGINAL_ROOT, GROUPED_MIXED_TARGET_ROOT))
    if retain_other_slot:
        # Materialize an exact recorded opposite-side slot in the fixture. Both
        # directions use the selected side everywhere outside this one slot.
        retained_layouts[retained_name] = STRUCTURAL_VAULT_ORIGINAL if original else {
            GROUPED_MIXED_ORIGINAL_ROOT: b"target structural file"}
        if original:
            shutil.rmtree(retained_path)
            retained_path.write_bytes(STRUCTURAL_VAULT_TARGET[retained_name])
            structural_paths += (retained_path,)
        else:
            retained_path.unlink()
            retained_path.mkdir()
            (retained_path / "data.bin").write_bytes(b"original whole directory")
            if fixture.endswith("-edited") and not retain_tail:
                (retained_path / "data.bin").write_bytes(b"protected edit in the opposite layout")
        if three_retained_slots:
            name = GROUPED_MIXED_TARGET_ROOT if original else "vault"
            third = child / name
            third.unlink()
            relative = f"{name}/data.bin" if original else "vault/side.bin"
            expected_live = b"target whole directory" if original else STRUCTURAL_VAULT_ORIGINAL[relative]
            third.mkdir()
            preserve = third / Path(relative).name
            preserve.write_bytes(b"protected edit in the third opposite layout" if fixture.endswith("-edited")
                                 else expected_live)
            retained_value = b"original structural file" if original else STRUCTURAL_VAULT_TARGET[name]
            retained_layouts[name] = {name: retained_value}
            structural_paths += (third,)
        if slot_limit:
            fourth = child / "reserve-shape"
            shutil.rmtree(fourth)
            fourth.write_bytes(b"fourth retained original layout")
            structural_paths += (fourth,)
        if retain_tail:
            tail = child / "tail-shape"
            if original:
                tail.unlink()
                (tail / "deep").mkdir(parents=True)
                (tail / "deep/leaf.bin").write_bytes(STRUCTURAL_EXTRA_TARGET["tail-shape/deep/leaf.bin"])
            else:
                shutil.rmtree(tail)
                tail.write_bytes(STRUCTURAL_EXTRA_ORIGINAL["tail-shape"])
                if fixture.endswith("-edited") and not three_retained_slots:
                    tail.write_bytes(b"protected edit in the second opposite layout")
            retained_layouts[tail.name] = STRUCTURAL_EXTRA_ORIGINAL if original else STRUCTURAL_EXTRA_TARGET
            structural_paths += (tail,)
    retained_order = sorted(retained_layouts)
    structural_paths += tuple(path for slot in structural_paths if slot.is_dir() for path in slot.rglob("*"))
    parent_identity = {parent: (parent.lstat().st_dev, parent.lstat().st_ino) for parent in parents}
    ordinary_missing = sorted(path for parent in parents for path in parent.glob("asset-*.bin"))
    loose_count = single_count or GROUPED_DIRECTORY_FILE_COUNT * len(parents)
    loose_count += (2 if multiple_parents else 0) + len(extra_parents) * (2 if wide else 1)
    assert len(ordinary_missing) == loose_count, case
    slot = "flatten" if original else "reshape"
    file_slot = child / ("reshape" if original else "flatten")
    interior_directory = None
    if whole_and_partial:
        mixed_slot = GROUPED_MIXED_ORIGINAL_ROOT if original else GROUPED_MIXED_TARGET_ROOT
        whole_directory = child / (GROUPED_STRUCTURAL_ANCESTOR if whole_and_ancestor else mixed_slot)
        if whole_and_interior:
            if whole_and_ancestor:
                slot = mixed_slot
            interior_directory = child / slot / "deep"
            structural_missing = [] if whole_and_ancestor else [file_slot]
            if fixture.endswith("-unwitnessed"):
                structural_missing.append(child / slot / "second.bin")
        else:
            structural_missing = [file_slot, child / slot / "second.bin"]
            if fixture.endswith("-unwitnessed"):
                structural_missing.append(child / slot / "deep/first.bin")
    else:
        whole_directory = (child / GROUPED_STRUCTURAL_ANCESTOR if ancestor else
                           child / slot if whole.startswith(("dir-", "mixed-")) else None)
        structural_missing = [child / slot / "second.bin"] if partial else [file_slot] if whole.startswith(("file-", "mixed-")) else []
    directory_groups = {directory: sorted(path for path in directory.rglob("*") if path.is_file())
                        for directory in (whole_directory, interior_directory, *shared_roots) if directory is not None}
    missing = [path for group in directory_groups.values() for path in group] + structural_missing + ordinary_missing
    expected = {path: path.read_bytes() for path in missing}
    for directory in directory_groups:
        shutil.rmtree(directory)
    for path in structural_missing + ordinary_missing:
        path.unlink()
    foreign = None
    if fixture.endswith("-nested-foreign"):
        foreign = parents[-1] / "protected-untracked.bin"
        foreign.write_bytes(b"untracked bytes in the deepest witnessed parent")
        foreign_state = foreign.lstat().st_ino, foreign.lstat().st_mtime_ns, foreign.read_bytes()
    if fixture == "single-structure-partial-edited" or (whole_and_partial and not retain_other_slot and fixture.endswith("-edited")):
        (child / slot / "deep/first.bin").write_bytes(b"protected unrecorded partial structural edit")
    if whole_and_partial:
        # Keep one valid staged choice from the other tree while restoring both
        # structural and ordinary worktree paths to the selected side.
        opposite = payload["target"] if original else payload["current"]
        blob = git(child, "rev-parse", f"{opposite}:variant.txt").strip()
        git(child, "update-index", "--cacheinfo", f"100644,{blob},variant.txt")
    structural_paths = tuple(path for path in structural_paths if path.exists())
    structural_identities = {path: (path.lstat().st_dev, path.lstat().st_ino) for path in structural_paths}
    before = git_snapshot()
    index = admin / "index"
    index_identity = index.lstat().st_ino, index.read_bytes()
    head = admin / "HEAD", admin / "logs/HEAD"
    head_identity = [(path.lstat().st_ino, path.read_bytes()) for path in head]
    witness = receipt.read_bytes()
    preserved_files = {path: (path.lstat().st_ino, path.lstat().st_mtime_ns) for path in before[0]
                       if path.is_file() and child in path.parents}
    payload.update(receipt_phase=phase, record_name=receipt.name, expected_receipt="", restore_original_file=original,
                   expect_grouped_missing_count=True, recovery_refused_at_preview=refused_at_preview,
                   mixed_staging=whole_and_partial, expect_leaf_mixed_staging=whole_and_partial)
    if whole_and_partial and refused_at_preview and not multiple_parents:
        reason = (fixture.removeprefix("single-structure-retained-interior-").removeprefix("double-").removeprefix("triple-") if retain_other_slot else
                  whole.removeprefix("and-partial-").removeprefix("and-interior-").removeprefix("and-ancestor-"))
        reason = reason.removeprefix("shared-parent-")
        payload["expected_recovery_refusal"] = {
            "edited": "submodule file bytes differ from the recorded trees",
            "no-witness": "each existing subtree or loose-file parent needs an unchanged tracked witness",
            "overflow": "directory recovery requires between 1 and 64 missing files",
            "unwitnessed": "an incomplete destination directory has no verified remaining file",
            "missing-anchor-witness": "each missing structural ancestor needs matching ordinary paths and an unchanged tracked witness",
            "slot-limit": "grouped directory recovery requires at most 32 files per subtree or loose parent",
            "different-parent": "grouped directory recovery requires at most 32 files per subtree or loose parent",
            "one-sided": "directory recovery requires between 1 and 32 missing files",
        }[reason]
    if multiple_parents and refused_at_preview:
        payload["expected_recovery_refusal"] = {
            "witness": "each existing subtree or loose-file parent needs an unchanged tracked witness",
            "edited": "submodule file bytes differ from the recorded trees",
            "multiple": "grouped directory recovery requires at most 32 files per subtree or loose parent",
            "overflow": "expanded recovery requires three or four complete ordinary subtrees under independent existing parents",
            "limit": "grouped directory recovery requires at most 32 files per subtree or loose parent",
            "parent": "grouped directory recovery requires at most 32 files per subtree or loose parent",
            "foreign": "submodule contains untracked files",
        }[fixture.rsplit("-", 1)[1]]
    if late:
        if shared_roots:
            late_root = (next(root for root in shared_roots if root.parent == parents[-1])
                         if "-wide-nested-" in fixture else shared_roots[-1])
            payload["late_recovery_directory"] = late_root.relative_to(child).as_posix()
        elif interior_directory is None:
            payload["late_partial_file"] = missing[-1].relative_to(child).as_posix()
        else:
            payload["late_recovery_directory"] = interior_directory.relative_to(child).as_posix()
    if parent_replaced:
        if three_retained_slots:
            payload["late_trusted_parent"] = "vault"
        elif fixture.endswith("-ancestor-parent-replaced"):
            payload["late_trusted_parent"] = parent_dirs[0]
        else:
            payload["late_trusted_parent"] = (parent_dirs[-1] if multiple_parents else retained_name or
                                              (slot if whole_and_interior and not shared_roots else parent_dirs[0]))
    early_exchange = None
    if retained_path and not refused_at_preview and not parent_replaced:
        early = {**payload, "receipt_phase": "complete-original-file" if original else "complete-target-file",
                 "reverse_mixed_file": original, "mixed_next_file": retained_order[0], "structural_recovery": True,
                 "mixed_stage_preserved": whole_and_partial, "recovery_refused_at_preview": True}
        (root / "submodule-checkout.json").write_text(json.dumps(early))
        rejected = run(engine, root, "--editor", write=True, launch_options=options, timeout=90)
        assert f"case={case} phase={early['receipt_phase']} cleanup=true ok=true" in rejected["output"], case
        assert "ERROR:" not in rejected["output"] and git_snapshot() == before, case
        early_exchange = rejected["exit"]
    exits = []
    restored = {}
    cli_exits = []
    refused = late or refused_at_preview or parent_replaced
    direct = not refused and single_count is not None
    steps = []
    if whole_directory:
        steps.append((whole_directory, directory_groups[whole_directory]))
    steps.extend((path, [path]) for path in structural_missing)
    if interior_directory:
        steps.append((interior_directory, directory_groups[interior_directory]))
    steps.extend((path, directory_groups[path]) for path in shared_roots)
    steps.extend((path, [path]) for path in ordinary_missing)
    menu_steps = 3 if whole_and_ancestor or whole.startswith("mixed-") else 4 if whole_and_partial else 2
    if shared_roots:
        menu_steps = len(directory_groups) + len(structural_missing) + 1
    if not direct:
        steps = steps[:1 if refused else menu_steps]
    tool = Path(options["GODOT_KOTLIN_LINKED_PULL_TOOL"]).with_name("submodule_step_receipt.py")
    remaining_paths = set(missing)
    side = "original" if original else "target"
    file_before_subtree = None
    for step, (selected, restored_paths) in enumerate(steps, 1):
        if direct and shared_roots and selected == shared_roots[0]:
            early = {**payload, "receipt_phase": phase, "recovery_refused_at_preview": True}
            (root / "submodule-checkout.json").write_text(json.dumps(early))
            rejected = run(engine, root, "--editor", write=True, launch_options=options, timeout=90)
            assert f"case={case} phase={phase} cleanup=true ok=true" in rejected["output"], case
            assert "ERROR:" not in rejected["output"] and git_snapshot() == before, case
            file_before_subtree = rejected["exit"]
        relative = selected.relative_to(child).as_posix()
        remaining_paths.difference_update(restored_paths)
        if step <= menu_steps:
            directory_step = selected in directory_groups
            current_phase = f"recover-{side}-directory" if directory_step else phase
            follows_structure = directory_step or selected in structural_missing
            payload.update(receipt_phase=current_phase, missing_file=relative, expect_grouped_missing_count=not follows_structure,
                           recover_more_missing=0 if follows_structure else len(remaining_paths))
            if directory_step:
                payload.update(missing_directory=relative, expected_file_count=len(restored_paths),
                               restore_original_directory=original)
            pending_shared = sum(bool(set(directory_groups[path]) & remaining_paths) for path in shared_roots)
            if shared_roots and (selected in shared_roots or selected == interior_directory):
                if pending_shared == 1:
                    payload["follow_up_recovery"] = "1 verified missing directory remains."
                elif pending_shared:
                    payload["follow_up_recovery"] = f"{pending_shared} verified missing directories remain."
                else:
                    payload["follow_up_recovery"] = f"{len(ordinary_missing)} verified missing files remain under existing parents."
            elif whole_and_interior and step == (1 if whole_and_ancestor else 2):
                payload["follow_up_recovery"] = "1 verified missing directory remains."
            elif whole_and_partial and follows_structure and step < 3 and not whole_and_ancestor:
                payload["follow_up_recovery"] = "1 verified missing file remains under an existing parent."
            elif selected == whole_directory and structural_missing:
                payload["follow_up_recovery"] = "1 verified missing file remains under an existing parent."
            elif follows_structure:
                payload["follow_up_recovery"] = f"{len(ordinary_missing)} verified missing files remain under existing parents."
            elif retained_path and remaining_paths:
                payload.update(expect_grouped_missing_count=False, recover_more_missing=0,
                               follow_up_recovery=f"{len(remaining_paths)} verified missing files remain under existing parents.")
            else:
                payload.pop("follow_up_recovery", None)
            if retained_path:
                payload["require_no_structural_follow_up"] = True
            (root / "submodule-checkout.json").write_text(json.dumps(payload))
            result = run(engine, root, "--editor", write=True, launch_options=options, timeout=90)
            assert f"case={case} phase={current_phase} cleanup=true ok=true" in result["output"] and "ERROR:" not in result["output"], case
            exits.append(result["exit"])
        else:
            assert direct, case
            command = [sys.executable, "-B", str(tool), str(root)]
            env = dict(os.environ, HOME=str(root.parent / "home"), **{
                "GODOT_KOTLIN_VCS_WRITABLE_ROOT": str(root), "GODOT_KOTLIN_VCS_SWITCH_WORKTREE_ROOT": str(root),
            })
            inspect = subprocess.run([*command, f"--inspect-missing-{side}-file", receipt.name],
                                     env=env, capture_output=True, text=True, timeout=30)
            assert inspect.returncode == 0, (case, inspect.stdout, inspect.stderr)
            preview = json.loads(inspect.stdout)
            assert preview["file"] == relative and preview["remaining_missing"] == len(remaining_paths), (case, preview)
            publish = subprocess.run([*command, f"--recover-{side}-file", receipt.name, preview["index"]],
                                     env=env, capture_output=True, text=True, timeout=30)
            assert publish.returncode == 0 and json.loads(publish.stdout)["file"] == relative, (case, publish.stdout, publish.stderr)
            if retained_path:
                next_paths = [] if remaining_paths else retained_order
                assert preview.get("pending_structural_exchanges", []) == next_paths, (case, preview)
                assert json.loads(publish.stdout).get("pending_structural_exchanges", []) == next_paths, case
            cli_exits.extend((inspect.returncode, publish.returncode))
        after = git_snapshot()
        assert after[1:3] == before[1:3] and receipt.read_bytes() == witness, case
        assert (index.lstat().st_ino, index.read_bytes()) == index_identity, case
        assert [(path.lstat().st_ino, path.read_bytes()) for path in head] == head_identity, case
        assert {parent: (parent.lstat().st_dev, parent.lstat().st_ino) for parent in parents} == parent_identity, case
        assert {path: (path.lstat().st_dev, path.lstat().st_ino) for path in structural_paths} == structural_identities, case
        assert {path: (path.lstat().st_ino, path.lstat().st_mtime_ns) for path in preserved_files} == preserved_files, case
        if refused:
            assert after == before and not any(path.exists() for path in missing), case
            if foreign is not None:
                assert (foreign.lstat().st_ino, foreign.lstat().st_mtime_ns, foreign.read_bytes()) == foreign_state, case
            break
        assert {path for path in before[0] if before[0][path] != after[0][path]} == set(restored_paths), case
        assert not any(path.exists() for path in remaining_paths), case
        for path in restored_paths:
            assert path.read_bytes() == expected[path], case
            preserved_files[path] = path.lstat().st_ino, path.lstat().st_mtime_ns
            restored[path.relative_to(child).as_posix()] = hashlib.sha256(expected[path]).hexdigest()
        if selected in directory_groups:
            created_dirs = [selected, *(path for path in selected.rglob("*") if path.is_dir())]
            structural_paths += tuple(created_dirs)
            structural_identities.update({path: (path.lstat().st_dev, path.lstat().st_ino) for path in created_dirs})
        before = after
    result = {"requested_files": len(missing), "restored": restored, "editor_exits": exits,
              "protected_git_state_preserved": True, "late_other_file_refused": late}
    if single_count:
        result.update(parent_count=len(parents), cli_exits=cli_exits, refused_at_preview=refused_at_preview,
                      replaced_parent_refused=parent_replaced)
        if structural:
            result["structural_layout_preserved"] = True
        if partial or whole or retain_other_slot:
            prerequisites = ([whole_directory] if whole_directory else []) + structural_missing
            if interior_directory:
                prerequisites.append(interior_directory)
            result["structural_prerequisites"] = [path.relative_to(child).as_posix() for path in prerequisites]
        if direct and retained_path:
            def custody(path):
                info = path.lstat()
                contents = ({entry.name: custody(entry) for entry in path.iterdir()}
                            if path.is_dir() else path.read_bytes())
                return info.st_dev, info.st_ino, info.st_mode, contents

            exchanges = []
            retained_archives = {}
            archive_pattern = "kotlin-submodule-structure-*"
            for offset, name in enumerate(retained_order, 1):
                exchange_path = child / name
                opposite_custody = custody(exchange_path)
                other_identities = {path: custody(path) for path in structural_paths
                                    if path.exists() and path != exchange_path and exchange_path not in path.parents}
                archives = set(admin.glob(archive_pattern))
                payload.update(receipt_phase="complete-original-file" if original else "complete-target-file",
                               reverse_mixed_file=original, mixed_next_file=name, structural_recovery=True,
                               mixed_stage_preserved=whole_and_partial, mixed_remaining=len(retained_order) - offset)
                (root / "submodule-checkout.json").write_text(json.dumps(payload))
                exchange = run(engine, root, "--editor", write=True, launch_options=options, timeout=90)
                assert f"case={case} phase={payload['receipt_phase']} cleanup=true ok=true" in exchange["output"], case
                assert "ERROR:" not in exchange["output"], case
                archive, = set(admin.glob(archive_pattern)) - archives
                assert custody(archive / "retained") == opposite_custody, case
                assert all(custody(path) == identity for path, identity in retained_archives.items()), case
                retained_archives[archive] = custody(archive)
                record = json.loads((archive / "record.json").read_text())
                assert record["schema"] == "godot-kotlin-submodule-structural-swap-v1", case
                assert record["path"] == name and record["receipt"] == receipt.name, case
                live_paths = ([path for path in exchange_path.rglob("*") if path.is_file()]
                              if exchange_path.is_dir() else [exchange_path])
                assert {path.relative_to(child).as_posix(): path.read_bytes() for path in live_paths} == retained_layouts[name], case
                final = git_snapshot()
                assert final[1:3] == before[1:3] and receipt.read_bytes() == witness, case
                assert (index.lstat().st_ino, index.read_bytes()) == index_identity, case
                assert [(path.lstat().st_ino, path.read_bytes()) for path in head] == head_identity, case
                assert all(before[0][path] == current for path, current in final[0].items()
                           if path != exchange_path and exchange_path not in path.parents), case
                assert all(custody(path) == identity for path, identity in other_identities.items()), case
                assert all((path.lstat().st_ino, path.lstat().st_mtime_ns) == original_identity
                           for path, original_identity in preserved_files.items()
                           if path != exchange_path and exchange_path not in path.parents), case
                preserved_files = {path: identity for path, identity in preserved_files.items()
                                   if path != exchange_path and exchange_path not in path.parents}
                for live in live_paths:
                    preserved_files[live] = live.lstat().st_ino, live.lstat().st_mtime_ns
                before = final
                exchanges.append({"slot": name, "editor_exit": exchange["exit"], "inode_preserved": True,
                                  "kind": "directory" if isinstance(opposite_custody[3], dict) else "file"})
            result.update(early_exchange_refusal_exit=early_exchange, exchanges=exchanges)
            if len(exchanges) == 1:
                exchange = exchanges[0]
                result.update(exchange_editor_exit=exchange["editor_exit"], exchanged_slot=exchange["slot"],
                              retained_inode_preserved=exchange["inode_preserved"], retained_kind=exchange["kind"])
        if direct:
            pending_edits = git(child, "diff", "--name-only").splitlines()
            assert len(restored) == len(missing) and pending_edits == (["variant.txt"] if whole_and_partial else []), case
        if whole_and_partial:
            result["recorded_mixed_staging_preserved"] = True
        if shared_roots:
            result.update(shared_subtrees=[path.relative_to(child).as_posix() for path in shared_roots],
                          file_before_subtree_refusal_exit=file_before_subtree)
        print(f"VCS_SUBMODULE_SINGLE_WITNESSED_PARENT case={case} requested={len(missing)} "
              f"restored={len(restored)} preserved=true", flush=True)
    return result


def verify_sequential_missing_submodule_directories(engine, root, payload, child, admin, git_snapshot, options,
                                                    receipt, *, original, exchange_paths=(), grouped=False, mixed_grouped=False):
    case = payload["case"]
    phase = "recover-original-directory" if original else "recover-target-directory"
    first, second = GROUPED_DIRECTORY_ROOTS if grouped else ("previous", "retired") if original else ("branch", "fresh")
    expanded_root_count = expanded_missing_root_count(case)
    ordinary_roots = (first, second, *GROUPED_ADDITIONAL_ROOTS[:max(0, expanded_root_count - 2)])
    retired_ordinary = None
    if "-mixed-small-partial-ordinary-retired-" in case:
        if original:
            first, second = second, first
        retired_ordinary = first + "/retired.bin"
        source = payload["target"] if original else payload["current"]
        assert git(child, "cat-file", "blob", f"{source}:{retired_ordinary}") == "recorded retired leaf"
        assert not (child / retired_ordinary).exists(), case
    small_ancestor_mix = "-mixed-small-ancestor-partial-" in case
    small_partial_mix = small_ancestor_mix or "-mixed-small-partial-ordinary-" in case
    partial_only = "-mixed-partial-structures-" in case
    structural_only = partial_only or "-mixed-only-structure-" in case
    parents = tuple((child / path).parent for path in ordinary_roots) if grouped and not structural_only else ()
    absent_structure = "-mixed-absent-structure-" in case
    multiple_absent = "-mixed-multiple-absent-structure-" in case
    absent_ancestor = "-mixed-absent-ancestor-" in case
    if absent_ancestor or small_ancestor_mix:
        parents += ((child / GROUPED_STRUCTURAL_ANCESTOR).parent,)
    combined_cap = "-mixed-combined-cap-structure-" in case
    absent_and_partial = combined_cap or structural_only or "-mixed-absent-and-partial-structure-" in case
    partial_structure = absent_and_partial or small_partial_mix or "-mixed-partial-structure-" in case
    pending_structure = absent_structure or partial_structure or "-mixed-pending-structure-" in case
    structural_slot = "flatten" if original else "reshape"
    finished_slot = None
    if "-mixed-small-ancestor-partial-finished-" in case:
        finished_slot = "reshape" if original else "flatten"
        desired_structure = STRUCTURAL_ORIGINAL if original else STRUCTURAL_TARGET
        assert (child / finished_slot).read_bytes() == desired_structure[finished_slot], case
    structural_file = ("reshape" if original else "flatten") if multiple_absent else None
    if pending_structure or "-mixed-completed-structure-" in case:
        parents += tuple(child / path for path in ("reshape", "reshape/deep", "flatten", "flatten/deep")
                         if (child / path).is_dir() and
                         (not absent_structure or path.split("/", 1)[0] != structural_slot) and
                         (not partial_structure or path != structural_slot + "/deep"))
    secondary_slot = GROUPED_MIXED_ORIGINAL_ROOT if original else GROUPED_MIXED_TARGET_ROOT
    if partial_only:
        parents += (child / secondary_slot,)
    parent_identities = {parent: parent.lstat().st_ino for parent in parents}
    missing = {}
    directories = {}
    chosen_roots = () if structural_only else (first,) if mixed_grouped else ordinary_roots
    if absent_ancestor:
        chosen_roots = (GROUPED_STRUCTURAL_ANCESTOR, *chosen_roots)
    elif absent_structure or multiple_absent:
        chosen_roots = (structural_slot, *chosen_roots)
    elif partial_structure:
        chosen_roots = (structural_slot + "/deep", *chosen_roots)
    if small_ancestor_mix:
        chosen_roots = (GROUPED_STRUCTURAL_ANCESTOR, *chosen_roots)
    if partial_only:
        chosen_roots += (secondary_slot + "/deep",)
    elif absent_and_partial:
        chosen_roots = (secondary_slot, *chosen_roots)
    if structural_file is not None:
        leaf = child / structural_file
        missing[structural_file] = leaf.read_bytes()
        leaf.unlink()
    for name in chosen_roots:
        directory = child / name
        files = sorted(path for path in directory.rglob("*") if path.is_file())
        assert files, (case, name)
        directories[name] = {path.relative_to(child).as_posix(): path.read_bytes() for path in files}
        missing.update(directories[name])
        shutil.rmtree(directory)
    loose_files = ["extra/file-00.txt"] if case.endswith("-roots-and-loose") else []
    if mixed_grouped and not structural_only and not small_partial_mix:
        loose_files = sorted(path.relative_to(child).as_posix() for path in (child / second).glob("asset-*.bin"))
        expected_count = GROUPED_COMBINED_CAP_FILE_COUNT if combined_cap else GROUPED_DIRECTORY_FILE_COUNT
        assert len(loose_files) == expected_count
        if case.endswith("-late"):
            payload["late_partial_file"] = loose_files[-1]
    for loose in loose_files:
        leaf = child / loose
        missing[loose] = leaf.read_bytes()
        leaf.unlink()
    input_file = root / "submodule-checkout.json"
    payload.update(receipt_phase=phase, record_name=receipt.name, expected_receipt="", restore_original_directory=original)
    witness = receipt.read_bytes()
    before = git_snapshot()
    stage = admin / "index"
    original_stage = stage.read_bytes(), stage.stat().st_ino
    if "-wide-limit-" in case:
        assert len(missing) == 33, case
        payload.update(missing_directory=first, recovery_refused_at_preview=True)
        input_file.write_text(json.dumps(payload))
        checked = run(engine, root, "--editor", write=True, launch_options=options, timeout=90)
        assert f"case={case} phase={phase} cleanup=true ok=true" in checked["output"] and "ERROR:" not in checked["output"], case
        assert git_snapshot() == before and receipt.read_bytes() == witness, case
        assert (stage.read_bytes(), stage.stat().st_ino) == original_stage, case
        return {"interrupted_exit": -9, "editor_exits": [checked["exit"]], "requested_files": len(missing),
                "restored_roots": [], "protected_git_state_preserved": True}
    if expanded_root_count and case.endswith(("-limit", "-no-witness")):
        if case.endswith("-parent-limit"):
            reason = "grouped directory recovery requires at most 32 files per subtree or loose parent"
        elif case.endswith("-limit"):
            reason = "directory recovery requires between 1 and 96 missing files"
        else:
            reason = "each existing subtree or loose-file parent needs an unchanged tracked witness"
        payload.update(missing_directory=first, recovery_refused_at_preview=True, expected_recovery_refusal=reason)
        input_file.write_text(json.dumps(payload))
        checked = run(engine, root, "--editor", write=True, launch_options=options, timeout=90)
        assert f"case={case} phase={phase} cleanup=true ok=true" in checked["output"] and "ERROR:" not in checked["output"], case
        assert git_snapshot() == before and receipt.read_bytes() == witness, case
        assert (stage.read_bytes(), stage.stat().st_ino) == original_stage, case
        assert all(not (child / path).exists() for path in directories), case
        assert {parent: parent.stat().st_ino for parent in parents} == parent_identities, case
        return {"interrupted_exit": -9, "editor_exits": [checked["exit"]], "requested_files": len(missing),
                "restored_files": 0, "restored_roots": [], "protected_git_state_preserved": True,
                "refused_at_preview": True}
    unchanged = {path: (path.stat().st_ino, path.stat().st_mtime_ns) for path in before[0]
                 if path.is_file() and child in path.parents}
    exits = []
    restored = {}
    for index, (name, files) in enumerate(directories.items()):
        last_root = index == len(directories) - 1
        payload.update(missing_directory=name, expected_file_count=len(files),
                       recover_then_exchange=len(exchange_paths) if last_root and not loose_files else 0)
        if expanded_root_count:
            remaining = len(directories) - index - 1
            if remaining:
                payload["follow_up_recovery"] = ("1 verified missing directory remains." if remaining == 1 else
                                                 f"{remaining} verified missing directories remain.")
            else:
                payload.pop("follow_up_recovery", None)
            if index == 0 and case.endswith("-late-other-root"):
                payload["late_recovery_directory"] = ordinary_roots[-1]
        elif multiple_absent and index == 0:
            payload["follow_up_recovery"] = "1 verified missing file remains under an existing parent."
        elif small_ancestor_mix and not last_root:
            remaining = len(directories) - index - 1
            payload["follow_up_recovery"] = ("1 verified missing directory remains." if remaining == 1 else
                                             f"{remaining} verified missing directories remain.")
        elif (absent_structure or absent_ancestor or partial_structure) and not last_root:
            payload["follow_up_recovery"] = "1 verified missing directory remains."
        elif mixed_grouped and loose_files:
            payload["follow_up_recovery"] = f"{len(loose_files)} verified missing files remain under existing parents."
        elif index == 0:
            payload["follow_up_recovery"] = "1 verified missing directory remains."
            if case.endswith("-late-other-root"):
                payload["late_recovery_directory"] = second
        elif loose_files:
            payload["follow_up_recovery"] = "1 verified missing file remains under an existing parent."
        else:
            payload.pop("follow_up_recovery")
        input_file.write_text(json.dumps(payload))
        step = run(engine, root, "--editor", write=True, launch_options=options, timeout=90)
        assert f"case={case} phase={phase} cleanup=true ok=true" in step["output"] and "ERROR:" not in step["output"], case
        exits.append(step["exit"])
        after = git_snapshot()
        assert after[1:3] == before[1:3] and receipt.read_bytes() == witness, case
        assert (stage.read_bytes(), stage.stat().st_ino) == original_stage, case
        assert {path: (path.stat().st_ino, path.stat().st_mtime_ns) for path in unchanged} == unchanged, case
        assert {parent: parent.lstat().st_ino for parent in parents} == parent_identities, case
        if "late_recovery_directory" in payload or "late_partial_file" in payload:
            assert after == before and not (child / first).exists(), case
            assert not any((child / path).exists() for path in loose_files), case
            assert mixed_grouped or all(not (child / remaining).exists() for remaining in directories), case
            break
        changed = {path for path, data in before[0].items() if after[0][path] != data}
        expected = {child / path for path in files}
        # The shared snapshot also watches folded spellings on APFS.
        assert changed == {path for path in before[0] if path.is_file()
                           and any(os.path.samefile(path, recovered) for recovered in expected)}, case
        assert expected <= changed, case
        subtree = child / name
        assert {path.relative_to(child).as_posix(): path.read_bytes() for path in subtree.rglob("*")
                if path.is_file()} == files, case
        changed_directories = {path.relative_to(child).as_posix(): sorted(os.listdir(path))
                               for path in (subtree, *subtree.rglob("*")) if path.is_dir()}
        if ((absent_ancestor or small_ancestor_mix) and name == GROUPED_STRUCTURAL_ANCESTOR or
                partial_structure and name == structural_slot + "/deep" or
                partial_only and name == secondary_slot + "/deep"):
            parent, _, leaf = name.rpartition("/")
            changed_directories[parent] = sorted((*before[3][parent], leaf))
        assert after[3] == before[3] | changed_directories, case
        assert all(not (child / path).exists() for path in missing.keys() - restored.keys() - files.keys()), case
        restored.update({path: (child / path).stat().st_ino for path in files})
        assert all((child / path).stat().st_ino == inode for path, inode in restored.items()), case
        before = after
        if multiple_absent and index == 0:
            payload.update(receipt_phase="recover-original-file" if original else "recover-target-file",
                           restore_original_file=original, missing_file=structural_file,
                           follow_up_recovery="1 verified missing directory remains.",
                           recover_more_missing=0)
            input_file.write_text(json.dumps(payload))
            step = run(engine, root, "--editor", write=True, launch_options=options, timeout=90)
            assert "cleanup=true ok=true" in step["output"] and "ERROR:" not in step["output"], case
            exits.append(step["exit"])
            after = git_snapshot()
            assert after[1:] == before[1:] and receipt.read_bytes() == witness, case
            assert (stage.read_bytes(), stage.stat().st_ino) == original_stage, case
            slot_file = child / structural_file
            assert {path for path, data in before[0].items() if after[0][path] != data} == {slot_file}, case
            assert slot_file.read_bytes() == missing[structural_file], case
            assert {path: (path.stat().st_ino, path.stat().st_mtime_ns) for path in unchanged} == unchanged, case
            restored[structural_file] = slot_file.stat().st_ino
            before = after
            payload["receipt_phase"] = phase
    if loose_files:
        payload.pop("follow_up_recovery", None)
    follow_up_files = [] if case.endswith("-late") else loose_files[:2]
    for offset, loose in enumerate(follow_up_files):
        payload.update(receipt_phase="recover-original-file" if original else "recover-target-file",
                       restore_original_file=original, missing_file=loose,
                       recover_more_missing=0 if pending_structure else len(loose_files) - offset - 1)
        if pending_structure:
            payload["follow_up_recovery"] = f"{len(loose_files) - offset - 1} verified missing files remain under existing parents."
        elif mixed_grouped:
            payload["expect_grouped_missing_count"] = True
        input_file.write_text(json.dumps(payload))
        step = run(engine, root, "--editor", write=True, launch_options=options, timeout=90)
        assert "cleanup=true ok=true" in step["output"] and "ERROR:" not in step["output"], case
        exits.append(step["exit"])
        after = git_snapshot()
        assert after[1:3] == before[1:3] and receipt.read_bytes() == witness, case
        assert (stage.read_bytes(), stage.stat().st_ino) == original_stage, case
        parent, _, filename = loose.rpartition("/")
        assert after[3] == before[3] | {parent: sorted((*before[3][parent], filename))}, case
        assert {path for path, data in before[0].items() if after[0][path] != data} == {child / loose}, case
        assert (child / loose).read_bytes() == missing[loose], case
        assert all((child / path).stat().st_ino == inode for path, inode in restored.items()), case
        assert not any((child / name).exists() for name in loose_files[offset + 1:]), case
        restored[loose] = (child / loose).stat().st_ino
        before = after
    exchanged = []
    previous_archives = set(admin.glob("kotlin-submodule-exchange-*"))
    for index, name in enumerate(exchange_paths):
        path = child / name
        displaced = path.read_bytes(), path.stat().st_ino
        destination = payload["current"] if original else payload["target"]
        expected = git(child, "cat-file", "blob", f"{destination}:{name}").encode()
        payload.update(receipt_phase="complete-original-file" if original else "complete-target-file",
                       reverse_mixed_file=original, mixed_next_file=name,
                       mixed_more=index + 1 < len(exchange_paths))
        input_file.write_text(json.dumps(payload))
        step = run(engine, root, "--editor", write=True, launch_options=options, timeout=90)
        assert "cleanup=true ok=true" in step["output"] and "ERROR:" not in step["output"], case
        exits.append(step["exit"])
        after = git_snapshot()
        assert after[1:] == before[1:] and receipt.read_bytes() == witness, case
        assert {candidate for candidate, data in before[0].items() if after[0][candidate] != data} == {path}, case
        assert path.read_bytes() == expected, case
        archives = set(admin.glob("kotlin-submodule-exchange-*"))
        added, = archives - previous_archives
        retained = added / "retained"
        assert (retained.read_bytes(), retained.stat().st_ino) == displaced, case
        assert all((child / file).stat().st_ino == inode for file, inode in restored.items()), case
        exchanged.append({"file": name, "retained_sha256": hashlib.sha256(displaced[0]).hexdigest(),
                          "displaced_inode_preserved": True})
        previous_archives = archives
        before = after
    assert not list(admin.glob("kotlin-submodule-tree-*")), case
    if retired_ordinary is not None:
        assert not (child / retired_ordinary).exists(), case
    return {"interrupted_exit": -9, "editor_exits": exits, "restored_roots": list(directories) if restored else [],
            **({"recorded_retirement_preserved": retired_ordinary} if retired_ordinary else {}),
            "requested_files": len(missing), "restored_files": len(restored),
            "loose_file": loose_files[0] if len(loose_files) == 1 else None,
            "restored_loose_files": [path for path in loose_files if path in restored],
            "late_other_root_refused": not restored and not mixed_grouped,
            "late_loose_file_refused": not restored and mixed_grouped,
            "exchanged": exchanged, "protected_git_state_preserved": True,
            **({"finished_structural_roots": [finished_slot]} if finished_slot else {}),
            "retained_structural_roots": ([stem for stem in ("flatten", "reshape")
                                           if not (absent_structure or partial_structure) or stem != structural_slot]
                                           if pending_structure and not finished_slot else [])}


def verify_retained_exchange_export(engine, root, payload, archive, git_snapshot, options, *, historical=False):
    case = payload["case"]
    path = archive / "retained"
    record_path = archive / "record.json"
    record = json.loads(record_path.read_text())
    side = record["retained_side"]
    if case.endswith("-v1"):
        legacy = {key: record[key] for key in ("receipt", "path", "prepared")}
        legacy.update(schema="godot-kotlin-submodule-file-exchange-v1", original=record["retained_file"],
                      target_blob=record["destination_blob"])
        record_path.write_text(json.dumps(legacy))
    elif case.endswith("-tampered"):
        record["destination_blob"] = "e" * len(record["destination_blob"])
        record_path.write_text(json.dumps(record))
    if case.endswith("-foreign"):
        alternative = archive / "fixture-new-retained"
        alternative.write_bytes(path.read_bytes())
        alternative.replace(path)
    inside = case.endswith("-inside")
    output = (root if inside else root.parent) / (root.name + "-retained-output")
    output.mkdir(mode=0o700)
    result_file = output / (archive.name + ".bin")
    if case.endswith("-existing"):
        result_file.write_bytes(b"existing user destination")
    payload.update(receipt_phase="export-retained", archive=archive.name, retained_path=str(path),
                   retained_side=side, retained_relative_path=record["path"], output=str(output),
                   source_checkpoint=record["receipt"],
                   selected_receipt=record["receipt"])
    if payload.get("exact_receipt", False):
        if case.endswith("-other"):
            payload["selected_receipt"] = payload["latest_checkpoint"]
        elif case.endswith("-unknown-id"):
            payload["selected_receipt"] = "e" * 64
        elif case.endswith("-bad-id"):
            payload["selected_receipt"] = "../not-a-receipt"
    (root / "submodule-checkout.json").write_text(json.dumps(payload))
    before = git_snapshot()
    prior_witness = record_path.read_bytes()
    before_inode, before_bytes = path.stat().st_ino, path.read_bytes()
    read_only = dict(options)
    read_only.pop("GODOT_KOTLIN_VCS_SWITCH_WORKTREE_ROOT")
    original_receipt = root / ".git/kotlin-submodule-step-receipts" / record["receipt"]
    receipt_backup = original_receipt.read_bytes()
    if historical and case.endswith("-ancestor"):
        receipt_stat = original_receipt.stat()
        original_receipt.write_bytes(receipt_backup + b"\n")
        os.utime(original_receipt, ns=(receipt_stat.st_atime_ns, receipt_stat.st_mtime_ns))
    exported = run(engine, root, "--editor", launch_options=read_only, timeout=90)
    assert f"case={case} phase=export-retained cleanup=true ok=true" in exported["output"] and "ERROR:" not in exported["output"], case
    assert git_snapshot() == before and path.stat().st_ino == before_inode and record_path.read_bytes() == prior_witness, case
    assert path.read_bytes() == (b"late archived save" if case.endswith("-stale") else before_bytes), case
    if historical and case.endswith("-ancestor"):
        assert original_receipt.read_bytes() == receipt_backup + b"\n", case
        original_receipt.write_bytes(receipt_backup)
        os.utime(original_receipt, ns=(receipt_stat.st_atime_ns, receipt_stat.st_mtime_ns))
    copied = record["schema"] == "godot-kotlin-submodule-file-retirement-v1" or \
        case.endswith(("-original", "-target", "-v1", "-historical", "-exact"))
    if copied:
        assert result_file.read_bytes() == before_bytes and result_file.stat().st_mode & 0o777 == 0o600, case
    elif case.endswith("-existing"):
        assert result_file.read_bytes() == b"existing user destination", case
    else:
        assert not list(output.iterdir()), case
    return {"retained_export_exit": exported["exit"], "retained_export_copied": copied,
            "retained_export_side": side, "retained_export_without_write_or_switch_grants": True}


def advance_exchange_receipt(engine, root, payload, child, admin, options, original, git_snapshot):
    case = payload["case"]
    target, old = payload["target"], payload["current"]
    before = git_snapshot()
    git(child, "read-tree", target)
    git(child, "update-ref", "--no-deref", "-m", "fixture interrupted step completed", "HEAD", target, old)
    staged = git_snapshot()
    allowed = {admin / "HEAD", admin / "logs/HEAD", admin / "index"}
    assert staged[1:] == before[1:] and {path for path in before[0] if staged[0][path] != before[0][path]} <= allowed, case
    payload.update(receipt_phase="record-after-exchange", record_name=original.name, expected_receipt="")
    (root / "submodule-checkout.json").write_text(json.dumps(payload))
    checkpoint = run(engine, root, "--editor", write=True, launch_options=options, timeout=90)
    assert f"case={case} phase=record-after-exchange cleanup=true ok=true" in checkpoint["output"] and "ERROR:" not in checkpoint["output"], case
    other, = (path for path in original.parent.iterdir() if path != original)
    data = json.loads(other.read_text())
    assert data["plan"]["entries"][0]["checked_out"] and not data["plan"]["entries"][1]["checked_out"], case
    if payload.get("exact_receipt", False) or case.endswith("-independent"):
        assert "previous" not in data, case
    else:
        assert data["previous"] == original.name, case
    assert git_snapshot() == staged, case
    payload["latest_checkpoint"] = other.name
    return {"historical_checkpoint_exit": checkpoint["exit"], "previous_receipt": original.name, "latest_receipt": other.name}


def verify_complete_mixed_submodule_file(engine, root, payload, child, admin, git_snapshot, options, receipt, *, reverse=False, export_retained=False, historical=False):
    case, old, target = payload["case"], payload["current"], payload["target"]
    live = child / "asset.txt"
    if reverse:
        changed_files = ("asset.txt", "variant.txt") if case.endswith("-pure") else ("asset.txt",)
        git(child, "restore", f"--source={target}", "--worktree", "--", *changed_files)
    elif not case.endswith("-pure"):
        git(child, "restore", f"--source={target}", "--worktree", "--", "variant.txt")
    if case.endswith("-target"):
        git(child, "read-tree", target)
        git(child, "update-ref", "--no-deref", "-m", "fixture interrupted mixed worktree", "HEAD", target, old)
    if case.endswith("-edited"):
        live.write_bytes(b"user protected bytes")
    if case.endswith("-locked"):
        (admin / "index.lock").write_bytes(b"other Git process")
    if case.endswith("-missing"):
        live.unlink()
    if case.endswith("-untracked"):
        (child / "extra.txt").write_bytes(b"user extra bytes")
    refusal = case.endswith(("-pure", "-edited", "-missing", "-untracked"))
    phase = "complete-original-file" if reverse else "complete-target-file"
    payload.update(receipt_phase=phase, record_name=receipt.name, expected_receipt="",
                   recovery_refused_at_preview=refusal, reverse_mixed_file=reverse)
    input_file = root / "submodule-checkout.json"
    input_file.write_text(json.dumps(payload))
    before = git_snapshot()
    witness = receipt.read_bytes()
    old_inode = live.stat().st_ino if live.is_file() else None
    live_expected, retained_expected = (b"before\x00", b"after\x00") if reverse else (b"after\x00", b"before\x00")
    retained_side = "target" if reverse else "original"
    destination_side = "original" if reverse else "target"
    other_file = child / "variant.txt"
    other_identity = (other_file.stat().st_ino, other_file.stat().st_mtime_ns)
    retained = export_retained or case.endswith(("-original", "-target", "-race"))
    with live.open("r+b") if retained else open(os.devnull, "r+b") as open_original:
        checked = run(engine, root, "--editor", write=True, launch_options=options, timeout=90)
        assert f"case={case} phase={phase} cleanup=true ok=true" in checked["output"] and "ERROR:" not in checked["output"], case
        after = git_snapshot()
        completed = case.endswith(("-original", "-target")) or export_retained and not case.endswith("-race")
        changed = {path for path in before[0] if before[0][path] != after[0][path]}
        assert changed == ({live} if retained else set()) and before[1:] == after[1:], case
        archives = list(admin.glob("kotlin-submodule-exchange-*"))
        result = {"interrupted_exit": -9, "editor_exit": checked["exit"], "completed": completed,
                  "protected_git_state_preserved": True}
        if retained:
            assert len(archives) == 1, case
            deployed = archives[0] / "retained"
            record = json.loads((archives[0] / "record.json").read_text())
            assert record["receipt"] == receipt.name and record["path"] == "asset.txt", case
            assert record["schema"] == "godot-kotlin-submodule-file-exchange-v2" and record["retained_file"][1] == old_inode, case
            assert record["retained_side"] == retained_side and record["destination_side"] == destination_side, case
            commit = old if reverse else target
            assert record["destination_blob"] == git(child, "rev-parse", f"{commit}:asset.txt").strip(), case
            if completed:
                assert live.read_bytes() == live_expected and deployed.read_bytes() == retained_expected, case
                assert deployed.stat().st_ino == old_inode and live.stat().st_ino == record["prepared"][1], case
                open_original.seek(0, os.SEEK_END)
                open_original.write(b"later save through the original open file")
                open_original.flush()
                late = retained_expected + b"later save through the original open file"
                assert deployed.read_bytes() == late, case
                assert live.read_bytes() == live_expected, case
                result.update(retained_inode_preserved=True, retained_side=retained_side)
                if reverse and case.endswith("-target") and not export_retained:
                    payload.update(case="receipt-before-partial-complete", receipt_phase="inspect",
                                   expected_receipt="The current state does not match the recorded submodule step.",
                                   partial=True, restage=True, rewind_after_index=True)
                    input_file.write_text(json.dumps(payload))
                    indexed = run(engine, root, "--editor", write=True, launch_options=options, timeout=90)
                    assert "phase=inspect cleanup=true ok=true" in indexed["output"] and "ERROR:" not in indexed["output"], case
                    staged = git_snapshot()
                    index = admin / "index"
                    assert staged[1:] == after[1:] and {path for path in after[0] if after[0][path] != staged[0][path]} == {index}, case
                    payload.update(restage=False, rewind_after_index=False, rewind=True)
                    input_file.write_text(json.dumps(payload))
                    finished = run(engine, root, "--editor", write=True, launch_options=options, timeout=90)
                    assert "phase=inspect cleanup=true ok=true" in finished["output"] and "ERROR:" not in finished["output"], case
                    final = git_snapshot()
                    allowed = {admin / "HEAD", admin / "logs/HEAD"}
                    advanced = {path for path in staged[0] if staged[0][path] != final[0][path]}
                    assert final[1:] == staged[1:] and admin / "HEAD" in advanced and advanced <= allowed, case
                    assert live.read_bytes() == live_expected and live.stat().st_ino == record["prepared"][1], case
                    assert deployed.read_bytes() == late and deployed.stat().st_ino == old_inode, case
                    assert git(child, "rev-parse", "HEAD").strip() == old and not git(child, "status", "--porcelain"), case
                    result.update(index_editor_exit=indexed["exit"], head_editor_exit=finished["exit"])
            else:
                assert live.read_bytes() == b"changed after final comparison", case
                assert live.stat().st_ino == old_inode and deployed.stat().st_ino == record["prepared"][1], case
                assert deployed.read_bytes() == live_expected, case
                result["final_race_restored"] = True
            if historical:
                result.update(advance_exchange_receipt(engine, root, payload, child, admin, options, receipt, git_snapshot))
            if export_retained:
                result.update(verify_retained_exchange_export(engine, root, payload, archives[0], git_snapshot, options,
                                                             historical=historical))
        else:
            assert not archives, case
    assert (other_file.stat().st_ino, other_file.stat().st_mtime_ns) == other_identity, case
    assert receipt.read_bytes() == witness, case
    return result


def expanded_missing_root_count(case):
    if "-grouped-directory-four-" in case:
        return 4
    if "-grouped-directory-three-" in case:
        return 3
    return 0


def grouped_exchange_fixture_parents(case):
    if "-grouped-four-" in case:
        return ("ward-a", "ward-b", "ward-c", "ward-d")
    if "-grouped-three-" in case:
        return ("ward-a", "ward-b", "ward-c")
    return ("ward-a", "ward-b")


def grouped_exchange_fixture_files(case):
    parents = grouped_exchange_fixture_parents(case)
    count = 96 // len(parents) if len(parents) >= 3 else 17
    counts = dict.fromkeys(parents, count)
    if case.endswith("-parent-limit"):
        counts = dict(zip(parents, (33, 21, 21, 21)))
    elif case.endswith("-limit"):
        counts[parents[0]] += 1
    return tuple(f"{parent}/cell-{index:02}.bin" for parent, count in counts.items() for index in range(count))


def grouped_retirement_paths(side):
    return tuple(f"{parent}/{side}-only.bin" for parent in ("ward-a", "ward-b"))


def verify_grouped_mixed_exchange(engine, root, payload, child, admin, git_snapshot, options, receipt):
    case = payload["case"]
    reverse = case.endswith("-reverse")
    missing_first = "-missing-" in case
    source = payload["target"] if reverse else payload["current"]
    destination = payload["current"] if reverse else payload["target"]
    grouped_retirement = "-retirement-" in case
    retired = grouped_retirement_paths("target" if reverse else "original") if grouped_retirement else ()
    parent_names = grouped_exchange_fixture_parents(case)
    paths = (*retired, *grouped_exchange_fixture_files(case))
    private = root.parent / f"{case}-index"
    private.write_bytes((admin / "index").read_bytes())
    subprocess.run(["/usr/bin/git", "-C", str(child), "read-tree", "--reset", "-u", destination],
                   env=dict(os.environ, GIT_INDEX_FILE=str(private)), timeout=10, check=True)
    private.unlink()
    git(child, "restore", f"--source={source}", "--worktree", "--", *paths)
    if case.endswith("-edited"):
        (child / retired[-1]).write_bytes(b"protected edit in a pending retirement")
    missing = child / "variant.txt"
    if missing_first:
        missing.unlink()
    input_file = root / "submodule-checkout.json"
    payload.update(record_name=receipt.name, expected_receipt="")
    before = git_snapshot()
    receipt_bytes = receipt.read_bytes()
    index = (admin / "index").stat().st_ino
    archives = {}
    witnesses = tuple(f"{parent}/witness.bin" for parent in parent_names if (child / parent / "witness.bin").exists())
    custody = {child / name: ((child / name).read_bytes(), (child / name).stat().st_ino, (child / name).stat().st_mtime_ns)
               for name in (*paths, *witnesses)}
    parents = {child / name: (child / name).stat().st_ino for name in parent_names}
    exits = []
    if missing_first:
        phase = "recover-original-file" if reverse else "recover-target-file"
        payload.update(receipt_phase=phase, restore_original_file=reverse, missing_file="variant.txt",
                       recover_then_exchange=len(paths))
        input_file.write_text(json.dumps(payload))
        run_result = run(engine, root, "--editor", write=True, launch_options=options, timeout=90)
        assert f"case={case} phase={phase} cleanup=true ok=true" in run_result["output"] and "ERROR:" not in run_result["output"], case
        exits.append(run_result["exit"])
        after = git_snapshot()
        assert before[1:] == after[1:] and receipt.read_bytes() == receipt_bytes, case
        assert {path for path in before[0] if before[0][path] != after[0][path]} == {missing}, case
        custody[missing] = (missing.read_bytes(), missing.stat().st_ino, missing.stat().st_mtime_ns)
        assert custody[missing][0] == git(child, "cat-file", "blob", f"{destination}:variant.txt").encode(), case
        before = after
    phase = "complete-original-file" if reverse else "complete-target-file"
    refused_at_preview = case.endswith(("-edited", "-no-witness", "-limit"))
    parent_replaced = case.endswith("-parent-replaced")
    actions = paths if grouped_retirement or len(parent_names) >= 3 else paths[:3]
    cli_exits = []
    tool = Path(options["GODOT_KOTLIN_LINKED_PULL_TOOL"]).with_name("submodule_step_receipt.py")
    command = [sys.executable, "-B", str(tool), str(root)]
    env = dict(os.environ, HOME=str(root.parent / "home"), **{
        "GODOT_KOTLIN_VCS_WRITABLE_ROOT": str(root), "GODOT_KOTLIN_VCS_SWITCH_WORKTREE_ROOT": str(root),
    })
    for offset, name in enumerate(actions):
        retirement = name in retired
        remaining = len(paths) - offset - 1
        if offset < 3 or remaining in (64, 32, 0):
            payload.update(receipt_phase=phase, reverse_mixed_file=reverse, mixed_next_file=name,
                           retire_file=retirement, mixed_remaining=remaining, recovery_refused_at_preview=refused_at_preview)
            if parent_replaced:
                payload["late_exchange_parent"] = parent_names[-1] if len(parent_names) == 4 else "ward-b"
            input_file.write_text(json.dumps(payload))
            run_result = run(engine, root, "--editor", write=True, launch_options=options, timeout=90)
            assert f"case={case} phase={phase} cleanup=true ok=true" in run_result["output"] and "ERROR:" not in run_result["output"], case
            exits.append(run_result["exit"])
        else:
            inspection = subprocess.run([*command, f"--inspect-{phase}", receipt.name], env=env,
                                        capture_output=True, text=True, timeout=30)
            assert inspection.returncode == 0, (case, inspection.stdout, inspection.stderr)
            preview = json.loads(inspection.stdout)
            assert preview["file"] == name and preview["remaining"] == remaining and preview["retire"] == retirement, (case, preview)
            publish = subprocess.run([*command, f"--{phase}", receipt.name, preview["index"]], env=env,
                                     capture_output=True, text=True, timeout=30)
            assert publish.returncode == 0 and json.loads(publish.stdout)["file"] == name, (case, publish.stdout, publish.stderr)
            cli_exits.extend((inspection.returncode, publish.returncode))
        after = git_snapshot()
        selected = child / name
        assert before[1:3] == after[1:3] and receipt.read_bytes() == receipt_bytes, case
        assert (admin / "index").stat().st_ino == index, case
        assert parents == {path: path.stat().st_ino for path in parents}, case
        if refused_at_preview or parent_replaced:
            assert after == before and not tuple(admin.glob("kotlin-submodule-exchange-*")), case
        else:
            assert {path for path in before[0] if before[0][path] != after[0][path]} == {selected}, case
            if retirement:
                parent = selected.parent.relative_to(child).as_posix()
                assert not selected.exists(), case
                assert after[3] == before[3] | {parent: [part for part in before[3][parent] if part != selected.name]}, case
            else:
                assert after[3] == before[3] and selected.read_bytes() == git(child, "cat-file", "blob", f"{destination}:{name}").encode(), case
            retained, = set(admin.glob("kotlin-submodule-exchange-*")) - archives.keys()
            archives[retained] = custody.pop(selected)
            if retirement:
                witness = json.loads((retained / "record.json").read_text())
                assert witness["schema"] == "godot-kotlin-submodule-file-retirement-v1" and witness["path"] == name, case
        assert all((path.read_bytes(), path.stat().st_ino, path.stat().st_mtime_ns) == witness
                   for path, witness in custody.items()), case
        assert all(((folder / "retained").read_bytes(), (folder / "retained").stat().st_ino, (folder / "retained").stat().st_mtime_ns) == witness
                   for folder, witness in archives.items()), case
        before = after
        if refused_at_preview or parent_replaced:
            break
    return {"requested_files": len(paths), "recovered_missing": missing_first, "reverse": reverse,
            "exchanged_paths": actions[:len(archives)], "remaining": len(paths) - len(archives),
            "retained_original_inodes": len(archives), "editor_exits": exits, "protected_state_preserved": True,
            "retired_paths": retired if len(archives) else (), "cli_exits": cli_exits,
            "refused_at_preview": refused_at_preview, "parent_replaced_refused": parent_replaced}


def verify_bounded_mixed_exchange(engine, root, payload, child, admin, git_snapshot, options, receipt):
    case = payload["case"]
    reverse = case.endswith("-reverse")
    over_limit = case.endswith("-limit")
    edited = case.endswith("-edited")
    source = payload["target"] if reverse else payload["current"]
    destination = payload["current"] if reverse else payload["target"]
    retire = "fresh/new.txt" if reverse else "retired/old.txt"
    paths = [retire, "asset.txt", *batch_fixture_files(31 if over_limit else 30 if reverse or case.endswith("-wide-forward") else 2)]
    # Materialize all destination paths without modifying the real index.
    private = root.parent / f"{case}-index"
    private.write_bytes((admin / "index").read_bytes())
    subprocess.run(["/usr/bin/git", "-C", str(child), "read-tree", "--reset", "-u", destination],
                   env=dict(os.environ, GIT_INDEX_FILE=str(private)), timeout=10, check=True)
    private.unlink()
    git(child, "restore", f"--source={source}", "--worktree", "--", *paths)
    if edited:
        (child / paths[-1]).write_bytes(b"unrecorded edit at end of batch")
    state = git_snapshot()
    receipt_bytes = receipt.read_bytes()
    index_inode = (admin / "index").stat().st_ino
    original = {name: ((child / name).read_bytes(), (child / name).stat().st_ino) for name in paths}
    protected_name = "retired/old.txt" if reverse else "fresh/new.txt"
    protected = {name: ((child / name).read_bytes(), (child / name).stat().st_ino)
                 for name in ("variant.txt", protected_name, *set(batch_fixture_files(32)) - set(paths))}
    phase = "complete-original-file" if reverse else "complete-target-file"
    archives = {}
    exits = []
    for offset, name in enumerate(paths):
        payload.update(receipt_phase=phase, record_name=receipt.name, expected_receipt="", reverse_mixed_file=reverse,
                       mixed_next_file=name, retire_file=name == retire, mixed_remaining=len(paths) - offset - 1,
                       recovery_refused_at_preview=over_limit or edited)
        (root / "submodule-checkout.json").write_text(json.dumps(payload))
        result = run(engine, root, "--editor", write=True, launch_options=options, timeout=90)
        assert f"case={case} phase={phase} cleanup=true ok=true" in result["output"] and "ERROR:" not in result["output"], case
        exits.append(result["exit"])
        after = git_snapshot()
        assert after[1:3] == state[1:3] and receipt.read_bytes() == receipt_bytes, case
        assert (admin / "index").stat().st_ino == index_inode, case
        assert {n: ((child / n).read_bytes(), (child / n).stat().st_ino) for n in protected} == protected, case
        published = set(admin.glob("kotlin-submodule-exchange-*"))
        if over_limit or edited:
            assert state == after and not published, case
            assert {n: ((child / n).read_bytes(), (child / n).stat().st_ino) for n in paths} == original, case
            return {"requested_files": len(paths), "limit_refused": over_limit, "edited_refused": edited,
                    "editor_exits": exits, "protected_state_preserved": True}
        new, = published - set(archives.values())
        archived = new / "retained"
        assert (archived.read_bytes(), archived.stat().st_ino) == original[name], case
        witness = json.loads((new / "record.json").read_text())
        assert witness["path"] == name and witness["receipt"] == receipt.name, case
        changed = {path for path in state[0] if after[0][path] != state[0][path]}
        selected = child / name
        if name == retire:
            aliases = {path for path in state[0] if path.parent == selected.parent and
                       path.name.casefold() == selected.name.casefold() and state[0][path] is not None}
            assert changed == aliases and selected in aliases and not selected.exists(), case
            parent = selected.parent.relative_to(child).as_posix()
            assert after[3] == state[3] | {parent: [part for part in state[3][parent] if part != selected.name]}, case
        else:
            assert changed == {selected} and after[3] == state[3], case
            assert selected.read_bytes() == git(child, "cat-file", "blob", f"{destination}:{name}").encode(), case
        assert {n: ((child / n).read_bytes(), (child / n).stat().st_ino)
                for n in paths[offset + 1:]} == {n: original[n] for n in paths[offset + 1:]}, case
        archives[name] = new
        state = after
    for name, archive in archives.items():
        assert ((archive / "retained").read_bytes(), (archive / "retained").stat().st_ino) == original[name], case
    archived = archives[retire] / "retained"
    with archived.open("ab") as stream:
        stream.write(b"later save via retained inode")
    payload["expected_archive_count"] = len(paths)
    export = verify_retained_exchange_export(engine, root, payload, archives[retire], git_snapshot, options)
    return {"requested_files": len(paths), "reverse": reverse, "editor_exits": exits, "exchanged_paths": paths,
            "retained_original_inodes": len(paths), "protected_state_preserved": True, "export": export}


def verify_two_file_mixed_recovery(engine, root, payload, child, admin, git_snapshot, options, receipt):
    case, original, target = payload["case"], payload["current"], payload["target"]
    reverse = case.endswith("-reverse")
    too_many = case.endswith("-limit")
    if reverse:
        git(child, "restore", f"--source={target}", "--worktree", "--", "asset.txt", "second.txt")
        git(child, "read-tree", target)
        git(child, "update-ref", "--no-deref", "-m", "fixture interrupted two-file rollback", "HEAD", target, original)
    else:
        changed = ["variant.txt", *batch_fixture_files(2)] if too_many else ["variant.txt", "tail.txt", *batch_fixture_files(32)]
        git(child, "restore", f"--source={target}", "--worktree", "--", *changed)
    phase = "complete-original-file" if reverse else "complete-target-file"
    payload.update(receipt_phase=phase, record_name=receipt.name, expected_receipt="", reverse_mixed_file=reverse,
                   mixed_more=not too_many, recovery_refused_at_preview=too_many)
    input_file = root / "submodule-checkout.json"
    input_file.write_text(json.dumps(payload))
    first, second = child / "asset.txt", child / "second.txt"
    held_inodes = {path.name: path.stat().st_ino for path in (first, second)}
    prior_bytes = {path.name: path.read_bytes() for path in (first, second)}
    other = {name: ((child / name).stat().st_ino, (child / name).stat().st_mtime_ns) for name in ("variant.txt", "tail.txt")}
    before = git_snapshot()
    record_bytes = receipt.read_bytes()
    ran = run(engine, root, "--editor", write=True, launch_options=options, timeout=90)
    assert f"case={case} phase={phase} cleanup=true ok=true" in ran["output"] and "ERROR:" not in ran["output"], case
    after = git_snapshot()
    archives = set(admin.glob("kotlin-submodule-exchange-*"))
    if too_many:
        assert not archives and after == before and receipt.read_bytes() == record_bytes, case
        return {"interrupted_exit": -9, "first_exit": ran["exit"], "limit_refused": True,
                "verified_custody": False, "protected_git_state_preserved": True}
    assert len(archives) == 1 and after[1:] == before[1:], case
    assert {path for path in before[0] if after[0][path] != before[0][path]} == {first}, case
    assert second.stat().st_ino == held_inodes["second.txt"] and second.read_bytes() == prior_bytes["second.txt"], case
    directory, = archives
    retained = directory / "retained"
    record = json.loads((directory / "record.json").read_text())
    assert record["path"] == "asset.txt" and record["receipt"] == receipt.name, case
    assert retained.stat().st_ino == held_inodes["asset.txt"] and retained.read_bytes() == prior_bytes["asset.txt"], case
    first_new = first.stat().st_ino
    desired = original if reverse else target
    assert first.read_bytes() == git(child, "cat-file", "blob", f"{desired}:asset.txt").encode(), case
    edited = case.endswith("-edited")
    untracked = case.endswith("-untracked")
    if edited:
        second.write_bytes(b"later user edit")
    if untracked:
        (child / "extra.txt").write_bytes(b"later untracked data")
    payload.update(mixed_next_file="second.txt", mixed_more=False, recovery_refused_at_preview=edited or untracked)
    input_file.write_text(json.dumps(payload))
    before_second = git_snapshot()
    reopened = run(engine, root, "--editor", write=True, launch_options=options, timeout=90)
    assert f"case={case} phase={phase} cleanup=true ok=true" in reopened["output"] and "ERROR:" not in reopened["output"], case
    final = git_snapshot()
    new_archives = set(admin.glob("kotlin-submodule-exchange-*")) - archives
    complete = not (edited or untracked)
    if complete:
        later_directory, = new_archives
        retained_second = later_directory / "retained"
        later_record = json.loads((later_directory / "record.json").read_text())
        assert later_record["path"] == "second.txt" and later_record["receipt"] == receipt.name, case
        assert retained_second.stat().st_ino == held_inodes["second.txt"] and retained_second.read_bytes() == prior_bytes["second.txt"], case
        assert second.read_bytes() == git(child, "cat-file", "blob", f"{desired}:second.txt").encode(), case
        assert final[1:] == before_second[1:] and {path for path in before_second[0] if final[0][path] != before_second[0][path]} == {second}, case
    else:
        assert not new_archives and final == before_second, case
        if untracked:
            assert (child / "extra.txt").read_bytes() == b"later untracked data", case
    assert {name: ((child / name).stat().st_ino, (child / name).stat().st_mtime_ns) for name in other} == other, case
    assert first.stat().st_ino == first_new and retained.read_bytes() == prior_bytes["asset.txt"], case
    assert receipt.read_bytes() == record_bytes, case
    return {"interrupted_exit": -9, "first_exit": ran["exit"], "reopened_exit": reopened["exit"],
            "reverse": reverse, "completed_two": complete, "protected_git_state_preserved": True,
            "verified_custody": True, "refused_after_first": not complete}


def verify_mixed_recovery_path_set(engine, root, payload, child, admin, git_snapshot, options, receipt):
    case, original, target = payload["case"], payload["current"], payload["target"]
    reverse = case.endswith("-reverse")
    current, destination = (target, original) if reverse else (original, target)
    live = child / "asset.txt"
    if reverse:
        git(child, "read-tree", target)
        git(child, "update-ref", "--no-deref", "-m", "fixture interrupted path rollback", "HEAD", target, original)
    else:
        scratch_index = root.parent / "fixture-mixed-path-target-index"
        scratch_index.write_bytes((admin / "index").read_bytes())
        subprocess.run(["/usr/bin/git", "-C", str(child), "read-tree", "--reset", "-u", target], check=True,
                       env=dict(os.environ, GIT_INDEX_FILE=str(scratch_index)), timeout=10)
        scratch_index.unlink()
    git(child, "restore", f"--source={current}", "--worktree", "--", "asset.txt")
    expected_missing, expected_present = (("fresh/new.txt", "retired/old.txt") if reverse else
                                          ("retired/old.txt", "fresh/new.txt"))
    present = child / expected_present
    absent = child / expected_missing
    assert present.is_file() and not absent.exists(), case
    if case.endswith("-missing"):
        present.unlink()
    if "-leftover" in case:
        absent.parent.mkdir(exist_ok=True)
        with absent.open("wb") as output:
            raw = subprocess.check_output(["/usr/bin/git", "-C", str(child), "cat-file", "blob", f"{current}:{expected_missing}"])
            output.write(raw if not case.endswith("-edited") else b"protected outside-record bytes")
        recovery = None
        if "-paired-" in case:
            recovery = verify_restore_paired_exclusive(
                engine, root, payload, child, admin, git_snapshot, options, receipt, absent, present, reverse)
            if recovery["refused"]:
                return recovery
        finished = verify_retire_exclusive_then_exchange(engine, root, payload, child, admin, git_snapshot, options,
                                                          receipt, absent, present, reverse)
        if recovery is not None:
            finished["paired_recovery"] = recovery
        return finished
    if case.endswith("-untracked"):
        (child / "user-untracked.txt").write_bytes(b"user data survives")
    if case.endswith("-hidden"):
        git(child, "update-index", "--skip-worktree", "--", "variant.txt")
    completed = case.endswith(("-forward", "-reverse"))
    phase = "complete-original-file" if reverse else "complete-target-file"
    payload.update(receipt_phase=phase, record_name=receipt.name, expected_receipt="", reverse_mixed_file=reverse,
                   recovery_refused_at_preview=not completed)
    (root / "submodule-checkout.json").write_text(json.dumps(payload))
    before = git_snapshot()
    retained_bytes, retained_inode = live.read_bytes(), live.stat().st_ino
    protected = [child / "variant.txt"] + ([present] if present.is_file() else [])
    identities = {path: (path.stat().st_ino, path.stat().st_mtime_ns) for path in protected}
    receipt_bytes = receipt.read_bytes()
    shown = run(engine, root, "--editor", write=True, launch_options=options, timeout=90)
    assert f"case={case} phase={phase} cleanup=true ok=true" in shown["output"] and "ERROR:" not in shown["output"], case
    after = git_snapshot()
    changes = {path for path in before[0] if before[0][path] != after[0][path]}
    assert changes == ({live} if completed else set()) and after[1:] == before[1:], case
    assert {path: (path.stat().st_ino, path.stat().st_mtime_ns) for path in protected} == identities, case
    assert receipt.read_bytes() == receipt_bytes, case
    archives = list(admin.glob("kotlin-submodule-exchange-*"))
    if completed:
        archive, = archives
        parked = archive / "retained"
        assert parked.read_bytes() == retained_bytes and parked.stat().st_ino == retained_inode, case
        assert live.read_bytes() == git(child, "cat-file", "blob", f"{destination}:asset.txt").encode(), case
        assert present.read_bytes() == git(child, "cat-file", "blob", f"{destination}:{expected_present}").encode(), case
        assert not absent.exists(), case
    else:
        assert not archives and live.stat().st_ino == retained_inode and live.read_bytes() == retained_bytes, case
        if case.endswith("-untracked"):
            assert (child / "user-untracked.txt").read_bytes() == b"user data survives", case
    return {"interrupted_exit": -9, "editor_exit": shown["exit"], "completed": completed, "reverse": reverse,
            "target_path_present": expected_present, "other_path_absent": expected_missing,
            "protected_git_state_preserved": True, "retained_inode_verified": completed}


def verify_restore_paired_exclusive(engine, root, payload, child, admin, git_snapshot, options,
                                    receipt, retained, destination_file, reverse):
    case = payload["case"]
    directory = "-paired-tree-" in case
    refused = case.endswith(("-untracked", "-edited"))
    if case.endswith("-untracked"):
        (child / "extra-user-file").write_bytes(b"untracked contents")
    source = retained.read_bytes()
    source_inode = retained.stat().st_ino
    expected = destination_file.read_bytes()
    destination_file.unlink()
    if directory:
        destination_file.parent.rmdir()
    side = "original" if reverse else "target"
    phase = f"recover-{side}-{'directory' if directory else 'file'}"
    payload.update(receipt_phase=phase, record_name=receipt.name, expected_receipt="",
                   recovery_refused_at_preview=refused, recover_then_exchange=2)
    if directory:
        payload.update(missing_directory=destination_file.parent.relative_to(child).as_posix(),
                       expected_file_count=1, restore_original_directory=reverse)
    else:
        payload.update(missing_file=destination_file.relative_to(child).as_posix(),
                       restore_original_file=reverse)
    (root / "submodule-checkout.json").write_text(json.dumps(payload))
    before = git_snapshot()
    record = receipt.read_bytes()
    ran = run(engine, root, "--editor", write=True, launch_options=options, timeout=90)
    assert f"case={case} phase={phase} cleanup=true ok=true" in ran["output"] and "ERROR:" not in ran["output"], case
    after = git_snapshot()
    assert after[1:3] == before[1:3] and receipt.read_bytes() == record, case
    assert retained.stat().st_ino == source_inode and retained.read_bytes() == source, case
    assert not list(admin.glob("kotlin-submodule-exchange-*")), case
    if refused:
        assert after == before and not destination_file.exists(), case
        if case.endswith("-untracked"):
            assert (child / "extra-user-file").read_bytes() == b"untracked contents", case
    else:
        change = {path for path in before[0] if before[0][path] != after[0][path]}
        assert destination_file in change and all(path.parent == destination_file.parent and
                                                   os.path.samefile(path, destination_file) for path in change), case
        directories = before[3] | {destination_file.parent.relative_to(child).as_posix(): [destination_file.name]}
        assert after[3] == directories and destination_file.read_bytes() == expected, case
    return {"restore_exit": ran["exit"], "refused": refused, "subtree": directory, "reverse": reverse,
            "destination_path": destination_file.relative_to(child).as_posix(),
            "source_inode_preserved": True, "protected_git_state_preserved": True}


def verify_retire_exclusive_then_exchange(engine, root, payload, child, admin, git_snapshot, options,
                                         receipt, retired, destination_file, reverse):
    case = payload["case"]
    phase = "complete-original-file" if reverse else "complete-target-file"
    name = retired.relative_to(child).as_posix()
    payload.update(receipt_phase=phase, record_name=receipt.name, expected_receipt="", reverse_mixed_file=reverse,
                   recovery_refused_at_preview=case.endswith("-edited"), mixed_next_file=name, retire_file=True,
                   mixed_more=True)
    input_file = root / "submodule-checkout.json"
    input_file.write_text(json.dumps(payload))
    before = git_snapshot()
    receipt_bytes = receipt.read_bytes()
    identity = retired.stat().st_ino
    original = retired.read_bytes()
    protected = (destination_file, child / "asset.txt", child / "variant.txt")
    preserved = {path: (path.stat().st_ino, path.read_bytes()) for path in protected}
    with retired.open("r+b") as opened:
        step = run(engine, root, "--editor", write=True, launch_options=options, timeout=90)
        assert f"case={case} phase={phase} cleanup=true ok=true" in step["output"] and "ERROR:" not in step["output"], case
        after = git_snapshot()
        assert after[1:3] == before[1:3] and receipt.read_bytes() == receipt_bytes, case
        assert {path: (path.stat().st_ino, path.read_bytes()) for path in preserved} == preserved, case
        archives = set(admin.glob("kotlin-submodule-exchange-*"))
        if case.endswith("-edited"):
            assert not archives and before == after and retired.stat().st_ino == identity, case
            return {"editor_exits": [step["exit"]], "refused": True, "protected_git_state_preserved": True}
        if case.endswith("-late-preview"):
            changed = {path for path in before[0] if before[0][path] != after[0][path]}
            assert retired in changed and all(path.parent == retired.parent and
                                              path.name.casefold() == retired.name.casefold() for path in changed), case
            assert not archives and before[1:] == after[1:] and retired.stat().st_ino == identity, case
            assert retired.read_bytes() == b"late preview edit", case
            return {"editor_exits": [step["exit"]], "refused": True, "late_inode_preserved": True,
                    "protected_git_state_preserved": True}
        archive, = archives
        retained = archive / "retained"
        record = json.loads((archive / "record.json").read_text())
        if case.endswith("-race"):
            changed = {path for path in before[0] if before[0][path] != after[0][path]}
            assert retired in changed and all(path.parent == retired.parent and
                                              path.name.casefold() == retired.name.casefold() for path in changed), case
            assert before[1:] == after[1:] and retired.stat().st_ino == identity, case
            assert retired.read_bytes() == b"changed after final comparison" and not retained.exists(), case
            assert record["prepared"] is None and record["retained_file"][1] == identity, case
            return {"editor_exits": [step["exit"]], "late_inode_restored": True, "protected_git_state_preserved": True}
        assert record["schema"] == "godot-kotlin-submodule-file-retirement-v1", case
        assert record["path"] == name and record["receipt"] == receipt.name and record["prepared"] is None, case
        assert record["destination_blob"] is None and record["retained_file"][1] == identity, case
        changed = {path for path in before[0] if before[0][path] != after[0][path]}
        assert retired in changed and all(path.parent == retired.parent and
                                          path.name.casefold() == retired.name.casefold() for path in changed), case
        directories = before[3].copy()
        parent = retired.parent.relative_to(child).as_posix()
        directories[parent] = [name for name in directories[parent] if name != retired.name]
        assert after[3] == directories, case
        assert not retired.exists() and retained.read_bytes() == original and retained.stat().st_ino == identity, case
        opened.seek(0, os.SEEK_END)
        opened.write(b"later save through retired inode")
        opened.flush()
        assert retained.read_bytes() == original + b"later save through retired inode", case
    export = verify_retained_exchange_export(engine, root, payload, archive, git_snapshot, options)
    payload.update(receipt_phase=phase, mixed_next_file="asset.txt", retire_file=False, mixed_more=False)
    input_file.write_text(json.dumps(payload))
    finished = run(engine, root, "--editor", write=True, launch_options=options, timeout=90)
    assert f"case={case} phase={phase} cleanup=true ok=true" in finished["output"] and "ERROR:" not in finished["output"], case
    final = git_snapshot()
    assert final[1:] == after[1:] and not retired.exists() and receipt.read_bytes() == receipt_bytes, case
    assert {path for path in after[0] if after[0][path] != final[0][path]} == {child / "asset.txt"}, case
    assert all((path.stat().st_ino, path.read_bytes()) == expected for path, expected in preserved.items()
               if path.name != "asset.txt"), case
    assert len(list(admin.glob("kotlin-submodule-exchange-*"))) == 2 and retained.stat().st_ino == identity, case
    return {"editor_exits": [step["exit"], finished["exit"]], "reverse": reverse, "retired": name,
            "retained_inode_verified": True, "protected_git_state_preserved": True, "export": export}


def verify_missing_then_mixed_recovery(engine, root, payload, child, admin, git_snapshot, options, receipt):
    case, original, target = payload["case"], payload["current"], payload["target"]
    reverse = case.endswith("-reverse")
    wide = "-wide-" in case
    residue = ("asset.txt", *batch_fixture_files(31)) if wide else ("asset.txt",)
    if case.endswith("-too-mixed"):
        residue = ("asset.txt", "third.txt", "variant-extra.txt", *batch_fixture_files(30))
    if reverse:
        git(child, "read-tree", target)
        git(child, "update-ref", "--no-deref", "-m", "fixture interrupted mixed deletion", "HEAD", target, original)
        git(child, "restore", f"--source={target}", "--worktree", "--", *residue)
    else:
        scratch_index = root.parent / "fixture-missing-mixed-index"
        scratch_index.write_bytes((admin / "index").read_bytes())
        subprocess.run(["/usr/bin/git", "-C", str(child), "read-tree", "--reset", "-u", target], check=True,
                       env=dict(os.environ, GIT_INDEX_FILE=str(scratch_index)), timeout=10)
        scratch_index.unlink()
        git(child, "restore", f"--source={original}", "--worktree", "--", *residue)
    missing = child / "variant.txt"
    old_file = child / "asset.txt"
    missing.unlink()
    if case.endswith("-edited"):
        old_file.write_bytes(b"protected unrelated edit")
    untracked = child / "user-extra.txt"
    if case.endswith("-untracked"):
        untracked.write_bytes(b"protected untracked file")
    refusals = case.endswith(("-edited", "-untracked", "-too-mixed"))
    phase = "recover-original-file" if reverse else "recover-target-file"
    payload.update(receipt_phase=phase, record_name=receipt.name, expected_receipt="", restore_original_file=reverse,
                   recovery_refused_at_preview=refusals, missing_file="variant.txt", recover_then_exchange=0 if refusals else len(residue))
    input_file = root / "submodule-checkout.json"
    input_file.write_text(json.dumps(payload))
    before = git_snapshot()
    receipt_bytes = receipt.read_bytes()
    index_inode = (admin / "index").stat().st_ino
    old_bytes = old_file.read_bytes()
    old_inode = old_file.stat().st_ino
    shown = run(engine, root, "--editor", write=True, launch_options=options, timeout=90)
    assert f"case={case} phase={phase} cleanup=true ok=true" in shown["output"] and "ERROR:" not in shown["output"], case
    created = git_snapshot()
    changes = {path for path in before[0] if before[0][path] != created[0][path]}
    assert changes == (set() if refusals else {missing}) and before[1:] == created[1:], case
    assert old_file.read_bytes() == old_bytes and old_file.stat().st_ino == old_inode, case
    assert not list(admin.glob("kotlin-submodule-exchange-*")), case
    assert receipt.read_bytes() == receipt_bytes, case
    result = {"interrupted_exit": -9, "first_exit": shown["exit"], "completed": not refusals, "reverse": reverse,
              "protected_state_preserved": True}
    if refusals:
        if case.endswith("-untracked"):
            assert untracked.read_bytes() == b"protected untracked file", case
        return result
    destination = original if reverse else target
    assert missing.read_bytes() == git(child, "cat-file", "blob", f"{destination}:variant.txt").encode(), case
    recovered_inode = missing.stat().st_ino
    payload.update(receipt_phase="complete-original-file" if reverse else "complete-target-file",
                   reverse_mixed_file=reverse, mixed_remaining=len(residue) - 1)
    input_file.write_text(json.dumps(payload))
    exchanged = run(engine, root, "--editor", write=True, launch_options=options, timeout=90)
    assert "cleanup=true ok=true" in exchanged["output"] and "ERROR:" not in exchanged["output"], case
    final = git_snapshot()
    assert {path for path in created[0] if final[0][path] != created[0][path]} == {old_file} and final[1:] == created[1:], case
    held, = admin.glob("kotlin-submodule-exchange-*")
    assert (held / "retained").read_bytes() == old_bytes and (held / "retained").stat().st_ino == old_inode, case
    assert missing.stat().st_ino == recovered_inode and old_file.read_bytes() == git(child, "cat-file", "blob", f"{destination}:asset.txt").encode(), case
    assert receipt.read_bytes() == receipt_bytes, case
    assert (admin / "index").stat().st_ino == index_inode, case
    result.update(exchange_exit=exchanged["exit"], requested_exchanges=len(residue),
                  recovered_inode_preserved=True, displaced_inode_preserved=True)
    return result


def batch_fixture_files(count):
    return tuple(f"extra/file-{index:02}.txt" for index in range(count))


def verify_scattered_missing_recovery(engine, root, payload, child, admin, git_snapshot, options, receipt, *, mixed=False,
                                      batch=False, mixed_staging=False):
    case, original, target = payload["case"], payload["current"], payload["target"]
    reverse = case.endswith("-reverse")
    if reverse:
        git(child, "read-tree", target)
        git(child, "update-ref", "--no-deref", "-m", "fixture interrupted scattered rollback", "HEAD", target, original)
    else:
        scratch_index = root.parent / "fixture-scattered-missing-index"
        scratch_index.write_bytes((admin / "index").read_bytes())
        subprocess.run(["/usr/bin/git", "-C", str(child), "read-tree", "--reset", "-u", target], check=True,
                       env=dict(os.environ, GIT_INDEX_FILE=str(scratch_index)), timeout=10)
        scratch_index.unlink()
    paths = ("previous/another.txt", "retired/old.txt") if reverse else ("branch/another.txt", "fresh/new.txt")
    opposite = child / "asset.txt"
    if mixed:
        paths = ("retired/old.txt", "retired/sibling.txt") if reverse else ("fresh/new.txt", "fresh/sibling.txt")
        git(child, "restore", f"--source={target if reverse else original}", "--worktree", "--", "asset.txt")
        if case.endswith("-foreign"):
            opposite.write_bytes(b"unrecorded user change")
    if case.endswith("-same-parent"):
        paths = ("asset.txt", "variant.txt")
    mixed_paths = ("asset.txt",) if mixed else ()
    if batch:
        paths = (("previous/another.txt", "retired/deep/child.bin", "retired/old.txt") if reverse else
                 ("branch/another.txt", "fresh/deep/child.bin", "fresh/new.txt"))
        if case.endswith(("-forward", "-reverse", "-too-mixed")):
            mixed_paths = ("asset.txt", "variant.txt", "variant-extra.txt", *batch_fixture_files(30)) if case.endswith("-too-mixed") else (
                "asset.txt", "variant.txt")
            git(child, "restore", f"--source={target if reverse else original}", "--worktree", "--", *mixed_paths)
        if case.endswith(("-max-files", "-wide-reverse")):
            paths = (*paths, *batch_fixture_files(29))
        if case.endswith("-missing-parent"):
            paths = ("asset.txt", "fresh/deep/lower/more.bin")
            shutil.rmtree(child / "fresh/deep/lower")
            paths_to_remove = paths[:1]
        else:
            paths_to_remove = paths
    else:
        paths_to_remove = paths
    if case.endswith("-too-many"):
        paths = (*paths, *batch_fixture_files(33 - len(paths)))
        paths_to_remove = paths
    paths = tuple(sorted(paths))
    for name in paths_to_remove:
        (child / name).unlink()
    if case.endswith("-parent-absent"):
        (child / paths[0]).parent.rmdir()
    stage = admin / "index"
    expected_stage = stage.read_bytes(), stage.stat().st_ino
    late_stage = None
    staging_refusal = case.endswith(("-stage-foreign", "-stage-hidden", "-stage-split"))
    if mixed_staging:
        # Keep one stage-zero choice from each recorded side of the transition.
        git(child, "restore", "--staged", f"--source={original if reverse else target}", "--", "asset.txt")
        cached = git(child, "ls-files", "--stage")
        assert all(git(child, "rev-parse", f"{side}:{path}").strip() in cached
                   for side, path in ((original if reverse else target, "asset.txt"),
                                      (target if reverse else original, "variant.txt"))), case
        if case.endswith("-stage-foreign"):
            user = root.parent / "user-stage"
            user.write_bytes(b"unrelated staged content")
            oid = git(child, "hash-object", "-w", str(user)).strip()
            git(child, "update-index", "--cacheinfo", "100644", oid, "asset.txt")
        elif case.endswith("-stage-hidden"):
            git(child, "update-index", "--assume-unchanged", "--", "asset.txt")
        elif case.endswith("-stage-split"):
            git(child, "update-index", "--split-index")
            assert git(child, "rev-parse", "--shared-index-path").strip(), case
        elif case.endswith("-stage-late"):
            late_stage = admin / "fixture-late-index"
            late_stage.write_bytes(stage.read_bytes())
            subprocess.run(["/usr/bin/git", "-C", str(child), "restore", "--staged", f"--source={target}", "--",
                            "variant.txt"], check=True, env=dict(os.environ, GIT_INDEX_FILE=str(late_stage)), timeout=10)
            assert late_stage.read_bytes() != stage.read_bytes(), case
            payload.update(late_recovery_index=str(late_stage), live_recovery_index=str(stage))
        expected_stage = stage.read_bytes(), stage.stat().st_ino
    original_mixed = {name: ((child / name).read_bytes(), (child / name).stat().st_ino) for name in mixed_paths}
    refused = staging_refusal or case.endswith(("-parent-absent", "-too-many", "-foreign", "-too-mixed",
                             "-missing-parent"))
    phase = "recover-original-file" if reverse else "recover-target-file"
    payload.update(receipt_phase=phase, record_name=receipt.name, expected_receipt="", restore_original_file=reverse)
    input_file = root / "submodule-checkout.json"
    record_data = receipt.read_bytes()

    def open_editor():
        input_file.write_text(json.dumps(payload))
        proof = run(engine, root, "--editor", write=True, launch_options=options, timeout=90)
        assert f"case={case} phase={payload['receipt_phase']} cleanup=true ok=true" in proof["output"], case
        assert "ERROR:" not in proof["output"] and receipt.read_bytes() == record_data, case
        return proof["exit"]

    def assert_intact(retained):
        for name, (content, inode) in retained.items():
            path = child / name
            assert path.stat().st_ino == inode and path.read_bytes() == content, case

    def assert_one_path_created(name, prior, current):
        path = child / name
        aliases = {entry for entry in current[0] if entry.is_file() and os.path.samefile(entry, path)}
        assert len(aliases) >= 1 and {entry for entry in prior[0] if prior[0][entry] != current[0][entry]} == aliases, case
        assert prior[1:3] == current[1:3], case
        shape = dict(prior[3])
        dirname = path.parent.relative_to(child).as_posix()
        if dirname != ".":
            shape[dirname] = sorted([*shape[dirname], path.name])
        assert current[3] == shape, case
        commit = original if reverse else target
        assert path.read_bytes() == git(child, "cat-file", "blob", f"{commit}:{name}").encode(), case
        return path.stat().st_ino

    restored = {}
    creation_exits = []
    exchanged = []
    exchange_exits = []
    late = case.endswith("-untracked")
    untracked = child / "user-extra.txt"
    for index, name in enumerate(paths):
        more = len(paths) - index - 1
        blocked = refused or (late and index == 1)
        if late and index == 1:
            untracked.write_bytes(b"user data between sessions")
        payload.update(missing_file=name, recover_more_missing=more, recovery_refused_at_preview=blocked,
                       recover_then_exchange=len(mixed_paths) if not more else 0)
        before = git_snapshot()
        creation_exits.append(open_editor())
        after = git_snapshot()
        assert_intact(original_mixed)
        assert_intact(restored)
        if late_stage is not None:
            assert not late_stage.exists() and not (child / name).exists(), case
            assert stage.stat().st_ino != expected_stage[1] and stage.read_bytes() != expected_stage[0], case
            assert {entry for entry in before[0] if before[0][entry] != after[0][entry]} == {stage}, case
            assert before[1:] == after[1:], case
            break
        assert (stage.read_bytes(), stage.stat().st_ino) == expected_stage, case
        if blocked:
            assert after == before, case
            if late:
                assert untracked.read_bytes() == b"user data between sessions", case
            break
        inode = assert_one_path_created(name, before, after)
        restored[name] = ((child / name).read_bytes(), inode)
        assert all(not (child / residual).exists() for residual in paths[index + 1:]), case

    complete = len(restored) == len(paths)
    if complete:
        payload.update(receipt_phase="complete-original-file" if reverse else "complete-target-file",
                       reverse_mixed_file=reverse, recovery_refused_at_preview=False, mixed_stage_preserved=mixed_staging)
        for index, name in enumerate(mixed_paths):
            archives = set(admin.glob("kotlin-submodule-exchange-*"))
            before = git_snapshot()
            payload.update(mixed_next_file=name, mixed_more=index + 1 < len(mixed_paths))
            exchange_exits.append(open_editor())
            after = git_snapshot()
            assert {entry for entry in before[0] if before[0][entry] != after[0][entry]} == {child / name}, case
            assert before[1:] == after[1:], case
            held, = set(admin.glob("kotlin-submodule-exchange-*")) - archives
            retained = held / "retained"
            assert (retained.read_bytes(), retained.stat().st_ino) == original_mixed[name], case
            desired = original if reverse else target
            assert (child / name).read_bytes() == git(child, "cat-file", "blob", f"{desired}:{name}").encode(), case
            exchanged.append(name)
            assert_intact(restored)
            assert (stage.read_bytes(), stage.stat().st_ino) == expected_stage, case
            assert_intact({unchanged: original_mixed[unchanged] for unchanged in mixed_paths if unchanged not in exchanged})
    return {"interrupted_exit": -9, "creation_exits": creation_exits, "exchange_exits": exchange_exits,
            "reverse": reverse, "completed": complete, "restored_files": list(restored),
            "exchanged_files": exchanged, "requested_files": list(paths),
            "refused_after_first": late and len(restored) == 1,
            "mixed_staging": mixed_staging, "stage_replaced_by_fixture_only": late_stage is not None,
            "protected_state_preserved": True}


def verify_missing_recorded_shared_index(engine, root, payload, child, admin, git_snapshot, options, receipt):
    case = payload["case"]
    original, target = payload["current"], payload["target"]
    backup_case = case.removeprefix("receipt-before-missing-shared-index-backup-") if "-backup-" in case else ""
    selected = target if case.endswith("-target") else original
    other = original if selected == target else target
    tool = Path(options["GODOT_KOTLIN_LINKED_PULL_TOOL"]).with_name("submodule_step_receipt.py")
    command = [sys.executable, "-B", str(tool), str(root)]
    env = dict(os.environ, HOME=str(root.parent / "home"), **{
        "GODOT_KOTLIN_VCS_WRITABLE_ROOT": str(root), "GODOT_KOTLIN_VCS_SWITCH_WORKTREE_ROOT": str(root),
    })

    def invoke(*args, environment=env):
        result = subprocess.run([*command, *args], env=environment, capture_output=True, text=True, timeout=30)
        return result.returncode, json.loads(result.stdout)

    git(child, "read-tree", "--empty")
    entries = subprocess.check_output(["/usr/bin/git", "-C", str(child), "ls-tree", "-rz", selected], timeout=10)
    rows = b"".join(info.replace(b" blob ", b" ") + b"\t" + path + b"\0"
                   for info, path in (row.split(b"\t", 1) for row in entries[:-1].split(b"\0")))
    subprocess.run(["/usr/bin/git", "-C", str(child), "-c", "index.version=2", "update-index", "-z", "--index-info"],
                   input=rows, check=True, timeout=10)
    unverifiable = case.endswith("-stats") or bool(backup_case)
    if unverifiable:
        git(child, "update-index", "--refresh")
    git(child, "-c", "splitIndex.sharedIndexExpire=never", "update-index", "--split-index")
    active = (child / git(child, "rev-parse", "--shared-index-path").strip()).resolve()
    if not unverifiable or backup_case in ("mixed", "foreign"):
        if case.endswith("-foreign"):
            sample = root.parent / "foreign-split-fixture.bin"
            sample.write_bytes(b"unrecorded staged blob")
            blob = git(child, "hash-object", "-w", "--no-filters", str(sample)).strip()
        else:
            blob = git(child, "rev-parse", f"{other}:asset.txt").strip()
        git(child, "-c", "core.splitIndex=true", "-c", "splitIndex.maxPercentChange=100",
            "-c", "splitIndex.sharedIndexExpire=never", "update-index", "--cacheinfo", "100644", blob, "asset.txt")
        assert (child / git(child, "rev-parse", "--shared-index-path").strip()).resolve() == active, case
    original_stage = git(child, "ls-files", "--stage", "-z")
    digest = hashlib.sha256(active.read_bytes()).hexdigest()
    expected_bytes = active.read_bytes()
    backup = None
    if backup_case:
        backup_directory = root.parent / "private shared-index backup"
        backup_directory.mkdir(mode=0o700)
        backup = backup_directory / active.name
        candidate = expected_bytes if backup_case != "bad-hash" else b"DIRC" + bytes(64)
        if backup_case == "wrong-shard":
            probe = root.parent / "unreferenced-shard.git"
            subprocess.run(["/usr/bin/git", "init", "--quiet", "--bare", "--template=", str(probe)], check=True, timeout=10)
            probe_command = ["/usr/bin/git", f"--git-dir={probe}", f"--work-tree={child}"]
            subprocess.run([*probe_command, "-c", "index.version=2", "update-index", "-z", "--index-info"],
                           input=rows, check=True, timeout=10)
            subprocess.run([*probe_command, "update-index", "--split-index"], check=True, timeout=10)
            unreferenced, = probe.glob("sharedindex.*")
            assert unreferenced.name != active.name, case
            backup = backup_directory / unreferenced.name
            candidate = unreferenced.read_bytes()
        backup.write_bytes(candidate)
        backup.chmod(0o600)
    active.unlink()
    unrelated = admin / ("sharedindex." + "0" * (len(active.name) - len("sharedindex.")))
    unrelated.write_bytes(b"private fixture unrelated shared index bytes")
    local_edit = child / "user-kept-untracked.bin"
    local_edit.write_bytes(b"untracked bytes that index recovery may not modify")
    missing = subprocess.run(["/usr/bin/git", "-C", str(child), "ls-files", "--stage"],
                             capture_output=True, text=True, timeout=10)
    assert missing.returncode != 0 and active.name in missing.stderr, case
    failed_repair = invoke("--inspect-repair-index", receipt.name)
    assert failed_repair[0] == 1, case
    print(f"VCS_SHARED_INDEX_BASE case={case} git_exit={missing.returncode} old_repair_exit={failed_repair[0]}")
    before = git_snapshot()
    protected = (admin / "index", admin / "HEAD", admin / "logs/HEAD", receipt, unrelated,
                 *[path for path in child.rglob("*") if path.is_file()], *((backup,) if backup else ()))

    def custody():
        return {path: (path.lstat().st_ino, path.lstat().st_mtime_ns, path.read_bytes()) for path in protected}

    original_custody = custody()
    editor_exits = []

    def menu(**fields):
        (root / "submodule-checkout.json").write_text(json.dumps({**payload, "record_name": receipt.name,
            "expected_receipt": "", "receipt_phase": "recover-shared-index", **fields}))
        result = run(engine, root, "--editor", write=True, launch_options=options, timeout=90)
        assert f"case={case} phase=recover-shared-index cleanup=true ok=true" in result["output"], case
        assert "ERROR:" not in result["output"], case
        editor_exits.append(result["exit"])

    preview_exit, preview = invoke("--inspect-missing-shared-index", receipt.name)
    if backup_case:
        assert preview_exit == 1 and "exact deterministic base" in preview["reason"], (case, preview)
        verified_old_message = preview["reason"]
        print(f"VCS_SHARED_INDEX_WITHOUT_BACKUP case={case} exit={preview_exit} reason={verified_old_message}", flush=True)
        backup_flags = ("--shared-index-backup", str(backup))
        selected_backup = {"backup_shard": str(backup)}
        if backup_case == "symlink":
            alternate = backup.parent / "private-backup-source"
            backup.rename(alternate)
            backup.symlink_to(alternate)
            original_custody[backup] = (backup.lstat().st_ino, backup.lstat().st_mtime_ns, expected_bytes)
        preview_exit, preview = invoke("--inspect-missing-shared-index", receipt.name, *backup_flags)
        if backup_case in ("bad-hash", "foreign", "symlink", "wrong-shard"):
            reason = {"bad-hash": "do not match the Git checksum", "foreign": "outside the two recorded trees",
                      "symlink": "physically canonical", "wrong-shard": "does not reference this exact backup shard"}[backup_case]
            assert preview_exit == 1 and reason in preview["reason"], (case, preview)
            menu(**selected_backup, shard_preview_refusal=reason)
            assert not active.exists() and custody() == original_custody and git_snapshot() == before, case
            return {"backup_refused": backup_case, "reason": reason, "preserved": True, "editor_exits": editor_exits,
                    "without_backup_exit": 1, "without_backup_reason": verified_old_message}
        assert preview_exit == 0 and preview["shard"] == active.name and preview["sha256"] == digest, (case, preview)
        menu_fields = {**selected_backup, "shard_name": active.name, "shard_digest": digest,
                       "shard_entries": preview["entries"], "shard_path": str(active)}
        if backup_case == "late":
            copy = backup.parent / "replace-emitter"
            copy.write_bytes(expected_bytes)
            copy.chmod(0o600)
            menu(**menu_fields, late_shard_source=str(copy), late_shard_destination=str(backup),
                 late_shard_refusal="changed after confirmation opened")
            assert backup.lstat().st_ino != original_custody[backup][0] and backup.read_bytes() == expected_bytes, case
            original_custody[backup] = (backup.lstat().st_ino, backup.lstat().st_mtime_ns, expected_bytes)
            assert not active.exists() and custody() == original_custody and git_snapshot() == before, case
            return {"backup_refused": backup_case, "preserved": True, "editor_exits": editor_exits,
                    "without_backup_exit": 1, "without_backup_reason": verified_old_message}
        menu(**menu_fields, cancel_shard=True)
        assert not active.exists() and custody() == original_custody and git_snapshot() == before, case
        menu(**menu_fields)
        assert active.read_bytes() == expected_bytes and custody() == original_custody and git_snapshot() == before, case
        assert git(child, "ls-files", "--stage", "-z") == original_stage, case
        return {"restored_stat_backed_shard": True, "mixed_staging": backup_case == "mixed", "shard": active.name,
                "sha256": digest, "entries": preview["entries"], "preserved": True, "editor_exits": editor_exits,
                "without_backup_exit": 1, "without_backup_reason": verified_old_message}
    if unverifiable or case.endswith("-foreign"):
        reason = "exact deterministic base" if unverifiable else "outside the two recorded trees"
        assert preview_exit == 1 and reason in preview["reason"], (case, preview)
        menu(shard_preview_refusal=reason)
        assert not active.exists() and custody() == original_custody and git_snapshot() == before, case
        return {"refused_unknown_base": unverifiable, "refused_foreign_stage": not unverifiable,
                "preserved": True, "editor_exits": editor_exits, "old_repair_exit": failed_repair[0]}
    assert preview_exit == 0 and preview["shard"] == active.name and preview["sha256"] == digest, (case, preview)
    assert not active.exists() and custody() == original_custody and git_snapshot() == before, case
    menu_fields = {"shard_name": active.name, "shard_digest": digest, "shard_entries": preview["entries"],
                   "shard_path": str(active)}
    if case.endswith(("-menu-primary", "-menu-occupied")):
        replacement = admin / "fixture-late-shard-entry"
        primary_replacement = case.endswith("-menu-primary")
        destination = admin / "index" if primary_replacement else active
        replacement.write_bytes(destination.read_bytes() if primary_replacement else b"late occupied shared index slot")
        expected_inode, expected_content = replacement.lstat().st_ino, replacement.read_bytes()
        menu(**menu_fields, late_shard_source=str(replacement), late_shard_destination=str(destination),
             late_shard_refusal="changed after confirmation opened" if primary_replacement else "already present")
        assert (destination.lstat().st_ino, destination.read_bytes()) == (expected_inode, expected_content), case
        if primary_replacement:
            assert not active.exists(), case
            original_custody[destination] = (destination.lstat().st_ino, destination.lstat().st_mtime_ns, expected_content)
        assert custody() == original_custody and git_snapshot() == before, case
        return {"late_menu_primary_refused": primary_replacement, "late_menu_occupant_refused": not primary_replacement,
                "preserved": True, "editor_exits": editor_exits, "old_repair_exit": failed_repair[0]}
    if case.endswith("-refusals"):
        denied = dict(env)
        denied.pop("GODOT_KOTLIN_VCS_SWITCH_WORKTREE_ROOT")
        commands = ("--recover-shared-index", receipt.name, preview["index"])
        assert invoke(*commands, environment=denied)[0] == 1, case
        lock = admin / "index.lock"
        lock.write_bytes(b"original user lock")
        assert invoke(*commands)[0] == 1 and lock.read_bytes() == b"original user lock", case
        lock.unlink()
        active.write_bytes(b"new live contents in the expected shared slot")
        occupied = active.lstat().st_ino, active.read_bytes()
        assert invoke(*commands)[0] == 1 and occupied == (active.lstat().st_ino, active.read_bytes()), case
        active.unlink()
        primary = admin / "index"
        replacement = admin / "fixture-identical-index-copy"
        replacement.write_bytes(primary.read_bytes())
        os.replace(replacement, primary)
        original_custody[primary] = (primary.lstat().st_ino, primary.lstat().st_mtime_ns, primary.read_bytes())
        assert invoke(*commands)[0] == 1 and not active.exists() and custody() == original_custody, case
        assert git_snapshot() == before, case
        return {"refused_lock": True, "refused_occupied": True, "refused_grant": True, "refused_primary_replacement": True,
                "preserved": True, "old_repair_exit": failed_repair[0]}
    menu(**menu_fields, cancel_shard=True)
    assert not active.exists() and custody() == original_custody, case
    menu(**menu_fields)
    assert active.read_bytes() == expected_bytes, case
    assert custody() == original_custody and git_snapshot() == before, case
    assert git(child, "ls-files", "--stage", "-z") == original_stage, case
    assert invoke("--inspect-missing-shared-index", receipt.name)[0] == 1, case
    return {"shard": active.name, "sha256": digest, "entries": preview["entries"], "preserved": True, "editor_exits": editor_exits,
            "menu_cancel_preserved": True,
            "base_tree": "target" if selected == target else "original", "old_repair_exit": failed_repair[0]}


def inject_whole_index_boundary(tool, injection):
    source = tool.read_text()
    marker = '        os.replace("index.lock", "index", src_dir_fd=admin_fd, dst_dir_fd=admin_fd)\n        try:\n'
    assert source.count(marker) == 1
    replace, follow = marker.splitlines(keepends=True)
    tool.write_text(source.replace(marker, replace + injection + follow))
    return source


def wait_for_whole_ref_release(admin):
    deadline = time.monotonic() + 4
    while (admin / "HEAD.lock").exists() and time.monotonic() < deadline:
        time.sleep(0.02)
    assert not (admin / "HEAD.lock").exists() and not (admin / "index.lock").exists()


def verify_restore_whole_checkout(root, payload, child, admin, git_snapshot, options, receipt, archive, old_index, menu, exits):
    case = payload["case"].removeprefix("receipt-before-finish-whole-restore-")
    original, target = payload["current"], payload["target"]
    primary, head, reflog = (admin / name for name in ("index", "HEAD", "logs/HEAD"))
    stage_only = case == "stage-only"
    expected_head = original if stage_only else target
    assert git(child, "rev-parse", "HEAD").strip() == expected_head and archive.read_bytes() == old_index, case
    private_index = root.parent / "whole-original-index"
    private_index.write_bytes(primary.read_bytes())
    subprocess.run(["/usr/bin/git", "-C", str(child), "read-tree", "--reset", "-u", original], check=True,
                   env=dict(os.environ, GIT_INDEX_FILE=str(private_index)), timeout=10)
    private_index.unlink()
    if case == "foreign-head":
        git(child, "update-ref", "--no-deref", "-m", "fixture unowned reverse transition", "HEAD", original, target)
        git(child, "update-ref", "--no-deref", "-m", "fixture unowned target transition", "HEAD", target, original)

    before = git_snapshot()
    receipt_before = receipt.lstat().st_ino, receipt.read_bytes()
    archive_before = archive.lstat().st_ino, archive.read_bytes()
    worktree = {path: (path.lstat().st_ino, path.read_bytes()) for path in child.rglob("*") if path.is_file()}
    restored_menu = {"receipt_phase": "restore-whole-checkout", "whole_index_only": stage_only}

    def custody(allowed=(), archived=archive):
        after = git_snapshot()
        assert before[1:] == after[1:] and set(before[0]) == set(after[0]), case
        assert {path for path in before[0] if before[0][path] != after[0][path]} <= set(allowed), case
        assert (receipt.lstat().st_ino, receipt.read_bytes()) == receipt_before, case
        assert (archived.lstat().st_ino, archived.read_bytes()) == archive_before, case
        assert {path: (path.lstat().st_ino, path.read_bytes()) for path in child.rglob("*") if path.is_file()} == worktree, case

    if case in ("no-archive", "foreign-head"):
        if case == "no-archive":
            parked = archive.parent.with_name("fixture-retained-original-index-directory")
            archive.parent.rename(parked)
            source = parked / archive.name
            reason = "no verified original index custody"
        else:
            source = archive
            reason = "was not the verified whole-step completion"
        menu(**restored_menu, whole_preview_refusal=reason)
        custody(archived=source)
        return {"editor_exits": exits, "preserved": True, "refused_restore": case}
    if case in ("late-file", "late-archive"):
        if case == "late-archive":
            rival = root.parent / "fixture-late-original-index"
            rival.write_bytes(old_index)
            rival.chmod(0o600)
            menu(**restored_menu, whole_archive_replacement=str(rival), whole_apply_refusal="changed after confirmation opened")
            assert archive.lstat().st_ino != archive_before[0], case
            archive_before = archive.lstat().st_ino, old_index
            custody()
        else:
            late_file = child / "asset.txt"
            late_edit = "user edit to original working file after preview"
            menu(**restored_menu, whole_late_edit=late_edit, whole_apply_refusal="submodule file bytes differ")
            worktree[late_file] = late_file.lstat().st_ino, late_edit.encode()
            custody((late_file,))
        return {"editor_exits": exits, "preserved": True, "refused_restore": case}
    if case == "interrupted":
        tool = Path(options["GODOT_KOTLIN_LINKED_PULL_TOOL"]).with_name("submodule_step_receipt.py")
        boundary = root.parent / "whole-original-index-published"
        original_tool = inject_whole_index_boundary(tool, f"        Path({str(boundary)!r}).touch()\n        os.kill(os.getpid(), 9)\n")
        menu(**restored_menu, whole_apply_refusal="tool produced no usable report")
        tool.write_text(original_tool)
        wait_for_whole_ref_release(admin)
        assert boundary.exists() and primary.read_bytes() == old_index and head.read_text().strip() == target, case
        custody((primary,))
        before = git_snapshot()
        preserved_inode = primary.lstat().st_ino
        menu(**restored_menu, whole_staged=True)
        assert primary.lstat().st_ino == preserved_inode, case
        custody((head, reflog))
    else:
        menu(**restored_menu, whole_cancel=True)
        custody()
        menu(**restored_menu)
        custody((primary,) if stage_only else (primary, head, reflog))
    assert git(child, "rev-parse", "HEAD").strip() == original and primary.read_bytes() == old_index, case
    assert git(child, "diff", "--cached", "--quiet", original) == "", case
    menu(**restored_menu, whole_preview_refusal="already restored")
    assert primary.read_bytes() == old_index and not (admin / "HEAD.lock").exists() and not (admin / "index.lock").exists(), case
    return {"editor_exits": exits, "preserved": True, "restored": True, "index_only": stage_only,
            "exact_original_index_sha256": hashlib.sha256(old_index).hexdigest(),
            "resumed_only_head_with_same_index_inode": case == "interrupted"}


def verify_whole_checkout(engine, root, payload, child, admin, git_snapshot, options, receipt):
    case = payload["case"].removeprefix("receipt-before-finish-whole-")
    original, target = payload["current"], payload["target"]
    primary = admin / "index"
    old_index = primary.read_bytes()
    archive = admin / ("kotlin-submodule-finish-index-" + receipt.name) / "original-index"
    private_index = root.parent / "whole-target-index"
    private_index.write_bytes(old_index)
    subprocess.run(["/usr/bin/git", "-C", str(child), "read-tree", "--reset", "-u", target], check=True,
                   env=dict(os.environ, GIT_INDEX_FILE=str(private_index)), timeout=10)
    private_index.unlink()
    assert primary.read_bytes() == old_index and git(child, "rev-parse", "HEAD").strip() == original, case
    expected_worktree = {path: (path.lstat().st_ino, path.read_bytes()) for path in child.rglob("*") if path.is_file()}
    receipt_before = receipt.lstat().st_ino, receipt.read_bytes()
    exits = []

    def menu(**fields):
        (root / "submodule-checkout.json").write_text(json.dumps({**payload, "record_name": receipt.name,
            "expected_receipt": "", "receipt_phase": "finish-whole-checkout", "whole_archive": str(archive), **fields}))
        observed = run(engine, root, "--editor", write=True, launch_options=options, timeout=90)
        phase = fields.get("receipt_phase", "finish-whole-checkout")
        assert f"phase={phase} cleanup=true ok=true" in observed["output"], case
        assert "ERROR:" not in observed["output"], case
        exits.append(observed["exit"])

    def protected(before, allowed=()):
        actual = git_snapshot()
        assert actual[1:] == before[1:] and set(actual[0]) == set(before[0]), case
        assert {path for path in before[0] if actual[0][path] != before[0][path]} <= set(allowed), case
        assert (receipt.lstat().st_ino, receipt.read_bytes()) == receipt_before, case
        assert {path: (path.lstat().st_ino, path.read_bytes()) for path in child.rglob("*") if path.is_file()} == expected_worktree, case

    if case == "foreign":
        git(child, "update-index", "--assume-unchanged", "--", "asset.txt")
        before = git_snapshot()
        menu(whole_preview_refusal="hidden or skipped entries")
        protected(before)
        assert not archive.exists() and git(child, "rev-parse", "HEAD").strip() == original, case
        return {"editor_exits": exits, "preserved": True, "refusal": case}
    before = git_snapshot()
    if case == "late-file":
        late_file = child / "asset.txt"
        late_edit = "new bytes in the target path after reviewing"
        menu(whole_late_edit=late_edit, whole_apply_refusal="submodule file bytes differ")
        assert late_file.read_bytes() == late_edit.encode(), case
        expected_worktree[late_file] = late_file.lstat().st_ino, late_edit.encode()
        protected(before, (late_file,))
        assert not archive.exists() and git(child, "rev-parse", "HEAD").strip() == original, case
        return {"editor_exits": exits, "preserved": True, "refusal": case}

    interrupted = case in ("interrupted", "relock", "tampered", "restore-stage-only")
    staged_identity = None
    if interrupted:
        tool = Path(options["GODOT_KOTLIN_LINKED_PULL_TOOL"]).with_name("submodule_step_receipt.py")
        witness = root.parent / "whole-after-index-publication"
        injection = f"        Path({str(witness)!r}).write_text('index was published')\n"
        if case == "relock":
            injection += '''        competing = os.open("index.lock", os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600, dir_fd=admin_fd)
        os.write(competing, b"independent Git writer owns this lock")
        os.close(competing)
'''
            reason = "HEAD stayed at the original commit"
        else:
            injection += "        os.kill(os.getpid(), 9)\n"
            reason = "tool produced no usable report"
        source = inject_whole_index_boundary(tool, injection)
        menu(whole_apply_refusal=reason)
        tool.write_text(source)
        assert witness.read_text() == "index was published", case
        assert archive.read_bytes() == old_index and primary.read_bytes() != old_index, case
        assert git(child, "rev-parse", "HEAD").strip() == original, case
        assert git(child, "diff", "--cached", "--quiet", target) == "", case
        changed = (primary, admin / "index.lock") if case == "relock" else (primary,)
        protected(before, changed)
        if case == "relock":
            independent = admin / "index.lock"
            assert independent.read_bytes() == b"independent Git writer owns this lock", case
            independent.unlink()
        wait_for_whole_ref_release(admin)
        if case == "restore-stage-only":
            return verify_restore_whole_checkout(root, payload, child, admin, git_snapshot, options, receipt, archive, old_index, menu, exits)
        before = git_snapshot()
        staged_identity = primary.lstat().st_ino
        if case == "tampered":
            archive.write_bytes(b"unknown original index custody")
            menu(whole_preview_refusal="custody does not match")
            protected(before)
            assert archive.read_bytes() == b"unknown original index custody", case
            return {"editor_exits": exits, "preserved": True, "refusal": case, "stage_only": True}
    else:
        menu(whole_cancel=True)
        protected(before)
        assert not archive.exists(), case
    menu(whole_staged=interrupted)
    assert git(child, "rev-parse", "HEAD").strip() == target, case
    assert git(child, "diff", "--cached", "--quiet", target) == "", case
    assert staged_identity is None or primary.lstat().st_ino == staged_identity, case
    assert archive.read_bytes() == old_index and not (admin / "index.lock").exists() and not (admin / "HEAD.lock").exists(), case
    log = admin / "logs/HEAD"
    protected(before, (admin / "HEAD", log) if interrupted else (primary, admin / "HEAD", log))
    if case.startswith("restore-"):
        return verify_restore_whole_checkout(root, payload, child, admin, git_snapshot, options, receipt, archive, old_index, menu, exits)
    return {"editor_exits": exits, "preserved": True, "finished": True, "original_index_preserved": True,
            "retained_index_sha256": hashlib.sha256(old_index).hexdigest(), "resumed": interrupted,
            "only_head_changed_on_resume": interrupted, "fault": case if interrupted else None}


def verify_interrupted_submodule_receipt(engine, root, payload, repositories, admins, git_snapshot, *, retry=False, rollback=False, partial=False, rewind=False, restage=False, group=False):
    case = payload["case"]
    child, sibling = repositories[2:4]
    split_case = case.removeprefix("receipt-before-partial-split-") if "-partial-split-" in case else ""
    split_positive = split_case == "complete"
    split_witness = {}
    split_custody = {}
    target = payload["target"]
    input_file = root / "submodule-checkout.json"
    tool_home = root.parent / "submodule-receipt-tools"
    tool_home.mkdir(exist_ok=True)
    for name in ("linked_pull_apply.py", "linked_pull_recovery.py", "submodule_step_receipt.py"):
        shutil.copy2(ROOT / name, tool_home / name)
    if case.endswith(("-mixed-file-race", "-leftover-race")):
        tool = tool_home / "submodule_step_receipt.py"
        source = tool.read_text()
        injection = """
# Inject a fixture writer immediately before the first real rename swap.
_real_rename = MacFiles.rename
_test_writer_ran = False
def _rename_after_comparison(self, source, source_name, destination, destination_name, operation):
    global _test_writer_ran
    if operation == 2 and source_name == "asset.txt" and destination_name == "retained" and not _test_writer_ran:
        _test_writer_ran = True
        fd = os.open(source_name, os.O_WRONLY | os.O_TRUNC, dir_fd=source)
        try:
            os.write(fd, b"changed after final comparison")
            os.fsync(fd)
        finally:
            os.close(fd)
    return _real_rename(self, source, source_name, destination, destination_name, operation)
MacFiles.rename = _rename_after_comparison

"""
        if case.endswith("-leftover-race"):
            injection = injection.replace('operation == 2 and source_name == "asset.txt"',
                                          'operation == 4 and source_name == "old.txt"')
        tool.write_text(source.replace("if __name__ == \"__main__\":", injection + "if __name__ == \"__main__\":"))
    options = {"GODOT_KOTLIN_VCS_SWITCH_WORKTREE_ROOT": str(root)}
    if case != "receipt-no-tool":
        options.update(GODOT_KOTLIN_LINKED_PULL_PYTHON=str(Path(sys.executable).resolve()),
                       GODOT_KOTLIN_LINKED_PULL_TOOL=str(tool_home / "linked_pull_apply.py"))
    if split_case and restage in ("finish", "finish-before-head"):
        git(child, "update-index", "--split-index")
    before = git_snapshot()
    original_stage = git(child, "ls-files", "--stage")
    payload.update(receipt_phase="interruption", expected_receipt="Git could not save the submodule recovery record.")
    input_file.write_text(json.dumps(payload))
    records = admins[0] / "kotlin-submodule-step-receipts"
    if case == "receipt-no-tool":
        no_tool = run(engine, root, "--editor", write=True, launch_options=options, timeout=90)
        assert "case=receipt-no-tool phase=interruption cleanup=true ok=true" in no_tool["output"], case
        assert "ERROR:" not in no_tool["output"] and git_snapshot() == before and not records.exists(), case
        return {"exit": no_tool["exit"], "witness_refused": True, "protected_git_state_preserved": True}

    env = {name: value for name, value in os.environ.items() if not name.startswith("GODOT_KOTLIN_VCS_")}
    env.update(HOME=str(root.parent / "home"), LANG="en_US.UTF-8", LC_ALL="en_US.UTF-8",
               GODOT_KOTLIN_VCS_WRITABLE_ROOT=str(root), **options)
    if case.startswith("receipt-after-group-apply-batch-"):
        return verify_batch_group_forward(engine, root, payload, child, sibling, admins, git_snapshot, options, env)
    killed = subprocess.run([str(engine), "--headless", "--path", str(root), "--editor"], cwd=root,
                            env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=90)
    print(killed.stdout, end="")
    assert killed.returncode == -signal.SIGKILL and EXPECTED_VERSION in killed.stdout and "ERROR:" not in killed.stdout, case
    saved = list(records.iterdir())
    assert len(saved) == 1 and hashlib.sha256(saved[0].read_bytes()).hexdigest() == saved[0].name, case
    after = git_snapshot()
    assert after[1:] == before[1:], case
    moved = group or case in ("receipt-after", "receipt-foreign") or case.startswith("receipt-rollback-")
    permitted = {child / "asset.txt", admins[2] / "HEAD", admins[2] / "index", admins[2] / "logs/HEAD"} if moved else set()
    assert {path for path in before[0] if before[0][path] != after[0][path]} <= permitted, case
    assert git(child, "rev-parse", "HEAD").strip() == (target if moved else payload["current"]), case
    assert git(sibling, "rev-parse", "HEAD").strip() == payload["current"], case
    if restage == "finish-whole":
        return verify_whole_checkout(engine, root, payload, child, admins[2], git_snapshot, options, saved[0])

    if restage == "recover-shared-index":
        result = verify_missing_recorded_shared_index(engine, root, payload, child, admins[2], git_snapshot, options, saved[0])
        return {**result, "interruption_exit": killed.returncode}
    if restage in ("recover-scattered-missing", "recover-paired-missing-and-mixed", "recover-bounded-missing",
                  "recover-missing-with-mixed-staging"):
        return verify_scattered_missing_recovery(engine, root, payload, child, admins[2], git_snapshot, options, saved[0],
                                                 mixed=restage == "recover-paired-missing-and-mixed",
                                                 batch=restage in ("recover-bounded-missing", "recover-missing-with-mixed-staging"),
                                                 mixed_staging=restage == "recover-missing-with-mixed-staging")
    if restage == "recover-missing-and-mixed":
        return verify_missing_then_mixed_recovery(engine, root, payload, child, admins[2], git_snapshot, options, saved[0])
    if restage == "complete-mixed-path-set":
        return verify_mixed_recovery_path_set(engine, root, payload, child, admins[2], git_snapshot, options, saved[0])
    if restage == "complete-bounded-mixed-files":
        if "-grouped-" in case:
            exchanged = verify_grouped_mixed_exchange(engine, root, payload, child, admins[2], git_snapshot, options, saved[0])
            return {**exchanged, "interruption_exit": killed.returncode}
        return verify_bounded_mixed_exchange(engine, root, payload, child, admins[2], git_snapshot, options, saved[0])
    if restage == "complete-two-mixed-files":
        return verify_two_file_mixed_recovery(engine, root, payload, child, admins[2], git_snapshot, options, saved[0])
    if restage in ("complete-target-file", "complete-original-file", "export-retained-exchange", "export-exchange-history", "export-exact-receipt"):
        historical = restage in ("export-exchange-history", "export-exact-receipt")
        payload["exact_receipt"] = restage == "export-exact-receipt"
        export_retained = historical or restage == "export-retained-exchange"
        reverse = restage == "complete-original-file" or export_retained and case.endswith("-target")
        return verify_complete_mixed_submodule_file(engine, root, payload, child, admins[2], git_snapshot, options, saved[0],
                                                   reverse=reverse, export_retained=export_retained, historical=historical)
    if restage in ("recover-grouped-directories", "recover-grouped-files", "recover-grouped-mixed"):
        original = "-original-direction" in case
        if original:
            git(child, "update-ref", "--no-deref", "-m", "fixture published target", "HEAD", target, payload["current"])
        else:
            git(child, "read-tree", "--reset", "-u", target)
        finished_ancestor = "-mixed-small-ancestor-partial-finished-" in case
        single_opposite = not finished_ancestor and any(marker in case for marker in (
            "-mixed-absent-structure-", "-mixed-partial-structure-", "-mixed-absent-and-partial-structure-",
            "-mixed-combined-cap-structure-", "-mixed-only-structure-", "-mixed-partial-structures-",
            "-mixed-small-partial-ordinary-", "-mixed-small-ancestor-partial-"))
        if "-mixed-pending-structure-" in case or single_opposite:
            stems = ("reshape" if original else "flatten",) if single_opposite else ("flatten", "reshape")
            for stem in stems:
                slot = child / stem
                if slot.is_dir():
                    shutil.rmtree(slot)
                else:
                    slot.unlink()
            opposite = STRUCTURAL_TARGET if original else STRUCTURAL_ORIGINAL
            if any(marker in case for marker in (
                    "-mixed-partial-structures-", "-mixed-small-partial-ordinary-", "-mixed-small-ancestor-partial-")):
                count = 17 if "-mixed-partial-structures-" in case else 3
                opposite = opposite | structural_interior_files(stems[0], count)
            for name, contents in opposite.items():
                if name.split("/", 1)[0] not in stems:
                    continue
                path = child / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(contents)
        if restage == "recover-grouped-files":
            recovered = verify_grouped_missing_submodule_files(
                engine, root, payload, child, admins[2], git_snapshot, options, saved[0], original=original)
            return {**recovered, "interruption_exit": killed.returncode}
        return verify_sequential_missing_submodule_directories(
            engine, root, payload, child, admins[2], git_snapshot, options, saved[0], original=original, grouped=True,
            mixed_grouped=restage == "recover-grouped-mixed")
    if restage in ("recover-directory", "recover-original-directory", "recover-directory-and-mixed", "recover-directory-with-mixed-staging"):
        mixed_directory = restage in ("recover-directory-and-mixed", "recover-directory-with-mixed-staging")
        original_directory = restage == "recover-original-directory" or mixed_directory and case.endswith("-target")
        return verify_missing_submodule_directory(engine, root, payload, child, admins[2], git_snapshot, options, saved[0],
                                                   original=original_directory, mixed=mixed_directory,
                                                   mixed_staging=restage == "recover-directory-with-mixed-staging")
    if restage in ("recover-file", "recover-nested-file", "recover-original-file"):
        return verify_missing_submodule_target(engine, root, payload, child, admins[2], git_snapshot, options, saved[0],
                                               original_file=restage == "recover-original-file")
    if restage == "recover-absent-structural":
        return verify_missing_submodule_structural_slot(engine, root, payload, child, admins[2], git_snapshot, options, saved[0])
    if restage in ("complete-mixed-ordinary", "complete-mixed-structural", "export-retained-structural"):
        return verify_structural_submodule_completion(engine, root, payload, child, admins[2], git_snapshot, options,
                                                      saved[0], export_retained=restage == "export-retained-structural",
                                                      ordinary=restage == "complete-mixed-ordinary")
    if restage == "export-mixed-structural":
        return verify_structural_submodule_export(engine, root, payload, child, admins, git_snapshot, options, saved[0])
    if restage in ("export-mixed", "export-mixed-paths", "export-mixed-staged"):
        return verify_mixed_submodule_export(engine, root, payload, child, admins, git_snapshot, options, saved[0],
                                             differing_paths=restage == "export-mixed-paths",
                                             staged_fixture=restage == "export-mixed-staged")
    if group:
        return verify_recorded_group_continuation(engine, root, payload, child, sibling, admins, git_snapshot,
                                                   options, env, saved[0])
    if case == "receipt-foreign":
        with (admins[2] / "config").open("a") as stream:
            stream.write("\n# A user's post-interruption configuration edit\n")
    elif case == "receipt-tampered":
        with saved[0].open("ab") as stream:
            stream.write(b"\n")
    elif case == "receipt-before-no-grant":
        options.pop("GODOT_KOTLIN_VCS_SWITCH_WORKTREE_ROOT")
    elif case == "receipt-rollback-stale-branch":
        git(child, "update-ref", "refs/heads/keep-leaf-branch", target, payload["current"])
    elif case == "receipt-rollback-reflog":
        reflog = admins[2] / "logs/HEAD"
        entries = reflog.read_bytes().splitlines(keepends=True)
        assert b"checkout: moving from " in entries[-1], case
        entries[-1] = entries[-1].replace(b"checkout: moving from ", b"unrecognized checkout from ")
        reflog.write_bytes(b"".join(entries))
    repair_index = restage in ("repair-original", "repair-target")
    index_before_head = restage == "finish-before-head"
    rewind_after_index = restage == "restore-before-rewind"
    finish_index = restage in ("finish", "finish-paths", "repair-target") or index_before_head
    changed_paths = repair_index or index_before_head or rewind_after_index or restage in ("finish-paths", "restore-paths")
    if partial or rewind or restage:
        if rewind or finish_index:
            if finish_index:
                # Materialize the full target while Git writes a private instead of
                # the shared index. The original shared index bytes stay in place.
                private_index = root.parent / "fixture-target-index"
                index_env = dict(os.environ, GIT_INDEX_FILE=str(private_index))
                if split_case:
                    subprocess.run(["/usr/bin/git", "-C", str(child), "read-tree", payload["current"]],
                                   check=True, env=index_env, timeout=10)
                else:
                    private_index.write_bytes(before[0][admins[2] / "index"])
                subprocess.run(["/usr/bin/git", "-C", str(child), "read-tree", "--reset", "-u", target], check=True,
                               env=index_env, timeout=10)
                private_index.unlink()
            # Model a ref-first interruption with an actual Git ref update.
            # The original snapshot, index and worktree remain untouched.
            original = payload["current"]
            if not index_before_head:
                git(child, "update-ref", "--no-deref", "-m", "fixture interrupted checkout", "HEAD", target, original)
            observed = original if index_before_head else target
            assert (admins[2] / "index").read_bytes() == before[0][admins[2] / "index"], case
            assert git(child, "rev-parse", "HEAD").strip() == observed, case
            assert (child / "asset.txt").read_bytes() == (b"after\x00" if finish_index else b"before\x00"), case
            if case == "receipt-before-partial-changed-index":
                git(child, "update-index", "--assume-unchanged", "--", "asset.txt")
            elif case == "receipt-before-partial-stale-reflog":
                tree = git(child, "rev-parse", f"{target}^{{tree}}").strip()
                other = git(child, "-c", "user.name=Parity Probe", "-c", "user.email=parity@example.invalid",
                            "commit-tree", tree, "-p", target, "-m", "Unrelated detached movement").strip()
                git(child, "update-ref", "--no-deref", "HEAD", other, target)
                git(child, "update-ref", "--no-deref", "HEAD", target, other)
            elif case == "receipt-before-partial-detached-switch":
                import base64

                head, reflog = admins[2] / "HEAD", admins[2] / "logs/HEAD"
                saved_head = head.read_bytes()
                saved_reflog = reflog.read_bytes() if reflog.is_file() else None
                git(child, "update-ref", "--create-reflog", "--no-deref", "-m", "fixture confirmed later HEAD", "HEAD", target, original)
                payload.update(head_path=str(head), reflog_path=str(reflog),
                               late_head=base64.b64encode(head.read_bytes()).decode(),
                               late_reflog=base64.b64encode(reflog.read_bytes()).decode())
                head.write_bytes(saved_head)
                if saved_reflog is None:
                    reflog.unlink()
                else:
                    reflog.write_bytes(saved_reflog)
            elif case == "receipt-before-partial-live-branch":
                git(child, "branch", "alternate-attachment", target)
                git(child, "symbolic-ref", "HEAD", "refs/heads/alternate-attachment")
        elif repair_index:
            assert git(child, "rev-parse", "HEAD").strip() == payload["current"], case
        elif restage:
            git(child, "read-tree", target)
            if rewind_after_index:
                git(child, "update-ref", "--no-deref", "-m", "fixture interrupted rollback", "HEAD", target, payload["current"])
            observed = target if rewind_after_index else payload["current"]
            assert git(child, "rev-parse", "HEAD").strip() == observed, case
            assert (child / "asset.txt").read_bytes() == (b"after\x00" if finish_index else b"before\x00"), case
            if case == "receipt-before-partial-changed-index":
                git(child, "update-index", "--assume-unchanged", "--", "asset.txt")
        else:
            # Materialize target files and index through Git without advancing HEAD.
            git(child, "read-tree", "--reset", "-u", target)
            assert git(child, "rev-parse", "HEAD").strip() == payload["current"], case
            assert (child / "asset.txt").read_bytes() == b"after\x00", case
        if repair_index:
            new_blob = git(child, "rev-parse", f"{target}:asset.txt").strip()
            git(child, "update-index", "--cacheinfo", "100644", new_blob, "asset.txt")
            if case == "receipt-before-partial-foreign-index":
                foreign = root.parent / "fixture-foreign-index-blob"
                foreign.write_bytes(b"user staged unrelated payload")
                oid = git(child, "hash-object", "-w", "--no-filters", str(foreign)).strip()
                git(child, "update-index", "--cacheinfo", "100644", oid, "asset.txt")
                payload["refusal_reason"] = "outside the two recorded trees"
            elif case == "receipt-before-partial-intent-to-add":
                git(child, "add", "-N", "--", "fresh/new.txt")
                assert "flags: 20004000" in git(child, "ls-files", "--debug", "--", "fresh/new.txt"), case
                payload["refusal_reason"] = "intent-to-add or other extended entry flags"
            elif case == "receipt-before-partial-unmerged":
                old_blob = git(child, "rev-parse", f"{payload['current']}:asset.txt").strip()
                entries = f"0 {'0' * len(old_blob)}\tasset.txt\n100644 {old_blob} 2\tasset.txt\n100644 {new_blob} 3\tasset.txt\n"
                subprocess.run(["/usr/bin/git", "-C", str(child), "update-index", "--index-info"],
                               input=entries, text=True, check=True, timeout=10)
                payload["refusal_reason"] = "unresolved entries"
            elif case == "receipt-before-partial-changed-index":
                git(child, "update-index", "--assume-unchanged", "--", "asset.txt")
        if split_case:
            admin = admins[2]
            if split_case == "foreign":
                sample = root.parent / "fixture-foreign-split-entry"
                sample.write_bytes(b"user staged split entry")
                oid = git(child, "hash-object", "-w", "--no-filters", str(sample)).strip()
                git(child, "update-index", "--cacheinfo", "100644", oid, "asset.txt")
                payload.update(split_refusal=True, refusal_reason="outside the two recorded trees")
            if repair_index or not finish_index:
                git(child, "update-index", "--split-index")
            shard = git(child, "rev-parse", "--shared-index-path").strip()
            assert shard, case
            shared_path = (child / shard).resolve()
            primary_path = admin / "index"
            if split_case in ("late-shard", "late-primary"):
                replaced = shared_path if split_case == "late-shard" else primary_path
                late_copy = admin / "fixture-late-split-replacement"
                late_copy.write_bytes(replaced.read_bytes())
                payload.update(late_split_source=str(late_copy), late_split_destination=str(replaced))
            if split_case == "locked":
                existing_lock = admin / "index.lock"
                existing_lock.write_bytes(b"user index lock")
                payload["split_locked"] = True
            payload["split_case"] = True
            payload["split_late_file"] = split_case == "late-file"
            split_paths = (primary_path, shared_path, admin / "HEAD", admin / "logs/HEAD")
            if split_case == "locked":
                split_paths += (existing_lock,)
            split_witness = {path: (path.lstat().st_ino, path.lstat().st_mtime_ns, path.read_bytes())
                             for path in split_paths if path.exists()}
            shared_paths = set(admin.glob("sharedindex.*"))
            split_custody = {path: (path.lstat().st_ino, path.lstat().st_mtime_ns, path.read_bytes())
                             for path in child.rglob("*") if path.is_file()}
        if changed_paths:
            present = child / ("fresh/new.txt" if finish_index else "retired/old.txt")
            absent = child / ("retired/old.txt" if finish_index else "fresh/new.txt")
            assert present.is_file() and not absent.exists(), case
            if case == "receipt-before-partial-missing-file":
                present.unlink()
            elif case == "receipt-before-partial-retained-file":
                absent.parent.mkdir(exist_ok=True)
                absent.write_bytes(b"user retained file")
            elif case == "receipt-before-partial-case-spelling":
                temporary_name = present.with_name("fixture-spelling.tmp")
                present.rename(temporary_name)
                temporary_name.rename(present.with_name(present.name.upper()))
        if case == "receipt-before-partial-mixed":
            (child / "asset.txt").write_bytes(b"user replaced tracked bytes\x00")
        elif case == "receipt-before-partial-untracked":
            (child / "extra.txt").write_bytes(b"user asset")
        elif case == "receipt-before-partial-locked":
            (admins[2] / "index.lock").write_bytes(b"user lock")

    expected = {
        "receipt-foreign": "The current state does not match the recorded submodule step.",
        "receipt-before-no-grant": "The current state does not match the recorded submodule step.",
        "receipt-tampered": "Git could not read a verified submodule recovery record.",
    }.get(case, "The checkout matches the target of the recorded submodule step." if moved
          else "The checkout still matches the state before the recorded submodule step.")
    if partial or rewind or restage:
        expected = "The current state does not match the recorded submodule step."
    expected_retry = {
        "receipt-after": "The recorded submodule step already matches its target.",
        "receipt-foreign": "The current state does not match the state before the recorded submodule step.",
        "receipt-before-no-grant": "The current state does not match the state before the recorded submodule step.",
        "receipt-tampered": "Git could not read a verified submodule recovery record.",
    }.get(case, "")
    payload.update(receipt_phase="inspect", expected_receipt=expected, retry=retry, rollback=rollback, partial=bool(partial or rewind or restage), rewind=rewind,
                   restage=bool(restage and not finish_index and not repair_index), finish_index=finish_index, repair_index=repair_index,
                   expected_retry=expected_retry, index_before_head=index_before_head, rewind_after_index=rewind_after_index,
                   record_path=str(saved[0]), record_name=saved[0].name)
    input_file.write_text(json.dumps(payload))
    before_inspection = git_snapshot()
    witness_before = saved[0].read_bytes()
    shown = run(engine, root, "--editor", write=True, launch_options=options, timeout=90)
    assert f"case={case} phase=inspect cleanup=true ok=true" in shown["output"], case
    assert "ERROR:" not in shown["output"], case
    after_inspection = git_snapshot()
    if split_case:
        late_destination = Path(payload["late_split_destination"]) if "late_split_destination" in payload else None
        shared_freshened = shared_path.lstat().st_mtime_ns != split_witness[shared_path][1]
        active = git(child, "rev-parse", "--shared-index-path").strip()
        preserved = bool(active) and (child / active).resolve() == shared_path
        print(f"VCS_SUBMODULE_SPLIT_REPAIR_ACTIVE same_shard={str(preserved).lower()} "
              f"shared_mtime_changed={str(shared_freshened).lower()}", flush=True)
        assert preserved, case
        for path, (inode, mtime, contents) in split_witness.items():
            if split_positive and path == primary_path:
                assert path.read_bytes() != contents and path.lstat().st_ino != inode, case
            elif path == late_destination:
                assert path.read_bytes() == contents and path.lstat().st_ino != inode, case
            elif path == shared_path:
                assert path.read_bytes() == contents and path.lstat().st_ino == inode, case
            else:
                assert (path.lstat().st_ino, path.lstat().st_mtime_ns, path.read_bytes()) == (inode, mtime, contents), case
        observed_files = {path: (path.lstat().st_ino, path.lstat().st_mtime_ns, path.read_bytes())
                          for path in child.rglob("*") if path.is_file()}
        if split_case == "late-file":
            edited = child / "asset.txt"
            assert observed_files[edited][::2] == split_custody[edited][::2], case
            observed_files[edited] = split_custody[edited]
        assert observed_files == split_custody, case
        assert set(admins[2].glob("sharedindex.*")) == shared_paths, case
        if split_positive:
            assert "VCS_SUBMODULE_SPLIT_REPAIR_UI preview=true success=true" in shown["output"], case
        assert not (admins[2] / "HEAD.lock").exists(), case
        assert (admins[2] / "index.lock").exists() == (split_case == "locked"), case
    advanced_on_retry = retry and case == "receipt-before"
    restored_on_rollback = rollback and case in ("receipt-after", "receipt-rollback-detached")
    ignored_rebuilt_index = case == "receipt-before-partial-rebuilt-index-changed"
    finished_partial = (partial or rewind or restage) and (
        case == "receipt-before-partial-complete" or ignored_rebuilt_index or split_positive)
    if finished_partial:
        assert after_inspection[1:] == before_inspection[1:], case
        permitted = {admins[2] / "index"} if restage else {admins[2] / "HEAD", admins[2] / "logs/HEAD"}
        assert {path for path in before_inspection[0] if before_inspection[0][path] != after_inspection[0][path]} <= permitted
        final_head = payload["current"] if rewind or index_before_head or (restage and not finish_index and not rewind_after_index) else target
        assert (admins[2] / "HEAD").read_bytes() == (final_head + "\n").encode(), case
        if not index_before_head and not rewind_after_index:
            assert git(child, "status", "--porcelain", "--untracked-files=all") == "", case
        assert not (admins[2] / "index.lock").exists() and not (admins[2] / "HEAD.lock").exists(), case
        if finish_index:
            expected = []
            for line in git(child, "ls-tree", "-r", target).splitlines():
                fields, path = line.split("\t", 1)
                mode, kind, oid = fields.split()
                assert kind == "blob" and mode == "100644", case
                expected.append(f"{mode} {oid} 0\t{path}\n")
            assert git(child, "ls-files", "--stage") == "".join(expected), case
        elif restage:
            assert git(child, "ls-files", "--stage") == original_stage, case
    elif advanced_on_retry or restored_on_rollback:
        assert after_inspection[1:] == before_inspection[1:], case
        permitted = {child / "asset.txt", admins[2] / "HEAD", admins[2] / "index", admins[2] / "logs/HEAD"}
        assert {path for path in before_inspection[0] if before_inspection[0][path] != after_inspection[0][path]} <= permitted
        if restored_on_rollback:
            assert git(child, "rev-parse", "HEAD").strip() == payload["current"], case
            assert (admins[2] / "HEAD").read_bytes() == before[0][admins[2] / "HEAD"], case
            assert git(child, "ls-files", "--stage") == original_stage, case
            assert (child / "asset.txt").read_bytes() == b"before\x00", case
            assert git(child, "status", "--porcelain", "--untracked-files=all") == "", case
        else:
            assert git(child, "rev-parse", "HEAD").strip() == target, case
            assert git(child, "branch", "--show-current").strip() == "", case
            assert (child / "asset.txt").read_bytes() == b"after\x00", case
    else:
        assert after_inspection == before_inspection, case
    if case == "receipt-before-partial-untracked":
        assert (child / "extra.txt").read_bytes() == b"user asset", case
    completion = {}
    if (index_before_head or rewind_after_index) and finished_partial:
        # Use a new editor process to move only detached HEAD after the first process exits.
        second_file = "retired/old.txt" if rewind_after_index else "fresh/new.txt"
        working_files = [child / "asset.txt", child / second_file]
        file_identities = [(f.lstat().st_ino, f.lstat().st_mtime_ns) for f in working_files]
        payload.update(finish_index=False, index_before_head=False, restage=False,
                       rewind_after_index=False, rewind=rewind_after_index)
        head = admins[2] / "HEAD"
        index_path = admins[2] / "index"
        if rewind_after_index:
            assert after_inspection[0][index_path] != before[0][index_path], case
        if ignored_rebuilt_index:
            # Preserve the same stage-zero entries while changing raw index format.
            git(child, "update-index", "--index-version", "4")
            assert git(child, "ls-files", "--stage") == original_stage, case
            assert index_path.read_bytes() != after_inspection[0][index_path], case
            after_inspection = git_snapshot()
            payload.update(case="receipt-before-partial-changed-index",
                           refusal_reason="the index is neither the recorded nor the rebuilt original")
        input_file.write_text(json.dumps(payload))
        assert git_snapshot() == after_inspection, case
        continued_index = index_path.lstat().st_ino, index_path.read_bytes()
        complete = run(engine, root, "--editor", write=True, launch_options=options, timeout=90)
        assert f"case={payload['case']} phase=inspect cleanup=true ok=true" in complete["output"] and "ERROR:" not in complete["output"], case
        if split_case:
            active = git(child, "rev-parse", "--shared-index-path").strip()
            assert active and (child / active).resolve() == shared_path, case
            assert (shared_path.lstat().st_ino, shared_path.read_bytes()) == split_witness[shared_path][::2], case
            assert (index_path.lstat().st_ino, index_path.read_bytes()) == continued_index, case
            assert set(admins[2].glob("sharedindex.*")) == shared_paths, case
            print("VCS_SUBMODULE_SPLIT_HEAD_CONTINUATION same_shard=true index_unchanged=true", flush=True)
        after_head = git_snapshot()
        assert after_head[1:] == after_inspection[1:], case
        reflog = admins[2] / "logs/HEAD"
        changed = {path for path in after_head[0] if after_head[0][path] != after_inspection[0][path]}
        previous = target if rewind_after_index else payload["current"]
        destination = payload["current"] if rewind_after_index else target
        if ignored_rebuilt_index:
            assert not changed, case
            destination = previous
        else:
            assert head in changed and changed <= {head, reflog}, (case, changed)
            if reflog in changed:
                assert after_head[0][reflog].splitlines()[-1].startswith(f"{previous} {destination} ".encode()), case
            assert git(child, "status", "--porcelain", "--untracked-files=all") == "", case
        assert [(f.lstat().st_ino, f.lstat().st_mtime_ns) for f in working_files] == file_identities, case
        assert git(child, "rev-parse", "HEAD").strip() == destination and git(child, "branch", "--show-current") == "", case
        completion = {"completion_exit": complete["exit"], "index_and_files_preserved_by_head_completion": True}
        if rewind_after_index:
            completion.update(target_detached_head_preserved_until_restart=True,
                              unverified_rebuilt_index_refused=ignored_rebuilt_index,
                              restored_original_paths=["asset.txt", second_file])
        else:
            completion.update(original_detached_head_preserved_until_restart=True,
                              staged_target_paths=["asset.txt", second_file])
    assert saved[0].read_bytes() == witness_before and list(records.iterdir()) == saved, case
    if split_case:
        completion.update(split_format_preserved=True, same_shared_path_and_bytes=True,
                          shared_inode_changed_by_fixture=late_destination == shared_path,
                          shared_mtime_changed=shared_freshened, shared_shard_set_unchanged=True,
                          worktree_identities_bytes_and_times_preserved=True)
    return {"interrupted_exit": killed.returncode, "inspect_exit": shown["exit"], "displayed": expected,
            "receipt_name": saved[0].name, "protected_git_state_preserved": True, "advanced_on_retry": advanced_on_retry,
            "restored_on_rollback": restored_on_rollback, "finished_partial": finished_partial, **completion}


def verify_nested_submodule_update(engine, scratch, extension_dir, *, cases=None, preflight=False,
                                   preflight_menu=False, authorized_preflight=False, local_plan=False,
                                   plan_progress=False, plan_persistence=False, plan_apply=False, plan_resume=False,
                                   step_receipt=False, step_retry=False, step_rollback=False, step_partial=False, step_rewind=False, step_restage=False, step_group=False, step_group_rollback=False):
    scratch = scratch.resolve()
    author = ("-c", "user.name=Parity Probe", "-c", "user.email=parity@example.invalid")
    leaf = scratch / "nested-leaf-source"
    leaf.mkdir()
    git(leaf, "init", "-qb", "main")
    (leaf / "asset.txt").write_bytes(b"before\x00")
    mixed_fixture = step_restage in ("repair-original", "repair-target")
    ordinary_completion_fixture = step_restage == "complete-mixed-ordinary"
    structural_completion_fixture = step_restage == "complete-mixed-structural"
    structural_export_fixture = step_restage == "export-mixed-structural"
    structural_retained_fixture = step_restage == "export-retained-structural"
    absent_structural_fixture = step_restage == "recover-absent-structural"
    interior_size = next((size for marker, size in (("-interior-scattered", 32), ("-interior-oversized", 33),
                                                   ("-interior-large", 32))
                          if any(marker in case for case in cases or ())), 1)
    neighboring_structural_fixture = any("-neighbor-" in case for case in cases or ())
    trusted_leaf_fixture = any("-trusted-ordinary-" in case or "-file-ordinary-dir-" in case or
                               "-partial-pair-opposite-mixed-ordinary-dir-" in case for case in cases or ())
    trusted_batch_fixture = any("-trusted-ordinary-batch-" in case for case in cases or ())
    prerequisite_structural_fixture = any("-prerequisite-directory" in case for case in cases or ())
    multiple_opposite_fixture = any("-multi-opposite-" in case for case in cases or ())
    multiple_missing_fixture = any("-multi-missing-" in case for case in cases or ())
    partial_pair_fixture = any("-partial-pair-opposite-" in case for case in cases or ())
    parent_chain_fixture = any("-parent-chain-" in case for case in cases or ())
    chain_review_fixture = any("-parent-chain-review-" in case for case in cases or ())
    ordinary_dir_fixture = any("-ordinary-dir-" in case for case in cases or ())
    ordinary_dir_one_side = any("-ordinary-dir-" in case and case.endswith("-one-sided") for case in cases or ())
    shared_ancestor_fixture = any("-parent-chain-ordinary-" in case for case in cases or ())
    shared_ancestor_one_sided = any("-parent-chain-ordinary-" in case and case.endswith("-one-sided")
                                    for case in cases or ())
    grouped_retained_opposite_fixture = any("-retained-interior-" in case for case in cases or ())
    grouped_shared_parent_fixture = any("-shared-parent-" in case for case in cases or ())
    wide_ordinary_parents = any("-shared-parent-wide-" in case for case in cases or ())
    multiple_ordinary_parents = wide_ordinary_parents or any("-shared-parent-pair-" in case for case in cases or ())
    extra_ordinary_parents = next((extras for case in cases or () if (extras := grouped_extra_parents(case))), ())
    grouped_shared_foreign = multiple_ordinary_parents or any(case.endswith("-different-parent") for case in cases or ())
    grouped_shared_target_only = any(case.endswith("-shared-parent-one-sided") for case in cases or ())
    grouped_add_tail = any("-retained-interior-double-" in case or "-retained-interior-triple-" in case or
                           case.endswith("-multiple") and "-retained-interior-" in case
                           for case in cases or ())
    grouped_retained_limit_fixture = any(case.endswith("-triple-slot-limit") for case in cases or ())
    grouped_whole_ancestor_fixture = any("-whole-and-ancestor-" in case for case in cases or ())
    grouped_ancestor_fixture = grouped_whole_ancestor_fixture or any(
        "-mixed-absent-ancestor-" in case or "-whole-ancestor-" in case for case in cases or ())
    grouped_ancestor_no_witness = any(case.endswith("-missing-anchor-witness") for case in cases or ())
    grouped_combined_cap = any("-mixed-combined-cap-structure-" in case for case in cases or ())
    grouped_partial_only = any("-mixed-partial-structures-" in case for case in cases or ())
    grouped_small_ancestor_mix = any("-mixed-small-ancestor-partial-" in case for case in cases or ())
    grouped_small_partial_mix = grouped_small_ancestor_mix or any(
        "-mixed-small-partial-ordinary-" in case for case in cases or ())
    if grouped_small_partial_mix:
        interior_size = 3
    grouped_structural_only = grouped_partial_only or any("-mixed-only-structure-" in case for case in cases or ())
    if grouped_partial_only:
        interior_size = 17
    grouped_absent_and_partial = (grouped_combined_cap or grouped_structural_only or grouped_whole_ancestor_fixture or
                                  grouped_retained_opposite_fixture or any(
        "-mixed-absent-and-partial-structure-" in case or "-whole-and-partial-" in case or "-whole-and-interior-" in case for case in cases or ()))
    grouped_structural_fixture = step_restage == "recover-grouped-mixed" and (
        grouped_small_ancestor_mix or grouped_ancestor_fixture or any(
        any(marker in case for marker in ("-mixed-completed-structure-", "-mixed-pending-structure-",
                                          "-mixed-absent-structure-", "-mixed-multiple-absent-structure-",
                                          "-mixed-partial-structure-", "-mixed-small-partial-ordinary-"))
        for case in cases or ()) or grouped_absent_and_partial)
    grouped_structural_fixture = grouped_structural_fixture or (
        step_restage == "recover-grouped-files" and any(
            case.startswith("receipt-before-missing-grouped-file-single-structure-") for case in cases or ()))
    structural_fixture = (structural_completion_fixture or structural_export_fixture or structural_retained_fixture
                          or absent_structural_fixture or grouped_structural_fixture)
    mixed_export_fixture = structural_fixture or step_restage in ("export-mixed", "export-mixed-paths", "export-mixed-staged")
    differing_export_paths = step_restage == "export-mixed-paths"
    staged_export_fixture = step_restage == "export-mixed-staged"
    nested_recovery_file_fixture = step_restage == "recover-nested-file"
    mixed_staging_directory_fixture = step_restage == "recover-directory-with-mixed-staging"
    missing_mixed_directory_fixture = step_restage == "recover-directory-and-mixed" or mixed_staging_directory_fixture
    mixed_staging_missing_fixture = step_restage == "recover-missing-with-mixed-staging"
    bounded_missing_fixture = step_restage == "recover-bounded-missing" or mixed_staging_missing_fixture
    paired_missing_mixed_fixture = step_restage == "recover-paired-missing-and-mixed"
    scattered_missing_fixture = (step_restage == "recover-scattered-missing" or paired_missing_mixed_fixture
                                 or bounded_missing_fixture)
    grouped_file_fixture = step_restage == "recover-grouped-files"
    grouped_mixed_fixture = step_restage == "recover-grouped-mixed"
    archive_custody_fixture = structural_completion_fixture and any("-completion-custody-" in case for case in cases or ())
    grouped_directory_fixture = grouped_file_fixture or grouped_mixed_fixture or archive_custody_fixture or step_restage == "recover-grouped-directories"
    recovery_directory_fixture = step_restage == "recover-directory" or missing_mixed_directory_fixture or scattered_missing_fixture
    recovery_original_directory_fixture = step_restage == "recover-original-directory" or missing_mixed_directory_fixture or scattered_missing_fixture
    missing_mixed_fixture = step_restage == "recover-missing-and-mixed"
    recovery_original_fixture = step_restage == "recover-original-file"
    two_file_fixture = step_restage == "complete-two-mixed-files"
    bounded_exchange_fixture = step_restage == "complete-bounded-mixed-files"
    grouped_exchange_case = next((case for case in cases or () if "-grouped-" in case), "") if bounded_exchange_fixture else ""
    grouped_exchange_fixture = bool(grouped_exchange_case)
    grouped_exchange_parents = grouped_exchange_fixture_parents(grouped_exchange_case)
    grouped_exchange_paths = grouped_exchange_fixture_files(grouped_exchange_case) if grouped_exchange_fixture else ()
    grouped_retirement_fixture = grouped_exchange_fixture and any("-retirement-" in case for case in cases or ())
    mixed_recovery_path_fixture = step_restage == "complete-mixed-path-set"
    complete_file_fixture = ordinary_completion_fixture or two_file_fixture or bounded_exchange_fixture or mixed_recovery_path_fixture or step_restage in ("complete-target-file", "complete-original-file", "export-retained-exchange", "export-exchange-history", "export-exact-receipt")
    recovery_file_fixture = (step_restage == "recover-file" or nested_recovery_file_fixture or recovery_directory_fixture
                             or recovery_original_fixture or recovery_original_directory_fixture or missing_mixed_fixture)
    if mixed_export_fixture or recovery_file_fixture or complete_file_fixture or step_restage == "recover-shared-index":
        (leaf / "variant.txt").write_bytes(b"original second side\x00")
    if recovery_file_fixture or bounded_exchange_fixture or two_file_fixture:
        batch_files = () if len(grouped_exchange_parents) >= 3 else batch_fixture_files(32)
        (leaf / "extra").mkdir()
        for index, name in enumerate(batch_files):
            (leaf / name).write_bytes(f"extra tracked file {index}\0".encode())
    if grouped_exchange_fixture:
        for name in grouped_exchange_parents:
            (leaf / name).mkdir()
            if name != grouped_exchange_parents[-1] or not any(case.endswith("-no-witness") for case in cases or ()):
                (leaf / name / "witness.bin").write_bytes(b"untouched shared sibling")
        for name in grouped_exchange_paths:
            (leaf / name).write_bytes(f"original {name}\x00".encode())
    if grouped_retirement_fixture:
        for name in grouped_retirement_paths("original"):
            (leaf / name).write_bytes(f"recorded original retirement {name}\0".encode())
    if bounded_missing_fixture or missing_mixed_fixture or missing_mixed_directory_fixture:
        (leaf / "variant-extra.txt").write_bytes(b"original extra mixed content\x00")
    grouped_path_set_fixture = grouped_mixed_fixture and any("-mixed-path-set-" in case for case in cases or ())
    path_set_fixture = (grouped_path_set_fixture or mixed_recovery_path_fixture or bounded_exchange_fixture or mixed_fixture
                        or differing_export_paths or staged_export_fixture or recovery_file_fixture
                        or step_restage in ("finish-paths", "restore-paths", "finish-before-head", "restore-before-rewind", "finish-whole"))
    if path_set_fixture:
        (leaf / "retired").mkdir()
        (leaf / "retired/old.txt").write_bytes(b"original tracked path\x00")
    if paired_missing_mixed_fixture:
        (leaf / "retired/sibling.txt").write_bytes(b"original second sibling\x00")
    if recovery_original_directory_fixture:
        (leaf / "retired/deep/lower").mkdir(parents=True)
        (leaf / "retired/deep/child.bin").write_bytes(b"original deep binary\x00")
        (leaf / "retired/deep/lower/more.bin").write_bytes(b"original lower binary\x00")
        (leaf / "previous").mkdir()
        (leaf / "previous/another.txt").write_bytes(b"original sibling directory\x00")
    wide_directory_case = next((case for case in cases or () if "-wide-" in case and "directory-" in case), "")
    wide_directory_names = tuple(f"extra-{index:02}.txt"
                                 for index in range((28 if "-limit-" in wide_directory_case else 27)
                                                    if wide_directory_case else 0))
    if recovery_original_directory_fixture:
        for name in wide_directory_names:
            (leaf / "previous" / name).write_bytes(f"original directory file {name}\0".encode())
    if two_file_fixture:
        (leaf / "second.txt").write_bytes(b"original second tracked file\x00")
        (leaf / "tail.txt").write_bytes(b"original extra tracked file\x00")
    if missing_mixed_fixture:
        (leaf / "third.txt").write_bytes(b"original third file\x00")
    grouped_paths = []
    expanded_directory_case = next((case for case in cases or () if expanded_missing_root_count(case)), "")
    expanded_root_count = expanded_missing_root_count(expanded_directory_case)
    expanded_roots = GROUPED_ADDITIONAL_ROOTS[:max(0, expanded_root_count - 2)]
    grouped_retirement = any("-mixed-small-partial-ordinary-retired-" in case for case in cases or ())
    retired_original, retired_target = (path + "/retired.bin" for path in GROUPED_DIRECTORY_ROOTS)
    if grouped_directory_fixture and not grouped_structural_only:
        single = next((name for name in GROUPED_SINGLE_PARENT_COUNTS if grouped_file_fixture and any(
            case == "receipt-before-missing-grouped-file-" + name or
            case == "receipt-before-missing-grouped-file-" + name + "-original-direction"
            for case in cases or ())), None)
        directories = GROUPED_DIRECTORY_ROOTS[:1] if single and not multiple_ordinary_parents else GROUPED_DIRECTORY_ROOTS
        directories += extra_ordinary_parents
        directories += expanded_roots
        for directory in directories:
            subtree = leaf / directory
            subtree.mkdir(parents=True)
            keeps_loose_parent = grouped_file_fixture or archive_custody_fixture or (
                grouped_mixed_fixture and directory == GROUPED_DIRECTORY_ROOTS[1] and not grouped_retirement)
            witness = (subtree if keeps_loose_parent else subtree.parent) / "witness.bin"
            omit_witness = single and single.endswith("-no-witness") and (
                not multiple_ordinary_parents or directory == directories[-1])
            if expanded_directory_case.endswith("-no-witness") and directory == directories[-1]:
                omit_witness = True
            if not omit_witness:
                witness.write_bytes(b"unchanged ordinary parent witness")
                grouped_paths.append(witness.relative_to(leaf).as_posix())
            file_count = ((2 if wide_ordinary_parents else 1) if directory in extra_ordinary_parents else
                          2 if multiple_ordinary_parents and directory == GROUPED_DIRECTORY_ROOTS[1] else
                          GROUPED_SINGLE_PARENT_COUNTS[single] if single else
                          3 if grouped_small_partial_mix else GROUPED_COMBINED_CAP_FILE_COUNT
                          if grouped_combined_cap else GROUPED_DIRECTORY_FILE_COUNT)
            if expanded_root_count:
                file_count = 25 if "three-original" in expanded_directory_case else 96 // expanded_root_count
                if expanded_directory_case.endswith("-parent-limit"):
                    file_count = 33 if directory == directories[0] else 21
                elif expanded_directory_case.endswith("-limit") and directory == directories[-1]:
                    file_count += 1
            for index in range(file_count):
                leaf_path = subtree / f"asset-{index:02}.bin"
                leaf_path.write_bytes(f"original asset {index} in {directory}\0".encode())
                grouped_paths.append(leaf_path.relative_to(leaf).as_posix())
    if grouped_shared_parent_fixture:
        for offset, relative in enumerate(shared_parent_subtrees(grouped_shared_foreign, extra_ordinary_parents if wide_ordinary_parents else ())):
            names = ("data.bin", "deep/leaf.bin") if offset == 0 else ("data.bin",)
            for filename in names:
                path = leaf / relative / filename
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(f"ordinary original subtree {relative}/{filename}\0".encode())
                grouped_paths.append(path.relative_to(leaf).as_posix())
            if grouped_shared_foreign and not multiple_ordinary_parents and offset == 1:
                path = leaf / relative / ".." / "witness.bin"
                path.write_bytes(b"unchanged tracked sibling in different parent")
                grouped_paths.append(path.resolve().relative_to(leaf).as_posix())
    if grouped_retirement:
        (leaf / retired_original).write_text("recorded retired leaf")
    if structural_fixture:
        initial_structure = STRUCTURAL_ORIGINAL | structural_interior_files("flatten", interior_size)
        if grouped_retained_opposite_fixture:
            initial_structure |= STRUCTURAL_VAULT_ORIGINAL
        if grouped_add_tail:
            initial_structure |= STRUCTURAL_EXTRA_ORIGINAL
        if grouped_retained_limit_fixture:
            initial_structure["reserve-shape"] = b"fourth retained original layout"
        if parent_chain_fixture:
            initial_structure = nested_structural_fixture(initial_structure, chain_review_fixture)
            if shared_ancestor_fixture:
                initial_structure |= SHARED_ANCESTOR_ORIGINAL
        if grouped_ancestor_fixture:
            initial_structure = {f"{GROUPED_STRUCTURAL_ANCESTOR}/{path}": data for path, data in initial_structure.items()}
            if not grouped_ancestor_no_witness:
                initial_structure["world/witness.bin"] = b"unchanged structural ancestor witness"
            initial_structure[f"{GROUPED_STRUCTURAL_ANCESTOR}/notes/keep.bin"] = b"recorded ordinary descendant"
        if grouped_small_ancestor_mix:
            initial_structure.update({
                "world/witness.bin": b"unchanged structural ancestor witness",
                f"{GROUPED_STRUCTURAL_ANCESTOR}/notes/keep.bin": b"recorded shared descendant",
                f"{GROUPED_STRUCTURAL_ANCESTOR}/original/data.bin": b"original directory",
                f"{GROUPED_STRUCTURAL_ANCESTOR}/target": b"original structural file",
            })
        if grouped_absent_and_partial:
            initial_structure[f"{GROUPED_MIXED_ORIGINAL_ROOT}/data.bin"] = b"original whole directory"
            initial_structure[GROUPED_MIXED_TARGET_ROOT] = b"original structural file"
        if grouped_whole_ancestor_fixture:
            initial_structure[f"{GROUPED_MIXED_ORIGINAL_ROOT}/deep/leaf.bin"] = b"original inner leaf"
        if grouped_structural_only:
            initial_structure.update(structural_interior_files(
                GROUPED_MIXED_ORIGINAL_ROOT, 18 if grouped_partial_only else 32))
        if multiple_opposite_fixture or multiple_missing_fixture:
            initial_structure |= STRUCTURAL_EXTRA_ORIGINAL
        if multiple_missing_fixture:
            initial_structure |= STRUCTURAL_VAULT_ORIGINAL
        if partial_pair_fixture:
            initial_structure |= STRUCTURAL_PARTIAL_PAIR_ORIGINAL
        if neighboring_structural_fixture or trusted_leaf_fixture:
            initial_structure |= STRUCTURAL_NEIGHBOR
        if ordinary_dir_fixture:
            initial_structure |= ORDINARY_DIRECTORY_ORIGINAL
        if trusted_batch_fixture:
            initial_structure |= STRUCTURAL_TRUSTED_SECOND_PARENT
        if trusted_leaf_fixture:
            initial_structure["solo/only.bin"] = b"tracked leaf without direct siblings\x00"
        if prerequisite_structural_fixture:
            initial_structure |= {path.replace("neighbor/", "ahead/", 1): data for path, data in STRUCTURAL_NEIGHBOR.items()}
        for path, contents in initial_structure.items():
            destination = leaf / path
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(contents)
    git(leaf, "add", "--all")
    git(leaf, *author, "commit", "-qm", "Initial leaf")
    initial = git(leaf, "rev-parse", "HEAD").strip()
    seed = scratch / "nested-leaf-seed.git"
    git(scratch, "clone", "--bare", "-q", str(leaf), str(seed))
    (leaf / "asset.txt").write_bytes(b"after\x00")
    if grouped_retirement:
        (leaf / retired_original).unlink()
        (leaf / retired_target).write_text("recorded retired leaf")
    for path in grouped_paths:
        if path.endswith("/witness.bin"):
            continue
        (leaf / path).write_bytes(f"target {path}\0".encode())
    if grouped_shared_target_only:
        selected_subtree = leaf / shared_parent_subtrees(False)[0]
        (selected_subtree / "selected-only.bin").write_bytes(b"ordinary leaf absent in the other recorded tree")
        grouped_paths.append((selected_subtree / "selected-only.bin").relative_to(leaf).as_posix())
    if structural_fixture:
        if grouped_ancestor_fixture:
            (leaf / GROUPED_STRUCTURAL_ANCESTOR / "reshape").unlink()
            shutil.rmtree(leaf / GROUPED_STRUCTURAL_ANCESTOR / "flatten")
        else:
            (leaf / (nested_structural_path("reshape") if parent_chain_fixture else "reshape")).unlink()
            shutil.rmtree(leaf / (nested_structural_path("flatten") if parent_chain_fixture else "flatten"))
        target_structure = STRUCTURAL_TARGET | structural_interior_files("reshape", interior_size)
        if grouped_retained_opposite_fixture:
            shutil.rmtree(leaf / "vault")
            target_structure |= STRUCTURAL_VAULT_TARGET
        if grouped_add_tail:
            (leaf / "tail-shape").unlink()
            target_structure |= STRUCTURAL_EXTRA_TARGET
        if grouped_retained_limit_fixture:
            (leaf / "reserve-shape").unlink()
            target_structure["reserve-shape/leaf.bin"] = b"fourth target layout"
        if parent_chain_fixture:
            if chain_review_fixture:
                (leaf / (nested_structural_path("reshape") + "-second")).unlink()
                shutil.rmtree(leaf / (nested_structural_path("flatten") + "-second"))
            target_structure = nested_structural_fixture(target_structure, chain_review_fixture)
            if shared_ancestor_fixture:
                target_structure |= SHARED_ANCESTOR_TARGET
                if shared_ancestor_one_sided:
                    target_structure["levels/arena/notes/target-only.bin"] = b"only present in target\x00"
        if grouped_ancestor_fixture:
            target_structure = {f"{GROUPED_STRUCTURAL_ANCESTOR}/{path}": data for path, data in target_structure.items()}
            if not grouped_ancestor_no_witness:
                target_structure["world/witness.bin"] = b"unchanged structural ancestor witness"
            target_structure[f"{GROUPED_STRUCTURAL_ANCESTOR}/notes/keep.bin"] = b"recorded ordinary descendant"
        if grouped_small_ancestor_mix:
            shutil.rmtree(leaf / GROUPED_STRUCTURAL_ANCESTOR)
            target_structure.update({
                "world/witness.bin": b"unchanged structural ancestor witness",
                f"{GROUPED_STRUCTURAL_ANCESTOR}/notes/keep.bin": b"recorded shared descendant",
                f"{GROUPED_STRUCTURAL_ANCESTOR}/original": b"target structural file",
                f"{GROUPED_STRUCTURAL_ANCESTOR}/target/data.bin": b"target directory",
            })
        if grouped_absent_and_partial:
            shutil.rmtree(leaf / GROUPED_MIXED_ORIGINAL_ROOT)
            (leaf / GROUPED_MIXED_TARGET_ROOT).unlink()
            target_structure[GROUPED_MIXED_ORIGINAL_ROOT] = b"target structural file"
            target_structure[f"{GROUPED_MIXED_TARGET_ROOT}/data.bin"] = b"target whole directory"
        if grouped_whole_ancestor_fixture:
            target_structure[f"{GROUPED_MIXED_TARGET_ROOT}/deep/leaf.bin"] = b"target inner leaf"
        if grouped_structural_only:
            target_structure.update(structural_interior_files(
                GROUPED_MIXED_TARGET_ROOT, 18 if grouped_partial_only else 32))
        if multiple_opposite_fixture or multiple_missing_fixture:
            (leaf / "tail-shape").unlink()
            target_structure |= STRUCTURAL_EXTRA_TARGET
        if multiple_missing_fixture:
            shutil.rmtree(leaf / "vault")
            target_structure |= STRUCTURAL_VAULT_TARGET
        if partial_pair_fixture:
            (leaf / "tail-shape").unlink()
            shutil.rmtree(leaf / "vault")
            target_structure |= STRUCTURAL_PARTIAL_PAIR_TARGET
        if neighboring_structural_fixture or trusted_leaf_fixture:
            target_structure |= STRUCTURAL_NEIGHBOR_TARGET
        if ordinary_dir_fixture:
            target_structure |= ORDINARY_DIRECTORY_TARGET
            if ordinary_dir_one_side:
                target_structure["records/notes/target-only.bin"] = b"only in the target Git tree\x00"
        if trusted_batch_fixture:
            target_structure |= STRUCTURAL_TRUSTED_SECOND_PARENT_TARGET
        if prerequisite_structural_fixture:
            target_structure |= {path.replace("neighbor/", "ahead/", 1): data for path, data in STRUCTURAL_NEIGHBOR_TARGET.items()}
        for path, contents in target_structure.items():
            destination = leaf / path
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(contents)
    if mixed_export_fixture or recovery_file_fixture or complete_file_fixture or step_restage == "recover-shared-index":
        (leaf / "variant.txt").write_bytes(b"target second side\x00")
    for name in grouped_exchange_paths:
        (leaf / name).write_bytes(f"target {name}\x00".encode())
    if grouped_retirement_fixture:
        for original_name, target_name in zip(grouped_retirement_paths("original"), grouped_retirement_paths("target")):
            (leaf / original_name).unlink()
            (leaf / target_name).write_bytes(f"recorded target retirement {target_name}\0".encode())
    if bounded_missing_fixture or missing_mixed_fixture or missing_mixed_directory_fixture:
        (leaf / "variant-extra.txt").write_bytes(b"target extra mixed content\x00")
    if bounded_missing_fixture or missing_mixed_fixture or missing_mixed_directory_fixture or bounded_exchange_fixture or two_file_fixture:
        for offset, path in enumerate(batch_files):
            (leaf / path).write_bytes(f"target batch file {offset}\0".encode())
    if path_set_fixture:
        (leaf / "retired/old.txt").unlink()
        (leaf / "fresh").mkdir()
        (leaf / "fresh/new.txt").write_bytes(b"" if mixed_fixture else b"target tracked path\x00")
    if paired_missing_mixed_fixture:
        (leaf / "retired/sibling.txt").unlink()
        (leaf / "fresh/sibling.txt").write_bytes(b"target second sibling\x00")
    if nested_recovery_file_fixture or recovery_directory_fixture:
        (leaf / "fresh/deep").mkdir()
        (leaf / "fresh/deep/child.bin").write_bytes(b"deep tracked binary\x00")
    if recovery_directory_fixture:
        (leaf / "fresh/deep/lower").mkdir()
        (leaf / "fresh/deep/lower/more.bin").write_bytes(b"another tracked binary\x00")
        (leaf / "branch").mkdir()
        (leaf / "branch/another.txt").write_bytes(b"ordinary sibling directory\x00")
        for name in wide_directory_names:
            (leaf / "branch" / name).write_bytes(f"target directory file {name}\0".encode())
    if recovery_original_directory_fixture:
        shutil.rmtree(leaf / "retired/deep")
        shutil.rmtree(leaf / "previous")
    if two_file_fixture:
        (leaf / "second.txt").write_bytes(b"target second tracked file\x00")
        (leaf / "tail.txt").write_bytes(b"target extra tracked file\x00")
    if missing_mixed_fixture:
        (leaf / "third.txt").write_bytes(b"target third file\x00")
    git(leaf, "add", "--all")
    git(leaf, *author, "commit", "-qm", "Target leaf")
    target = git(leaf, "rev-parse", "HEAD").strip()
    remote = scratch / "nested-leaf-authorized.git"
    owner = scratch / "nested-owner-source"
    owner.mkdir()
    git(owner, "init", "-qb", "main")
    outer_path = "modules/outer"
    leaf_path = "internal/leaf"
    sibling_path = "sibling"
    owner_config = owner / ".gitmodules"
    owner_config.write_text(f'[submodule "leaf"]\n\tpath = {leaf_path}\n\turl = {remote.as_uri()}\n'
                            f'[submodule "sibling"]\n\tpath = {sibling_path}\n\turl = {leaf.as_uri()}\n')
    git(owner, "add", "--", ".gitmodules")
    git(owner, "update-index", "--add", "--cacheinfo", "160000", target, leaf_path)
    git(owner, "update-index", "--add", "--cacheinfo", "160000", target, sibling_path)
    git(owner, *author, "commit", "-qm", "Record both nested children")
    owner_tip = git(owner, "rev-parse", "HEAD").strip()

    results = {}
    all_cases = ("managed", "embedded-owner", "managed-fetch", "managed-refuse-fetch", "managed-fetch-alias",
                 "misaligned-owner", "staged-owner", "edited-declaration",
                 "dirty-leaf", "no-switch-grant", "no-write-grant")
    progress_steps = {
        "progress-prefix": [0], "progress-complete": [0, 1], "progress-out-of-order": [1],
        "progress-foreign-config": [0], "progress-already-aligned": [1], "progress-no-plan": [],
    }
    if step_group_rollback:
        all_cases = ("receipt-after-group-undo-all", "receipt-after-group-undo-pending", "receipt-after-group-undo-dirty",
                     "receipt-after-group-undo-late", "receipt-after-group-undo-reflog")
    elif step_group:
        all_cases = ("receipt-after-group-complete", "receipt-after-group-retry", "receipt-after-group-dirty",
                     "receipt-after-group-late", "receipt-after-group-ancestor")
    elif step_partial or step_rewind or step_restage:
        all_cases = ("receipt-before-partial-complete", "receipt-before-partial-mixed", "receipt-before-partial-attached",
                     "receipt-before-partial-untracked", "receipt-before-partial-late", "receipt-before-partial-locked")
        if mixed_staging_missing_fixture:
            all_cases = tuple("receipt-before-missing-with-mixed-staging-" + suffix for suffix in
                              ("forward", "reverse", "missing-parent", "stage-foreign", "stage-hidden", "stage-split",
                               "stage-late"))
        elif bounded_missing_fixture:
            all_cases = tuple("receipt-before-bounded-missing-" + suffix for suffix in
                              ("forward", "reverse", "max-files", "too-many", "untracked", "too-mixed", "missing-parent"))
        elif paired_missing_mixed_fixture:
            all_cases = tuple("receipt-before-paired-missing-and-mixed-" + suffix for suffix in
                              ("forward", "reverse", "untracked", "foreign"))
        elif scattered_missing_fixture:
            all_cases = tuple("receipt-before-scattered-missing-" + suffix for suffix in
                              ("forward", "reverse", "parent-absent", "same-parent", "too-many", "untracked"))
        elif mixed_staging_directory_fixture:
            all_cases = tuple("receipt-before-missing-directory-with-mixed-staging-" + suffix for suffix in
                              ("original", "target", "stage-foreign", "hidden", "stage-split", "stage-late", "untracked"))
        elif missing_mixed_directory_fixture:
            all_cases = tuple("receipt-before-missing-directory-and-mixed-" + suffix for suffix in
                              ("original", "target", "two-original", "two-target", "edited", "untracked", "too-mixed"))
        elif missing_mixed_fixture:
            all_cases = tuple("receipt-before-missing-and-mixed-" + suffix for suffix in
                              ("forward", "reverse", "wide-forward", "wide-reverse", "edited", "untracked", "too-mixed"))
        elif mixed_recovery_path_fixture:
            all_cases = tuple("receipt-before-mixed-recovery-paths-" + suffix for suffix in
                              ("forward", "reverse", "missing", "leftover", "leftover-reverse",
                               "leftover-edited", "leftover-late-preview", "leftover-race", "untracked", "hidden",
                               "leftover-paired-file-forward", "leftover-paired-file-reverse",
                               "leftover-paired-tree-forward", "leftover-paired-tree-reverse",
                               "leftover-paired-file-untracked", "leftover-paired-file-edited"))
        elif bounded_exchange_fixture:
            all_cases = tuple("receipt-before-bounded-exchange-" + suffix for suffix in
                              ("forward", "reverse", "limit", "edited"))
        elif two_file_fixture:
            all_cases = tuple("receipt-before-two-mixed-files-" + suffix for suffix in
                              ("forward", "reverse", "limit", "edited", "untracked"))
        elif step_restage == "export-exact-receipt":
            all_cases = tuple("receipt-before-retained-receipt-" + suffix for suffix in
                              ("exact", "other", "unknown-id", "bad-id", "ancestor", "stale", "foreign"))
        elif step_restage == "export-exchange-history":
            all_cases = tuple("receipt-before-retained-history-" + suffix for suffix in
                              ("historical", "stale", "forged", "independent", "ancestor"))
        elif step_restage == "export-retained-exchange":
            all_cases = tuple("receipt-before-retained-exchange-" + suffix for suffix in
                              ("original", "target", "v1", "existing", "inside", "foreign", "tampered", "stale", "mixed-file-race"))
        elif ordinary_completion_fixture:
            all_cases = tuple("receipt-before-ordinary-completion-" + kind for kind in
                              ("mixed-stage-forward", "mixed-stage-reverse", "mixed-stage-restore-repair",
                               "mixed-stage-foreign", "mixed-stage-hidden", "mixed-stage-split", "mixed-stage-late"))
        elif complete_file_fixture:
            prefix = "receipt-before-reverse-mixed-file-" if step_restage == "complete-original-file" else "receipt-before-mixed-file-"
            all_cases = tuple(prefix + suffix for suffix in
                              ("original", "target", "pure", "edited", "missing", "untracked", "late-preview", "locked", "race"))
        elif recovery_original_directory_fixture:
            all_cases = tuple("receipt-before-missing-original-directory-" + suffix for suffix in
                              ("original", "target", "partial", "two", "roots-and-loose", "late-other-root", "alias", "hidden", "edited", "late", "locked"))
        elif recovery_original_fixture:
            all_cases = tuple("receipt-before-missing-original-file-" + suffix for suffix in
                              ("original", "target", "too-many", "edited", "parent-absent", "hidden", "alias", "late", "locked"))
        elif recovery_directory_fixture:
            all_cases = tuple("receipt-before-missing-directory-" + suffix for suffix in
                              ("original", "target", "partial", "two", "roots-and-loose", "late-other-root", "alias", "hidden", "edited", "late", "locked"))
        elif nested_recovery_file_fixture:
            all_cases = tuple("receipt-before-missing-target-nested-" + suffix for suffix in
                              ("original", "target", "parent-absent", "parent-alias", "parent-symlink",
                               "parent-replaced", "hidden", "alias", "late", "locked"))
        elif recovery_file_fixture:
            all_cases = tuple("receipt-before-missing-target-" + suffix for suffix in
                              ("original", "target", "too-many", "edited", "hidden", "alias", "late", "locked"))
        elif structural_retained_fixture:
            all_cases = tuple("receipt-before-structural-retained-" + kind for kind in
                              ("directory", "file", "exact", "swap-boundary", "stale", "foreign", "foreign-child",
                               "added", "removed", "symlink", "prepared", "tampered", "inside", "existing"))
        elif absent_structural_fixture:
            all_cases = tuple("receipt-before-absent-structural-" + kind for kind in
                              ("forward-directory", "reverse-directory", "forward-file", "reverse-file",
                               "forward-partial", "forward-other-shape", "forward-hidden", "forward-untracked", "forward-late"))
        elif structural_completion_fixture:
            all_cases = tuple("receipt-before-structural-completion-" + kind for kind in
                              ("mixed-stage-forward", "mixed-stage-reverse", "mixed-stage-restore-repair", "mixed-stage-foreign",
                               "mixed-stage-hidden", "mixed-stage-split", "mixed-stage-late", "forward", "reverse", "partial", "untracked", "edited", "late-preview",
                               "late-parent", "no-grant", "locked", "swap-boundary"))
        elif structural_export_fixture:
            all_cases = tuple("receipt-before-structural-export-" + kind for kind in
                              ("target-shape", "original-shape", "partial", "edited", "untracked", "empty", "symlink", "late", "late-parent"))
        elif staged_export_fixture:
            all_cases = ("receipt-before-mixed-export-staged-original", "receipt-before-mixed-export-staged-target",
                         "receipt-before-mixed-export-staged-foreign", "receipt-before-mixed-export-staged-hidden",
                         "receipt-before-mixed-export-staged-late")
        elif differing_export_paths:
            all_cases = ("receipt-before-mixed-export-original", "receipt-before-mixed-export-target",
                         "receipt-before-mixed-export-missing", "receipt-before-mixed-export-dirty",
                         "receipt-before-mixed-export-untracked", "receipt-before-mixed-export-case-spelling",
                         "receipt-before-mixed-export-late-absence", "receipt-before-mixed-export-existing")
        elif mixed_export_fixture:
            all_cases = ("receipt-before-mixed-export-original", "receipt-before-mixed-export-target",
                         "receipt-before-mixed-export-dirty", "receipt-before-mixed-export-untracked",
                         "receipt-before-mixed-export-pure", "receipt-before-mixed-export-late",
                         "receipt-before-mixed-export-existing", "receipt-before-mixed-export-inside",
                         "receipt-before-mixed-export-cancel")
        elif mixed_fixture:
            all_cases = ("receipt-before-partial-complete", "receipt-before-partial-foreign-index",
                         "receipt-before-partial-unmerged", "receipt-before-partial-changed-index",
                         "receipt-before-partial-mixed", "receipt-before-partial-late",
                         "receipt-before-partial-locked", "receipt-before-partial-attached")
            if step_restage == "repair-target":
                all_cases += ("receipt-before-partial-intent-to-add", "receipt-before-partial-stale-reflog")
        elif path_set_fixture:
            all_cases = ("receipt-before-partial-complete", "receipt-before-partial-missing-file",
                         "receipt-before-partial-retained-file", "receipt-before-partial-case-spelling",
                         "receipt-before-partial-late", "receipt-before-partial-locked",
                         "receipt-before-partial-changed-index")
            if step_restage == "finish-before-head":
                all_cases += ("receipt-before-partial-detached-switch",)
            elif step_restage == "restore-before-rewind":
                all_cases += ("receipt-before-partial-rebuilt-index-changed",)
        elif step_rewind or step_restage == "finish":
            all_cases += ("receipt-before-partial-stale-reflog", "receipt-before-partial-changed-index",
                          "receipt-before-partial-live-branch")
        elif step_restage:
            all_cases += ("receipt-before-partial-changed-index",)
    elif step_rollback:
        all_cases = ("receipt-after", "receipt-rollback-detached", "receipt-rollback-stale-branch",
                     "receipt-rollback-late-edit", "receipt-rollback-reflog", "receipt-before",
                     "receipt-foreign", "receipt-tampered")
    elif step_retry:
        all_cases = ("receipt-before", "receipt-before-cancel", "receipt-before-late", "receipt-before-receipt-rewrite",
                     "receipt-after", "receipt-foreign", "receipt-tampered", "receipt-before-no-grant")
    elif step_receipt:
        all_cases = ("receipt-before", "receipt-after", "receipt-foreign", "receipt-tampered", "receipt-no-tool")
    elif plan_resume:
        all_cases = ("resume-prefix", "resume-cancel", "resume-late-change", "resume-out-of-order",
                     "resume-root-stale", "resume-no-progress", "resume-missing-grant", "resume-already-aligned")
    elif plan_apply:
        progress_steps = {"apply-prefix": [0], "apply-complete": [0, 1], "apply-cancel": [],
                          "apply-dirty-late": [], "apply-root-late": [], "apply-bad-witness": []}
        all_cases = tuple(progress_steps)
    elif plan_persistence:
        all_cases = ("persistence-prefix", "persistence-schema", "persistence-foreign",
                     "persistence-alias", "persistence-oversize", "persistence-duplicate-key",
                     "persistence-no-grant", "persistence-aliased-cache", "persistence-step-no-live")
    elif plan_progress:
        all_cases = tuple(progress_steps)
    elif local_plan:
        all_cases = ("managed", "managed-aligned", "managed-partial", "embedded-owner",
                     "managed-fetch", "dirty-sibling", "no-switch-grant")
    elif authorized_preflight:
        all_cases = ("managed", "managed-fetch", "managed-refuse-fetch", "managed-fetch-alias", "remote-wrong-grant",
                     "remote-hidden", "remote-unadvertised", "remote-alternates", "remote-child-rewrite")
        if preflight_menu:
            all_cases = ("managed-fetch", "managed-refuse-fetch", "remote-hidden", "dialog-cancel")
    elif preflight_menu:
        all_cases = ("managed", "embedded-owner", "managed-fetch", "dirty-sibling", "no-switch-grant",
                     "dialog-empty", "dialog-over-count", "dialog-duplicate", "dialog-cancel")
    elif preflight:
        all_cases = ("managed", "embedded-owner", "managed-aligned", "managed-fetch", "misaligned-owner", "staged-owner",
                     "edited-declaration", "dirty-leaf", "dirty-sibling", "locked-sibling",
                     "no-switch-grant", "no-write-grant")
    # Only the alias refusal case needs the extra index and case-colliding tree.
    # The owner records the remote URL above, but no clone reads it until below.
    selected_cases = tuple(cases or all_cases)
    if "managed-fetch-alias" in selected_cases:
        aliased = submodule_alias_commit(leaf, initial, ("Capital/one.txt", "capital/two.txt"), author)
        git(leaf, "update-ref", "refs/heads/alias-target", aliased)
    git(scratch, "clone", "--bare", "-q", str(leaf), str(remote))
    for case in selected_cases:
        root = scratch / f"nested-submodule-{case}"
        prepare(root, extension_dir, False)
        git(root, "init", "-qb", "main")
        outer = root / outer_path
        child = outer / leaf_path
        sibling = outer / sibling_path
        (root / ".gitmodules").write_text(
            f'[submodule "outer"]\n\tpath = {outer_path}\n\turl = {owner.as_uri()}\n')
        git(root, "add", "--", ".gitmodules")
        git(root, "update-index", "--add", "--cacheinfo", "160000", owner_tip, outer_path)
        git(root, *author, "commit", "-qm", "Record parent submodule")
        if case == "embedded-owner":
            outer.parent.mkdir()
            git(root, "clone", "--no-hardlinks", "-q", str(owner), outer_path)
        else:
            git(root, "-c", "protocol.file.allow=always", "submodule", "update", "--init", "--", outer_path)
        fetching = case in ("managed-fetch", "managed-refuse-fetch", "managed-fetch-alias") or case.startswith("remote-")
        selected_target = aliased if case == "managed-fetch-alias" else target
        if fetching:
            git(outer, "update-index", "--cacheinfo", "160000", initial, leaf_path)
            git(outer, "submodule", "init", "--", leaf_path)
            git(outer, "-c", "protocol.file.allow=always", "-c", f"submodule.leaf.url={seed.as_uri()}",
                "submodule", "update", "--", leaf_path)
            git(outer, "update-index", "--cacheinfo", "160000", selected_target, leaf_path)
            git(outer, "-c", "protocol.file.allow=always", "submodule", "update", "--init", "--", sibling_path)
        else:
            git(outer, "-c", "protocol.file.allow=always", "submodule", "update", "--init")
        configured_remote = remote
        if case in ("remote-hidden", "remote-unadvertised", "remote-alternates"):
            configured_remote = scratch / f"{case}.git"
            git(scratch, "clone", "--bare", "--no-hardlinks", "-q", str(remote), str(configured_remote))
            if case == "remote-hidden":
                git(configured_remote, "config", "uploadpack.hideRefs", "refs/heads/main")
            elif case == "remote-unadvertised":
                git(configured_remote, "update-ref", "refs/heads/main", initial, target)
                assert git(configured_remote, "cat-file", "-t", target).strip() == "commit"
            else:
                (configured_remote / "objects/info/alternates").write_text(str(seed / "objects") + "\n")
            git(outer, "config", "submodule.leaf.url", configured_remote.as_uri())
        elif case == "remote-child-rewrite":
            git(child, "config", f"url.{seed.as_uri()}.insteadOf", remote.as_uri())
        local_checkout = target if case in ("managed-aligned", "managed-partial", "progress-already-aligned",
                                             "resume-already-aligned") else initial
        sibling_checkout = target if case in ("managed-aligned", "resume-already-aligned") else initial
        git(child, "switch", "-qc", "keep-leaf-branch", local_checkout)
        if case == "receipt-rollback-detached" or (step_partial or step_rewind or step_restage) and case != "receipt-before-partial-attached":
            git(child, "switch", "-q", "--detach", local_checkout)
        objects = lambda: git(child, "cat-file", "--batch-all-objects", "--batch-check=%(objectname)").splitlines()
        before_objects = objects()
        assert (selected_target not in before_objects) == fetching, case
        if preflight:
            git(sibling, "switch", "-qc", "keep-sibling-branch", sibling_checkout)
        if not preflight or case == "dirty-sibling":
            (sibling / "asset.txt").write_bytes(b"preserve unselected child\xff")
        if case in ("misaligned-owner", "staged-owner"):
            git(outer, "switch", "-qc", "owner-diverged")
            git(outer, *author, "commit", "--allow-empty", "-qm", "New ancestor revision")
            if case == "staged-owner":
                moved = git(outer, "rev-parse", "HEAD").strip()
                git(root, "update-index", "--cacheinfo", "160000", moved, outer_path)
        elif case == "edited-declaration":
            with (outer / ".gitmodules").open("a") as f:
                f.write("# preserve user text\n")
        elif case == "dirty-leaf":
            (child / "asset.txt").write_bytes(b"preserve local edit\xff")
        saw_local = case in ("managed", "embedded-owner", "managed-aligned", "managed-partial")
        allowed = saw_local or ((not preflight or authorized_preflight) and case == "managed-fetch")
        selected = f"{outer_path}/{leaf_path}"
        payload = {"path": selected, "expected": allowed, "update": True, "detach_attached": True}
        if preflight:
            payload.update(paths=[selected, f"{outer_path}/{sibling_path}"], owner=outer_path, case=case)
        if authorized_preflight:
            payload.update(authorized=True, expected_local=saw_local)
        if local_plan:
            root_commit = git(root, "rev-parse", "HEAD").strip()
            payload.update(currents=[local_checkout, sibling_checkout], target=target, root_commit=root_commit)
            if case == "managed":
                tree = git(root, "rev-parse", "HEAD^{tree}").strip()
                alternate = git(root, *author, "commit-tree", tree, "-p", root_commit, "-m", "Different root commit").strip()
                payload.update(alternate_root=alternate)
        if plan_resume or step_receipt or step_retry or step_rollback or step_partial or step_rewind or step_restage or step_group or step_group_rollback:
            payload.update(current=local_checkout, target=target)
        elif plan_apply:
            steps = progress_steps[case]
            progress = f"{len(steps)} of 2 pending submodules reached their target in plan order."
            payload.update(confirm_steps=steps or [0], current=initial, target=target, progress=progress)
            if case == "apply-dirty-late":
                payload.update(changed_path="res://" + selected + "/asset.txt", changed_contents="late user edit")
            elif case == "apply-root-late":
                current = git(root, "rev-parse", "HEAD").strip()
                tree = git(root, "rev-parse", "HEAD^{tree}").strip()
                alternate = git(root, *author, "commit-tree", tree, "-p", current, "-m", "Concurrent root commit").strip()
                payload.update(changed_path="res://.git/refs/heads/main", changed_contents=alternate + "\n")
        elif plan_progress:
            steps = progress_steps[case]
            progress = {
                "progress-prefix": "1 of 2 pending submodules reached their target in plan order.",
                "progress-complete": "2 of 2 pending submodules reached their target in plan order.",
                "progress-out-of-order": "Selected submodules reached their targets out of plan order.",
                "progress-foreign-config": "The selected submodule state could not be matched to the inspected plan.",
                "progress-already-aligned": "1 of 1 pending submodules reached their target in plan order.",
                "progress-no-plan": "",
            }[case]
            administration = [Path(git(checkout, "rev-parse", "--absolute-git-dir").strip())
                              for checkout in (root, outer, child, sibling)]
            protected_after_update = [str(admin / name) for admin in administration for name in ("HEAD", "index", "config")]
            protected_after_update += [str(checkout / "asset.txt") for checkout in (child, sibling)]
            payload.update(steps=steps, progress=progress, config=str(administration[2] / "config"),
                           protected_after_update=protected_after_update,
                           pending_at_start=1 if case == "progress-already-aligned" else 2)
        (root / "submodule-checkout.json").write_text(json.dumps(payload))
        probe = SUBMODULE_PREFLIGHT_PROBE if preflight else SUBMODULE_CHECKOUT_PROBE
        if (preflight_menu or local_plan or plan_progress or plan_persistence or plan_apply or plan_resume or
                step_receipt or step_retry or step_rollback or step_partial or step_rewind or step_restage or step_group or step_group_rollback):
            addon = "kotlin-buffer-diff"
            shutil.copytree(ROOT / "editor-addons" / addon, root / "addons" / addon)
            probe = SUBMODULE_PREFLIGHT_MENU_PROBE
            if local_plan:
                probe = SUBMODULE_LOCAL_PLAN_PROBE
            elif plan_progress or plan_persistence or plan_apply or plan_resume or step_receipt or step_retry or step_rollback or step_partial or step_rewind or step_restage or step_group or step_group_rollback:
                probe = SUBMODULE_PLAN_PROGRESS_PROBE
        (root / "addons/probe/probe.gd").write_text(probe)
        repositories = (root, outer, child, sibling)
        admins = [Path(git(repo, "rev-parse", "--absolute-git-dir").strip()) for repo in repositories]
        if case == "locked-sibling":
            (admins[3] / "index.lock").write_bytes(b"another owner's lock")
        protected = [admin / name for admin in admins for name in ("config", "FETCH_HEAD")]
        protected += [admin / name for admin in (admins[0], admins[1], admins[3]) for name in ("HEAD", "index")]
        protected += [root / ".gitmodules", outer / ".gitmodules", sibling / "asset.txt", child / ".git"]
        if preflight:
            protected += [admin / name for admin in admins for name in ("index.lock", "HEAD.lock", "logs/HEAD")]
            protected += [outer / ".git", sibling / ".git"]
        if authorized_preflight:
            protected += [configured_remote / name for name in ("HEAD", "config", "packed-refs", "objects/info/alternates")]
        snapshot = lambda paths: {p: p.read_bytes() if p.is_file() else None for p in paths}
        before = snapshot(protected)
        leaf_paths = [admins[2] / "HEAD", admins[2] / "index", child / "asset.txt"]
        if mixed_export_fixture or recovery_file_fixture or complete_file_fixture or step_restage == "recover-shared-index":
            leaf_paths.append(child / "variant.txt")
        if path_set_fixture:
            leaf_paths += [child / path for path in ("retired/old.txt", "retired/OLD.TXT", "fresh/new.txt", "fresh/NEW.TXT")]
        leaf_before = snapshot(leaf_paths)
        if nested_recovery_file_fixture or recovery_directory_fixture:
            leaf_paths += [child / "fresh/deep/child.bin"]
        if recovery_directory_fixture:
            leaf_paths += [child / "fresh/deep/lower/more.bin", child / "branch/another.txt"]
        if recovery_original_directory_fixture:
            leaf_paths += [child / "retired/deep/child.bin", child / "retired/deep/lower/more.bin", child / "previous/another.txt"]
        leaf_paths += [child / part / name for part in ("branch", "previous") for name in wide_directory_names]
        leaf_paths.extend(child / path for path in grouped_paths)
        if grouped_exchange_fixture:
            leaf_paths.extend(child / path for path in grouped_exchange_paths)
            leaf_paths.extend(child / parent / "witness.bin" for parent in grouped_exchange_parents)
        if grouped_retirement_fixture:
            leaf_paths.extend(child / path for side in ("original", "target") for path in grouped_retirement_paths(side))
        if grouped_retirement:
            leaf_paths.extend((child / retired_original, child / retired_target))
        if grouped_structural_fixture:
            leaf_paths.extend(child / path for path in initial_structure.keys() | target_structure.keys())
        if recovery_file_fixture or bounded_exchange_fixture or two_file_fixture:
            leaf_paths.extend(child / name for name in batch_files)
        if bounded_missing_fixture or missing_mixed_fixture or missing_mixed_directory_fixture:
            leaf_paths.append(child / "variant-extra.txt")
        if paired_missing_mixed_fixture:
            leaf_paths += [child / "fresh/sibling.txt", child / "retired/sibling.txt"]
        if two_file_fixture:
            leaf_paths += [child / "second.txt", child / "tail.txt"]
        if missing_mixed_fixture:
            leaf_paths += [child / "third.txt"]
        if authorized_preflight:
            repositories = (*repositories, configured_remote)
        refs = [git(repo, "for-each-ref", "--format=%(refname) %(objectname)") for repo in repositories]
        object_inventory = lambda: [
            git(repo, "cat-file", "--batch-all-objects", "--batch-check=%(objectname)") for repo in repositories
        ]
        inventory_before = object_inventory() if preflight else None
        if plan_persistence or plan_resume or step_receipt or step_retry or step_rollback or step_partial or step_rewind or step_restage or step_group or step_group_rollback:
            def git_snapshot():
                directory_paths = ("retired", "fresh", "extra")
                if nested_recovery_file_fixture or recovery_directory_fixture:
                    directory_paths += ("fresh/deep",)
                if recovery_directory_fixture:
                    directory_paths += ("fresh/deep/lower", "branch")
                if recovery_original_directory_fixture:
                    directory_paths += ("retired/deep", "retired/deep/lower", "previous")
                if grouped_exchange_fixture:
                    directory_paths += grouped_exchange_parents
                if grouped_directory_fixture:
                    directory_paths += (*GROUPED_DIRECTORY_ROOTS, *extra_ordinary_parents)
                directory_paths += expanded_roots
                if grouped_shared_parent_fixture:
                    shared_roots = shared_parent_subtrees(grouped_shared_foreign, extra_ordinary_parents if wide_ordinary_parents else ())
                    directory_paths += (*shared_roots, f"{shared_roots[0]}/deep")
                if grouped_ancestor_fixture:
                    directory_paths += ("world", GROUPED_STRUCTURAL_ANCESTOR)
                    directory_paths += tuple(f"{GROUPED_STRUCTURAL_ANCESTOR}/{path}" for path in
                                             ("reshape", "reshape/deep", "flatten", "flatten/deep", "notes"))
                elif grouped_structural_fixture:
                    directory_paths += ("reshape", "reshape/deep", "flatten", "flatten/deep")
                if grouped_small_ancestor_mix:
                    directory_paths += ("world", GROUPED_STRUCTURAL_ANCESTOR)
                    directory_paths += tuple(f"{GROUPED_STRUCTURAL_ANCESTOR}/{part}"
                                             for part in ("notes", "original", "target"))
                if grouped_absent_and_partial:
                    mixed_roots = (GROUPED_MIXED_ORIGINAL_ROOT, GROUPED_MIXED_TARGET_ROOT)
                    directory_paths += mixed_roots
                    if grouped_structural_only or grouped_whole_ancestor_fixture:
                        directory_paths += tuple(path + "/deep" for path in mixed_roots)
                names = {part: sorted(os.listdir(child / part)) for part in directory_paths
                         if (child / part).is_dir()} if path_set_fixture or grouped_directory_fixture else {}
                return (snapshot((*protected, *leaf_paths)),
                        [git(repo, "for-each-ref", "--format=%(refname) %(objectname)") for repo in repositories],
                        object_inventory(), names)

            if step_receipt or step_retry or step_rollback or step_partial or step_rewind or step_restage or step_group or step_group_rollback:
                results[case] = verify_interrupted_submodule_receipt(engine, root, payload, repositories, admins,
                                                                     git_snapshot, retry=step_retry, rollback=step_rollback, partial=step_partial, rewind=step_rewind, restage=step_restage, group=step_group or step_group_rollback)
                print(f"VCS_SUBMODULE_RECEIPT_RESULT case={case} preserved=true", flush=True)
            elif plan_resume:
                results[case] = verify_resumed_submodule_plan(engine, root, payload, repositories, admins, git_snapshot, author)
                print(f"VCS_SUBMODULE_RESTART case={case} preserved=true", flush=True)
            else:
                results[case] = verify_saved_submodule_plan(engine, root, payload, child, target, git_snapshot)
                print(f"VCS_SUBMODULE_PERSISTENCE case={case} preserved=true", flush=True)
            continue
        grant = remote if case in ("managed-fetch", "managed-fetch-alias") else None
        if authorized_preflight and case.startswith("remote-"):
            grant = seed if case == "remote-wrong-grant" else configured_remote
        result = run(engine, root, "--editor", write=case != "no-write-grant",
                     remote_root=grant, launch_options=(
            {} if case == "no-switch-grant" else {"GODOT_KOTLIN_VCS_SWITCH_WORKTREE_ROOT": str(root)}
        ), timeout=100 if local_plan or plan_progress or plan_apply else 45)
        flag = str(allowed).lower()
        output = result["output"]
        marker = (f"VCS_SUBMODULE_GROUP_PREFLIGHT ready={flag} variant={flag} invalid_refused=true" if preflight else
                  f"VCS_SUBMODULE_DETACH_UPDATE refused=true checkout={flag} repeated={flag}")
        if authorized_preflight:
            marker = f"VCS_SUBMODULE_AUTHORIZED_PREFLIGHT local={str(saw_local).lower()} ready={flag} variant={flag} invalid_refused=true"
        adapter_count = 2
        if plan_apply:
            marker = f"VCS_SUBMODULE_APPLY_STEP case={case} progress={progress} cleanup=true ok=true"
        elif plan_progress:
            marker = (f"VCS_SUBMODULE_PLAN_PROGRESS case={case} no_plan=true actual={progress} "
                      "cleanup=true ok=true")
            adapter_count = 1 if case == "progress-no-plan" else 6
        elif local_plan:
            changed = str(case == "managed").lower()
            marker = (f"VCS_SUBMODULE_LOCAL_PLAN case={case} ready={flag} stable={flag} changed={changed} "
                      "cleanup=true ok=true")
            adapter_count = 5 if case == "managed" else 4 if allowed else 3
        elif preflight_menu:
            cancelled = str(case == "dialog-cancel").lower()
            marker = (f"VCS_SUBMODULE_PREFLIGHT_MENU case={case} ready={flag} cancelled={cancelled} "
                      "result=true cleanup=true")
            if case in ("dialog-empty", "dialog-over-count", "dialog-cancel"):
                adapter_count = 1
        assert marker in output, (case, output)
        if plan_apply:
            factory = next(line for line in output.splitlines() if "KotlinGitStatus factory:" in line).split()
            assert factory[-3].removeprefix("allocated=") == factory[-2].removeprefix("freed=") and factory[-1] == "live=0"
        else:
            assert f"KotlinGitStatus factory: allocated={adapter_count} freed={adapter_count} live=0" in output
        assert "ERROR:" not in output, (case, output)
        if plan_progress or plan_apply:
            changed_paths = set()
            for index in steps:
                checkout, administration = repositories[index + 2], admins[index + 2]
                changed_paths.update({administration / name for name in ("HEAD", "index", "logs/HEAD")})
                changed_paths.add(checkout / "asset.txt")
            all_protected = {**before, **leaf_before}
            assert snapshot(path for path in all_protected if path not in changed_paths) == {
                path: data for path, data in all_protected.items() if path not in changed_paths
            }, case
        else:
            assert snapshot(protected) == before, case
        assert [git(repo, "for-each-ref", "--format=%(refname) %(objectname)") for repo in repositories] == refs, case
        if plan_progress or plan_apply:
            for index, checkout in enumerate(repositories[2:]):
                aligned = index in steps or (index == 0 and case == "progress-already-aligned")
                assert git(checkout, "rev-parse", "HEAD").strip() == (target if aligned else initial), case
                assert (checkout / "asset.txt").read_bytes() == (b"after\x00" if aligned else b"before\x00"), case
                if index in steps:
                    assert git(checkout, "branch", "--show-current").strip() == "", case
            assert object_inventory() == inventory_before, case
            results[case] = {"exit": result["exit"], "comparison": progress, "fixture_updates": steps,
                             "refs_objects_and_unselected_state_preserved": True}
            print(f"VCS_SUBMODULE_PROGRESS case={case} preserved=true", flush=True)
            continue
        if preflight:
            assert snapshot(leaf_paths) == leaf_before and object_inventory() == inventory_before, case
            results[case] = {"exit": result["exit"], "ready": allowed, "all_repositories_preserved": True}
            print(f"VCS_SUBMODULE_GROUP case={case} ready={flag} preserved=true", flush=True)
            continue
        if allowed:
            assert git(child, "rev-parse", "HEAD").strip() == target
            assert git(child, "rev-parse", "refs/heads/keep-leaf-branch").strip() == initial
            assert git(child, "branch", "--show-current").strip() == ""
            assert (child / "asset.txt").read_bytes() == b"after\x00"
        else:
            assert snapshot(leaf_paths) == leaf_before
        assert (selected_target in objects()) == (allowed or not fetching), case
        if not allowed or not fetching:
            assert objects() == before_objects, case
        results[case] = {"exit": result["exit"], "updated": allowed, "ancestors_sibling_and_refs_preserved": True}
        print(f"VCS_NESTED_SUBMODULE case={case} updated={flag} preserved=true", flush=True)
    return results


def verify_embedded_submodule_update(engine, scratch, extension_dir, *, cases=None):
    scratch = scratch.resolve()
    source = scratch / "embedded-source"
    source.mkdir()
    git(source, "init", "-q", "-b", "child")
    author = ("-c", "user.name=Parity Probe", "-c", "user.email=parity@example.invalid")
    asset = source / "asset.txt"
    revisions = {}
    for label in ("initial", "forward", "tip", "nonregular"):
        asset.write_bytes(label.encode() + b"\x00\r\n")
        if label == "nonregular":
            (source / "alias").symlink_to(asset.name)
        git(source, "add", "--", ".")
        git(source, *author, "commit", "-qm", label)
        revisions[label] = git(source, "rev-parse", "HEAD").strip()
    # A local clone of a full bare repository shares extra reachable objects. Build
    # the seed by explicitly transferring only the one initial object closure.
    shallow_seed = scratch / "embedded-initial-only.git"
    git(scratch, "init", "--bare", "-q", "-b", "child", str(shallow_seed))
    git(source, "push", "-q", str(shallow_seed), f'{revisions["initial"]}:refs/heads/child')
    remote = scratch / "old form % 源.git"
    git(source, "clone", "--bare", "-q", str(source), str(remote))
    rewritten = scratch / "unapproved old form.git"
    git(source, "clone", "--bare", "-q", str(source), str(rewritten))

    local_cases = ("local-forward", "reverse", "dirty", "hidden-edit", "ignored", "attached",
                   "nonregular", "gitdir-alias", "configured-worktree", "competing-admin",
                   "alternate-objects", "no-worktree-grant", "detach-forward", "detach-dirty", "detach-competing-admin")
    fetch_cases = ("remote-forward", "no-file-grant", "wrong-file-grant", "child-url-rewritten", "missing")
    results = {}
    for case in (local_cases + fetch_cases if cases is None else cases):
        attach = case.startswith("detach-")
        variant = case.removeprefix("detach-")
        project = scratch / f"embedded-update-{case}"
        prepare(project, extension_dir, False)
        git(project, "init", "-q", "-b", "parity-main")
        path = "modules/child 选"
        child = project / path
        child.parent.mkdir()
        local_object = case in local_cases
        git(project, "clone", "--no-hardlinks", "-q", str(source if local_object else shallow_seed), path)
        admin = child / ".git"
        managed = project / ".git/modules/selected"
        modules = project / ".gitmodules"
        modules.write_text(f'[submodule "selected"]\n\tpath = {path}\n\turl = {remote.as_uri()}\n')
        initial = revisions["forward" if case == "reverse" else "initial"]
        git(child, "switch", "-q", "--detach", initial)
        git(child, "remote", "set-url", "origin", remote.as_uri())
        git(project, "add", "--", modules.name)
        git(project, "update-index", "--add", "--cacheinfo", "160000", initial, path)
        git(project, *author, "commit", "-qm", "Parent records child at old commit")
        git(project, "submodule", "init", "--", path)
        if attach or case == "attached":
            git(child, "switch", "-qc", "user-branch")
        if variant == "dirty":
            (child / asset.name).write_bytes(b"uncommitted\x00\xff\r\n")
        elif case == "hidden-edit":
            git(child, "update-index", "--assume-unchanged", "--", asset.name)
            (child / asset.name).write_bytes(b"hidden\x00\xff\r\n")
        elif case == "ignored":
            (admin / "info/exclude").write_text(".local\n")
            (child / ".local").write_bytes(b"ignored\x00\xff\r\n")
        elif case == "gitdir-alias":
            alias = child.with_name(".embedded-admin")
            admin.rename(alias)
            admin.symlink_to(alias, target_is_directory=True)
        elif case == "configured-worktree":
            git(child, "config", "core.worktree", "..")
        elif variant == "competing-admin":
            managed.mkdir(parents=True)
            (managed / "keep").write_bytes(b"preserve existing admin state")
        elif case == "alternate-objects":
            (admin / "objects/info/alternates").write_text(str(source / ".git/objects") + "\n")
        elif case == "child-url-rewritten":
            git(child, "config", "--local", f"url.{rewritten.as_uri()}.insteadOf", remote.as_uri())
        target = {"reverse": revisions["initial"], "nonregular": revisions["nonregular"],
                  "missing": "1" * 40}.get(case, revisions["forward"])
        git(project, "update-index", "--cacheinfo", "160000", target, path)
        expected = case in ("local-forward", "remote-forward", "detach-forward")
        (project / "submodule-checkout.json").write_text(json.dumps(
            {"path": path, "expected": expected, "update": True, "detach_attached": attach}))
        (project / "addons/probe/probe.gd").write_text(SUBMODULE_CHECKOUT_PROBE)
        watched = (project / ".git/index", project / ".git/config", project / ".git/HEAD", modules,
                   admin / "config", admin / "FETCH_HEAD", child / ".local", managed / "keep")
        parent_and_metadata = {file: file.read_bytes() if file.exists() else None for file in watched}
        pending_child = {file: file.read_bytes() for file in (admin / "index", admin / "HEAD", child / asset.name)}
        objects = git(child, "cat-file", "--batch-all-objects", "--batch-check=%(objectname)").splitlines()
        refs = git(child, "for-each-ref", "--format=%(refname) %(objectname)")
        assert (target in objects) == local_object, case
        options = {} if case == "no-worktree-grant" else {"GODOT_KOTLIN_VCS_SWITCH_WORKTREE_ROOT": str(project.resolve())}
        grant = (shallow_seed if case == "wrong-file-grant" else remote
                 if not local_object and case != "no-file-grant" else None)
        result = run(engine, project, "--editor", write=True, remote_root=grant, launch_options=options)
        flag = str(expected).lower()
        output = result["output"]
        marker = "VCS_SUBMODULE_DETACH_UPDATE" if attach else "VCS_SUBMODULE_UPDATE"
        assert f"{marker} refused=true checkout={flag} repeated={flag}" in output, (case, output)
        assert "KotlinGitStatus factory: allocated=2 freed=2 live=0" in output and "ERROR:" not in output, (case, output)
        assert parent_and_metadata == {file: file.read_bytes() if file.exists() else None for file in watched}, case
        assert git(child, "for-each-ref", "--format=%(refname) %(objectname)") == refs, case
        assert git(child, "rev-parse", "HEAD").strip() == (target if expected else initial), case
        assert not (child / "alias").is_symlink()
        final_objects = git(child, "cat-file", "--batch-all-objects", "--batch-check=%(objectname)").splitlines()
        if expected:
            assert (child / asset.name).read_bytes() == b"forward\x00\r\n"
            assert git(child, "branch", "--show-current").strip() == ""
            if not local_object:
                assert target in final_objects and revisions["tip"] not in final_objects and revisions["nonregular"] not in final_objects
        else:
            assert pending_child == {file: file.read_bytes() for file in pending_child}, case
        if not expected or local_object:
            assert final_objects == objects, case
        assert admin.is_dir()
        assert admin.is_symlink() == (case == "gitdir-alias")
        assert (project / ".git/modules").exists() == (variant == "competing-admin"), case
        results[case] = {"exit": result["exit"], "updated": expected, "target_already_local": local_object,
                         "parent_unchanged": True, "child_refs_and_config_unchanged": True,
                         "witness": [line for line in output.splitlines() if line.startswith(marker)]}
    return results


def verify_cached_submodule_checkout(engine, scratch, extension_dir, *, cases=None):
    scratch = scratch.resolve()
    source = scratch / "cached-checkout-source"
    source.mkdir()
    git(source, "init", "-q", "-b", "child")
    author = ("-c", "user.name=Parity Probe", "-c", "user.email=parity@example.invalid")
    asset = source / "asset.txt"
    revisions = {}
    for label in ("initial", "forward", "nonregular"):
        asset.write_bytes(label.encode() + b"\0\r\n")
        if label == "nonregular":
            (source / "alias").symlink_to(asset.name)
        git(source, "add", "--", ".")
        git(source, *author, "commit", "-qm", label)
        revisions[label] = git(source, "rev-parse", "HEAD").strip()
    aliased_tree_commit = submodule_alias_commit(source, revisions["forward"], ("Café.txt", "Cafe\u0301.txt"), author)
    git(source, "update-ref", "refs/heads/aliased-checkout", aliased_tree_commit)
    if cases is None:
        cases = ("exact-empty", "forward-missing", "nested-admin", "no-init", "no-worktree-grant", "no-write-grant",
                 "reverse", "missing-object", "nonregular", "hidden-file", "active-cache", "cached-index-edited",
                 "cached-index-hidden", "cache-alias", "alternates", "linked-worktree", "cache-lock",
                 "bare-cache", "missing-blob", "cached-unicode-tree-alias")
    outcomes = {}
    for case in cases:
        project = scratch / f"cached-checkout-{case}"
        prepare(project, extension_dir, False)
        git(project, "init", "-q", "-b", "parity-main")
        path = "modules/child 选"
        child = project / path
        name = "vendor/engine/terrain" if case == "nested-admin" else "selected"
        git(project, "-c", "protocol.file.allow=always", "submodule", "add", "--name", name,
            source.as_uri(), path)
        sibling = project / "modules/other"
        sibling.mkdir()
        other = sibling / ".keep"
        other.write_bytes(b"unrelated bytes\x00\r\n")
        start = revisions["forward" if case == "reverse" else "initial"]
        git(child, "switch", "-q", "--detach", start)
        git(project, "add", "--", path)
        git(project, *author, "commit", "-qm", "Record the cached child")
        git(project, "submodule", "deinit", "--", path)
        if case != "no-init":
            git(project, "submodule", "init", "--", path)
            # The cache operation must work without a reachable or authorized remote.
            git(project, "config", f"submodule.{name}.url", (scratch / "missing-remote.git").as_uri())
        git(project, "config", "submodule.recurse", "true")
        admin = project / ".git/modules" / name

        def cached(*args):
            return git(admin, f"--git-dir={admin}", f"--work-tree={admin}", *args)

        target = {"exact-empty": revisions["initial"], "reverse": revisions["initial"],
                  "nonregular": revisions["nonregular"], "missing-object": "1" * 40,
                  "cached-unicode-tree-alias": aliased_tree_commit}.get(case, revisions["forward"])
        git(project, "update-index", "--cacheinfo", "160000", target, path)
        if case == "forward-missing":
            child.rmdir()
        elif case == "hidden-file":
            (child / ".hidden").write_bytes(b"preserve user bytes\x00\xff\r\n")
        elif case == "active-cache":
            cached("config", "core.worktree", "../../../modules/child 选")
        elif case == "cached-index-edited":
            blob = git(source, "rev-parse", f'{revisions["forward"]}:{asset.name}').strip()
            cached("update-index", "--cacheinfo", "100644", blob, asset.name)
        elif case == "cached-index-hidden":
            cached("update-index", "--assume-unchanged", "--", asset.name)
            assert cached("ls-files", "-v", "--", asset.name) == f"h {asset.name}\n"
        elif case == "cache-alias":
            alias = admin.with_name(".actual")
            admin.rename(alias)
            admin.symlink_to(alias.name, target_is_directory=True)
        elif case == "alternates":
            (admin / "objects/info/alternates").write_text(str(source / ".git/objects") + "\n")
        elif case == "linked-worktree":
            (admin / "worktrees/other").mkdir(parents=True)
        elif case == "cache-lock":
            (admin / "index.lock").write_bytes(b"another process owns the lock")
        elif case == "bare-cache":
            cached("config", "core.bare", "true")
        elif case == "missing-blob":
            synthetic = scratch / "missing-blob-payload"
            synthetic.write_bytes(b"this loose blob will be removed in the fixture")
            blob = cached("hash-object", "-w", "--", str(synthetic)).strip()
            index_file = admin / "index"
            expected_index = index_file.read_bytes()
            cached("update-index", "--add", "--cacheinfo", "100644", blob, "missing.txt")
            tree = cached("write-tree").strip()
            target = cached(*author, "commit-tree", tree, "-p", start, "-m", "Tree with absent payload").strip()
            index_file.write_bytes(expected_index)
            (admin / "objects" / blob[:2] / blob[2:]).unlink()
            git(project, "update-index", "--cacheinfo", "160000", target, path)
        expected = case in ("exact-empty", "forward-missing", "nested-admin")
        (project / "addons/probe/probe.gd").write_text(SUBMODULE_CHECKOUT_PROBE)
        (project / "submodule-checkout.json").write_text(json.dumps({"path": path, "expected": expected}))
        parent_paths = (project / ".git/index", project / ".git/config", project / ".git/HEAD", project / ".gitmodules", other)
        parent = {file: file.read_bytes() for file in parent_paths}
        child_before = {file.relative_to(child): file.read_bytes() for file in child.iterdir() if file.is_file()} if child.is_dir() else None
        cache_paths = (admin / "HEAD", admin / "index", admin / "config", admin / "FETCH_HEAD",
                       admin / "objects/info/alternates", admin / "index.lock")
        cache = {file: file.read_bytes() if file.exists() else None for file in cache_paths}
        refs = cached("for-each-ref", "--format=%(refname) %(objectname)")
        objects = cached("cat-file", "--batch-all-objects", "--batch-check=%(objectname)")
        options = {} if case == "no-worktree-grant" else {"GODOT_KOTLIN_VCS_SWITCH_WORKTREE_ROOT": str(project)}
        result = run(engine, project, "--editor", write=case != "no-write-grant", launch_options=options)
        output = result["output"]
        flag = str(expected).lower()
        assert f"VCS_SUBMODULE_CHECKOUT refused=true checkout={flag} repeated=false" in output, (case, output)
        assert "KotlinGitStatus factory: allocated=2 freed=2 live=0" in output and "ERROR:" not in output, (case, output)
        assert parent == {file: file.read_bytes() for file in parent_paths}, case
        assert refs == cached("for-each-ref", "--format=%(refname) %(objectname)"), case
        assert objects == cached("cat-file", "--batch-all-objects", "--batch-check=%(objectname)"), case
        if expected:
            kind = b"initial" if case == "exact-empty" else b"forward"
            assert (child / asset.name).read_bytes() == kind + b"\0\r\n"
            assert git(child, "rev-parse", "HEAD").strip() == target
            assert git(child, "branch", "--show-current").strip() == ""
            assert (child / ".git").is_file() and not (admin / "FETCH_HEAD").exists(), case
        else:
            assert cache == {file: file.read_bytes() if file.exists() else None for file in cache_paths}, case
            child_after = {file.relative_to(child): file.read_bytes() for file in child.iterdir() if file.is_file()}
            assert child_after == child_before, case
        print(f"VCS_SUBMODULE_CACHED_CHECKOUT case={case} checkout={flag} preserved=true", flush=True)
        outcomes[case] = {"exit": result["exit"], "restored": expected, "parent_and_named_refs_unchanged": True,
                          "object_inventory_unchanged": True}
    return outcomes


def verify_untracked_preview(engine, scratch, extension_dir):
    project = scratch / "untracked-preview"
    prepare(project, extension_dir, True)
    git(project, "reset", "--hard", "-q")
    (project / "addons/probe/probe.gd").write_text(UNTRACKED_PROBE)
    (project / ".git/info/exclude").write_text("preview_case\npreview_path\npreview-ignored.txt\n")
    attributes = project / ".git/info/attributes"
    attributes.write_text("*.txt text eol=crlf\n")
    expected_text = b"preview line one\r\npreview line two\r\n"
    preview = project / '待预览 "new".txt'
    (project / "preview_path").write_text(preview.name)
    preview.write_bytes(expected_text)
    preview.chmod(0o755)
    git(project, "config", "core.filemode", "true")
    (project / "preview-symlink.txt").symlink_to(preview.name)
    (project / "preview-ignored.txt").write_text("ignored")
    (project / "preview-large.txt").write_bytes(b"x" * 256001)
    (project / "preview-folder").mkdir()
    (project / "preview-folder/hidden.txt").write_text("collapsed folder")
    before = (project / ".git/index").read_bytes()
    head = git(project, "rev-parse", "HEAD")
    results = {}
    stage_grant = "GODOT_KOTLIN_VCS_STAGE_UNTRACKED_ROOT"
    preview_grant = "GODOT_KOTLIN_VCS_SHOW_UNTRACKED_ROOT"
    canonical_project = str(project.resolve())
    index_lock = project / ".git/index.lock"
    for name, mode, options in (
        ("default-hidden", "hide", {}),
        ("wrong-root", "hide", {preview_grant: str(scratch)}),
        ("granted", "discard", {preview_grant: canonical_project}),
        ("stage-no-grant", "stage", {preview_grant: canonical_project}),
        ("stage-wrong-root", "stage", {preview_grant: canonical_project, stage_grant: str(scratch)}),
        ("stage-index-lock", "stage", {preview_grant: canonical_project, stage_grant: canonical_project}),
        ("stage", "stage", {preview_grant: canonical_project, stage_grant: canonical_project}),
        ("unstage", "unstage", {preview_grant: canonical_project, stage_grant: canonical_project}),
        ("stage-raw", "stage", {preview_grant: canonical_project, stage_grant: canonical_project}),
        ("unstage-raw", "unstage", {preview_grant: canonical_project, stage_grant: canonical_project}),
    ):
        if name == "stage-raw":
            attributes.write_text("*.txt -text\n")
            git(project, "config", "core.filemode", "false")
        (project / "preview_case").write_text(mode)
        if name == "stage-index-lock":
            index_lock.write_bytes(b"existing lock")
        result = run(engine, project, "--editor", write=True, launch_options=options)
        visible = str(mode != "hide").lower()
        diff = str(mode not in ("hide", "unstage")).lower()
        marker = (f"VCS_UNTRACKED_PREVIEW mode={mode} visible={visible} diff={diff} "
                  "filtered=true preserved=true ok=true")
        assert marker in result["output"] and "ERROR:" not in result["output"]
        if name == "granted":
            assert "KotlinGitStatus refused discard:" in result["output"]
        if name in ("stage-no-grant", "stage-wrong-root", "stage-index-lock"):
            assert "KotlinGitStatus refused stage:" in result["output"]
        if name == "stage-index-lock":
            assert index_lock.read_bytes() == b"existing lock"
            index_lock.unlink()
        if name in ("stage", "stage-raw"):
            assert git(project, "diff", "--cached", "--name-only", "-z") == preview.name + "\0"
            raw_oid = git(project, "hash-object", "--no-filters", "--", preview.name).strip()
            expected_oid = git(project, "hash-object", "--path=" + preview.name, "--", preview.name).strip()
            actual_oid = git(project, "rev-parse", ":" + preview.name).strip()
            normalized = expected_oid != raw_oid
            identical = actual_oid == expected_oid
            actual_mode = git(project, "ls-files", "--stage", "--", preview.name).split(" ", 1)[0]
            witness = (f"VCS_UNTRACKED_STAGE normalized={str(normalized).lower()} "
                       f"identical={str(identical).lower()} index_mode={actual_mode}")
            print(witness)
            assert normalized == (name == "stage") and identical, witness
            assert actual_mode == ("100755" if name == "stage" else "100644"), witness
        elif mode == "unstage":
            assert git(project, "diff", "--cached", "--name-only") == ""
        else:
            assert (project / ".git/index").read_bytes() == before
        assert git(project, "rev-parse", "HEAD") == head
        assert preview.read_bytes() == expected_text and preview.stat().st_mode & 0o777 == 0o755
        assert not list((project / ".git").glob("kotlin-stage-*"))
        results[name] = {"exit": result["exit"], "witness": [marker]}
        if name in ("stage", "stage-raw"):
            results[name]["witness"].append(witness)
    # Git's intent-to-add entry appears as an unstaged A even without a preview grant.
    git(project, "add", "--intent-to-add", "--", preview.name)
    assert git(project, "status", "--porcelain=v1", "--untracked-files=no", "--", preview.name).startswith(" A ")
    intent_index = (project / ".git/index").read_bytes()
    for name, mode, write in (("intent-readonly-discard", "discard", False), ("intent-write-discard", "discard", True),
                              ("intent-stage", "stage", True), ("intent-unstage", "unstage", True)):
        (project / "preview_case").write_text(mode)
        result = run(engine, project, "--editor", write=write)
        marker = (f"VCS_UNTRACKED_PREVIEW mode={mode} visible=true diff={str(mode != 'unstage').lower()} "
                  "filtered=true preserved=true ok=true")
        assert marker in result["output"] and "ERROR:" not in result["output"]
        if mode == "discard":
            assert "KotlinGitStatus refused discard:" in result["output"]
            assert (project / ".git/index").read_bytes() == intent_index
        elif mode == "stage":
            assert git(project, "diff", "--cached", "--name-only", "-z") == preview.name + "\0"
            assert git(project, "rev-parse", ":" + preview.name) == git(project, "hash-object", "--", preview.name)
        else:
            assert git(project, "diff", "--cached", "--name-only") == ""
        assert git(project, "rev-parse", "HEAD") == head
        assert preview.read_bytes() == expected_text and preview.stat().st_mode & 0o777 == 0o755
        results[name] = {"exit": result["exit"], "witness": [marker]}
    return results


# Godot's filesystem scanner (editor/file_system/editor_file_system.cpp:454) intermittently logs this
# non-fatal condition when a directory entry name contains a control character. It is engine-side and
# independent of the VCS adapter; staging correctness is asserted against Git directly.
GODOT_CONTROL_NAME_SCAN_ERROR = 'ERROR: Condition "split.size() < 9" is true. Continuing.'


def _control_name_errors(output: str) -> list:
    return [line for line in output.splitlines()
            if "ERROR:" in line and line != GODOT_CONTROL_NAME_SCAN_ERROR]


def verify_untracked_control_name(engine, scratch, extension_dir):
    # git apply --summary emits the created path verbatim, so a line feed inside the name is not a
    # second summary line. The adapter must stage such a previewable file exactly as Git would.
    project = scratch / "untracked-control-name"
    prepare(project, extension_dir, True)
    git(project, "reset", "--hard", "-q")
    (project / "addons/probe/probe.gd").write_text(UNTRACKED_PROBE)
    (project / ".git/info/exclude").write_text("preview_case\npreview_path\n")
    name = "pre\npost.txt"
    target = project / name
    contents = b"preview line one\npreview line two\n"
    target.write_bytes(contents)
    (project / "preview_path").write_text(name)
    canonical_project = str(project.resolve())
    preview_grant = "GODOT_KOTLIN_VCS_SHOW_UNTRACKED_ROOT"
    stage_grant = "GODOT_KOTLIN_VCS_STAGE_UNTRACKED_ROOT"
    head = git(project, "rev-parse", "HEAD")
    index_before = (project / ".git/index").read_bytes()
    marker = "VCS_UNTRACKED_PREVIEW mode=stage visible=true diff=true filtered=true preserved=true ok=true"
    outcomes = {}

    def staged_names() -> bytes:
        # -z emits the path verbatim; read raw bytes so the line feed is not newline-translated.
        return subprocess.check_output(
            ["/usr/bin/git", "--no-optional-locks", "-C", str(project), "diff", "--cached", "--name-only", "-z"],
            env={"PATH": "/usr/bin:/bin", "LC_ALL": "C", "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null"})

    # Permission refusal: preview granted, staging not granted -> refused, branch/index/worktree untouched.
    (project / "preview_case").write_text("stage")
    result = run(engine, project, "--editor", write=True, launch_options={preview_grant: canonical_project})
    assert marker in result["output"] and not _control_name_errors(result["output"]), result["output"]
    assert "KotlinGitStatus refused stage:" in result["output"]
    assert staged_names() == b""
    assert (project / ".git/index").read_bytes() == index_before
    assert git(project, "rev-parse", "HEAD") == head
    assert target.read_bytes() == contents
    assert not list((project / ".git").glob("kotlin-stage-*"))
    outcomes["stage-no-grant"] = {"exit": result["exit"],
                                  "witness": [marker, "KotlinGitStatus refused stage:"]}

    # Positive: with both grants the line-feed-named file stages to Git's own OID and mode.
    result = run(engine, project, "--editor", write=True,
                 launch_options={preview_grant: canonical_project, stage_grant: canonical_project})
    assert marker in result["output"] and not _control_name_errors(result["output"]), result["output"]
    assert staged_names() == name.encode() + b"\x00", staged_names()
    expected_oid = git(project, "hash-object", "--path=" + name, "--", name).strip()
    assert git(project, "rev-parse", ":" + name).strip() == expected_oid
    assert git(project, "ls-files", "--stage", "--", name).split(" ", 1)[0] == "100644"
    assert git(project, "rev-parse", "HEAD") == head
    assert target.read_bytes() == contents
    assert not list((project / ".git").glob("kotlin-stage-*"))
    witness = f"VCS_CONTROL_NAME_STAGE staged_oid={expected_oid} index_mode=100644"
    print(witness)
    outcomes["stage"] = {"exit": result["exit"], "witness": [marker, witness]}
    return outcomes


def verify_selected_untracked_file(engine, scratch, extension_dir):
    project = scratch / "selected-untracked"
    prepare(project, extension_dir, True)
    git(project, "reset", "--hard", "-q")
    (project / "addons/probe/probe.gd").write_text(UNTRACKED_PROBE)
    (project / ".git/info/exclude").write_text("preview_case\npreview_path\npreview_other\npreview_other_visible\nignored.txt\n")
    directory = project / "preview-folder"
    directory.mkdir()
    nested = directory / '路径 "quoted".txt'
    contents = b"preview line one\npreview line two\n"
    nested.write_bytes(contents)
    (directory / "sibling.txt").write_text("not selected")
    (directory / "ignored.txt").write_text("ignored")
    (directory / "link.txt").symlink_to(nested.name)
    assert "?? preview-folder/\n" in git(project, "status", "--porcelain=v1", "--untracked-files=normal")
    path = nested.relative_to(project).as_posix()
    root = str(project.resolve())
    preview_grant = {"GODOT_KOTLIN_VCS_SHOW_UNTRACKED_ROOT": root}
    file_grant = "GODOT_KOTLIN_VCS_SHOW_UNTRACKED_FILE"
    selected = {**preview_grant, file_grant: path}
    writable = {**selected, "GODOT_KOTLIN_VCS_STAGE_UNTRACKED_ROOT": root}
    head = git(project, "rev-parse", "HEAD")
    before = (project / ".git/index").read_bytes()
    outcomes = {}
    for name, mode, expected_path, options in (
        ("collapsed", "hide", path, preview_grant),
        ("no-preview-grant", "hide", path, {file_grant: path}),
        ("ignored", "hide", "preview-folder/ignored.txt", {**preview_grant, file_grant: "preview-folder/ignored.txt"}),
        ("symlink", "hide", "preview-folder/link.txt", {**preview_grant, file_grant: "preview-folder/link.txt"}),
        ("traversal", "hide", path, {**preview_grant, file_grant: "preview-folder/../" + path}),
        ("discard-refused", "discard", path, selected),
        ("stage-refused", "stage", path, selected),
        ("stage", "stage", path, writable),
        ("unstage", "unstage", path, writable),
    ):
        (project / "preview_path").write_text(expected_path)
        (project / "preview_case").write_text(mode)
        print("VCS_SELECTED_UNTRACKED case=" + name, flush=True)
        result = run(engine, project, "--editor", write=True, launch_options=options)
        marker = (f"VCS_UNTRACKED_PREVIEW mode={mode} visible={str(mode != 'hide').lower()} "
                  f"diff={str(mode in ('discard', 'stage')).lower()} filtered=true preserved=true ok=true")
        output = result["output"]
        assert marker in output and "ERROR:" not in output
        if name == "discard-refused":
            assert "KotlinGitStatus refused discard:" in output
        if name == "stage-refused":
            assert "KotlinGitStatus refused stage:" in output
        if name == "stage":
            assert git(project, "diff", "--cached", "--name-only", "-z") == path + "\0"
            assert git(project, "rev-parse", ":" + path) == git(project, "hash-object", "--", path)
        elif name == "unstage":
            assert git(project, "diff", "--cached", "--name-only") == ""
        else:
            assert (project / ".git/index").read_bytes() == before
        assert git(project, "rev-parse", "HEAD") == head and nested.read_bytes() == contents
        assert (directory / "sibling.txt").read_text() == "not selected"
        assert not list((project / ".git").glob("kotlin-stage-*"))
        outcomes[name] = {"exit": result["exit"], "witness": [marker]}
    extra = project / "another-folder/second.txt"
    extra.parent.mkdir()
    extra.write_text("other selected file")
    extra_path = extra.relative_to(project).as_posix()
    (project / "preview_path").write_text(path)
    (project / "preview_other").write_text(extra_path)
    expected_other = project / "preview_other_visible"
    multi = "GODOT_KOTLIN_VCS_SHOW_UNTRACKED_FILES"
    multi_index = (project / ".git/index").read_bytes()
    for name, mode, other_visible, options in (
        ("multiple", "discard", True, {**preview_grant, multi: f"{path}\n{extra_path}\n{path}"}),
        ("multiple-with-single", "discard", True, {**selected, multi: f"{extra_path}\n{path}"}),
        ("multiple-over-limit", "hide", False, {**preview_grant, multi: "\n".join([path, extra_path] * 9)}),
        ("multiple-no-root", "hide", False, {multi: f"{path}\n{extra_path}"}),
    ):
        (project / "preview_case").write_text(mode)
        if other_visible:
            expected_other.touch()
        else:
            expected_other.unlink(missing_ok=True)
        print("VCS_SELECTED_UNTRACKED case=" + name, flush=True)
        result = run(engine, project, "--editor", write=True, launch_options=options)
        count = int(other_visible)
        marker = f"VCS_MULTI_UNTRACKED primary_rows={count} secondary_rows={count} ok=true"
        assert marker in result["output"] and "ERROR:" not in result["output"]
        if other_visible:
            assert "KotlinGitStatus refused discard:" in result["output"]
        assert git(project, "rev-parse", "HEAD") == head and nested.read_bytes() == contents
        assert extra.read_text() == "other selected file" and (project / ".git/index").read_bytes() == multi_index
        outcomes[name] = {"exit": result["exit"], "witness": [marker]}
    return outcomes


def verify_selected_untracked_directory(engine, scratch, extension_dir):
    project = scratch / "selected-untracked-directory"
    prepare(project, extension_dir, True)
    git(project, "reset", "--hard", "-q")
    (project / "addons/probe/probe.gd").write_text(UNTRACKED_PROBE)
    (project / ".git/info/exclude").write_text(
        "preview_case\npreview_path\npreview_other\npreview_other_visible\nignored.txt\n")
    directory = project / "approved-dir"
    directory.mkdir()
    path = "approved-dir/first.txt"
    other = "approved-dir/second.txt"
    contents = "preview line one\npreview line two\n"
    (project / path).write_text(contents)
    (project / other).write_text("second file")
    (directory / "ignored.txt").write_text("ignored")
    (directory / "large.txt").write_bytes(b"x" * 256_001)
    (directory / "link.txt").symlink_to("first.txt")
    (directory / "nested").mkdir()
    (directory / "nested/hidden.txt").write_text("deeper file")
    (project / "directory-link").symlink_to(directory.name)
    (project / "preview_path").write_text(path)
    (project / "preview_other").write_text(other)
    head = git(project, "rev-parse", "HEAD")
    index = (project / ".git/index").read_bytes()
    root_key = "GODOT_KOTLIN_VCS_SHOW_UNTRACKED_ROOT"
    directory_key = "GODOT_KOTLIN_VCS_SHOW_UNTRACKED_DIR"
    options = {root_key: str(project.resolve()), directory_key: directory.name}
    outcomes = {}

    def check(name, visible, grants):
        (project / "preview_case").write_text("discard" if visible else "hide")
        expected_other = project / "preview_other_visible"
        if visible:
            expected_other.touch()
        else:
            expected_other.unlink(missing_ok=True)
        print("VCS_SELECTED_UNTRACKED_DIR case=" + name, flush=True)
        result = run(engine, project, "--editor", write=True, launch_options=grants)
        count = int(visible)
        marker = f"VCS_MULTI_UNTRACKED primary_rows={count} secondary_rows={count} ok=true"
        assert marker in result["output"] and "ERROR:" not in result["output"], result["output"]
        assert (not visible or "KotlinGitStatus refused discard:" in result["output"])
        assert git(project, "rev-parse", "HEAD") == head and (project / ".git/index").read_bytes() == index
        assert (project / path).read_text() == contents and (project / other).read_text() == "second file"
        outcomes[name] = {"exit": result["exit"], "witness": [marker]}

    check("no-root", False, {directory_key: directory.name})
    check("symlink", False, {**options, directory_key: "directory-link"})
    check("traversal", False, {**options, directory_key: "../approved-dir"})
    check("selected", True, options)
    for i in range(15):
        (directory / f"candidate-{i:02}.txt").touch()
    check("too-many-files", False, options)
    for i in range(15):
        (directory / f"candidate-{i:02}.txt").unlink()
    for i in range(128):
        (directory / f"ignored-folder-{i:03}").mkdir()
    check("too-many-entries", False, options)
    for i in range(128):
        (directory / f"ignored-folder-{i:03}").rmdir()
    (directory / "nested/hidden.txt").unlink()
    deeper = directory / "nested/deeper"
    deeper.mkdir()
    for name in (path, other):
        (project / name).rename(deeper / Path(name).name)
    path = "approved-dir/nested/deeper/first.txt"
    other = "approved-dir/nested/deeper/second.txt"
    (project / "preview_path").write_text(path)
    (project / "preview_other").write_text(other)
    (directory / "nested/linked-directory").symlink_to(deeper, target_is_directory=True)
    repository = directory / "nested/embedded"
    repository.mkdir()
    git(repository, "init", "-q")
    (repository / "secret.txt").write_text("nested repository file")
    below = deeper / "beyond"
    below.mkdir()
    (below / "hidden.txt").write_text("below requested depth")
    depth_key = "GODOT_KOTLIN_VCS_SHOW_UNTRACKED_DIR_DEPTH"
    check("nested-default-hidden", False, options)
    check("nested-invalid-depth", False, {**options, depth_key: "5"})
    check("nested-too-shallow", False, {**options, depth_key: "2"})
    check("nested-selected", True, {**options, depth_key: "3"})
    for i in range(128):
        (deeper / f"ignored-folder-{i:03}").mkdir()
    check("nested-entry-budget", False, {**options, depth_key: "3"})
    return outcomes


def verify_worktree_discard(engine, scratch, extension_dir):
    project = scratch / "worktree-discard"
    prepare(project, extension_dir, True)
    (project / "addons/probe/probe.gd").write_text(DISCARD_PROBE)
    root = str(project.resolve())
    discard_grant = "GODOT_KOTLIN_VCS_DISCARD_ROOT"
    preview_grant = "GODOT_KOTLIN_VCS_SHOW_UNTRACKED_ROOT"
    quoted = '含引号 "quoted".txt'
    target = "discard-target.txt"
    baseline = "discard baseline\n"
    staged = "shared.txt"
    nested = "discard-parent/nested.txt"
    parent = (project / nested).parent
    parent.mkdir()
    # Tracked fixtures supply both leaf and ancestor collision shapes.
    (project / target).write_text(baseline)
    (project / nested).write_text(baseline)
    git(project, "add", "--", target, nested)
    git(project, "-c", "user.name=Parity Probe", "-c", "user.email=parity@example.invalid",
        "commit", "-qm", "Discard fixture", "--", target, nested)
    # The pathspec-limited commit must leave the shapes prepare() staged behind: shared.txt is still half written.
    head = git(project, "rev-parse", "HEAD")
    branch = git(project, "branch", "--show-current")
    outcomes = {}

    def drive(name, path, expect_refusal, grants, contents, *, write=True, dirty=False):
        (project / "discard_path").write_text(path)
        index_before = git(project, "ls-files", "--stage", "-z")
        print("VCS_WORKTREE_DISCARD case=" + name, flush=True)
        result = run(engine, project, "--editor", write=write, launch_options=grants)
        assert git(project, "ls-files", "--stage", "-z") == index_before, name
        refused = "KotlinGitStatus refused discard:" in result["output"]
        assert "ERROR:" not in result["output"], result["output"]
        panel_marker = ("VCS_DISCARD discard_rows=1 clicked=true "
                        f"dirty={str(dirty).lower()} preserved=true ok=true")
        assert panel_marker in result["output"], result["output"]
        assert refused == expect_refusal, (name, refused)
        assert git(project, "rev-parse", "HEAD") == head, name
        assert git(project, "branch", "--show-current") == branch, name
        for tracked, text in contents.items():
            present = project / tracked
            actual = present.read_text() if present.is_file() else None
            assert actual == text, (name, tracked, actual)
        witness = f"VCS_WORKTREE_DISCARD case={name} refused={str(refused).lower()} preserved=true"
        print(witness, flush=True)
        outcomes[name] = {"exit": result["exit"],
                          "witness": [witness, panel_marker]}
        return result

    def porcelain(path):
        # NUL termination keeps Git from quoting the non-ASCII fixture path, so the two status columns stay readable.
        rows = [row for row in git(project, "status", "--porcelain=v1", "-z", "--untracked-files=no", "--", path)
                .split("\0") if row]
        assert len(rows) <= 1, (path, rows)
        return rows[0][:2] if rows else ""

    assert porcelain(staged) == "MM" and porcelain(quoted) == " M" and porcelain(target) == ""
    # The write grant alone never rewrites the work tree, and a discard grant naming another directory does not either.
    drive("no-discard-grant", quoted, True, {}, {quoted: "unstaged"})
    drive("wrong-discard-root", quoted, True, {discard_grant: str(scratch)}, {quoted: "unstaged"})
    drive("read-only", quoted, True, {discard_grant: root}, {quoted: "unstaged"}, write=False)
    # A file the index does not hold stays on disk: discard never deletes what it cannot restore.
    (project / "discarded-untracked.txt").write_text("keep me")
    drive("untracked", "discarded-untracked.txt", True, {discard_grant: root, preview_grant: root},
          {"discarded-untracked.txt": "keep me"})
    (project / "intent-to-add.txt").write_text("keep me too")
    git(project, "add", "--intent-to-add", "--", "intent-to-add.txt")
    drive("intent-to-add", "intent-to-add.txt", True, {discard_grant: root}, {"intent-to-add.txt": "keep me too"})
    assert porcelain("intent-to-add.txt") == " A"
    git(project, "reset", "--quiet", "--", "intent-to-add.txt")
    (project / "intent-to-add.txt").unlink()
    (project / target).unlink()
    (project / target).symlink_to(quoted)
    drive("type-change", target, True, {discard_grant: root}, {quoted: "unstaged"})
    assert (project / target).is_symlink() and porcelain(target) == " T"
    (project / target).unlink()
    git(project, "checkout", "--", target)
    # Git reports all three collisions as deletions. Its raw restore can replace the blocking entry.
    (project / target).unlink()
    (project / target).mkdir()
    nested_untracked = f"{target}/keep.txt"
    (project / nested_untracked).write_text("untracked child")
    assert porcelain(target) == " D"
    drive("directory-at-leaf", target, True, {discard_grant: root}, {nested_untracked: "untracked child"})
    (project / nested_untracked).unlink()
    (project / target).rmdir()
    git(project, "checkout", "--", target)

    (project / nested).unlink()
    parent.rmdir()
    parent.write_text("untracked parent")
    assert porcelain(nested) == " D"
    drive("file-at-parent", nested, True, {discard_grant: root}, {parent.name: "untracked parent"})
    parent.unlink()

    alternate = project / "discard-alternate"
    alternate.mkdir()
    alternate_file = alternate / "nested.txt"
    alternate_file.write_text("keep symlink destination")
    parent.symlink_to(alternate.name, target_is_directory=True)
    assert porcelain(nested) == " D"
    drive("symlink-at-parent", nested, True, {discard_grant: root},
          {nested: "keep symlink destination", str(alternate_file.relative_to(project)): "keep symlink destination"})
    assert parent.is_symlink() and parent.readlink() == Path(alternate.name)
    parent.unlink()
    alternate_file.unlink()
    alternate.rmdir()
    drive("deleted-with-missing-parent", nested, False, {discard_grant: root}, {nested: baseline})
    assert porcelain(nested) == ""

    # With no index blob there is nothing to restore from, so the refusal leaves the on-disk edit alone.
    git(project, "rm", "--cached", "-q", "--", target)
    (project / target).write_text("edited outside the index")
    drive("staged-deletion", target, True, {discard_grant: root, preview_grant: root},
          {target: "edited outside the index"})
    assert porcelain(target) == "D "
    git(project, "reset", "--quiet", "--", target)
    (project / target).write_text(baseline)
    assert porcelain(target) == "" and porcelain(quoted) == " M"
    unsaved = project / "discard-unsaved.gd"
    unsaved.write_text("extends Node\n")
    drive("unsaved-script", quoted, True, {discard_grant: root},
          {quoted: "unstaged", unsaved.name: "extends Node\n"}, dirty=True)
    unsaved.unlink()
    # The accepted shapes: a work-tree edit returns to the index blob and a deleted file comes back.
    drive("modified", quoted, False, {discard_grant: root}, {quoted: "baseline"})
    assert porcelain(quoted) == ""
    (project / target).unlink()
    drive("deleted", target, False, {discard_grant: root}, {target: baseline})
    assert porcelain(target) == "" and porcelain(staged) == "MM"
    # A discard only rewrites the work-tree half; the staged half, HEAD and the branch stay where they were.
    staged_entry = git(project, "ls-files", "--stage", "--", staged)
    drive("staged-and-worktree", staged, False, {discard_grant: root}, {staged: "staged"})
    assert git(project, "ls-files", "--stage", "--", staged) == staged_entry
    assert porcelain(staged) == "M "
    assert git(project, "diff", "--name-only", "-z", "--", staged) == ""
    assert git(project, "rev-parse", "HEAD") == head and git(project, "branch", "--show-current") == branch
    return outcomes


def verify_rename_budget_history(engine, scratch, extension_dir):
    """Compare the adapter against Git on histories that leave the budgets Git uses to pair renames and copies."""
    project = scratch / "rename-budget-history"
    prepare(project, extension_dir, True, rename_budget_history=True)
    (project / "addons/probe").mkdir(parents=True, exist_ok=True)
    (project / "addons/probe/probe.gd").write_text(RENAME_BUDGET_PROBE)
    git(project, "-c", "user.name=Parity Probe", "-c", "user.email=parity@example.invalid", "add", "-A")
    git(project, "-c", "user.name=Parity Probe", "-c", "user.email=parity@example.invalid",
        "commit", "-qm", "Probe commits the project")
    result = run(engine, project, "--editor")
    output = result["output"]
    assert "ERROR:" not in output, output
    assert "KotlinGitStatus refused malformed patch" not in output, output
    assert "VCS_RENAME_BUDGET shapes=true panel=true refused=true" in output, output
    assert "VCS_RENAME_PANEL rows=6 placeholders=0 halves=true contents=true scoped=true" in output, output
    shapes = next((line for line in output.splitlines() if line.startswith("VCS_RENAME_BUDGET [")), "")
    assert shapes, output
    # Asking Git the way the adapter asks it is the second opinion on the shapes the panel was given.
    subjects = {}
    for row in git(project, "log", "--format=%H\x1f%s").strip().splitlines():
        oid, title = row.split("\x1f", 1)
        subjects.setdefault(title, oid)
    counts = {}
    for title in RENAME_TITLES:
        patch = git(project, *RENAME_QUERY_FLAGS, subjects.get(title, ""), "--")
        counts[title] = {
            "entries": patch.count("diff --git "),
            "renames": patch.count("\nrename from "),
            "copies": patch.count("\ncopy from "),
            "additions": patch.count("\nnew file mode "),
            "deletions": patch.count("\ndeleted file mode "),
        }
    assert counts[RENAME_TITLES[0]] == {"entries": 6, "renames": 0, "copies": 0, "additions": 3, "deletions": 3}, counts
    assert counts[RENAME_TITLES[1]] == {"entries": 16, "renames": 16, "copies": 0, "additions": 0, "deletions": 0}, counts
    assert counts[RENAME_TITLES[2]] == {"entries": 600, "renames": 0, "copies": 0, "additions": 300, "deletions": 300}, counts
    return {
        "exit": result["exit"],
        "witness": [shapes, "VCS_RENAME_BUDGET shapes=true panel=true refused=true ok=true"],
        "git": counts,
    }


# Horizontal tab and line feed have their own transport fixtures.
ASCII_CONTROL_CODES = tuple(code for code in range(1, 32) if code not in (9, 10)) + (127,)
ASCII_CONTROL_REMOTE_NAME = "transport" + "".join(chr(code) for code in ASCII_CONTROL_CODES) + ".git"
C1_CONTROL_REMOTE_NAME = "transport" + "".join(chr(code) for code in range(0x80, 0xA0)) + ".git"


def verify_transport(engine, scratch, extension_dir, *, bare_name="transport.git", path_style="uri"):
    project = scratch / "transport-worktree"
    bare = scratch / bare_name
    other = scratch / "not-authorized.git"
    branch = "refs/heads/parity-main"
    tracking = "refs/remotes/transfer/parity-main"
    git(scratch, "init", "--bare", "-q", str(bare))
    git(scratch, "init", "--bare", "-q", str(other))
    prepare(project, extension_dir, True)
    (project / "addons/probe/probe.gd").write_text(TRANSPORT_PROBE)
    git(project, "reset", "--hard", "-q")
    git(project, "config", "user.name", "Parity Transport")
    git(project, "config", "user.email", "transport@example.invalid")
    if path_style == "relative":
        endpoint = f"../{bare.name}"
    elif path_style == "absolute":
        endpoint = str(bare.resolve())
    else:
        endpoint = bare.resolve().as_uri()
    git(project, "config", "remote.transfer.url", endpoint)
    original = git(project, "rev-parse", branch).strip()
    state = (project / "shared.txt").read_bytes()
    index = (project / ".git/index").read_bytes()
    outcomes = {}
    unicode_space = "\u00a0" in bare_name
    tab_path = "\t" in bare_name
    newline_path = "\n" in bare_name
    unicode_lines = "\u2028" in bare_name or "\u2029" in bare_name
    ascii_controls = bare_name == ASCII_CONTROL_REMOTE_NAME
    c1_controls = bare_name == C1_CONTROL_REMOTE_NAME

    def action(case, label, expected, *, grant=True, remote=bare):
        (project / "transport_action").write_text(label)
        result = run(engine, project, "--editor", write=grant, remote_root=remote)
        output = result["output"]
        assert f"VCS_TRANSPORT action={label} invoked=true" in output, output
        assert expected in output and "KotlinGitStatus factory: allocated=1 freed=1 live=0" in output, (case, expected, output)
        assert "ERROR:" not in output, output
        assert (project / "shared.txt").read_bytes() == state
        assert (project / ".git/index").read_bytes() == index
        assert not (project / ".git/FETCH_HEAD").exists()
        outcomes[case] = {"exit": result["exit"], "witness": [
            line for line in output.splitlines() if line.startswith(("VCS_TRANSPORT", "[godot-kotlin] KotlinGitStatus"))
        ]}

    action("no-write-grant", "Push", "refused push:", grant=False)
    action("wrong-bare-grant", "Push", "refused push:", remote=other)
    if " " in bare_name:
        approved = bare.resolve().as_uri()
        assert "%20" in approved
        refused_spellings = [("raw-space-refused", approved.replace("%20", " ")),
                             ("double-encoded-space-refused", approved.replace("%20", "%2520"))]
        if "%" in bare_name:
            assert all(escape in approved for escape in ("%23", "%3F", "%2520"))
            refused_spellings.extend([
                ("unescaped-reserved-refused", approved.replace("%23", "#").replace("%3F", "?")),
                ("literal-escape-decoded-refused", approved.replace("%2520", "%20")),
            ])
        if not bare_name.isascii():
            assert "%E8%BF%9C" in approved and "%F0%9F%99%82" in approved
            refused_spellings.extend([
                ("invalid-utf8-refused", approved.replace("%E8", "%FF", 1)),
                ("mixed-utf8-spelling-refused", approved.replace("%E8%BF%9C", "远", 1)),
            ])
        if FILE_SHELL_MARKER in bare_name:
            assert all(escape in approved for escape in ("%22", "%5B", "%24%28"))
            refused_spellings.extend([
                ("encoded-separator-refused", approved.replace("/transport%20", "%2Ftransport%20", 1)),
                ("mixed-punctuation-refused", approved.replace("%22", '"', 1)),
            ])
        for case, url in refused_spellings:
            git(project, "config", "remote.transfer.url", url)
            action(case, "Push", "refused push:")
        git(project, "config", "remote.transfer.url", approved)
    if unicode_space:
        approved = bare.resolve().as_uri()
        assert "%C2%A0" in approved and "%E2%80%83" in approved
        for case, url in (
            ("literal-unicode-space-refused", approved.replace("%C2%A0", "\u00a0")),
            ("lowercase-unicode-space-refused", approved.replace("%C2%A0", "%c2%a0")),
            ("double-encoded-unicode-space-refused", approved.replace("%C2%A0", "%25C2%25A0")),
        ):
            git(project, "config", "remote.transfer.url", url)
            action(case, "Push", "refused push:")
        for case, unsafe in (("control-path-refused", "control\u0081remote.git"),
                             ("next-line-control-path-refused", "line\u0085remote.git")):
            rejected = scratch / unsafe
            git(scratch, "init", "--bare", "-q", str(rejected))
            literal_url = rejected.resolve().as_uri().replace("%C2%81", "\u0081").replace("%C2%85", "\u0085")
            git(project, "config", "remote.transfer.url", literal_url)
            action(case, "Push", "refused push:", remote=rejected)
            assert git(rejected, "for-each-ref", "--format=%(refname)") == ""
        git(project, "config", "remote.transfer.url", approved)
    if tab_path:
        approved = bare.resolve().as_uri()
        assert "%09" in approved
        for case, url in (
            ("literal-tab-refused", approved.replace("%09", "\t")),
            ("double-encoded-tab-refused", approved.replace("%09", "%2509")),
            ("encoded-newline-refused", approved.replace("%09", "%0A")),
        ):
            git(project, "config", "remote.transfer.url", url)
            action(case, "Push", "refused push:")
        rejected = scratch / "return\rremote.git"
        git(scratch, "init", "--bare", "-q", str(rejected))
        raw_return_url = rejected.resolve().as_uri().replace("%0D", "\r")
        git(project, "config", "remote.transfer.url", raw_return_url)
        action("carriage-return-path-refused", "Push", "refused push:", remote=rejected)
        assert git(rejected, "for-each-ref", "--format=%(refname)") == ""
        git(project, "config", "remote.transfer.url", approved)
    if newline_path:
        approved = bare.resolve().as_uri()
        assert "%0A" in approved
        for case, url in (
            ("literal-newline-refused", approved.replace("%0A", "\n")),
            ("lowercase-newline-refused", approved.replace("%0A", "%0a")),
            ("double-encoded-newline-refused", approved.replace("%0A", "%250A")),
            ("encoded-separator-refused", approved.replace("/transport", "%2Ftransport", 1)),
        ):
            git(project, "config", "remote.transfer.url", url)
            action(case, "Push", "refused push:")
        git(project, "config", "remote.transfer.url", approved)
    if unicode_lines:
        approved = bare.resolve().as_uri()
        assert "%E2%80%A8" in approved and "%E2%80%A9" in approved
        for case, url in (
            ("literal-line-separator-refused", approved.replace("%E2%80%A8", "\u2028")),
            ("literal-paragraph-separator-refused", approved.replace("%E2%80%A9", "\u2029")),
            ("lowercase-line-separator-refused", approved.replace("%E2%80%A8", "%e2%80%a8")),
            ("double-encoded-paragraph-separator-refused", approved.replace("%E2%80%A9", "%25E2%2580%25A9")),
            ("encoded-separator-refused", approved.replace("/transport", "%2Ftransport", 1)),
        ):
            git(project, "config", "remote.transfer.url", url)
            action(case, "Push", "refused push:")
        git(project, "config", "remote.transfer.url", approved)
    if ascii_controls:
        approved = bare.resolve().as_uri()
        assert all(f"%{code:02X}" in approved for code in ASCII_CONTROL_CODES)
        for case, url in (
            ("literal-vtab-refused", approved.replace("%0B", "\v")),
            ("literal-formfeed-refused", approved.replace("%0C", "\f")),
            ("lowercase-vtab-refused", approved.replace("%0B", "%0b")),
            ("lowercase-formfeed-refused", approved.replace("%0C", "%0c")),
            ("double-encoded-vtab-refused", approved.replace("%0B", "%250B")),
            ("double-encoded-formfeed-refused", approved.replace("%0C", "%250C")),
            ("literal-return-refused", approved.replace("%0D", "\r")),
            ("lowercase-return-refused", approved.replace("%0D", "%0d")),
            ("double-encoded-return-refused", approved.replace("%0D", "%250D")),
            ("literal-delete-refused", approved.replace("%7F", "\x7f")),
            ("lowercase-delete-refused", approved.replace("%7F", "%7f")),
            ("double-encoded-delete-refused", approved.replace("%7F", "%257F")),
            ("encoded-nul-refused", approved.replace("%01", "%00")),
            ("encoded-separator-refused", approved.replace("/transport", "%2Ftransport", 1)),
        ):
            git(project, "config", "remote.transfer.url", url)
            action(case, "Push", "refused push:")
        git(project, "config", "remote.transfer.url", approved)
    if c1_controls:
        approved = bare.resolve().as_uri()
        assert all(f"%C2%{code:02X}" in approved for code in range(0x80, 0xA0))
        for case, url in (
            ("literal-c1-refused", approved.replace("%C2%81", "\u0081")),
            ("literal-next-line-refused", approved.replace("%C2%85", "\u0085")),
            ("lowercase-utf8-refused", approved.replace("%C2%8F", "%c2%8f")),
            ("double-encoded-c1-refused", approved.replace("%C2%81", "%25C2%2581")),
            ("invalid-utf8-refused", approved.replace("%C2%81", "%FF")),
            ("encoded-nul-refused", approved.replace("%C2%81", "%00")),
            ("encoded-separator-refused", approved.replace("/transport", "%2Ftransport", 1)),
        ):
            git(project, "config", "remote.transfer.url", url)
            action(case, "Push", "refused push:")
        git(project, "config", "remote.transfer.url", approved)
    if path_style in ("absolute", "relative"):
        alias = f".././{bare.name}" if path_style == "relative" else f"{bare.resolve().parent}/./{bare.name}"
        git(project, "config", "remote.transfer.url", alias)
        action("noncanonical-path-refused", "Push", "refused push:")
    if path_style == "relative":
        alias = scratch / "relative-remote-alias.git"
        alias.symlink_to(bare.name, target_is_directory=True)
        git(project, "config", "remote.transfer.url", f"../{alias.name}")
        action("relative-symlink-refused", "Push", "refused push:")
        assert alias.is_symlink()
    git(project, "config", "remote.transfer.url", endpoint)
    git(project, "config", f"url.{other.resolve().as_uri()}.insteadOf", endpoint)
    action("url-rewrite", "Push", "refused push:")
    git(project, "config", "--remove-section", f"url.{other.resolve().as_uri()}")
    action("force-refused", "Force Push", "refused push:")
    assert git(bare, "for-each-ref", "--format=%(refname)") == ""
    assert git(other, "for-each-ref", "--format=%(refname)") == ""

    hook = bare / "hooks/pre-receive"
    hook.write_text("#!/bin/sh\nexit 1\n")
    hook.chmod(0o700)
    try:
        action("active-bare-hook", "Push", "refused push:")
        assert git(bare, "for-each-ref", "--format=%(refname)") == ""
    finally:
        hook.unlink()
    action("push", "Push", "pushed authorized local branch")
    assert git(bare, "rev-parse", branch).strip() == original
    action("fetch", "Fetch", "fetched authorized local branch")
    assert git(project, "rev-parse", tracking).strip() == original
    if path_style == "uri" and not (unicode_space or unicode_lines or c1_controls) and (
            not bare_name.isascii() or FILE_SHELL_MARKER in bare_name):
        raw = str(bare.resolve()).replace(" ", "%20")
        git(project, "config", "remote.transfer.url", f"file://{raw}")
        case = "literal-punctuation-fetch" if FILE_SHELL_MARKER in bare_name else "literal-unicode-fetch"
        action(case, "Fetch", "fetched authorized local branch")
        assert git(project, "rev-parse", tracking).strip() == original
        git(project, "config", "remote.transfer.url", bare.resolve().as_uri())

    # Create successive remote commits independently of the worktree used by Godot.
    peer = scratch / "transport-peer"
    git(scratch, "clone", "-q", "--branch", "parity-main", str(bare), str(peer))
    git(peer, "config", "user.name", "Parity Peer")
    git(peer, "config", "user.email", "peer@example.invalid")
    git(peer, "commit", "--allow-empty", "-qm", "Same tree fast-forward")
    same = git(peer, "rev-parse", "HEAD").strip()
    git(peer, "push", "-q", "origin", "parity-main")
    action("pull-same-tree", "Pull", "pulled authorized same-tree fast-forward")
    assert git(project, "rev-parse", branch).strip() == same
    assert git(project, "rev-parse", tracking).strip() == same

    (peer / "shared.txt").write_text("different tree")
    git(peer, "commit", "-qam", "Different tree")
    different = git(peer, "rev-parse", "HEAD").strip()
    git(peer, "push", "-q", "origin", "parity-main")
    action("pull-different-tree", "Pull", "refused pull:")
    assert git(project, "rev-parse", branch).strip() == same
    assert git(project, "rev-parse", tracking).strip() == different
    action("push-non-fast-forward", "Push", "refused push:")
    assert git(bare, "rev-parse", branch).strip() == different
    git(bare, "update-ref", branch, original, different)
    action("fetch-rewind", "Fetch", "refused fetch:")
    assert git(project, "rev-parse", tracking).strip() == different
    return outcomes


def verify_submodule_network_group(engine, scratch, extension, *, multiple_targets=False, multiple_sources=False,
                                  https_source=False):
    from contextlib import ExitStack
    from editor_vcs_advanced import linked_https_source
    from editor_vcs_protocols import linked_daemon_source

    scratch = scratch.resolve()
    seed = scratch / "network-seed"
    seed.mkdir()
    author = ("-c", "user.name=Parity Probe", "-c", "user.email=parity@example.invalid")
    git(seed, "init", "-qb", "main")
    (seed / "asset.txt").write_bytes(b"before\0")
    git(seed, "add", "--", "asset.txt")
    git(seed, *author, "commit", "-qm", "Initial checkout")
    original = git(seed, "rev-parse", "HEAD").strip()

    source = scratch / "network-source"
    git(scratch, "clone", "-q", "--no-hardlinks", str(seed), str(source))
    (source / "asset.txt").write_bytes(b"after\0")
    git(source, *author, "commit", "-qam", "Network target")
    target = git(source, "rev-parse", "HEAD").strip()

    other = target
    if multiple_targets or multiple_sources or https_source:
        git(source, "switch", "-qc", "companion", original)
        (source / "asset.txt").write_bytes(b"second network target\0")
        git(source, *author, "commit", "-qam", "Companion network target")
        other = git(source, "rev-parse", "HEAD").strip()
        git(source, "switch", "-q", "main")
        assert other != target
        if https_source:
            cases = ("ready-https-mixed", "ready-https-both", "https-no-ca", "https-no-helper", "https-different-grant",
                     "https-redirect", "https-proxy", "https-wrong-branch")
        elif multiple_sources:
            cases = ("ready-sources-ipv4", "ready-sources-ipv6", "missing-source", "misbound-source",
                     "duplicate-source", "duplicate-source-branch", "conflicting-source-mode", "nonnumeric-source")
        else:
            cases = ("ready-multiple-ipv4", "ready-multiple-ipv6", "missing-second", "wrong-branch-mapping",
                     "duplicate-branch", "duplicate-commit", "ambiguous-legacy", "malformed-entry")
    else:
        cases = ("ready-ipv4", "ready-ipv6", "missing-pin", "wrong-pin", "wrong-branch", "wrong-url", "hidden-branch", "dirty-sibling")
    targets = (target, other)
    result = {}
    for case in cases:
        project = scratch / case
        prepare(project, extension, False)
        git(project, "init", "-qb", "main")
        paths = ("first", "second")
        for path, pinned in zip(paths, targets, strict=True):
            git(project, "-c", "protocol.file.allow=always", "submodule", "add", "-q", str(seed), path)
            git(project, "update-index", "--cacheinfo", "160000", pinned, path)
        git(project, *author, "commit", "-qm", "Index both selected targets")
        bare = scratch / f"{case}.git"
        git(scratch, "clone", "--bare", "-q", "--no-hardlinks", str(source), str(bare))
        if case == "hidden-branch":
            git(bare, "config", "uploadpack.hideRefs", "refs/heads/main")
        if case == "dirty-sibling":
            (project / paths[1] / "asset.txt").write_bytes(b"preserve user edit\0")
        addon = "kotlin-buffer-diff"
        shutil.copytree(ROOT / "editor-addons" / addon, project / "addons" / addon)
        (project / "addons/probe/probe.gd").write_text(SUBMODULE_PREFLIGHT_MENU_PROBE)
        ready = case.startswith("ready-")
        (project / "submodule-checkout.json").write_text(json.dumps({
            "case": case, "paths": paths, "expected": ready, "authorized": True,
        }))
        repositories = [project, *(project / path for path in paths)]
        admins = [Path(git(repo, "rev-parse", "--absolute-git-dir").strip()) for repo in repositories]
        temporary = scratch / f"{case}-private-probes"
        temporary.mkdir()
        host = "::1" if case.endswith("-ipv6") else "127.0.0.1"

        def snapshot():
            metadata = tuple((admin / name).read_bytes() if (admin / name).exists() else None
                             for admin in admins for name in ("HEAD", "index", "config", "FETCH_HEAD", "logs/HEAD"))
            refs = tuple(git(repo, "for-each-ref", "--format=%(refname) %(objectname)") for repo in repositories)
            objects = tuple(git(repo, "cat-file", "--batch-all-objects", "--batch-check=%(objectname)").splitlines()
                            for repo in repositories)
            files = tuple((project / path / "asset.txt").read_bytes() for path in paths)
            return metadata, refs, objects, files

        with ExitStack() as transport:
            if multiple_sources or https_source:
                second_root = scratch / (case + "-second-remote")
                second_root.mkdir()
                second = second_root / ("authorized.git" if https_source else "companion.git")
                git(scratch, "clone", "--bare", "-q", "--no-hardlinks", str(source), str(second))
                git(second, "symbolic-ref", "HEAD", "refs/heads/companion")
                if case != "ready-https-both":
                    git(second, "update-ref", "-d", "refs/heads/main")
                git(bare, "update-ref", "-d", "refs/heads/companion")
            first_host = "127.0.0.1" if multiple_sources or https_source else host
            url, grants, _, _ = transport.enter_context(linked_daemon_source(scratch, bare, case, original, target, first_host))
            second_url = url
            if https_source:
                second_url, grants, requests, token = transport.enter_context(linked_https_source(second_root))
                if case == "ready-https-both":
                    url = second_url
                elif case == "https-redirect":
                    second_url = second_url.replace("/authorized.git", "/redirect.git")
                    grants["GODOT_KOTLIN_VCS_HTTPS_REMOTE_URL"] = second_url
            elif multiple_sources:
                second_url, _, _, _ = transport.enter_context(
                    linked_daemon_source(second_root, second, case, original, other, host))
                assert url != second_url
            for path, endpoint in zip(paths, (url, second_url), strict=True):
                git(project, "config", f"submodule.{path}.url", endpoint if case != "wrong-url" else endpoint + "-not-granted")
            grants.update(GODOT_KOTLIN_VCS_SWITCH_WORKTREE_ROOT=str(project),
                          GODOT_KOTLIN_VCS_SUBMODULE_GIT_REMOTE_BRANCH="main",
                          TMPDIR=str(temporary))
            if https_source:
                grants.pop("GODOT_KOTLIN_VCS_SUBMODULE_GIT_REMOTE_BRANCH")
                if case == "https-no-ca":
                    grants.pop("GODOT_KOTLIN_VCS_HTTPS_CA_FILE")
                elif case == "https-no-helper":
                    grants.pop("GODOT_KOTLIN_VCS_HTTPS_HELPER")
                elif case == "https-different-grant":
                    grants["GODOT_KOTLIN_VCS_HTTPS_REMOTE_URL"] = second_url + "-not-granted"
                elif case == "https-proxy":
                    grants["GODOT_KOTLIN_VCS_HTTPS_PROXY"] = "http://127.0.0.1:1"
                branch = "unadvertised" if case == "https-wrong-branch" else "companion"
                grants["GODOT_KOTLIN_VCS_SUBMODULE_GIT_REMOTE_SOURCES"] = (
                    f"{url}\tmain\t{target}\n{second_url}\t{branch}\t{other}")
            elif multiple_sources:
                if case != "conflicting-source-mode":
                    for key in ("GODOT_KOTLIN_VCS_GIT_REMOTE_URL", "GODOT_KOTLIN_VCS_LINKED_GIT_REMOTE_COMMIT",
                                "GODOT_KOTLIN_VCS_SUBMODULE_GIT_REMOTE_BRANCH"):
                        grants.pop(key)
                first_pin = f"{url}\tmain\t{target}"
                second_pin = f"{second_url}\tcompanion\t{other}"
                variants = {
                    "missing-source": first_pin,
                    "misbound-source": f"{second_url}\tmain\t{target}\n{url}\tcompanion\t{other}",
                    "duplicate-source": f"{first_pin}\n{second_pin}\n{url}\tduplicate\t{target}",
                    "duplicate-source-branch": f"{first_pin}\n{second_pin}\n{url}\tmain\t{other}",
                    "nonnumeric-source": f"{first_pin}\n{second_pin}\n{url.replace('127.0.0.1', 'localhost')}\tmain\t{target}",
                }
                grants["GODOT_KOTLIN_VCS_SUBMODULE_GIT_REMOTE_SOURCES"] = variants.get(case, f"{first_pin}\n{second_pin}")
            elif multiple_targets:
                branch_key = "GODOT_KOTLIN_VCS_SUBMODULE_GIT_REMOTE_BRANCH"
                commit_key = "GODOT_KOTLIN_VCS_LINKED_GIT_REMOTE_COMMIT"
                if case != "ambiguous-legacy":
                    grants.pop(branch_key)
                    grants.pop(commit_key)
                rows = {
                    "missing-second": f"main\t{target}",
                    "wrong-branch-mapping": f"main\t{other}\ncompanion\t{target}",
                    "duplicate-branch": f"main\t{target}\nmain\t{other}",
                    "duplicate-commit": f"main\t{target}\ncompanion\t{target}",
                    "malformed-entry": f"main\t{target}\ncompanion {other}",
                }
                grants["GODOT_KOTLIN_VCS_SUBMODULE_GIT_REMOTE_TARGETS"] = rows.get(
                    case, f"main\t{target}\ncompanion\t{other}")
            elif case == "missing-pin":
                grants.pop("GODOT_KOTLIN_VCS_LINKED_GIT_REMOTE_COMMIT")
            elif case == "wrong-pin":
                grants["GODOT_KOTLIN_VCS_LINKED_GIT_REMOTE_COMMIT"] = original
            elif case == "wrong-branch":
                grants["GODOT_KOTLIN_VCS_SUBMODULE_GIT_REMOTE_BRANCH"] = "unadvertised"
            before = snapshot()
            assert all(pinned not in objects for pinned, objects in zip(targets, before[2][1:], strict=True)), case
            checked = run(engine, project, "--editor", write=True, launch_options=grants, timeout=65)
            flag = str(ready).lower()
            marker = f"VCS_SUBMODULE_PREFLIGHT_MENU case={case} ready={flag} cancelled=false result=true cleanup=true"
            assert marker in checked["output"] and "ERROR:" not in checked["output"], case
            assert snapshot() == before and not any(temporary.iterdir()), case
            if https_source:
                assert token not in checked["output"], case
                if ready or case == "https-wrong-branch":
                    assert ("authenticated", "GET") in requests, case
                elif case == "https-no-helper":
                    assert requests and all(state == "authentication_required" for state, _ in requests), case
                elif case == "https-redirect":
                    assert requests == [("redirect", "GET")], case
                else:
                    assert not requests, case
        result[case] = {"exit": checked["exit"], "ready": ready, "selected": 2, "distinct_missing_targets": len(set(targets)),
                        "distinct_endpoints": len({url, second_url}), "git_unchanged": True,
                        "https_requests": [list(item) for item in requests] if https_source else None,
                        "isolated_scratch_removed": True}
        print(f"VCS_SUBMODULE_NETWORK_GROUP case={case} ready={flag} preserved=true", flush=True)
    return result


AGGREGATE_EDITOR_FLAGS = (
    "index_and_status_unchanged",
    "no_configured_remote",
    "shell_marker_absent",
    "filter_marker_absent",
    "index_lock_preserved",
    "explicit_local_commit_verified",
    "explicit_same_tree_checkout_verified",
    "file_remote_metadata_roundtrip_verified",
    "public_indexed_buffer_diff_verified",
    "commit_panel_exact_and_edited_rename_verified",
    "commit_panel_metadata_only_files_verified",
    "commit_panel_deleted_binary_empty_text_paths_verified",
    "commit_panel_exact_and_edited_copies_verified",
    "commit_panel_gitlink_add_change_delete_verified",
    "commit_panel_eof_newline_verified",
    "large_indexed_buffer_window_verified",
    "sparse_indexed_buffer_diff_verified",
    "dense_indexed_buffer_replacement_verified",
)

AGGREGATE_TRANSPORT_FIELDS = (
    "file_remote_transport",
    "file_remote_absolute_transport",
    "file_remote_relative_transport",
    "file_remote_encoded_space_transport",
    "file_remote_encoded_reserved_transport",
    "file_remote_encoded_utf8_transport",
    "file_remote_encoded_punctuation_transport",
    "file_remote_encoded_unicode_space_transport",
    "file_remote_encoded_tab_transport",
    "file_remote_encoded_newline_transport",
    "file_remote_encoded_unicode_lines_transport",
    "file_remote_encoded_ascii_controls_transport",
    "file_remote_encoded_c1_controls_transport",
)

AGGREGATE_FIXTURES = {
    "index": {
        "linked_worktree": verify_linked_worktree,
        "staged_gitlinks": verify_staged_gitlinks,
        "unborn_unstage": verify_unborn_unstage,
        "gitlink_unstage": verify_gitlink_unstage,
        "gitlink_stage": verify_gitlink_stage,
    },
    "submodule": {
        "submodule_init": verify_submodule_init,
        "submodule_checkout": verify_submodule_checkout,
        "submodule_update": verify_submodule_update,
        "submodule_restore": verify_submodule_restore,
        "submodule_fetch_update": verify_submodule_fetch_update,
    },
    "nested-submodule": {
        "nested_submodule_update": verify_nested_submodule_update,
        "embedded_submodule_update": verify_embedded_submodule_update,
        "cached_submodule_checkout": verify_cached_submodule_checkout,
    },
    "worktree": {
        "untracked_preview": verify_untracked_preview,
        "untracked_control_name": verify_untracked_control_name,
        "selected_untracked": verify_selected_untracked_file,
        "selected_untracked_directory": verify_selected_untracked_directory,
        "worktree_discard": verify_worktree_discard,
        "rename_budget_history": verify_rename_budget_history,
    },
}

AGGREGATE_GROUP_FIELDS = {
    "editor": (*AGGREGATE_EDITOR_FLAGS, "runs"),
    "file-transport": AGGREGATE_TRANSPORT_FIELDS,
    **{name: tuple(fixtures) for name, fixtures in AGGREGATE_FIXTURES.items()},
}
AGGREGATE_PROVENANCE_FIELDS = ("engine", "godot_sha256", "library_sha256", "local_git")


def verify_aggregate_editor(engine, scratch, extension):
    # The refusal fixture inherits a parent repo that the adapter must never use.
    good = scratch / f'project with "quotes" $(touch {SHELL_MARKER})'
    bad = scratch / "without-project-git"
    filtered = scratch / "with-git-filter"
    linked = scratch / "with-linked-git"
    writable = scratch / "with-write-grant"
    locked = scratch / "with-index-lock"
    bare = scratch / "disposable-bare.git"
    git(scratch, "init", "--bare", "-q", str(bare))
    bare_config = (bare / "config").read_bytes()
    prepare(good, extension, True, gitlink_history=True)
    prepare(writable, extension, True)
    prepare(locked, extension, True)
    (writable / "mutation_mode").write_text("write")
    (writable / "remote_uri").write_text(bare.resolve().as_uri())
    (locked / "mutation_mode").write_text("lock")
    git(writable, "config", "user.name", "Parity Probe")
    git(writable, "config", "user.email", "parity@example.invalid")
    locked_index = (locked / ".git/index").read_bytes()
    (locked / ".git/index.lock").write_bytes(b"owned-by-another-process")
    prepare(bad, extension, False)
    prepare(linked, extension, False)
    (linked / ".git").symlink_to(good / ".git", target_is_directory=True)
    prepare(filtered, extension, True)
    (filtered / "positive").unlink()
    (filtered / ".gitattributes").write_text("*.txt filter=probe\n")
    git(filtered, "config", "filter.probe.clean", f"touch {FILTER_MARKER}; cat")
    # The same length as the indexed value forces Git's content check to run a configured clean filter.
    (filtered / "shared.txt").write_text("edited")
    index_before = (good / ".git/index").read_bytes()
    git_status = ("status", "--porcelain=v1", "--untracked-files=no", "--no-renames")
    status_before = git(good, *git_status)
    editor = run(engine, good, "--editor")
    assert not (good / "modules").exists() and not (good / ".git/modules").exists()
    refusal = run(engine, bad, "--editor")
    filter_refusal = run(engine, filtered, "--editor")
    linked_refusal = run(engine, linked, "--editor")
    runtime = run(engine, good, "--script", "res://runtime.gd")
    writer = run(engine, writable, "--editor", write=True, remote_root=bare)
    lock_refusal = run(engine, locked, "--editor", write=True)
    assert git(writable, "log", "-1", "--format=%B").strip() == "Headless editor commit\n\nExplicit local write"
    assert git(writable, "show", "HEAD:shared.txt") == "unstaged too"
    assert git(writable, "show", 'HEAD:含引号 "quoted".txt') == "unstaged"
    assert git(writable, "diff", "--cached", "--name-only") == ""
    assert git(writable, "ls-files", "--", "new.txt") == "" and (writable / "new.txt").exists()
    assert git(writable, "remote") == ""
    assert git(writable, "branch", "--show-current").strip() == "parity-next"
    assert git(writable, "rev-parse", "parity-main") == git(writable, "rev-parse", "parity-next")
    assert (bare / "config").read_bytes() == bare_config and git(bare, "for-each-ref", "--format=%(refname)") == ""
    assert (locked / ".git/index").read_bytes() == locked_index
    assert (locked / ".git/index.lock").read_bytes() == b"owned-by-another-process"
    assert (good / ".git/index").read_bytes() == index_before, "editor changed the Git index"
    assert git(good, *git_status) == status_before and git(good, "remote") == "", "repository changed"
    assert not list(scratch.rglob(SHELL_MARKER)), "shell substitution occurred"
    assert not list(scratch.rglob(FILTER_MARKER)), "Git filter executed"
    positive_buffer = "VCS_BUFFER_DIFF positive=true identical_dispatch=true rows=true clean=true refused=true disk_unchanged=true ok=true"
    large_buffer = ("VCS_LARGE_BUFFER_DIFF local_edit=true eof=true sparse=true adjacent=true dense=true refused=true row_limit=true "
                    "disk_unchanged=true identical_dispatch=true ok=true")
    negative_buffer = positive_buffer.replace("positive=true", "positive=false")
    refusal_markers = ("VCS_EDITOR positive=false", negative_buffer, "KotlinGitStatus refused initialization",
                       "Could not initialize KotlinGitStatus", "KotlinGitStatus factory: allocated=2 freed=2 live=0")
    expected = (
        (editor, ("VCS_EDITOR positive=true", positive_buffer, large_buffer, "KotlinGitStatus initialized",
                  "KotlinGitStatus refused stage:",
                  "KotlinGitStatus shut down", "KotlinGitStatus factory: allocated=2 freed=2 live=0")),
        (refusal, refusal_markers),
        (filter_refusal, refusal_markers),
        (linked_refusal, refusal_markers),
        (runtime, ("VCS_RUNTIME extension=true adapter=false ok=true",)),
        (writer, (positive_buffer, "history=true diff=true mode=write reload=true", "local_actions=true",
                  "KotlinGitStatus restored active instance", "KotlinGitStatus refused add remote metadata:",
                  "KotlinGitStatus shut down", "KotlinGitStatus factory: allocated=1 freed=1 live=0")),
        (lock_refusal, (positive_buffer, "history=true diff=true mode=lock", "KotlinGitStatus refused stage:",
                        "KotlinGitStatus factory: allocated=2 freed=2 live=0")),
    )
    for result, markers in expected:
        for marker in markers:
            if marker not in result["output"]:
                raise RuntimeError(f"Missing engine marker: {marker}")
        errors = [line for line in result["output"].splitlines() if "ERROR:" in line]
        if result in (refusal, filter_refusal, linked_refusal):
            # The pinned headless editor logs a secondary missing-image error when reporting startup refusal.
            allowed = {'ERROR: Could not initialize KotlinGitStatus', 'ERROR: Condition "p_image.is_null()" is true.'}
            errors = [line for line in errors if line not in allowed]
        if errors:
            raise RuntimeError(f"Unexpected engine errors: {errors}")
    return {
        **dict.fromkeys(AGGREGATE_EDITOR_FLAGS, True),
        "runs": {
            name: {"exit": result["exit"], "witness": [
                line for line in result["output"].splitlines() if line.startswith(("VCS_", "[godot-kotlin] KotlinGitStatus", "ERROR:"))
            ]}
            for name, result in (("editor", editor), ("missing_repo", refusal),
                                 ("configured_filter", filter_refusal), ("linked_git", linked_refusal),
                                 ("runtime", runtime), ("writable", writer), ("index_lock", lock_refusal))
        },
    }


def verify_aggregate_transport(engine, scratch, extension):
    transport = verify_transport(engine, scratch, extension)
    absolute_scratch = scratch / "literal-absolute-remote"
    absolute_scratch.mkdir()
    absolute_transport = verify_transport(engine, absolute_scratch, extension,
                                          bare_name="transport %20 #? 远🙂.git", path_style="absolute")
    relative_scratch = scratch / "literal-relative-remote"
    relative_scratch.mkdir()
    relative_transport = verify_transport(engine, relative_scratch, extension,
                                          bare_name="transport %20 #? 远🙂.git", path_style="relative")
    encoded_scratch = scratch / "encoded-file-remote"
    (encoded_scratch / "home").mkdir(parents=True)
    encoded_transport = verify_transport(engine, encoded_scratch, extension,
                                         bare_name="transport with spaces.git")
    reserved_scratch = scratch / "reserved-file-remote"
    (reserved_scratch / "home").mkdir(parents=True)
    reserved_transport = verify_transport(engine, reserved_scratch, extension,
                                          bare_name="transport #? %20.git")
    unicode_scratch = scratch / "unicode-file-remote"
    (unicode_scratch / "home").mkdir(parents=True)
    unicode_transport = verify_transport(engine, unicode_scratch, extension,
                                         bare_name="远端 🙂.git")
    punctuation_scratch = scratch / "punctuation-file-remote"
    (punctuation_scratch / "home").mkdir(parents=True)
    punctuation_transport = verify_transport(engine, punctuation_scratch, extension,
                                             bare_name=f'transport "[$(touch {FILE_SHELL_MARKER})]".git')
    unicode_space_scratch = scratch / "unicode-space-file-remote"
    (unicode_space_scratch / "home").mkdir(parents=True)
    unicode_space_transport = verify_transport(engine, unicode_space_scratch, extension,
                                               bare_name="transport\u00a0\u2003gap.git")
    tab_scratch = scratch / "tab-file-remote"
    (tab_scratch / "home").mkdir(parents=True)
    tab_transport = verify_transport(engine, tab_scratch, extension, bare_name="transport\tgap.git")
    newline_scratch = scratch / "newline-file-remote"
    (newline_scratch / "home").mkdir(parents=True)
    newline_transport = verify_transport(engine, newline_scratch, extension,
                                         bare_name="transport\nline.git")
    unicode_lines_scratch = scratch / "unicode-line-file-remote"
    (unicode_lines_scratch / "home").mkdir(parents=True)
    unicode_lines_transport = verify_transport(engine, unicode_lines_scratch, extension,
                                              bare_name="transport\u2028line\u2029paragraph.git")
    control_scratch = scratch / "ascii-control-file-remote"
    (control_scratch / "home").mkdir(parents=True)
    control_transport = verify_transport(engine, control_scratch, extension,
                                         bare_name=ASCII_CONTROL_REMOTE_NAME)
    c1_scratch = scratch / "c1-control-file-remote"
    (c1_scratch / "home").mkdir(parents=True)
    c1_transport = verify_transport(engine, c1_scratch, extension,
                                    bare_name=C1_CONTROL_REMOTE_NAME)
    assert not list(scratch.rglob(FILE_SHELL_MARKER)), "file URL triggered shell substitution"
    return {
        "file_remote_transport": transport,
        "file_remote_absolute_transport": absolute_transport,
        "file_remote_relative_transport": relative_transport,
        "file_remote_encoded_space_transport": encoded_transport,
        "file_remote_encoded_reserved_transport": reserved_transport,
        "file_remote_encoded_utf8_transport": unicode_transport,
        "file_remote_encoded_punctuation_transport": punctuation_transport,
        "file_remote_encoded_unicode_space_transport": unicode_space_transport,
        "file_remote_encoded_tab_transport": tab_transport,
        "file_remote_encoded_newline_transport": newline_transport,
        "file_remote_encoded_unicode_lines_transport": unicode_lines_transport,
        "file_remote_encoded_ascii_controls_transport": control_transport,
        "file_remote_encoded_c1_controls_transport": c1_transport,
    }


def merge_aggregate_evidence(reports):
    """Require every planned group exactly once and the same locked inputs in all groups."""
    if reports.keys() != AGGREGATE_GROUP_FIELDS.keys():
        raise RuntimeError("editor VCS aggregate group coverage differs from the plan")
    if any(not isinstance(report, dict) for report in reports.values()):
        raise RuntimeError("editor VCS aggregate reports must be JSON objects")
    first = reports[next(iter(AGGREGATE_GROUP_FIELDS))]
    shared = {key: first.get(key) for key in AGGREGATE_PROVENANCE_FIELDS}
    if any(not isinstance(value, str) or not value for value in shared.values()) or shared["engine"] != EXPECTED_VERSION:
        raise RuntimeError("editor VCS aggregate provenance is missing or invalid")
    evidence = dict(shared)
    for group, fields in AGGREGATE_GROUP_FIELDS.items():
        report = reports[group]
        if report.keys() != {*AGGREGATE_PROVENANCE_FIELDS, *fields}:
            raise RuntimeError(f"editor VCS group {group} evidence fields differ from the plan")
        if any(report[key] != value for key, value in shared.items()):
            raise RuntimeError(f"editor VCS group {group} used different engine or extension inputs")
        if not evidence.keys().isdisjoint(fields):
            raise RuntimeError(f"editor VCS group {group} evidence overlaps earlier groups")
        evidence.update((field, report[field]) for field in fields)
    return evidence


def verify_aggregate(engine, scratch, extension, selected_group=None):
    # The editor refusal fixture inherits this parent and must never use it.
    git(scratch, "init", "-q", "-b", "parent-must-not-be-used")
    provenance = {
        "engine": EXPECTED_VERSION,
        "godot_sha256": hashlib.file_digest(engine.open("rb"), "sha256").hexdigest(),
        "library_sha256": hashlib.file_digest(
            (extension / "bin/debug/libgodot_kotlin_binding.dylib").open("rb"), "sha256").hexdigest(),
        "local_git": subprocess.check_output(["/usr/bin/git", "--version"], text=True).strip(),
    }
    reports = {}
    for group in (selected_group,) if selected_group else AGGREGATE_GROUP_FIELDS:
        if group == "editor":
            result = verify_aggregate_editor(engine, scratch, extension)
        elif group == "file-transport":
            result = verify_aggregate_transport(engine, scratch, extension)
        else:
            result = {key: verify(engine, scratch, extension) for key, verify in AGGREGATE_FIXTURES[group].items()}
        fields = AGGREGATE_GROUP_FIELDS[group]
        if result.keys() != set(fields):
            raise RuntimeError(f"editor VCS group {group} returned incomplete evidence")
        reports[group] = {**provenance, **result}
        if selected_group:
            print(f"VCS_AGGREGATE_GROUP group={group} fields={len(fields)} failures=0", flush=True)
    return reports[selected_group] if selected_group else merge_aggregate_evidence(reports)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--godot-app", type=Path, default=ROOT / "tools/Godot.app")
    parser.add_argument("--extension-dir", type=Path, default=ROOT / "test-project/addons/godot-kotlin")
    parser.add_argument("--evidence", type=Path)
    parser.add_argument("--aggregate-group", choices=tuple(AGGREGATE_GROUP_FIELDS))
    parser.add_argument("--submodule-restore-only", action="store_true")
    parser.add_argument("--submodule-attached-update-only", action="store_true")
    parser.add_argument("--submodule-group-preflight-only", action="store_true")
    parser.add_argument("--submodule-group-preflight-menu-only", action="store_true")
    parser.add_argument("--submodule-authorized-preflight-only", action="store_true")
    parser.add_argument("--submodule-authorized-preflight-menu-only", action="store_true")
    parser.add_argument("--submodule-network-group-only", action="store_true")
    parser.add_argument("--submodule-network-multiple-targets-only", action="store_true")
    parser.add_argument("--submodule-network-multiple-sources-only", action="store_true")
    parser.add_argument("--submodule-network-https-only", action="store_true")
    parser.add_argument("--submodule-local-plan-only", action="store_true")
    parser.add_argument("--submodule-plan-progress-only", action="store_true")
    parser.add_argument("--submodule-plan-persistence-only", action="store_true")
    parser.add_argument("--submodule-plan-apply-only", action="store_true")
    parser.add_argument("--submodule-plan-resume-only", action="store_true")
    parser.add_argument("--submodule-step-receipt-only", action="store_true")
    parser.add_argument("--submodule-step-retry-only", action="store_true")
    parser.add_argument("--submodule-step-rollback-only", action="store_true")
    parser.add_argument("--submodule-step-partial-only", action="store_true")
    parser.add_argument("--submodule-step-rewind-only", action="store_true")
    parser.add_argument("--submodule-step-restore-index-only", action="store_true")
    parser.add_argument("--submodule-step-finish-index-only", action="store_true")
    parser.add_argument("--submodule-step-finish-index-paths-only", action="store_true")
    parser.add_argument("--submodule-step-finish-index-before-head-only", action="store_true")
    parser.add_argument("--submodule-step-finish-whole", choices=("complete", "interrupted", "relock", "tampered", "late-file", "foreign"))
    parser.add_argument("--submodule-step-restore-whole", choices=("complete", "stage-only", "interrupted", "late-file", "late-archive", "no-archive", "foreign-head"))
    parser.add_argument("--submodule-step-restore-index-paths-only", action="store_true")
    parser.add_argument("--submodule-step-restore-index-before-rewind-only", action="store_true")
    parser.add_argument("--submodule-step-recover-missing-target-only", action="store_true")
    parser.add_argument("--submodule-step-recover-missing-nested-target-only", action="store_true")
    parser.add_argument("--submodule-step-recover-missing-target-directory-only", action="store_true")
    parser.add_argument("--submodule-step-recover-missing-original-file-only", action="store_true")
    parser.add_argument("--submodule-step-recover-missing-original-directory-only", action="store_true")
    parser.add_argument("--submodule-step-complete-target-mixed-file-only", action="store_true")
    parser.add_argument("--submodule-step-complete-two-mixed-files-only", action="store_true")
    parser.add_argument("--submodule-step-complete-bounded-mixed-files-only", action="store_true")
    parser.add_argument("--bounded-mixed-files-case",
                        choices=("forward", "wide-forward", "reverse", "limit", "edited",
                                 "grouped-forward", "grouped-missing-reverse", "grouped-retirement-forward",
                                 "grouped-retirement-missing-reverse", "grouped-retirement-parent-replaced",
                                 "grouped-retirement-edited", "grouped-retirement-no-witness",
                                 "grouped-three-forward", "grouped-three-missing-reverse",
                                 "grouped-three-no-witness", "grouped-three-limit", "grouped-three-parent-replaced",
                                 "grouped-four-forward", "grouped-four-missing-reverse",
                                 "grouped-four-no-witness", "grouped-four-limit", "grouped-four-parent-limit",
                                 "grouped-four-parent-replaced"))
    parser.add_argument("--submodule-step-complete-mixed-path-set-only", action="store_true")
    parser.add_argument("--submodule-step-recover-missing-and-mixed-only", action="store_true")
    parser.add_argument("--submodule-step-recover-directory-and-mixed-only", action="store_true")
    parser.add_argument("--submodule-step-recover-directory-with-mixed-staging-only", action="store_true")
    parser.add_argument("--submodule-step-recover-scattered-missing-only", action="store_true")
    parser.add_argument("--submodule-step-recover-paired-missing-and-mixed-only", action="store_true")
    parser.add_argument("--submodule-step-recover-bounded-missing-only", action="store_true")
    parser.add_argument("--bounded-missing-case", choices=("max-files", "wide-reverse", "too-many", "missing-parent"))
    parser.add_argument("--wide-missing-directory-case", choices=("roots-and-loose", "limit-roots-and-loose", "late-other-root"))
    parser.add_argument("--grouped-missing-directory-case", choices=(
        "complete", "late", "three-target", "three-original", "three-late", "three-limit", "three-no-witness",
        "four-target", "four-original", "four-late", "four-limit", "four-parent-limit", "four-no-witness"))
    parser.add_argument("--grouped-missing-file-case", choices=("complete", "late", *GROUPED_SINGLE_PARENT_COUNTS))
    parser.add_argument("--grouped-missing-mixed-case",
                        choices=("complete", "late", "path-set", "completed-structure", "pending-structure",
                                 "absent-structure", "multiple-absent-structure", "absent-ancestor", "partial-structure",
                                 "absent-and-partial-structure", "combined-cap-structure", "only-structure",
                                 "partial-structures", "small-partial-ordinary", "small-partial-ordinary-retired",
                                 "small-ancestor-partial",
                                 "small-ancestor-partial-finished"))
    parser.add_argument("--submodule-step-recover-missing-with-mixed-staging-only", action="store_true")
    parser.add_argument("--submodule-step-complete-original-mixed-file-only", action="store_true")
    parser.add_argument("--submodule-step-export-retained-exchange-only", action="store_true")
    parser.add_argument("--submodule-step-export-retained-history-only", action="store_true")
    parser.add_argument("--submodule-step-export-retained-exact-only", action="store_true")
    parser.add_argument("--submodule-step-repair-target-index-only", action="store_true")
    parser.add_argument("--submodule-step-repair-original-index-only", action="store_true")
    parser.add_argument("--submodule-step-recover-shared-index", choices=("original", "target", "refusals", "stats", "foreign", "menu-primary", "menu-occupied",
                                                                        "backup-original", "backup-mixed", "backup-bad-hash", "backup-foreign",
                                                                        "backup-symlink", "backup-late", "backup-wrong-shard"))
    parser.add_argument("--submodule-step-repair-split-index", action="store_true")
    parser.add_argument("--submodule-step-preserve-split-index",
                        choices=("complete", "late-shard", "late-file", "locked"))
    parser.add_argument("--submodule-mixed-files-export-only", action="store_true")
    parser.add_argument("--submodule-mixed-files-export-paths-only", action="store_true")
    parser.add_argument("--submodule-mixed-files-export-structural-only", action="store_true")
    parser.add_argument("--submodule-structural-completion-only", action="store_true")
    parser.add_argument("--submodule-structural-custody", choices=("forward", "reverse", "no-archive", "moved", "proof", "late-user", "late-proof"))
    parser.add_argument("--submodule-structural-split-only", action="store_true")
    parser.add_argument("--submodule-absent-structural-only", action="store_true")
    parser.add_argument("--submodule-partial-structural-only", action="store_true")
    parser.add_argument("--submodule-interior-structural-only", action="store_true")
    parser.add_argument("--submodule-large-interior-only", choices=("max", "overflow", "scattered"))
    parser.add_argument("--submodule-structural-neighbor-only",
                        choices=("files", "directories", "refusals", "prerequisites", "opposite", "opposite-refusals",
                                 "multi-opposite", "multi-opposite-refusals", "multi-missing", "multi-missing-refusals",
                                 "trusted-leaf", "trusted-leaf-refusals", "trusted-leaf-batch", "trusted-leaf-batch-refusals", "parent-chain", "parent-chain-refusals",
                                 "parent-chain-review", "parent-chain-ordinary", "parent-chain-ordinary-refusals", "parent-chain-ordinary-one-sided",
                                 "partial-opposite", "partial-opposite-refusals",
                                 "ordinary-dir", "ordinary-dir-refusals", "ordinary-dir-one-sided",
                                 "file-ordinary-dir", "file-ordinary-dir-refusals", "partial-pair", "partial-pair-refusals",
                                 "partial-whole-pair", "partial-whole-pair-refusals", "partial-whole-directory",
                                 "partial-whole-directory-refusals", "partial-mixed-ordinary",
                                 "partial-mixed-ordinary-refusals"))
    parser.add_argument("--submodule-ordinary-mixed-staging-only", action="store_true")
    parser.add_argument("--submodule-structural-retained-export-only", action="store_true")
    parser.add_argument("--submodule-staged-files-export-only", action="store_true")
    parser.add_argument("--submodule-staged-files-export-split", choices=("complete", "refusals"))
    parser.add_argument("--submodule-group-receipt-only", action="store_true")
    parser.add_argument("--submodule-group-rollback-only", action="store_true")
    parser.add_argument("--submodule-group-rollback-batch", choices=("complete", "cancel", "late", "mid", "interrupted", "foreign-log"))
    parser.add_argument("--submodule-group-apply-batch", choices=("complete", "cancel", "late", "late-tip", "mid", "interrupted", "pending", "capacity", "foreign-log"))
    args = parser.parse_args()
    if args.aggregate_group and any(value for name, value in vars(args).items()
                                    if name not in ("aggregate_group", "godot_app", "extension_dir", "evidence")):
        parser.error("--aggregate-group cannot be combined with a focused probe mode")
    if args.submodule_structural_custody and not args.submodule_structural_completion_only:
        parser.error("--submodule-structural-custody requires --submodule-structural-completion-only")
    if args.bounded_mixed_files_case and not args.submodule_step_complete_bounded_mixed_files_only:
        parser.error("--bounded-mixed-files-case requires --submodule-step-complete-bounded-mixed-files-only")
    if args.bounded_missing_case and not args.submodule_step_recover_bounded_missing_only:
        parser.error("--bounded-missing-case requires --submodule-step-recover-bounded-missing-only")
    if args.wide_missing_directory_case and not (
            args.submodule_step_recover_missing_target_directory_only or args.submodule_step_recover_missing_original_directory_only):
        parser.error("--wide-missing-directory-case requires a missing-directory action")
    if args.submodule_staged_files_export_split and not args.submodule_staged_files_export_only:
        parser.error("--submodule-staged-files-export-split requires --submodule-staged-files-export-only")
    if args.submodule_step_repair_split_index and (
            args.submodule_step_repair_original_index_only == args.submodule_step_repair_target_index_only):
        parser.error("--submodule-step-repair-split-index requires one index repair direction")
    if args.submodule_step_preserve_split_index:
        continuation = args.submodule_step_finish_index_before_head_only or args.submodule_step_restore_index_before_rewind_only
        modes = (args.submodule_step_restore_index_only, args.submodule_step_finish_index_only,
                 args.submodule_step_finish_index_before_head_only, args.submodule_step_restore_index_before_rewind_only)
        if sum(modes) != 1 or (continuation and args.submodule_step_preserve_split_index != "complete"):
            parser.error("--submodule-step-preserve-split-index requires one supported index completion mode")
    with tempfile.TemporaryDirectory(prefix="godot-vcs-") as temp:
        scratch = Path(temp)
        (scratch / "home").mkdir()
        app = scratch / "Godot.app"
        shutil.copytree(args.godot_app, app, symlinks=True)
        (scratch / "_sc_").touch()
        engine = app / "Contents/MacOS/Godot"
        if (args.submodule_network_group_only or args.submodule_network_multiple_targets_only or
                args.submodule_network_multiple_sources_only or args.submodule_network_https_only):
            results = verify_submodule_network_group(engine, scratch, args.extension_dir,
                                                    multiple_targets=args.submodule_network_multiple_targets_only,
                                                    multiple_sources=args.submodule_network_multiple_sources_only,
                                                    https_source=args.submodule_network_https_only)
            if args.evidence:
                args.evidence.write_text(json.dumps({"network_group": results}, indent=2) + "\n")
            print(f"VCS_SUBMODULE_NETWORK_GROUP_RESULT cases={len(results)} failures=0")
            return 0
        authorized = args.submodule_authorized_preflight_only or args.submodule_authorized_preflight_menu_only
        menu = args.submodule_group_preflight_menu_only or args.submodule_authorized_preflight_menu_only
        if (args.submodule_group_preflight_only or menu or authorized or args.submodule_local_plan_only or
                args.submodule_plan_progress_only or args.submodule_plan_persistence_only or
                args.submodule_plan_apply_only or args.submodule_plan_resume_only or
                args.submodule_step_receipt_only or args.submodule_step_retry_only or args.submodule_step_rollback_only or
                args.submodule_step_partial_only or args.submodule_step_rewind_only or args.submodule_step_restore_index_only or args.submodule_step_finish_index_only or
                args.submodule_step_finish_index_paths_only or args.submodule_step_restore_index_paths_only or
                args.submodule_step_finish_index_before_head_only or args.submodule_step_finish_whole or args.submodule_step_restore_whole or
                args.submodule_step_restore_index_before_rewind_only or
                args.submodule_step_recover_missing_target_only or args.submodule_step_recover_missing_nested_target_only or
                args.submodule_step_recover_missing_target_directory_only or args.submodule_step_recover_missing_original_file_only or
                args.submodule_step_recover_missing_original_directory_only or args.submodule_step_complete_target_mixed_file_only or args.submodule_step_complete_two_mixed_files_only or args.submodule_step_complete_bounded_mixed_files_only or args.submodule_step_complete_mixed_path_set_only or args.submodule_step_recover_missing_and_mixed_only or args.submodule_step_recover_directory_with_mixed_staging_only or args.submodule_step_recover_directory_and_mixed_only or args.submodule_step_recover_scattered_missing_only or
                args.submodule_step_recover_paired_missing_and_mixed_only or args.submodule_step_recover_bounded_missing_only or
                args.submodule_step_complete_original_mixed_file_only or args.submodule_step_export_retained_exchange_only or args.submodule_step_export_retained_history_only or args.submodule_step_export_retained_exact_only or
                args.submodule_step_repair_target_index_only or args.submodule_step_repair_original_index_only or
                args.submodule_step_recover_shared_index or
                args.submodule_mixed_files_export_only or args.submodule_mixed_files_export_paths_only or
                args.submodule_mixed_files_export_structural_only or args.submodule_structural_completion_only or args.submodule_structural_split_only or
                args.submodule_absent_structural_only or args.submodule_partial_structural_only or args.submodule_interior_structural_only or args.submodule_large_interior_only or
                args.submodule_structural_neighbor_only or args.submodule_ordinary_mixed_staging_only or args.submodule_step_recover_missing_with_mixed_staging_only or
                args.submodule_structural_retained_export_only or
                args.submodule_staged_files_export_only or args.grouped_missing_directory_case or args.grouped_missing_file_case or
                args.grouped_missing_mixed_case or
                args.submodule_group_receipt_only or args.submodule_group_apply_batch or
                args.submodule_group_rollback_only or args.submodule_group_rollback_batch):
            partial_cases = ("forward-leaf", "reverse-leaf", "forward-leaf-late", "forward-leaf-parent-replaced",
                             "forward-leaf-edited", "forward-leaf-missing-parent")
            interior_cases = ("forward-interior", "reverse-interior", "forward-interior-late", "forward-interior-edited")
            large_interior_cases = ("forward-interior-large", "reverse-interior-large", "forward-interior-large-late",
                                    "forward-interior-large-edited")
            overflow_interior_cases = ("forward-interior-oversized", "reverse-interior-oversized")
            scattered_interior_cases = ("forward-interior-scattered", "reverse-interior-scattered")
            neighbor_cases = {
                "files": ("forward-neighbor-file", "reverse-neighbor-file"),
                "directories": ("forward-neighbor-directory", "reverse-neighbor-directory"),
                "prerequisites": ("forward-prerequisite-file", "reverse-prerequisite-file",
                                  "forward-prerequisite-leaf", "reverse-prerequisite-leaf",
                                  "forward-prerequisite-directory", "reverse-prerequisite-directory"),
                "refusals": ("forward-neighbor-file-late", "forward-neighbor-file-structural-edited",
                             "forward-neighbor-file-structural-absent"),
                "opposite": ("forward-opposite-file", "reverse-opposite-file",
                             "forward-opposite-directory", "reverse-opposite-directory"),
                "opposite-refusals": ("forward-opposite-file-edited", "forward-opposite-directory-foreign",
                                      "forward-opposite-directory-scattered", "forward-opposite-file-late"),
                "multi-opposite": ("forward-multi-opposite-file", "reverse-multi-opposite-file",
                                   "forward-multi-opposite-directory", "reverse-multi-opposite-directory"),
                "multi-opposite-refusals": ("forward-multi-opposite-file-edited", "forward-multi-opposite-directory-foreign",
                                            "forward-multi-opposite-directory-scattered",
                                            "forward-multi-opposite-file-late", "reverse-multi-opposite-file-late"),
                "multi-missing": ("forward-multi-missing-opposite-file", "reverse-multi-missing-opposite-file",
                                  "forward-multi-missing-opposite-directory", "reverse-multi-missing-opposite-directory",
                                  "forward-multi-missing-single-opposite-file",
                                  "forward-multi-missing-same-opposite-file", "reverse-multi-missing-same-opposite-file",
                                  "forward-multi-missing-same-opposite-directory", "reverse-multi-missing-same-opposite-directory"),
                "multi-missing-refusals": ("forward-multi-missing-opposite-file-edited",
                                           "forward-multi-missing-opposite-directory-foreign",
                                           "forward-multi-missing-opposite-directory-scattered",
                                           "forward-multi-missing-opposite-file-late",
                                           "reverse-multi-missing-opposite-file-late"),
                "trusted-leaf": ("forward-trusted-ordinary-opposite-file", "reverse-trusted-ordinary-opposite-file",
                                 "forward-trusted-ordinary-opposite-directory", "reverse-trusted-ordinary-opposite-directory",
                                 "forward-multi-missing-trusted-ordinary-opposite-file"),
                "trusted-leaf-refusals": ("forward-trusted-ordinary-opposite-file-unbound", "forward-trusted-ordinary-opposite-file-unknown",
                                          "forward-trusted-ordinary-opposite-directory-scattered",
                                          "forward-trusted-ordinary-opposite-file-late", "reverse-trusted-ordinary-opposite-file-late",
                                          "forward-trusted-ordinary-opposite-file-parent-replaced"),
                "trusted-leaf-batch": ("forward-trusted-ordinary-batch-opposite-directory",
                                       "reverse-trusted-ordinary-batch-opposite-file"),
                "trusted-leaf-batch-refusals": ("forward-trusted-ordinary-batch-opposite-directory-no-second-witness",
                                               "reverse-trusted-ordinary-batch-late-other-parent-opposite-file"),
                "parent-chain": ("forward-parent-chain-opposite-directory-shape", "reverse-parent-chain-opposite-directory-shape",
                                 "forward-parent-chain-opposite-file-shape", "reverse-parent-chain-opposite-file-shape",
                                 "forward-parent-chain-inner-opposite-directory-shape", "reverse-parent-chain-inner-opposite-file-shape"),
                "parent-chain-refusals": ("forward-parent-chain-opposite-directory-shape-foreign",
                                          "forward-parent-chain-opposite-directory-shape-scattered",
                                          "forward-parent-chain-opposite-directory-shape-late",
                                          "reverse-parent-chain-opposite-file-shape-late"),
                "parent-chain-ordinary": ("forward-parent-chain-ordinary-inner-opposite-directory-shape",
                                          "reverse-parent-chain-ordinary-inner-opposite-file-shape"),
                "parent-chain-ordinary-one-sided": ("forward-parent-chain-ordinary-inner-opposite-directory-shape-one-sided",),
                "parent-chain-ordinary-refusals": ("forward-parent-chain-ordinary-inner-opposite-directory-shape-no-witness",
                                                   "forward-parent-chain-ordinary-inner-opposite-directory-shape-late",
                                                   "reverse-parent-chain-ordinary-inner-opposite-file-shape-parent-replaced"),
                "file-ordinary-dir": ("forward-file-ordinary-dir-opposite-file", "reverse-file-ordinary-dir-opposite-file"),
                "file-ordinary-dir-refusals": ("forward-file-ordinary-dir-opposite-file-no-witness",
                                               "reverse-file-ordinary-dir-opposite-file-late"),
                "ordinary-dir": ("forward-ordinary-dir-opposite-directory", "reverse-ordinary-dir-opposite-directory"),
                "ordinary-dir-refusals": ("forward-ordinary-dir-opposite-directory-no-witness",
                                           "reverse-ordinary-dir-opposite-directory-late"),
                "ordinary-dir-one-sided": ("forward-ordinary-dir-opposite-directory-one-sided",),
                "partial-mixed-ordinary": ("forward-partial-pair-opposite-mixed-ordinary-dir-leaf-file",
                                           "reverse-partial-pair-opposite-mixed-ordinary-dir-leaf-file"),
                "partial-mixed-ordinary-refusals": ("forward-partial-pair-opposite-mixed-ordinary-dir-leaf-file-no-witness",
                                                    "reverse-partial-pair-opposite-mixed-ordinary-dir-leaf-file-late"),
                "partial-whole-pair": ("forward-whole-partial-pair-opposite-file", "reverse-whole-partial-pair-opposite-file"),
                "partial-whole-pair-refusals": ("forward-whole-partial-pair-opposite-file-destination-extra",
                                                "reverse-whole-partial-pair-opposite-file-late"),
                "partial-whole-directory": ("forward-partial-pair-opposite-whole-directory",
                                            "reverse-partial-pair-opposite-whole-directory"),
                "partial-whole-directory-refusals": ("forward-partial-pair-opposite-whole-directory-destination-extra",
                                                     "reverse-partial-pair-opposite-whole-directory-late"),
                "partial-pair": ("forward-partial-pair-opposite-leaf-file", "reverse-partial-pair-opposite-leaf-file"),
                "partial-pair-refusals": ("forward-partial-pair-opposite-leaf-file-destination-extra",
                                          "reverse-partial-pair-opposite-leaf-file-late"),
                "partial-opposite": ("forward-partial-opposite-interior-directory", "reverse-partial-opposite-leaf-file"),
                "partial-opposite-refusals": ("forward-partial-opposite-interior-directory-destination-extra",
                                              "forward-partial-opposite-interior-directory-late"),
                "parent-chain-review": ("forward-parent-chain-review-opposite-directory-shape",
                                        "reverse-parent-chain-review-inner-opposite-file-shape",
                                        "reverse-parent-chain-review-opposite-file-shape-late",
                                        "forward-parent-chain-review-inner-opposite-directory-shape-parent-replaced"),
            }
            selected_structural_cases = (partial_cases if args.submodule_partial_structural_only else
                                         interior_cases if args.submodule_interior_structural_only else
                                         large_interior_cases if args.submodule_large_interior_only == "max" else
                                         overflow_interior_cases if args.submodule_large_interior_only == "overflow" else
                                         scattered_interior_cases if args.submodule_large_interior_only == "scattered" else
                                         neighbor_cases.get(args.submodule_structural_neighbor_only, ()))
            cases = tuple("receipt-before-absent-structural-" + kind for kind in selected_structural_cases) or None
            if args.submodule_structural_split_only:
                cases = tuple("receipt-before-structural-completion-mixed-stage-split" + suffix
                              for suffix in ("", "-reverse", "-late", "-corrupt"))
            if args.submodule_staged_files_export_split:
                suffixes = (("original", "target") if args.submodule_staged_files_export_split == "complete"
                            else ("late", "hidden", "foreign"))
                cases = tuple("receipt-before-mixed-export-staged-split-" + suffix for suffix in suffixes)
            if args.submodule_step_repair_split_index:
                cases = tuple("receipt-before-partial-split-" + suffix
                              for suffix in ("complete", "late-shard", "late-primary", "locked", "foreign"))
            if args.submodule_step_preserve_split_index:
                cases = ("receipt-before-partial-split-" + args.submodule_step_preserve_split_index,)
            if args.grouped_missing_directory_case:
                suffixes = {
                    "complete": ("target-direction", "original-direction"),
                    "late": ("original-direction-late-other-root",),
                    "three-target": ("three-target-direction",),
                    "three-original": ("three-original-direction",),
                    "three-late": ("three-target-direction-late-other-root",),
                    "three-limit": ("three-target-direction-limit",),
                    "three-no-witness": ("three-target-direction-no-witness",),
                    "four-target": ("four-target-direction",),
                    "four-original": ("four-original-direction",),
                    "four-late": ("four-target-direction-late-other-root",),
                    "four-limit": ("four-target-direction-limit",),
                    "four-parent-limit": ("four-target-direction-parent-limit",),
                    "four-no-witness": ("four-target-direction-no-witness",),
                }[args.grouped_missing_directory_case]
                cases = tuple("receipt-before-missing-grouped-directory-" + suffix for suffix in suffixes)
            elif args.grouped_missing_file_case:
                mode = args.grouped_missing_file_case
                if mode == "complete":
                    suffixes = ("target-direction", "original-direction")
                elif mode == "late":
                    suffixes = ("original-direction-late",)
                else:
                    suffixes = (mode + "-original-direction" if mode.endswith("-original") else mode,)
                cases = tuple("receipt-before-missing-grouped-file-" + suffix for suffix in suffixes)
            elif args.grouped_missing_mixed_case:
                suffixes = {"complete": ("target-direction", "original-direction"),
                            "late": ("original-direction-late",),
                            "path-set": ("path-set-target-direction", "path-set-original-direction"),
                            "completed-structure": ("completed-structure-target-direction",
                                                    "completed-structure-original-direction"),
                            "pending-structure": ("pending-structure-target-direction",
                                                  "pending-structure-original-direction"),
                            "absent-structure": ("absent-structure-target-direction",
                                                 "absent-structure-original-direction"),
                            "multiple-absent-structure": ("multiple-absent-structure-target-direction",
                                                          "multiple-absent-structure-original-direction"),
                            "absent-ancestor": ("absent-ancestor-target-direction",
                                                "absent-ancestor-original-direction"),
                            "partial-structure": ("partial-structure-target-direction",
                                                  "partial-structure-original-direction"),
                            "absent-and-partial-structure": ("absent-and-partial-structure-target-direction",
                                                             "absent-and-partial-structure-original-direction"),
                            "combined-cap-structure": ("combined-cap-structure-target-direction",
                                                       "combined-cap-structure-original-direction"),
                            "only-structure": ("only-structure-target-direction",
                                               "only-structure-original-direction"),
                            "partial-structures": ("partial-structures-target-direction",
                                                   "partial-structures-original-direction"),
                            "small-partial-ordinary": ("small-partial-ordinary-target-direction",
                                                       "small-partial-ordinary-original-direction"),
                            "small-partial-ordinary-retired": ("small-partial-ordinary-retired-target-direction",
                                                               "small-partial-ordinary-retired-original-direction"),
                            "small-ancestor-partial": ("small-ancestor-partial-target-direction",
                                                        "small-ancestor-partial-original-direction"),
                            "small-ancestor-partial-finished": ("small-ancestor-partial-finished-target-direction",
                                                                 "small-ancestor-partial-finished-original-direction")}
                cases = tuple("receipt-before-missing-grouped-mixed-" + suffix
                              for suffix in suffixes[args.grouped_missing_mixed_case])
            if args.submodule_structural_custody:
                cases = ("receipt-before-structural-completion-custody-" + args.submodule_structural_custody,)
            if args.submodule_group_apply_batch:
                cases = ("receipt-after-group-apply-batch-" + args.submodule_group_apply_batch,)
            if args.submodule_group_rollback_batch:
                cases = ("receipt-after-group-undo-batch-" + args.submodule_group_rollback_batch,)
            if args.submodule_step_recover_shared_index:
                cases = ("receipt-before-missing-shared-index-" + args.submodule_step_recover_shared_index,)
            if args.submodule_step_finish_whole:
                cases = ("receipt-before-finish-whole-" + args.submodule_step_finish_whole,)
            if args.submodule_step_restore_whole:
                cases = ("receipt-before-finish-whole-restore-" + args.submodule_step_restore_whole,)
            if args.bounded_mixed_files_case:
                cases = ("receipt-before-bounded-exchange-" + args.bounded_mixed_files_case,)
            elif args.bounded_missing_case:
                cases = ("receipt-before-bounded-missing-" + args.bounded_missing_case,)
            elif args.wide_missing_directory_case:
                direction = "original-" if args.submodule_step_recover_missing_original_directory_only else ""
                cases = (f"receipt-before-missing-{direction}directory-wide-{args.wide_missing_directory_case}",)
            results = verify_nested_submodule_update(engine, scratch, args.extension_dir, cases=cases, preflight=True,
                                                     preflight_menu=menu, authorized_preflight=authorized,
                                                     local_plan=args.submodule_local_plan_only,
                                                     plan_progress=args.submodule_plan_progress_only,
                                                     plan_persistence=args.submodule_plan_persistence_only,
                                                     plan_apply=args.submodule_plan_apply_only,
                                                     plan_resume=args.submodule_plan_resume_only,
                                                     step_receipt=args.submodule_step_receipt_only,
                                                     step_retry=args.submodule_step_retry_only,
                                                     step_rollback=args.submodule_step_rollback_only,
                                                     step_partial=args.submodule_step_partial_only,
                                                     step_rewind=args.submodule_step_rewind_only,
                                                     step_restage=("finish-whole" if args.submodule_step_finish_whole or args.submodule_step_restore_whole else
                                                                   "recover-shared-index" if args.submodule_step_recover_shared_index else
                                                                   "recover-missing-with-mixed-staging" if args.submodule_step_recover_missing_with_mixed_staging_only else
                                                                   "recover-bounded-missing" if args.submodule_step_recover_bounded_missing_only else
                                                                   "recover-paired-missing-and-mixed" if args.submodule_step_recover_paired_missing_and_mixed_only else
                                                                   "recover-scattered-missing" if args.submodule_step_recover_scattered_missing_only else
                                                                   "recover-directory-with-mixed-staging" if args.submodule_step_recover_directory_with_mixed_staging_only else
                                                                   "recover-directory-and-mixed" if args.submodule_step_recover_directory_and_mixed_only else
                                                                   "recover-missing-and-mixed" if args.submodule_step_recover_missing_and_mixed_only else
                                                                   "complete-mixed-path-set" if args.submodule_step_complete_mixed_path_set_only else
                                                                   "complete-bounded-mixed-files" if args.submodule_step_complete_bounded_mixed_files_only else
                                                                   "complete-two-mixed-files" if args.submodule_step_complete_two_mixed_files_only else
                                                                   "export-exact-receipt" if args.submodule_step_export_retained_exact_only else
                                                                   "export-exchange-history" if args.submodule_step_export_retained_history_only else
                                                                   "export-retained-exchange" if args.submodule_step_export_retained_exchange_only else
                                                                   "complete-original-file" if args.submodule_step_complete_original_mixed_file_only else
                                                                   "complete-target-file" if args.submodule_step_complete_target_mixed_file_only else
                                                                   "recover-original-directory" if args.submodule_step_recover_missing_original_directory_only else
                                                                   "recover-original-file" if args.submodule_step_recover_missing_original_file_only else
                                                                   "recover-grouped-directories" if args.grouped_missing_directory_case else
                                                                   "recover-grouped-files" if args.grouped_missing_file_case else
                                                                   "recover-grouped-mixed" if args.grouped_missing_mixed_case else
                                                                   "recover-directory" if args.submodule_step_recover_missing_target_directory_only else
                                                                   "recover-nested-file" if args.submodule_step_recover_missing_nested_target_only else
                                                                   "recover-file" if args.submodule_step_recover_missing_target_only else
                                                                   "export-retained-structural" if args.submodule_structural_retained_export_only else
                                                                   "complete-mixed-ordinary" if args.submodule_ordinary_mixed_staging_only else
                                                                   "recover-absent-structural" if selected_structural_cases or args.submodule_absent_structural_only else
                                                                   "complete-mixed-structural" if args.submodule_structural_completion_only or args.submodule_structural_split_only else
                                                                   "export-mixed-structural" if args.submodule_mixed_files_export_structural_only else
                                                                   "export-mixed-staged" if args.submodule_staged_files_export_only else
                                                                   "export-mixed-paths" if args.submodule_mixed_files_export_paths_only else
                                                                   "export-mixed" if args.submodule_mixed_files_export_only else
                                                                   "repair-target" if args.submodule_step_repair_target_index_only else
                                                                   "repair-original" if args.submodule_step_repair_original_index_only else
                                                                   "finish-before-head" if args.submodule_step_finish_index_before_head_only else
                                                                   "finish-paths" if args.submodule_step_finish_index_paths_only else
                                                                   "restore-before-rewind" if args.submodule_step_restore_index_before_rewind_only else
                                                                   "restore-paths" if args.submodule_step_restore_index_paths_only else
                                                                   "finish" if args.submodule_step_finish_index_only else args.submodule_step_restore_index_only),
                                                     step_group=args.submodule_group_receipt_only or bool(args.submodule_group_apply_batch),
                                                     step_group_rollback=args.submodule_group_rollback_only or bool(args.submodule_group_rollback_batch))
            if args.evidence:
                args.evidence.write_text(json.dumps({"group_preflight": results}, indent=2) + "\n")
            print(f"VCS_SUBMODULE_GROUP_RESULT cases={len(results)} failures=0")
            return 0
        if args.submodule_attached_update_only:
            managed = verify_submodule_update(engine, scratch, args.extension_dir,
                                              cases=(*ATTACHED_UPDATE_CASES, "forward", "attached"))
            embedded = verify_embedded_submodule_update(engine, scratch, args.extension_dir,
                                                         cases=("detach-forward", "detach-dirty",
                                                                "detach-competing-admin", "local-forward", "attached"))
            if args.evidence:
                args.evidence.write_text(json.dumps({"managed": managed, "embedded": embedded}, indent=2) + "\n")
            print(f"VCS_SUBMODULE_ATTACHED_UPDATE managed={len(managed)} embedded={len(embedded)} failures=0")
            return 0
        if args.submodule_restore_only:
            results = verify_submodule_restore(engine, scratch.resolve(), args.extension_dir)
            if args.evidence:
                args.evidence.write_text(json.dumps({"submodule_restore": results}, indent=2) + "\n")
            return 0
        evidence = verify_aggregate(engine, scratch, args.extension_dir, args.aggregate_group)
    if args.evidence:
        args.evidence.write_text(json.dumps(evidence, ensure_ascii=False, indent=2) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
