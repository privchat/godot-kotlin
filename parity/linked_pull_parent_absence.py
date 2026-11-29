#!/usr/bin/env python3
"""Verify disappearing Git trees when the owned checkout directories remain."""

import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import linked_pull_apply as writer
from parity.linked_pull_history_gc import prune
from parity.linked_pull_modes import AUTHOR
from parity.linked_pull_recovery import BRANCH, TRACKER, grants, run_git, snapshot
from parity.linked_pull_retire import invoke
from parity.linked_pull_rollback import wait_ref_locks

REMOVED = "before/nested/original.txt"
ADDED = "after/nested/incoming.txt"
OLD_DATA = b"retain original\x00"
NEW_DATA = b"incoming first tracked file\x00"
OPTIONS = ("--larger-file-set", "--allow-deletions", "--allow-additions")


def interrupt(linked, old, new):
    os.environ.update(grants(linked))

    def checkpoint(phase):
        if phase == "file-1":
            os.kill(os.getpid(), signal.SIGKILL)

    writer.apply(linked, TRACKER, old, new, larger=True, allow_additions=True, allow_deletions=True,
                 checkpoint=checkpoint)
    raise AssertionError("transaction never reached the interruption point")


def check(case, *, prefixed=False):
    removed, added = ("_before/_nested/_original.txt", "_after/_nested/_incoming.txt") if prefixed else (REMOVED, ADDED)
    with tempfile.TemporaryDirectory(prefix="godot-linked-existing-parents-") as work:
        root = Path(work).resolve()
        primary, linked = root / "primary", root / "linked"
        run_git(root, "init", "-qb", "main", str(primary))
        (primary / removed).parent.mkdir(parents=True)
        (primary / removed).write_bytes(OLD_DATA)
        (primary / "unrelated.txt").write_text("untouched")
        run_git(primary, "add", "-A")
        run_git(primary, *AUTHOR, "commit", "-qm", "Old tree")
        old = run_git(primary, "rev-parse", "HEAD")
        run_git(primary, "worktree", "add", "-qb", BRANCH.removeprefix("refs/heads/"), str(linked), old)
        (linked / added).parent.mkdir(parents=True)
        neighbor = (linked / added).parent / "note.txt"
        neighbor.write_text("keep local content")
        (primary / removed).unlink()
        (primary / added).parent.mkdir(parents=True)
        (primary / added).write_bytes(NEW_DATA)
        run_git(primary, "add", "-A")
        run_git(primary, *AUTHOR, "commit", "-qm", "New tree")
        new = run_git(primary, "rev-parse", "HEAD")
        run_git(primary, "update-ref", TRACKER, new)
        if case == "archive":
            run_git(primary, "reset", "--hard", old)
        admin = Path(run_git(linked, "rev-parse", "--absolute-git-dir"))
        protected = snapshot((primary / ".git/index", linked / "unrelated.txt", admin / "HEAD", neighbor))
        directories = tuple((linked / path).parent for path in (added, removed))
        identities = tuple(path.stat().st_ino for path in directories)
        commits = ("--expect-old", old, "--expect-incoming", new)
        args = ("--tracker", TRACKER, *commits)
        before = snapshot((admin / "index", linked / added, linked / removed))
        code, report = invoke("linked_pull_apply.py", linked, *args, *OPTIONS, "--preview")
        assert code == 0 and report["state"] == "preview" and snapshot(before) == before, report

        if case in ("resume", "rollback"):
            stopped = subprocess.run([sys.executable, __file__, "--interrupt", str(linked), old, new],
                                     capture_output=True, timeout=30)
            assert stopped.returncode == -signal.SIGKILL, stopped.stderr
            wait_ref_locks(primary, admin)
            if case == "resume":
                code, report = invoke("linked_pull_apply.py", linked, *args, "--resume")
            else:
                code, report = invoke("linked_pull_rollback.py", linked, *commits)
        else:
            code, report = invoke("linked_pull_apply.py", linked, *args, *OPTIONS, "--expect-plan", report["plan_sha256"])
        assert code == 0, report
        restored = case == "rollback"
        assert run_git(linked, "rev-parse", BRANCH) == (old if restored else new)
        assert snapshot(protected) == protected
        assert tuple(path.stat().st_ino for path in directories) == identities
        if restored:
            assert snapshot(before) == before
        else:
            assert not (linked / removed).exists() and (linked / added).read_bytes() == NEW_DATA
        slot = "rolled-back" if restored else "completed"
        selection = ("--sealed-slot", slot)
        if case == "archive":
            code, plan = invoke("linked_pull_retire.py", linked, *commits, "--slot", slot, "--preview")
            assert code == 0, plan
            code, report = invoke("linked_pull_retire.py", linked, *commits, "--slot", slot,
                                  "--archive-id", plan["archive_id"])
            assert code == 0, report
            prune(primary, linked, admin, old, new, both=True)
            selection = ("--archive", plan["archive_id"])
        copy = root / "copy"
        copy.mkdir(mode=0o700)
        code, report = invoke("linked_pull_recovery.py", linked, *selection, "--bundle", "--copy-directory", str(copy))
        assert code == 0, report
        if case == "archive":
            assert report["object_proof"] == "archived", report
        key, contents = (added, NEW_DATA) if restored else (removed, OLD_DATA)
        with ZipFile(report["bundle"]) as archive:
            assert archive.namelist() == [key] and archive.read(key) == contents
        print(f"LINKED_PULL_PARENT_ABSENCE case={case} underscore={str(prefixed).lower()} directories_preserved=true archive_valid=true")


if __name__ == "__main__":
    if sys.argv[1:2] == ["--interrupt"]:
        interrupt(Path(sys.argv[2]), *sys.argv[3:])
    else:
        cases = ("confirmed", "resume", "rollback", "archive")
        for case in cases:
            for prefixed in (False, True):
                check(case, prefixed=prefixed)
        print(f"LINKED_PULL_PARENT_ABSENCE_RESULT cases={2 * len(cases)} failures=0")
