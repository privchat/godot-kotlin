#!/usr/bin/env python3
"""Recover an acknowledged Git publication after live checkout state changed."""

import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import linked_pull_recovery as recovery
from linked_pull_finalize import finalize
from parity.linked_pull_recovery import BRANCH, EDIT, LEAF, OLD, fixture, grants, run_git, snapshot
from parity.linked_pull_retire import advance, apply_crash, invoke
from parity.linked_pull_rollback import wait_ref_locks

PROCEED = ("branch-moved", "live-edited", "late-original", "no-index-lock", "interrupted-seal", "reflog-advance")
REFUSE = ("unpublished", "ack-without-record", "implicit-lock-release", "invalid-record", "foreign-index-lock",
          "missing-parked", "foreign-terminal", "archive-settled-only", "reflog-wrong-pair", "reflog-duplicate",
          "reflog-stale", "reflog-missing-branch")


def worker(root, old, new):
    linked = root / "linked"
    os.environ.update(grants(linked))

    def checkpoint(phase):
        if phase == "publication-sealed":
            os.kill(os.getpid(), signal.SIGKILL)

    finalize(linked, old, new, archive_published=True, release_journal_index_lock=True, checkpoint=checkpoint)
    raise AssertionError("did not reach durable settlement")


def check(case):
    with tempfile.TemporaryDirectory(prefix="godot-linked-publication-") as work:
        root = Path(work).resolve()
        primary, linked, admin, old, new = fixture(root)
        pending, completed = (admin / recovery.SLOTS[slot] for slot in ("pending", "completed"))
        lock = admin / "index.lock"
        evidence = pending / recovery.PUBLICATION
        settlement = pending / recovery.SETTLEMENT
        with (linked / LEAF).open("r+b") as editor:
            if case == "unpublished":
                phase = "index"
            elif case == "ack-without-record" or case.startswith("reflog-"):
                phase = "before-publication-record"
            else:
                phase = "ref"
            apply_crash(root, admin, phase)
            assert evidence.exists() == (phase == "ref") and not settlement.exists(), case
            if case == "late-original":
                editor.write(EDIT)
                editor.truncate()
                editor.flush()
                os.fsync(editor.fileno())
        tracker = advance(root, linked)
        if case != "unpublished":
            # Deliberately move the branch and then verify that archive-only recovery never rewrites it.
            run_git(linked, "update-ref", BRANCH, tracker)
        head_log = admin / "logs" / "HEAD"
        if case == "ack-without-record":
            run_git(linked, "reflog", "expire", "--expire=all", "HEAD")
        elif case in ("reflog-wrong-pair", "reflog-duplicate"):
            records = head_log.read_bytes().splitlines(keepends=True)
            marked = [i for i, line in enumerate(records) if b"\tGodot linked explicit Pull " in line]
            assert len(marked) == 1, records
            index = marked[0]
            if case == "reflog-duplicate":
                records.append(records[index])
            else:
                records[index] = records[index].replace(f"{old} {new} ".encode(), f"{old} {old} ".encode(), 1)
            head_log.write_bytes(b"".join(records))
        if case in ("live-edited", "reflog-advance"):
            (linked / LEAF).write_bytes(EDIT)
        elif case == "invalid-record":
            record = json.loads(evidence.read_bytes())
            record["record"]["archive_id"] = "completed-" + "0" * 64
            evidence.write_text(json.dumps(record))
        elif case in ("no-index-lock", "foreign-index-lock"):
            lock.unlink()
            if case == "foreign-index-lock":
                lock.write_bytes(b"foreign Git lock")
        elif case == "missing-parked":
            (pending / "swap-file").rename(pending / "retained-at-other-path")
        elif case == "foreign-terminal":
            completed.mkdir()
            (completed / "foreign.txt").write_bytes(EDIT)

        inspected_operation = None
        if case in ("reflog-advance", "reflog-stale"):
            state, inspection = invoke("linked_pull_recovery.py", linked, "--pending-publication")
            assert state == 0 and inspection["operation"]["publication_evidence"] == "reflogs", inspection
            inspected_operation = inspection["operation"]["id"]
        if case == "reflog-stale":
            run_git(linked, "reflog", "expire", "--expire=all", "HEAD")
        elif case == "reflog-missing-branch":
            run_git(linked, "reflog", "expire", "--expire=all", BRANCH)

        protected_paths = (linked / LEAF, linked / "protected.txt", admin / "HEAD", admin / "logs/HEAD",
                           admin / "index", primary / LEAF, primary / ".git/index", primary / ".git/logs" / BRANCH,
                           completed / "foreign.txt")
        protected = snapshot(protected_paths)
        refs = run_git(primary, "show-ref")
        names = ("manifest.json", "swap-file", "swap-index", "lock-owner", recovery.PUBLICATION)
        archive = snapshot(pending / name for name in names)
        index_lock = snapshot([lock])
        mode = "--archive-settled" if case == "archive-settled-only" else "--archive-published"
        options = ("--expect-old", old, "--expect-incoming", new, mode)
        if case != "implicit-lock-release":
            options += ("--release-journal-index-lock",)
        if case == "interrupted-seal":
            child = subprocess.run([sys.executable, __file__, "--worker", str(root), old, new],
                                   capture_output=True, timeout=25)
            assert child.returncode == -signal.SIGKILL and not child.stderr, child.stderr
            wait_ref_locks(primary, admin)
            assert settlement.exists() and snapshot([lock]) == index_lock
        if inspected_operation:
            options += ("--expect-operation-id", inspected_operation)
        status, result = invoke("linked_pull_finalize.py", linked, *options)
        success = case in PROCEED
        assert status == int(not success), (case, result)
        assert snapshot(protected_paths) == protected and run_git(primary, "show-ref") == refs, case
        if success:
            assert result["state"] == "finalized" and result["archive_only"] and not lock.exists(), result
            assert not pending.exists()
            retained = snapshot(completed / name for name in names)
            assert all(retained[completed / name] == archive[pending / name] for name in names), case
            status, again = invoke("linked_pull_finalize.py", linked, *options)
            assert status == 0 and again["already_finalized"] and again["archive_id"] == result["archive_id"], again
            output = root / "copy"
            output.mkdir(mode=0o700)
            status, copied = invoke("linked_pull_recovery.py", linked, "--sealed-slot", "completed",
                                    "--copy-directory", str(output))
            assert status == 0 and Path(copied["copy"]).read_bytes() == (EDIT if case == "late-original" else OLD), copied
        else:
            assert result["state"] == "refused" and pending.exists() and not settlement.exists(), result
            assert snapshot(archive) == archive and snapshot([lock]) == index_lock, case
        print(f"LINKED_PULL_PUBLICATION case={case} exit={int(not success)} preserved=true")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--worker":
        worker(Path(sys.argv[2]), *sys.argv[3:])
    else:
        for scenario in (*PROCEED, *REFUSE):
            check(scenario)
        print(f"LINKED_PULL_PUBLICATION_RESULT cases={len(PROCEED) + len(REFUSE)} failures=0")
