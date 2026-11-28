#!/usr/bin/env python3
"""Verify explicit forward recovery in disposable real Git/APFS worktrees."""

from contextlib import ExitStack
from hashlib import sha256
import fcntl
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import linked_pull_apply as writer
import linked_pull_recovery as tool
from parity.linked_pull_multi import LATE, NEW, OLD, NAMES, inspect_cli, interrupt, prepare
from parity.linked_pull_recovery import BRANCH, TRACKER, grants, run_git, snapshot
from parity.linked_pull_rollback import ref_locks, wait_ref_locks

INITIAL_PHASES = ("journal", "index-lock", "prepared")
SINGLE_PREFIX = (*INITIAL_PHASES, "worktree", "index")
PREFIX = (*INITIAL_PHASES, "file-1", "file-2", "file-3", "file-4", "index")
REKILL = ("file-2", "file-3", "file-4", "index")
REFUSED = ("wrong-old", "wrong-new", "wrong-tracker", "missing-grant", "published", "missing-lock",
           "foreign-lock", "dirty-live", "edited-parked", "forged-index", "busy", "late-regular", "late-directory")


def worker(root, action, wanted):
    linked, primary = root / "linked", root / "primary"
    admin = Path(run_git(linked, "rev-parse", "--absolute-git-dir"))
    manifest = json.loads((admin / tool.SLOTS["pending"] / "manifest.json").read_bytes())
    os.environ.update(grants(linked))
    target_index = 0 if manifest["schema"] == tool.SCHEMA else 1

    def checkpoint(phase):
        if phase == "prepared":
            assert all(path.is_file() for path in ref_locks(primary, admin))
        if phase != wanted:
            return
        if action == "kill":
            os.kill(os.getpid(), signal.SIGKILL)
        target = linked / NAMES[target_index]
        target.rename(linked / "saved-target")
        if action == "late-directory":
            target.mkdir()
            (target / ".git").write_bytes(b"gitdir: externally owned nested worktree\n")
        else:
            target.write_bytes(LATE)

    try:
        writer.resume_apply(linked, TRACKER, manifest["old"], manifest["new"], checkpoint=checkpoint)
    except tool.Refused as refused:
        print(json.dumps({"state": "refused", "reason": str(refused)}))
        return 1
    raise AssertionError(f"resume fault was not observed at {wanted}")


def resume_cli(linked, old, new, *, tracker=TRACKER, missing_grant=False):
    environment = dict(os.environ, **grants(linked))
    if missing_grant:
        del environment["GODOT_KOTLIN_VCS_SWITCH_WORKTREE_ROOT"]
    result = subprocess.run([sys.executable, str(ROOT / "linked_pull_apply.py"), str(linked),
                             "--tracker", tracker, "--expect-old", old, "--expect-incoming", new, "--resume"],
                            env=environment, capture_output=True, text=True, timeout=26)
    assert not result.stderr, result.stderr
    return result.returncode, json.loads(result.stdout)


def run_worker(root, primary, admin, action, wanted):
    process = subprocess.run([sys.executable, __file__, "--worker", str(root), action, wanted],
                             capture_output=True, text=True, timeout=24)
    assert process.returncode == (-signal.SIGKILL if action == "kill" else 1) and not process.stderr, process.stderr
    wait_ref_locks(primary, admin)
    return process


