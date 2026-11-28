#!/usr/bin/env python3
"""Interrupt production linked Pull and rollback in real disposable macOS Git worktrees."""

from contextlib import ExitStack
import fcntl
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import linked_pull_recovery as tool
import linked_pull_rollback as rollback
from parity.linked_pull_recovery import (
    BRANCH, EDIT, LEAF, NEW, OLD, TRACKER, cli, directory_id, fixture, grants, run_git, snapshot,
)

CASES = {
    "before-index-lock": "journal", "after-index-lock": "index-lock", "worktree-only": "worktree",
    "index-and-worktree": "index", "rollback-held-lock": "index", "rollback-prepared": "index",
    "rollback-index": "index", "rollback-file": "index", "rollback-unlocked": "index",
    "rollback-archived": "index", "late-descriptor-edit": "index",
    "late-live-write": "index", "late-foreign-index": "index",
    "foreign-live": "index", "foreign-parked": "index", "foreign-lock": "index", "absent-lock": "index",
    "forged-index-digest": "index", "busy": "index", "user-retargeted-tracker": "index",
    "wrong-expected": "index", "missing-grant": "index", "published-pending": "ref", "published-archive": "completed",
}
KILL_ROLLBACK = {
    "rollback-held-lock": "rollback-index-lock",
    "rollback-prepared": "rollback-prepared",
    "rollback-index": "rollback-index",
    "rollback-file": "rollback-file",
    "rollback-unlocked": "rollback-unlocked",
    "rollback-archived": "rollback-archived",
}
FOREIGN_DURING = {"late-live-write", "late-foreign-index"}
REFUSED = {"foreign-live", "foreign-parked", "foreign-lock", "absent-lock", "forged-index-digest",
           "user-retargeted-tracker", "wrong-expected", "missing-grant", "published-pending", "published-archive"}


def ref_locks(primary, admin):
    return [admin / "HEAD.lock", primary / ".git" / f"{BRANCH}.lock", primary / ".git" / f"{TRACKER}.lock"]


def wait_ref_locks(primary, admin):
    end = time.monotonic() + 4
    while any(path.exists() for path in ref_locks(primary, admin)):
        assert time.monotonic() < end
        time.sleep(0.02)


def worker(root, action, phase):
    linked = root / "linked"
    primary = root / "primary"
    admin = Path(run_git(linked, "rev-parse", "--absolute-git-dir"))
    old, new = [run_git(linked, "rev-parse", ref) for ref in (BRANCH, TRACKER)]
    os.environ.update(grants(linked))

    def inject(checkpoint):
        if checkpoint == "rollback-prepared":
            assert all(path.is_file() for path in ref_locks(primary, admin)), "verify-only Git did not lock HEAD/refs"
        if action == "kill" and checkpoint == phase:
            os.kill(os.getpid(), signal.SIGKILL)
        if action == "late-live-write" and checkpoint == "rollback-before-file-swap":
            replacement = linked / "replacement"
            replacement.write_bytes(EDIT)
            replacement.replace(linked / LEAF)
        if action == "late-foreign-index" and checkpoint == "rollback-before-index-swap":
            replacement = admin / "foreign-replacement"
            replacement.write_bytes((admin / "index").read_bytes())
            replacement.replace(admin / "index")

    try:
        rollback.rollback(linked, old, new, checkpoint=inject)
    except tool.Refused as refusal:
        print(json.dumps({"state": "refused", "reason": str(refusal)}))
        return 1
    raise AssertionError(f"fault at {phase} did not interrupt or refuse rollback")


def run_rollback(linked, old, new, *, missing=False):
    env = dict(os.environ, **grants(linked))
    if missing:
        del env["GODOT_KOTLIN_VCS_SWITCH_WORKTREE_ROOT"]
    result = subprocess.run([sys.executable, str(ROOT / "linked_pull_rollback.py"), str(linked),
                             "--expect-old", old, "--expect-incoming", new],
                            env=env, capture_output=True, text=True, timeout=20)
    assert not result.stderr, result.stderr
    return result.returncode, json.loads(result.stdout)


def archive_snapshot(pending):
    return snapshot(pending / name for name in ("manifest.json", "swap-file", "swap-index", "lock-owner"))


