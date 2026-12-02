#!/usr/bin/env python3
"""Exercise Git HTTPS and different-tree checkout through the real headless editor."""
import argparse
import base64
from contextlib import contextmanager, nullcontext
import hashlib
import ipaddress
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
from socketserver import StreamRequestHandler, ThreadingTCPServer, ThreadingUnixStreamServer
import secrets
import select
import shutil
import ssl
import socket
import subprocess
import tempfile
from threading import Thread
from urllib.parse import urlsplit
from urllib.request import parse_http_list, parse_keqv_list

from editor_vcs import DISCARD_PROBE, EXPECTED_VERSION, ROOT, TRANSPORT_PROBE, git, prepare, run


CHECKOUT_PROBE = '''@tool
extends EditorPlugin

func _enter_tree() -> void:
	_run.call_deferred()

func _run() -> void:
	await get_tree().process_frame
	await get_tree().process_frame
	var target := FileAccess.get_file_as_string("res://target_branch")
	var dirty := false
	var code: CodeEdit
	if FileAccess.file_exists("res://edit_unsaved"):
		EditorInterface.edit_script(load("res://source.gd"), 1, 1)
		await get_tree().process_frame
		await get_tree().process_frame
		code = EditorInterface.get_script_editor().get_current_editor().get_base_editor() as CodeEdit
		code.text = "extends Node\\n# edited without saving\\n"
		dirty = "res://source.gd" in EditorInterface.get_script_editor().get_unsaved_files()
	var adapter := KotlinGitStatus.new()
	var switched: bool
	if target == "parity-main":
		switched = adapter.call(&"checkout_worktree_branch", target)
	else:
		switched = adapter.checkout_worktree_branch(target)
	if switched and FileAccess.file_exists("res://repeat_checkout"):
		print("VCS_CHECKOUT_REPEAT switched=", adapter.call(&"checkout_worktree_branch", target))
	adapter.free()
	var preserved := true
	if code != null:
		preserved = code.text == "extends Node\\n# edited without saving\\n" and FileAccess.get_file_as_string("res://source.gd") == "extends Node\\n"
		# Godot's application shutdown saves opened scripts. Restore the disposable buffer after the assertion.
		code.text = "extends Node\\n"
	print("VCS_CHECKOUT target=", target, " switched=", switched, " unsaved=", dirty, " preserved=", preserved)
	await get_tree().process_frame
	get_tree().quit(int(not preserved))
'''


def witness(result, marker, expected, *, allocations=1):
    output = result["output"]
    assert marker in output and expected in output, (marker, expected, output)
    assert f"KotlinGitStatus factory: allocated={allocations} freed={allocations} live=0" in output
    assert "ERROR:" not in output
    return {"exit": result["exit"], "witness": [
        line for line in output.split("\n") if line.startswith(("VCS_", "[godot-kotlin] KotlinGitStatus"))
    ]}


def commit(project, *args):
    git(project, "-c", "user.name=Parity Probe", "-c", "user.email=parity@example.invalid", "commit", "-q", *args)
    return git(project, "rev-parse", "HEAD").strip()


def check_checkout(engine, scratch, extension):
    project = scratch / "checkout"
    prepare(project, extension, True)
    git(project, "reset", "--hard", "-q")
    driver = project / "addons/probe/probe.gd"
    driver.write_text(CHECKOUT_PROBE)
    source = project / "source.gd"
    source.write_text("extends Node\n")
    git(project, "add", "source.gd")
    main = commit(project, "-m", "Checkout baseline")
    git(project, "switch", "-qc", "changed")
    shared = project / "shared.txt"
    added = project / "added.txt"
    shared.write_text("changed tree")
    added.write_text("new branch file")
    git(project, "add", "shared.txt", "added.txt")
    changed = commit(project, "-m", "Different tree")
    git(project, "switch", "-qc", "unsafe-link")
    (project / "link.txt").symlink_to(shared.name)
    git(project, "add", "link.txt")
    commit(project, "-m", "Symlink is outside checkout scope")
    git(project, "switch", "-q", "parity-main")

    options = {"GODOT_KOTLIN_VCS_SWITCH_WORKTREE_ROOT": str(project.resolve())}
    actions = {}

    def action(case, target="changed", *, granted=True, allowed=False, unsaved=False):
        (project / "target_branch").write_text(target)
        if allowed:
            assert git(project, "status", "--porcelain=v1", "--untracked-files=no") == ""
        result = run(engine, project, "--editor", write=True, launch_options=options if granted else {})
        marker = (f"VCS_CHECKOUT target={target} switched={str(allowed).lower()} "
                  f"unsaved={str(unsaved).lower()} preserved=true")
        expected = "switched authorized different tree" if allowed else "refused checkout:"
        actions[case] = witness(result, marker, expected, allocations=2)

    def unchanged(index):
        assert git(project, "rev-parse", "HEAD").strip() == main
        assert (project / ".git/index").read_bytes() == index
        assert source.read_text() == "extends Node\n"

    index = (project / ".git/index").read_bytes()
    action("missing-worktree-grant", granted=False)
    unchanged(index)
    lock = project / ".git/HEAD.lock"
    lock.write_text("held by another process")
    action("existing-head-lock")
    assert lock.read_text() == "held by another process"
    lock.unlink()
    unchanged(index)
    shared.write_text("dirty tracked file")
    action("dirty-tracked-file")
    unchanged(index)
    assert shared.read_text() == "dirty tracked file"
    shared.write_text("baseline")
    added.write_text("untracked user data")
    action("untracked-collision")
    unchanged(index)
    assert added.read_text() == "untracked user data"
    with (project / ".git/info/exclude").open("a") as excludes:
        excludes.write("\nadded.txt\n")
    action("ignored-collision")
    unchanged(index)
    assert added.read_text() == "untracked user data"
    added.unlink()
    action("nonregular-target", "unsafe-link")
    unchanged(index)
    assert not (project / "link.txt").exists()
    flag = project / "edit_unsaved"
    flag.touch()
    action("unsaved-editor-buffer", unsaved=True)
    flag.unlink()
    unchanged(index)
    action("switch-different-tree", allowed=True)
    assert git(project, "rev-parse", "HEAD").strip() == changed
    assert shared.read_text() == "changed tree" and added.read_text() == "new branch file"
    assert git(project, "diff", "--exit-code", "HEAD", "--") == ""
    action("switch-back", "parity-main", allowed=True)
    assert git(project, "rev-parse", "HEAD").strip() == main
    assert shared.read_text() == "baseline" and not added.exists()
    assert git(project, "diff", "--exit-code", "HEAD", "--") == ""
    return actions




def check_checkout_spelling(engine, scratch, extension, *, cases=None):
    results = {}
    for name, before, target_paths, allowed in (
        ("case-alias", None, ("Renamed.txt", "renamed.txt"), False),
        ("unicode-alias", None, ("Café.txt", "Cafe\u0301.txt"), False),
        ("directory-alias", None, ("Capital/one.txt", "capital/two.txt"), False),
        ("case-only", "Renamed.txt", ("renamed.txt",), True),
        ("unicode-only", "Café.txt", ("Cafe\u0301.txt",), False),
        ("directory-case-only", "Capital/one.txt", ("capital/one.txt",), True),
    ):
        if cases is not None and name not in cases:
            continue
        project = scratch / name
        prepare(project, extension, True)
        git(project, "reset", "--hard", "-q")
        (project / "addons/probe/probe.gd").write_text(CHECKOUT_PROBE)
        git(project, "config", "core.precomposeUnicode", "false")
        if before is not None:
            path = project / before
            path.parent.mkdir(exist_ok=True)
            path.write_bytes((project / "shared.txt").read_bytes())
            git(project, "add", "--", before)
        head = commit(project, "--allow-empty", "-m", "Branch spelling baseline")
        blob = git(project, "rev-parse", "HEAD:shared.txt").strip()
        candidate_index = scratch / f"{name}.index"
        shutil.copy2(project / ".git/index", candidate_index)

        def candidate_git(*args):
            return subprocess.check_output(
                ["/usr/bin/git", "-C", str(project), "-c", "core.ignoreCase=false", *args],
                env={**os.environ, "GIT_INDEX_FILE": str(candidate_index)}, text=True,
            ).strip()

        if before is not None:
            candidate_git("update-index", "--force-remove", "--", before)
        for path in target_paths:
            candidate_git("update-index", "--add", "--cacheinfo", "100644", blob, path)
        tree = candidate_git("write-tree")
        target = git(project, "-c", "user.name=Parity Probe", "-c", "user.email=parity@example.invalid",
                     "-c", "commit.gpgSign=false", "commit-tree", tree, "-p", head,
                     "-m", "Exact target tree spelling").strip()
        git(project, "update-ref", "refs/heads/selected", target)
        tree_paths = subprocess.check_output(
            ["/usr/bin/git", "-C", str(project), "ls-tree", "-r", "-z", "--name-only", target],
        ).decode().split("\0")
        assert set(target_paths).issubset(tree_paths)
        (project / "target_branch").write_text("selected")
        index = (project / ".git/index").read_bytes()
        refs = git(project, "for-each-ref", "--format=%(refname) %(objectname)")
        result = run(engine, project, "--editor", write=True, launch_options={
            "GODOT_KOTLIN_VCS_SWITCH_WORKTREE_ROOT": str(project.resolve()),
        })
        marker = f"VCS_CHECKOUT target=selected switched={str(allowed).lower()} unsaved=false preserved=true"
        if allowed:
            expected = "switched authorized different tree"
        elif before is None:
            expected = "target tree aliases checkout paths"
        else:
            expected = "refused checkout:"
        results[name] = witness(result, marker, expected, allocations=2)
        assert git(project, "rev-parse", "HEAD").strip() == (target if allowed else head)
        assert git(project, "for-each-ref", "--format=%(refname) %(objectname)") == refs
        if allowed:
            part = project
            for component in target_paths[0].split("/"):
                assert component in {item.name for item in part.iterdir()}, (name, component)
                part /= component
            assert part.read_bytes() == (project / "shared.txt").read_bytes()
            assert git(project, "status", "--porcelain=v1", "--untracked-files=no") == ""
        else:
            assert (project / ".git/index").read_bytes() == index
            if before is None:
                assert not any((project / path).exists() for path in target_paths)
            else:
                assert before in {item.name for item in project.iterdir()}
                assert target_paths[0] not in {item.name for item in project.iterdir()}
                assert (project / before).read_bytes() == (project / "shared.txt").read_bytes()
        print(f"VCS_CHECKOUT_SPELLING case={name} exit={result['exit']} switched={str(allowed).lower()} preserved=true", flush=True)
    return results


def check_linked_checkout(engine, scratch, extension, *, cases=None):
    primary = scratch / "checkout-primary"
    primary.mkdir()
    git(primary, "init", "-q", "-b", "parity-main")
    (primary / "source.gd").write_text("extends Node\n")
    (primary / "tracked.txt").write_text("baseline")
    git(primary, "add", "--", "source.gd", "tracked.txt")
    initial = commit(primary, "-m", "Linked checkout baseline")
    git(primary, "switch", "-qc", "linked-target")
    (primary / "tracked.txt").write_text("incoming")
    (primary / "added.txt").write_text("incoming file")
    git(primary, "add", "--", "tracked.txt", "added.txt")
    target = commit(primary, "-m", "Different linked tree")
    git(primary, "switch", "-qc", "linked-unsafe")
    (primary / "alias").symlink_to("tracked.txt")
    git(primary, "add", "--", "alias")
    commit(primary, "-m", "Symlink outside checkout scope")
    git(primary, "switch", "-q", "parity-main")

    project = scratch / "checkout-linked"
    git(primary, "worktree", "add", "-qb", "linked-topic", str(project), initial)
    prepare(project, extension, False)
    (project / "addons/probe/probe.gd").write_text(CHECKOUT_PROBE)
    admin = Path(git(project, "rev-parse", "--absolute-git-dir").strip())
    options = {"GODOT_KOTLIN_VCS_SWITCH_WORKTREE_ROOT": str(project.resolve())}
    tracked = project / "tracked.txt"
    added = project / "added.txt"
    source = project / "source.gd"
    primary_content = primary / "tracked.txt"
    primary_content.write_text("primary staged edit")
    git(primary, "add", "--", "tracked.txt")
    primary_content.write_text("primary worktree edit")
    (primary / "private.txt").write_text("primary untracked")
    common_paths = [primary / ".git/HEAD", primary / ".git/index", primary_content,
                    primary / "private.txt", project / ".git", admin / "gitdir", admin / "commondir"]
    common_before = {path: path.read_bytes() for path in common_paths}
    common_refs = git(primary, "for-each-ref", "--format=%(refname) %(objectname)")
    actions = {}

    def action(case, branch="linked-target", *, writable=True, granted=True, allowed=False, unsaved=False):
        if cases is not None and case not in cases:
            return
        (project / "target_branch").write_text(branch)
        linked_before = {path: path.read_bytes() for path in (admin / "HEAD", admin / "index", tracked, source)}
        result = run(engine, project, "--editor", write=writable, launch_options=options if granted else {})
        marker = (f"VCS_CHECKOUT target={branch} switched={str(allowed).lower()} "
                  f"unsaved={str(unsaved).lower()} preserved=true")
        assert marker in result["output"] and "ERROR:" not in result["output"], (case, result["output"])
        assert "live=0" in result["output"]
        assert all(path.read_bytes() == value for path, value in common_before.items()), case
        assert git(primary, "for-each-ref", "--format=%(refname) %(objectname)") == common_refs, case
        if not allowed:
            assert all(path.read_bytes() == value for path, value in linked_before.items()), case
        actions[case] = {"exit": result["exit"], "switched": allowed, "primary_and_refs_preserved": True,
                         "witness": marker}

    action("no-write-grant", writable=False)
    action("no-worktree-grant", granted=False)
    lock = admin / "index.lock"
    lock.write_text("owned by another process")
    action("linked-index-lock")
    assert lock.read_text() == "owned by another process"
    lock.unlink()
    tracked.write_text("local edit")
    action("dirty-linked-file")
    assert tracked.read_text() == "local edit"
    tracked.write_text("baseline")
    added.write_text("untracked worktree data")
    action("untracked-collision")
    assert added.read_text() == "untracked worktree data"
    with (primary / ".git/info/exclude").open("a") as excludes:
        excludes.write("\nadded.txt\n")
    action("ignored-collision")
    assert added.read_text() == "untracked worktree data"
    added.unlink()
    action("occupied-branch", "parity-main")
    action("nonregular-target", "linked-unsafe")
    assert not (project / "alias").exists()
    (project / "edit_unsaved").touch()
    action("unsaved-buffer", unsaved=True)
    (project / "edit_unsaved").unlink()
    assert git(project, "rev-parse", "HEAD").strip() == initial

    action("different-tree", allowed=True)
    if "different-tree" in actions:
        assert git(project, "rev-parse", "HEAD").strip() == target
        assert git(project, "branch", "--show-current").strip() == "linked-target"
        assert tracked.read_text() == "incoming" and added.read_text() == "incoming file"
    action("switch-back", "linked-topic", allowed=True)
    assert git(project, "rev-parse", "HEAD").strip() == initial
    assert tracked.read_text() == "baseline" and not added.exists()
    return actions

def check_unpopulated_gitlink_checkout(engine, scratch, extension):
    child_source = scratch / "gitlink-switch-source"
    child_source.mkdir()
    git(child_source, "init", "-q", "-b", "child-main")
    (child_source / "asset.txt").write_bytes(b"old child payload\n")
    git(child_source, "add", "asset.txt")
    old = commit(child_source, "-m", "Child starting commit")
    (child_source / "asset.txt").write_bytes(b"new child payload\n")
    new = commit(child_source, "-am", "Child newer commit")
    results = {}
    for case in ("roundtrip", "no-grant", "hidden-content", "existing-admin", "missing-directory",
                 "populated", "changed-declaration", "unmanaged", "added-gitlink"):
        project = scratch / f"gitlink-switch-{case}"
        prepare(project, extension, True)
        git(project, "reset", "--hard", "-q")
        (project / "addons/probe/probe.gd").write_text(CHECKOUT_PROBE)
        path = "modules/child 选"
        child = project / path
        child.mkdir(parents=True)
        sibling = child.parent / "other"
        sibling.mkdir()
        other = sibling / ".unaffected"
        other.write_bytes(b"untouched sibling contents")
        declarations = project / ".gitmodules"
        declarations.write_text(f'[submodule "other"]\n\tpath = modules/other\n\turl = {child_source.as_uri()}\n')
        if case != "unmanaged":
            with declarations.open("a") as stream:
                stream.write(f'[submodule "selected"]\n\tpath = {path}\n\turl = {child_source.as_uri()}\n')
        shared = project / "shared.txt"
        shared.write_text("before checkout")
        git(project, "add", ".gitmodules", "shared.txt")
        git(project, "update-index", "--add", "--cacheinfo", "160000", old, path)
        git(project, "update-index", "--add", "--cacheinfo", "160000", old, "modules/other")
        main = commit(project, "-m", "Record unpopulated gitlinks")
        git(project, "switch", "-qc", "retarget")
        git(project, "update-index", "--cacheinfo", "160000", new, path)
        if case == "added-gitlink":
            git(project, "update-index", "--add", "--cacheinfo", "160000", new, "modules/extra")
        if case == "changed-declaration":
            declarations.write_text(declarations.read_text().replace(f"path = {path}", "path = modules/other-child"))
            git(project, "add", ".gitmodules")
        shared.write_text("after checkout")
        git(project, "add", "--", "shared.txt")
        retarget = commit(project, "-m", "Retarget the selected gitlink and ordinary file")
        git(project, "switch", "--no-recurse-submodules", "-q", "parity-main")

        git(project, "config", "submodule.recurse", "true")
        sentinel = child / ".local"
        admin = project / ".git/modules/selected/config"
        if case == "hidden-content":
            sentinel.write_bytes(b"user hidden file\x00\xff\r\n")
        elif case == "existing-admin":
            admin.parent.mkdir(parents=True)
            admin.write_bytes(b"keep existing administrative data\n")
        elif case == "missing-directory":
            child.rmdir()
        elif case == "populated":
            git(project, "clone", "-q", str(child_source), str(child))
            git(child, "switch", "-q", "--detach", old)

        all_watched = (project / ".git/config", declarations, other, sentinel, admin, child / ".git/HEAD", child / "asset.txt")
        watched = {file: file.read_bytes() if file.exists() else None for file in all_watched}

        def action(target, expected, *, authorized=True):
            index = (project / ".git/index").read_bytes()
            head = (project / ".git/HEAD").read_bytes()
            contents = shared.read_bytes()
            (project / "target_branch").write_text(target)
            options = {"GODOT_KOTLIN_VCS_SWITCH_WORKTREE_ROOT": str(project.resolve())} if authorized else {}
            result = run(engine, project, "--editor", write=True, launch_options=options)
            marker = f"VCS_CHECKOUT target={target} switched={str(expected).lower()} unsaved=false preserved=true"
            method = "switched authorized different tree" if expected else "refused checkout:"
            results[f"{case}-{target}"] = witness(result, marker, method, allocations=2)
            assert watched == {file: file.read_bytes() if file.exists() else None for file in all_watched}, case
            assert not (project / "modules/extra").exists(), case
            if expected:
                assert child.is_dir() and not any(child.iterdir()) and not admin.parent.exists(), case
            else:
                assert (project / ".git/index").read_bytes() == index, case
                assert (project / ".git/HEAD").read_bytes() == head and shared.read_bytes() == contents, case

        action("retarget", case == "roundtrip", authorized=case != "no-grant")
        assert git(project, "rev-parse", "HEAD").strip() == (retarget if case == "roundtrip" else main), case
        assert git(project, "ls-files", "--stage", "--", path).split()[1] == (new if case == "roundtrip" else old)
        if case == "roundtrip":
            assert shared.read_text() == "after checkout"
            action("parity-main", True)
            assert git(project, "rev-parse", "HEAD").strip() == main
            assert git(project, "ls-files", "--stage", "--", path).split()[1] == old
            assert shared.read_text() == "before checkout"
        elif case == "missing-directory":
            assert not child.exists()
        results[f"{case}-retarget"]["submodule_contents_preserved"] = True
    return results



