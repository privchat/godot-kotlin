#!/usr/bin/env python3
"""Preserve parked files when Git prunes objects before journal retirement."""

from contextlib import ExitStack
import hashlib
from pathlib import Path
import shutil
import sys
import tempfile
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import linked_pull_recovery as tool
from parity.linked_pull_history_gc import IDENTITY, prune
from parity.linked_pull_multi import LATE, NEW, OLD, apply_cli, interrupt, prepare
from parity.linked_pull_recovery import TRACKER, run_git, snapshot
from parity.linked_pull_retire import apply_crash, invoke
from parity.linked_pull_rollback import run_rollback

CASES = ("pending", "pending-sha256", "sealed", "rolled-back", "tampered", "legacy", "oversized")


def check(case):
    with tempfile.TemporaryDirectory(prefix="godot-linked-proof-before-retire-") as directory, ExitStack() as stack:
        root = Path(directory).resolve()
        multi = case == "pending-sha256"
        primary, linked, admin, old, new, names = prepare(root, case, 3 if multi else 1,
                                                         object_format="sha256" if multi else "sha1")
        if case == "oversized":
            source = root / "source"
            message = root / "oversized-message"
            message.write_text("commit exceeds proof byte cap\n" + "x" * tool.MAX_PROOF_METADATA)
            run_git(source, *IDENTITY, "commit", "--amend", "-qF", str(message))
            new = run_git(source, "rev-parse", "HEAD")
            run_git(linked, "fetch", "-q", "--no-write-fetch-head", str(source), new)
            run_git(linked, "update-ref", TRACKER, new)
        name = names[0]
        parked = "swap-file-0" if multi else "swap-file"
        if case == "rolled-back":
            apply_crash(root, admin, "index")
            descriptor = stack.enter_context((linked / name).open("ab"))
            assert run_rollback(linked, old, new)[0] == 0
            slot = "rolled-back"
        else:
            descriptor = stack.enter_context((linked / name).open("ab"))
            if case == "sealed":
                assert apply_cli(linked, old, new, multi=False)[0] == 0
                slot = "completed"
            else:
                if multi:
                    interrupt(root, primary, admin, "apply", "unlocked")
                else:
                    apply_crash(root, admin, "unlocked")
                slot = "pending"

        journal = admin / tool.SLOTS[slot]
        proof = journal / tool.OBJECT_PROOF
        assert proof.is_dir() == (case != "oversized"), "Git proof should be stored before any journal is published"
        descriptor.write(LATE)
        descriptor.flush()
        data = (NEW if slot == "rolled-back" else OLD)[name] + LATE
        assert (journal / parked).read_bytes() == data
        if case == "tampered":
            blob = proof / "blob-0-0"
            blob.write_bytes(b"unverified")
        elif case == "legacy":
            shutil.rmtree(proof)

        output = root / "output"
        output.mkdir(mode=0o700)
        choice = ("--pending-preimages",) if slot == "pending" else ("--sealed-slot", slot)
        before_code, before = invoke("linked_pull_recovery.py", linked, *choice)
        assert before_code == 0 and "object_proof" not in before, before
        prune(primary, linked, admin, old, new, both=slot != "rolled-back")
        expected_files = snapshot([admin / "index", admin / "HEAD", primary / ".git/index",
                                   journal, *journal.iterdir(), *(proof.iterdir() if proof.exists() else ()),
                                   *(linked / file for file in names), *(primary / file for file in names)])
        refs = run_git(primary, "show-ref")
        bundle = ("--bundle",) if multi else ()
        code, result = invoke("linked_pull_recovery.py", linked, *choice, *bundle, "--copy-directory", str(output))
        if case in ("tampered", "legacy", "oversized"):
            assert code == 1 and result["state"] == "refused" and not list(output.iterdir()), result
        else:
            assert code == 0 and result["object_proof"] == "archived", result
            assert result["state"] == ("pending-preimages" if slot == "pending" else "sealed")
            if multi:
                with ZipFile(result["bundle"]) as archive:
                    assert archive.namelist() == list(names) and archive.testzip() is None
                    assert all(archive.read(file) == (data if file == name else OLD[file]) for file in names)
            else:
                assert Path(result["copy"]).read_bytes() == data and result["sha256"] == hashlib.sha256(data).hexdigest()
        assert snapshot(expected_files) == expected_files and run_git(primary, "show-ref") == refs
        print(f"LINKED_PULL_JOURNAL_PROOF case={case} exit={code} slot={slot} pruned=true preserved=true")


if __name__ == "__main__":
    for case in CASES:
        check(case)
    print(f"LINKED_PULL_JOURNAL_PROOF_RESULT cases={len(CASES)} failures=0")
