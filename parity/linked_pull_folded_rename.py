#!/usr/bin/env python3
"""Exercise an isolated folded leaf rename, interruption, rollback and foreign spelling."""
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import linked_pull_apply as writer
from parity.linked_pull_history_gc import prune
from parity.linked_pull_modes import AUTHOR
from parity.linked_pull_recovery import BRANCH, TRACKER, grants, run_git, snapshot
from parity.linked_pull_retire import invoke
from parity.linked_pull_rollback import wait_ref_locks


def interrupt(linked, old, new):
    def stop(phase):
        if phase == "file-1":
            os.kill(os.getpid(), signal.SIGKILL)
    os.environ.update(grants(linked))
    writer.apply(linked, TRACKER, old, new, larger=True, allow_additions=True,
                 allow_deletions=True, allow_utf8_paths=True, checkpoint=stop)
    raise AssertionError("old spelling was never parked")


def check(before, after, case):
    with tempfile.TemporaryDirectory(prefix="godot-linked-folded-") as tmp:
        root = Path(tmp).resolve()
        primary, linked = root / "primary", root / "linked"
        run_git(root, "init", "-qb", "main", str(primary))
        run_git(primary, "config", "core.precomposeunicode", "false")
        subdir = primary / "assets"
        subdir.mkdir()
        (subdir / before).write_text("original")
        run_git(primary, "add", "--all")
        run_git(primary, *AUTHOR, "commit", "-qm", "Original")
        old = run_git(primary, "rev-parse", "HEAD")
        run_git(primary, "worktree", "add", "-qb", BRANCH.removeprefix("refs/heads/"), str(linked), old)
        run_git(primary, "mv", f"assets/{before}", "assets/intermediate")
        run_git(primary, "mv", "assets/intermediate", f"assets/{after}")
        (subdir / after).write_text("incoming")
        run_git(primary, "add", "--all")
        run_git(primary, *AUTHOR, "commit", "-qm", "Rename")
        new = run_git(primary, "rev-parse", "HEAD")
        run_git(primary, "update-ref", TRACKER, new)
        if case == "archive":
            run_git(primary, "reset", "--hard", old)
        admin = Path(run_git(linked, "rev-parse", "--absolute-git-dir"))
        args = ("--tracker", TRACKER, "--expect-old", old, "--expect-incoming", new)
        options = ("--larger-file-set", "--allow-deletions", "--allow-additions", "--allow-utf8-paths")
        directory = linked / "assets"
        original = (directory / before).stat().st_ino
        protected = snapshot((primary / ".git/index", admin / "HEAD"))
        code, plan = invoke("linked_pull_apply.py", linked, *args, *options, "--preview")
        assert code == 0 and os.listdir(directory) == [before], plan
        if case in ("confirmed", "archive"):
            code, report = invoke("linked_pull_apply.py", linked, *args, *options, "--expect-plan", plan["plan_sha256"])
        else:
            killed = subprocess.run([sys.executable, __file__, "--interrupt", str(linked), old, new],
                                    capture_output=True, timeout=40)
            assert killed.returncode == -signal.SIGKILL, killed.stderr
            wait_ref_locks(primary, admin)
            assert os.listdir(directory) == []
            if case == "foreign":
                rival = after.swapcase()
                assert rival not in (before, after)
                (directory / rival).write_text("preserve")
                stable = snapshot((directory / rival, admin / "index"))
                code, report = invoke("linked_pull_apply.py", linked, *args, "--resume")
                assert code != 0 and snapshot(stable) == stable and run_git(linked, "rev-parse", BRANCH) == old, report
                return
            if case == "resume":
                code, report = invoke("linked_pull_apply.py", linked, *args, "--resume")
            else:
                code, report = invoke("linked_pull_rollback.py", linked, "--expect-old", old, "--expect-incoming", new)
        assert code == 0, report
        rollback = case == "rollback"
        name = before if rollback else after
        assert os.listdir(directory) == [name] and (directory / name).read_text() == ("original" if rollback else "incoming")
        if rollback:
            assert (directory / name).stat().st_ino == original
        assert run_git(linked, "rev-parse", BRANCH) == (old if rollback else new) and snapshot(protected) == protected
        slot = "rolled-back" if rollback else "completed"
        dest = root / "copy"
        dest.mkdir(mode=0o700)
        selection = ("--sealed-slot", slot)
        if case == "archive":
            commits = ("--expect-old", old, "--expect-incoming", new)
            code, plan = invoke("linked_pull_retire.py", linked, *commits, "--slot", slot, "--preview")
            assert code == 0, plan
            code, report = invoke("linked_pull_retire.py", linked, *commits, "--slot", slot, "--archive-id", plan["archive_id"])
            assert code == 0, report
            prune(primary, linked, admin, old, new, both=True)
            selection = ("--archive", plan["archive_id"])
        code, report = invoke("linked_pull_recovery.py", linked, *selection, "--copy-directory", str(dest))
        if case == "archive":
            assert report.get("object_proof") == "archived", report
        assert code == 0 and Path(report["copy"]).read_text() == ("incoming" if rollback else "original"), report


if __name__ == "__main__":
    if sys.argv[1:2] == ["--interrupt"]:
        interrupt(Path(sys.argv[2]), *sys.argv[3:])
    else:
        for before, after in [("shirt.txt", "Shirt.txt"), ("Café.txt", "Cafe\u0301.txt")]:
            for case in ("confirmed", "resume", "rollback", "foreign", "archive"):
                check(before, after, case)
                print(f"LINKED_PULL_FOLDED_RENAME before={before!a} after={after!a} case={case} passed", flush=True)
        print("LINKED_PULL_FOLDED_RENAME_RESULT cases=10 failures=0")
