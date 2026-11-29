#!/usr/bin/env python3
"""Verify recovery of deep additions and deletions in a linked checkout."""

import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import linked_pull_apply as writer
import linked_pull_recovery as recovery
from parity.linked_pull_history_gc import prune
from parity.linked_pull_modes import AUTHOR
from parity.linked_pull_recovery import BRANCH, TRACKER, grants, run_git, snapshot
from parity.linked_pull_retire import invoke
from parity.linked_pull_rollback import wait_ref_locks

LARGE_PAYLOAD = 4 * recovery.MAX_PAYLOAD
OPTIONS = ("--auto-file-set", "--allow-deep-replacements", "--allow-deep-file-changes",
           "--allow-additions", "--allow-deletions")
CASES = ("confirmed", "resume", "rollback", "finalize", "pruned", "unapproved", "local-addition",
         "late-addition", "delete-only", "add-only", "byte-budget")


def worker(linked, old, new, phase, expanded):
    os.environ.update(grants(linked))

    def checkpoint(event):
        if phase == event:
            os.kill(os.getpid(), signal.SIGKILL)

    writer.apply(linked, TRACKER, old, new, expanded=expanded, auto_file_set=not expanded,
                 allow_deep_file_changes=not expanded, allow_additions=True, allow_deletions=True,
                 checkpoint=checkpoint)
    raise AssertionError("interruption was not reached")


