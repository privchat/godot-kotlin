#!/usr/bin/env python3
"""Finalize a published, unsealed linked Pull after a real tracker fast-forward."""

import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import linked_pull_recovery as recovery
from linked_pull_finalize import finalize
from parity.linked_pull_modes import AUTHOR
from parity.linked_pull_recovery import BRANCH, EDIT, LEAF, NEW, OLD, TRACKER, fixture, grants, run_git, snapshot
from parity.linked_pull_retire import advance, apply_crash, invoke
from parity.linked_pull_rollback import ref_locks, wait_ref_locks

SUCCEEDED = ("advanced", "detached-lock", "late-original", "interrupted", "concurrent-fetch")
REFUSED = ("no-expectation", "mismatch", "rewound", "diverged", "symbolic", "branch-moved", "unpublished",
           "foreign-lock", "active-edited", "tracker-lock")


def diverge(root, linked, old):
    source = root / "source"
    run_git(source, "checkout", "--detach", "-q", old)
    (source / LEAF).write_bytes(b"divergent branch")
    run_git(source, "add", LEAF)
    run_git(source, *AUTHOR, "commit", "-qm", "divergent")
    head = run_git(source, "rev-parse", "HEAD")
    run_git(linked, "fetch", "-q", "--no-write-fetch-head", str(source), head)
    run_git(linked, "update-ref", TRACKER, head)
    return head


def worker(root, old, new, tracker, case):
    primary, linked = root / "primary", root / "linked"
    admin = Path(run_git(linked, "rev-parse", "--absolute-git-dir"))
    os.environ.update(grants(linked))

    def checkpoint(phase):
        if case == "interrupted" and phase == "finalize-unlocked":
            os.kill(os.getpid(), signal.SIGKILL)
        if case == "concurrent-fetch" and phase == "finalize-prepared":
            assert all(lock.is_file() for lock in ref_locks(primary, admin))
            # A concurrent fetch may obtain objects, but its usual ref mutation is blocked.
            env = dict(os.environ, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")
            command = [recovery.GIT, "-C", str(linked), "update-ref", TRACKER, new, tracker]
            refused = subprocess.run(command, capture_output=True, env=env, timeout=10)
            assert refused.returncode != 0 and b"cannot lock ref" in refused.stderr, refused.stderr
            assert run_git(linked, "rev-parse", TRACKER) == tracker

    result = finalize(linked, old, new, expected_tracker=tracker, checkpoint=checkpoint)
    assert case == "concurrent-fetch" and result["state"] == "finalized", result


def check(case):
    with tempfile.TemporaryDirectory(prefix="godot-linked-advanced-tracker-") as work:
        root = Path(work).resolve()
        primary, linked, admin, old, new = fixture(root)
        pending, complete = (admin / recovery.SLOTS[slot] for slot in ("pending", "completed"))
        with (linked / LEAF).open("r+b") as editor:
            apply_crash(root, admin, "index" if case == "unpublished" else "ref")
            assert not (pending / recovery.SETTLEMENT).exists(), case
            tracker = advance(root, linked)
            if case == "late-original":
                editor.write(EDIT)
                editor.truncate()
                editor.flush()
                os.fsync(editor.fileno())
        if case == "rewound":
            run_git(linked, "update-ref", TRACKER, old)
            tracker = old
        elif case == "diverged":
            tracker = diverge(root, linked, old)
        elif case == "symbolic":
            run_git(linked, "symbolic-ref", TRACKER, BRANCH)
            tracker = new
        elif case == "branch-moved":
            run_git(linked, "update-ref", BRANCH, tracker)
        elif case == "active-edited":
            (linked / LEAF).write_bytes(EDIT)
        elif case in ("foreign-lock", "detached-lock"):
            (admin / "index.lock").unlink()
            if case == "foreign-lock":
                (admin / "index.lock").write_bytes(b"other Git writer")
        elif case == "tracker-lock":
            lock = primary / ".git" / (TRACKER + ".lock")
            lock.write_bytes(b"other fetch owns tracker")
        protected_paths = (primary / LEAF, primary / ".git/index", primary / ".git" / BRANCH,
                           primary / ".git" / TRACKER, primary / ".git/logs" / TRACKER,
                           primary / ".git" / (TRACKER + ".lock"), primary / ".git/logs" / BRANCH,
                           admin / "logs/HEAD", admin / "HEAD", admin / "index", linked / LEAF,
                           linked / "protected.txt")
        protected = snapshot(protected_paths)
        parked_paths = ("manifest.json", "swap-index", "swap-file", "lock-owner")
        parked = snapshot(pending / name for name in parked_paths)
        locked = snapshot([admin / "index.lock"])
        receipt = pending / recovery.SETTLEMENT
        args = ("--expect-old", old, "--expect-incoming", new)
        if case != "no-expectation":
            args += ("--expect-tracker", new if case == "mismatch" else tracker)
        if case in ("interrupted", "concurrent-fetch"):
            child = subprocess.run([sys.executable, __file__, "--worker", str(root), old, new, tracker, case],
                                   capture_output=True, timeout=25)
            assert child.returncode == (-signal.SIGKILL if case == "interrupted" else 0), child.stderr
            wait_ref_locks(primary, admin)
            if case == "interrupted":
                assert receipt.exists(), case
        success = case in SUCCEEDED
        result, payload = invoke("linked_pull_finalize.py", linked, *args)
        assert result == int(not success), (case, payload)
        assert snapshot(protected_paths) == protected, case
        if not success:
            assert payload["state"] == "refused" and pending.exists() and not complete.exists() and not receipt.exists(), case
            assert snapshot(parked) == parked and snapshot(locked) == locked, case
        else:
            assert payload["state"] == "finalized" and not pending.exists() and not (admin / "index.lock").exists(), case
            archived = snapshot(complete / name for name in parked_paths)
            assert all(archived[complete / name] == parked[pending / name] for name in parked_paths), case
            assert (linked / LEAF).read_bytes() == NEW, case
            repeat, repeated = invoke("linked_pull_finalize.py", linked, *args)
            assert repeat == 0 and repeated["already_finalized"] and repeated["archive_id"] == payload["archive_id"], repeated
            output = root / "copy"
            output.mkdir(mode=0o700)
            status, copied = invoke("linked_pull_recovery.py", linked, "--sealed-slot", "completed",
                                    "--copy-directory", str(output))
            original = EDIT if case == "late-original" else OLD
            assert status == 0 and Path(copied["copy"]).read_bytes() == original, (case, copied)
            assert payload["retained_original_bytes_changed"] == (case == "late-original"), case
            status, retired = invoke("linked_pull_retire.py", linked, "--slot", "completed",
                                     "--expect-old", old, "--expect-incoming", new, "--archive-id", payload["archive_id"])
            assert status == 0 and retired["state"] == "retired", retired
            assert snapshot(protected_paths) == protected, case
        print(f"LINKED_PULL_ADVANCED_TRACKER case={case} exit={result} preserved=true")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--worker":
        worker(Path(sys.argv[2]), *sys.argv[3:])
    else:
        for scenario in (*SUCCEEDED, *REFUSED):
            check(scenario)
        print(f"LINKED_PULL_ADVANCED_TRACKER_RESULT cases={len(SUCCEEDED) + len(REFUSED)} failures=0")
