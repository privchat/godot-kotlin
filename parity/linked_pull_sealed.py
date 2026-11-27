#!/usr/bin/env python3
"""Recover sealed terminal data after live Git state changes on macOS."""

from contextlib import ExitStack
import fcntl
import hashlib
import os
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import linked_pull_recovery as tool
from parity.linked_pull_multi import LATE, OLD, USER, apply_cli, inspect_cli, prepare
from parity.linked_pull_recovery import EDIT, LEAF, NEW as SINGLE_NEW, OLD as SINGLE_OLD, TRACKER, run_git, snapshot
from parity.linked_pull_retire import apply_crash, fixture, invoke, retirement
from parity.linked_pull_rollback import run_rollback

CASES = (
    "completed", "rolled-back", "multi", "wide", "wrong-file", "no-selection", "unsealed",
    "wrong-slot", "replaced-archive", "wrong-owner", "busy-owner", "no-overwrite",
)
COPY_NAME = "godot-kotlin-retained-file.bin"


def check(case):
    with tempfile.TemporaryDirectory(prefix="godot-linked-sealed-") as scratch, ExitStack() as stack:
        root = Path(scratch).resolve()
        slot = "rolled-back" if case == "rolled-back" else "completed"
        output = root / "output"
        output.mkdir(mode=0o700)
        expected = SINGLE_NEW if slot == "rolled-back" else SINGLE_OLD
        suffix = EDIT
        if case in ("multi", "wide", "no-selection"):
            wide = case == "wide"
            primary, linked, admin, old, new, names = prepare(root, case, 5 if wide else 3)
            selected = names[-1]
            parked = f"swap-file-{len(names) - 1}"
            expected = OLD[selected]
            suffix = LATE
            descriptor = stack.enter_context((linked / selected).open("ab"))
            assert apply_cli(linked, old, new, wide=wide)[0] == 0
        else:
            primary, linked, admin, old, new = fixture(root)
            selected = LEAF
            parked = "swap-file"
            if slot == "rolled-back":
                apply_crash(root, admin)
            descriptor = stack.enter_context((linked / selected).open("ab"))
            if slot == "rolled-back":
                assert run_rollback(linked, old, new)[0] == 0
            else:
                assert apply_cli(linked, old, new, multi=False)[0] == 0
        descriptor.write(suffix)
        descriptor.flush()
        terminal = admin / tool.SLOTS[slot]
        assert os.path.samestat(os.fstat(descriptor.fileno()), (terminal / parked).stat())
        assert (terminal / parked).read_bytes() == expected + suffix

        # Change HEAD, the tracked branch and the tracker through real Git.
        run_git(linked, *USER, "commit", "--allow-empty", "-qm", "later change")
        run_git(linked, "update-ref", "-d", TRACKER)
        run_git(linked, "switch", "-qc", "later-branch")
        foreign_lock = admin / "index.lock"
        foreign_lock.write_bytes(b"independent Git lock")
        assert inspect_cli(linked, slot=slot, output=output)[0] == 1
        assert retirement(linked, slot, old, new)[0] == 1

        receipt = terminal / tool.SETTLEMENT
        if case == "unsealed":
            receipt.unlink()
        if case == "wrong-slot":
            other = "rolled-back"
            terminal = terminal.rename(admin / tool.SLOTS[other])
            receipt = terminal / tool.SETTLEMENT
            slot = other
        if case == "replaced-archive":
            replacement = root / "different-inode"
            replacement.write_bytes(expected + suffix)
            replacement.replace(terminal / parked)
        owner = admin / tool.OWNER
        if case == "wrong-owner":
            owner.write_bytes(b"changed recovery owner")
        if case == "busy-owner":
            lock = stack.enter_context(owner.open("rb"))
            fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        if case == "no-overwrite":
            (output / COPY_NAME).write_bytes(b"user bytes")

        protected = [primary / ".git/index", primary / selected, linked / selected, admin / "HEAD",
                     admin / "index", foreign_lock, owner, terminal, terminal / parked, terminal / "swap-index", receipt]
        saved = snapshot(protected)
        refs = run_git(primary, "show-ref")
        flags = ["--sealed-slot", slot]
        if case in ("completed", "rolled-back", "multi", "wide"):
            status, info = invoke("linked_pull_recovery.py", linked, *flags)
            assert status == 0 and info["state"] == "sealed" and info["archive_id"].startswith(slot + "-"), info
            assert info["files"][selected]["retained_bytes_changed"] and not list(output.iterdir()), info
        if case in ("multi", "wide"):
            flags += ["--file", selected]
        if case == "wrong-file":
            flags += ["--file", "missing.bin"]
        status, info = invoke("linked_pull_recovery.py", linked, *flags, "--copy-directory", str(output))
        if case in ("completed", "rolled-back", "multi", "wide"):
            assert status == 0 and info["state"] == "sealed", info
            assert (output / COPY_NAME).read_bytes() == expected + suffix
            assert info["sha256"] == hashlib.sha256(expected + suffix).hexdigest(), info
        elif case == "busy-owner":
            assert status == 2 and info["state"] == "busy" and not list(output.iterdir()), info
        else:
            assert status == 1 and info["state"] == "refused", info
            if case == "no-overwrite":
                assert (output / COPY_NAME).read_bytes() == b"user bytes"
            else:
                assert not list(output.iterdir())
        assert snapshot(protected) == saved and run_git(primary, "show-ref") == refs, case
        print(f"LINKED_PULL_SEALED case={case} exit={status} state={info['state']} preserved=true")


if __name__ == "__main__":
    for case in CASES:
        check(case)
    print(f"LINKED_PULL_SEALED_RESULT cases={len(CASES)} failures=0")