def check(case, *, expanded=False, large_payload=False, depth=8):
    parent = "/".join(f"level-{index}" for index in range(depth))
    added, deleted, replaced, keep = (f"{parent}/{name}.txt" for name in ("added", "deleted", "replaced", "keep"))
    options = ("--expanded-file-set", "--allow-additions", "--allow-deletions") if expanded else OPTIONS
    schema = recovery.EXPANDED_SCHEMA if expanded else recovery.DEEP_CHANGES_SCHEMA
    marker = "LINKED_PULL_EXPANDED_MIXED" if expanded else "LINKED_PULL_DEEP_CHANGES"
    if large_payload:
        marker = "LINKED_PULL_LARGE_PAYLOAD"
    elif depth > 8:
        marker = "LINKED_PULL_DEEP_EXPANDED"
    before_replacement = b"b" * LARGE_PAYLOAD if large_payload else f"old: {replaced}".encode()
    before_deletion = b"d" * LARGE_PAYLOAD if large_payload else f"old: {deleted}".encode()
    after_replacement = b"r" * (LARGE_PAYLOAD + (case == "oversize")) if large_payload else b"new replacement"
    after_addition = b"a" * LARGE_PAYLOAD if large_payload else b"new addition"
    with tempfile.TemporaryDirectory(prefix="godot-linked-deep-changes-") as work:
        root = Path(work).resolve()
        primary, linked = root / "primary", root / "linked"
        run_git(root, "init", "-qb", "main", str(primary))
        (primary / parent).mkdir(parents=True)
        (primary / deleted).write_bytes(before_deletion)
        (primary / replaced).write_bytes(before_replacement)
        (primary / keep).write_text(f"old: {keep}")
        oversized = [f"{parent}/extra-{i:02}.txt" for i in range(17)] if case == "byte-budget" else []
        for name in oversized:
            (primary / name).write_bytes(bytes(recovery.MAX_PAYLOAD))
        run_git(primary, "add", "-A")
        run_git(primary, *AUTHOR, "commit", "-qm", "original")
        old = run_git(primary, "rev-parse", "HEAD")
        run_git(primary, "worktree", "add", "-qb", BRANCH.removeprefix("refs/heads/"), str(linked), old)
        if case != "delete-only":
            (primary / added).write_bytes(after_addition)
        if case != "add-only":
            (primary / deleted).unlink()
        if case not in ("add-only", "delete-only"):
            (primary / replaced).write_bytes(after_replacement)
        for name in oversized:
            (primary / name).unlink()
        run_git(primary, "add", "-A")
        run_git(primary, *AUTHOR, "commit", "-qm", "incoming")
        new = run_git(primary, "rev-parse", "HEAD")
        run_git(primary, "update-ref", TRACKER, new)
        if case == "pruned":
            run_git(primary, "reset", "--hard", old)
        admin = Path(run_git(linked, "rev-parse", "--absolute-git-dir"))
        if case == "local-addition":
            (linked / added).write_text("untracked original")
        protected = snapshot((primary / ".git/index", linked / keep, admin / "HEAD"))
        checkout = (admin / "index", *(linked / name for name in (added, deleted, replaced, *oversized)))
        before = snapshot(checkout)
        parents = [(linked / path).stat().st_ino for path in recovery.required_parents([added])]
        refs = run_git(primary, "show-ref")
        commits = ("--expect-old", old, "--expect-incoming", new)
        args = ("--tracker", TRACKER, *commits)

        if case in ("resume", "rollback", "finalize", "late-addition"):
            phase = "ref" if case == "finalize" else "file-1"
            result = subprocess.run([sys.executable, __file__, "--worker", str(linked), old, new, phase, "expanded" if expanded else "deep"],
                                    capture_output=True, timeout=30)
            assert result.returncode == -signal.SIGKILL, result.stderr
            wait_ref_locks(primary, admin)
            if case == "late-addition":
                (linked / added).write_text("editor wrote to the installed inode")
                before = snapshot(checkout)
            if case == "resume":
                code, report = invoke("linked_pull_apply.py", linked, *args, "--resume")
            elif case == "finalize":
                code, report = invoke("linked_pull_finalize.py", linked, *commits)
            else:
                code, report = invoke("linked_pull_rollback.py", linked, *commits)
        elif case in ("oversize", "legacy-size"):
            selected = options if case == "oversize" else OPTIONS
            preview, message = invoke("linked_pull_apply.py", linked, *args, *selected, "--preview")
            assert preview == 1 and "exceeds the size limit" in message["reason"], message
            code, report = invoke("linked_pull_apply.py", linked, *args, *selected)
            assert "exceeds the size limit" in report["reason"], report
            assert not list(admin.glob("kotlin-pull-*"))
        elif case == "parent-replaced":
            code, plan = invoke("linked_pull_apply.py", linked, *args, *options, "--preview")
            assert code == 0 and plan["schema"] == schema, plan
            directory = linked / parent
            moved = directory.with_name("retained-parent")
            directory.rename(moved)
            shutil.copytree(moved, directory)
            originals = snapshot(moved.glob("*.txt"))
            before = snapshot(checkout)
            copied_keep = linked / keep
            protected[copied_keep] = snapshot((copied_keep,))[copied_keep]
            parents = [(linked / path).stat().st_ino for path in recovery.required_parents([added])]
            code, report = invoke("linked_pull_apply.py", linked, *args, *options,
                                  "--expect-plan", plan["plan_sha256"])
            assert "confirmed Pull preview no longer matches" in report["reason"], report
            assert snapshot(originals) == originals and not list(admin.glob("kotlin-pull-*"))
        elif case in ("unapproved", "local-addition", "byte-budget"):
            options = tuple(option for option in OPTIONS
                            if case != "unapproved" or option != "--allow-deep-file-changes")
            code, report = invoke("linked_pull_apply.py", linked, *args, *options)
        else:
            code, plan = invoke("linked_pull_apply.py", linked, *args, *options, "--preview")
            assert code == 0 and plan["schema"] == schema, plan
            assert snapshot(checkout) == before and run_git(primary, "show-ref") == refs
            code, report = invoke("linked_pull_apply.py", linked, *args, *options,
                                  "--expect-plan", plan["plan_sha256"])

        assert snapshot(protected) == protected, (case, report)
        assert [(linked / path).stat().st_ino for path in recovery.required_parents([added])] == parents
        if case in ("unapproved", "local-addition", "late-addition", "byte-budget", "oversize", "legacy-size", "parent-replaced"):
            assert code == 1 and snapshot(checkout) == before and run_git(primary, "show-ref") == refs, report
            assert (admin / "kotlin-pull-pending").exists() == (case == "late-addition")
            if case == "byte-budget":
                assert "exceeds its file byte budget" in report["reason"], report
        else:
            assert code == 0, (case, report)
            rolled_back = case == "rollback"
            assert run_git(linked, "rev-parse", BRANCH) == (old if rolled_back else new)
            slot = "rolled-back" if rolled_back else "completed"
            if rolled_back:
                assert snapshot(checkout) == before
            else:
                assert (linked / added).is_file() == (case != "delete-only")
                assert (linked / deleted).is_file() == (case == "add-only")
                if case != "delete-only":
                    assert (linked / added).read_bytes() == after_addition
                if case not in ("add-only", "delete-only"):
                    assert (linked / replaced).read_bytes() == after_replacement
                run_git(linked, "diff", "--quiet", "HEAD", "--")
            selection = ("--sealed-slot", slot)
            if case == "pruned":
                code, preview = invoke("linked_pull_retire.py", linked, *commits, "--slot", slot, "--preview")
                assert code == 0, preview
                archive_id = preview["archive_id"]
                code, report = invoke("linked_pull_retire.py", linked, *commits, "--slot", slot, "--archive-id", archive_id)
                assert code == 0, report
                prune(primary, linked, admin, old, new, both=True)
                selection = ("--archive", archive_id)
            code, report = invoke("linked_pull_recovery.py", linked, *selection)
            assert code == 0 and report["schema"] == schema, (case, report)
            if case == "pruned":
                out = root / "copy"
                out.mkdir(mode=0o700)
                assert report["object_proof"] == "archived", report
                code, copied = invoke("linked_pull_recovery.py", linked, *selection, "--file", deleted,
                                      "--copy-directory", str(out))
                assert code == 0 and Path(copied["copy"]).read_bytes() == before_deletion, copied
            if large_payload or depth > 8:
                from zipfile import ZipFile

                out = root / "bundle"
                out.mkdir(mode=0o700)
                code, bundle = invoke("linked_pull_recovery.py", linked, *selection, "--bundle",
                                      "--copy-directory", str(out))
                assert code == 0, bundle
                expected = ({added: after_addition, replaced: after_replacement} if rolled_back
                            else {deleted: before_deletion, replaced: before_replacement})
                with ZipFile(bundle["bundle"]) as archive:
                    assert archive.namelist() == sorted(expected)
                    assert all(archive.read(name) == data for name, data in expected.items())
        print(f"{marker}_CASE name={case} preserved=true ok=true")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--worker":
        worker(Path(sys.argv[2]), *sys.argv[3:6], expanded=sys.argv[6] == "expanded")
    else:
        large_payload = sys.argv[1:2] == ["--expanded-payload"]
        extra_depth = sys.argv[1:2] == ["--expanded-deep"]
        expanded = large_payload or extra_depth or sys.argv[1:2] == ["--expanded"]
        cases = sys.argv[(2 if expanded else 1):] or (
            ("confirmed", "resume", "rollback", "finalize", "pruned", "oversize", "legacy-size") if large_payload else
            ("confirmed", "resume", "rollback", "finalize", "pruned", "local-addition", "late-addition")
            if expanded else CASES)
        if extra_depth and not sys.argv[2:]:
            cases += ("parent-replaced",)
        for case in cases:
            check(case, expanded=expanded, large_payload=large_payload, depth=32 if extra_depth else 8)
        marker = "LINKED_PULL_EXPANDED_MIXED" if expanded else "LINKED_PULL_DEEP_CHANGES"
        if large_payload:
            marker = "LINKED_PULL_LARGE_PAYLOAD"
        elif extra_depth:
            marker = "LINKED_PULL_DEEP_EXPANDED"
        print(f"{marker}_RESULT cases={len(cases)} failures=0")