def check(case, *, initial, interrupt_again=None, count=4, object_format="sha1"):
    with tempfile.TemporaryDirectory(prefix="godot-linked-resume-") as directory, ExitStack() as stack:
        root = Path(directory).resolve()
        primary, linked, admin, old, new, names = prepare(root, case, count, object_format=object_format)
        live = [linked / name for name in names]
        original = snapshot(live)
        original_index = snapshot([admin / "index"])[admin / "index"]
        changed = 0 if count == 1 else 1
        parked_names = ["swap-file"] if count == 1 else [f"swap-file-{index}" for index in range(count)]
        pending, completed = (admin / tool.SLOTS[slot] for slot in ("pending", "completed"))
        protected = [primary / name for name in names] + [
            primary / ".git/index", primary / ".git/config", primary / ".git/HEAD", linked / "untouched.txt",
            admin / "gitdir", admin / "HEAD"]
        unchanged = snapshot(protected)
        interrupt(root, primary, admin, "apply-single" if count == 1 else "apply", initial)
        if case == "rollback-prefix":
            interrupt(root, primary, admin, "rollback", "rollback-file-3")
        if interrupt_again:
            run_worker(root, primary, admin, "kill", interrupt_again)
        lock = admin / "index.lock"
        if case in ("missing-lock", "foreign-lock"):
            lock.unlink()
            if case == "foreign-lock":
                lock.write_bytes(b"held by independent owner")
        if case == "dirty-live":
            live[min(2, count - 1)].write_bytes(LATE)
        if case == "edited-parked":
            (pending / parked_names[0]).write_bytes(LATE)
        if case == "forged-index":
            # Update the still-owned parked index inode and its manifest digest to
            # claim the wrong Git tree. Independent Git index inspection must refuse.
            parked = pending / "swap-index"
            parked.write_bytes((admin / "index").read_bytes())
            ledger = pending / "manifest.json"
            intent = json.loads(ledger.read_bytes())
            intent["index"][1][4] = parked.stat().st_size
            intent["index"][1][5] = sha256(parked.read_bytes()).hexdigest()
            ledger.write_text(json.dumps(intent) + "\n")
        if case == "busy":
            owner = stack.enter_context((admin / tool.OWNER).open("rb"))
            fcntl.flock(owner.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        before = snapshot(live + [admin / "index", lock, pending / "manifest.json", *pending.glob("swap-*")])
        former_refs = run_git(primary, "show-ref")
        if case in ("late-regular", "late-directory"):
            stopped = run_worker(root, primary, admin, case, "before-worktree-swap" if count == 1 else "before-file-2")
            code, status = stopped.returncode, json.loads(stopped.stdout)
        else:
            code, status = resume_cli(linked, "1" * len(old) if case == "wrong-old" else old,
                                      "2" * len(new) if case == "wrong-new" else new,
                                      tracker="refs/remotes/ungranted/main" if case == "wrong-tracker" else TRACKER,
                                      missing_grant=case == "missing-grant")
        expected = 2 if case == "busy" else int(case in REFUSED)
        assert code == expected and snapshot(protected) == unchanged, (case, status)
        if case == "late-regular":
            # A file installed by an outside process at the final exchange
            # boundary must remain live; the verified incoming inode stays parked.
            parked = pending / parked_names[changed]
            assert snapshot([parked])[parked] == before[parked]
            assert parked.read_bytes() == NEW[names[changed]]
            assert live[changed].read_bytes() == LATE
            saved = linked / "saved-target"
            assert snapshot([saved])[saved] == original[live[changed]]
            assert saved.read_bytes() == OLD[names[changed]]
            assert (admin / "index").read_bytes() == before[admin / "index"][1]
            assert run_git(primary, "show-ref") == former_refs and lock.samefile(pending / "lock-owner")
        elif case == "late-directory":
            assert (live[changed] / ".git").read_bytes() == b"gitdir: externally owned nested worktree\n"
            assert (linked / "saved-target").read_bytes() == OLD[names[changed]]
            assert (pending / parked_names[changed]).read_bytes() == NEW[names[changed]]
            assert run_git(primary, "show-ref") == former_refs and lock.samefile(pending / "lock-owner")
        elif expected:
            assert status["state"] == ("busy" if expected == 2 else "refused")
            assert snapshot(before) == before and run_git(primary, "show-ref") == former_refs and not completed.exists(), case
        else:
            assert status["resumed"] and status["files"] == list(names), status
            assert not pending.exists() and not lock.exists()
            assert run_git(linked, "rev-parse", BRANCH) == new and run_git(linked, "rev-parse", TRACKER) == new
            assert run_git(linked, "diff-index", "--cached", "--quiet", new) == ""
            assert [path.read_bytes() for path in live] == [NEW[name] for name in names]
            for path, parked in zip(live, parked_names, strict=True):
                saved = completed / parked
                assert snapshot([saved])[saved] == original[path]
            saved_index = completed / "swap-index"
            assert snapshot([saved_index])[saved_index] == original_index
            assert inspect_cli(linked, slot="completed")[1]["state"] == "published"
            assert resume_cli(linked, old, new)[0] == 1 and completed.is_dir()
        wait_ref_locks(primary, admin)
        marker = "LINKED_PULL_SINGLE_RESUME" if count == 1 else "LINKED_PULL_RESUME"
        print(f"{marker} case={case} initial={initial} exit={code} preserved=true")


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "--worker":
        return worker(Path(sys.argv[2]), sys.argv[3], sys.argv[4])
    for phase in PREFIX:
        check(phase, initial=phase)
    for phase in REKILL:
        check(f"reinterrupt-{phase}", initial="file-1", interrupt_again=phase)
    check("rollback-prefix", initial="index")
    phases = {"published": "ref"}
    for case in REFUSED:
        check(case, initial=phases.get(case, "file-1"))
    for phase in SINGLE_PREFIX:
        check(phase, initial=phase, count=1)
    for phase in ("worktree", "index"):
        check(f"reinterrupt-{phase}", initial="journal", interrupt_again=phase, count=1)
    check("sha256", initial="index", count=1, object_format="sha256")
    phases = {"published": "ref", "forged-index": "worktree",
              "late-regular": "index-lock", "late-directory": "index-lock"}
    for case in REFUSED:
        check(case, initial=phases.get(case, "worktree"), count=1)
    print(f"LINKED_PULL_SINGLE_RESUME_RESULT cases={len(SINGLE_PREFIX) + 3 + len(REFUSED)} failures=0")
    print(f"LINKED_PULL_RESUME_RESULT cases={len(PREFIX) + len(REKILL) + len(REFUSED) + 1} failures=0")
    return 0


if __name__ == "__main__":
    sys.exit(main())
