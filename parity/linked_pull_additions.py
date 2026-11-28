#!/usr/bin/env python3
"""Exercise opted-in regular-file additions and bounded renames in linked Pull."""

import os
from pathlib import Path
import signal
import stat
import subprocess
import sys
import tempfile
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import linked_pull_apply as writer
import linked_pull_recovery as recovery
from parity.linked_pull_history_gc import prune
from parity.linked_pull_modes import AUTHOR
from parity.linked_pull_recovery import BRANCH, TRACKER, grants, run_git, snapshot
from parity.linked_pull_retire import invoke
from parity.linked_pull_rollback import wait_ref_locks

ROOT_ADD = "added.bin"
NESTED_ADD = "assets/new-script"
ORIGINAL = "assets/old-script"
LOCAL, DATA = b"local user bytes\0", b"tracked data\0"
CASES = ("pure-add", "publish", "rename", "resume", "rollback", "finalize", "pruned-archive", "requires-opt-in",
         "existing-untracked", "existing-alias", "late-untracked", "late-added-edit", "new-parent", "case-only-rename")


def fixture(root, case):
    primary, linked, source = (root / name for name in ("primary", "linked", "source"))
    run_git(root, "init", "-qb", "main", str(primary))
    (primary / "assets").mkdir()
    (primary / ORIGINAL).write_bytes(DATA)
    (primary / "assets/keep.bin").write_bytes(b"unrelated")
    run_git(primary, "add", ".")
    run_git(primary, *AUTHOR, "commit", "-qm", "original")
    old = run_git(primary, "rev-parse", "HEAD")
    run_git(primary, "worktree", "add", "-qb", BRANCH.removeprefix("refs/heads/"), str(linked), old)
    run_git(root, "clone", "--no-hardlinks", "-q", str(primary), str(source))
    targets = {
        "pure-add": (ROOT_ADD,),
        "new-parent": ("new/added.bin",),
        "case-only-rename": ("assets/Old-script",),
    }.get(case, (ROOT_ADD, NESTED_ADD))
    if case in ("rename", "pruned-archive", "case-only-rename"):
        (source / ORIGINAL).unlink()
    for name in targets:
        path = source / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(DATA)
        if name == NESTED_ADD:
            path.chmod(0o755)
    if case == "finalize":
        (source / ORIGINAL).write_bytes(b"updated tracked data")
    # Replace the index spelling explicitly so Git records the case-only rename on macOS.
    if case == "case-only-rename":
        run_git(source, "update-index", "--force-remove", "--", ORIGINAL)
    run_git(source, "add", "--all")
    run_git(source, *AUTHOR, "commit", "-qm", "incoming")
    new = run_git(source, "rev-parse", "HEAD")
    run_git(linked, "fetch", "-q", "--no-write-fetch-head", str(source), new)
    run_git(linked, "update-ref", TRACKER, new)
    (linked / "assets/keep.bin").write_bytes(LOCAL)
    addition = ROOT_ADD if case == "existing-untracked" else ROOT_ADD.upper()
    if case in ("existing-untracked", "existing-alias"):
        (linked / addition).write_bytes(LOCAL)
    return primary, linked, Path(run_git(linked, "rev-parse", "--absolute-git-dir")), old, new, targets


def worker(linked, old, new, target_phase, action):
    os.environ.update(grants(linked))

    def checkpoint(phase):
        if phase == target_phase:
            os.kill(os.getpid(), signal.SIGKILL)
        if action == "occupy" and phase == "before-file-1":
            (linked / ROOT_ADD).write_bytes(LOCAL)

    try:
        writer.apply(linked, TRACKER, old, new, multi=True, allow_nested_paths=True, allow_additions=True,
                     checkpoint=checkpoint)
    except (OSError, recovery.Refused):
        if action == "occupy":
            return 1
        raise
    raise AssertionError("transaction did not reach the expected interruption or refusal")


