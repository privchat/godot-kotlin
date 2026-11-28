#!/usr/bin/env python3
"""Exercise journaled tracked-file deletions and unrelated state preservation."""

import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import linked_pull_apply as writer
import linked_pull_recovery as recovery
from parity.linked_pull_history_gc import prune
from parity.linked_pull_modes import AUTHOR
from parity.linked_pull_recovery import BRANCH, TRACKER, grants, run_git, snapshot
from parity.linked_pull_retire import invoke
from parity.linked_pull_rollback import wait_ref_locks

REMOVED = ("assets/discard.bin", "deleted.bin")
REPLACED = "replacement.bin"
OLD, NEW, LATE = b"original\x00", b"new data\x00", b"late edit\x00"
CASES = ("publish", "resume", "rollback", "finalize", "pruned-archive", "requires-opt-in",
         "new-local-file-before-rollback", "dirty-deletion", "removed-parent", "addition-refused")


def fixture(root, case):
    primary, linked, source = (root / side for side in ("primary", "linked", "source"))
    run_git(root, "init", "-qb", "main", str(primary))
    (primary / "assets").mkdir()
    for name in (*REMOVED, REPLACED):
        (primary / name).write_bytes(OLD)
    if case != "removed-parent":
        (primary / "assets/keep.bin").write_bytes(b"unrelated")
    run_git(primary, "add", ".")
    run_git(primary, *AUTHOR, "commit", "-qm", "original")
    old = run_git(primary, "rev-parse", "HEAD")
    run_git(primary, "worktree", "add", "-qb", BRANCH.removeprefix("refs/heads/"), str(linked), old)
    run_git(root, "clone", "--no-hardlinks", "-q", str(primary), str(source))
    for name in REMOVED:
        (source / name).unlink()
    (source / REPLACED).write_bytes(NEW)
    if case == "addition-refused":
        (source / "addition.bin").write_bytes(NEW)
    run_git(source, "add", "--all")
    run_git(source, *AUTHOR, "commit", "-qm", "incoming")
    new = run_git(source, "rev-parse", "HEAD")
    run_git(linked, "fetch", "-q", "--no-write-fetch-head", str(source), new)
    run_git(linked, "update-ref", TRACKER, new)
    if case != "removed-parent":
        (linked / "assets/keep.bin").write_bytes(LATE)
    return primary, linked, Path(run_git(linked, "rev-parse", "--absolute-git-dir")), old, new


def worker(root, old, new, target_phase):
    linked = root / "linked"
    os.environ.update(grants(linked))

    def checkpoint(phase):
        if phase == target_phase:
            os.kill(os.getpid(), signal.SIGKILL)

    writer.apply(linked, TRACKER, old, new, multi=True, allow_nested_paths=True, allow_deletions=True,
                 checkpoint=checkpoint)
    raise AssertionError("transaction did not reach the interruption checkpoint")


