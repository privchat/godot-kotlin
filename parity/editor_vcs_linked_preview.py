#!/usr/bin/env python3
"""Preview a local linked-worktree tracker through Godot's real Tools menu."""

import argparse
import json
from pathlib import Path
import shutil
import tempfile

from editor_vcs import ROOT, git, prepare, run
from editor_vcs_buffer_panel import ADDON, PROJECT

PROBE = r'''@tool
extends EditorPlugin

const LABEL := "Preview Linked Git Pull"

func _enter_tree() -> void:
	_run.call_deferred()

func _action(label: String = LABEL) -> Array:
	for menu: PopupMenu in EditorInterface.get_base_control().find_children("*", "PopupMenu", true, false):
		for index in menu.item_count:
			if menu.get_item_text(index) == label:
				return [menu, index]
	return []

func _preview(ref: String) -> TextEdit:
	var action := _action()
	if action.is_empty():
		return null
	action[0].index_pressed.emit(action[1])
	var base := EditorInterface.get_base_control()
	var dialog := base.find_child("KotlinGitPullPreview", true, false) as ConfirmationDialog
	if dialog == null or not dialog.visible:
		return null
	var input := dialog.find_child("KotlinGitTrackerInput", true, false) as LineEdit
	if input == null:
		return null
	input.text = ref
	dialog.get_ok_button().pressed.emit()
	return base.find_child("KotlinGitBufferDiff", true, false) as TextEdit

func _has(ref: String, text: String) -> bool:
	var panel := _preview(ref)
	return panel != null and text in panel.text and not panel.editable

func _run() -> void:
	for frame in 15:
		await get_tree().process_frame
	EditorInterface.set_plugin_enabled("kotlin-buffer-diff", true)
	var facts: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://commits.json"))
	if facts.get("filtered", false) or facts.get("primary", false):
		var refused := _has("refs/remotes/origin/work", "Git could not preview this tracker.")
		EditorInterface.set_plugin_enabled("kotlin-buffer-diff", false)
		print("VCS_LINKED_PREVIEW_REFUSAL refused=", refused)
		get_tree().quit(int(not refused))
		return
	var panel := _preview("refs/remotes/origin/work")
	var changed := panel != null and panel.text.begins_with(
		facts.current + " → refs/remotes/origin/work (" + facts.target + ")")
	changed = changed and "-base content" in panel.text and "+incoming content" in panel.text
	changed = changed and "Staged draft" not in panel.text and "Unsaved disk" not in panel.text
	var visible := changed and panel.is_visible_in_tree() and not panel.editable
	var slash := String.chr(92)
	var patch_rows := panel.text.split("\n") if panel != null else PackedStringArray()
	var crlf := "Carriage returns are shown as " + slash + "r. Literal backslashes are doubled." in patch_rows
	crlf = crlf and "-identical tracker text" + slash + "r" in patch_rows and "+identical tracker text" in patch_rows
	crlf = crlf and "-tracker literal " + slash + slash + "r" + slash + "r" in patch_rows
	crlf = crlf and "+tracker literal " + slash + slash + "r" in patch_rows
	var quote := String.chr(34)
	var escaped_name := "line " + slash + quote + "endings" + slash + quote + ".txt"
	var git_header := "diff --git " + quote + "a/" + escaped_name + quote + " " + quote + "b/" + escaped_name + quote
	crlf = crlf and git_header in patch_rows and slash + " No newline at end of file" in patch_rows
	crlf = crlf and slash + slash + " No newline at end of file" not in patch_rows
	if panel != null and not crlf:
		print("VCS_LINKED_CRLF_RENDERED ", panel.text.c_escape())
	var matches := _has("refs/remotes/origin/same", "already matches the checked-out commit")
	var aligned := _has("refs/remotes/origin/empty", "the committed trees match")
	var divergent := _has("refs/remotes/origin/diverged", "cannot fast-forward")
	var large_divergent := _preview("refs/remotes/origin/diverged-large")
	var divergent_budget := large_divergent != null and not large_divergent.editable
	divergent_budget = divergent_budget and "cannot fast-forward" in large_divergent.text \
		and "patch is unavailable within the preview limits" in large_divergent.text \
		and "Apply menu" not in large_divergent.text and "+diverged-large row" not in large_divergent.text
	var advance := _action("Apply Previewed Same-Tree Git Pull")
	var verify := _action("Verify and Apply Linked Git Files")
	var guarded := not advance.is_empty() and not verify.is_empty()
	if guarded:
		advance[0].index_pressed.emit(advance[1])
		guarded = "Preview a tracker that advances" in large_divergent.text
		verify[0].index_pressed.emit(verify[1])
		guarded = guarded and "Preview a tracker that fast-forwards" in large_divergent.text
	print("VCS_LINKED_TRACKER_DIVERGENT_BUDGET relation=", divergent_budget, " apply_refused=", guarded)
	var unknown := _has("refs/remotes/origin/missing", "Git could not preview this tracker.")
	var symbolic := _has("refs/remotes/origin/HEAD", "Git could not preview this tracker.")
	var revision := _has("refs/remotes/origin/work^{commit}", "Git could not preview this tracker.")
	var local := _has("refs/heads/main", "Git could not preview this tracker.")
	var budget := _has("refs/remotes/origin/large", "The patch is unavailable within the preview limits.")
	var rename_panel := _preview("refs/remotes/origin/renamed")
	var renamed := rename_panel != null and not rename_panel.editable
	if renamed:
		var rename_rows := rename_panel.text.split("\n")
		renamed = "similarity index 100%" in rename_rows and "rename from old tracker notes.txt" in rename_rows
		renamed = renamed and "rename to new tracker notes.txt" in rename_rows and "tracker row 14999" not in rename_panel.text
	print("VCS_LINKED_PREVIEW_RENAMES exact=", renamed)
	var dialog := EditorInterface.get_base_control().find_child("KotlinGitPullPreview", true, false)
	EditorInterface.set_plugin_enabled("kotlin-buffer-diff", false)
	await get_tree().process_frame
	var freed := not is_instance_valid(panel) and not is_instance_valid(dialog) and _action().is_empty()
	EditorInterface.set_plugin_enabled("kotlin-buffer-diff", true)
	var again := _preview("refs/remotes/origin/same")
	var was_visible := again != null and again.is_visible_in_tree()
	EditorInterface.set_plugin_enabled("kotlin-buffer-diff", false)
	await get_tree().process_frame
	var repeated := was_visible and not is_instance_valid(again) and _action().is_empty()
	var ok := (changed and visible and crlf and matches and aligned and divergent and unknown
		and symbolic and revision and local and budget and freed and repeated and renamed and divergent_budget and guarded)
	print("VCS_LINKED_PREVIEW changed=", changed, " visible=", visible, " matches=", matches, " same_tree=", aligned,
		" divergent=", divergent, " crlf=", crlf, " refusal=", unknown and symbolic and revision and local and budget,
		" cleaned=", freed and repeated, " ok=", ok)
	get_tree().quit(int(not ok))
'''


