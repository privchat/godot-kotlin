#!/usr/bin/env python3
"""Compare the live Script Editor buffer with a disposable Git index, headlessly."""

import argparse
import json
from pathlib import Path
import shutil
import tempfile

from editor_vcs import ROOT, git, prepare, run

ADDON = "kotlin-buffer-diff"
PROJECT = """config_version=5

[application]
config/name="Kotlin Git Buffer Diff Probe"

[editor_plugins]
enabled=PackedStringArray("res://addons/probe/plugin.cfg")
"""
PROBE = '''@tool
extends EditorPlugin

const ADDON := "kotlin-buffer-diff"
const LABEL := "Compare Script Buffer with Git Index"
const INDEXED := "extends Node\\n# indexed\\n"
const DISK := "extends Node\\n# disk\\n"
const BUFFER := "extends Node\\n# buffer\\n"

func _enter_tree() -> void:
	_run.call_deferred()

func _find_menu_action() -> Array:
	for child in EditorInterface.get_base_control().find_children("*", "PopupMenu", true, false):
		var menu := child as PopupMenu
		for index in menu.item_count:
			if menu.get_item_text(index) == LABEL:
				return [menu, index]
	return []

func _panel() -> TextEdit:
	return EditorInterface.get_base_control().find_child("KotlinGitBufferDiff", true, false) as TextEdit

func _compare() -> bool:
	var action := _find_menu_action()
	if action.is_empty():
		return false
	action[0].index_pressed.emit(action[1])
	return _panel() != null

func _run() -> void:
	for frame in 20:
		await get_tree().process_frame
	EditorInterface.set_plugin_enabled(ADDON, true)
	var opened: Script = load("res://tracked.gd")
	EditorInterface.edit_script(opened, 1, 0, true)
	for frame in 5:
		await get_tree().process_frame

	var scripts := EditorInterface.get_script_editor()
	var editor := scripts.get_current_editor()
	var code := editor.get_base_editor() as CodeEdit if editor != null else null
	var changed := false
	var clean := false
	var visible := false
	var eof_removed := false
	var eof_added := false
	var eof_appended := false
	var eof_truncated := false
	var eof_large := false
	var unchanged := false
	var plain_backslash := false
	if code != null:
		code.text = BUFFER
		if _compare():
			var expected := "res://tracked.gd\\n@@ -2,1 +2,1 @@\\n-# indexed\\n+# buffer"
			changed = _panel().text == expected and not _panel().editable
			visible = _panel().is_visible_in_tree()
			unchanged = code.text == BUFFER and FileAccess.get_file_as_string("res://tracked.gd") == DISK
		code.text = INDEXED.trim_suffix("\\n")
		if _compare():
			var expected := "res://tracked.gd\\n@@ -2,1 +2,1 @@\\n-# indexed\\n+# indexed\\n\\\\ No newline at end of file"
			eof_removed = _panel().text == expected and code.text == INDEXED.trim_suffix("\\n")
			if not eof_removed:
				print("VCS_BUFFER_EOF_REMOVED_RENDERED ", _panel().text.c_escape())
		code.text = "extends Node"
		if _compare():
			var expected := "res://tracked.gd\\n@@ -1,1 +1,1 @@\\n-extends Node\\n+extends Node\\n\\\\ No newline at end of file\\n@@ -2,1 +1,0 @@\\n-# indexed"
			eof_truncated = _panel().text == expected and code.text == "extends Node"
			if not eof_truncated:
				print("VCS_BUFFER_EOF_TRUNCATED_RENDERED ", _panel().text.c_escape())
		code.text = INDEXED
		clean = _compare() and _panel().text.ends_with("The buffer matches the Git index.")
		var literal := "# literal " + String.chr(92) + "r"
		code.text = INDEXED + literal + String.chr(10)
		plain_backslash = (_compare() and _panel().text.ends_with("+" + literal)
			and not _panel().text.contains("Carriage returns"))
		code.text = DISK
		code.tag_saved_version()
		scripts.close_file("res://tracked.gd")
	var unterminated: Script = load("res://unterminated.gd")
	EditorInterface.edit_script(unterminated, 1, 0, true)
	for frame in 5:
		await get_tree().process_frame
	editor = scripts.get_current_editor()
	code = editor.get_base_editor() as CodeEdit if editor != null else null
	if code != null:
		code.text = INDEXED
		if _compare():
			var expected := "res://unterminated.gd\\n@@ -2,1 +2,1 @@\\n-# indexed\\n\\\\ No newline at end of file\\n+# indexed"
			eof_added = _panel().text == expected and code.text == INDEXED
			if not eof_added:
				print("VCS_BUFFER_EOF_ADDED_RENDERED ", _panel().text.c_escape())
		code.text = INDEXED + "# appended"
		if _compare():
			var expected := "res://unterminated.gd\\n@@ -2,1 +2,1 @@\\n-# indexed\\n\\\\ No newline at end of file\\n+# indexed\\n@@ -2,0 +3,1 @@\\n+# appended\\n\\\\ No newline at end of file"
			eof_appended = _panel().text == expected and code.text == INDEXED + "# appended"
			if not eof_appended:
				print("VCS_BUFFER_EOF_APPENDED_RENDERED ", _panel().text.c_escape())
		code.text = INDEXED.trim_suffix("\\n")
		code.tag_saved_version()
		scripts.close_file("res://unterminated.gd")
	var large_tail := "extends Node\\n" + "# filler\\n".repeat(2998) + "# tail"
	EditorInterface.edit_script(load("res://large_tail.gd"), 1, 0, true)
	for frame in 5:
		await get_tree().process_frame
	editor = scripts.get_current_editor()
	code = editor.get_base_editor() as CodeEdit if editor != null else null
	if code != null:
		code.text = large_tail + "\\n# appended"
		if _compare():
			var expected := "res://large_tail.gd\\n@@ -3000,1 +3000,1 @@\\n-# tail\\n\\\\ No newline at end of file\\n+# tail\\n@@ -3000,0 +3001,1 @@\\n+# appended\\n\\\\ No newline at end of file"
			eof_large = _panel().text == expected and code.text == large_tail + "\\n# appended"
			if not eof_large:
				print("VCS_BUFFER_EOF_LARGE_RENDERED ", _panel().text.c_escape())
		code.text = large_tail
		code.tag_saved_version()
		scripts.close_file("res://large_tail.gd")
	var crlf := await _probe_crlf_history(scripts)
	var absent := _compare() and _panel().text.begins_with("Open a project script")
	var previous := _panel()
	EditorInterface.set_plugin_enabled(ADDON, false)
	await get_tree().process_frame
	var removed := not is_instance_valid(previous) and _find_menu_action().is_empty()
	EditorInterface.set_plugin_enabled(ADDON, true)
	var repeated := _compare() and _panel() != null
	EditorInterface.set_plugin_enabled(ADDON, false)
	await get_tree().process_frame
	repeated = repeated and _panel() == null and _find_menu_action().is_empty()
	var ok := DisplayServer.get_name() == "headless" and changed and visible and clean and eof_removed and eof_added and eof_appended and eof_truncated and eof_large and unchanged and crlf and plain_backslash and absent and removed and repeated
	print("VCS_BUFFER_PANEL changed=", changed, " visible=", visible, " clean=", clean,
		" eof_removed=", eof_removed, " eof_added=", eof_added, " eof_appended=", eof_appended,
		" eof_truncated=", eof_truncated, " eof_large=", eof_large, " unchanged=", unchanged, " crlf=", crlf, " plain_backslash=", plain_backslash, " no_script=", absent, " removed=", removed, " repeated=", repeated, " ok=", ok)
	get_tree().quit(int(not ok))
'''


