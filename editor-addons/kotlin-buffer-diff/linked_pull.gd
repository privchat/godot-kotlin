@tool
extends RefCounted

const TOOL_ENV := "GODOT_KOTLIN_LINKED_PULL_TOOL"
const PYTHON_ENV := "GODOT_KOTLIN_LINKED_PULL_PYTHON"
const EDITABLE_EXTENSIONS := ["txt", "md", "kt", "gd", "cs", "json"]
const DEEP_REPLACEMENT_SCHEMA := "godot-kotlin-linked-pull-9"
const DEEP_FILE_CHANGES_SCHEMA := "godot-kotlin-linked-pull-10"
const EXPANDED_FILE_SET_SCHEMA := "godot-kotlin-linked-pull-11"
const LARGER_FILE_SET_SCHEMA := "godot-kotlin-linked-pull-12"
const EXPANDED_FILE_LIMIT := 128
const LARGER_FILE_LIMIT := 256
const LARGER_PARENT_LIMIT := 64
const MAX_TOOL_REPORT_LENGTH := 524288
const MAX_JSON_PREVIEW_BYTES := 16384
const MAX_EDITOR_TEXT_BYTES := 1048576

enum FileSet { AUTOMATIC, EXPANDED, LARGER }
const EXPANDED_PARENT_LIMIT := 32
const RUN_TOOL := """
import json
import os
from pathlib import Path
import runpy
import sys

try:
    project = Path(sys.argv[2]).resolve(strict=True)
    tool = Path(sys.argv[1]).resolve(strict=True)
    recovery = tool.with_name("linked_pull_recovery.py").resolve(strict=True)
    mode = sys.argv[3]
    paths = (tool, recovery)
    if mode in {"retire", "rollback", "finalize", "submodule-receipt"}:
        filename = "submodule_step_receipt.py" if mode == "submodule-receipt" else "linked_pull_" + mode + ".py"
        target = tool.with_name(filename).resolve(strict=True)
        paths += (target,)
        if target.name != filename or target.parent != tool.parent:
            raise ValueError("invalid recovery tool location")
    else:
        target = {"apply": tool, "recover": recovery}[mode]
    allowed = (tool.name == "linked_pull_apply.py" and recovery.name == "linked_pull_recovery.py" and
               recovery.parent == tool.parent and
               all(path.is_file() and not any(parent.samefile(project) for parent in path.parents)
                   for path in paths))
except (OSError, ValueError, KeyError):
    allowed = False
if not allowed:
    print(json.dumps({"reason": "Configure the trusted linked Pull tool and its Python interpreter outside the checkout."}))
    raise SystemExit(1)
sys.path.append(str(tool.parent))
sys.argv = [str(target), str(project), *sys.argv[4:]]
if mode == "apply" and "--preview" in sys.argv:
    os.environ["GODOT_KOTLIN_LINKED_PULL_EDITOR_PREVIEW"] = "1"
runpy.run_path(str(target), run_name="__main__")
"""


static func inspect(snapshot: PackedStringArray, file_set: FileSet) -> Dictionary:
	var tools := _tools()
	if tools.is_empty():
		return {"reason": "Configure the trusted linked Pull tool and its Python interpreter outside the checkout."}
	var result := _run(tools, snapshot, file_set, "--preview")
	var changes: Variant = result.get("changes")
	var max_files := 64
	if file_set == FileSet.LARGER:
		max_files = LARGER_FILE_LIMIT
	elif file_set == FileSet.EXPANDED:
		max_files = EXPANDED_FILE_LIMIT
	if result.get("state") != "preview" or not changes is Array or changes.is_empty() or changes.size() > max_files:
		return {"reason": result.get("reason", "Git could not verify this file set.")}
	if result.get("branch") != snapshot[0] or result.get("tracker") != snapshot[1] \
		or result.get("old") != snapshot[2] or result.get("new") != snapshot[3]:
		return {"reason": "The branch or tracker changed. Preview the tracker again."}
	var schema: String = result.get("schema", "")
	if (file_set == FileSet.EXPANDED) != (schema == EXPANDED_FILE_SET_SCHEMA) \
		or (file_set == FileSet.LARGER) != (schema == LARGER_FILE_SET_SCHEMA):
		return {"reason": "The linked Pull tool reported a different file-set mode. Verify the update again."}
	var max_parents := 3
	if file_set == FileSet.LARGER:
		max_parents = LARGER_PARENT_LIMIT
	elif file_set == FileSet.EXPANDED:
		max_parents = EXPANDED_PARENT_LIMIT
	elif schema in [DEEP_REPLACEMENT_SCHEMA, DEEP_FILE_CHANGES_SCHEMA]:
		max_parents = 8
	var paths := PackedStringArray()
	var operations := PackedStringArray()
	var replacements := {}
	var replacement_sizes := {}
	var incoming_hashes: Dictionary = result.get("editor_text_sha256", {})
	var incoming_json: Dictionary = result.get("editor_json_base64", {})
	for change in changes:
		if not change is Dictionary:
			return {"reason": "The linked Pull tool returned an invalid path record."}
		var operation: String = change.get("operation", "")
		var old_mode: Variant = change.get("old_mode")
		var incoming_mode: Variant = change.get("incoming_mode")
		var plain: bool = (operation == "replace" and old_mode == "100644" and incoming_mode == "100644") \
			or (operation == "add" and old_mode == null and incoming_mode == "100644") \
			or (operation == "delete" and old_mode == "100644" and incoming_mode == null)
		var path: String = change.get("path", "")
		if not plain or (schema == DEEP_REPLACEMENT_SCHEMA and operation != "replace") \
			or not _supported_path(path, max_parents) or paths.has(path):
			return {"reason": "Only regular non-executable project text and script files are supported."}
		paths.append(path)
		var incoming_hash: String = incoming_hashes.get(path, "")
		if operation == "replace" and incoming_hash.length() == 64 and incoming_hash.is_valid_hex_number(false):
			if path.get_extension().to_lower() != "json" or _verified_json_source(incoming_json.get(path), incoming_hash):
				replacements[path] = incoming_hash
				replacement_sizes[path] = change.get("editor_incoming_bytes")
		operations.append("%s %s" % [operation.capitalize(), path])
	var open_plan := _open_file_plan(paths, replacements, replacement_sizes)
	if not open_plan.has("tabs"):
		return {"reason": "Close the affected file and resolve any open text tabs before applying the update." \
			+ str(open_plan.get("reason", ""))}
	var digest: String = result.get("plan_sha256", "")
	if digest.length() != 64 or not digest.is_valid_hex_number(false):
		return {"reason": "The linked Pull tool returned an invalid confirmation ID."}
	var directory_notice := ""
	var directory_field := ""
	for field: String in ["created_parent", "created_parents", "created_trees"]:
		if result.has(field):
			if not directory_field.is_empty():
				return {"reason": "The linked Pull tool returned conflicting new directory records."}
			directory_field = field
	if not directory_field.is_empty():
		var nested := directory_field == "created_trees"
		var directories: Variant = result[directory_field]
		if directory_field == "created_parent":
			directories = [directories]
		if file_set != FileSet.LARGER or not directories is Array or directories.is_empty() \
				or directories.size() > paths.size():
			return {"reason": "The linked Pull tool returned an invalid new directory."}
		var found := {}
		for parent: Variant in directories:
			if not parent is String or (not nested and parent.contains("/")) \
					or not _supported_path(parent + "/file.txt", max_parents) or found.has(parent):
				return {"reason": "The linked Pull tool returned an invalid new directory."}
			found[parent] = false
		for change: Dictionary in changes:
			var path: String = change.path
			var matched := false
			for root: String in directories:
				if not path.begins_with(root + "/"):
					continue
				if matched or (not nested and path.get_base_dir() != root) or change.operation != "add":
					return {"reason": "The linked Pull tool reported an invalid change inside a new directory."}
				found[root] = true
				matched = true
		for parent: String in directories:
			if not found[parent]:
				return {"reason": "The linked Pull tool returned a directory outside the verified file set."}
			if not directory_notice.is_empty():
				directory_notice += "\n"
			directory_notice += "Create directory: " + parent + " (retained if rolled back)"
	return {"paths": paths, "replacements": replacements, "replacement_sizes": replacement_sizes,
		"tabs": open_plan.tabs, "readers": open_plan.readers,
		"history_readers": open_plan.get("history_readers", {}), "active_local": open_plan.get("active_local", ""),
		"active_help": open_plan.get("active_help", 0),
		"operations": operations, "directory_notice": directory_notice, "digest": digest, "tools": tools,
		"snapshot": snapshot.duplicate(), "file_set": file_set}


