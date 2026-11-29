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


def interrupt(linked, old, new, target="file-1"):
    def stop(phase):
        if phase == target:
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


def check_multiple(case):
    with tempfile.TemporaryDirectory(prefix="godot-linked-folded-batch-") as tmp:
        root = Path(tmp).resolve()
        primary, linked = root / "primary", root / "linked"
        run_git(root, "init", "-qb", "main", str(primary))
        run_git(primary, "config", "core.precomposeunicode", "false")
        renames = (("assets/shirt.txt", "assets/Shirt.txt"),
                   ("assets/Café.txt", "assets/Cafe\u0301.txt"),
                   ("maps/deep/tile.txt", "maps/deep/Tile.txt"))
        for index, (original, _) in enumerate(renames):
            target = primary / original
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(f"original:{index}")
        (primary / "00notes.txt").write_text("before")
        run_git(primary, "add", "--all")
        run_git(primary, *AUTHOR, "commit", "-qm", "Original")
        old = run_git(primary, "rev-parse", "HEAD")
        run_git(primary, "worktree", "add", "-qb", BRANCH.removeprefix("refs/heads/"), str(linked), old)
        original_inodes = {path: (linked / path).stat().st_ino for path, _ in renames}
        for index, (original, new_spelling) in enumerate(renames):
            temp = str(Path(original).with_name("intermediate"))
            run_git(primary, "mv", original, temp)
            run_git(primary, "mv", temp, new_spelling)
            (primary / new_spelling).write_text(f"incoming:{index}")
        (primary / "00notes.txt").write_text("after")
        (primary / "new-dir/deeper").mkdir(parents=True)
        (primary / "new-dir/deeper/entry.txt").write_text("born here")
        run_git(primary, "add", "--all")
        run_git(primary, *AUTHOR, "commit", "-qm", "Folded rename batch")
        new = run_git(primary, "rev-parse", "HEAD")
        run_git(primary, "update-ref", TRACKER, new)
        if case == "archive":
            run_git(primary, "reset", "--hard", old)
        admin = Path(run_git(linked, "rev-parse", "--absolute-git-dir"))
        args = ("--tracker", TRACKER, "--expect-old", old, "--expect-incoming", new)
        options = ("--larger-file-set", "--allow-deletions", "--allow-additions", "--allow-utf8-paths")
        code, plan = invoke("linked_pull_apply.py", linked, *args, *options, "--preview")
        assert code == 0 and plan["created_trees"] == ["new-dir"], plan
        changes = [change["path"] for change in plan["changes"]]
        assert changes[0] == "00notes.txt" and len(changes) == 8, plan
        for original, new_spelling in renames:
            position = changes.index(original)
            assert changes[position + 1] == new_spelling
        assert not (linked / "new-dir").exists()
        if case in ("confirmed", "archive"):
            code, report = invoke("linked_pull_apply.py", linked, *args, *options, "--expect-plan", plan["plan_sha256"])
        else:
            stopped = subprocess.run([sys.executable, __file__, "--interrupt", str(linked), old, new,
                                      "file-4" if case == "rollback" else "file-2"], capture_output=True, timeout=45)
            assert stopped.returncode == -signal.SIGKILL, stopped.stderr
            wait_ref_locks(primary, admin)
            if case == "foreign":
                foreign = linked / "assets/cAfÉ.txt"
                foreign.write_text("mine")
                stable = snapshot((foreign, admin / "index", linked / "00notes.txt"))
                for command, spec in (("linked_pull_apply.py", (*args, "--resume")),
                                      ("linked_pull_rollback.py", args[2:])):
                    code, report = invoke(command, linked, *spec)
                    assert code != 0 and snapshot(stable) == stable and run_git(linked, "rev-parse", BRANCH) == old, report
                return
            if case == "resume":
                code, report = invoke("linked_pull_apply.py", linked, *args, "--resume")
            else:
                code, report = invoke("linked_pull_rollback.py", linked, *args[2:])
        assert code == 0, report
        rolled_back = case == "rollback"
        assert run_git(linked, "rev-parse", BRANCH) == (old if rolled_back else new)
        assert run_git(linked, "diff", "--name-only") == ""
        for index, (original, new_spelling) in enumerate(renames):
            current, absent = (original, new_spelling) if rolled_back else (new_spelling, original)
            path = linked / current
            listing = os.listdir(path.parent)
            assert Path(current).name in listing and Path(absent).name not in listing
            assert path.read_text() == (f"original:{index}" if rolled_back else f"incoming:{index}")
            if rolled_back:
                assert path.stat().st_ino == original_inodes[original]
        assert (linked / "00notes.txt").read_text() == ("before" if rolled_back else "after")
        nested = linked / "new-dir/deeper"
        assert nested.is_dir() and (not list(nested.iterdir()) if rolled_back else (nested / "entry.txt").read_text() == "born here")
        if case == "archive":
            code, plan = invoke("linked_pull_retire.py", linked, *args[2:], "--slot", "completed", "--preview")
            assert code == 0, plan
            code, report = invoke("linked_pull_retire.py", linked, *args[2:], "--slot", "completed", "--archive-id", plan["archive_id"])
            assert code == 0, report
            prune(primary, linked, admin, old, new, both=True)
            for index, (original, _) in enumerate(renames):
                dest = root / f"copy-{index}"
                dest.mkdir(mode=0o700)
                code, report = invoke("linked_pull_recovery.py", linked, "--archive", plan["archive_id"],
                                      "--file", original, "--copy-directory", str(dest))
                assert code == 0 and report["object_proof"] == "archived", report
                assert Path(report["copy"]).read_text() == f"original:{index}", report


