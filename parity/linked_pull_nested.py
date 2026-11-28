#!/usr/bin/env python3
"""Verify bounded nested linked Pull using disposable Git/APFS worktrees."""

import hashlib
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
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

NAMES = ("assets/levels/zone/map.bin", "assets/style.bin", "root.bin")
OLD, NEW, EDIT = b"original\x00", b"new bytes\x00", b"late edit\x00"
CASES = ("publish", "single", "resume", "rollback", "finalize", "pruned-archive", "tampered-tree",
         "requires-opt-in", "parent-link",
         "nested-repository", "parent-replaced-on-resume", "depth-limit")


def fixture(root, names):
    primary, linked, source = (root / side for side in ("primary", "linked", "source"))
    run_git(root, "init", "-qb", "main", str(primary))
    for name in names:
        path = primary / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(OLD)
    (primary / "assets" / "protected.bin").write_bytes(b"unchanged")
    run_git(primary, "add", ".")
    run_git(primary, *AUTHOR, "commit", "-qm", "original")
    old = run_git(primary, "rev-parse", "HEAD")
    run_git(primary, "worktree", "add", "-qb", BRANCH.removeprefix("refs/heads/"), str(linked), old)
    run_git(root, "clone", "--no-hardlinks", "-q", str(primary), str(source))
    for name in names:
        (source / name).write_bytes(NEW)
    run_git(source, "add", ".")
    run_git(source, *AUTHOR, "commit", "-qm", "incoming")
    new = run_git(source, "rev-parse", "HEAD")
    run_git(linked, "fetch", "-q", "--no-write-fetch-head", str(source), new)
    run_git(linked, "update-ref", TRACKER, new)
    (linked / "assets" / "protected.bin").write_bytes(EDIT)
    return primary, linked, Path(run_git(linked, "rev-parse", "--absolute-git-dir")), old, new


def worker(root, old, new, checkpoint_name):
    linked = root / "linked"
    os.environ.update(grants(linked))

    def checkpoint(phase):
        if phase == checkpoint_name:
            os.kill(os.getpid(), signal.SIGKILL)

    writer.apply(linked, TRACKER, old, new, multi=True, allow_nested_paths=True, checkpoint=checkpoint)
    raise AssertionError("transaction did not reach the fault checkpoint")