PROBE += r'''


func _probe_crlf_history(scripts: ScriptEditor) -> bool:
	var path := "res://crlf.gd"
	EditorInterface.edit_script(load(path), 1, 0, true)
	for frame in 5:
		await get_tree().process_frame
	var editor := scripts.get_current_editor()
	var code := editor.get_base_editor() as CodeEdit if editor != null else null
	if code == null:
		return false
	var normalized := "extends Node\n# indexed CRLF\n# literal \\r\n"
	var expected := path + "\nCarriage returns are shown as \\r. Literal backslashes are doubled.\n" \
		+ "@@ -1,3 +1,3 @@\n-extends Node\\r\n-# indexed CRLF\\r\n-# literal \\\\r\\r\n" \
		+ "+extends Node\n+# indexed CRLF\n+# literal \\\\r"
	var clean := code.text == normalized and _compare() and _panel().text == expected
	if not clean:
		print("VCS_BUFFER_PANEL_CRLF_CLEAN_RENDERED ", _panel().text.c_escape() if _panel() != null else "<no panel>")
	code.set_caret_line(1)
	code.set_caret_column(0)
	code.begin_complex_operation()
	code.insert_text_at_caret("# DraftOne\n")
	code.end_complex_operation()
	code.begin_complex_operation()
	code.insert_text_at_caret("# DraftTwo\n")
	code.end_complex_operation()
	code.undo()
	var before := _buffer_history(code)
	var draft := _compare() and "+# DraftOne" in _panel().text and "# DraftTwo" not in _panel().text
	var unchanged := before == _buffer_history(code) and bool(before[3]) and bool(before[4])
	code.redo()
	var redone := "# DraftTwo" in code.text
	code.undo()
	var first := "# DraftOne" in code.text and "# DraftTwo" not in code.text
	code.undo()
	var history := unchanged and redone and first and code.text == normalized
	code.tag_saved_version()
	scripts.close_file(path)
	print("VCS_BUFFER_PANEL_CRLF escaped=", clean, " draft=", draft, " history=", history)
	return clean and draft and history


func _buffer_history(code: CodeEdit) -> Array:
	return [code.get_instance_id(), code.get_version(), code.get_saved_version(),
		code.has_undo(), code.has_redo(), code.get_caret_line(), code.get_caret_column(), code.text]
'''