def check_prealigned_gitlink_checkout(engine, scratch, extension, *, embedded_only=False, cases=None):
    source = scratch / "prealigned-source"
    source.mkdir()
    git(source, "init", "-q", "-b", "child-main")
    asset = source / "asset.txt"
    asset.write_bytes(b"old child bytes\x00\r\n")
    git(source, "add", "asset.txt")
    old = commit(source, "-m", "Old child")
    asset.write_bytes(b"new child bytes\xff\r\n")
    target = commit(source, "-am", "New child")

    attached_cases = ("attached-child", "attached-dirty-child", "attached-hidden-child-edit",
                      "attached-different-child-head", "attached-ref-alias", "attached-nested-admin")
    embedded_cases = ("embedded", "embedded-hidden-child-edit", "embedded-alternates", "embedded-admin-alias",
                      "embedded-competing-admin", "embedded-configured-root", "embedded-different-child-head",
                      *(f"embedded-{case}" for case in attached_cases))
    if cases is None:
        cases = embedded_cases if embedded_only else embedded_cases + (
            "prealigned", "no-worktree-grant", "different-child-head", "dirty-child",
            "hidden-child-edit", "ignored-child-file", "gitdir-alias", "worktree-alias",
            "changed-declaration", "dirty-parent", "staged-gitlink", *attached_cases,
        )
    results = {}
    for case in cases:
        embedded = case in embedded_cases
        variant = case.removeprefix("embedded-") if embedded else case
        attached = variant in attached_cases
        hazard = variant.removeprefix("attached-") if attached else variant
        project = scratch / f"prealigned-{case}"
        prepare(project, extension, True)
        git(project, "reset", "--hard", "-q")
        driver = project / "addons/probe/probe.gd"
        driver.write_text(CHECKOUT_PROBE)
        path = "modules/child 选"
        child = project / path
        name = "vendor/engine/terrain" if hazard == "nested-admin" else "selected"
        if embedded:
            child.parent.mkdir()
            git(project, "clone", "--no-hardlinks", "-q", str(source), path)
            git(project, "config", "--file", ".gitmodules", f"submodule.{name}.path", path)
            git(project, "config", "--file", ".gitmodules", f"submodule.{name}.url", source.as_uri())
            git(project, "add", "--", ".gitmodules")
        else:
            git(project, "-c", "protocol.file.allow=always", "submodule", "add", "--name", name,
                source.as_uri(), path)
        git(child, "switch", "-q", "--detach", old)
        git(project, "-c", "advice.addEmbeddedRepo=false", "add", "--", path)
        shared = project / "shared.txt"
        shared.write_bytes(b"parent base")
        git(project, "add", "--", "shared.txt")
        main = commit(project, "-m", "Parent with managed child")
        git(project, "switch", "-qc", "aligned")
        git(project, "update-index", "--cacheinfo", "160000", target, path)
        declarations = project / ".gitmodules"
        if case == "changed-declaration":
            with declarations.open("a") as stream:
                stream.write("\tbranch = other\n")
            git(project, "add", "--", ".gitmodules")
        shared.write_bytes(b"parent incoming")
        git(project, "add", "--", "shared.txt")
        aligned = commit(project, "-m", "Parent points at already checked out child")
        git(project, "switch", "--no-recurse-submodules", "-q", "parity-main")
        git(project, "config", "submodule.recurse", "true")
        git(child, "switch", "-q", "--detach", old if hazard == "different-child-head" else target)
        managed_admin = project / ".git/modules" / name
        marker_file = child / ".git"
        admin = marker_file if embedded else managed_admin
        if attached:
            git(child, "switch", "-qc", "user-branch")
            git(child, "branch", "sibling", old)
        if hazard == "ref-alias":
            git(child, "symbolic-ref", "refs/heads/user-alias", "refs/heads/user-branch")
            git(child, "symbolic-ref", "--no-recurse", "HEAD", "refs/heads/user-alias")
        elif hazard == "dirty-child":
            (child / "asset.txt").write_bytes(b"dirty child bytes\x00\r\n")
        elif hazard == "hidden-child-edit":
            git(child, "update-index", "--assume-unchanged", "--", "asset.txt")
            (child / "asset.txt").write_bytes(b"hidden user edit\x00\r\n")
        elif hazard == "ignored-child-file":
            (admin / "info/exclude").write_text(".preserved\n")
            (child / ".preserved").write_bytes(b"ignored user bytes")
        elif hazard == "gitdir-alias":
            alias = admin.with_name("alias")
            alias.symlink_to("selected", target_is_directory=True)
            marker_file.write_text(marker_file.read_text().replace("/selected", "/alias"))
        elif hazard == "worktree-alias":
            alias = child.with_name("alias")
            alias.symlink_to(child.name, target_is_directory=True)
            git(child, "config", "core.worktree", "../../../modules/alias")
        elif hazard == "dirty-parent":
            shared.write_bytes(b"unsaved ordinary parent bytes\x00")
        elif hazard == "staged-gitlink":
            git(project, "update-index", "--cacheinfo", "160000", target, path)
        elif hazard == "alternates":
            (admin / "objects/info/alternates").write_text(str(source / ".git/objects") + "\n")
        elif hazard == "admin-alias":
            # The alias is a repository layout fixture, not an editor resource.
            alias = child.with_name(".embedded-admin")
            marker_file.rename(alias)
            marker_file.symlink_to(alias, target_is_directory=True)
        elif hazard == "competing-admin":
            managed_admin.mkdir(parents=True)
            (managed_admin / "keep").write_bytes(b"unrelated admin bytes")
        elif hazard == "configured-root":
            alias = child.with_name("alias")
            alias.symlink_to(child.name, target_is_directory=True)
            git(child, "config", "core.worktree", "../../alias")

        def contents(directory):
            return {item.relative_to(directory).as_posix(): item.read_bytes() for item in directory.rglob("*")
                    if item.is_file() and not item.is_symlink()}

        options = {"GODOT_KOTLIN_VCS_SWITCH_WORKTREE_ROOT": str(project.resolve())} if case != "no-worktree-grant" else {}
        expected = case in ("prealigned", "embedded", "attached-child", "embedded-attached-child",
                            "attached-nested-admin", "embedded-attached-nested-admin")
        snapshots = {item: item.read_bytes() for item in (project / ".git/config", declarations)}
        parent_refs = contents(project / ".git/refs")
        child_snapshot, admin_snapshot = contents(child), contents(admin)
        checked_out_ref = git(child, "symbolic-ref", "--no-recurse", "HEAD") if attached else None
        managed_snapshot = contents(managed_admin) if managed_admin.exists() else None
        parent_index = (project / ".git/index").read_bytes()
        parent_bytes = shared.read_bytes()
        (project / "target_branch").write_text("aligned")
        if attached and expected:
            (project / "repeat_checkout").touch()
        result = run(engine, project, "--editor", write=True, launch_options=options)
        mark = f"VCS_CHECKOUT target=aligned switched={str(expected).lower()} unsaved=false preserved=true"
        stage = "switched authorized different tree" if expected else "refused checkout:"
        results[case] = witness(result, mark, stage, allocations=2)
        assert snapshots == {item: item.read_bytes() for item in snapshots}, case
        assert contents(project / ".git/refs") == parent_refs, case
        assert contents(child) == child_snapshot and contents(admin) == admin_snapshot, case
        if attached:
            assert git(child, "symbolic-ref", "--no-recurse", "HEAD") == checked_out_ref, case
            assert git(child, "rev-parse", "--verify", "refs/heads/sibling").strip() == old, case
            assert not list(admin.rglob("*.lock")), case
            if expected:
                assert "VCS_CHECKOUT_REPEAT switched=true" in result["output"], case
                assert git(child, "rev-parse", "--verify", "refs/heads/user-branch").strip() == target, case
        assert (contents(managed_admin) if managed_admin.exists() else None) == managed_snapshot, case
        assert git(project, "rev-parse", "HEAD").strip() == (aligned if expected else main), case
        if expected:
            assert shared.read_bytes() == b"parent incoming"
            assert git(project, "ls-files", "--stage", "--", path).split()[1] == target
            assert git(project, "status", "--porcelain=v1", "--untracked-files=no", "--ignore-submodules=none") == ""
            if embedded:
                assert marker_file.is_dir() and not marker_file.is_symlink()
                assert not (project / ".git/modules").exists()
        else:
            assert shared.read_bytes() == parent_bytes
            assert (project / ".git/index").read_bytes() == parent_index
        results[case]["child_checkout_and_metadata_unchanged"] = True
        if attached:
            results[case]["child_named_ref_unchanged"] = True
    return results


def tls_server_identity(scratch, host, san):
    cert = scratch / "ca.pem"
    key = scratch / "key.pem"
    conf = scratch / "openssl.cnf"
    conf.write_text("[req]\ndistinguished_name=dn\nx509_extensions=extensions\nprompt=no\n"
                    f"[dn]\nCN={host}\n[extensions]\nsubjectAltName={san}\n"
                    "basicConstraints=critical,CA:TRUE\nkeyUsage=critical,digitalSignature,keyEncipherment,keyCertSign\n")
    subprocess.run(["/usr/bin/openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "1",
                    "-config", str(conf), "-keyout", str(key), "-out", str(cert)],
                   check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return cert, key


@contextmanager
def https_backend(scratch, token, host, *, zone=None, first_authenticated=None, proxy_header_presence=None):
    cert, key = tls_server_identity(scratch, host, f"IP:{host},DNS:godot-origin.invalid")
    backend = Path(subprocess.check_output(["/usr/bin/git", "--exec-path"], text=True).strip()) / "git-http-backend"
    requests = []
    callback = first_authenticated
    authorization = "Basic " + base64.b64encode(f"parity:{token}".encode()).decode()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            self.dispatch()

        def do_POST(self):
            self.dispatch()

        def dispatch(self):
            nonlocal callback
            if proxy_header_presence is not None:
                proxy_header_presence.append("Proxy-Authorization" in self.headers)
            parsed = urlsplit(self.path)
            if parsed.path.startswith("/redirect.git/"):
                requests.append(("redirect", self.command))
                self.send_response(302)
                self.send_header("Location", self.path.replace("/redirect.git/", "/authorized.git/", 1))
                self.end_headers()
                return
            if not parsed.path.startswith("/authorized.git/"):
                self.send_error(404)
                return
            if not secrets.compare_digest(self.headers.get("Authorization", ""), authorization):
                requests.append(("authentication_required", self.command))
                self.send_response(401)
                self.send_header("WWW-Authenticate", 'Basic realm="VCS parity"')
                self.end_headers()
                return
            requests.append(("authenticated", self.command))
            if callback is not None:
                action, callback = callback, None
                action()
            length = int(self.headers.get("Content-Length", 0))
            env = {"PATH": "/usr/bin:/bin", "LC_ALL": "C", "GIT_CONFIG_NOSYSTEM": "1",
                   "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_PROJECT_ROOT": str(scratch),
                   "GIT_HTTP_EXPORT_ALL": "1", "PATH_INFO": parsed.path, "QUERY_STRING": parsed.query,
                   "REQUEST_METHOD": self.command, "REMOTE_USER": "parity", "CONTENT_LENGTH": str(length),
                   "CONTENT_TYPE": self.headers.get("Content-Type", ""),
                   "HTTP_GIT_PROTOCOL": self.headers.get("Git-Protocol", "")}
            output = subprocess.check_output([backend], env=env, input=self.rfile.read(length), timeout=15)
            header, body = output.split(b"\r\n\r\n", 1)
            status = 200
            headers = []
            for row in header.decode("latin-1").splitlines():
                name, value = row.split(":", 1)
                if name.lower() == "status":
                    status = int(value.split()[0])
                else:
                    headers.append((name, value.strip()))
            self.send_response(status)
            for name, value in headers:
                self.send_header(name, value)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    class LoopbackServer(ThreadingHTTPServer):
        address_family = socket.AF_INET6 if ":" in host else socket.AF_INET

    address = (host, 0, 0, socket.if_nametoindex(zone)) if zone else (host, 0)
    server = LoopbackServer(address, Handler)
    tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    tls.load_cert_chain(cert, key)
    server.socket = tls.wrap_socket(server.socket, server_side=True)
    thread = Thread(target=server.serve_forever)
    thread.start()
    try:
        literal = f"{host}%25{zone}" if zone else host
        authority = f"[{literal}]" if ":" in host else host
        yield f"https://{authority}:{server.server_port}", cert, requests
    finally:
        server.shutdown()
        server.server_close()
        thread.join()


def relay(client, upstream):
    client.settimeout(10)
    sockets = (client, upstream)
    while True:
        ready = ([client] if isinstance(client, ssl.SSLSocket) and client.pending()
                 else select.select(sockets, (), (), 10)[0])
        if not ready:
            return
        for source in ready:
            data = source.recv(16384)
            if not data:
                return
            peer = upstream if source is client else client
            peer.sendall(data)


@contextmanager
def socks_proxy(origin, *, resolve_at_proxy=True, socket_path=None, credentials=None, bind_host=None, zone=None,
                same_host_only=False, credential_matches=None):
    target = urlsplit(origin)
    listening_host = bind_host or target.hostname
    requests = []
    connections = []
    expected_host = "godot-origin.invalid" if resolve_at_proxy else target.hostname
    scheme = "socks5h" if resolve_at_proxy else "socks5"

    class Handler(StreamRequestHandler):
        def handle(self):
            connections.append(True)
            self.connection.settimeout(10)
            header = self.rfile.read(2)
            if len(header) != 2:
                return
            version, count = header
            methods = self.rfile.read(count)
            method = 0 if credentials is None else 2
            if version != 5 or method not in methods:
                self.wfile.write(b"\x05\xff")
                return
            self.wfile.write(bytes((5, method)))
            if credentials is not None:
                auth = self.rfile.read(2)
                if len(auth) != 2 or auth[0] != 1:
                    return
                user = self.rfile.read(auth[1])
                size = self.rfile.read(1)
                if not size:
                    return
                password = self.rfile.read(size[0])
                valid_user = secrets.compare_digest(user, credentials[0])
                valid_password = secrets.compare_digest(password, credentials[1])
                if credential_matches is not None:
                    credential_matches.append(valid_user and valid_password)
                self.wfile.write(bytes((1, 0 if valid_user and valid_password else 1)))
                if not (valid_user and valid_password):
                    return
            command = self.rfile.read(4)
            if len(command) != 4 or command[:3] != b"\x05\x01\x00":
                return
            address_type = command[3]
            if resolve_at_proxy and address_type == 3:
                size = self.rfile.read(1)
                if not size:
                    return
                host = self.rfile.read(size[0]).decode("ascii")
            elif not resolve_at_proxy and address_type in (1, 4):
                family = socket.AF_INET if address_type == 1 else socket.AF_INET6
                size = 4 if address_type == 1 else 16
                address = self.rfile.read(size)
                if len(address) != size:
                    return
                host = socket.inet_ntop(family, address)
            else:
                self.wfile.write(b"\x05\x08\x00\x01" + bytes(6))
                return
            port = int.from_bytes(self.rfile.read(2), "big")
            requests.append((host, port))
            if (host, port) != (expected_host, target.port):
                self.wfile.write(b"\x05\x02\x00\x01" + bytes(6))
                return
            with socket.create_connection((target.hostname, target.port), timeout=10) as upstream:
                self.wfile.write(b"\x05\x00\x00\x01" + bytes(6))
                try:
                    relay(self.connection, upstream)
                except ConnectionResetError:
                    # Git can reset a tunnel after the expected origin-certificate refusal.
                    pass

    class LocalServer(ThreadingTCPServer):
        address_family = socket.AF_INET6 if ":" in listening_host else socket.AF_INET

        def verify_request(self, request, client_address):
            return not same_host_only or client_address[0] == listening_host

    address = (listening_host, 0, 0, socket.if_nametoindex(zone)) if zone else (listening_host, 0)
    server = (ThreadingUnixStreamServer(str(socket_path), Handler) if socket_path is not None
              else LocalServer(address, Handler))
    with server:
        thread = Thread(target=server.serve_forever)
        thread.start()
        try:
            if socket_path is not None:
                authority = f"localhost{socket_path}"
            else:
                authority = listening_host
                if server.address_family == socket.AF_INET6:
                    authority = f"[{authority}%25{zone}]" if zone else f"[{authority}]"
                authority += f":{server.server_address[1]}"
            yield f"{scheme}://{authority}", requests, connections
        finally:
            server.shutdown()
            thread.join()


@contextmanager
def https_connect_proxy(origin, *, certificate=None, key=None, authenticate=None, challenge=None,
                        bind_host=None, zone=None, header_presence=None):
    target = urlsplit(origin)
    host = bind_host or target.hostname
    requests = []

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *args):
            pass

        def do_CONNECT(self):
            requests.append(self.path)
            if header_presence is not None:
                header_presence.append(("Authorization" in self.headers, "Proxy-Authorization" in self.headers))
            if self.path != target.netloc:
                self.send_error(403)
                return
            if authenticate and not authenticate(self.headers.get("Proxy-Authorization", ""), self.path):
                self.send_response(407)
                self.send_header("Proxy-Authenticate", challenge)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            self.close_connection = True
            with socket.create_connection((target.hostname, target.port), timeout=10) as upstream:
                self.send_response(200)
                self.end_headers()
                try:
                    relay(self.connection, upstream)
                except ConnectionResetError:
                    # Git can reset the tunnel when origin TLS verification fails.
                    pass

    class LoopbackServer(ThreadingHTTPServer):
        address_family = socket.AF_INET6 if ":" in host else socket.AF_INET

    address = (host, 0, 0, socket.if_nametoindex(zone)) if zone else (host, 0)
    server = LoopbackServer(address, Handler)
    if certificate is not None:
        tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        tls.load_cert_chain(certificate, key)
        server.socket = tls.wrap_socket(server.socket, server_side=True)
    thread = Thread(target=server.serve_forever)
    thread.start()
    try:
        literal = f"{host}%25{zone}" if zone else host
        authority = f"[{literal}]" if ":" in host else host
        scheme = "https" if certificate is not None else "http"
        yield f"{scheme}://{authority}:{server.server_port}", requests
    finally:
        server.shutdown()
        server.server_close()
        thread.join()