static func apply(confirmation: Dictionary) -> Dictionary:
	var tools := _tools()
	if tools.is_empty() or tools != confirmation["tools"]:
		return {"reason": "The linked Pull tool configuration changed. Verify the update again."}
	var current := _open_file_plan(confirmation["paths"], confirmation["replacements"], confirmation["replacement_sizes"])
	if not current.has("tabs") or current.tabs != confirmation.tabs or current.readers != confirmation.readers \
			or current.get("history_readers", {}) != confirmation.history_readers \
			or current.get("active_local", "") != confirmation.active_local \
			or current.get("active_help", 0) != confirmation.active_help:
		return {"reason": "The affected file or a text tab opened after verification. Close it and verify again."}
	var snapshot: PackedStringArray = confirmation["snapshot"]
	var result := _run(tools, snapshot, confirmation["file_set"], "--expect-plan", confirmation["digest"])
	if result.get("state") == "published" and result.get("old") == snapshot[2] \
		and result.get("new") == snapshot[3] and result.get("retained_preimage") == true:
		if not current.tabs.is_empty():
			for path: String in current.tabs:
				if FileAccess.get_sha256(path) != confirmation.replacements[path.trim_prefix("res://")]:
					return {"applied": true, "refresh_warning": "Git published the update. The file changed again before editor refresh: " + path}
			if not _readers_match(current.readers):
				return {"applied": true, "refresh_warning": "Git published the update. An unrelated text tab changed before refresh."}
			if not current.active_local.is_empty() or current.active_help != 0:
				if not _history_readers_match(confirmation.history_readers):
					return {"applied": true, "refresh_warning": "Git published the update. An unrelated text tab changed before refresh."}
				var active_reader: Dictionary = current.history_readers.get(current.active_local,
					current.readers.get(current.active_local, {}))
				var failed := _refresh_pristine_local_tabs(current.tabs, confirmation.replacements,
					current.active_local, active_reader, current.active_help)
				if not failed.is_empty():
					return {"applied": true, "refresh_warning": "Git published the update. Verify the open text tab before editing: " + failed}
				if not _history_readers_match(confirmation.history_readers, true) or not _readers_match(current.readers):
					return {"applied": true, "refresh_warning": "Git published the update. Verify the unrelated text tabs after refresh."}
				return {"applied": true}
			EditorInterface.get_script_editor().reload_open_files()
			if not _readers_match(current.readers, true):
				return {"applied": true, "refresh_warning": "Git published the update. Verify the unrelated text tabs after refresh."}
			for path: String in current.tabs:
				var tab: Dictionary = current.tabs[path]
				var code := instance_from_id(tab.editor) as CodeEdit
				var resource := ResourceLoader.get_cached_ref(path)
				var digest: String = confirmation.replacements[path.trim_prefix("res://")]
				if not is_instance_valid(code) or not is_instance_valid(resource) \
						or resource.get_instance_id() != tab.resource or code.text.sha256_text() != digest \
						or code.get_version() != code.get_saved_version():
					return {"applied": true, "refresh_warning": "Git published the update. Verify the open text tab before editing: " + path}
				if tab.json and (not resource is JSON or not _json_matches_text(resource, code.text)):
					return {"applied": true, "refresh_warning": "Git published the update. Verify the reloaded JSON data before editing: " + path}
				if tab.script:
					var script := resource as Script
					if script == null or script.source_code.sha256_text() != digest \
							or (tab.kotlin and not _kotlin_compiled_matches(script, path, digest)):
						return {"applied": true, "refresh_warning": "Git published the update. Verify the reloaded script before editing: " + path}
		return {"applied": true}
	return {"reason": result.get("reason", "Git could not confirm publication. Inspect the linked Pull recovery state.")}


static func recovery(mode: int, archive: String = "") -> Dictionary:
	var tools := _tools()
	if tools.is_empty():
		return {"reason": "Configure the trusted linked Pull tool and its Python interpreter outside the checkout."}
	var args: PackedStringArray
	match mode:
		0:
			args = PackedStringArray(["--slot", "pending", "--identify-operation"])
		1:
			args = PackedStringArray(["--pending-preimages"])
		2:
			args = PackedStringArray(["--sealed-slot", "completed"])
		3:
			args = PackedStringArray(["--sealed-slot", "rolled-back"])
		4:
			args = PackedStringArray(["--list-history"])
		5:
			if not _is_archive_id(archive):
				return {"reason": "Enter the exact completed or rolled-back archive ID."}
			args = PackedStringArray(["--archive", archive])
		6:
			args = PackedStringArray(["--pending-publication"])
		_:
			return {"reason": "Select a linked Pull recovery view."}
	return _run_tool(tools, "recover", args)


