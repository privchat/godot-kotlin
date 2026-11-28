#!/usr/bin/env python3
"""Release an owned Pull lock after a verified terminal receipt was written."""

import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import linked_pull_recovery as recovery
from linked_pull_finalize import finalize
from parity.linked_pull_recovery import BRANCH, EDIT, LEAF, NEW, OLD, fixture, grants, run_git, snapshot
from parity.linked_pull_retire import advance, apply_crash, invoke
from parity.linked_pull_rollback import wait_ref_locks

PROCEED = ("writer-receipt", "finalizer-receipt", "advanced-tracker", "advanced-branch", "edited-active",
           "late-original", "interrupted-release")
REFUSE = ("implicit-release", "no-receipt", "foreign-lock", "late-foreign-lock", "foreign-owner", "git-operation",
          "occupied-terminal")


def worker(root, mode, old, new):
    primary, linked = root / "primary", root / "linked"
    admin = Path(run_git(linked, "rev-parse", "--absolute-git-dir"))
    os.environ.update(grants(linked))

    def checkpoint(phase):
        if (mode, phase) in (("finalizer-receipt", "finalize-receipt-written"),
                             ("interrupted-release", "settled-unlocked")):
            os.kill(os.getpid(), signal.SIGKILL)
        if (mode, phase) == ("late-foreign-lock", "before-settled-unlock"):
            (admin / "index.lock").unlink()
            (admin / "index.lock").write_bytes(b"foreign writer owns this lock")

    try:
        finalize(linked, old, new, archive_settled=mode != "finalizer-receipt",
                 release_journal_index_lock=mode != "finalizer-receipt", checkpoint=checkpoint)
    except (OSError, recovery.Refused):
        if mode == "late-foreign-lock":
            return 1
        raise
    raise AssertionError("worker did not stop or refuse")


def run_worker(root, primary, admin, mode, old, new):
    child = subprocess.run([sys.executable, __file__, "--worker", str(root), mode, old, new], capture_output=True, timeout=25)
    assert child.returncode == (1 if mode == "late-foreign-lock" else -signal.SIGKILL), child.stderr
    wait_ref_locks(primary, admin)


def check(case):
    with tempfile.TemporaryDirectory(prefix="godot-linked-settled-lock-") as folder:
        root = Path(folder).resolve()
        primary, linked, admin, old, new = fixture(root)
        pending, completed = (admin / recovery.SLOTS[slot] for slot in ("pending", "completed"))
        lock = admin / "index.lock"
        with (linked / LEAF).open("r+b") as editor:
            phase = "ref" if case in ("finalizer-receipt", "no-receipt") else "receipt-written"
            apply_crash(root, admin, phase)
            if case == "finalizer-receipt":
                run_worker(root, primary, admin, case, old, new)
            assert (pending / recovery.SETTLEMENT).exists() == (case != "no-receipt"), case
            assert lock.stat().st_ino == (pending / "lock-owner").stat().st_ino, case
            if case == "late-original":
                editor.write(EDIT)
                editor.truncate()
                editor.flush()
                os.fsync(editor.fileno())
        if case in ("advanced-tracker", "advanced-branch"):
            tracker = advance(root, linked)
            if case == "advanced-branch":
                run_git(linked, "update-ref", BRANCH, tracker)
        elif case == "edited-active":
            (linked / LEAF).write_bytes(EDIT)
        elif case == "foreign-lock":
            lock.unlink()
            lock.write_bytes(b"other Git writer")
        elif case == "foreign-owner":
            owner = pending / "lock-owner"
            replacement = pending / "replacement"
            replacement.write_bytes(owner.read_bytes())
            replacement.replace(owner)
        elif case == "git-operation":
            (admin / "MERGE_HEAD").write_text(new + "\n")
        elif case == "occupied-terminal":
            completed.mkdir()
            (completed / "foreign.txt").write_bytes(EDIT)
        protected_paths = (primary / LEAF, primary / ".git/index", linked / LEAF, linked / "protected.txt",
                           admin / "index", admin / "HEAD", admin / "logs/HEAD", admin / "MERGE_HEAD",
                           completed / "foreign.txt")
        protected = snapshot(protected_paths)
        refs = run_git(primary, "show-ref")
        parked_paths = ("manifest.json", "swap-index", "swap-file", "lock-owner", recovery.SETTLEMENT)
        parked = snapshot(pending / name for name in parked_paths)
        lock_before = snapshot([lock])
        options = ("--expect-old", old, "--expect-incoming", new, "--archive-settled")
        if case != "implicit-release":
            options += ("--release-journal-index-lock",)
        if case in ("interrupted-release", "late-foreign-lock"):
            run_worker(root, primary, admin, case, old, new)
            assert lock.exists() == (case == "late-foreign-lock") and pending.exists(), case
            lock_before = snapshot([lock])
        success = case in PROCEED
        result, detail = invoke("linked_pull_finalize.py", linked, *options)
        assert result == int(not success), (case, detail)
        assert snapshot(protected_paths) == protected and run_git(primary, "show-ref") == refs, case
        if success:
            assert detail["state"] == "finalized" and detail["archive_only"] and not lock.exists() and not pending.exists(), detail
            archived = snapshot(completed / name for name in parked_paths)
            assert all(archived[completed / name] == parked[pending / name] for name in parked_paths), case
            code, replay = invoke("linked_pull_finalize.py", linked, *options)
            assert code == 0 and replay["already_finalized"] and replay["archive_id"] == detail["archive_id"], replay
            output = root / "restore"
            output.mkdir(mode=0o700)
            code, restored = invoke("linked_pull_recovery.py", linked, "--sealed-slot", "completed",
                                    "--copy-directory", str(output))
            assert code == 0 and Path(restored["copy"]).read_bytes() == (EDIT if case == "late-original" else OLD), restored
            assert (linked / LEAF).read_bytes() == (EDIT if case == "edited-active" else NEW), case
        else:
            assert detail["state"] == "refused" and pending.exists() and snapshot(parked) == parked, detail
            assert snapshot([lock]) == lock_before, case
        print(f"LINKED_PULL_SETTLED_LOCK case={case} exit={result} preserved=true")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--worker":
        raise SystemExit(worker(Path(sys.argv[2]), *sys.argv[3:]))
    for scenario in (*PROCEED, *REFUSE):
        check(scenario)
    print(f"LINKED_PULL_SETTLED_LOCK_RESULT cases={len(PROCEED) + len(REFUSE)} failures=0")