def fixture(root, extension_dir):
    primary = root / "primary"
    primary.mkdir()
    git(primary, "init", "-qb", "main")
    author = ("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid")
    tracked = primary / "level with spaces.txt"
    endings = primary / 'line "endings".txt'
    git(primary, "config", "core.autocrlf", "false")
    tracked.write_text("first common content\n")
    endings.write_bytes(b"identical tracker text\r\ntracker literal \\r\r")
    old_large = primary / "old tracker notes.txt"
    old_large.write_text("".join(f"tracker row {n:05d} needs no edits\n" for n in range(15_000)))
    git(primary, "add", "--", tracked.name, endings.name, old_large.name)
    git(primary, *author, "commit", "-qm", "common")
    common = git(primary, "rev-parse", "HEAD").strip()
    tracked.write_text("base content\n")
    git(primary, *author, "commit", "-qam", "base")
    current = git(primary, "rev-parse", "HEAD").strip()
    git(primary, "switch", "-qc", "incoming")
    tracked.write_text("incoming content\n")
    endings.write_bytes(b"identical tracker text\ntracker literal \\r\n")
    git(primary, *author, "commit", "-qam", "incoming")
    target = git(primary, "rev-parse", "HEAD").strip()
    git(primary, "branch", "large", target)
    git(primary, "switch", "-q", "large")
    (primary / "oversize.txt").write_text("0123456789" * 32_000 + "\n")
    git(primary, "add", "--", "oversize.txt")
    git(primary, *author, "commit", "-qm", "large")
    git(primary, "switch", "-qc", "rename-tracker-notes", current)
    git(primary, "mv", "--", old_large.name, "new tracker notes.txt")
    git(primary, *author, "commit", "-qm", "Rename tracker notes")
    git(primary, "update-ref", "refs/remotes/origin/renamed", "rename-tracker-notes")
    git(primary, "switch", "-qc", "same-tree", current)
    git(primary, *author, "commit", "--allow-empty", "-qm", "empty")
    git(primary, "switch", "-qc", "other", common)
    tracked.write_text("divergent content\n")
    git(primary, *author, "commit", "-qam", "diverged")
    for ref, rev in (("work", "incoming"), ("same", current), ("empty", "same-tree"), ("diverged", "other"), ("large", "large")):
        git(primary, "update-ref", f"refs/remotes/origin/{ref}", rev)
    git(primary, "switch", "-qc", "other-large", "other")
    (primary / "divergent-large.txt").write_text("diverged-large row " * 20_000 + "\n")
    git(primary, "add", "--", "divergent-large.txt")
    git(primary, *author, "commit", "-qm", "Divergent patch over the editor preview budget")
    git(primary, "update-ref", "refs/remotes/origin/diverged-large", "other-large")
    git(primary, "symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/work")
    linked = root / "linked"
    git(primary, "worktree", "add", "-qb", "linked-candidate", str(linked), current)
    live = linked / tracked.name
    live.write_text("Staged draft\n")
    git(linked, "add", "--", tracked.name)
    live.write_text("Unsaved disk\n")
    facts = {"current": current, "target": target}
    for path, flags in ((linked, {}), (primary, {"primary": True})):
        prepare(path, extension_dir, False)
        shutil.copytree(ROOT / "editor-addons" / ADDON, path / "addons" / ADDON)
        (path / "project.godot").write_text(PROJECT)
        (path / "addons/probe/probe.gd").write_text(PROBE)
        (path / "commits.json").write_text(json.dumps({**facts, **flags}))
    return primary, linked, live, facts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", type=Path, default=ROOT / "tools/Godot.app/Contents/MacOS/Godot")
    parser.add_argument("--extension-dir", type=Path, default=ROOT / "test-project/addons/godot-kotlin")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="godot-linked-tracker-editor-") as work:
        root = Path(work).resolve()
        (root / "home").mkdir()
        primary, linked, live, facts = fixture(root, args.extension_dir)
        admin = Path(git(linked, "rev-parse", "--absolute-git-dir").strip())
        paths = (live, linked / 'line "endings".txt', linked / "old tracker notes.txt", admin / "HEAD", admin / "index", primary / ".git/index")
        before = {path: path.read_bytes() for path in paths}
        refs = git(primary, "show-ref")
        result = run(args.engine, linked, "--editor")
        assert "VCS_LINKED_PREVIEW changed=true visible=true matches=true same_tree=true divergent=true crlf=true refusal=true cleaned=true ok=true" in result["output"]
        assert "VCS_LINKED_PREVIEW_RENAMES exact=true" in result["output"]
        assert "VCS_LINKED_TRACKER_DIVERGENT_BUDGET relation=true apply_refused=true" in result["output"]
        assert not (linked / "new tracker notes.txt").exists()
        assert "KotlinGitStatus factory: allocated=12 freed=12 live=0" in result["output"]
        refused = run(args.engine, primary, "--editor")["output"]
        git(primary, "config", "filter.probe.clean", "/usr/bin/false")
        (linked / "commits.json").write_text(json.dumps({**facts, "filtered": True}))
        refused += run(args.engine, linked, "--editor")["output"]
        assert refused.count("VCS_LINKED_PREVIEW_REFUSAL refused=true") == 2
        assert refused.count("KotlinGitStatus factory: allocated=1 freed=1 live=0") == 2
        assert "ERROR:" not in result["output"] + refused
        assert all(path.read_bytes() == data for path, data in before.items())
        assert git(primary, "show-ref") == refs and not list((primary / ".git").rglob("*.lock"))
        print("VCS_LINKED_PREVIEW_RESULT cases=3 failures=0")


if __name__ == "__main__":
    main()