static func export_archive(archive: Dictionary, directory: String, file: String, bundle: bool, index: bool = false) -> Dictionary:
	var tools := _tools()
	if tools.is_empty():
		return {"reason": "Configure the trusted linked Pull tool and its Python interpreter outside the checkout."}
	if not directory.begins_with("/") or directory != directory.simplify_path():
		return {"reason": "Enter the absolute path of an existing private directory outside Git."}
	var archive_id: String = archive.get("archive_id", "")
	var args: PackedStringArray
	if archive.get("state") == "pending-preimages":
		var operation: String = archive.get("operation_id", "")
		if operation.length() != 64 or not operation.is_valid_hex_number(false):
			return {"reason": "Inspect the verified pending originals before exporting."}
		if (index and archive.get("index_available") != true) or (bundle and archive.get("bundle_available") != true) \
			or (not index and not bundle and not archive["files"].has(file)):
			return {"reason": "Select verified parked originals from the inspected pending journal."}
		args = PackedStringArray(["--pending-preimages", "--expect-operation-id", operation])
	elif _is_archive_id(archive_id) and archive.get("state") == "historical":
		args = PackedStringArray(["--archive", archive_id])
	elif _is_archive_id(archive_id) and archive.get("state") == "sealed":
		args = PackedStringArray(["--sealed-slot", archive["slot"], "--expect-archive-id", archive_id])
	else:
		return {"reason": "Inspect a verified archive before exporting."}
	args.append_array(PackedStringArray(["--copy-directory", directory]))
	if index:
		args.append("--copy-index")
	elif bundle:
		args.append("--bundle")
	elif not file.is_empty():
		args.append_array(PackedStringArray(["--file", file]))
	return _run_tool(tools, "recover", args)


static func retire_archive(archive: Dictionary, confirm: bool = false) -> Dictionary:
	var tools := _tools()
	if tools.is_empty():
		return {"reason": "Configure the trusted linked Pull tool and its Python interpreter outside the checkout."}
	var archive_id: String = archive.get("archive_id", "")
	var slot: String = archive.get("slot", "")
	if archive.get("state") != "sealed" or slot not in ["completed", "rolled-back"] \
		or not _is_archive_id(archive_id) or not archive_id.begins_with(slot + "-"):
		return {"reason": "Inspect the active completed or rolled-back archive first."}
	var args := PackedStringArray([
		"--slot", slot, "--expect-old", archive["old"], "--expect-incoming", archive["incoming"],
	])
	if confirm:
		args.append_array(PackedStringArray(["--archive-id", archive_id]))
	else:
		args.append("--preview")
	return _run_tool(tools, "retire", args)


static func pending_action_available(operation: Dictionary) -> bool:
	var files: Variant = operation.get("files")
	return files is Array and not files.is_empty() \
		and (operation.get("state") in ["published", "archive-published"] or _can_change(PackedStringArray(files)))


static func pending_action(operation: Dictionary, resume: bool) -> Dictionary:
	var tools := _tools()
	if tools.is_empty():
		return {"reason": "Configure the trusted linked Pull tool and its Python interpreter outside the checkout."}
	var digest: String = operation.get("id", "")
	var files: Variant = operation.get("files")
	if digest.length() != 64 or not digest.is_valid_hex_number(false) or not files is Array or files.is_empty():
		return {"reason": "Inspect the recoverable pending transaction first."}
	var paths := PackedStringArray(files)
	var archive_only: bool = operation.get("state") == "archive-published"
	var published: bool = archive_only or operation.get("state") == "published"
	if not published and not _can_change(paths):
		return {"reason": "Close the affected file and resolve any open text tabs before recovering the transaction."}
	var args := PackedStringArray([
		"--expect-old", operation["old"], "--expect-incoming", operation["incoming"], "--expect-operation-id", digest,
	])
	if archive_only:
		args.append("--archive-published")
		if operation.get("owned_index_lock") == true:
			args.append("--release-journal-index-lock")
	if published:
		var tracker: String = operation.get("expected_tracker", "")
		if not tracker.is_empty():
			args.append_array(PackedStringArray(["--expect-tracker", tracker]))
		return _run_tool(tools, "finalize", args)
	if resume:
		args.append_array(PackedStringArray(["--resume", "--tracker", operation["tracker"]]))
	return _run_tool(tools, "apply" if resume else "rollback", args)


static func _is_archive_id(archive: String) -> bool:
	for prefix in ["completed-", "rolled-back-"]:
		if archive.begins_with(prefix):
			var digest := archive.trim_prefix(prefix)
			return digest.length() == 64 and digest.is_valid_hex_number(false) and digest == digest.to_lower()
	return false


static func _supported_path(path: String, max_parents: int) -> bool:
	if path.is_empty() or path.contains("\\") or path.contains(":") or not path.get_extension().to_lower() in EDITABLE_EXTENSIONS:
		return false
	var parts := path.split("/")
	if parts.size() > max_parents + 1:
		return false
	for part in parts:
		if part.is_empty() or part in [".", "..", ".git"]:
			return false
	return true


# Pinned beta3's DocumentList stores the tab index in item metadata and the
# Resource path in its tooltip. Filters can hide a row. Match each visible row
# back to the exact native tab before trying the native Script-only order.
static func _tab_document(tab: ScriptEditorBase, lists: Array[Node]) -> Resource:
	var container := tab.get_parent() as TabContainer
	if container == null:
		return null
	var path := ""
	var visible_row := false
	for list: ItemList in lists:
		if list.get_parent().get_class() != "DocumentList":
			continue
		for i in list.item_count:
			var index: Variant = list.get_item_metadata(i)
			if index is int and index >= 0 and index < container.get_tab_count() and container.get_tab_control(index) == tab:
				if visible_row:
					return null
				visible_row = true
				path = list.get_item_tooltip(i)
	if not visible_row:
		return _native_script_tab_document(tab, container)
	if not path.begins_with("res://") or not ResourceLoader.has_cached(path):
		return null
	return ResourceLoader.get_cached_ref(path)


static func _native_script_tab_document(tab: ScriptEditorBase, container: TabContainer) -> Script:
	var editor := EditorInterface.get_script_editor()
	var editors := editor.get_open_script_editors()
	var scripts := editor.get_open_scripts()
	# In the pinned editor both getters walk the same TabContainer in order.
	# Equality proves no Resource-only editor was filtered out of open scripts.
	if editors.size() != scripts.size():
		return null
	var index := editors.find(tab)
	if index < 0:
		return null
	for candidate in editors:
		if candidate.get_parent() != container or candidate.get_class() != "ScriptTextEditor" or candidate.get_script() != null:
			return null
	var active_tab := editor.get_current_editor()
	if active_tab != null:
		var active := editors.find(active_tab)
		if active < 0 or scripts[active] != editor.get_current_script():
			return null
	var script := scripts[index]
	if script == null or scripts.count(script) != 1 or not script.resource_path.begins_with("res://") \
			or ResourceLoader.get_cached_ref(script.resource_path) != script:
		return null
	return script