def check(case, apply_phase):
    with tempfile.TemporaryDirectory(prefix="godot-linked-rollback-") as directory:
        root = Path(directory).resolve()
        primary, linked, admin, old, new = fixture(root)
        git_common = primary / ".git"
        old_file = snapshot([linked / LEAF])[linked / LEAF]
        old_index = snapshot([admin / "index"])[admin / "index"]
        pending, completed, rolled = (admin / tool.SLOTS[slot] for slot in ("pending", "completed", "rolled-back"))
        protected = [primary / LEAF, primary / "protected.txt", git_common / "index", git_common / "config",
                     git_common / "HEAD", linked / "protected.txt", admin / "HEAD", admin / "gitdir", admin / "commondir"]
        (linked / "protected.txt").write_bytes(b"unrelated unsaved file bytes\r\n")
        initial = subprocess.run([sys.executable, str(ROOT / "parity/linked_pull_recovery.py"), "--worker",
                                  str(root), apply_phase], capture_output=True, timeout=16)
        assert initial.returncode == -signal.SIGKILL, initial.stderr
        wait_ref_locks(primary, admin)

        if case == "foreign-live":
            (linked / LEAF).write_bytes(EDIT)
        if case == "foreign-parked":
            (pending / "swap-file").write_bytes(EDIT)
        if case in ("foreign-lock", "absent-lock"):
            (admin / "index.lock").unlink()
            if case == "foreign-lock":
                (admin / "index.lock").write_bytes(b"foreign lock must survive")
        if case == "user-retargeted-tracker":
            run_git(linked, "update-ref", TRACKER, old)
        if case == "forged-index-digest":
            parked = pending / "swap-index"
            # Change the archived original index in place to a different, valid Git tree,
            # then rewrite only its manifest fingerprint.
            parked.write_bytes((admin / "index").read_bytes())
            manifest_path = pending / "manifest.json"
            manifest = json.loads(manifest_path.read_bytes())
            record = manifest["index"][0]
            record[4] = parked.stat().st_size
            record[5] = hashlib.sha256(parked.read_bytes()).hexdigest()
            manifest_path.write_text(json.dumps(manifest) + "\n")

        protected.extend((git_common / "logs" / BRANCH, admin / "logs/HEAD", git_common / BRANCH, git_common / TRACKER))
        assert not rolled.exists()
        live_paths = [linked / LEAF, admin / "index", admin / "index.lock"]
        before = snapshot(protected)
        before_refs = run_git(primary, "show-ref")
        before_live = snapshot(live_paths)
        before_archives = archive_snapshot(pending)
        if case in KILL_ROLLBACK:
            interrupted = subprocess.run([sys.executable, __file__, "--worker", str(root), "kill", KILL_ROLLBACK[case]],
                                         capture_output=True, timeout=16)
            assert interrupted.returncode == -signal.SIGKILL, interrupted.stderr
            wait_ref_locks(primary, admin)

        with ExitStack() as stack:
            if case == "busy":
                owner = stack.enter_context((admin / rollback.OWNER).open("rb"))
                fcntl.flock(owner.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            if case == "late-descriptor-edit":
                editor = stack.enter_context((linked / LEAF).open("r+b"))
            if case in FOREIGN_DURING:
                interrupted = subprocess.run([sys.executable, __file__, "--worker", str(root), case, ""],
                                             capture_output=True, timeout=16)
                assert not interrupted.stderr, interrupted.stderr
                result, report = interrupted.returncode, json.loads(interrupted.stdout)
            else:
                result, report = run_rollback(linked, old, old if case == "wrong-expected" else new,
                                              missing=case == "missing-grant")
            if case == "late-descriptor-edit":
                editor.seek(0)
                editor.write(EDIT)
                editor.truncate()
                editor.flush()
                os.fsync(editor.fileno())
        expected = 2 if case == "busy" else 1 if case in REFUSED | FOREIGN_DURING else 0
        assert result == expected, (case, report)
        assert snapshot(protected) == before and run_git(primary, "show-ref") == before_refs, case
        wait_ref_locks(primary, admin)
        if case in FOREIGN_DURING:
            assert report["state"] == "refused" and pending.is_dir() and not rolled.exists()
            assert (admin / "index.lock").samefile(pending / "lock-owner")
            assert cli(linked)[1]["state"] == "foreign"
            if case == "late-live-write":
                assert (linked / LEAF).read_bytes() == EDIT and (pending / "swap-file").read_bytes() == OLD
            else:
                assert (admin / "index").read_bytes() == before_live[admin / "index"][1]
                assert directory_id(admin / "index") != before_live[admin / "index"][0]
                assert snapshot([pending / "swap-index"]) == {pending / "swap-index": before_archives[pending / "swap-index"]}
        elif expected:
            assert report["state"] == ("busy" if expected == 2 else "refused")
            assert snapshot(live_paths) == before_live and archive_snapshot(pending) == before_archives, case
            assert not rolled.exists()
        else:
            assert report["state"] == "rolled-back" and report["already_rolled_back"] == (case == "rollback-archived")
            assert not pending.exists() and not completed.exists() and not (admin / "index.lock").exists()
            assert snapshot([linked / LEAF, admin / "index"]) == {linked / LEAF: old_file, admin / "index": old_index}
            assert run_git(linked, "rev-parse", BRANCH) == old and run_git(linked, "rev-parse", TRACKER) == new
            assert run_git(linked, "diff-index", "--cached", "--quiet", old, "--") == ""
            output = root / "private"
            output.mkdir(mode=0o700)
            read, retained = cli(linked, slot="rolled-back", destination=output)
            content = EDIT if case == "late-descriptor-edit" else NEW
            assert read == 0 and retained["state"] == "rolled-back" and retained["retained_incoming"], retained
            assert retained["retained_incoming_bytes_changed"] == (case == "late-descriptor-edit"), retained
            assert retained["sha256"] == hashlib.sha256(content).hexdigest()
            assert (output / "godot-kotlin-retained-file.bin").read_bytes() == content
            if case != "late-descriptor-edit":
                repeated, status = run_rollback(linked, old, new)
                assert repeated == 0 and status["already_rolled_back"], status
        print(f"LINKED_PULL_ROLLBACK case={case} apply_crash={initial.returncode} exit={result} preserved=true")


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "--worker":
        return worker(Path(sys.argv[2]), sys.argv[3], sys.argv[4])
    for case, phase in CASES.items():
        check(case, phase)
    print(f"LINKED_PULL_ROLLBACK_RESULT cases={len(CASES)} failures=0")
    return 0


if __name__ == "__main__":
    sys.exit(main())