def check(case):
    with tempfile.TemporaryDirectory(prefix="godot-linked-deletion-") as scratch:
        root = Path(scratch).resolve()
        primary, linked, admin, old, new = fixture(root, case)
        if case == "dirty-deletion":
            (linked / REMOVED[0]).write_bytes(LATE)
        protected = snapshot([primary / ".git/index", linked / "assets/keep.bin", *(primary / name for name in REMOVED)])
        live_files = [admin / "index", admin / "HEAD", *(linked / name for name in (*REMOVED, REPLACED))]
        before = snapshot(live_files)
        refs = run_git(primary, "show-ref")
        common = ("--tracker", TRACKER, "--expect-old", old, "--expect-incoming", new)
        commits = ("--expect-old", old, "--expect-incoming", new)
        allowed = case in ("publish", "resume", "rollback", "finalize", "pruned-archive")
        slot = "rolled-back" if case == "rollback" else "completed"
        with (linked / REMOVED[0]).open("r+b") as editor:
            if case in ("resume", "rollback", "finalize", "new-local-file-before-rollback"):
                phase = "ref" if case == "finalize" else "file-2"
                stopped = subprocess.run([sys.executable, __file__, "--worker", str(root), old, new, phase],
                                         capture_output=True, timeout=30)
                assert stopped.returncode == -signal.SIGKILL and not stopped.stderr, stopped.stderr
                wait_ref_locks(primary, admin)
                assert all(not (linked / name).exists() for name in REMOVED), case
                recovery_dir = root / "pending-copy"
                recovery_dir.mkdir(mode=0o700)
                code, copy = invoke("linked_pull_recovery.py", linked, "--pending-preimages", "--file", REMOVED[0],
                                    "--copy-directory", str(recovery_dir))
                assert code == 0 and Path(copy["copy"]).read_bytes() == OLD, copy
                if case == "new-local-file-before-rollback":
                    (linked / REMOVED[0]).write_bytes(LATE)
                    before = snapshot(live_files)
                if case == "resume":
                    status, result = invoke("linked_pull_apply.py", linked, *common, "--resume")
                elif case == "finalize":
                    status, result = invoke("linked_pull_finalize.py", linked, *commits)
                else:
                    status, result = invoke("linked_pull_rollback.py", linked, *commits)
            else:
                deletion = () if case == "requires-opt-in" else ("--allow-deletions",)
                status, result = invoke("linked_pull_apply.py", linked, *common, "--multi-file", "--allow-nested-paths",
                                        *deletion)
            assert status == int(not allowed), (case, result)
            if case == "pruned-archive":
                editor.write(LATE)
                editor.flush()
                os.fsync(editor.fileno())
        assert snapshot(protected) == protected, case
        if not allowed:
            assert result["state"] == "refused" and snapshot(live_files) == before, case
            assert run_git(primary, "show-ref") == refs, case
            if case not in ("new-local-file-before-rollback", "dirty-deletion"):
                assert not any((admin / name).exists() for name in recovery.SLOTS.values()), case
        else:
            expect = old if slot == "rolled-back" else new
            assert run_git(linked, "rev-parse", BRANCH) == expect, case
            assert run_git(linked, "diff-index", "--cached", "--quiet", expect, "--") == "", case
            if slot == "rolled-back":
                assert snapshot(live_files) == before, case
                expected = {REPLACED: NEW}
            else:
                assert all(not (linked / name).exists() for name in REMOVED), case
                assert (linked / REPLACED).read_bytes() == NEW, case
                expected = {name: OLD for name in (*REMOVED, REPLACED)}
            selection = ("--sealed-slot", slot)
            if case == "pruned-archive":
                code, preview = invoke("linked_pull_retire.py", linked, *commits, "--slot", slot, "--preview")
                assert code == 0, preview
                archive_id = preview["archive_id"]
                code, retired = invoke("linked_pull_retire.py", linked, *commits, "--slot", slot, "--archive-id", archive_id)
                assert code == 0, retired
                prune(primary, linked, admin, old, new, both=True)
                selection = ("--archive", archive_id)
                expected[REMOVED[0]] = LATE
            code, info = invoke("linked_pull_recovery.py", linked, *selection)
            assert code == 0 and info["schema"] == recovery.DELETION_SCHEMA and set(info["files"]) == set(expected), info
            output = root / "output"
            output.mkdir(mode=0o700)
            if slot == "rolled-back":
                code, archive = invoke("linked_pull_recovery.py", linked, *selection, "--file", REPLACED,
                                       "--copy-directory", str(output))
                assert code == 0 and Path(archive["copy"]).read_bytes() == NEW, archive
            else:
                code, archive = invoke("linked_pull_recovery.py", linked, *selection, "--bundle",
                                       "--copy-directory", str(output))
                assert code == 0, archive
                with ZipFile(archive["bundle"]) as bundle:
                    assert set(bundle.namelist()) == set(expected) and bundle.testzip() is None, case
                    assert all(bundle.read(name) == data for name, data in expected.items()), case
                if case == "pruned-archive":
                    assert archive["object_proof"] == "archived", archive
        print(f"LINKED_PULL_DELETION case={case} exit={status} preserved=true")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--worker":
        worker(Path(sys.argv[2]), *sys.argv[3:])
    else:
        for case in CASES:
            check(case)
        print(f"LINKED_PULL_DELETION_RESULT cases={len(CASES)} failures=0")