def digest_proxy_auth(user, password, nonce):
    realm = "VCS proxy parity"
    challenge = f'Digest realm="{realm}", nonce="{nonce}", algorithm=SHA-256, qop="auth"'

    def digest(value):
        return hashlib.sha256(value.encode("ascii")).hexdigest()

    def verify(header, target):
        if not header.startswith("Digest "):
            return False
        try:
            fields = parse_keqv_list(parse_http_list(header.removeprefix("Digest ")))
        except ValueError:
            return False
        if any(fields.get(name) != value for name, value in
               (("username", user), ("realm", realm), ("nonce", nonce), ("uri", target), ("qop", "auth"))):
            return False
        if not fields.get("nc") or not fields.get("cnonce"):
            return False
        identity = digest(f"{user}:{realm}:{password}")
        request = digest(f"CONNECT:{target}")
        response = digest(f"{identity}:{nonce}:{fields['nc']}:{fields['cnonce']}:auth:{request}")
        return secrets.compare_digest(response, fields.get("response", ""))

    return verify, challenge


def check_https(engine, scratch, extension, *, host="127.0.0.1", credential_scope_only=False,
                mapped_socks_only=False):
    scratch.mkdir(exist_ok=True)
    (scratch / "home").mkdir(exist_ok=True)
    project = scratch / "https-client"
    bare = scratch / "authorized.git"
    branch = "refs/heads/parity-main"
    tracking = "refs/remotes/transfer/parity-main"
    git(scratch, "init", "--bare", "-q", str(bare))
    git(bare, "config", "http.receivepack", "true")
    prepare(project, extension, True)
    (project / "addons/probe/probe.gd").write_text(TRANSPORT_PROBE)
    git(project, "reset", "--hard", "-q")
    original = git(project, "rev-parse", branch).strip()
    index = (project / ".git/index").read_bytes()
    token = secrets.token_hex(20)
    proxy_token = secrets.token_hex(20)
    helper = scratch / "test-credential-helper"
    cases = {}
    with https_backend(scratch, token, host) as (origin, ca, requests):
        url = f"{origin}/authorized.git"
        scope_log = scratch / "origin-helper-scope"
        helper.write_text(
            '#!/bin/sh\n[ "$1" = get ] || exit 0\n'
            # Inspect the effective Git configuration inherited by the real helper.
            # No alternate endpoint is contacted and the trace contains only booleans.
            f'for url in "{url}" "{origin}/sibling.git" "https://unused.invalid/authorized.git"; do\n'
            '  active=$(/usr/bin/git config --get-urlmatch credential.helper "$url")\n'
            f'  if [ "$active" = "$0" ]; then echo enabled; else echo disabled; fi >> "{scope_log}"\n'
            'done\n'
            f'printf "username=parity\\npassword={token}\\n"\n'
        )
        helper.chmod(0o700)
        git(project, "config", "remote.transfer.url", url)
        url_option = "GODOT_KOTLIN_VCS_HTTPS_REMOTE_URL"
        ca_option = "GODOT_KOTLIN_VCS_HTTPS_CA_FILE"
        helper_option = "GODOT_KOTLIN_VCS_HTTPS_HELPER"
        valid = {url_option: url, ca_option: str(ca.resolve()), helper_option: str(helper.resolve())}

        def action(case, label, expected, options=valid):
            (project / "transport_action").write_text(label)
            result = run(engine, project, "--editor", write=True, launch_options=options)
            assert token not in result["output"] and proxy_token not in result["output"]
            cases[case] = witness(result, f"VCS_TRANSPORT action={label} invoked=true", expected)
            assert (project / ".git/index").read_bytes() == index
            assert (project / "shared.txt").read_text() == "baseline"

        if mapped_socks_only:
            git(project, "push", "-q", str(bare), f"{branch}:{branch}")
            git(project, "update-ref", tracking, original)
            peer = scratch / "mapped-socks-peer"
            git(scratch, "clone", "-q", "-b", "parity-main", str(bare), str(peer))
            proxy_key = "GODOT_KOTLIN_VCS_HTTPS_PROXY"
            proxy_user = "GODOT_KOTLIN_VCS_HTTPS_PROXY_USER"
            proxy_helper_option = "GODOT_KOTLIN_VCS_HTTPS_PROXY_HELPER"
            proxy_auth_option = "GODOT_KOTLIN_VCS_HTTPS_PROXY_AUTH_METHOD"
            proxy_helper = scratch / "mapped-proxy-helper"
            calls = scratch / "mapped-proxy-calls"
            origin_calls = scratch / "mapped-origin-calls"
            for at_proxy in (True, False):
                remote_port = urlsplit(origin).port
                target = "godot-origin.invalid" if at_proxy else "127.0.0.1"
                url = f"https://{target}:{remote_port}/authorized.git"
                git(project, "config", "remote.transfer.url", url)
                origin_calls.unlink(missing_ok=True)
                helper.write_text(
                    '#!/bin/sh\n[ "$1" = get ] || exit 0\nrequest=$(cat)\n'
                    f'printf "%s\\n" "$request" >> "{origin_calls}"\n'
                    'printf "%s\\n" "$request" | /usr/bin/grep -Fx "protocol=https" >/dev/null || exit 0\n'
                    f'printf "%s\\n" "$request" | /usr/bin/grep -Fx "host={target}:{remote_port}" >/dev/null || exit 0\n'
                    'printf "%s\\n" "$request" | /usr/bin/grep -Fx "path=authorized.git" >/dev/null || exit 0\n'
                    f'printf "username=parity\\npassword={token}\\n"\n'
                )
                helper.chmod(0o700)
                with socks_proxy(origin, resolve_at_proxy=at_proxy, bind_host="127.0.0.1", same_host_only=True,
                                 credentials=(b"proxy-test", proxy_token.encode())) as (listener, tunnels, connections):
                    scheme = urlsplit(listener).scheme
                    port = urlsplit(listener).port
                    authority = f"[::ffff:127.0.0.1]:{port}"
                    proxy = f"{scheme}://{authority}"
                    options = {**valid, url_option: url, proxy_key: proxy}
                    granted = {**options, proxy_user: "proxy-test", proxy_helper_option: str(proxy_helper)}

                    def write_helper(password):
                        proxy_helper.write_text(
                            '#!/bin/sh\n[ "$1" = get ] || exit 0\nrequest=$(cat)\n'
                            f'printf "%s\\n" "$request" >> "{calls}"\n'
                            f'printf "%s\\n" "$request" | /usr/bin/grep -Fx "protocol={scheme}" >/dev/null || exit 0\n'
                            f'printf "%s\\n" "$request" | /usr/bin/grep -Fx "host={authority}" >/dev/null || exit 0\n'
                            'printf "%s\\n" "$request" | /usr/bin/grep -Fx "username=proxy-test" >/dev/null || exit 0\n'
                            f'printf "username=proxy-test\\npassword={password}\\n"\n'
                        )
                        proxy_helper.chmod(0o700)

                    previous_refs = git(project, "show-ref", "--head")
                    backend_before = len(requests)
                    calls.unlink(missing_ok=True)
                    write_helper("incorrect")
                    if at_proxy:
                        refused = {
                            "mapped-other-loopback": {proxy_key: proxy.replace("127.0.0.1", "127.0.0.2")},
                            "alternate-hextet": {proxy_key: proxy.replace("127.0.0.1", "7f00:1")},
                            "embedded-user": {proxy_key: proxy.replace("://", "://proxy-test@")},
                            "http": {proxy_key: f"http://{authority}"},
                            "wrong-http-method": {proxy_auth_option: "basic"},
                            "invalid-port": {proxy_key: f"{scheme}://[::ffff:127.0.0.1]:65536"},
                        }
                        for name, overrides in refused.items():
                            action(f"{scheme}-{name}-refused", "Fetch", "refused fetch:", {**granted, **overrides})
                        action(f"{scheme}-missing-helper-refused", "Fetch", "refused fetch:",
                               {**options, proxy_user: "proxy-test"})
                        assert not connections and not calls.exists() and len(requests) == backend_before
                        action(f"{scheme}-missing-credentials-refused", "Fetch", "refused fetch:", options)
                        assert connections and not tunnels and not calls.exists()
                    action(f"{scheme}-wrong-credentials-refused", "Fetch", "refused fetch:", granted)
                    assert calls.exists() and connections and not tunnels and len(requests) == backend_before
                    assert git(project, "show-ref", "--head") == previous_refs
                    write_helper(proxy_token)
                    head_before = git(project, "rev-parse", branch).strip()
                    latest = commit(peer, "--allow-empty", "-m", f"Through mapped {scheme}")
                    git(peer, "push", "-q", "origin", "parity-main")
                    label = "Fetch" if at_proxy else "Pull"
                    marker = "fetched authorized HTTPS branch" if at_proxy else "pulled authorized same-tree fast-forward"
                    action(f"mapped-{scheme}-{label.lower()}", label, marker, granted)
                    assert set(tunnels) == {(target, remote_port)}
                    assert any(kind == "authenticated" for kind, _ in requests[backend_before:])
                    assert git(project, "rev-parse", tracking).strip() == latest
                    assert git(project, "rev-parse", branch).strip() == (head_before if at_proxy else latest)
                    for key, expected in (("protocol", scheme), ("host", authority), ("username", "proxy-test")):
                        observed = {line for line in calls.read_text().splitlines() if line.startswith(key + "=")}
                        assert observed == {f"{key}={expected}"}, observed
                    tunnel_count, backend_count = len(tunnels), len(requests)
                    action(f"{scheme}-untrusted-origin-refused", "Fetch", "refused fetch:",
                           {key: value for key, value in granted.items() if key != ca_option})
                    assert len(tunnels) > tunnel_count and len(requests) == backend_count
                    assert git(project, "rev-parse", tracking).strip() == latest
                    for key, expected in (("protocol", "https"), ("host", f"{target}:{remote_port}"), ("path", "authorized.git")):
                        observed = {line for line in origin_calls.read_text().splitlines() if line.startswith(key + "=")}
                        assert observed == {f"{key}={expected}"}, observed
            return cases

        action("unauthorized-url", "Push", "refused push:", {**valid, url_option: url + "-wrong"})
        assert not requests
        if ":" in host:
            alternate = url.replace("[::1]", "[0:0:0:0:0:0:0:1]")
            action("alternate-address-refused", "Push", "refused push:", {**valid, url_option: alternate})
            assert not requests
        action("unknown-ca", "Push", "refused push:", {url_option: url, helper_option: valid[helper_option]})
        assert not requests
        action("no-credential-helper", "Push", "refused push:", {url_option: url, ca_option: valid[ca_option]})
        assert requests and all(kind == "authentication_required" for kind, _ in requests)
        git(project, "config", "http.sslVerify", "false")
        before = len(requests)
        action("project-http-config-refused", "Push", "refused push:")
        assert len(requests) == before
        git(project, "config", "--remove-section", "http")
        redirect = f"{origin}/redirect.git"
        git(project, "config", "remote.transfer.url", redirect)
        action("redirect-refused", "Push", "refused push:", {**valid, url_option: redirect})
        assert requests[before:] == [("redirect", "GET")]
        assert git(bare, "for-each-ref", "--format=%(refname)") == ""
        git(project, "config", "remote.transfer.url", url)

        action("https-push", "Push", "pushed authorized HTTPS branch")
        assert git(bare, "rev-parse", branch).strip() == original
        action("https-fetch", "Fetch", "fetched authorized HTTPS branch")
        assert git(project, "rev-parse", tracking).strip() == original
        peer = scratch / "https-peer"
        git(scratch, "clone", "-q", "--branch", "parity-main", str(bare), str(peer))
        same = commit(peer, "--allow-empty", "-m", "Same tree upstream")
        git(peer, "push", "-q", "origin", "parity-main")
        action("https-pull", "Pull", "pulled authorized same-tree fast-forward")
        assert git(project, "rev-parse", branch).strip() == same
        assert git(project, "rev-parse", tracking).strip() == same
        assert ("authenticated", "POST") in requests
        proxy_key = "GODOT_KOTLIN_VCS_HTTPS_PROXY"
        with https_connect_proxy(origin) as (proxy, tunnels):
            forbidden = "http://127.0.0.2:" + proxy.rsplit(":", 1)[-1]
            for label, invalid in (("proxy-credentials-refused", proxy.replace("://", "://user@")),
                                   ("proxy-unapproved-address-refused", forbidden)):
                before = len(requests)
                action(label, "Fetch", "refused fetch:", {**valid, proxy_key: invalid})
                assert len(requests) == before and not tunnels
            before = len(requests)
            action("proxy-untrusted-ca-refused", "Fetch", "refused fetch:",
                   {url_option: url, helper_option: valid[helper_option], proxy_key: proxy})
            assert tunnels == [urlsplit(origin).netloc] and len(requests) == before
            action("proxy-fetch", "Fetch", "fetched authorized HTTPS branch", {**valid, proxy_key: proxy})
            assert len(tunnels) > 1 and all(value == urlsplit(origin).netloc for value in tunnels)
            assert any(kind == "authenticated" for kind, _ in requests[before:])
            assert git(project, "rev-parse", tracking).strip() == same
        scope_rows = scope_log.read_text().splitlines()
        assert scope_rows and scope_rows == ["enabled", "disabled", "disabled"] * (len(scope_rows) // 3), scope_rows
        cases["origin-helper-scope"] = {"positive": "granted repository", "refused": ["sibling path", "other host"],
                                       "verified_helper_calls": len(scope_rows) // 3}
        if credential_scope_only:
            return cases
        verify_digest, digest_challenge = digest_proxy_auth("proxy-test", proxy_token, secrets.token_hex(16))
        proxy_auth_key = "GODOT_KOTLIN_VCS_HTTPS_PROXY_AUTH_METHOD"
        digest_helper = scratch / "loopback-digest-helper"
        digest_calls = scratch / "loopback-digest-helper-calls"
        auth_headers = []

        def authenticate_digest(header, destination):
            auth_headers.append(header)
            return verify_digest(header, destination)

        with https_connect_proxy(origin, authenticate=authenticate_digest, challenge=digest_challenge) as (proxy, tunnels):
            authority = urlsplit(proxy).netloc

            def write_digest_helper(password):
                digest_helper.write_text(
                    '#!/bin/sh\n'
                    '[ "$1" = get ] || exit 0\n'
                    'request=$(cat)\n'
                    f'printf "%s\n" "$request" >> "{digest_calls}"\n'
                    'printf "%s\n" "$request" | /usr/bin/grep -Fx "protocol=http" >/dev/null || exit 0\n'
                    f'printf "%s\n" "$request" | /usr/bin/grep -Fx "host={authority}" >/dev/null || exit 0\n'
                    'printf "%s\n" "$request" | /usr/bin/grep -Fx "username=proxy-test" >/dev/null || exit 0\n'
                    f'printf "username=proxy-test\npassword={password}\n"\n'
                )
                digest_helper.chmod(0o700)

            credentials = {**valid, proxy_key: proxy,
                           "GODOT_KOTLIN_VCS_HTTPS_PROXY_USER": "proxy-test",
                           "GODOT_KOTLIN_VCS_HTTPS_PROXY_HELPER": str(digest_helper)}
            digest_options = {**credentials, proxy_auth_key: "digest"}
            write_digest_helper("wrong-password")
            before = len(requests)
            action("http-digest-implicit-method-refused", "Fetch", "refused fetch:", credentials)
            action("http-digest-basic-refused", "Fetch", "refused fetch:", {**credentials, proxy_auth_key: "basic"})
            assert not tunnels and not digest_calls.exists()
            action("http-digest-wrong-password-refused", "Fetch", "refused fetch:", digest_options)
            wrong_called = digest_calls.is_file()
            assert len(requests) == before
            write_digest_helper(proxy_token)
            latest = commit(peer, "--allow-empty", "-m", "Same tree through loopback HTTP Digest")
            git(peer, "push", "-q", "origin", "parity-main")
            action("http-digest-fetch", "Fetch", "fetched authorized HTTPS branch", digest_options)
            assert wrong_called and any(header.startswith("Digest ") for header in auth_headers)
            assert all(not header or header.startswith("Digest ") for header in auth_headers)
            assert all(proxy_token not in header for header in auth_headers)
            observed = digest_calls.read_text().splitlines()
            for key, expected in (("protocol", "http"), ("host", authority), ("username", "proxy-test")):
                assert {line for line in observed if line.startswith(key + "=")} == {key + "=" + expected}
            assert set(tunnels) == {urlsplit(origin).netloc}
            assert any(kind == "authenticated" for kind, _ in requests[before:])
            assert git(project, "rev-parse", tracking).strip() == latest
            assert git(project, "rev-parse", branch).strip() == same
            action("http-digest-pull", "Pull", "pulled authorized same-tree fast-forward", digest_options)
            assert git(project, "rev-parse", branch).strip() == latest
            same = latest
            contacts, before = len(tunnels), len(requests)
            action("http-digest-untrusted-origin-refused", "Fetch", "refused fetch:",
                   {key: value for key, value in digest_options.items() if key != ca_option})
            assert len(tunnels) > contacts and len(requests) == before
            assert git(project, "rev-parse", tracking).strip() == latest
        named_url = f"https://godot-origin.invalid:{urlsplit(origin).port}/authorized.git"
        git(project, "config", "remote.transfer.url", named_url)
        with socks_proxy(origin) as (proxy, tunnels, connections):
            options = {**valid, url_option: named_url, proxy_key: proxy}
            before = len(requests)
            refused = {
                "socks5h-credentials-refused": {proxy_key: proxy.replace("://", "://user@")},
                "socks5h-unapproved-address-refused": {proxy_key: f"socks5h://127.0.0.2:{urlsplit(proxy).port}"},
                "socks4a-scheme-refused": {proxy_key: proxy.replace("socks5h:", "socks4a:")},
                "socks5h-proxy-auth-refused": {"GODOT_KOTLIN_VCS_HTTPS_PROXY_AUTH_METHOD": "basic"},
                "socks5h-proxy-ca-refused": {"GODOT_KOTLIN_VCS_HTTPS_PROXY_CA_FILE": str(ca)},
            }
            for case, override in refused.items():
                action(case, "Fetch", "refused fetch:", {**options, **override})
            assert not connections and not tunnels and len(requests) == before
            fresh = commit(peer, "--allow-empty", "-m", "Same tree through SOCKS")
            git(peer, "push", "-q", "origin", "parity-main")
            action("socks5h-fetch", "Fetch", "fetched authorized HTTPS branch", options)
            assert len(tunnels) > 1 and set(tunnels) == {("godot-origin.invalid", urlsplit(origin).port)}
            assert any(kind == "authenticated" for kind, _ in requests[before:])
            assert git(project, "rev-parse", tracking).strip() == fresh
            assert git(project, "rev-parse", branch).strip() == same
            same = fresh
            before = len(requests)
            established = len(tunnels)
            action("socks5h-untrusted-origin-refused", "Fetch", "refused fetch:",
                   {name: value for name, value in options.items() if name != ca_option})
            assert len(tunnels) > established and len(requests) == before
        git(project, "config", "remote.transfer.url", url)
        with socks_proxy(origin, resolve_at_proxy=False) as (proxy, tunnels, connections):
            options = {**valid, proxy_key: proxy}
            remote_port = urlsplit(origin).port
            before = len(requests)
            action("socks5-path-refused", "Fetch", "refused fetch:", {**options, proxy_key: proxy + "/proxy.sock"})
            assert not connections and len(requests) == before
            action("socks5-fetch", "Fetch", "fetched authorized HTTPS branch", options)
            assert git(project, "rev-parse", tracking).strip() == same
            assert git(project, "rev-parse", branch).strip() != same
            action("socks5-pull", "Pull", "pulled authorized same-tree fast-forward", options)
            assert git(project, "rev-parse", branch).strip() == same
            assert git(project, "rev-parse", tracking).strip() == same
            assert len(tunnels) > 1 and set(tunnels) == {(host, remote_port)}
            assert any(kind == "authenticated" for kind, _ in requests[before:])
            before = len(requests)
            established = len(tunnels)
            action("socks5-untrusted-origin-refused", "Fetch", "refused fetch:",
                   {name: value for name, value in options.items() if name != ca_option})
            assert len(tunnels) > established and len(requests) == before
            assert git(project, "rev-parse", tracking).strip() == same
        tcp_helper = scratch / "tcp-socks-helper"
        tcp_calls = scratch / "tcp-socks-helper-calls"
        proxy_user = "GODOT_KOTLIN_VCS_HTTPS_PROXY_USER"
        proxy_helper_option = "GODOT_KOTLIN_VCS_HTTPS_PROXY_HELPER"
        auth_proxies = [(None, None, True), (None, None, False)]
        if host == "127.0.0.1":
            auth_proxies += [("fe80::1", "lo0", True), ("fe80::1", "lo0", False)]
        for bind_host, zone, resolve_at_proxy in auth_proxies:
            destination = named_url if resolve_at_proxy else url
            git(project, "config", "remote.transfer.url", destination)
            with socks_proxy(origin, resolve_at_proxy=resolve_at_proxy, bind_host=bind_host, zone=zone,
                             credentials=(b"proxy-test", proxy_token.encode())) as (proxy, tunnels, connections):
                parts = urlsplit(proxy)
                scheme, authority = parts.scheme, parts.netloc.replace("%25", "%")
                case = f"{'scoped' if zone else 'tcp'}-{scheme}-auth"
                options = {**valid, url_option: destination, proxy_key: proxy}
                granted = {**options, proxy_user: "proxy-test", proxy_helper_option: str(tcp_helper)}

                def write_tcp_helper(secret):
                    tcp_helper.write_text(
                        '#!/bin/sh\n'
                        '[ "$1" = get ] || exit 0\n'
                        'request=$(cat)\n'
                        f'printf "%s\\n" "$request" >> "{tcp_calls}"\n'
                        f'printf "%s\\n" "$request" | /usr/bin/grep -Fx "protocol={scheme}" >/dev/null || exit 0\n'
                        f'printf "%s\\n" "$request" | /usr/bin/grep -Fx "host={authority}" >/dev/null || exit 0\n'
                        'printf "%s\\n" "$request" | /usr/bin/grep -Fx "username=proxy-test" >/dev/null || exit 0\n'
                        f'printf "username=proxy-test\\npassword={secret}\\n"\n'
                    )
                    tcp_helper.chmod(0o700)

                before = len(requests)
                tcp_calls.unlink(missing_ok=True)
                write_tcp_helper("incorrect")
                if resolve_at_proxy:
                    if zone:
                        action(f"{case}-http-method-refused", "Fetch", "refused fetch:",
                               {**granted, "GODOT_KOTLIN_VCS_HTTPS_PROXY_AUTH_METHOD": "basic"})
                        action(f"{case}-raw-zone-refused", "Fetch", "refused fetch:",
                               {**granted, proxy_key: proxy.replace("%25", "%")})
                    else:
                        action("tcp-http-auth-refused", "Fetch", "refused fetch:",
                               {**granted, proxy_key: f"http://{authority}"})
                    action(f"{case}-missing-helper-refused", "Fetch", "refused fetch:",
                           {**options, proxy_user: "proxy-test"})
                    assert not connections and not tcp_calls.exists()
                    action(f"{case}-missing-refused", "Fetch", "refused fetch:", options)
                    assert connections and not tunnels and len(requests) == before
                    action(f"{case}-wrong-refused", "Fetch", "refused fetch:", granted)
                    wrong_helper_called = tcp_calls.is_file()
                    assert not tunnels and len(requests) == before
                    assert git(project, "rev-parse", tracking).strip() == same
                write_tcp_helper(proxy_token)
                previous_branch = git(project, "rev-parse", branch).strip()
                latest = commit(peer, "--allow-empty", "-m", f"Same tree through authenticated {scheme}")
                git(peer, "push", "-q", "origin", "parity-main")
                if resolve_at_proxy:
                    action(f"{case}-fetch", "Fetch", "fetched authorized HTTPS branch", granted)
                    assert wrong_helper_called
                else:
                    action(f"{case}-pull", "Pull", "pulled authorized same-tree fast-forward", granted)
                target_host = "godot-origin.invalid" if resolve_at_proxy else host
                assert set(tunnels) == {(target_host, urlsplit(origin).port)}
                assert any(kind == "authenticated" for kind, _ in requests[before:])
                assert git(project, "rev-parse", tracking).strip() == latest
                assert git(project, "rev-parse", branch).strip() == (previous_branch if resolve_at_proxy else latest)
                observed = tcp_calls.read_text().splitlines()
                for key, expected in (("protocol", scheme), ("host", authority), ("username", "proxy-test")):
                    assert {line for line in observed if line.startswith(key + "=")} == {key + "=" + expected}
                same = latest
        git(project, "config", "remote.transfer.url", url)
        if host == "127.0.0.1":
            with tempfile.TemporaryDirectory(prefix="godot-socks-", dir="/private/tmp") as directory:
                socket_dir = Path(directory)
                socket_path = socket_dir / "p.sock"
                with socks_proxy(origin, resolve_at_proxy=False, socket_path=socket_path) as (proxy, tunnels, connections):
                    options = {**valid, proxy_key: proxy}
                    before = len(requests)
                    alias = socket_dir / "alias.sock"
                    alias.symlink_to(socket_path)
                    regular = socket_dir / "regular"
                    regular.touch()
                    for case, path in (("symlink", alias), ("regular-file", regular)):
                        action(f"unix-socks5-{case}-refused", "Fetch", "refused fetch:",
                               {**options, proxy_key: f"socks5://localhost{path}"})
                    socket_dir.chmod(0o755)
                    try:
                        action("unix-socks5-public-parent-refused", "Fetch", "refused fetch:", options)
                    finally:
                        socket_dir.chmod(0o700)
                    assert not connections and len(requests) == before
                    latest = commit(peer, "--allow-empty", "-m", "Same tree through a SOCKS socket")
                    git(peer, "push", "-q", "origin", "parity-main")
                    action("unix-socks5-fetch", "Fetch", "fetched authorized HTTPS branch", options)
                    assert git(project, "rev-parse", tracking).strip() == latest
                    assert git(project, "rev-parse", branch).strip() == same
                    assert set(tunnels) == {(host, urlsplit(origin).port)}
                    assert any(kind == "authenticated" for kind, _ in requests[before:])
                    same = latest
                    before = len(requests)
                    established = len(tunnels)
                    action("unix-socks5-untrusted-origin-refused", "Fetch", "refused fetch:",
                           {name: value for name, value in options.items() if name != ca_option})
                    assert len(tunnels) > established and len(requests) == before
                git(project, "config", "remote.transfer.url", named_url)
                with socks_proxy(origin, socket_path=socket_dir / "h.sock") as (proxy, tunnels, _):
                    action("unix-socks5h-fetch", "Fetch", "fetched authorized HTTPS branch",
                           {**valid, url_option: named_url, proxy_key: proxy})
                    assert set(tunnels) == {("godot-origin.invalid", urlsplit(origin).port)}
                    assert git(project, "rev-parse", tracking).strip() == same
                private_path = socket_dir / "auth.sock"
                proxy_helper = socket_dir / "credential-helper"
                helper_calls = socket_dir / "credential-calls"
                user_option = "GODOT_KOTLIN_VCS_HTTPS_PROXY_USER"
                proxy_helper_option = "GODOT_KOTLIN_VCS_HTTPS_PROXY_HELPER"
                method_option = "GODOT_KOTLIN_VCS_HTTPS_PROXY_AUTH_METHOD"

                def write_socket_helper(secret):
                    proxy_helper.write_text(
                        '#!/bin/sh\n'
                        '[ "$1" = get ] || exit 0\n'
                        'request=$(cat)\n'
                        f'printf "%s\\n" "$request" >> "{helper_calls}"\n'
                        'printf "%s\\n" "$request" | /usr/bin/grep -Fx "protocol=socks5h" >/dev/null || exit 0\n'
                        'printf "%s\\n" "$request" | /usr/bin/grep -Fx "host=localhost" >/dev/null || exit 0\n'
                        f'printf "%s\\n" "$request" | /usr/bin/grep -Fx "path={str(private_path).lstrip("/")}" >/dev/null || exit 0\n'
                        'printf "%s\\n" "$request" | /usr/bin/grep -Fx "username=proxy-test" >/dev/null || exit 0\n'
                        f'printf "username=proxy-test\\npassword={secret}\\n"\n'
                    )
                    proxy_helper.chmod(0o700)

                with socks_proxy(origin, socket_path=private_path,
                                 credentials=(b"proxy-test", proxy_token.encode())) as (proxy, tunnels, connections):
                    options = {**valid, url_option: named_url, proxy_key: proxy}
                    granted = {**options, user_option: "proxy-test", proxy_helper_option: str(proxy_helper)}
                    write_socket_helper("incorrect")
                    before = len(requests)
                    action("unix-socks-auth-missing-helper-refused", "Fetch", "refused fetch:",
                           {**options, user_option: "proxy-test"})
                    action("unix-socks-auth-http-method-refused", "Fetch", "refused fetch:",
                           {**granted, method_option: "basic"})
                    assert not connections and not helper_calls.exists()
                    action("unix-socks-auth-missing-refused", "Fetch", "refused fetch:", options)
                    assert connections and not tunnels and len(requests) == before
                    action("unix-socks-auth-wrong-refused", "Fetch", "refused fetch:", granted)
                    assert not tunnels and len(requests) == before
                    write_socket_helper(proxy_token)
                    latest = commit(peer, "--allow-empty", "-m", "Same tree through an authenticated SOCKS socket")
                    git(peer, "push", "-q", "origin", "parity-main")
                    action("unix-socks-auth-fetch", "Fetch", "fetched authorized HTTPS branch", granted)
                    assert git(project, "rev-parse", tracking).strip() == latest
                    assert set(tunnels) == {("godot-origin.invalid", urlsplit(origin).port)}
                    assert any(kind == "authenticated" for kind, _ in requests[before:])
                    observed = helper_calls.read_text().splitlines()
                    assert f'path={str(private_path).lstrip("/")}' in observed
                    for key, expected in (("protocol", "socks5h"), ("host", "localhost"), ("username", "proxy-test")):
                        assert {line for line in observed if line.startswith(key + "=")} == {key + "=" + expected}
                    same = latest
                git(project, "config", "remote.transfer.url", url)
            scoped_dir = scratch / "scoped-tls-proxy"
            scoped_dir.mkdir()
            proxy_ca, key = tls_server_identity(scoped_dir, "fe80::1", "IP:fe80::1")
            proxy_ca_key = "GODOT_KOTLIN_VCS_HTTPS_PROXY_CA_FILE"
            with https_connect_proxy(origin, certificate=proxy_ca, key=key,
                                     bind_host="fe80::1", zone="lo0") as (proxy, tunnels):
                options = {**valid, proxy_key: proxy, proxy_ca_key: str(proxy_ca)}
                before = len(requests)
                action("scoped-tls-proxy-raw-zone-refused", "Fetch", "refused fetch:",
                       {**options, proxy_key: proxy.replace("%25", "%")})
                action("scoped-tls-proxy-unknown-interface-refused", "Fetch", "refused fetch:",
                       {**options, proxy_key: proxy.replace("lo0", "gknotaniface")})
                action("scoped-tls-proxy-missing-helper-refused", "Fetch", "refused fetch:",
                       {**options, "GODOT_KOTLIN_VCS_HTTPS_PROXY_USER": "proxy-test"})
                action("scoped-tls-proxy-unknown-ca-refused", "Fetch", "refused fetch:",
                       {name: value for name, value in options.items() if name != proxy_ca_key})
                assert not tunnels and len(requests) == before
                latest = commit(peer, "--allow-empty", "-m", "Same tree through an interface-scoped HTTPS proxy")
                git(peer, "push", "-q", "origin", "parity-main")
                action("scoped-tls-proxy-fetch", "Fetch", "fetched authorized HTTPS branch", options)
                assert set(tunnels) == {urlsplit(origin).netloc}
                assert any(kind == "authenticated" for kind, _ in requests[before:])
                assert git(project, "rev-parse", tracking).strip() == latest
                same = latest
                established = len(tunnels)
                before = len(requests)
                action("scoped-tls-proxy-untrusted-origin-refused", "Fetch", "refused fetch:",
                       {name: value for name, value in options.items() if name != ca_option})
                assert len(tunnels) > established and len(requests) == before
            scoped_helper = scoped_dir / "helper"
            scoped_calls = scoped_dir / "helper-calls"
            authorization = "Basic " + base64.b64encode(f"proxy-test:{proxy_token}".encode()).decode()

            def scoped_basic(header, _target):
                return secrets.compare_digest(header, authorization)

            verify, digest_challenge = digest_proxy_auth("proxy-test", proxy_token, secrets.token_hex(16))
            method_option = "GODOT_KOTLIN_VCS_HTTPS_PROXY_AUTH_METHOD"
            for method, authenticate, challenge in (("basic", scoped_basic, 'Basic realm="VCS parity"'),
                                                    ("digest", verify, digest_challenge)):
                with https_connect_proxy(origin, certificate=proxy_ca, key=key,
                                         authenticate=authenticate, challenge=challenge,
                                         bind_host="fe80::1", zone="lo0") as (proxy, tunnels):
                    authority = urlsplit(proxy).netloc.replace("%25", "%")
                    scoped_helper.write_text(
                        '#!/bin/sh\n'
                        '[ "$1" = get ] || exit 0\n'
                        'request=$(cat)\n'
                        f'printf "%s\\n" "$request" >> "{scoped_calls}"\n'
                        'printf "%s\\n" "$request" | /usr/bin/grep -Fx "protocol=https" >/dev/null || exit 0\n'
                        f'printf "%s\\n" "$request" | /usr/bin/grep -Fx "host={authority}" >/dev/null || exit 0\n'
                        'printf "%s\\n" "$request" | /usr/bin/grep -Fx "username=proxy-test" >/dev/null || exit 0\n'
                        f'printf "username=proxy-test\\npassword={proxy_token}\\n"\n'
                    )
                    scoped_helper.chmod(0o700)
                    options = {**valid, proxy_key: proxy, proxy_ca_key: str(proxy_ca),
                               "GODOT_KOTLIN_VCS_HTTPS_PROXY_USER": "proxy-test",
                               "GODOT_KOTLIN_VCS_HTTPS_PROXY_HELPER": str(scoped_helper)}
                    before = len(requests)
                    if method == "basic":
                        action("scoped-tls-proxy-unsupported-auth-refused", "Fetch", "refused fetch:",
                               {**options, method_option: "ntlm"})
                        assert not tunnels and not scoped_calls.exists() and len(requests) == before
                    latest = commit(peer, "--allow-empty", "-m", f"Same tree through scoped {method}")
                    git(peer, "push", "-q", "origin", "parity-main")
                    action(f"scoped-tls-proxy-{method}-fetch", "Fetch", "fetched authorized HTTPS branch",
                           {**options, method_option: method})
                    assert set(tunnels) == {urlsplit(origin).netloc}
                    assert any(kind == "authenticated" for kind, _ in requests[before:])
                    assert git(project, "rev-parse", tracking).strip() == latest
                    observed = scoped_calls.read_text().splitlines()
                    assert {line for line in observed if line.startswith("host=")} == {f"host={authority}"}
                    assert {line for line in observed if line.startswith("username=")} == {"username=proxy-test"}
                    scoped_calls.unlink()
                    same = latest
            for resolve_at_proxy in (True, False):
                destination = named_url if resolve_at_proxy else url
                git(project, "config", "remote.transfer.url", destination)
                with socks_proxy(origin, resolve_at_proxy=resolve_at_proxy,
                                 bind_host="fe80::1", zone="lo0") as (proxy, tunnels, connections):
                    options = {**valid, url_option: destination, proxy_key: proxy}
                    scheme = urlsplit(proxy).scheme
                    before = len(requests)
                    if resolve_at_proxy:
                        refused = {
                            "raw-zone": {proxy_key: proxy.replace("%25", "%")},
                            "unknown-interface": {proxy_key: proxy.replace("lo0", "gknotaniface")},
                            "inline-user": {proxy_key: proxy.replace("://", "://proxy-test@")},
                        }
                        for case, override in refused.items():
                            action(f"scoped-socks-{case}-refused", "Fetch", "refused fetch:", {**options, **override})
                        assert not connections and not tunnels and not scoped_calls.exists()
                    previous_branch = git(project, "rev-parse", branch).strip()
                    latest = commit(peer, "--allow-empty", "-m", f"Same tree through scoped {scheme}")
                    git(peer, "push", "-q", "origin", "parity-main")
                    action(f"scoped-{scheme}-fetch", "Fetch", "fetched authorized HTTPS branch", options)
                    target_host = "godot-origin.invalid" if resolve_at_proxy else host
                    assert set(tunnels) == {(target_host, urlsplit(origin).port)}
                    assert any(kind == "authenticated" for kind, _ in requests[before:])
                    assert git(project, "rev-parse", tracking).strip() == latest
                    assert git(project, "rev-parse", branch).strip() == previous_branch
                    same = latest
                    if resolve_at_proxy:
                        established, before = len(tunnels), len(requests)
                        action("scoped-socks-untrusted-origin-refused", "Fetch", "refused fetch:",
                               {name: value for name, value in options.items() if name != ca_option})
                        assert len(tunnels) > established and len(requests) == before
                        assert git(project, "rev-parse", tracking).strip() == latest
            git(project, "config", "remote.transfer.url", url)
            proxy_dir = scratch / "tls-proxy"
            proxy_dir.mkdir()
            proxy_ca, key = tls_server_identity(proxy_dir, "localhost", "DNS:localhost")
            proxy_ca_key = "GODOT_KOTLIN_VCS_HTTPS_PROXY_CA_FILE"
            with https_connect_proxy(origin, certificate=proxy_ca, key=key) as (numeric_proxy, tunnels):
                proxy = numeric_proxy.replace("127.0.0.1", "localhost")
                options = {**valid, proxy_key: proxy, proxy_ca_key: str(proxy_ca)}
                before = len(requests)
                action("tls-proxy-untrusted-ca-refused", "Fetch", "refused fetch:", {**valid, proxy_key: proxy})
                action("tls-proxy-wrong-host-refused", "Fetch", "refused fetch:", {**options, proxy_key: numeric_proxy})
                assert not tunnels and len(requests) == before
                action("tls-proxy-untrusted-origin-refused", "Fetch", "refused fetch:",
                       {name: value for name, value in options.items() if name != ca_option})
                assert tunnels and len(requests) == before
                action("tls-proxy-fetch", "Fetch", "fetched authorized HTTPS branch", options)
                assert len(tunnels) > 1 and all(value == urlsplit(origin).netloc for value in tunnels)
                assert any(kind == "authenticated" for kind, _ in requests[before:])
                assert git(project, "rev-parse", tracking).strip() == same
            authorization = "Basic " + base64.b64encode(f"proxy-test:{proxy_token}".encode()).decode()
            proxy_helper = proxy_dir / "helper"
            calls = proxy_dir / "helper-calls"
            user_option = "GODOT_KOTLIN_VCS_HTTPS_PROXY_USER"
            helper_option_proxy = "GODOT_KOTLIN_VCS_HTTPS_PROXY_HELPER"
            def proxy_credentials(numeric_proxy):
                proxy = numeric_proxy.replace("127.0.0.1", "localhost")
                authority = urlsplit(proxy).netloc
                proxy_helper.write_text(
                    '#!/bin/sh\n'
                    '[ "$1" = get ] || exit 0\n'
                    'request=$(cat)\n'
                    f'printf "%s\\n" "$request" >> "{calls}"\n'
                    f'printf "%s\\n" "$request" | /usr/bin/grep -Fx "host={authority}" >/dev/null || exit 0\n'
                    'printf "%s\\n" "$request" | /usr/bin/grep -Fx "username=proxy-test" >/dev/null || exit 0\n'
                    f'printf "username=proxy-test\\npassword={proxy_token}\\n"\n'
                )
                proxy_helper.chmod(0o700)
                return proxy, authority

            def basic(header, _target):
                return secrets.compare_digest(header, authorization)

            with https_connect_proxy(origin, certificate=proxy_ca, key=key, authenticate=basic,
                                     challenge='Basic realm="VCS proxy parity"') as (numeric_proxy, tunnels):
                proxy, authority = proxy_credentials(numeric_proxy)
                options = {**valid, proxy_key: proxy, proxy_ca_key: str(proxy_ca)}
                before = len(requests)
                action("tls-proxy-missing-auth-refused", "Fetch", "refused fetch:", options)
                assert tunnels and len(requests) == before and not calls.exists()
                action("tls-proxy-missing-helper-refused", "Fetch", "refused fetch:",
                       {**options, user_option: "proxy-test"})
                assert not calls.exists()
                credentials = {**options, user_option: "proxy-test", helper_option_proxy: str(proxy_helper)}
                git(project, "config", "remote.transfer.proxy", proxy)
                contacts = len(tunnels)
                action("tls-proxy-project-override-refused", "Fetch", "refused fetch:", credentials)
                assert not calls.exists() and len(tunnels) == contacts
                git(project, "config", "--unset", "remote.transfer.proxy")
                action("tls-proxy-authenticated-fetch", "Fetch", "fetched authorized HTTPS branch", credentials)
                observed = calls.read_text().splitlines()
                assert f"host={authority}" in observed and "username=proxy-test" in observed
                assert all(line == f"host={authority}" for line in observed if line.startswith("host="))
                assert any(kind == "authenticated" for kind, _ in requests[before:])
                assert all(value == urlsplit(origin).netloc for value in tunnels)
                assert git(project, "rev-parse", tracking).strip() == same
            calls.unlink()
            verify, challenge = digest_proxy_auth("proxy-test", proxy_token, secrets.token_hex(16))
            method_option = "GODOT_KOTLIN_VCS_HTTPS_PROXY_AUTH_METHOD"
            with https_connect_proxy(origin, certificate=proxy_ca, key=key, authenticate=verify,
                                     challenge=challenge) as (numeric_proxy, tunnels):
                proxy, authority = proxy_credentials(numeric_proxy)
                credentials = {**valid, proxy_key: proxy, proxy_ca_key: str(proxy_ca),
                               user_option: "proxy-test", helper_option_proxy: str(proxy_helper)}
                before = len(requests)
                action("tls-proxy-digest-no-basic-fallback", "Fetch", "refused fetch:", credentials)
                assert tunnels and len(requests) == before
                action("tls-proxy-digest-fetch", "Fetch", "fetched authorized HTTPS branch",
                       {**credentials, method_option: "digest"})
                assert any(kind == "authenticated" for kind, _ in requests[before:])
                assert all(value == urlsplit(origin).netloc for value in tunnels)
                assert all(line == f"host={authority}" for line in calls.read_text().splitlines() if line.startswith("host="))
                contacts = len(tunnels)
                observed = calls.read_bytes()
                action("tls-proxy-unsupported-method-refused", "Fetch", "refused fetch:",
                       {**credentials, method_option: "ntlm"})
                assert len(tunnels) == contacts and calls.read_bytes() == observed
                assert git(project, "rev-parse", tracking).strip() == same
    return cases


def nonloopback_socks_host(text):
    try:
        host = ipaddress.ip_address(text)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("supply this Mac's canonical non-loopback IP address") from exc
    ipv6 = host.version == 6
    first = host.packed[0]
    allowed = ((0x20 <= first <= 0x3f or 0xfc <= first <= 0xfd) and host.scope_id is None) if ipv6 else (
        1 <= first <= 223 and not host.is_loopback)
    if not allowed or host.compressed != text:
        raise argparse.ArgumentTypeError("supply this Mac's canonical non-loopback unicast IP address")
    # Require ownership before either the proxy or Git can contact this address.
    try:
        with socket.socket(socket.AF_INET6 if ipv6 else socket.AF_INET, socket.SOCK_STREAM) as listener:
            listener.bind((str(host), 0))
    except OSError as exc:
        raise argparse.ArgumentTypeError(f"cannot bind that IP address locally: {exc}") from exc
    return str(host)


def check_nonloopback_socks(engine, scratch, extension, host):
    address = ipaddress.ip_address(host)
    ipv6 = address.version == 6
    loopback = "::1" if ipv6 else "127.0.0.1"
    authority = f"[{host}]" if ipv6 else host
    project = scratch / f"anonymous-ipv{address.version}-client"
    bare = scratch / "authorized.git"
    branch = "refs/heads/parity-main"
    tracking = "refs/remotes/transfer/parity-main"
    git(scratch, "init", "--bare", "-q", str(bare))
    prepare(project, extension, True)
    (project / "addons/probe/probe.gd").write_text(TRANSPORT_PROBE)
    git(project, "reset", "--hard", "-q")
    current = git(project, "rev-parse", branch).strip()
    git(project, "push", "-q", str(bare), f"{branch}:{branch}")
    peer = scratch / "peer"
    git(scratch, "clone", "-q", "-b", "parity-main", str(bare), str(peer))
    index = (project / ".git/index").read_bytes()
    shared = (project / "shared.txt").read_bytes()
    token = secrets.token_hex(20)
    helper = scratch / "origin-helper"
    helper.write_text(f'#!/bin/sh\nif [ "$1" = get ]; then printf "username=parity\\npassword={token}\\n"; fi\n')
    helper.chmod(0o700)
    helper_calls = scratch / "unexpected-proxy-helper-call"
    proxy_helper = scratch / "scoped-proxy-helper"
    proxy_helper.write_text(f'#!/bin/sh\nprintf invoked > "{helper_calls}"\n')
    proxy_helper.chmod(0o700)
    proxy_key = "GODOT_KOTLIN_VCS_HTTPS_PROXY"
    url_key = "GODOT_KOTLIN_VCS_HTTPS_REMOTE_URL"
    ca_key = "GODOT_KOTLIN_VCS_HTTPS_CA_FILE"
    methods = {}
    with https_backend(scratch, token, loopback) as (origin, ca, requests):
        def action(name, label, marker, options):
            (project / "transport_action").write_text(label)
            result = run(engine, project, "--editor", write=True, launch_options=options)
            assert token not in result["output"]
            methods[name] = witness(result, f"VCS_TRANSPORT action={label} invoked=true", marker)
            assert (project / ".git/index").read_bytes() == index
            assert (project / "shared.txt").read_bytes() == shared

        for at_proxy in (True, False):
            scheme = "socks5h" if at_proxy else "socks5"
            remote_host = "godot-origin.invalid" if at_proxy else loopback
            remote_port = urlsplit(origin).port
            origin_authority = f"godot-origin.invalid:{remote_port}" if at_proxy else urlsplit(origin).netloc
            url = f"https://{origin_authority}/authorized.git"
            git(project, "config", "remote.transfer.url", url)
            with socks_proxy(origin, resolve_at_proxy=at_proxy, bind_host=host,
                             same_host_only=True) as (proxy, tunnels, connections):
                options = {proxy_key: proxy, url_key: url, ca_key: str(ca),
                           "GODOT_KOTLIN_VCS_HTTPS_HELPER": str(helper)}
                start = len(requests)
                refused = {
                    "embedded-user": {proxy_key: proxy.replace("://", "://proxy-user@")},
                    "password-helper": {"GODOT_KOTLIN_VCS_HTTPS_PROXY_USER": "proxy-user",
                                        "GODOT_KOTLIN_VCS_HTTPS_PROXY_HELPER": str(proxy_helper)},
                    "wrong-origin-grant": {url_key: url + "-unapproved"},
                    "plaintext-http": {proxy_key: proxy.replace(f"{scheme}://", "http://")},
                }
                if at_proxy:
                    port = urlsplit(proxy).port
                    if ipv6:
                        refused["not-exact-loopback"] = {proxy_key: f"{scheme}://[0:0:0:0:0:0:0:1]:{port}"}
                        refused["mapped-loopback"] = {proxy_key: f"{scheme}://[::ffff:7f00:1]:{port}"}
                        if address.exploded != host:
                            refused["non-canonical-ipv6"] = {proxy_key: f"{scheme}://[{address.exploded}]:{port}"}
                        if host.upper() != host:
                            refused["uppercase-ipv6"] = {proxy_key: f"{scheme}://[{host.upper()}]:{port}"}
                        refused["non-link-local-zone"] = {proxy_key: f"{scheme}://[{host}%25lo0]:{port}"}
                    else:
                        refused["not-exact-loopback"] = {proxy_key: f"{scheme}://127.0.0.2:{port}"}
                        refused["ambiguous-ipv4"] = {proxy_key: f"{scheme}://127.000.000.001:{port}"}
                    refused["invalid-port"] = {proxy_key: f"{scheme}://{authority}:65536"}
                before_refs = git(project, "show-ref", "--head")
                for name, override in refused.items():
                    action(f"{scheme}-{name}-refused", "Fetch", "refused fetch:", {**options, **override})
                assert not connections and not tunnels and len(requests) == start and not helper_calls.exists()
                assert git(project, "show-ref", "--head") == before_refs
                fresh = commit(peer, "--allow-empty", "-m", f"Same tree through anonymous {scheme}")
                git(peer, "push", "-q", "origin", "parity-main")
                action(f"{scheme}-fetch", "Fetch", "fetched authorized HTTPS branch", options)
                assert set(tunnels) == {(remote_host, remote_port)}
                assert any(kind == "authenticated" for kind, _ in requests[start:])
                assert git(project, "rev-parse", tracking).strip() == fresh
                assert git(project, "rev-parse", branch).strip() == current
                action(f"{scheme}-pull", "Pull", "pulled authorized same-tree fast-forward", options)
                assert git(project, "rev-parse", branch).strip() == fresh
                contact, before = len(tunnels), len(requests)
                action(f"{scheme}-untrusted-origin-refused", "Fetch", "refused fetch:",
                       {key: value for key, value in options.items() if key != ca_key})
                assert len(tunnels) > contact and set(tunnels) == {(remote_host, remote_port)} and len(requests) == before
                assert git(project, "rev-parse", tracking).strip() == fresh
                assert git(project, "rev-parse", branch).strip() == fresh
                methods[f"{scheme}-fetch"]["target_address_type"] = "name" if at_proxy else f"numeric IPv{address.version}"
                methods[f"{scheme}-fetch"]["origin_tls_and_https_auth_verified"] = True
                current = fresh
    return methods


def check_scoped_https(engine, scratch, extension):
    scratch.mkdir()
    (scratch / "home").mkdir()
    project = scratch / "scoped-client"
    bare = scratch / "authorized.git"
    branch = "refs/heads/parity-main"
    tracking = "refs/remotes/transfer/parity-main"
    git(scratch, "init", "--bare", "-q", str(bare))
    prepare(project, extension, True)
    (project / "addons/probe/probe.gd").write_text(TRANSPORT_PROBE)
    git(project, "reset", "--hard", "-q")
    original = git(project, "rev-parse", branch).strip()
    git(project, "push", "-q", str(bare), f"{branch}:{branch}")
    index = (project / ".git/index").read_bytes()
    token = secrets.token_hex(20)
    helper = scratch / "credential-helper"
    helper.write_text(f'#!/bin/sh\nif [ "$1" = get ]; then printf "username=parity\\npassword={token}\\n"; fi\n')
    helper.chmod(0o700)
    cases = {}
    with https_backend(scratch, token, "fe80::1", zone="lo0") as (origin, ca, requests):
        url = f"{origin}/authorized.git"
        git(project, "config", "remote.transfer.url", url)
        url_option = "GODOT_KOTLIN_VCS_HTTPS_REMOTE_URL"
        ca_option = "GODOT_KOTLIN_VCS_HTTPS_CA_FILE"
        options = {url_option: url, ca_option: str(ca),
                   "GODOT_KOTLIN_VCS_HTTPS_HELPER": str(helper)}

        def action(case, label, expected, overrides=None):
            (project / "transport_action").write_text(label)
            result = run(engine, project, "--editor", write=True, launch_options=options if overrides is None else overrides)
            assert token not in result["output"]
            cases[case] = witness(result, f"VCS_TRANSPORT action={label} invoked=true", expected)
            assert (project / ".git/index").read_bytes() == index
            assert (project / "shared.txt").read_text() == "baseline"

        action("different-spelling-refused", "Fetch", "refused fetch:",
               {**options, url_option: url.replace("fe80::1", "fe80:0:0:0:0:0:0:1")})
        for case, invalid in (("raw-zone-refused", url.replace("%25", "%")),
                              ("unknown-interface-refused", url.replace("lo0", "gknotaniface"))):
            git(project, "config", "remote.transfer.url", invalid)
            action(case, "Fetch", "refused fetch:", {**options, url_option: invalid})
        git(project, "config", "remote.transfer.url", url)
        action("proxy-refused", "Fetch", "refused fetch:",
               {**options, "GODOT_KOTLIN_VCS_HTTPS_PROXY": "http://127.0.0.1:1"})
        action("unknown-ca-refused", "Fetch", "refused fetch:",
               {key: value for key, value in options.items() if key != ca_option})
        assert not requests
        action("fetch", "Fetch", "fetched authorized HTTPS branch")
        assert git(project, "rev-parse", tracking).strip() == original
        assert ("authenticated", "POST") in requests
    return cases



LINKED_INDEX_PROBE = """@tool
extends EditorPlugin

func _enter_tree() -> void:
    _run.call_deferred()

func _run() -> void:
    for frame in 8:
        await get_tree().process_frame
    var target := FileAccess.get_file_as_string("res://linked-index-target")
    var stage := FileAccess.get_file_as_string("res://linked-index-action") == "stage"
    for tree in EditorInterface.get_base_control().find_children("*", "Tree", true, false):
        if tree.get_root() == null:
            continue
        for item in tree.get_root().get_children():
            if str(item.get_meta(&"file_path", "")) != target:
                continue
            var unstaged: bool = item.get_button_count(0) > 1
            if stage != unstaged:
                continue
            item.select(0)
            tree.item_activated.emit()
            print("VCS_LINKED_INDEX action=", "stage" if stage else "unstage", " requested=true")
            get_tree().quit(0)
            return
    print("VCS_LINKED_INDEX requested=false")
    get_tree().quit(1)
"""


def check_linked_index(engine, scratch, extension, *, cases=None):
    primary = scratch / "index-primary"
    primary.mkdir()
    git(primary, "init", "-q", "-b", "parity-main")
    target = 'tracked "改".txt'
    sibling = "sibling.txt"
    payload = b"committed\n"
    for name in (target, sibling):
        (primary / name).write_bytes(payload)
    git(primary, "add", "--", target, sibling)
    commit(primary, "-m", "Linked index baseline")
    (primary / target).write_bytes(b"primary staged version\n")
    git(primary, "add", "--", target)
    (primary / target).write_bytes(b"primary disk version\n")
    out = {}
    expected_cases = ("stage", "unstage", "stage-no-grant", "unstage-no-grant", "stage-lock", "unstage-lock")
    for case in expected_cases:
        if cases is not None and case not in cases:
            continue
        stage = case.startswith("stage")
        allowed = case in ("stage", "unstage")
        project = scratch / f"index-linked-{case}"
        git(primary, "worktree", "add", "-qb", f"linked-{case}", str(project), "HEAD")
        prepare(project, extension, False)
        (project / "addons/probe/probe.gd").write_text(LINKED_INDEX_PROBE)
        (project / "linked-index-target").write_text(target)
        (project / "linked-index-action").write_text("stage" if stage else "unstage")
        (project / sibling).write_bytes(b"unrelated index entry\n")
        git(project, "add", "--", sibling)
        if not stage:
            (project / target).write_bytes(b"selected staged version\n")
            git(project, "add", "--", target)
        disk = b"selected disk version\n"
        (project / target).write_bytes(disk)
        admin = Path(git(project, "rev-parse", "--absolute-git-dir").strip())
        lock = admin / "index.lock"
        if case.endswith("-lock"):
            lock.write_bytes(b"owned by another process")
        preserved = (primary / ".git/HEAD", primary / ".git/index", primary / target,
                     admin / "HEAD", admin / "gitdir", admin / "commondir", project / ".git", project / target, project / sibling)
        snapshot = {file: file.read_bytes() for file in preserved}
        refs = git(primary, "for-each-ref", "--format=%(refname) %(objectname)")
        before = (admin / "index").read_bytes()
        version = git(project, "show", f":{target}")
        sibling_version = git(project, "show", f":{sibling}")
        result = run(engine, project, "--editor", write=not case.endswith("-no-grant"))
        marker = f"VCS_LINKED_INDEX action={'stage' if stage else 'unstage'} requested=true"
        assert marker in result["output"] and "ERROR:" not in result["output"], (case, result["output"])
        assert "live=0" in result["output"]
        assert all(file.read_bytes() == data for file, data in snapshot.items()), case
        assert git(primary, "for-each-ref", "--format=%(refname) %(objectname)") == refs, case
        assert git(project, "show", f":{sibling}") == sibling_version, case
        expected = disk.decode() if stage else payload.decode()
        actual = git(project, "show", f":{target}")
        assert actual == (expected if allowed else version), (case, actual, expected, version)
        if not allowed:
            assert (admin / "index").read_bytes() == before, case
        if case.endswith("-lock"):
            assert lock.read_bytes() == b"owned by another process"
        out[case] = {"exit": result["exit"], "changed_selected_entry": allowed,
                     "primary_and_sibling_preserved": True, "witness": marker}
    return out


def check_linked_deletion(engine, scratch, extension, *, cases=None):
    primary = scratch / "deletion-primary"
    primary.mkdir()
    git(primary, "init", "-qb", "parity-main")
    target = 'nested/tracked "改", version.bin'
    sibling = "sibling.txt"
    payload = b"tracked binary\x00\r\n"
    (primary / target).parent.mkdir()
    (primary / target).write_bytes(payload)
    (primary / target).chmod(0o755)
    (primary / sibling).write_bytes(b"primary baseline\n")
    git(primary, "add", "--", target, sibling)
    baseline = commit(primary, "-m", "Linked deletion baseline")
    (primary / sibling).write_bytes(b"primary staged\n")
    git(primary, "add", "--", sibling)
    baseline_row = git(primary, "ls-files", "--stage", "--", target)
    oid = baseline_row.split()[1]
    by_case = {}
    for case in ("stage", "unstage", "stage-no-grant", "unstage-no-grant", "stage-lock", "unstage-lock",
                 "unstage-parent-collision", "unstage-symlink", "unstage-sparse"):
        if cases is not None and case not in cases:
            continue
        stage = case.startswith("stage")
        allowed = case in ("stage", "unstage")
        project = scratch / f"deletion-linked-{case}"
        git(primary, "worktree", "add", "-qb", f"deletion-{case}", str(project), baseline)
        prepare(project, extension, False)
        (project / "addons/probe/probe.gd").write_text(LINKED_INDEX_PROBE)
        (project / "linked-index-target").write_text(target)
        (project / "linked-index-action").write_text("stage" if stage else "unstage")
        (project / sibling).write_bytes(b"linked sibling staged\n")
        git(project, "add", "--", sibling)
        (project / sibling).write_bytes(b"linked sibling disk\n")
        (project / target).unlink()
        if not stage:
            git(project, "update-index", "--force-remove", "--", target)
        if case == "unstage-parent-collision":
            git(project, "update-index", "--add", "--cacheinfo", f"100644,{oid},nested")
        if case == "unstage-symlink":
            (project / target).symlink_to(project / sibling)
        if case == "unstage-sparse":
            git(project, "config", "core.sparseCheckout", "true")
        admin = Path(git(project, "rev-parse", "--absolute-git-dir").strip())
        lock = admin / "index.lock"
        if case.endswith("-lock"):
            lock.write_bytes(b"other writer")
        protected = (primary / ".git/HEAD", primary / ".git/index", primary / sibling, primary / target,
                     admin / "HEAD", admin / "gitdir", admin / "commondir", project / ".git", project / sibling, lock)
        def snapshot():
            return {path: path.read_bytes() if path.is_file() else None for path in protected}
        before = snapshot()
        index_before = (admin / "index").read_bytes()
        other_entries = git(project, "ls-files", "--stage", "--", sibling, "nested")
        refs = git(primary, "for-each-ref", "--format=%(refname) %(objectname)")
        result = run(engine, project, "--editor", write=not case.endswith("-no-grant"))
        witness = f"VCS_LINKED_INDEX action={'stage' if stage else 'unstage'} requested=true"
        assert witness in result["output"] and "ERROR:" not in result["output"] and "live=0" in result["output"], case
        assert snapshot() == before and not list(admin.glob("kotlin-deletion-*")), case
        assert git(primary, "for-each-ref", "--format=%(refname) %(objectname)") == refs, case
        indexed = git(project, "ls-files", "--stage", "--", target)
        expect_entry = (stage and not allowed) or (not stage and allowed)
        assert indexed == (baseline_row if expect_entry else ""), (case, indexed)
        if not allowed:
            assert index_before == (admin / "index").read_bytes(), case
            assert git(project, "ls-files", "--stage", "--", sibling, "nested") == other_entries, case
        assert git(project, "show", f":{sibling}").encode() == b"linked sibling staged\n", case
        if case == "unstage-symlink":
            assert (project / target).is_symlink() and (project / target).readlink() == project / sibling, case
        else:
            assert not (project / target).exists() and not (project / target).is_symlink(), case
        by_case[case] = {"exit": result["exit"], "changed": allowed,
                         "primary_refs_assets_and_other_index_entries_preserved": True, "witness": witness}
    return by_case


LINKED_ADDITION_PROBE = LINKED_INDEX_PROBE.replace(
    '    var stage :=',
    '    var expect_row := FileAccess.file_exists("res://linked-addition-row")\n    var stage :=',
).replace(
    '    for tree in EditorInterface.get_base_control().find_children("*", "Tree", true, false):',
    '    var trees := EditorInterface.get_base_control().find_children("*", "Tree", true, false)\n'
    '    for tree in trees:\n'
    '        if tree.get_root() == null:\n'
    '            continue\n'
    '        for item in tree.get_root().get_children():\n'
    '            if str(item.get_meta(&"file_path", "")) == "not-selected.txt":\n'
    '                print("VCS_LINKED_ADDITION unrelated_visible=true")\n'
    '                get_tree().quit(2)\n'
    '                return\n'
    '    for tree in trees:',
).replace(
    '            item.select(0)',
    '            if stage and int(item.get_meta(&"change_type", -1)) != 1:\n'
    '                print("VCS_LINKED_ADDITION unsafe_discard_route=true")\n'
    '                get_tree().quit(2)\n'
    '                return\n'
    '            item.select(0)',
).replace(
    '            get_tree().quit(0)', '            get_tree().quit(int(not expect_row))',
).replace(
    '    get_tree().quit(1)', '    get_tree().quit(int(expect_row))',
)


def check_linked_addition(engine, scratch, extension, *, cases=None):
    primary = scratch / "addition-primary"
    primary.mkdir()
    git(primary, "init", "-qb", "parity-main")
    target = 'nested/new "改", version.bin'
    sibling = "sibling.txt"
    (primary / sibling).write_bytes(b"baseline\n")
    git(primary, "add", "--", sibling)
    base = commit(primary, "-m", "Linked addition baseline")
    (primary / sibling).write_bytes(b"primary staged\n")
    git(primary, "add", "--", sibling)
    results = {}
    for case in ("stage", "unstage", "stage-no-write", "stage-no-stage-grant", "stage-no-selection", "stage-ignored",
                 "stage-nested", "stage-symlink", "unstage-no-write", "unstage-locked", "unstage-symlink"):
        if cases is not None and case not in cases:
            continue
        stage = case.startswith("stage")
        allowed = case in ("stage", "unstage")
        row = case not in ("stage-no-selection", "stage-ignored", "stage-nested", "stage-symlink")
        project = scratch / f"addition-linked-{case}"
        git(primary, "worktree", "add", "-qb", f"addition-{case}", str(project), base)
        prepare(project, extension, False)
        (project / "addons/probe/probe.gd").write_text(LINKED_ADDITION_PROBE)
        (project / "linked-index-target").write_text(target)
        (project / "linked-index-action").write_text("stage" if stage else "unstage")
        if row:
            (project / "linked-addition-row").touch()
        (project / sibling).write_bytes(b"linked staged sibling\n")
        git(project, "add", "--", sibling)
        local = project / target
        local.parent.mkdir()
        local.write_bytes(b"new staged\x00content\r\n")
        local.chmod(0o755)
        if not stage:
            git(project, "add", "--", target)
            local.write_bytes(b"newer disk bytes\x00\r\n")
        if case in ("stage-symlink", "unstage-symlink"):
            local.unlink()
            local.symlink_to(project / sibling)
        (project / "not-selected.txt").write_text("do not expose this loose file\n")
        admin = Path(git(project, "rev-parse", "--absolute-git-dir").strip())
        if case == "stage-ignored":
            (primary / ".git/info/exclude").write_text("nested/\n")
        if case == "stage-nested":
            git(local.parent, "init", "-qb", "nested")
        lock = admin / "index.lock"
        if case == "unstage-locked":
            lock.write_bytes(b"other writer owns this")
        expected_oid = git(project, "hash-object", "--no-filters", "--", target).strip() if case == "stage" else ""
        row_before = git(project, "ls-files", "--stage", "--", target)
        sibling_row = git(project, "ls-files", "--stage", "--", sibling)
        primary_protected = (primary / ".git/index", primary / ".git/HEAD", primary / sibling, project / sibling,
                             project / ".git", admin / "HEAD", admin / "gitdir", admin / "commondir", lock)
        def snapshot():
            return {path: path.read_bytes() if path.is_file() else None for path in primary_protected}
        before = snapshot()
        disk = local.readlink() if local.is_symlink() else local.read_bytes()
        refs = git(primary, "for-each-ref", "--format=%(refname) %(objectname)")
        index = (admin / "index").read_bytes()
        options = {"GODOT_KOTLIN_VCS_SHOW_UNTRACKED_ROOT": str(project.resolve())}
        if case != "stage-no-selection":
            options["GODOT_KOTLIN_VCS_SHOW_UNTRACKED_FILE"] = target
        if case != "stage-no-stage-grant":
            options["GODOT_KOTLIN_VCS_STAGE_UNTRACKED_ROOT"] = str(project.resolve())
        result = run(engine, project, "--editor", write=not case.endswith("-no-write"), launch_options=options)
        witness = f"VCS_LINKED_INDEX action={'stage' if stage else 'unstage'} requested=true" if row else "VCS_LINKED_INDEX requested=false"
        assert witness in result["output"] and "ERROR:" not in result["output"] and "live=0" in result["output"], case
        assert "VCS_LINKED_ADDITION unrelated_visible" not in result["output"], case
        assert before == snapshot() and git(primary, "for-each-ref", "--format=%(refname) %(objectname)") == refs, case
        assert git(project, "ls-files", "--stage", "--", sibling) == sibling_row, case
        assert disk == (local.readlink() if local.is_symlink() else local.read_bytes()), case
        assert not list(admin.glob("kotlin-stage-*")) and not list(admin.glob("kotlin-deletion-*")), case
        current = git(project, "ls-files", "--stage", "--", target)
        if allowed and stage:
            assert current.split()[:3] == ["100755", expected_oid, "0"], (case, current)
        elif allowed:
            assert not current and row_before, case
        else:
            assert current == row_before and (admin / "index").read_bytes() == index, case
        if case == "stage-ignored":
            (primary / ".git/info/exclude").write_text("")
        results[case] = {"exit": result["exit"], "changed": allowed, "disk_and_other_entries_preserved": True, "witness": witness}
    return results


LINKED_COMMIT_PROBE = r'''@tool
extends EditorPlugin

func _enter_tree() -> void:
    _run.call_deferred()

func _run() -> void:
    for frame in 8:
        await get_tree().process_frame
    var root := EditorInterface.get_base_control()
    var button: Button
    var message: TextEdit
    var amend: CheckButton
    for node in root.find_children("*", "Control", true, false):
        if node is CheckButton and node.text == "Amend":
            amend = node
        elif node is Button and node.text == "Commit Changes":
            button = node
        elif node is TextEdit and node.accessibility_name == "Commit Message":
            message = node
    if button == null or message == null or amend == null:
        print("VCS_LINKED_COMMIT requested=false")
        get_tree().quit(1)
        return
    var amending := FileAccess.file_exists("res://linked-commit-amend")
    amend.set_pressed_no_signal(amending)
    message.text = FileAccess.get_file_as_string("res://linked-commit-message")
    message.text_changed.emit()
    button.pressed.emit()
    print("VCS_LINKED_COMMIT requested=true amend=", amending)
    get_tree().quit(0)
'''


def check_linked_commit(engine, scratch, extension):
    primary = scratch / "commit-primary"
    primary.mkdir()
    git(primary, "init", "-q", "-b", "parity-main")
    git(primary, "config", "user.name", "Parity Probe")
    git(primary, "config", "user.email", "parity@example.invalid")
    target, sibling_path, deleted, added = 'tracked "改".txt', "sibling.txt", "old.txt", "new.txt"
    child_path = "modules/child"
    child_source = scratch / "commit-child-source"
    child_source.mkdir()
    git(child_source, "init", "-q", "-b", "child")
    (child_source / "keep.txt").write_text("child initial contents\n")
    git(child_source, "add", "keep.txt")
    child_oid = commit(child_source, "-m", "Child baseline")
    for name in (target, sibling_path, deleted):
        (primary / name).write_text("committed\n")
    git(primary, "add", "--", target, sibling_path, deleted)
    git(primary, "update-index", "--add", "--cacheinfo", f"160000,{child_oid},{child_path}")
    baseline = commit(primary, "-m", "Linked commit baseline")
    sibling = scratch / "commit-sibling"
    git(primary, "worktree", "add", "-qb", "sibling-topic", str(sibling), baseline)
    for repo, data in ((primary, "primary"), (sibling, "sibling")):
        (repo / sibling_path).write_text(f"{data} staged version\n")
        git(repo, "add", "--", sibling_path)
        (repo / sibling_path).write_text(f"{data} worktree version\n")
    common = primary / ".git"
    sibling_admin = Path(git(sibling, "rev-parse", "--absolute-git-dir").strip())
    hook_marker = scratch / "commit-hook-ran"
    for hook in ("pre-commit", "commit-msg", "post-commit", "reference-transaction"):
        script = common / "hooks" / hook
        script.write_text(f'#!/bin/sh\ntouch "{hook_marker}"\nexit 1\n')
        script.chmod(0o700)
    # Reference-transaction hooks installed here will intentionally block fixture Git too.
    # Set its path only in the tested repository configuration after arranging each case.
    hooks = common / "hooks"
    disabled_hooks = common / "held-hooks"
    hooks.rename(disabled_hooks)
    results = {}
    for case in ("ordinary", "no-grant", "detached", "duplicate-owner", "symbolic-branch", "index-lock",
                 "amend", "no-staged", "gitlink", "hidden-index"):
        project = scratch / f"commit-linked-{case}"
        branch = f"commit-{case}"
        attach = ("--detach",) if case == "detached" else ("-b", branch)
        git(primary, "worktree", "add", "-q", *attach, str(project), baseline)
        if case == "duplicate-owner":
            git(primary, "worktree", "add", "-q", "--force", str(scratch / "occupied-elsewhere"), branch)
        if case == "symbolic-branch":
            git(primary, "symbolic-ref", f"refs/heads/{branch}", "refs/heads/parity-main")
        prepare(project, extension, False)
        child = project / child_path
        git(project, "clone", "--no-hardlinks", "-q", str(child_source), child_path)
        (child / "keep.txt").write_bytes(b"user's nested edit\x00\r\n")
        admin = Path(git(project, "rev-parse", "--absolute-git-dir").strip())
        lock = admin / "index.lock"
        if case != "no-staged":
            (project / target).write_text("linked staged version\n")
            (project / added).write_bytes(b"versioned\x00addition\r\n")
            (project / deleted).unlink()
            git(project, "add", "-A", "--", target, added, deleted)
        (project / target).write_text("linked worktree version\n")
        if case == "gitlink":
            git(project, "update-index", "--cacheinfo", f"160000,{'1' * 40},{child_path}")
        if case == "hidden-index":
            git(project, "update-index", "--assume-unchanged", "--", sibling_path)
        if case == "index-lock":
            lock.write_bytes(b"owned by another process")
        if case == "amend":
            (project / "linked-commit-amend").touch()
        message = 'Keep linked work "改" $PATH\n\nCommit only the staged snapshot.'
        (project / "linked-commit-message").write_text(message)
        (project / "addons/probe/probe.gd").write_text(LINKED_COMMIT_PROBE)
        protected = (common / "HEAD", common / "index", common / "config", primary / sibling_path,
                     sibling_admin / "HEAD", sibling_admin / "index", sibling / sibling_path, admin / "HEAD",
                     admin / "index", admin / "gitdir", admin / "commondir", lock, project / ".git",
                     project / target, project / added, project / deleted, child / "keep.txt", child / ".git/HEAD",
                     child / ".git/config", child / ".git/index")
        def snapshot():
            return {path: path.read_bytes() if path.is_file() else None for path in protected}
        preservation = snapshot()
        def refs():
            return dict(row.split(" ", 1) for row in git(primary, "for-each-ref", "--format=%(refname) %(objectname)").splitlines())
        previous_refs = refs()
        index_tree = git(project, "write-tree").strip() if case == "ordinary" else ""
        # write-tree may refresh the cache-tree extension before the actual editor opens.
        preservation = snapshot()
        disabled_hooks.rename(hooks)
        try:
            result = run(engine, project, "--editor", write=case != "no-grant")
        finally:
            hooks.rename(disabled_hooks)
        output = result["output"]
        witness = f"VCS_LINKED_COMMIT requested=true amend={str(case == 'amend').lower()}"
        assert witness in output and "ERROR:" not in output and "live=0" in output, (case, output)
        assert snapshot() == preservation, case
        assert not list(admin.glob("kotlin-commit-*")) and not hook_marker.exists(), case
        head = git(project, "rev-parse", "HEAD").strip()
        allowed = case == "ordinary"
        if allowed:
            assert head != baseline and "KotlinGitStatus committed authorized linked worktree index" in output, case
            assert git(project, "rev-list", "--parents", "-n", "1", head).split() == [head, baseline], case
            assert git(project, "rev-parse", "HEAD^{tree}").strip() == index_tree, case
            assert git(project, "log", "-1", "--format=%B").rstrip("\n") == message, case
            assert git(project, "log", "-1", "--format=%an <%ae>").strip() == "Parity Probe <parity@example.invalid>", case
            previous_refs[f"refs/heads/{branch}"] = head
        else:
            assert head == baseline and "KotlinGitStatus refused commit: linked worktree" in output, (case, output)
        assert refs() == previous_refs, case
        results[case] = {"exit": result["exit"], "committed": allowed, "preserved": True, "witness": witness}
    return results


def check_linked_push(engine, scratch, extension, *, cases=None):
    results = {}
    case_names = ("absolute", "relative", "no-write", "no-remote-grant", "wrong-remote-grant", "detach",
                  "duplicate-branch", "force-request", "receiver-hook", "receiver-symbolic", "pushurl-override",
                  "non-fast-forward", "alias-remote")
    for case in case_names:
        if cases is not None and case not in cases:
            continue
        home = scratch / f"push-{case}"
        home.mkdir()
        (home / "home").mkdir()
        primary, project = home / "primary", home / "linked"
        bare, other = home / "receiver 金.git", home / "alternate.git"
        primary.mkdir()
        git(primary, "init", "-qb", "parity-main")
        git(home, "init", "--bare", "-q", str(bare))
        git(home, "init", "--bare", "-q", str(other))
        name = 'tracked "金".bin'
        (primary / name).write_bytes(b"starting commit\x00\r\n")
        git(primary, "add", "--", name)
        initial = commit(primary, "-m", "Start linked push")
        branch = "refs/heads/publish-linked"
        git(primary, "-c", "protocol.file.allow=always", "push", "-q", str(bare), f"{initial}:{branch}",
            f"{initial}:refs/heads/unchanged", f"{initial}:refs/tags/untouched")
        git(primary, "worktree", "add", "-qb", "publish-linked", str(project), initial)
        (project / name).write_bytes(b"published commit\x00\r\n")
        git(project, "add", "--", name)
        publish = commit(project, "-m", "Publish only the linked commit")
        if case == "detach":
            git(project, "switch", "-q", "--detach", publish)
        sibling = home / "sibling"
        if case == "duplicate-branch":
            git(primary, "worktree", "add", "-q", "--force", str(sibling), "publish-linked")
        else:
            git(primary, "worktree", "add", "-q", "--detach", str(sibling), initial)
        if case == "non-fast-forward":
            (sibling / name).write_bytes(b"published from a different branch\x00")
            git(sibling, "add", "--", name)
            diverged = commit(sibling, "-m", "Preserve the divergent receiver")
            git(sibling, "-c", "protocol.file.allow=always", "push", "-q", str(bare), f"{diverged}:{branch}")
        if case == "alias-remote":
            alias = home / "receiver-alias.git"
            alias.symlink_to(bare, target_is_directory=True)
            endpoint = str(alias)
        else:
            endpoint = f"../{bare.name}" if case == "relative" else str(bare)
        git(primary, "config", "remote.transfer.url", endpoint)
        if case == "pushurl-override":
            git(primary, "config", "remote.transfer.pushurl", other.as_uri())
        if case == "receiver-symbolic":
            git(bare, "symbolic-ref", branch, "refs/heads/unchanged")
        marker = home / "receiver-hook-ran"
        if case == "receiver-hook":
            hook = bare / "hooks/pre-receive"
            hook.write_text(f'#!/bin/sh\ntouch "{marker}"\n')
            hook.chmod(0o700)
        for repo in (primary, project, sibling):
            (repo / name).write_bytes(f"{repo.name} staged\0\r\n".encode())
            git(repo, "add", "--", name)
            (repo / name).write_bytes(f"{repo.name} newest disk\0\r\n".encode())
        prepare(project, extension, False)
        (project / "addons/probe/probe.gd").write_text(TRANSPORT_PROBE)
        action = "Force Push" if case == "force-request" else "Push"
        (project / "transport_action").write_text(action)
        admin = Path(git(project, "rev-parse", "--absolute-git-dir").strip())
        sibling_admin = Path(git(sibling, "rev-parse", "--absolute-git-dir").strip())
        protected = (primary / ".git/index", primary / ".git/HEAD", primary / ".git/config", primary / name,
                     project / ".git", admin / "index", admin / "HEAD", admin / "gitdir", admin / "commondir", project / name,
                     sibling / ".git", sibling_admin / "index", sibling_admin / "HEAD", sibling / name,
                     bare / "HEAD", bare / "config")
        before = {path: path.read_bytes() for path in protected}
        def refs(repo):
            return dict(row.split(" ", 1) for row in git(repo, "for-each-ref", "--format=%(refname) %(objectname)").splitlines())
        primary_refs, remote_refs = refs(primary), refs(bare)
        other_refs = refs(other)
        grant = None if case == "no-remote-grant" else other if case == "wrong-remote-grant" else bare
        result = run(engine, project, "--editor", write=case != "no-write", remote_root=grant)
        output = result["output"]
        witness = f"VCS_TRANSPORT action={action} invoked=true"
        assert witness in output and "ERROR:" not in output and "live=0" in output, (case, output)
        allowed = case in ("absolute", "relative")
        decision = "KotlinGitStatus pushed authorized linked local branch" if allowed else "KotlinGitStatus refused push: linked worktree"
        assert decision in output, (case, output)
        if allowed:
            remote_refs[branch] = publish
            assert git(bare, "cat-file", "-t", f"{publish}:{name}").strip() == "blob", case
        assert refs(bare) == remote_refs and refs(other) == other_refs and refs(primary) == primary_refs, case
        assert before == {path: path.read_bytes() for path in protected} and not marker.exists(), case
        assert not list(admin.glob("kotlin-transport-*")) and not (admin / "FETCH_HEAD").exists(), case
        results[case] = {"exit": result["exit"], "pushed": allowed,
                         "only_authorized_ref_changed": True, "local_and_receiver_metadata_preserved": True, "witness": witness}
    return results


@contextmanager
def linked_https_source(home, first_authenticated=None, *, host="127.0.0.1", proxy_header_presence=None):
    token = secrets.token_hex(20)
    helper = home / "linked-origin-helper"
    helper.write_text(f'#!/bin/sh\nif [ "$1" = get ]; then printf "username=parity\\npassword={token}\\n"; fi\n')
    helper.chmod(0o700)
    with https_backend(home, token, host, first_authenticated=first_authenticated,
                       proxy_header_presence=proxy_header_presence) as (origin, ca, requests):
        url = f"{origin}/authorized.git"
        yield url, {"GODOT_KOTLIN_VCS_HTTPS_REMOTE_URL": url, "GODOT_KOTLIN_VCS_HTTPS_CA_FILE": str(ca),
                    "GODOT_KOTLIN_VCS_HTTPS_HELPER": str(helper)}, requests, token


def check_linked_receive(engine, scratch, extension, *, cases=None, https=False, ssh_source=None, daemon_source=None):
    assert sum(bool(source) for source in (https, ssh_source, daemon_source)) <= 1
    protocol = "https" if https else "ssh" if ssh_source else "git" if daemon_source else "file"
    transport = {"https": "HTTPS", "ssh": "SSH", "git": "Git daemon", "file": "local"}[protocol]
    results = {}
    combinations = (
        "fetch-dirty", "fetch-first", "fetch-no-write", "fetch-no-remote-grant", "fetch-divergent-tracker",
        "fetch-symbolic-tracker", "fetch-symbolic-remote", "fetch-duplicate", "pull-same-tree", "pull-first", "pull-dirty",
        "pull-staged", "pull-hidden", "pull-different-tree", "pull-divergent", "pull-locked-tracker",
    )
    no_origin_request = {"fetch-no-write", "fetch-no-remote-grant", "fetch-wrong-remote-grant",
                         "fetch-symbolic-tracker", "fetch-duplicate", "pull-dirty", "pull-staged",
                         "pull-hidden", "fetch-project-http-refused", "fetch-untrusted-origin", "push-refused"}
    if https:
        combinations = (
            "fetch-no-write", "fetch-no-remote-grant", "fetch-wrong-remote-grant", "fetch-symbolic-tracker",
            "fetch-duplicate", "fetch-project-http-refused", "pull-dirty", "pull-staged", "pull-hidden",
            "fetch-untrusted-origin", "fetch-origin-helper-refused", "fetch-dirty", "fetch-first",
            "pull-same-tree", "pull-first", "pull-different-tree", "pull-locked-tracker", "fetch-divergent-tracker",
            "fetch-missing-remote-branch", "fetch-late-symbolic-tracker", "push-refused",
        )
    elif ssh_source:
        combinations = (
            "fetch-no-write", "fetch-no-remote-grant", "fetch-wrong-remote-grant", "fetch-symbolic-tracker",
            "fetch-duplicate", "fetch-unknown-host-key", "fetch-wrong-identity", "fetch-no-identity-grant",
            "pull-dirty", "pull-staged", "pull-hidden", "fetch-dirty", "fetch-first", "pull-same-tree", "pull-first",
            "pull-different-tree", "pull-locked-tracker", "fetch-divergent-tracker", "fetch-missing-remote-branch",
            "push-refused",
        )
        no_origin_request.update(("fetch-unknown-host-key", "fetch-wrong-identity", "fetch-no-identity-grant"))
    elif daemon_source:
        combinations = (
            "fetch-no-write", "fetch-no-remote-grant", "fetch-wrong-remote-grant", "fetch-no-commit-pin",
            "fetch-invalid-commit-pin", "fetch-wrong-hash-format", "fetch-nonnumeric-authority",
            "fetch-project-gitproxy", "fetch-project-fsck-override", "fetch-symbolic-tracker", "fetch-duplicate", "fetch-wrong-commit-pin",
            "fetch-missing-remote-branch", "pull-dirty", "pull-staged", "pull-hidden", "fetch-dirty",
            "fetch-first", "fetch-sha256", "pull-first", "pull-same-tree", "pull-different-tree",
            "pull-locked-tracker", "push-refused",
        )
        no_origin_request.update(("fetch-no-commit-pin", "fetch-invalid-commit-pin", "fetch-wrong-hash-format",
                                  "fetch-nonnumeric-authority", "fetch-noncanonical-ipv6", "fetch-project-gitproxy", "fetch-project-fsck-override"))
    if daemon_source and cases is not None and "fetch-noncanonical-ipv6" in cases:
        combinations += ("fetch-noncanonical-ipv6",)
    for case in combinations:
        if cases is not None and case not in cases:
            continue
        action = case.partition("-")[0].title()
        selected = case in ("fetch-dirty", "fetch-first", "fetch-sha256", "pull-same-tree", "pull-first")
        home = scratch / f"receive-{case}"
        home.mkdir()
        (home / "home").mkdir()
        primary, project, sibling = home / "primary", home / "linked", home / "sibling"
        remote = home / ("authorized.git" if transport != "local" else "source 金.git")
        primary.mkdir()
        format_options = ["--object-format=sha256"] if case == "fetch-sha256" else []
        git(primary, "init", *format_options, "-qb", "parity-main")
        git(home, "init", *format_options, "--bare", "-q", str(remote))
        name = 'tracked "金".bin'
        data = b"retained\x00\r\n"
        (primary / name).write_bytes(data)
        git(primary, "add", "--", name)
        base = commit(primary, "-m", "Start linked receive")
        branch, tracking = "refs/heads/receive-linked", "refs/remotes/transfer/receive-linked"
        git(primary, "worktree", "add", "-qb", "receive-linked", str(project), base)
        if case == "fetch-duplicate":
            git(primary, "worktree", "add", "-q", "--force", str(sibling), "receive-linked")
        else:
            git(primary, "worktree", "add", "-q", "--detach", str(sibling), base)
        if case in ("fetch-divergent-tracker", "pull-divergent"):
            local = commit(project, "--allow-empty", "-m", "Separate local revision")
        else:
            local = base
        # The incoming revision is exclusive to the server until Git imports it.
        outside = home / "outside"
        git(home, "clone", "--no-hardlinks", "-q", str(primary), str(outside))
        git(outside, "switch", "-q", "--detach", base)
        if case == "pull-different-tree":
            (outside / name).write_bytes(b"remote asset update\x00")
            git(outside, "add", "--", name)
        incoming = commit(outside, "--allow-empty", "-m", "Remote revision")
        advertisement = "refs/heads/different-branch" if case == "fetch-missing-remote-branch" else branch
        git(outside, "-c", "protocol.file.allow=always", "push", "-q", str(remote), f"{incoming}:{advertisement}",
            f"{base}:refs/heads/elsewhere", f"{incoming}:refs/tags/unselected")
        if case == "fetch-symbolic-remote":
            git(remote, "symbolic-ref", branch, "refs/heads/elsewhere")
        if case == "fetch-project-http-refused":
            git(primary, "config", "http.sslVerify", "false")
        if case == "fetch-project-gitproxy":
            git(primary, "config", "core.gitProxy", "/usr/bin/false")
        if case == "fetch-project-fsck-override":
            git(primary, "config", "fetch.fsck.skipList", str(home / "skip-list"))
        if case == "fetch-symbolic-tracker":
            git(primary, "symbolic-ref", tracking, "refs/heads/parity-main")
        elif case not in ("fetch-first", "pull-first"):
            previous = local if case == "fetch-divergent-tracker" else base
            git(primary, "update-ref", tracking, previous)
        for unrelated in (primary, sibling):
            (unrelated / name).write_bytes(f"{unrelated.name} staged\0\r\n".encode())
            git(unrelated, "add", "--", name)
            (unrelated / name).write_bytes(f"{unrelated.name} disk\0\r\n".encode())
        if case in ("fetch-dirty", "pull-staged"):
            (project / name).write_bytes(b"user staged\x00")
            git(project, "add", "--", name)
        if case == "pull-hidden":
            git(project, "update-index", "--assume-unchanged", "--", name)
        if case in ("fetch-dirty", "pull-dirty", "pull-hidden"):
            (project / name).write_bytes(b"user newest disk\x00")
        (project / "loose.txt").write_bytes(b"untracked user file remains")
        prepare(project, extension, False)
        (project / "addons/probe/probe.gd").write_text(TRANSPORT_PROBE)
        (project / "transport_action").write_text(action)
        admin = Path(git(project, "rev-parse", "--absolute-git-dir").strip())
        sibling_admin = Path(git(sibling, "rev-parse", "--absolute-git-dir").strip())
        (admin / "FETCH_HEAD").write_text("preserve previously fetched worktree state\n")
        (primary / ".git/FETCH_HEAD").write_text("preserve previously fetched primary state\n")
        lock = primary / ".git" / f"{tracking}.lock"
        if case == "pull-locked-tracker":
            lock.parent.mkdir(parents=True, exist_ok=True)
            lock.write_bytes(b"owned by another writer")
            if https:
                # The controller deadline must win over Git's configured lock wait.
                git(primary, "config", "core.filesRefLockTimeout", "120000")
        protected = (project / name, project / "loose.txt", project / ".git", admin / "index", admin / "HEAD",
                     admin / "gitdir", admin / "FETCH_HEAD", sibling / name, sibling_admin / "index", sibling_admin / "HEAD",
                     primary / name, primary / ".git/index", primary / ".git/HEAD", primary / ".git/config", primary / ".git/FETCH_HEAD",
                     remote / "HEAD", remote / "config", lock)
        def snapshot():
            return {path: path.read_bytes() if path.is_file() else None for path in protected}
        def refs(repo):
            return dict(row.split(" ", 1) for row in git(repo, "for-each-ref", "--format=%(refname) %(objectname)").splitlines())
        def move_tracker_to_symbolic_after_preflight():
            git(primary, "symbolic-ref", tracking, "refs/heads/parity-main")
        change_tracker = move_tracker_to_symbolic_after_preflight if case == "fetch-late-symbolic-tracker" else None
        if https:
            endpoint = linked_https_source(home, change_tracker)
        elif ssh_source:
            endpoint = ssh_source(home, remote, case)
        elif daemon_source:
            endpoint = daemon_source(home, remote, case, base, incoming)
        else:
            endpoint = nullcontext((remote.as_uri(), {}, [], ""))
        with endpoint as (url, options, contacts, token):
            git(primary, "config", "remote.transfer.url", url)
            url_key = f"GODOT_KOTLIN_VCS_{protocol.upper()}_REMOTE_URL"
            if case == "fetch-no-remote-grant":
                options.pop(url_key, None)
            if case == "fetch-wrong-remote-grant":
                options[url_key] = f"{url}-refused"
            if case == "fetch-untrusted-origin":
                del options["GODOT_KOTLIN_VCS_HTTPS_CA_FILE"]
            if case == "fetch-origin-helper-refused":
                del options["GODOT_KOTLIN_VCS_HTTPS_HELPER"]
            before, local_refs, remote_refs = snapshot(), refs(primary), refs(remote)
            grant = None if transport != "local" or case == "fetch-no-remote-grant" else remote
            result = run(engine, project, "--editor", write=case != "fetch-no-write", remote_root=grant,
                         launch_options=options)
            output = result["output"]
            marker = f"VCS_TRANSPORT action={action} invoked=true"
            decision = (f"fetched authorized linked {transport} branch" if action == "Fetch" else
                        "pulled authorized linked same-tree fast-forward")
            if action == "Pull" and transport != "local":
                decision += f" via {transport}"
            if not selected:
                decision = f"refused {action.lower()}: linked worktree"
            record = witness(result, marker, decision)
            if https:
                assert token not in output, case
                authenticated = sum(kind == "authenticated" for kind, _ in contacts)
                if case in no_origin_request:
                    assert not contacts, case
                elif case == "fetch-origin-helper-refused":
                    assert contacts and not authenticated, case
                else:
                    assert authenticated, case
                record.update(origin_requests=len(contacts), authenticated_origin_requests=authenticated)
            elif ssh_source:
                commands = contacts.read_text().splitlines() if contacts.exists() else []
                if case in no_origin_request:
                    assert not commands, case
                else:
                    assert commands and set(commands) == {"upload-pack"}, case
                record["authenticated_uploads"] = len(commands)
            elif daemon_source:
                commands = contacts.read_text()
                uploads = commands.count("Request upload-pack")
                assert "Request receive-pack" not in commands, case
                if case in no_origin_request:
                    assert uploads == 0, case
                elif case in ("fetch-wrong-commit-pin", "fetch-missing-remote-branch"):
                    assert uploads == 1, case
                else:
                    assert uploads >= 2, case
                if case in no_origin_request or case in ("fetch-wrong-commit-pin", "fetch-missing-remote-branch"):
                    absent = subprocess.run(["/usr/bin/git", "-C", str(project), "cat-file", "-t", incoming],
                                            capture_output=True, text=True, timeout=4)
                    assert absent.returncode != 0, case
                    record["incoming_not_imported"] = True
                record["upload_pack_requests"] = uploads
            else:
                record["witness"] = marker
            if selected:
                local_refs[tracking] = incoming
                if action == "Pull":
                    local_refs[branch] = incoming
                assert git(project, "cat-file", "-t", incoming).strip() == "commit", case
            assert refs(primary) == local_refs and refs(remote) == remote_refs, case
            assert snapshot() == before and not list(admin.glob("kotlin-transport-*")), case
        if case in ("fetch-symbolic-tracker", "fetch-late-symbolic-tracker"):
            assert git(primary, "symbolic-ref", tracking).strip() == "refs/heads/parity-main", case
            if https:
                record["symbolic_tracker_preserved"] = True
        results[case] = {**record, "applied": selected, "only_expected_refs_changed": True,
                         "disk_index_and_fetch_head_preserved": True}
    return results


def check_linked_discard(engine, scratch, extension, *, cases=None):
    primary = scratch / "discard-primary"
    primary.mkdir()
    git(primary, "init", "-q", "-b", "parity-main")
    target = 'tracked "復".txt'
    sibling = "sibling.txt"
    for name in (target, sibling):
        (primary / name).write_bytes(b"committed\n")
    git(primary, "add", "--", target, sibling)
    commit(primary, "-m", "Linked discard baseline")
    (primary / target).write_bytes(b"primary index version\n")
    git(primary, "add", "--", target)
    (primary / target).write_bytes(b"primary worktree version\n")
    expected_cases = ("restore-edit", "restore-deletion", "no-write-grant", "no-discard-grant",
                      "index-lock", "unsaved-buffer", "directory-collision")
    outcomes = {}
    for name in expected_cases:
        if cases is not None and name not in cases:
            continue
        project = scratch / f"discard-linked-{name}"
        git(primary, "worktree", "add", "-qb", f"discard-{name}", str(project), "HEAD")
        prepare(project, extension, False)
        (project / "addons/probe/probe.gd").write_text(DISCARD_PROBE)
        (project / "discard_path").write_text(target)
        modified = project / target
        staged_payload = b"selected staged version\n"
        modified.write_bytes(staged_payload)
        (project / sibling).write_bytes(b"unrelated staged version\n")
        git(project, "add", "--", target, sibling)
        disk = b"selected working copy\n"
        modified.write_bytes(disk)
        if name in ("restore-deletion", "directory-collision"):
            modified.unlink()
        if name == "directory-collision":
            modified.mkdir()
            (modified / "user.txt").write_bytes(b"keep local data\n")
        dirty = name == "unsaved-buffer"
        unsaved = project / "discard-unsaved.gd"
        if dirty:
            unsaved.write_text("extends Node\n")
        admin = Path(git(project, "rev-parse", "--absolute-git-dir").strip())
        lock = admin / "index.lock"
        if name == "index-lock":
            lock.write_bytes(b"held by another process")
        preserved = (primary / ".git/HEAD", primary / ".git/index", primary / target,
                     admin / "HEAD", admin / "gitdir", admin / "commondir", project / ".git", project / sibling)
        snapshot = {file: file.read_bytes() for file in preserved}
        refs = git(primary, "for-each-ref", "--format=%(refname) %(objectname)")
        before = (admin / "index").read_bytes()
        staged = git(project, "ls-files", "--stage", "-z")
        grant = {} if name == "no-discard-grant" else {"GODOT_KOTLIN_VCS_DISCARD_ROOT": str(project)}
        result = run(engine, project, "--editor", write=name != "no-write-grant", launch_options=grant)
        marker = "VCS_DISCARD discard_rows=1 clicked=true " + f"dirty={str(dirty).lower()} preserved=true ok=true"
        assert marker in result["output"] and "ERROR:" not in result["output"], (name, result["output"])
        assert "live=0" in result["output"]
        assert all(file.read_bytes() == data for file, data in snapshot.items()), name
        assert git(primary, "for-each-ref", "--format=%(refname) %(objectname)") == refs, name
        assert git(project, "ls-files", "--stage", "-z") == staged, name
        restored = name in ("restore-edit", "restore-deletion")
        if restored:
            assert modified.read_bytes() == staged_payload, name
        else:
            assert (admin / "index").read_bytes() == before, name
            if name == "directory-collision":
                assert (modified / "user.txt").read_bytes() == b"keep local data\n"
            else:
                assert modified.read_bytes() == disk, name
        if name == "index-lock":
            assert lock.read_bytes() == b"held by another process"
        if dirty:
            assert unsaved.read_text() == "extends Node\n"
        outcomes[name] = {"exit": result["exit"], "restored": restored,
                          "primary_refs_and_staged_entries_preserved": True, "witness": marker}
    return outcomes


LINKED_REMOTE_ADD_PROBE = """@tool
extends EditorPlugin

func _enter_tree() -> void:
    _run.call_deferred()

func _run() -> void:
    for frame in 8:
        await get_tree().process_frame
    var base := EditorInterface.get_base_control()
    var dialog: AcceptDialog
    var remote_name: LineEdit
    var remote_url: LineEdit
    var remotes: OptionButton
    for candidate in base.find_children("*", "AcceptDialog", true, false):
        if candidate.title == "Create New Remote":
            dialog = candidate
    for candidate in base.find_children("*", "LineEdit", true, false):
        if candidate.accessibility_name == "Remote Name":
            remote_name = candidate
        if candidate.accessibility_name == "Remote URL":
            remote_url = candidate
    for candidate in base.find_children("*", "OptionButton", true, false):
        if candidate.tooltip_text == "Remotes":
            remotes = candidate
    if dialog == null or remote_name == null or remote_url == null or remotes == null:
        print("VCS_LINKED_REMOTE_ADD controls_missing=true")
        get_tree().quit(2)
        return
    remote_name.text = FileAccess.get_file_as_string("res://linked-remote-name")
    remote_url.text = FileAccess.get_file_as_string("res://linked-remote-url")
    dialog.get_ok_button().pressed.emit()
    var available := false
    for item in remotes.item_count:
        available = available or remotes.get_item_text(item) == "dock-local"
    print("VCS_LINKED_REMOTE_ADD requested=true available=", available)
    get_tree().quit(0)
"""


def check_linked_remote_add(engine, scratch, extension, *, cases=None):
    bare = scratch / "authorized remote.git"
    bare.mkdir()
    git(bare, "init", "--bare", "-q")
    results = {}
    for case in ("absent-config", "existing-config", "no-write", "wrong-endpoint", "missing-extension",
                 "shared-name", "worktree-name", "shared-lock", "worktree-lock", "worktree-symlink",
                 "worktree-hardlink", "crlf-continuation", "url-rewrite", "included-config", "existing-tracker", "network-url"):
        if cases is not None and case not in cases:
            continue
        primary = scratch / f"remote-primary-{case}"
        primary.mkdir()
        git(primary, "init", "-qb", "parity-main")
        (primary / "asset.txt").write_bytes(b"fixture baseline\n")
        git(primary, "add", "asset.txt")
        baseline = commit(primary, "-m", "Worktree remote fixture")
        (primary / "asset.txt").write_bytes(b"primary staged bytes\n")
        git(primary, "add", "asset.txt")
        linked = scratch / f"remote-linked-{case}"
        sibling = scratch / f"remote-sibling-{case}"
        git(primary, "worktree", "add", "-qb", "linked", str(linked), baseline)
        git(primary, "worktree", "add", "-qb", "sibling", str(sibling), baseline)
        if case != "missing-extension":
            git(primary, "config", "extensions.worktreeConfig", "true")
        admin = Path(git(linked, "rev-parse", "--absolute-git-dir").strip())
        sibling_admin = Path(git(sibling, "rev-parse", "--absolute-git-dir").strip())
        config = admin / "config.worktree"
        shared = primary / ".git/config"
        shared_lock = shared.with_suffix(".lock")
        worktree_lock = admin / "config.worktree.lock"
        foreign = scratch / f"foreign-{case}"
        foreign.write_bytes(b"[parity]\n\tsentinel = foreign\n")
        (linked / "asset.txt").write_bytes(b"linked staged bytes\n")
        git(linked, "add", "asset.txt")
        (linked / "asset.txt").write_bytes(b"linked disk bytes\n")
        if case == "existing-config":
            config.write_bytes(b"# preserve comments and spacing\n[parity]\n\tsentinel = written\n")
            config.chmod(0o640)
        if case == "crlf-continuation":
            config.write_bytes(b"[parity]\r\n\tsentinel = untouched\\\r\n")
            assert git(linked, "config", "--worktree", "--get", "parity.sentinel").strip() == "untouched"
        if case == "shared-name":
            git(primary, "config", "remote.dock-local.url", "https://example.invalid/shared")
        if case == "worktree-name":
            git(linked, "config", "--worktree", "remote.dock-local.url", "https://example.invalid/linked")
        if case == "shared-lock":
            shared_lock.write_bytes(b"held by another writer")
        if case == "worktree-lock":
            worktree_lock.write_bytes(b"held by another writer")
        if case == "worktree-symlink":
            config.symlink_to(foreign)
        if case == "worktree-hardlink":
            config.hardlink_to(foreign)
        if case == "url-rewrite":
            git(primary, "config", "url.https://example.invalid/.insteadOf", "file://")
        if case == "included-config":
            git(primary, "config", "include.path", str(foreign))
        if case == "existing-tracker":
            git(primary, "update-ref", "refs/remotes/dock-local/parity-main", baseline)
        url = bare.as_uri() if case == "existing-config" else str(bare)
        if case == "wrong-endpoint":
            url = str(scratch / "different.git")
        if case == "network-url":
            url = "https://example.invalid/local-only"
        prepare(linked, extension, False)
        (linked / "addons/probe/probe.gd").write_text(LINKED_REMOTE_ADD_PROBE)
        (linked / "linked-remote-name").write_text("dock-local")
        (linked / "linked-remote-url").write_text(url)
        protected = [shared, shared_lock, worktree_lock, admin / "index", admin / "HEAD", admin / "gitdir",
                     sibling_admin / "HEAD", sibling_admin / "index", sibling_admin / "config.worktree",
                     primary / ".git/HEAD", primary / ".git/index", primary / "asset.txt",
                     linked / "asset.txt", sibling / "asset.txt", linked / ".git", foreign]
        def snapshot(path):
            if path.is_symlink():
                return ("symlink", path.readlink())
            return (path.stat().st_ino, path.stat().st_mode, path.read_bytes()) if path.is_file() else None
        before = [snapshot(path) for path in protected]
        old_config = snapshot(config)
        previous_remotes = git(linked, "remote").splitlines()
        old_refs = git(primary, "show-ref")
        old_dest_refs = git(bare, "for-each-ref")
        result = run(engine, linked, "--editor", write=case != "no-write", remote_root=bare)
        accepted = case in ("absent-config", "existing-config")
        visible = accepted or "dock-local" in previous_remotes
        witness = f"VCS_LINKED_REMOTE_ADD requested=true available={str(visible).lower()}"
        assert witness in result["output"] and "ERROR:" not in result["output"] and "live=0" in result["output"], case
        assert ("KotlinGitStatus added authorized linked worktree remote" in result["output"]) == accepted, case
        assert [snapshot(path) for path in protected] == before, case
        assert git(primary, "show-ref") == old_refs and git(bare, "for-each-ref") == old_dest_refs, case
        if accepted:
            old_bytes = old_config[2] if old_config else b""
            assert config.read_bytes() == old_bytes + f'[remote "dock-local"]\n\turl = {bare.as_uri()}\n'.encode(), case
            assert config.stat().st_mode & 0o777 == (old_config[1] & 0o777 if old_config else 0o600), case
            assert git(linked, "config", "--worktree", "--get-all", "remote.dock-local.url").strip() == bare.as_uri(), case
            assert "dock-local" not in git(primary, "remote").splitlines(), case
            assert "dock-local" not in git(sibling, "remote").splitlines(), case
        else:
            assert snapshot(config) == old_config, case
        results[case] = {"exit": result["exit"], "added": accepted, "witness": witness,
                         "private_config_only": True, "common_config_refs_indices_assets_and_other_worktrees_preserved": True}
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence", type=Path, required=True)
    focusing = parser.add_mutually_exclusive_group()
    focusing.add_argument("--https-credential-scope-only", action="store_true")
    focusing.add_argument("--linked-remote-add-only", action="store_true")
    focusing.add_argument("--linked-commit-only", action="store_true")
    focusing.add_argument("--linked-deletion-only", action="store_true")
    focusing.add_argument("--linked-addition-only", action="store_true")
    focusing.add_argument("--linked-push-only", action="store_true")
    focusing.add_argument("--linked-transport-only", action="store_true")
    focusing.add_argument("--linked-tracked-only", action="store_true")
    focusing.add_argument("--linked-https-receive-only", action="store_true")
    focusing.add_argument("--mapped-loopback-socks-only", action="store_true")
    focusing.add_argument("--nonloopback-socks-host", type=nonloopback_socks_host,
                          help="run the anonymous SOCKS check on this Mac's exact IPv4 or IPv6 address")
    args = parser.parse_args()
    extension = ROOT / "test-project/addons/godot-kotlin"
    with tempfile.TemporaryDirectory(prefix="godot-vcs-advanced-") as directory:
        scratch = Path(directory).resolve()
        (scratch / "home").mkdir()
        app = scratch / "Godot.app"
        shutil.copytree(ROOT / "tools/Godot.app", app, symlinks=True)
        (scratch / "_sc_").touch()
        engine = app / "Contents/MacOS/Godot"
        if args.https_credential_scope_only:
            results = {host: check_https(engine, scratch / directory, extension, host=host, credential_scope_only=True)
                       for host, directory in (("127.0.0.1", "ipv4"), ("::1", "ipv6"))}
            results["fe80::1%lo0"] = check_scoped_https(engine, scratch / "scoped", extension)
            library = extension / "bin/debug/libgodot_kotlin_binding.dylib"
            evidence = {"engine": EXPECTED_VERSION, "library_sha256": hashlib.sha256(library.read_bytes()).hexdigest(),
                        "cases": results}
            args.evidence.write_text(json.dumps(evidence, ensure_ascii=False, indent=2) + "\n")
            print(f"VCS_HTTPS_CREDENTIAL_SCOPE cases={sum(map(len, results.values()))} failures=0")
            return
        if args.linked_https_receive_only:
            results = check_linked_receive(engine, scratch, extension, https=True)
            library = extension / "bin/debug/libgodot_kotlin_binding.dylib"
            evidence = {"engine": EXPECTED_VERSION, "library_sha256": hashlib.sha256(library.read_bytes()).hexdigest(),
                        "linked_https_receive": results}
            args.evidence.write_text(json.dumps(evidence, ensure_ascii=False, indent=2) + "\n")
            print(f"VCS_LINKED_HTTPS_RECEIVE cases={len(results)} failures=0")
            return
        if args.mapped_loopback_socks_only:
            results = check_https(engine, scratch, extension, mapped_socks_only=True)
            library = extension / "bin/debug/libgodot_kotlin_binding.dylib"
            evidence = {"engine": EXPECTED_VERSION, "proxy_host_scope": "IPv4-mapped IPv6 loopback only",
                        "library_sha256": hashlib.sha256(library.read_bytes()).hexdigest(), "cases": results}
            args.evidence.write_text(json.dumps(evidence, ensure_ascii=False, indent=2) + "\n")
            print(f"VCS_MAPPED_LOOPBACK_SOCKS cases={len(results)} failures=0")
            return
        if args.nonloopback_socks_host:
            results = check_nonloopback_socks(engine, scratch, extension, args.nonloopback_socks_host)
            library = extension / "bin/debug/libgodot_kotlin_binding.dylib"
            family = ipaddress.ip_address(args.nonloopback_socks_host).version
            evidence = {"engine": EXPECTED_VERSION, "proxy_host_scope": f"same Mac, non-loopback IPv{family}",
                        "library_sha256": hashlib.sha256(library.read_bytes()).hexdigest(), "cases": results}
            args.evidence.write_text(json.dumps(evidence, ensure_ascii=False, indent=2) + "\n")
            print(f"VCS_ANONYMOUS_IPV{family}_SOCKS cases={len(results)} failures=0")
            return
        if args.linked_remote_add_only:
            results = check_linked_remote_add(engine, scratch, extension)
            library = extension / "bin/debug/libgodot_kotlin_binding.dylib"
            evidence = {"engine": EXPECTED_VERSION, "library_sha256": hashlib.sha256(library.read_bytes()).hexdigest(),
                        "linked_remote_add": results}
            args.evidence.write_text(json.dumps(evidence, ensure_ascii=False, indent=2) + "\n")
            print(f"VCS_LINKED_REMOTE_ADD_RESULT cases={len(results)} failures=0")
            return
        if args.linked_commit_only:
            results = check_linked_commit(engine, scratch, extension)
            args.evidence.write_text(json.dumps({"linked_commit": results}, ensure_ascii=False, indent=2) + "\n")
            return
        if args.linked_deletion_only:
            results = check_linked_deletion(engine, scratch, extension)
            args.evidence.write_text(json.dumps({"linked_deletion": results}, ensure_ascii=False, indent=2) + "\n")
            return
        if args.linked_addition_only:
            results = check_linked_addition(engine, scratch, extension)
            args.evidence.write_text(json.dumps({"linked_addition": results}, ensure_ascii=False, indent=2) + "\n")
            return
        if args.linked_tracked_only:
            tracked = {"linked_index": check_linked_index(engine, scratch, extension),
                       "linked_discard": check_linked_discard(engine, scratch, extension)}
            args.evidence.write_text(json.dumps(tracked, ensure_ascii=False, indent=2) + "\n")
            return
        if args.linked_push_only:
            results = check_linked_push(engine, scratch, extension)
            args.evidence.write_text(json.dumps({"linked_push": results}, ensure_ascii=False, indent=2) + "\n")
            return
        if args.linked_transport_only:
            results = {"linked_push": check_linked_push(engine, scratch, extension),
                       "linked_receive": check_linked_receive(engine, scratch, extension)}
            args.evidence.write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n")
            return
        data = {"engine": EXPECTED_VERSION,
                "library_sha256": hashlib.sha256((extension / "bin/debug/libgodot_kotlin_binding.dylib").read_bytes()).hexdigest(),
                "checkout": check_checkout(engine, scratch, extension),
                "checkout_spelling": check_checkout_spelling(engine, scratch, extension),
                "linked_checkout": check_linked_checkout(engine, scratch, extension),
                "linked_index": check_linked_index(engine, scratch, extension),
                "linked_deletion": check_linked_deletion(engine, scratch, extension),
                "linked_addition": check_linked_addition(engine, scratch, extension),
                "linked_remote_add": check_linked_remote_add(engine, scratch, extension),
                "linked_commit": check_linked_commit(engine, scratch, extension),
                "linked_push": check_linked_push(engine, scratch, extension),
                "linked_receive": check_linked_receive(engine, scratch, extension),
                "linked_discard": check_linked_discard(engine, scratch, extension),
                "gitlink_checkout": check_unpopulated_gitlink_checkout(engine, scratch, extension),
                "prealigned_gitlink_checkout": check_prealigned_gitlink_checkout(engine, scratch, extension),
                "https": check_https(engine, scratch, extension),
                "https_ipv6": check_https(engine, scratch / "ipv6", extension, host="::1"),
                "https_scoped_ipv6": check_scoped_https(engine, scratch / "scoped-ipv6", extension)}
    args.evidence.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")
    print(f"VCS_ADVANCED_RESULT checkout={len(data['checkout'])} linked_checkout={len(data['linked_checkout'])} linked_remote_add={len(data['linked_remote_add'])} linked_index={len(data['linked_index'])} linked_discard={len(data['linked_discard'])} gitlink_checkout={len(data['gitlink_checkout'])} prealigned_gitlink_checkout={len(data['prealigned_gitlink_checkout'])} https={len(data['https'])} https_ipv6={len(data['https_ipv6'])} https_scoped_ipv6={len(data['https_scoped_ipv6'])} failures=0")


if __name__ == "__main__":
    main()
