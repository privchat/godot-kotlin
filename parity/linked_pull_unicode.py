#!/usr/bin/env python3
"""Exercise exact UTF-8 and spaced filename Pull and recovery on macOS."""

import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import unicodedata
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import linked_pull_apply as writer
import linked_pull_recovery as recovery
from parity.linked_pull_history_gc import prune
from parity.linked_pull_modes import AUTHOR
from parity.linked_pull_recovery import BRANCH, TRACKER, grants, run_git, snapshot
from parity.linked_pull_retire import invoke
from parity.linked_pull_rollback import wait_ref_locks
from parity.linked_pull_tree_spelling import aliased_pair

NAMES = ("Café notes.bin", "城市 区域.bin")
OLD, NEW, EDIT = b"original\x00", b"incoming\x00", b"late edit\x00"
CASES = ("publish", "resume", "rollback", "pruned-archive", "requires-opt-in", "normalized-alias", "tree-alias",
         "pathspec-punctuation", "control-character", "excessive-utf8")


def filenames(case):
    names = {
        "pathspec-punctuation": "Café*.bin",
        "control-character": "Cafe\tnotes.bin",
        "excessive-utf8": "城" * 43,
    }
    return (names.get(case, NAMES[0]), NAMES[1])


def fixture(root, names):
    primary, linked, source = (root / name for name in ("primary", "linked", "source"))
    run_git(root, "init", "-qb", "main", str(primary))
    # Record the filesystem spelling exactly, including a fixture's unapproved shapes.
    run_git(primary, "config", "core.precomposeUnicode", "false")
    for name in names:
        (primary / name).write_bytes(OLD)
    (primary / "unrelated.txt").write_bytes(b"unrelated")
    run_git(primary, "add", ".")
    run_git(primary, *AUTHOR, "commit", "-qm", "original paths")
    old = run_git(primary, "rev-parse", "HEAD")
    run_git(primary, "worktree", "add", "-qb", BRANCH.removeprefix("refs/heads/"), str(linked), old)
    run_git(root, "clone", "--no-hardlinks", "-q", str(primary), str(source))
    run_git(source, "config", "core.precomposeUnicode", "false")
    for name in names:
        (source / name).write_bytes(NEW)
    run_git(source, "add", ".")
    run_git(source, *AUTHOR, "commit", "-qm", "incoming paths")
    new = run_git(source, "rev-parse", "HEAD")
    run_git(linked, "fetch", "-q", "--no-write-fetch-head", str(source), new)
    run_git(linked, "update-ref", TRACKER, new)
    (linked / "unrelated.txt").write_bytes(EDIT)
    return primary, linked, Path(run_git(linked, "rev-parse", "--absolute-git-dir")), old, new


def worker(root, old, new):
    linked = root / "linked"
    os.environ.update(grants(linked))

    def checkpoint(phase):
        if phase == "file-1":
            os.kill(os.getpid(), signal.SIGKILL)

    writer.apply(linked, TRACKER, old, new, multi=True, allow_utf8_paths=True, checkpoint=checkpoint)
    raise AssertionError("file exchange did not reach the interruption point")


def check(case):
    with tempfile.TemporaryDirectory(prefix="godot-linked-unicode-") as scratch:
        root = Path(scratch).resolve()
        names = filenames(case)
        primary, linked, admin, old, new = fixture(root, names)
        assert all(name in os.listdir(linked) for name in names), case
        paths = [linked / name for name in names]
        if case == "tree-alias":
            alias = unicodedata.normalize("NFD", names[0])
            old, new = aliased_pair(root, linked, old, new, names[0], alias)
            assert alias not in os.listdir(linked)
        if case == "normalized-alias":
            target = linked / unicodedata.normalize("NFD", paths[0].name)
            intermediate = linked / "intermediate"
            paths[0].rename(intermediate)
            intermediate.rename(target)
            assert target.name in os.listdir(linked) and paths[0].name not in os.listdir(linked)
            paths = [target, paths[1]]
        protected = snapshot([primary / ".git/index", linked / "unrelated.txt", *(primary / name for name in names)])
        live = snapshot([admin / "index", admin / "HEAD", *paths])
        refs = run_git(primary, "show-ref")
        grants_cli = ("--tracker", TRACKER, "--expect-old", old, "--expect-incoming", new)
        expected_commits = ("--expect-old", old, "--expect-incoming", new)
        allowed = case in ("publish", "resume", "rollback", "pruned-archive")
        slot = "rolled-back" if case == "rollback" else "completed"
        # Keep a real descriptor to the original file while the checked-out path moves.
        with paths[0].open("r+b") as editor:
            if case in ("resume", "rollback"):
                killed = subprocess.run([sys.executable, __file__, "--worker", str(root), old, new],
                                        capture_output=True, timeout=20)
                assert killed.returncode == -signal.SIGKILL and not killed.stderr, killed.stderr
                wait_ref_locks(primary, admin)
                if case == "resume":
                    code, report = invoke("linked_pull_apply.py", linked, *grants_cli, "--resume")
                else:
                    code, report = invoke("linked_pull_rollback.py", linked, *expected_commits)
            else:
                option = () if case == "requires-opt-in" else ("--allow-utf8-paths",)
                code, report = invoke("linked_pull_apply.py", linked, *grants_cli, "--multi-file", *option)
            assert code == int(not allowed), (case, report)
            if case == "pruned-archive":
                editor.write(EDIT)
                editor.flush()
                os.fsync(editor.fileno())
        assert snapshot(protected) == protected, case
        if not allowed:
            assert report["state"] == "refused" and snapshot(live) == live, case
            assert run_git(primary, "show-ref") == refs, case
            assert not any((admin / name).exists() for name in recovery.SLOTS.values()), case
        else:
            assert run_git(linked, "rev-parse", BRANCH) == (old if slot == "rolled-back" else new), case
            assert all(path.read_bytes() == (OLD if slot == "rolled-back" else NEW) for path in paths), case
            selection = ("--sealed-slot", slot)
            if case == "pruned-archive":
                code, preview = invoke("linked_pull_retire.py", linked, *expected_commits, "--slot", slot, "--preview")
                assert code == 0, preview
                archive_id = preview["archive_id"]
                code, retired = invoke("linked_pull_retire.py", linked, *expected_commits, "--slot", slot,
                                       "--archive-id", archive_id)
                assert code == 0, retired
                prune(primary, linked, admin, old, new, both=True)
                selection = ("--archive", archive_id)
            output = root / "output"
            output.mkdir(mode=0o700)
            code, copied = invoke("linked_pull_recovery.py", linked, *selection, "--bundle", "--copy-directory", str(output))
            assert code == 0, copied
            if case == "pruned-archive":
                assert copied["object_proof"] == "archived", copied
            with ZipFile(copied["bundle"]) as archive:
                assert archive.namelist() == list(names) and archive.testzip() is None, case
                for name in names:
                    expected = NEW if slot == "rolled-back" else EDIT if case == "pruned-archive" and name == names[0] else OLD
                    assert archive.read(name) == expected, (case, name)
        print(f"LINKED_PULL_UTF8 case={case} exit={int(not allowed)} preserved=true")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--worker":
        worker(Path(sys.argv[2]), *sys.argv[3:])
    else:
        for case in CASES:
            check(case)
        print(f"LINKED_PULL_UTF8_RESULT cases={len(CASES)} failures=0")