# reload_open_files also updates scripts attached to the edited scene when their
# language uses an external editor. Accept only the pinned, proven opt-outs.
static func _scene_external_reload_possible(scoped_scripts: Dictionary = {}) -> bool:
	var root := EditorInterface.get_edited_scene_root()
	if root == null:
		return false
	var editor_settings := EditorInterface.get_editor_settings()
	var native_only: bool = editor_settings.get_setting("text_editor/external/use_external_editor") == false
	var builtin_kotlin := _kotlin_uses_builtin_editor()
	var builtin_csharp := not scoped_scripts.is_empty() and _csharp_uses_builtin_editor()
	var nodes: Array[Node] = [root]
	while not nodes.is_empty():
		var node: Node = nodes.pop_back()
		if node != root and node.owner != root:
			continue
		var script := node.get_script() as Script
		if script != null and not script.is_built_in() \
				and (scoped_scripts.is_empty() or scoped_scripts.has(script.resource_path)):
			var known_kotlin: bool = builtin_kotlin and script.get_class() == "KotlinScript" \
				and script.has_method(&"kotlin_compiled_source_digest")
			var known_csharp := builtin_csharp and script.get_class() == "CSharpScript"
			if not native_only or not (script is GDScript or known_kotlin or known_csharp):
				return true
		nodes.append_array(node.get_children())
	return false


static func _verified_json_source(encoded: Variant, digest: String) -> bool:
	if not encoded is String or encoded.is_empty() or encoded.length() > ceili(MAX_JSON_PREVIEW_BYTES / 3.0) * 4:
		return false
	var bytes := Marshalls.base64_to_raw(encoded)
	var source := bytes.get_string_from_utf8()
	return bytes.size() <= MAX_JSON_PREVIEW_BYTES and not source.is_empty() \
		and source.to_utf8_buffer() == bytes and source.sha256_text() == digest \
		and JSON.new().parse(source) == OK


static func _json_matches_text(document: JSON, text: String) -> bool:
	if document.get_parsed_text() != text or not document.get_error_message().is_empty():
		return false
	var parsed := JSON.new()
	return parsed.parse(text) == OK and typeof(parsed.data) == typeof(document.data) and parsed.data == document.data


static func _kotlin_compiled_matches(script: Script, path: String, digest: String) -> bool:
	return script.get_class() == "KotlinScript" and script.has_method(&"kotlin_compiled_source_digest") \
		and digest.length() == 64 and script.call(&"kotlin_compiled_source_digest", path) == digest


static func _csharp_uses_builtin_editor() -> bool:
	var settings := EditorInterface.get_editor_settings()
	# GodotSharpEditor.ExternalEditorId.None in the pinned .NET editor.
	return settings.get_setting("dotnet/editor/external_editor") == 0 \
		and settings.get_setting("text_editor/external/use_external_editor") == false


static func _kotlin_uses_builtin_editor() -> bool:
	return ProjectSettings.get_setting("godot_kotlin/editor/use_builtin_editor",
		OS.get_environment("GODOT_KOTLIN_EDITOR_LAUNCHER") == "1") == true


static func _pristine_local_document(path: String, tab: Dictionary, editor: ScriptEditor, digest: String) -> Resource:
	var code := instance_from_id(tab.editor) as CodeEdit
	var document := ResourceLoader.get_cached_ref(path)
	if code == null or document == null or document.get_instance_id() != tab.resource \
			or not _pristine_caret(code) or code.text.sha256_text() != tab.buffer_sha:
		return null
	if tab.json:
		if not document is JSON or not _json_matches_text(document, code.text):
			return null
	else:
		var script := document as Script
		if script == null:
			return null
		if tab.kotlin:
			# A bound Kotlin script can read from disk or retain the old editor override.
			var source_digest := script.source_code.sha256_text()
			if not _kotlin_uses_builtin_editor() or not _kotlin_compiled_matches(script, path, digest) \
					or (source_digest != digest and source_digest != tab.buffer_sha):
				return null
		elif not tab.csharp or not _csharp_uses_builtin_editor() or script.source_code.sha256_text() != tab.buffer_sha:
			return null
	for open_tab in editor.get_open_script_editors():
		if open_tab.get_base_editor() == code:
			return document if _tab_document(open_tab, editor.find_children("*", "ItemList", true, false)) == document else null
	return null


static func _current_help_tab(editor: ScriptEditor, tabs: Dictionary) -> Control:
	if editor.get_current_editor() != null or tabs.is_empty():
		return null
	# Help shares the native document container, but Godot's ScriptEditor
	# accessor casts its active tab to ScriptEditorBase and returns null.
	var target: Dictionary = tabs.values().front()
	for tab in editor.get_open_script_editors():
		if tab.get_base_editor() == instance_from_id(target.editor):
			var container := tab.get_parent() as TabContainer
			if container == null or not editor.is_ancestor_of(container):
				return null
			var active := container.get_current_tab_control()
			if active != null and active.get_class() == "EditorHelp" and active.get_script() == null:
				return active
			return null
	return null


static func _restore_reader_tab(tab: Control) -> bool:
	if not is_instance_valid(tab):
		return false
	var container := tab.get_parent() as TabContainer
	if container == null:
		return false
	if container.get_current_tab_control() == tab:
		return true
	for index in container.get_tab_count():
		if container.get_tab_control(index) == tab:
			container.current_tab = index
			return container.get_current_tab_control() == tab
	return false


static func _reopen_pristine_local_tab(path: String, tab: Dictionary, digest: String, incoming: String,
		editor: ScriptEditor) -> bool:
	var document := _pristine_local_document(path, tab, editor, digest)
	if document == null or FileAccess.get_sha256(path) != digest:
		return false
	var code := instance_from_id(tab.editor) as CodeEdit
	var caret := Vector2i(code.get_caret_column(), code.get_caret_line())
	# Reopening sets the native per-tab modification time and preserves other tabs.
	if editor.close_file(path) != OK:
		return false
	if document is JSON:
		if document.parse(incoming, true) != OK:
			return false
		EditorInterface.edit_resource(document)
	else:
		var script := document as Script
		if script.source_code != incoming:
			# Replace only cached source. Kotlin's compiled digest and the .NET assembly stay in place.
			script.source_code = incoming
		EditorInterface.edit_script(script, -1, 0, false)
	var active := editor.get_current_editor()
	var updated := active.get_base_editor() as CodeEdit if active != null else null
	if updated == null or updated.text != incoming or not _pristine_caret(updated) \
			or _tab_document(active, editor.find_children("*", "ItemList", true, false)) != document \
			or FileAccess.get_sha256(path) != digest:
		return false
	if document is JSON:
		if not _json_matches_text(document, incoming):
			return false
	else:
		var script := document as Script
		if script.source_code != incoming or (tab.kotlin and not _kotlin_compiled_matches(script, path, digest)):
			return false
	updated.set_caret_line(mini(caret.y, updated.get_line_count() - 1), false)
	updated.set_caret_column(mini(caret.x, updated.get_line(updated.get_caret_line()).length()), false)
	return true