def directory_rename_boundary(before, after):
    with tempfile.TemporaryDirectory(prefix="godot-folded-directory-boundary-") as tmp:
        root = Path(tmp).resolve()
        live, journal = root / "live", root / "journal"
        live.mkdir()
        journal.mkdir()
        original = live / before
        original.mkdir()
        (original / "tracked.txt").write_text("original")
        identity = original.stat().st_ino
        source = os.open(live, os.O_RDONLY | os.O_DIRECTORY)
        owner = os.open(original, os.O_RDONLY | os.O_DIRECTORY)
        target = os.open(journal, os.O_RDONLY | os.O_DIRECTORY)
        try:
            assert os.fstat(owner).st_ino == identity
            moved = live / "relocated"
            original.rename(moved)
            original.mkdir()
            (original / "private.txt").write_text("foreign")
            replacement = original.stat().st_ino
            writer.MacFiles().rename(source, before, target, "parked", writer.RENAME_EXCL)
            parked = journal / "parked"
            assert parked.stat().st_ino == replacement and moved.stat().st_ino == identity
            assert (parked / "private.txt").read_text() == "foreign" and (moved / "tracked.txt").read_text() == "original"
            assert os.fstat(owner).st_ino == identity and not (live / after).exists()
            print(f"LINKED_PULL_DIRECTORY_RENAME_BOUNDARY before={before!a} after={after!a} wrong_inode_parked=true", flush=True)
        finally:
            os.close(target)
            os.close(owner)
            os.close(source)


def check_refused_directory_rename(before, after):
    with tempfile.TemporaryDirectory(prefix="godot-folded-directory-refusal-") as tmp:
        root = Path(tmp).resolve()
        primary, linked = root / "primary", root / "linked"
        run_git(root, "init", "-qb", "main", str(primary))
        run_git(primary, "config", "core.precomposeunicode", "false")
        old_path = primary / "assets" / before
        old_path.mkdir(parents=True)
        (old_path / "tracked.txt").write_text("original")
        run_git(primary, "add", "--all")
        run_git(primary, *AUTHOR, "commit", "-qm", "Original")
        old = run_git(primary, "rev-parse", "HEAD")
        run_git(primary, "worktree", "add", "-qb", BRANCH.removeprefix("refs/heads/"), str(linked), old)
        run_git(primary, "mv", f"assets/{before}", "assets/intermediate")
        run_git(primary, "mv", "assets/intermediate", f"assets/{after}")
        run_git(primary, *AUTHOR, "commit", "-qm", "Incoming case-folded tree")
        new = run_git(primary, "rev-parse", "HEAD")
        run_git(primary, "update-ref", TRACKER, new)
        admin = Path(run_git(linked, "rev-parse", "--absolute-git-dir"))
        live = linked / "assets" / before
        inode = live.stat().st_ino
        private_file = live / "private.txt"
        private_file.write_text("user-owned notes")
        protected = snapshot((private_file, live / "tracked.txt", admin / "index", admin / "HEAD"))
        args = ("--tracker", TRACKER, "--expect-old", old, "--expect-incoming", new,
                "--larger-file-set", "--allow-deletions", "--allow-additions", "--allow-utf8-paths")
        for options in (("--preview",), ()):
            code, report = invoke("linked_pull_apply.py", linked, *args, *options)
            assert code != 0 and report["state"] == "refused", report
            assert snapshot(protected) == protected and live.stat().st_ino == inode
            assert os.listdir(linked / "assets") == [before]
            assert run_git(linked, "rev-parse", BRANCH) == old and not (admin / "kotlin-pull-pending").exists()
        print(f"LINKED_PULL_DIRECTORY_RENAME_REFUSED before={before!a} after={after!a} branch_intact=true private_files_intact=true", flush=True)


if __name__ == "__main__":
    if sys.argv[1:2] == ["--interrupt"]:
        interrupt(Path(sys.argv[2]), *sys.argv[3:])
    elif sys.argv[1:] == ["--directory-boundary"]:
        for before, after in (("Levels", "levels"), ("Café", "Cafe\u0301")):
            directory_rename_boundary(before, after)
            check_refused_directory_rename(before, after)
    else:
        for before, after in [("shirt.txt", "Shirt.txt"), ("Café.txt", "Cafe\u0301.txt")]:
            for case in ("confirmed", "resume", "rollback", "foreign", "archive"):
                check(before, after, case)
                print(f"LINKED_PULL_FOLDED_RENAME before={before!a} after={after!a} case={case} passed", flush=True)
        print("LINKED_PULL_FOLDED_RENAME_RESULT cases=10 failures=0")
        for case in ("confirmed", "resume", "rollback", "foreign", "archive"):
            check_multiple(case)
            print(f"LINKED_PULL_FOLDED_BATCH case={case} passed", flush=True)
        print("LINKED_PULL_FOLDED_BATCH_RESULT cases=5 failures=0")
