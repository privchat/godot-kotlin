#!/usr/bin/env python3
"""Exercise a bounded 33–64-file linked Pull with real Git and recoverable APFS slots."""

import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import linked_pull_apply as writer
import linked_pull_recovery as recovery
from parity.linked_pull_extended import contents, fixture
from parity.linked_pull_history_gc import prune
from parity.linked_pull_multi import LATE, USER
from parity.linked_pull_recovery import BRANCH, TRACKER, grants, run_git, snapshot
from parity.linked_pull_retire import invoke
from parity.linked_pull_rollback import wait_ref_locks

PUBLISHED = ("minimum", "maximum", "resume", "finalize")
REFUSED = ("below", "above", "old-option", "nested", "byte-budget")


def worker(linked, old, new, interrupt):
    os.environ.update(grants(linked))

    def checkpoint(phase):
        if phase == interrupt:
            os.kill(os.getpid(), signal.SIGKILL)

    writer.apply(linked, TRACKER, old, new, large=True, checkpoint=checkpoint)
    raise AssertionError("did not reach the interruption checkpoint")


def check(case):
    count = {"maximum": 64, "below": 32, "above": 65}.get(case, 33)
    with tempfile.TemporaryDirectory(prefix="godot-linked-large-pull-") as work:
        root = Path(work).resolve()
        primary, linked, admin, old, new, names = fixture(root, count, long=case == "maximum", nested=case == "nested")
        if case == "byte-budget":
            source = root / "source"
            for name in names[:17]:
                (source / name).write_bytes(b"n" * recovery.MAX_PAYLOAD)
            run_git(source, "add", ".")
            run_git(source, *USER, "commit", "--amend", "--no-edit", "-q")
            new = run_git(source, "rev-parse", "HEAD")
            run_git(linked, "fetch", "-q", "--no-write-fetch-head", str(source), new)
            run_git(linked, "update-ref", TRACKER, new)
        live = [linked / name for name in names]
        protected = snapshot([primary / ".git/index", linked / "unrelated.txt", *(primary / name for name in names)])
        before = snapshot([admin / "index", admin / "HEAD", *live])
        refs = run_git(primary, "show-ref")
        options = ("--tracker", TRACKER, "--expect-old", old, "--expect-incoming", new)
        commits = ("--expect-old", old, "--expect-incoming", new)
        pending, done = (admin / recovery.SLOTS[key] for key in ("pending", "completed"))
        if case in REFUSED:
            mode = "--extended-file-set" if case == "old-option" else "--large-file-set"
            status, detail = invoke("linked_pull_apply.py", linked, *options, mode, timeout=90)
            assert status == 1 and detail["state"] == "refused", detail
            if case == "byte-budget":
                assert "large Pull exceeds its file byte budget" in detail["reason"], detail
            assert snapshot(before) == before and snapshot(protected) == protected and run_git(primary, "show-ref") == refs
            assert not pending.exists() and not done.exists() and not (admin / "index.lock").exists()
            print(f"LINKED_PULL_LARGE case={case} files={count} exit={status} preserved=true")
            return

        slot = "rolled-back" if case == "rollback" else "completed"
        selected = "--sealed-slot", slot
        with live[0].open("ab") as editor:
            if case in ("resume", "rollback", "finalize"):
                phase = "ref" if case == "finalize" else "file-12"
                stop = subprocess.run([sys.executable, __file__, "--worker", str(linked), old, new, phase],
                                      capture_output=True, timeout=160)
                assert stop.returncode == -signal.SIGKILL and not stop.stderr, stop.stderr
                wait_ref_locks(primary, admin)
                status, checked = invoke("linked_pull_recovery.py", linked, "--slot", "pending", timeout=100)
                assert status == 0 and checked["schema"] == recovery.LARGE_SCHEMA, checked
                assert checked["state"] == ("published" if case == "finalize" else "pending"), checked
                if case == "resume":
                    status, detail = invoke("linked_pull_apply.py", linked, *options, "--resume", timeout=150)
                elif case == "rollback":
                    status, detail = invoke("linked_pull_rollback.py", linked, *commits, timeout=150)
                else:
                    status, detail = invoke("linked_pull_finalize.py", linked, *commits, timeout=150)
                assert status == 0, detail
            else:
                status, preview = invoke("linked_pull_apply.py", linked, *options, "--large-file-set", "--preview", timeout=80)
                assert status == 0 and preview["schema"] == recovery.LARGE_SCHEMA, preview
                assert [row["path"] for row in preview["changes"]] == list(names), preview
                assert snapshot(before) == before and not pending.exists()
                status, detail = invoke("linked_pull_apply.py", linked, *options, "--large-file-set",
                                        "--expect-plan", preview["plan_sha256"], timeout=150)
                assert status == 0 and detail["files"] == list(names), detail
            if case == "finalize":
                editor.write(LATE)
                editor.flush()
                os.fsync(editor.fileno())
        terminal = admin / recovery.SLOTS[slot]
        if case == "maximum":
            assert (terminal / "manifest.json").stat().st_size > recovery.MAX_LEGACY_MANIFEST
        commit = old if case == "rollback" else new
        assert run_git(linked, "rev-parse", BRANCH) == commit
        run_git(linked, "diff-index", "--cached", "--quiet", commit, "--")
        assert all(path.read_bytes() == contents(name, slot == "completed") for path, name in zip(live, names, strict=True))
        assert snapshot(protected) == protected and not pending.exists() and not (admin / "index.lock").exists()
        if case == "rollback":
            assert snapshot(before) == before
        if case == "minimum":
            status, preview = invoke("linked_pull_retire.py", linked, "--slot", slot, *commits, "--preview", timeout=150)
            assert status == 0, preview
            status, detail = invoke("linked_pull_retire.py", linked, "--slot", slot, *commits,
                                    "--archive-id", preview["archive_id"], timeout=150)
            assert status == 0 and detail["state"] == "retired", detail
            prune(primary, linked, admin, old, new, both=True)
            selected = "--archive", preview["archive_id"]
        output = root / "copy"
        output.mkdir(mode=0o700)
        status, detail = invoke("linked_pull_recovery.py", linked, *selected, "--bundle",
                                "--copy-directory", str(output), timeout=130)
        assert status == 0 and detail["schema"] == recovery.LARGE_SCHEMA, detail
        if case == "minimum":
            assert detail["object_proof"] == "archived", detail
        with ZipFile(detail["bundle"]) as archive:
            assert archive.namelist() == list(names) and archive.testzip() is None
            for name in names:
                late = LATE if case == "finalize" and name == names[0] else b""
                assert archive.read(name) == contents(name, slot == "rolled-back") + late
        print(f"LINKED_PULL_LARGE case={case} files={count} exit=0 slot={slot} preserved=true")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--worker":
        worker(Path(sys.argv[2]), *sys.argv[3:])
    else:
        cases = sys.argv[1:] or (*PUBLISHED, "rollback", *REFUSED)
        for scenario in cases:
            check(scenario)
        print(f"LINKED_PULL_LARGE_RESULT cases={len(cases)} failures=0")