static func _refresh_pristine_local_tabs(tabs: Dictionary, replacements: Dictionary, active_path: String,
		active_reader: Dictionary, active_help: int) -> String:
	var editor := EditorInterface.get_script_editor()
	var active: Control
	var active_is_target := tabs.has(active_path)
	var active_label := "Editor Help" if active_help != 0 else active_path
	if active_help != 0:
		active = _current_help_tab(editor, tabs)
		if active == null or active.get_instance_id() != active_help:
			return active_label
	else:
		var script_tab := editor.get_current_editor()
		var expected: Dictionary = tabs.get(active_path, active_reader)
		if script_tab == null or expected.is_empty() or script_tab.get_base_editor() != instance_from_id(expected.editor):
			return active_label
		active = script_tab
	var paths := tabs.keys()
	paths.sort()
	if active_is_target:
		paths.erase(active_path)
		paths.append(active_path)
	var prepared := {}
	for path: String in paths:
		var digest: String = replacements[path.trim_prefix("res://")]
		var tab: Dictionary = tabs[path]
		if _pristine_local_document(path, tab, editor, digest) == null:
			return path
		var file := FileAccess.open(path, FileAccess.READ)
		var limit := MAX_JSON_PREVIEW_BYTES if tab.json else MAX_EDITOR_TEXT_BYTES
		if file == null or file.get_length() > limit:
			return path
		var bytes := file.get_buffer(file.get_length())
		var incoming := bytes.get_string_from_utf8()
		if bytes != incoming.to_utf8_buffer() or incoming.sha256_text() != digest \
				or (tab.json and JSON.new().parse(incoming) != OK):
			return path
		prepared[path] = incoming
	# Check the whole batch before reopening any tab. Restore a witnessed active reader
	# directly through its existing native tab instead of reopening its resource.
	var failed := ""
	for path: String in paths:
		if not _reopen_pristine_local_tab(path, tabs[path], replacements[path.trim_prefix("res://")], prepared[path], editor):
			failed = path
			break
	if not active_is_target and not _restore_reader_tab(active):
		return active_label
	return failed

static func _pristine_caret(code: CodeEdit) -> bool:
	return not code.has_undo() and not code.has_redo() and code.get_version() == code.get_saved_version() \
		and code.get_caret_count() == 1 and not code.has_selection()


# The global reload requires exact disk text and no history to lose.
# Targeted refresh checks readers and their saved versions without reopening them.
static func _reader_text(path: String, code: CodeEdit, document: Resource, after_reload: bool = false,
		allow_history: bool = false) -> Dictionary:
	if code == null or document == null or document.get_script() != null or not path.begins_with("res://") \
			or document.resource_path != path or ResourceLoader.get_cached_ref(path) != document \
			or (not allow_history and ((not after_reload and code.has_undo()) or code.has_redo())) \
			or code.text.length() > MAX_EDITOR_TEXT_BYTES:
		return {}
	var extension := path.get_extension().to_lower()
	# The pinned editor opens these default extensions as native TextFile tabs.
	# Only the scoped route can leave their history and resource untouched.
	var plain_text := document.get_class() == "TextFile" and (extension in ["txt", "md"] \
		or (allow_history and extension in ["cfg", "ini", "log", "yml", "yaml", "toml", "xml"]))
	var json_reader := allow_history and document is JSON and extension == "json"
	var script_reader := false
	if allow_history and document is Script:
		match extension:
			"gd":
				script_reader = document is GDScript
			"kt":
				script_reader = document.get_class() == "KotlinScript" and _kotlin_uses_builtin_editor()
			"cs":
				script_reader = document.get_class() == "CSharpScript" and _csharp_uses_builtin_editor()
	var dirty := code.get_version() != code.get_saved_version()
	if not (plain_text or script_reader or json_reader) or (dirty and (not allow_history or not code.has_undo())):
		return {}
	var file := FileAccess.open(path, FileAccess.READ)
	if file == null:
		return {}
	var limit := MAX_JSON_PREVIEW_BYTES if json_reader else MAX_EDITOR_TEXT_BYTES
	var length := file.get_length()
	if length > limit:
		return {}
	var source := file.get_buffer(length)
	var buffer := code.text.to_utf8_buffer()
	if source.size() != length or buffer.size() > limit or (not dirty and source != buffer):
		return {}
	var witness := {"editor": code.get_instance_id(), "resource": document.get_instance_id(), "sha256": code.text.sha256_text()}
	var disk := source.get_string_from_utf8()
	if disk.to_utf8_buffer() != source or (dirty and source == buffer):
		return {}
	if json_reader:
		var json := document as JSON
		var cached_json := json.get_parsed_text()
		if cached_json != disk and cached_json != code.text:
			return {}
		if dirty:
			var model := JSON.new()
			if model.parse(disk, true) != OK:
				return {}
			var saved_data: Variant = model.data
			var status := model.parse(code.text, true)
			# A malformed draft can update the native diagnostic. Adopt it only
			# when replay against the saved data proves that variant is untouched.
			if status != OK and (status != ERR_PARSE_ERROR or model.get_error_message().is_empty() \
					or typeof(model.data) != typeof(saved_data) or model.data != saved_data):
				return {}
			if cached_json == disk:
				if not _json_matches_text(json, disk):
					return {}
			elif typeof(json.data) != typeof(model.data) or json.data != model.data \
					or json.get_error_line() != model.get_error_line() or json.get_error_message() != model.get_error_message():
				return {}
			witness["cached_source_sha256"] = cached_json.sha256_text()
		elif not _json_matches_text(json, disk):
			return {}
	if script_reader:
		var script := document as Script
		var cached := script.source_code
		# The editor can validate an unsaved draft and retain it on the Script.
		if cached != disk and cached != code.text:
			return {}
		if extension == "kt" and not _kotlin_compiled_matches(script, path, disk.sha256_text()):
			return {}
		if dirty:
			witness["cached_source_sha256"] = cached.sha256_text()
	if dirty:
		witness["disk_sha256"] = disk.sha256_text()
	return witness


static func _embedded_saved_source(scene: String, id: String, cached: String) -> bool:
	if not scene.begins_with("[gd_scene ") or not id.is_valid_identifier():
		return false
	# Accept the pinned scene saver's canonical GDScript subresource record.
	# Look for every header prefix so alternate spellings or duplicates cannot
	# supply a second value for the same ID.
	var headers := RegEx.create_from_string("\\[\\s*sub_resource\\b")
	var canonical := RegEx.create_from_string("\\G\\[sub_resource type=\"([A-Za-z_][A-Za-z_0-9]{0,127})\" id=\"([A-Za-z_0-9]{1,128})\"\\]")
	var saved := "\nscript/source = " + var_to_str(cached) + "\n"
	var matched := false
	for header in headers.search_all(scene):
		var start := header.get_start()
		var fields := canonical.search(scene, start)
		if fields == null or start == 0 or scene[start - 1] != "\n":
			return false
		if fields.get_string(2) != id:
			continue
		if matched or fields.get_string(1) != "GDScript":
			return false
		var content := scene.substr(fields.get_end())
		if not content.begins_with(saved):
			return false
		var remainder := content.substr(saved.length()).strip_edges()
		if not remainder.is_empty() and not remainder.begins_with("["):
			return false
		matched = true
	return matched