def check(case):
    with tempfile.TemporaryDirectory(prefix="godot-linked-nested-") as scratch:
        root = Path(scratch).resolve()
        names = NAMES
        if case == "single":
            names = NAMES[:1]
        elif case == "depth-limit":
            names = ("assets/levels/zone/deeper/map.bin", *NAMES[1:])
        primary, linked, admin, old, new = fixture(root, names)
        paths = [linked / name for name in names]
        if case == "parent-link":
            parent = linked / "assets" / "levels"
            parked = root / "relocated-parent"
            parent.rename(parked)
            parent.symlink_to(parked, target_is_directory=True)
        if case == "nested-repository":
            run_git(root, "init", "-q", str(linked / "assets/levels"))
        protected = snapshot([primary / ".git/index", linked / "assets/protected.bin", *(primary / name for name in names)])
        current = (admin / "HEAD", admin / "index", *paths)
        observed = snapshot(current)
        refs = run_git(primary, "show-ref")
        common = ("--tracker", TRACKER, "--expect-old", old, "--expect-incoming", new)
        commits = ("--expect-old", old, "--expect-incoming", new)
        allowed = case in ("publish", "single", "resume", "rollback", "finalize", "pruned-archive", "tampered-tree")
        slot = "rolled-back" if case == "rollback" else "completed"
        with paths[0].open("r+b") as editor:
            if case in ("resume", "rollback", "finalize", "parent-replaced-on-resume"):
                stopped = subprocess.run(
                    [sys.executable, __file__, "--worker", str(root), old, new, "ref" if case == "finalize" else "file-1"],
                    capture_output=True, timeout=35,
                )
                assert stopped.returncode == -signal.SIGKILL and not stopped.stderr, stopped.stderr
                wait_ref_locks(primary, admin)
                if case == "parent-replaced-on-resume":
                    # Keep the exact incoming file inode but change its parent directory.
                    previous = paths[0].parent
                    relocated = previous.with_name("relocated")
                    previous.rename(relocated)
                    previous.mkdir()
                    (relocated / paths[0].name).rename(paths[0])
                    observed = snapshot(current)
                if case == "rollback":
                    status, result = invoke("linked_pull_rollback.py", linked, *commits)
                elif case == "finalize":
                    status, result = invoke("linked_pull_finalize.py", linked, *commits)
                else:
                    status, result = invoke("linked_pull_apply.py", linked, *common, "--resume")
            else:
                option = () if case == "requires-opt-in" else ("--allow-nested-paths",)
                count = () if case == "single" else ("--multi-file",)
                status, result = invoke("linked_pull_apply.py", linked, *common, *count, *option)
            assert status == int(not allowed), (case, result)
            if case == "pruned-archive":
                editor.write(EDIT)
                editor.flush()
                os.fsync(editor.fileno())
        assert snapshot(protected) == protected, case
        if not allowed:
            assert result["state"] == "refused" and snapshot(current) == observed, case
            assert run_git(primary, "show-ref") == refs, case
            if case != "parent-replaced-on-resume":
                assert not any((admin / name).exists() for name in recovery.SLOTS.values()), case
        else:
            assert run_git(linked, "rev-parse", BRANCH) == (old if slot == "rolled-back" else new), case
            assert all(path.read_bytes() == (OLD if slot == "rolled-back" else NEW) for path in paths), case
            selection = ("--sealed-slot", slot)
            if case in ("pruned-archive", "tampered-tree"):
                code, preview = invoke("linked_pull_retire.py", linked, *commits, "--slot", slot, "--preview")
                assert code == 0, preview
                archive_id = preview["archive_id"]
                code, retired = invoke("linked_pull_retire.py", linked, *commits, "--slot", slot, "--archive-id", archive_id)
                assert code == 0, retired
                prune(primary, linked, admin, old, new, both=True)
                selection = ("--archive", archive_id)
            output = root / "output"
            output.mkdir(mode=0o700)
            if case == "tampered-tree":
                stored_tree = admin / recovery.HISTORY / archive_id / recovery.OBJECT_PROOF / "tree-0-0"
                stored_tree.write_bytes(stored_tree.read_bytes() + b"changed")
            code, archived = invoke("linked_pull_recovery.py", linked, *selection, "--bundle", "--copy-directory", str(output))
            if case == "tampered-tree":
                assert code == 1 and archived["state"] == "refused" and not list(output.iterdir()), archived
                print("LINKED_PULL_NESTED case=tampered-tree exit=1 preserved=true")
                return
            assert code == 0, archived
            code, verdict = invoke("linked_pull_recovery.py", linked, *selection)
            assert code == 0 and verdict["schema"] == recovery.NESTED_SCHEMA, verdict
            if case == "pruned-archive":
                assert archived["object_proof"] == "archived", archived
            with ZipFile(archived["bundle"]) as bundle:
                assert bundle.namelist() == list(names) and bundle.testzip() is None, case
                for name in names:
                    expected = NEW if slot == "rolled-back" else OLD
                    if case == "pruned-archive" and name == names[0]:
                        expected = EDIT
                    assert bundle.read(name) == expected, (case, name)
            extracted = root / "selected"
            extracted.mkdir(mode=0o700)
            code, copied = invoke("linked_pull_recovery.py", linked, *selection, "--file", names[-1],
                                  "--copy-directory", str(extracted))
            assert code == 0 and copied["sha256"] == hashlib.sha256(NEW if slot == "rolled-back" else OLD).hexdigest(), copied
        print(f"LINKED_PULL_NESTED case={case} exit={status} preserved=true")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--worker":
        worker(Path(sys.argv[2]), *sys.argv[3:])
    else:
        for case in CASES:
            check(case)
        print(f"LINKED_PULL_NESTED_RESULT cases={len(CASES)} failures=0")
