#!/usr/bin/env python3
"""Finalize production linked Pulls across actual Git/APFS interruptions."""

from contextlib import ExitStack
import fcntl
import hashlib
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import linked_pull_recovery as tool
from linked_pull_finalize import finalize
from parity.linked_pull_recovery import (
    BRANCH, EDIT, LEAF, NEW, OLD, TRACKER, apply_cli, cli, fixture, grants, run_git, snapshot,
)
from parity.linked_pull_retire import advance, apply_crash, invoke, retirement
from parity.linked_pull_rollback import ref_locks, run_rollback, wait_ref_locks

KILL = {"kill-index-lock": "finalize-index-lock", "kill-prepared": "finalize-prepared",
        "kill-unlocked": "finalize-unlocked", "kill-settled": "finalize-settled",
        "kill-archived": "finalize-archived"}
REFUSED = {"old-branch", "wrong-commits", "missing-grant", "foreign-tracker", "symbolic-tracker", "foreign-index-lock",
           "changed-live", "replaced-live", "replaced-parked", "edited-index", "forged-index",
           "copied-journal", "occupied-terminal", "rolled-back"}
CASES = ("published", "writer-unlocked", "writer-settled", "writer-completed", "late-original-fd", "retire-apply",
         "busy", "late-live-edit", "late-index-lock") + tuple(KILL) + tuple(sorted(REFUSED))
LATE = {"late-live-edit", "late-index-lock"}
SETTLED_CASES = ("advanced-tracker", "advanced-branch", "late-original", "crashed-after-unlock",
                 "crashed-during-finalize", "missing-receipt", "bad-receipt",
                 "foreign-lock", "occupied-slot", "uncertain-archive", "fault-before-archive", "fault-after-archive")


def worker(root, case):
    primary = root / "primary"
    linked = root / "linked"
    admin = Path(run_git(linked, "rev-parse", "--absolute-git-dir"))
    manifest = json.loads((admin / tool.SLOTS["pending"] / "manifest.json").read_bytes())
    os.environ.update(grants(linked))

    settled_checkpoints = {"fault-before-archive": "before-settled-archive",
                           "fault-after-archive": "settled-archived"}

    def checkpoint(phase):
        if settled_checkpoints.get(case) == phase:
            os.kill(os.getpid(), signal.SIGKILL)
        if phase == "finalize-prepared":
            assert all(path.is_file() for path in ref_locks(primary, admin))
        if KILL.get(case) == phase:
            os.kill(os.getpid(), signal.SIGKILL)
        if phase == "finalize-unlocked":
            if case == "late-live-edit":
                (linked / LEAF).write_bytes(EDIT)
            if case == "late-index-lock":
                (admin / "index.lock").write_bytes(b"new foreign lock")

    try:
        if case in settled_checkpoints:
            finalize(linked, manifest["old"], manifest["new"], archive_settled=True, checkpoint=checkpoint)
        else:
            finalize(linked, manifest["old"], manifest["new"], checkpoint=checkpoint)
    except (OSError, tool.Refused) as error:
        print(json.dumps({"state": "refused", "reason": str(error)}))
        return 1
    raise AssertionError("fault did not interrupt finalize")


def finalize_cli(linked, old, new, *, missing=False, archive_settled=False):
    env = dict(os.environ, **grants(linked))
    if missing:
        del env["GODOT_KOTLIN_VCS_SWITCH_WORKTREE_ROOT"]
    process = subprocess.run([sys.executable, str(ROOT / "linked_pull_finalize.py"), str(linked),
                              "--expect-old", old, "--expect-incoming", new,
                              *(["--archive-settled"] if archive_settled else [])],
                             env=env, capture_output=True, text=True, timeout=25)
    assert not process.stderr, process.stderr
    return process.returncode, json.loads(process.stdout)


def snapshot_archive(path):
    return snapshot(path / entry for entry in ("manifest.json", "swap-file", "swap-index", "lock-owner", tool.SETTLEMENT))