static func _embedded_reader(path: String, code: CodeEdit, document: Resource) -> Dictionary:
	if code == null or not document is GDScript or not document.is_built_in() \
			or not path.begins_with("res://") or path.count("::") != 1 \
			or document.resource_path != path or ResourceLoader.get_cached_ref(path) != document \
			or document.get_script() != null or code.text.length() > MAX_EDITOR_TEXT_BYTES:
		return {}
	var scene_path := path.get_slice("::", 0)
	if scene_path.get_extension() != "tscn" or code.text.to_utf8_buffer().size() > MAX_EDITOR_TEXT_BYTES:
		return {}
	# Embedded GDScript has no independent file. Bind the owning scene's
	# exact disk bytes and keep the existing native CodeEdit and Script.
	var scene := FileAccess.open(scene_path, FileAccess.READ)
	if scene == null:
		return {}
	var length := scene.get_length()
	if length == 0 or length > MAX_EDITOR_TEXT_BYTES:
		return {}
	var bytes := scene.get_buffer(length)
	if bytes.size() != length or scene.get_length() != length:
		return {}
	var hash := HashingContext.new()
	if hash.start(HashingContext.HASH_SHA256) != OK or hash.update(bytes) != OK:
		return {}
	var witness := {"editor": code.get_instance_id(), "resource": document.get_instance_id(),
		"sha256": code.text.sha256_text(), "scene_sha256": hash.finish().hex_encode()}
	var cached: String = document.source_code
	if cached == code.text:
		return witness
	if not code.has_undo() or code.get_version() == code.get_saved_version() \
			or cached.is_empty() or cached.length() > MAX_EDITOR_TEXT_BYTES \
			or cached.to_utf8_buffer().size() > MAX_EDITOR_TEXT_BYTES:
		return {}
	var saved_scene := bytes.get_string_from_utf8()
	var id := path.get_slice("::", 1)
	if saved_scene.to_utf8_buffer() != bytes or document.get_scene_unique_id() != id \
			or not _embedded_saved_source(saved_scene, id, cached):
		return {}
	witness["embedded_saved_sha256"] = cached.sha256_text()
	return witness


static func _history_reader(path: String, code: CodeEdit, document: Resource) -> Dictionary:
	var reader := _embedded_reader(path, code, document) if path.contains("::") else _reader_text(path, code, document, false, true)
	if not reader.is_empty():
		reader["history"] = [code.get_version(), code.get_saved_version(), code.has_undo(), code.has_redo()]
	return reader


static func _history_readers_match(readers: Dictionary, after_refresh: bool = false) -> bool:
	for path: String in readers:
		var expected: Dictionary = readers[path]
		var code := instance_from_id(expected.editor) as CodeEdit
		var current := _history_reader(path, code, ResourceLoader.get_cached_ref(path))
		# Switching tabs can validate the unchanged draft in the native resource.
		if after_refresh and expected.has("cached_source_sha256") \
				and expected.cached_source_sha256 == expected.disk_sha256 \
				and current.get("cached_source_sha256") == expected.sha256:
			current["cached_source_sha256"] = expected.cached_source_sha256
		# A native tab switch may apply the unchanged embedded draft to the
		# existing resource. Its saved cache was proved against the scene.
		if after_refresh and expected.has("embedded_saved_sha256") and not current.has("embedded_saved_sha256") \
				and current.get("sha256") == expected.sha256:
			current["embedded_saved_sha256"] = expected.embedded_saved_sha256
		if current != expected:
			return false
	return true


static func _readers_match(readers: Dictionary, after_reload: bool = false) -> bool:
	var editors: Array[CodeEdit] = []
	for path: String in readers:
		var found: Dictionary = readers[path]
		var code := instance_from_id(found["editor"]) as CodeEdit
		if _reader_text(path, code, ResourceLoader.get_cached_ref(path), after_reload) != found:
			return false
		editors.append(code)
	if after_reload:
		# A same-byte mtime change can generate an undo record in the global
		# reload. Every reader was checked for an empty history before reload.
		for code in editors:
			if code.has_undo():
				code.clear_undo_history()
				code.tag_saved_version()
	return true