def check(case):
    succeeded = case in ("pure-add", "publish", "rename", "resume", "rollback", "finalize", "pruned-archive")
    with tempfile.TemporaryDirectory(prefix="godot-linked-addition-") as work:
        primary, linked, admin, old, new, targets = fixture(Path(work).resolve(), case)
        protected = snapshot((primary / ".git/index", primary / ORIGINAL, linked / "assets/keep.bin"))
        paths = (admin / "index", admin / "HEAD", linked / ORIGINAL, *(linked / name for name in targets))
        before = snapshot(paths)
        refs = run_git(primary, "show-ref")
        common = ("--tracker", TRACKER, "--expect-old", old, "--expect-incoming", new)
        commits = ("--expect-old", old, "--expect-incoming", new)
        removed = case in ("rename", "pruned-archive", "case-only-rename")
        if case in ("resume", "rollback", "finalize", "late-untracked", "late-added-edit"):
            phase = "ref" if case == "finalize" else "file-1"
            action = "occupy" if case == "late-untracked" else "stop"
            result = subprocess.run([sys.executable, __file__, "--worker", str(linked), old, new, phase, action],
                                    capture_output=True, timeout=30)
            assert result.returncode == (1 if action == "occupy" else -signal.SIGKILL), result.stderr
            wait_ref_locks(primary, admin)
            if case == "late-added-edit":
                (linked / ROOT_ADD).write_bytes(LOCAL)
                before = snapshot(paths)
            if case == "resume":
                status, result = invoke("linked_pull_apply.py", linked, *common, "--resume")
            elif case == "finalize":
                status, result = invoke("linked_pull_finalize.py", linked, *commits)
            elif case == "late-untracked":
                assert (linked / ROOT_ADD).read_bytes() == LOCAL, case
                before = snapshot(paths)
                status, result = invoke("linked_pull_apply.py", linked, *common, "--resume")
            else:
                status, result = invoke("linked_pull_rollback.py", linked, *commits)
        else:
            options = ["--allow-nested-paths"]
            if len(targets) + int(removed) > 1:
                options.append("--multi-file")
            if removed:
                options.append("--allow-deletions")
            if case != "requires-opt-in":
                options.append("--allow-additions")
            status, result = invoke("linked_pull_apply.py", linked, *common, *options)
        assert status == int(not succeeded), (case, result)
        assert snapshot(protected) == protected, case
        if not succeeded:
            assert snapshot(paths) == before and run_git(primary, "show-ref") == refs, case
            if case == "existing-alias":
                assert (linked / ROOT_ADD.upper()).read_bytes() == LOCAL
            print(f"LINKED_PULL_ADDITION case={case} exit={status} preserved=true")
            return
        slot = "rolled-back" if case == "rollback" else "completed"
        expected_rev = old if case == "rollback" else new
        assert run_git(linked, "rev-parse", BRANCH) == expected_rev, case
        run_git(linked, "diff-index", "--cached", "--quiet", expected_rev, "--")
        if case == "rollback":
            assert snapshot(paths) == before, case
            expected = dict.fromkeys(targets, DATA)
        else:
            assert all((linked / name).read_bytes() == DATA for name in targets), case
            if NESTED_ADD in targets:
                assert stat.S_IMODE((linked / NESTED_ADD).stat().st_mode) == 0o755
            assert (linked / ORIGINAL).exists() != removed, case
            expected = {ORIGINAL: DATA} if removed or case == "finalize" else {}
        selection = ("--sealed-slot", slot)
        if case == "pruned-archive":
            code, preview = invoke("linked_pull_retire.py", linked, *commits, "--slot", slot, "--preview")
            assert code == 0, preview
            archive_id = preview["archive_id"]
            code, retired = invoke("linked_pull_retire.py", linked, *commits, "--slot", slot, "--archive-id", archive_id)
            assert code == 0, retired
            prune(primary, linked, admin, old, new, both=True)
            selection = ("--archive", archive_id)
        code, detail = invoke("linked_pull_recovery.py", linked, *selection)
        assert code == 0 and detail["schema"] == recovery.ADDITION_SCHEMA and set(detail["files"]) == set(expected), detail
        if case == "pruned-archive":
            assert detail["object_proof"] == "archived", detail
        if expected:
            output = Path(work).resolve() / "copy"
            output.mkdir(mode=0o700)
            if case == "rollback":
                code, archive = invoke("linked_pull_recovery.py", linked, *selection, "--bundle", "--copy-directory", str(output))
                assert code == 0, archive
                with ZipFile(archive["bundle"]) as bundle:
                    assert {name: bundle.read(name) for name in bundle.namelist()} == expected
            else:
                code, archive = invoke("linked_pull_recovery.py", linked, *selection, "--file", ORIGINAL,
                                       "--copy-directory", str(output))
                assert code == 0 and Path(archive["copy"]).read_bytes() == DATA, archive
        print(f"LINKED_PULL_ADDITION case={case} exit={status} preserved=true")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--worker":
        raise SystemExit(worker(Path(sys.argv[2]), *sys.argv[3:]))
    for case in CASES:
        check(case)
    print(f"LINKED_PULL_ADDITION_RESULT cases={len(CASES)} failures=0")