BRANCH_PROBE = r'''@tool
extends EditorPlugin

const ADDON := "kotlin-buffer-diff"
const LABEL := "Compare Local Git Branch"

func _enter_tree() -> void:
	_run.call_deferred()

func _menu_action() -> Array:
	for menu in EditorInterface.get_base_control().find_children("*", "PopupMenu", true, false):
		for index in menu.item_count:
			if menu.get_item_text(index) == LABEL:
				return [menu, index]
	return []

func _compare(branch: String) -> TextEdit:
	var action := _menu_action()
	if action.is_empty():
		return null
	action[0].index_pressed.emit(action[1])
	var base := EditorInterface.get_base_control()
	var dialog := base.find_child("KotlinGitBranchComparison", true, false) as ConfirmationDialog
	if dialog == null or not dialog.visible:
		return null
	var input := dialog.find_child("KotlinGitBranchInput", true, false) as LineEdit
	input.text = branch
	dialog.get_ok_button().pressed.emit()
	return base.find_child("KotlinGitBufferDiff", true, false) as TextEdit

func _run() -> void:
	for frame in 20:
		await get_tree().process_frame
	EditorInterface.set_plugin_enabled(ADDON, true)
	var panel := _compare("feature/map-content")
	if FileAccess.file_exists("res://filtered-comparison"):
		var refused := panel != null and panel.text.begins_with("Git could not compare")
		EditorInterface.set_plugin_enabled(ADDON, false)
		print("VCS_BRANCH_FILTER refused=", refused)
		get_tree().quit(int(not refused))
		return
	var changed := false
	var visible := false
	var crlf := false
	if panel != null:
		var commits: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://commits.json"))
		changed = panel.text.begins_with(commits.current + " → feature/map-content (" + commits.target + ")")
		changed = changed and "-Current commit content" in panel.text and "+Target branch content" in panel.text
		changed = changed and "Binary files" in panel.text and "Staged draft" not in panel.text and "Unsaved disk" not in panel.text
		visible = panel.is_visible_in_tree() and not panel.editable
		var slash := String.chr(92)
		var rows := panel.text.split("\n")
		crlf = "Carriage returns are shown as " + slash + "r. Literal backslashes are doubled." in rows
		crlf = crlf and "-identical text" + slash + "r" in rows and "+identical text" in rows
		crlf = crlf and "-literal " + slash + slash + "r" + slash + "r" in rows
		crlf = crlf and "+literal " + slash + slash + "r" in rows
		var quote := String.chr(34)
		var escaped_name := "line " + slash + quote + "endings" + slash + quote + ".txt"
		var git_header := "diff --git " + quote + "a/" + escaped_name + quote + " " + quote + "b/" + escaped_name + quote
		crlf = crlf and git_header in rows and slash + " No newline at end of file" in rows
		crlf = crlf and slash + slash + " No newline at end of file" not in rows
		if not crlf:
			print("VCS_BRANCH_CRLF_RENDERED ", panel.text.c_escape())
		if not changed:
			print("VCS_BRANCH_RENDERED ", panel.text)
	var same := _compare("same-tree")
	var identical := same != null and same.text.ends_with("The committed trees match.")
	var absent := _compare("missing")
	var invalid := absent != null and absent.text.begins_with("Git could not compare")
	var revision := _compare("feature/map-content^{tree}")
	invalid = invalid and revision != null and revision.text.begins_with("Git could not compare")
	var summaries := true
	for candidate in ["oversize", "oversize-capture"]:
		var large := _compare(candidate)
		var facts: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://commits.json"))
		summaries = summaries and large != null and not large.editable and large.text.begins_with(
			facts.current + " → " + candidate + " (" + facts[candidate] + ")")
		summaries = summaries and "patch is unavailable within the preview limits" in large.text
		summaries = summaries and "Apply menu" not in large.text and "The committed trees match." not in large.text
		summaries = summaries and "0123456789" not in large.text
	var malformed := _compare("invalid-text")
	var bad_text := malformed != null and malformed.text.begins_with("Git could not compare")
	var budget := summaries and bad_text
	print("VCS_LOCAL_BRANCH_BUDGET verified=", summaries, " invalid_text_refused=", bad_text)
	var dialog := EditorInterface.get_base_control().find_child("KotlinGitBranchComparison", true, false)
	var rename_panel := _compare("feature/renames")
	var renamed := rename_panel != null and not rename_panel.editable
	if renamed:
		var rename_rows := rename_panel.text.split("\n")
		renamed = "similarity index 100%" in rename_rows and "rename from old terrain notes.txt" in rename_rows
		renamed = renamed and "rename to new terrain notes.txt" in rename_rows
		renamed = renamed and "rename from old editable notes.txt" in rename_rows and "rename to new editable notes.txt" in rename_rows
		renamed = renamed and "-Before terrain note" in rename_rows and "+After terrain note" in rename_rows
		renamed = renamed and "terrain row 14999" not in rename_panel.text
	print("VCS_BRANCH_RENAMES exact=", renamed)
	EditorInterface.set_plugin_enabled(ADDON, false)
	await get_tree().process_frame
	var removed := not is_instance_valid(panel) and not is_instance_valid(dialog) and _menu_action().is_empty()
	EditorInterface.set_plugin_enabled(ADDON, true)
	var reopened := _compare("parity-main")
	var repeated := reopened != null and reopened.text.ends_with("The committed trees match.")
	EditorInterface.set_plugin_enabled(ADDON, false)
	await get_tree().process_frame
	repeated = repeated and not is_instance_valid(reopened) and _menu_action().is_empty()
	var ok := DisplayServer.get_name() == "headless" and changed and visible and crlf and identical and invalid and budget and removed and repeated and renamed
	print("VCS_BRANCH_PANEL changed=", changed, " visible=", visible, " identical=", identical, " invalid=", invalid,
		" crlf=", crlf, " budget=", budget, " removed=", removed, " repeated=", repeated, " ok=", ok)
	get_tree().quit(int(not ok))
'''