static func _open_file_plan(paths: PackedStringArray, replacements: Dictionary, replacement_sizes: Dictionary) -> Dictionary:
	var editor := EditorInterface.get_script_editor()
	if editor.get_open_scripts().size() == editor.get_open_script_editors().size() and _can_change(paths):
		return {"tabs": {}, "readers": {}}
	var directory := DirAccess.open("res://")
	if directory == null:
		return {}
	var tabs := {}
	var readers := {}
	var history_readers := {}
	var unrelated_external := false
	var lists := editor.find_children("*", "ItemList", true, false)
	for tab in editor.get_open_script_editors():
		var code := tab.get_base_editor() as CodeEdit
		if code == null:
			return {}
		var document := _tab_document(tab, lists)
		if document == null or document.resource_path.is_empty():
			return {}
		var resource_path := document.resource_path.get_slice("::", 0)
		var affected := false
		for path in paths:
			var target := "res://" + path
			if resource_path.nocasecmp_to(target) != 0 and not directory.is_equivalent(resource_path, target):
				continue
			var extension := path.get_extension().to_lower()
			var plain_text := tab.get_class() == "TextEditor" and extension in ["txt", "md"] and document.get_class() == "TextFile"
			var json: bool = tab.get_class() == "TextEditor" and extension == "json" and document is JSON \
				and _json_matches_text(document, code.text)
			var script := document as Script
			var known_script := tab.get_class() == "ScriptTextEditor" and script != null \
				and script.has_source_code() and script.source_code == code.text
			var gdscript := known_script and extension == "gd" and script is GDScript
			var csharp := known_script and extension == "cs" and script.get_class() == "CSharpScript" and _csharp_uses_builtin_editor()
			var kotlin := known_script and extension == "kt" and _kotlin_compiled_matches(script, target, replacements.get(path, ""))
			if document.resource_path != target or not path in replacements \
					or document.get_script() != null or ResourceLoader.get_cached_ref(target) != document \
					or tabs.has(target) or code.get_version() != code.get_saved_version() or code.has_redo() \
					or FileAccess.get_modified_time(target) >= int(Time.get_unix_time_from_system()) \
					or FileAccess.get_file_as_bytes(target) != code.text.to_utf8_buffer():
				return {}
			if not (plain_text or json or gdscript or csharp or kotlin):
				if known_script and extension == "kt" and script.get_class() == "KotlinScript" \
						and _kotlin_uses_builtin_editor() and script.has_method(&"kotlin_compiled_source_digest"):
					var compiled: Variant = script.call(&"kotlin_compiled_source_digest", target)
					if compiled is String and compiled.length() == 64 and compiled.is_valid_hex_number(false):
						return {"reason": "\nThe loaded Kotlin library does not match the verified incoming source for %s." % target \
							+ "\nIncoming source SHA-256: " + replacements[path] \
							+ "\nLoad an independently rebuilt editor library for that source, then review again."}
				return {}
			tabs[target] = {"editor": code.get_instance_id(), "resource": document.get_instance_id(),
				"script": gdscript or csharp or kotlin, "kotlin": kotlin, "csharp": csharp, "json": json,
				"buffer_sha": code.text.sha256_text()}
			affected = true
		if not affected and not document.is_built_in():
			var reader := _reader_text(resource_path, code, document) if tab.get_class() == "TextEditor" else {}
			if not reader.is_empty() and not readers.has(resource_path) and not history_readers.has(resource_path):
				readers[resource_path] = reader
			elif tab.get_class() in ["TextEditor", "ScriptTextEditor"] \
					and not readers.has(resource_path) and not history_readers.has(resource_path):
				var historical := _history_reader(resource_path, code, document)
				if historical.is_empty():
					unrelated_external = true
				else:
					history_readers[resource_path] = historical
			else:
				unrelated_external = true
	for path in paths:
		if ResourceLoader.has_cached("res://" + path) and not tabs.has("res://" + path):
			return {}
	if not tabs.is_empty() and unrelated_external:
		return {}
	var active_local := ""
	var active_help := 0
	var auto_reload: bool = EditorInterface.get_editor_settings().get_setting(
		"text_editor/behavior/files/auto_reload_scripts_on_external_change") == true
	# The explicitly confirmed Git update can reopen a verified pristine batch
	# without enabling the automatic global reload setting.
	if not tabs.is_empty() and (not history_readers.is_empty() or not auto_reload):
		if EditorInterface.get_editor_settings().get_setting("text_editor/external/use_external_editor") != false:
			return {}
		var active := editor.get_current_editor()
		var only_scripts := true
		for path: String in tabs:
			var target: Dictionary = tabs[path]
			only_scripts = only_scripts and (target.csharp or target.kotlin)
			var code := instance_from_id(target.editor) as CodeEdit
			if not (target.json or target.kotlin or target.csharp) or code == null or not _pristine_caret(code):
				return {}
			if target.kotlin and not _kotlin_uses_builtin_editor():
				return {}
			var size: Variant = replacement_sizes.get(path.trim_prefix("res://"))
			var limit := MAX_JSON_PREVIEW_BYTES if target.json else MAX_EDITOR_TEXT_BYTES
			if not (size is float or size is int) or size < 0 or size != floorf(size):
				return {"reason": "\nThe linked Pull tool did not verify the incoming editor file size for %s." % path}
			if size > limit:
				return {"reason": "\nThe incoming file is too large for scoped editor refresh: %s (%d byte limit)." % [path, limit]}
			if active != null and active.get_base_editor() == code:
				active_local = path
		# The pinned editor filters scene reload to each non-null Script passed by
		# edit_script. A JSON tab uses edit_resource and can scan the whole scene.
		if _scene_external_reload_possible(tabs if only_scripts else {}):
			return {}
		if active_local.is_empty() and active != null:
			var witnessed := history_readers.duplicate()
			witnessed.merge(readers)
			for path: String in witnessed:
				if active.get_base_editor() == instance_from_id(witnessed[path].editor):
					active_local = path
					break
			if active_local.is_empty() and active.get_class() == "ScriptTextEditor":
				var document := _tab_document(active, lists)
				if document is GDScript and document.is_built_in():
					var path := document.resource_path
					var embedded := _history_reader(path, active.get_base_editor() as CodeEdit, document)
					if not embedded.is_empty():
						history_readers[path] = embedded
						active_local = path
		if active_local.is_empty():
			var help := _current_help_tab(editor, tabs)
			if help == null:
				return {}
			active_help = help.get_instance_id()
	elif not tabs.is_empty() and _scene_external_reload_possible():
		return {}
	return {"tabs": tabs, "readers": readers if not tabs.is_empty() else {},
		"history_readers": history_readers if not tabs.is_empty() else {}, "active_local": active_local, "active_help": active_help}


static func _can_change(paths: PackedStringArray) -> bool:
	var editor := EditorInterface.get_script_editor()
	var scripts := editor.get_open_scripts()
	# Beta3 exposes Script paths but no Resource path for a generic text tab.
	# Treat unknown tab types as potentially holding an affected file.
	if editor.get_open_script_editors().size() != scripts.size():
		return false
	for path in paths:
		var resource_path := "res://" + path
		if ResourceLoader.has_cached(resource_path):
			return false
		for script in scripts:
			var open_path := script.resource_path.get_slice("::", 0)
			if open_path.nocasecmp_to(resource_path) == 0:
				return false
	return true


static func _submodule_receipt_bytes(plan: Dictionary, previous: String) -> PackedByteArray:
	var envelope := {"schema": "godot-kotlin-submodule-step-v1", "plan": plan}
	if not previous.is_empty():
		envelope["schema"] = "godot-kotlin-submodule-step-v2"
		envelope["previous"] = previous
	return JSON.stringify(envelope).to_utf8_buffer()


static func submodule_group_receipt_fits(plan: Dictionary) -> bool:
	return _submodule_receipt_bytes(plan, "0".repeat(64)).size() <= 32768


static func submodule_step_receipt(plan: Dictionary = {}, previous: String = "", expected_tip: Variant = null) -> Dictionary:
	var tools := _tools()
	if tools.is_empty():
		return {"reason": "Configure the trusted linked Pull tool and its Python interpreter outside the checkout."}
	var query := PackedStringArray(["--latest"])
	if not plan.is_empty():
		var bytes := _submodule_receipt_bytes(plan, previous)
		if bytes.size() > 32768:
			return {"reason": "The submodule plan exceeds the 32 KiB recovery record limit."}
		query = PackedStringArray(["--stage", Marshalls.raw_to_base64(bytes)])
		if expected_tip is String:
			query.append("--expect-tip=" + expected_tip)
	return _run_tool(tools, "submodule-receipt", query)


static func submodule_group_tip(observed: Dictionary = {}) -> Dictionary:
	var tools := _tools()
	if tools.is_empty():
		return {"reason": "Configure the trusted linked Pull tool and its Python interpreter outside the checkout."}
	var query := PackedStringArray(["--group-tip"])
	if not observed.is_empty():
		var encoded := _submodule_receipt_bytes(observed, "")
		if encoded.size() > 32768:
			return {"reason": "The submodule plan exceeds the 32 KiB recovery record limit."}
		query = PackedStringArray(["--observe-group", Marshalls.raw_to_base64(encoded)])
	return _run_tool(tools, "submodule-receipt", query)


static func retained_submodule_exchanges(record: String, archive: String = "", snapshot: String = "", directory: String = "", source: String = "") -> Dictionary:
	var tools := _tools()
	if tools.is_empty():
		return {"reason": "Configure the trusted linked Pull tool and its Python interpreter outside the checkout."}
	var query := PackedStringArray(["--inspect-retained-exchange-files", record])
	if not archive.is_empty():
		query = PackedStringArray(["--export-historical-retained-exchange-file", record, source, archive, snapshot, directory])
	return _run_tool(tools, "submodule-receipt", query)