def check(case):
    with tempfile.TemporaryDirectory(prefix="godot-linked-finalize-") as directory, ExitStack() as stack:
        root = Path(directory).resolve()
        primary, linked, admin, old, new = fixture(root)
        pending, completed = (admin / tool.SLOTS[slot] for slot in ("pending", "completed"))
        if case == "late-original-fd":
            descriptor = stack.enter_context((linked / LEAF).open("r+b"))
        phase = {"old-branch": "index", "rolled-back": "index", "writer-unlocked": "unlocked",
                 "writer-settled": "settled", "writer-completed": "completed", "kill-index-lock": "unlocked"}.get(case, "ref")
        apply_crash(root, admin, phase)
        if case == "rolled-back":
            assert run_rollback(linked, old, new)[0] == 0
        if case == "late-original-fd":
            descriptor.seek(0)
            descriptor.write(EDIT)
            descriptor.truncate()
            descriptor.flush()
            os.fsync(descriptor.fileno())
        if case == "foreign-tracker":
            run_git(linked, "update-ref", TRACKER, old)
        if case == "symbolic-tracker":
            run_git(linked, "symbolic-ref", TRACKER, BRANCH)
        if case == "foreign-index-lock":
            (admin / "index.lock").unlink()
            (admin / "index.lock").write_bytes(b"other genuine lock")
        if case == "changed-live":
            (linked / LEAF).write_bytes(EDIT)
        if case in ("replaced-live", "replaced-parked"):
            asset = linked / LEAF if case == "replaced-live" else pending / "swap-file"
            replacement = asset.with_name("replacement")
            replacement.write_bytes(asset.read_bytes())
            replacement.replace(asset)
        if case == "edited-index":
            (pending / "swap-index").write_bytes(b"foreign Git index preservation")
        if case == "forged-index":
            parked = pending / "swap-index"
            parked.write_bytes((admin / "index").read_bytes())
            ledger = pending / "manifest.json"
            manifest = json.loads(ledger.read_bytes())
            record = manifest["index"][0]
            record[4] = parked.stat().st_size
            record[5] = hashlib.sha256(parked.read_bytes()).hexdigest()
            ledger.write_text(json.dumps(manifest) + "\n")
        if case == "copied-journal":
            real = admin / "actual-archive"
            pending.rename(real)
            shutil.copytree(real, pending)
        if case == "occupied-terminal":
            completed.mkdir(mode=0o700)
            (completed / "foreign").write_bytes(EDIT)
        protected_paths = [primary / LEAF, primary / "protected.txt", primary / ".git/config", primary / ".git/index",
                           primary / ".git/HEAD", linked / "protected.txt", admin / "HEAD", admin / "gitdir",
                           primary / ".git/logs" / BRANCH, admin / "logs/HEAD",
                           primary / ".git" / BRANCH, primary / ".git" / TRACKER, admin / "index"]
        if case != "late-live-edit":
            protected_paths.append(linked / LEAF)
        state = snapshot(protected_paths)
        refs = run_git(primary, "show-ref")
        locked = snapshot([admin / "index.lock"])
        archive = completed if case == "writer-completed" else pending
        preserved = snapshot_archive(archive)
        if case in KILL or case in LATE:
            stopped = subprocess.run([sys.executable, __file__, "--worker", str(root), case],
                                     capture_output=True, text=True, timeout=20)
            assert not stopped.stderr, stopped.stderr
            assert stopped.returncode == (-signal.SIGKILL if case in KILL else 1), stopped.stdout
            wait_ref_locks(primary, admin)
        if case == "busy":
            owner = stack.enter_context((admin / tool.OWNER).open("rb"))
            fcntl.flock(owner.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        if case in LATE:
            result, detail = stopped.returncode, json.loads(stopped.stdout)
        else:
            result, detail = finalize_cli(linked, new if case == "wrong-commits" else old,
                                         old if case == "wrong-commits" else new, missing=case == "missing-grant")
        expected = 2 if case == "busy" else int(case in REFUSED or case in LATE)
        assert result == expected, (case, detail)
        assert snapshot(protected_paths) == state and run_git(primary, "show-ref") == refs, case
        wait_ref_locks(primary, admin)
        if expected:
            assert detail["state"] == ("busy" if expected == 2 else "refused"), (case, detail)
            after = snapshot_archive(archive)
            if case in LATE:
                # Only a verified receipt is retained when a later checkout change
                # forces refusal. Every original archive file keeps its exact inode.
                receipt = archive / tool.SETTLEMENT
                assert preserved[receipt] is None and after[receipt] is not None
                journal = tool.owned_directory(stack, archive, private=True)
                assert tool.verify_receipt(journal, "completed").startswith("completed-")
                after[receipt] = None
            assert after == preserved, case
            if case == "late-live-edit":
                assert (linked / LEAF).read_bytes() == EDIT and not (admin / "index.lock").exists()
            elif case == "late-index-lock":
                assert (admin / "index.lock").read_bytes() == b"new foreign lock"
            else:
                assert snapshot([admin / "index.lock"]) == locked, case
            if case == "occupied-terminal":
                assert (completed / "foreign").read_bytes() == EDIT
            else:
                assert not completed.exists()
        else:
            assert detail["state"] == "finalized" and detail["already_finalized"] == (
                case in ("writer-completed", "kill-archived")), (case, detail)
            assert not pending.exists() and not (admin / "index.lock").exists()
            for leaf in ("manifest.json", "swap-file", "swap-index", "lock-owner"):
                assert snapshot([completed / leaf])[completed / leaf] == preserved[archive / leaf], case
            assert (linked / LEAF).read_bytes() == NEW
            assert run_git(linked, "diff-index", "--cached", "--quiet", new, "--") == ""
            repeats, replay = finalize_cli(linked, old, new)
            assert repeats == 0 and replay["already_finalized"] and replay["archive_id"] == detail["archive_id"]
            output = root / "private"
            output.mkdir(mode=0o700)
            read, copied = cli(linked, slot="completed", destination=output)
            retained = EDIT if case == "late-original-fd" else OLD
            assert read == 0 and copied["state"] == "published" and copied["sha256"] == hashlib.sha256(retained).hexdigest()
            assert copied["retained_bytes_changed"] == detail["retained_original_bytes_changed"] == (case == "late-original-fd")
            assert (output / "godot-kotlin-retained-file.bin").read_bytes() == retained
            if case == "retire-apply":
                preview, item = retirement(linked, "completed", old, new)
                assert preview == 0 and item["archive_id"] == detail["archive_id"]
                assert retirement(linked, "completed", old, new, item["archive_id"])[0] == 0
                incoming = advance(root, linked)
                assert apply_cli(linked, new, incoming)[0] == 0
        print(f"LINKED_PULL_FINALIZE case={case} finalize_exit={result} preserved=true")


def check_settled(case):
    with tempfile.TemporaryDirectory(prefix="godot-linked-settled-") as directory, ExitStack() as stack:
        root = Path(directory).resolve()
        primary, linked, admin, old, new = fixture(root)
        pending, completed = (admin / tool.SLOTS[slot] for slot in ("pending", "completed"))
        descriptor = stack.enter_context((linked / LEAF).open("r+b")) if case == "late-original" else None
        phase = {"crashed-after-unlock": "unlocked", "missing-receipt": "unlocked",
                 "crashed-during-finalize": "ref"}.get(case, "settled")
        apply_crash(root, admin, phase)
        if case == "crashed-during-finalize":
            stopped = subprocess.run([sys.executable, __file__, "--worker", str(root), "kill-unlocked"],
                                     capture_output=True, text=True, timeout=20)
            assert stopped.returncode == -signal.SIGKILL and not stopped.stderr, stopped
            wait_ref_locks(primary, admin)
        if case in ("crashed-after-unlock", "crashed-during-finalize"):
            assert (pending / tool.SETTLEMENT).is_file(), "Git index unlocked before persisting the completed receipt"
            assert not (admin / "index.lock").exists()
        elif case == "missing-receipt" and (pending / tool.SETTLEMENT).is_file():
            # Model a legacy writer that stopped before creating a receipt.
            (pending / tool.SETTLEMENT).unlink()
        tip = advance(root, linked)
        if case != "advanced-tracker":
            run_git(linked, "-c", "core.hooksPath=/dev/null", "merge", "--ff-only", tip)
        if case == "late-original":
            descriptor.write(EDIT)
            descriptor.truncate()
            descriptor.flush()
            os.fsync(descriptor.fileno())
        if case == "bad-receipt":
            (pending / tool.SETTLEMENT).write_text("{}")
        if case == "foreign-lock":
            (admin / "index.lock").write_bytes(EDIT)
        if case == "occupied-slot":
            completed.mkdir(mode=0o700)
            (completed / "foreign").write_bytes(EDIT)
        if case == "uncertain-archive":
            path = pending / "swap-file"
            stack.enter_context(path.open("rb"))
            path.unlink()
            path.write_bytes(OLD)
        protected = [
            linked / LEAF, linked / "protected.txt", admin / "index", admin / "index.lock", admin / "HEAD",
            admin / "logs/HEAD", primary / LEAF, primary / ".git/index",
            primary / ".git" / BRANCH, primary / ".git" / TRACKER,
            primary / ".git/logs" / BRANCH, primary / ".git/logs" / TRACKER,
        ]
        state = snapshot(protected)
        refs = run_git(primary, "show-ref")
        archived = snapshot_archive(pending)
        pending_inode = pending.stat().st_ino
        default, detail = finalize_cli(linked, old, new)
        assert default == 1 and detail["state"] == "refused" and snapshot_archive(pending) == archived, detail
        if case.startswith("fault-"):
            interrupted = subprocess.run([sys.executable, __file__, "--worker", str(root), case],
                                         capture_output=True, text=True, timeout=20)
            assert interrupted.returncode == -signal.SIGKILL and not interrupted.stderr, interrupted
        result, detail = finalize_cli(linked, old, new, archive_settled=True)
        refused = case in {"missing-receipt", "bad-receipt", "foreign-lock", "occupied-slot", "uncertain-archive"}
        assert result == int(refused), (case, detail)
        assert snapshot(protected) == state and run_git(primary, "show-ref") == refs, case
        if refused:
            assert detail["state"] == "refused" and snapshot_archive(pending) == archived, (case, detail)
            if case == "occupied-slot":
                assert (completed / "foreign").read_bytes() == EDIT
            else:
                assert not completed.exists()
        else:
            assert detail["state"] == "finalized" and detail["archive_only"], (case, detail)
            assert detail["already_finalized"] == (case == "fault-after-archive")
            assert detail["retained_original_bytes_changed"] == (case == "late-original")
            assert not pending.exists() and completed.stat().st_ino == pending_inode
            for leaf in ("manifest.json", "swap-file", "swap-index", "lock-owner", tool.SETTLEMENT):
                assert snapshot([completed / leaf])[completed / leaf] == archived[pending / leaf], case
            result, repeated = finalize_cli(linked, old, new, archive_settled=True)
            assert result == 0 and repeated["already_finalized"] and repeated["archive_id"] == detail["archive_id"]
            output = root / "private"
            output.mkdir(mode=0o700)
            read, copied = invoke("linked_pull_recovery.py", linked, "--sealed-slot", "completed",
                                  "--copy-directory", str(output))
            assert read == 0 and copied["archive_id"] == detail["archive_id"], copied
            assert (output / "godot-kotlin-retained-file.bin").read_bytes() == (EDIT if case == "late-original" else OLD)
        print(f"LINKED_PULL_ARCHIVE_SETTLED case={case} finalize_exit={result} preserved=true")


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "--worker":
        return worker(Path(sys.argv[2]), sys.argv[3])
    for case in CASES:
        check(case)
    for case in SETTLED_CASES:
        check_settled(case)
    print(f"LINKED_PULL_FINALIZE_RESULT cases={len(CASES)} settled_cases={len(SETTLED_CASES)} failures=0")
    return 0


if __name__ == "__main__":
    sys.exit(main())