def verify_branch_compare(engine: Path, project: Path, extension_dir: Path, *, addon=ROOT / "editor-addons" / ADDON) -> dict:
    prepare(project, extension_dir, False)
    shutil.copytree(addon, project / "addons" / ADDON)
    (project / "project.godot").write_text(PROJECT)
    (project / "addons/probe/probe.gd").write_text(BRANCH_PROBE)
    git(project, "init", "-q", "-b", "parity-main")
    author = ("-c", "user.name=Parity Probe", "-c", "user.email=probe@example.invalid")
    level = project / "level with spaces.txt"
    binary = project / "opaque.bin"
    endings = project / 'line "endings".txt'
    old_large = project / "old terrain notes.txt"
    new_large = project / "new terrain notes.txt"
    old_editable = project / "old editable notes.txt"
    new_editable = project / "new editable notes.txt"
    git(project, "config", "core.autocrlf", "false")
    level.write_text("Current commit content\n")
    binary.write_bytes(b"base\0binary")
    endings.write_bytes(b"identical text\r\nliteral \\r\r")
    old_large.write_text("".join(f"terrain row {n:05d} needs no edits\n" for n in range(15_000)))
    old_editable.write_text("Before terrain note\n" + "".join(f"unchanged terrain detail {n}\n" for n in range(24)))
    git(project, "add", "--", level.name, binary.name, endings.name, old_large.name, old_editable.name)
    git(project, *author, "commit", "-qm", "Current snapshot")
    current = git(project, "rev-parse", "HEAD").strip()
    git(project, "checkout", "-qb", "feature/map-content")
    level.write_text("Target branch content\n")
    binary.write_bytes(b"target\0binary")
    endings.write_bytes(b"identical text\nliteral \\r\n")
    git(project, "add", "--", level.name, binary.name, endings.name)
    git(project, *author, "commit", "-qm", "Compared snapshot")
    target = git(project, "rev-parse", "HEAD").strip()
    git(project, "checkout", "-qb", "feature/renames", current)
    git(project, "mv", "--", old_large.name, new_large.name)
    git(project, "mv", "--", old_editable.name, new_editable.name)
    new_editable.write_text(new_editable.read_text().replace("Before terrain note", "After terrain note"))
    git(project, "add", "--", new_editable.name)
    git(project, *author, "commit", "-qm", "Rename terrain notes")
    git(project, "checkout", "-qb", "oversize", current)
    large = project / "oversize.txt"
    large.write_text("0123456789" * 32_000 + "\n")
    git(project, "add", "--", large.name)
    git(project, *author, "commit", "-qm", "Oversized comparison")
    oversize = git(project, "rev-parse", "HEAD").strip()
    git(project, "checkout", "-qb", "oversize-capture", current)
    large.write_text("0123456789\n" * 120_000)
    git(project, "add", "--", large.name)
    git(project, *author, "commit", "-qm", "Comparison beyond temporary Git output cap")
    capture = git(project, "rev-parse", "HEAD").strip()
    git(project, "checkout", "-qb", "invalid-text", current)
    level.write_bytes(b"\xff non UTF-8 diff line\n")
    git(project, "add", "--", level.name)
    git(project, *author, "commit", "-qm", "Malformed preview text")
    git(project, "checkout", "-qb", "same-tree", current)
    git(project, *author, "commit", "--allow-empty", "-qm", "Same tree different commit")
    git(project, "checkout", "-q", "parity-main")
    (project / "commits.json").write_text(json.dumps({"current": current, "target": target,
                                                       "oversize": oversize, "oversize-capture": capture}))
    level.write_text("Staged draft\n")
    git(project, "add", "--", level.name)
    level.write_text("Unsaved disk\n")
    git_dir = project / ".git"
    observed = [level, binary, endings, old_large, old_editable, git_dir / "HEAD", git_dir / "index", *sorted((git_dir / "refs").rglob("*"))]
    before = {path: path.read_bytes() for path in observed if path.is_file()}
    result = run(engine, project, "--editor")
    assert all(path.read_bytes() == data for path, data in before.items())
    assert not any(path.exists() for path in (large, new_large, new_editable)) and not list(git_dir.rglob("*.lock"))
    assert "VCS_BRANCH_PANEL changed=true visible=true identical=true invalid=true crlf=true budget=true removed=true repeated=true ok=true" in result["output"], result["output"]
    assert "VCS_BRANCH_RENAMES exact=true" in result["output"]
    assert "VCS_LOCAL_BRANCH_BUDGET verified=true invalid_text_refused=true" in result["output"]
    assert "ERROR:" not in result["output"] and "KotlinGitStatus factory: allocated=9 freed=9 live=0" in result["output"]
    git(project, "config", "filter.probe.clean", "/usr/bin/false")
    (project / "filtered-comparison").touch()
    filtered = run(engine, project, "--editor")
    assert all(path.read_bytes() == data for path, data in before.items())
    assert "VCS_BRANCH_FILTER refused=true" in filtered["output"] and "ERROR:" not in filtered["output"]
    assert "KotlinGitStatus factory: allocated=1 freed=1 live=0" in filtered["output"]
    return {**result, "output": result["output"] + filtered["output"]}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--godot-app", type=Path, default=ROOT / "tools/Godot.app")
    parser.add_argument("--extension-dir", type=Path, default=ROOT / "test-project/addons/godot-kotlin")
    parser.add_argument("--evidence", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="kotlin-vcs-panel-") as temp:
        scratch = Path(temp)
        (scratch / "home").mkdir()
        (scratch / "_sc_").touch()
        app = scratch / "Godot.app"
        shutil.copytree(args.godot_app, app, symlinks=True)
        project = scratch / "project"
        prepare(project, args.extension_dir, False)
        shutil.copytree(ROOT / "editor-addons" / ADDON, project / "addons" / ADDON)
        (project / "project.godot").write_text(PROJECT)
        (project / "addons/probe/probe.gd").write_text(PROBE)
        file = project / "tracked.gd"
        missing_eof = project / "unterminated.gd"
        large_tail = project / "large_tail.gd"
        crlf = project / "crlf.gd"
        crlf_bytes = b"extends Node\r\n# indexed CRLF\r\n# literal \\r\r\n"
        indexed = "extends Node\n# indexed\n"
        disk = "extends Node\n# disk\n"
        git(project, "init", "-q")
        git(project, "config", "core.autocrlf", "false")
        file.write_text(indexed)
        missing_eof.write_text(indexed.removesuffix("\n"))
        large_saved = "extends Node\n" + "# filler\n" * 2998 + "# tail"
        large_tail.write_text(large_saved)
        crlf.write_bytes(crlf_bytes)
        git(project, "add", "--", file.name, missing_eof.name, large_tail.name, crlf.name)
        index = (project / ".git/index").read_bytes()
        file.write_text(disk)
        result = run(app / "Contents/MacOS/Godot", project, "--editor")
        if ((project / ".git/index").read_bytes() != index or file.read_text() != disk
                or missing_eof.read_text() != indexed.removesuffix("\n") or large_tail.read_text() != large_saved
                or crlf.read_bytes() != crlf_bytes):
            raise RuntimeError("The buffer comparison changed Git or the worktree")
        comparison = verify_branch_compare(app / "Contents/MacOS/Godot", scratch / "branch", args.extension_dir)
    output = result["output"]
    marker = ("VCS_BUFFER_PANEL changed=true visible=true clean=true eof_removed=true eof_added=true eof_appended=true "
              "eof_truncated=true eof_large=true unchanged=true crlf=true plain_backslash=true "
              "no_script=true removed=true repeated=true ok=true")
    if args.evidence:
        args.evidence.write_text(output.rstrip() + f"\n[exit {result['exit']}]\n" +
                                 comparison["output"].rstrip() + f"\n[exit {comparison['exit']}]\n")
    if (marker not in output or "ERROR:" in output or "leaked at exit" in output or
            "KotlinGitStatus factory: allocated=10 freed=10 live=0" not in output):
        raise RuntimeError("Buffer panel probe failed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