static func retained_submodule_exchange_at_receipt(record: String, archive: String = "", snapshot: String = "", directory: String = "") -> Dictionary:
	var tools := _tools()
	if tools.is_empty():
		return {"reason": "Configure the trusted linked Pull tool and its Python interpreter outside the checkout."}
	var query := PackedStringArray(["--inspect-retained-exchange-at-receipt", record])
	if not archive.is_empty():
		query = PackedStringArray(["--export-retained-exchange-at-receipt", record, archive, snapshot, directory])
	return _run_tool(tools, "submodule-receipt", query)


static func mixed_submodule_files(record: String, snapshot: String = "", directory: String = "") -> Dictionary:
	var tools := _tools()
	if tools.is_empty():
		return {"reason": "Configure the trusted linked Pull tool and its Python interpreter outside the checkout."}
	var query := PackedStringArray(["--inspect-mixed-files", record])
	if not snapshot.is_empty():
		if not directory.begins_with("/") or directory != directory.simplify_path():
			return {"reason": "Enter the absolute path of an existing private directory outside Git."}
		query = PackedStringArray(["--export-mixed-files", record, snapshot, directory])
	return _run_tool(tools, "submodule-receipt", query)


static func recorded_group_rollback(plan: Dictionary, all_steps: bool = false) -> Dictionary:
	var tools := _tools()
	if tools.is_empty():
		return {"reason": "Configure the trusted linked Pull tool and its Python interpreter outside the checkout."}
	var encoded := JSON.stringify({"schema": "godot-kotlin-submodule-step-v1", "plan": plan}).to_utf8_buffer()
	if encoded.size() > 32768:
		return {"reason": "The observed submodule plan exceeds the 32 KiB recovery record limit."}
	var action := "--inspect-all-group-rollback" if all_steps else "--inspect-group-rollback"
	return _run_tool(tools, "submodule-receipt", PackedStringArray([action, Marshalls.raw_to_base64(encoded)]))


static func partial_submodule_step(record: String, mode: String, index: String = "", backup: String = "") -> Dictionary:
	var tools := _tools()
	if tools.is_empty():
		return {"reason": "Configure the trusted linked Pull tool and its Python interpreter outside the checkout."}
	var flags: PackedStringArray
	match mode:
		"rewind":
			flags = PackedStringArray(["--inspect-rewind", "--rewind-partial"])
		"restore-index":
			flags = PackedStringArray(["--inspect-restore-index", "--restore-index"])
		"finish-index":
			flags = PackedStringArray(["--inspect-finish-index", "--finish-index"])
		"finish-whole":
			flags = PackedStringArray(["--inspect-finish-whole", "--finish-whole"])
		"restore-whole":
			flags = PackedStringArray(["--inspect-restore-whole", "--restore-whole"])
		"recover-target-directory":
			flags = PackedStringArray(["--inspect-missing-target-directory", "--recover-target-directory"])
		"recover-original-directory":
			flags = PackedStringArray(["--inspect-missing-original-directory", "--recover-original-directory"])
		"recover-original-file":
			flags = PackedStringArray(["--inspect-missing-original-file", "--recover-original-file"])
		"complete-original-file":
			flags = PackedStringArray(["--inspect-complete-original-file", "--complete-original-file"])
		"complete-target-file":
			flags = PackedStringArray(["--inspect-complete-target-file", "--complete-target-file"])
		"recover-target-file":
			flags = PackedStringArray(["--inspect-missing-target-file", "--recover-target-file"])
		"repair-index":
			flags = PackedStringArray(["--inspect-repair-index", "--repair-index"])
		"recover-shared-index":
			flags = PackedStringArray(["--inspect-missing-shared-index", "--recover-shared-index"])
		_:
			flags = PackedStringArray(["--inspect-partial", "--finish-partial"])
	var query := PackedStringArray([flags[0], record])
	if not index.is_empty():
		query = PackedStringArray([flags[1], record, index])
	if not backup.is_empty():
		query.append("--shared-index-backup=" + backup)
	return _run_tool(tools, "submodule-receipt", query)


static func _tools() -> PackedStringArray:
	if OS.get_name() != "macOS":
		return PackedStringArray()
	var project := ProjectSettings.globalize_path("res://").trim_suffix("/")
	var python := OS.get_environment(PYTHON_ENV)
	var tool := OS.get_environment(TOOL_ENV)
	for path in [python, tool]:
		if not path.begins_with("/") or path != path.simplify_path() \
			or path.to_lower().begins_with(project.to_lower() + "/") or not FileAccess.file_exists(path):
			return PackedStringArray()
	# Godot's Unix OS.execute passes the executable itself to popen.
	return PackedStringArray([python, tool])


static func _run(tools: PackedStringArray, snapshot: PackedStringArray, file_set: FileSet,
		flag: String, digest: String = "") -> Dictionary:
	var query := PackedStringArray([
		"--tracker", snapshot[1], "--expect-old", snapshot[2], "--expect-incoming", snapshot[3],
	])
	if file_set == FileSet.LARGER:
		query.append("--larger-file-set")
	elif file_set == FileSet.EXPANDED:
		query.append("--expanded-file-set")
	else:
		query.append_array(PackedStringArray(["--auto-file-set", "--allow-deep-replacements", "--allow-deep-file-changes"]))
	query.append_array(PackedStringArray(["--allow-utf8-paths", "--allow-nested-paths", "--allow-additions", "--allow-deletions", flag]))
	if not digest.is_empty():
		query.append(digest)
	return _run_tool(tools, "apply", query)


static func _run_tool(tools: PackedStringArray, mode: String, query: PackedStringArray) -> Dictionary:
	var project := ProjectSettings.globalize_path("res://").trim_suffix("/")
	var args := PackedStringArray([tools[0], "-I", "-S", "-B", "-c", RUN_TOOL, tools[1], project, mode])
	args.append_array(query)
	var shell_quote := String.chr(96)
	for index in args.size():
		args[index] = args[index].replace("\\", "\\\\").replace("\"", "\\\"").replace("$", "\\$").replace(shell_quote, "\\" + shell_quote)
	var output: Array = []
	var status := OS.execute("/usr/bin/env", args, output)
	if output.size() != 1 or not output[0] is String or output[0].length() > MAX_TOOL_REPORT_LENGTH \
			or output[0].strip_edges().is_empty():
		return {"reason": "The linked Pull tool produced no usable report or exceeded the output limit."}
	var report := JSON.new()
	if report.parse(output[0]) != OK or not report.data is Dictionary:
		return {"reason": "The linked Pull tool returned an invalid report."}
	var parsed: Dictionary = report.data
	if status == 0:
		return parsed
	if status == 2 and parsed.get("state") == "busy":
		return {"reason": "A linked Pull operation currently owns the recovery journal."}
	return {"reason": parsed.get("reason", "The linked Pull tool did not authorize this update.")}
