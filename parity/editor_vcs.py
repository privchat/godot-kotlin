#!/usr/bin/env python3
"""Exercise the native Kotlin Git status adapter through Godot's headless editor startup."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
EXTENSION = "res://addons/godot-kotlin/godot_kotlin.gdextension"
EXPECTED_VERSION = "4.8.beta2.official.cafc17a19"
SHELL_MARKER = "P5_220_SHELL_MARKER"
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
EDITOR_PROBE = '''@tool
extends EditorPlugin

func _enter_tree() -> void:
	_run.call_deferred()

func _run() -> void:
	await get_tree().process_frame
	await get_tree().process_frame
	var positive := FileAccess.file_exists("res://positive")
	var native := ClassDB.get_parent_class(&"KotlinGitStatus") == &"EditorVCSInterface"
	var discoverable := "KotlinGitStatus" in ClassDB.get_inheriters_from_class(&"EditorVCSInterface")
	var temporary := ClassDB.instantiate(&"KotlinGitStatus") as EditorVCSInterface
	var constructed := temporary != null and temporary.get_class() == "KotlinGitStatus"
	if temporary != null:
		temporary.free()
	var trees: Array[Dictionary] = []
	var stage_button: Button
	var branch_ok := false
	for node in _descendants(get_editor_interface().get_base_control()):
		if node is Tree and node.get_root() != null:
			var rows := {}
			for item in node.get_root().get_children():
				if item.has_meta(&"file_path"):
					rows[item.get_meta(&"file_path")] = item.get_meta(&"change_type")
			if not rows.is_empty():
				trees.append(rows)
		elif node is Button and node.accessibility_name == "Stage all changes":
			stage_button = node
		elif node is OptionButton and node.tooltip_text == "Branches" and node.selected >= 0:
			branch_ok = node.get_item_text(node.selected) == "parity-main"
	var staged := {"new.txt": 0, "shared.txt": 1}
	var unstaged := {'含引号 "quoted".txt': 1, "shared.txt": 1}
	var rows_ok := trees.size() == 2 and staged in trees and unstaged in trees
	var called_refused := false
	if positive and rows_ok and stage_button != null:
		stage_button.pressed.emit()
		called_refused = true
	var result := DisplayServer.get_name() == "headless" and native and discoverable and constructed
	result = result and (rows_ok and branch_ok and called_refused if positive else trees.is_empty())
	print("VCS_EDITOR positive=", positive, " native=", native, " discoverable=", discoverable,
		" constructed=", constructed, " rows=", JSON.stringify(trees), " branch=", branch_ok,
		" stage_refusal_requested=", called_refused, " ok=", result)
	get_tree().quit(int(not result))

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


def git(project: Path, *args: str) -> str:
    env = {"PATH": "/usr/bin:/bin", "LC_ALL": "C", "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null"}
    return subprocess.check_output(["/usr/bin/git", "--no-optional-locks", "-C", str(project), *args], text=True, env=env)


def prepare(project: Path, extension_dir: Path, positive: bool) -> None:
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
    (project / "shared.txt").write_text("baseline")
    quoted = project / '含引号 "quoted".txt'
    quoted.write_text("baseline")
    git(project, "add", "--", "shared.txt", quoted.name)
    git(project, "-c", "user.name=Parity Probe", "-c", "user.email=parity@example.invalid",
        "commit", "-qm", "Isolated baseline")
    (project / "shared.txt").write_text("staged")
    (project / "new.txt").write_text("new staged file")
    git(project, "add", "--", "shared.txt", "new.txt")
    (project / "shared.txt").write_text("unstaged too")
    quoted.write_text("unstaged")


def run(engine: Path, project: Path, *args: str) -> dict:
    result = subprocess.run(
        [str(engine), "--headless", "--path", str(project), *args], cwd=project,
        env=dict(os.environ, HOME=str(project.parent / "home"), LANG="en_US.UTF-8", LC_ALL="en_US.UTF-8"),
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=45)
    print(result.stdout, end="")
    if result.returncode or EXPECTED_VERSION not in result.stdout or "ObjectDB instances leaked" in result.stdout:
        raise RuntimeError(f"Unexpected Godot run result ({result.returncode})")
    return {"exit": result.returncode, "output": result.stdout}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--godot-app", type=Path, default=ROOT / "tools/Godot.app")
    parser.add_argument("--extension-dir", type=Path, default=ROOT / "test-project/addons/godot-kotlin")
    parser.add_argument("--evidence", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="godot-vcs-") as temp:
        scratch = Path(temp)
        (scratch / "home").mkdir()
        app = scratch / "Godot.app"
        shutil.copytree(args.godot_app, app, symlinks=True)
        (scratch / "_sc_").touch()
        engine = app / "Contents/MacOS/Godot"
        # The refusal fixture inherits a parent repo that the adapter must never use.
        git(scratch, "init", "-q", "-b", "parent-must-not-be-used")
        good = scratch / f'project with "quotes" $(touch {SHELL_MARKER})'
        bad = scratch / "without-project-git"
        filtered = scratch / "with-git-filter"
        linked = scratch / "with-linked-git"
        prepare(good, args.extension_dir, True)
        prepare(bad, args.extension_dir, False)
        prepare(linked, args.extension_dir, False)
        (linked / ".git").symlink_to(good / ".git", target_is_directory=True)
        prepare(filtered, args.extension_dir, True)
        (filtered / "positive").unlink()
        (filtered / ".gitattributes").write_text("*.txt filter=probe\n")
        git(filtered, "config", "filter.probe.clean", f"touch {FILTER_MARKER}; cat")
        # The same length as the indexed value forces Git's content check to run a configured clean filter.
        (filtered / "shared.txt").write_text("edited")
        index_before = (good / ".git/index").read_bytes()
        git_status = ("status", "--porcelain=v1", "--untracked-files=no", "--no-renames")
        status_before = git(good, *git_status)
        editor = run(engine, good, "--editor")
        refusal = run(engine, bad, "--editor")
        filter_refusal = run(engine, filtered, "--editor")
        linked_refusal = run(engine, linked, "--editor")
        runtime = run(engine, good, "--script", "res://runtime.gd")
        assert (good / ".git/index").read_bytes() == index_before, "editor changed the Git index"
        assert git(good, *git_status) == status_before and git(good, "remote") == "", "repository changed"
        assert not list(scratch.rglob(SHELL_MARKER)), "shell substitution occurred"
        assert not list(scratch.rglob(FILTER_MARKER)), "Git filter executed"
    refusal_markers = ("VCS_EDITOR positive=false", "KotlinGitStatus refused initialization",
                       "Could not initialize KotlinGitStatus", "KotlinGitStatus factory: allocated=2 freed=2 live=0")
    expected = (
        (editor, ("VCS_EDITOR positive=true", "KotlinGitStatus initialized", "KotlinGitStatus refused operation:",
                  "KotlinGitStatus shut down", "KotlinGitStatus factory: allocated=2 freed=2 live=0")),
        (refusal, refusal_markers),
        (filter_refusal, refusal_markers),
        (linked_refusal, refusal_markers),
        (runtime, ("VCS_RUNTIME extension=true adapter=false ok=true",)),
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
    evidence = {
        "engine": EXPECTED_VERSION,
        "godot_sha256": hashlib.file_digest(
            (args.godot_app / "Contents/MacOS/Godot").open("rb"), "sha256").hexdigest(),
        "library_sha256": hashlib.file_digest(
            (args.extension_dir / "bin/debug/libgodot_kotlin_binding.dylib").open("rb"), "sha256").hexdigest(),
        "local_git": subprocess.check_output(["/usr/bin/git", "--version"], text=True).strip(),
        "index_and_status_unchanged": True,
        "no_configured_remote": True,
        "shell_marker_absent": True,
        "filter_marker_absent": True,
        "runs": {
            name: {"exit": result["exit"], "witness": [
                line for line in result["output"].splitlines() if line.startswith(("VCS_", "[godot-kotlin] KotlinGitStatus", "ERROR:"))
            ]}
            for name, result in (("editor", editor), ("missing_repo", refusal),
                                 ("configured_filter", filter_refusal), ("linked_git", linked_refusal),
                                 ("runtime", runtime))
        },
    }
    if args.evidence:
        args.evidence.write_text(json.dumps(evidence, ensure_ascii=False, indent=2) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
