#!/usr/bin/env python3
"""Real linked worktree and process death around checkout directory creation."""
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import linked_pull_apply as writer
import linked_pull_rollback as reverse
from parity.linked_pull_modes import AUTHOR
from parity.linked_pull_recovery import BRANCH, TRACKER, grants, run_git, snapshot
from parity.linked_pull_retire import invoke
from parity.linked_pull_rollback import wait_ref_locks


def stop_at(phase, linked, old, new):
    os.environ.update(grants(linked))
    mixed = phase.startswith("mixed:")
    phase = phase.removeprefix("mixed:")

    def stop(current):
        if current == phase:
            os.kill(os.getpid(), signal.SIGKILL)
        if ((current == "retain-created-directory" and phase.startswith("move:")) or
                (current == "ref" and phase.startswith("delete:"))):
            directory = linked / "levels"
            moved = linked / phase.split(":", 1)[1]
            directory.rename(linked / "intermediate")
            (linked / "intermediate").rename(moved)
            if not directory.exists():
                directory.mkdir()
                (directory / "mine").write_text("replacement")

    if phase.startswith("delete:"):
        writer.apply(linked, TRACKER, old, new, larger=True, allow_deletions=True, checkpoint=stop)
        return
    if phase in ("directory-retained", "rollback-unlocked") or phase.startswith("move:"):
        reverse.rollback(linked, old, new, checkpoint=stop)
    else:
        writer.apply(linked, TRACKER, old, new, larger=True, allow_additions=True, allow_deletions=mixed, checkpoint=stop)
    raise AssertionError("checkpoint not reached")


def kill(phase, linked, primary, admin, old, new):
    result = subprocess.run([sys.executable, __file__, "--kill", phase, str(linked), old, new],
                            capture_output=True, timeout=45)
    assert result.returncode == -signal.SIGKILL, result.stderr
    wait_ref_locks(primary, admin)


def check(case, *, mixed=False, multiple=False):
    with tempfile.TemporaryDirectory(prefix="godot-pull-new-dir-") as work:
        root = Path(work).resolve()
        primary, linked = root / "primary", root / "linked"
        run_git(root, "init", "-qb", "main", str(primary))
        (primary / "untouched").write_text("base")
        if mixed:
            (primary / "before.txt").write_text("before")
            (primary / "stable").mkdir()
            (primary / "stable/replaced.txt").write_text("original")
        run_git(primary, "add", "--all")
        run_git(primary, *AUTHOR, "commit", "-qm", "Original")
        old = run_git(primary, "rev-parse", "HEAD")
        run_git(primary, "worktree", "add", "-qb", BRANCH.removeprefix("refs/heads/"), str(linked), old)
        (primary / "levels").mkdir()
        for i in range(2):
            (primary / "levels" / f"{i}.txt").write_text(f"new:{i}")
        if multiple:
            (primary / "quests").mkdir()
            (primary / "quests/start.txt").write_text("quest")
        if mixed:
            (primary / "before.txt").unlink()
            (primary / "stable/replaced.txt").write_text("replacement")
            (primary / "stable/added.txt").write_text("added")
        run_git(primary, "add", "--all")
        run_git(primary, *AUTHOR, "commit", "-qm", "Add directory")
        new = run_git(primary, "rev-parse", "HEAD")
        run_git(primary, "update-ref", TRACKER, new)
        admin = Path(run_git(linked, "rev-parse", "--absolute-git-dir"))
        directory = linked / "levels"
        second_directory = linked / "quests"
        commits = ("--expect-old", old, "--expect-incoming", new)
        args = ("--tracker", TRACKER, *commits)
        options = ("--larger-file-set", "--allow-additions")
        if mixed:
            options += ("--allow-deletions",)
        protected = snapshot((admin / "HEAD", linked / "untouched", primary / ".git/index"))
        original_index = snapshot((admin / "index",))
        code, plan = invoke("linked_pull_apply.py", linked, *args, *options, "--preview")
        expected_directories = ["levels", "quests"] if multiple else ["levels"]
        assert code == 0 and not directory.exists() and not second_directory.exists(), plan
        assert plan.get("created_parents", [plan.get("created_parent")]) == expected_directories, plan
        if case in ("confirmed", "collision"):
            if case == "collision":
                directory.mkdir()
                (directory / "keep").write_text("mine")
            code, report = invoke("linked_pull_apply.py", linked, *args, *options, "--expect-plan", plan["plan_sha256"])
            if case == "collision":
                assert code != 0 and (directory / "keep").read_text() == "mine" and snapshot(original_index) == original_index, report
                assert run_git(linked, "rev-parse", BRANCH) == old and not (admin / "kotlin-pull-pending").exists()
                return
        else:
            phase, action = case.split("/")
            kill(("mixed:" if mixed else "") + phase, linked, primary, admin, old, new)
            if action == "resume":
                code, report = invoke("linked_pull_apply.py", linked, *args, "--resume")
            else:
                if action == "partial-blocked":
                    second_directory.mkdir()
                    sentinel = second_directory / "user-owned.txt"
                    sentinel.write_text("mine")
                    protected_partial = snapshot((sentinel, admin / "index"))
                    for command, spec in (("linked_pull_apply.py", (*args, "--resume")),
                                          ("linked_pull_rollback.py", commits)):
                        code, report = invoke(command, linked, *spec)
                        assert code != 0 and snapshot(protected_partial) == protected_partial, report
                        assert run_git(linked, "rev-parse", BRANCH) == old and not list(directory.iterdir())
                    second_directory.rename(linked / "preserved-foreign")
                if action in ("boundary-move", "boundary-case"):
                    alternate = "LeVeLs" if action == "boundary-case" else 'moved "Café"'
                    ino = directory.stat().st_ino
                    stopped = subprocess.run([sys.executable, __file__, "--kill", "move:" + alternate, str(linked), old, new],
                                             capture_output=True, timeout=45)
                    assert stopped.returncode != 0, stopped.stdout
                    moved = linked / alternate
                    assert alternate in os.listdir(linked) and moved.stat().st_ino == ino
                    if "levels" in os.listdir(linked):
                        assert (directory / "mine").read_text() == "replacement"
                        directory.rename(linked / "preserved-replacement")
                    moved.rename(linked / "intermediate")
                    (linked / "intermediate").rename(directory)
                if action == "replace":
                    parked = linked / "moved"
                    directory.rename(parked)
                    directory.mkdir()
                    (directory / "keep").write_text("preserve replacement")
                    occupied = snapshot((directory / "keep", parked / "0.txt", admin / "index"))
                    for command, spec in (("linked_pull_apply.py", (*args, "--resume")),
                                          ("linked_pull_rollback.py", commits)):
                        code, report = invoke(command, linked, *spec)
                        assert code != 0 and snapshot(occupied) == occupied and run_git(linked, "rev-parse", BRANCH) == old, report
                    directory.rename(linked / "user-replacement")
                    parked.rename(directory)
                if action == "foreign":
                    (directory / "keep").write_text("mine")
                    occupied = snapshot((directory / "keep", directory / "0.txt", admin / "index"))
                    code, report = invoke("linked_pull_rollback.py", linked, *commits)
                    assert code != 0 and snapshot(occupied) == occupied and run_git(linked, "rev-parse", BRANCH) == old, report
                    (directory / "keep").unlink()
                if action in ("rollback-interrupted", "rollback-unlocked"):
                    kill("directory-retained" if action == "rollback-interrupted" else "rollback-unlocked", linked, primary, admin, old, new)
                    code, report = invoke("linked_pull_apply.py", linked, *args, "--resume")
                    assert code != 0 and directory.is_dir() and not list(directory.iterdir()), report
                code, report = invoke("linked_pull_rollback.py", linked, *commits)
        assert code == 0 and snapshot(protected) == protected, report
        if case.endswith("resume") or case == "confirmed":
            assert run_git(linked, "rev-parse", BRANCH) == new and run_git(linked, "diff", "--name-only") == ""
            assert sorted(p.read_text() for p in directory.iterdir()) == ["new:0", "new:1"]
            if multiple:
                assert (second_directory / "start.txt").read_text() == "quest"
            if mixed:
                assert not (linked / "before.txt").exists()
                assert (linked / "stable/replaced.txt").read_text() == "replacement"
                assert (linked / "stable/added.txt").read_text() == "added"
        else:
            assert snapshot(original_index) == original_index and run_git(linked, "rev-parse", BRANCH) == old
            if mixed:
                assert (linked / "before.txt").read_text() == "before"
                assert (linked / "stable/replaced.txt").read_text() == "original"
                assert not (linked / "stable/added.txt").exists()
            receipt_key = "retained_directories" if multiple else "retained_directory"
            if case == "journal/rollback":
                assert not directory.exists() and not second_directory.exists() and receipt_key not in report, report
            else:
                assert directory.is_dir() and not list(directory.iterdir()), report
                if multiple:
                    partial = case.startswith("created-directory-1/")
                    assert report[receipt_key] == (["levels"] if partial else expected_directories), report
                    if partial:
                        assert not second_directory.exists()
                    else:
                        assert second_directory.is_dir() and not list(second_directory.iterdir())
                else:
                    assert report[receipt_key] == "levels", report
            code, status = invoke("linked_pull_recovery.py", linked, "--slot", "rolled-back")
            assert code == 0 and status["state"] == "rolled-back" and status.get(receipt_key) == report.get(receipt_key), status
            dest = root / "copy"
            dest.mkdir(mode=0o700)
            code, report = invoke("linked_pull_recovery.py", linked, "--sealed-slot", "rolled-back",
                                  "--file", "levels/0.txt", "--copy-directory", str(dest))
            assert code == 0 and Path(report["copy"]).read_text() == "new:0", report


def check_deleted_files(alternate):
    with tempfile.TemporaryDirectory(prefix="godot-linked-retain-parent-") as work:
        root = Path(work).resolve()
        primary, linked = root / "primary", root / "linked"
        run_git(root, "init", "-qb", "main", str(primary))
        (primary / "levels").mkdir()
        (primary / "levels/leaf.txt").write_text("original")
        run_git(primary, "add", "--all")
        run_git(primary, *AUTHOR, "commit", "-qm", "Original")
        old = run_git(primary, "rev-parse", "HEAD")
        run_git(primary, "worktree", "add", "-qb", BRANCH.removeprefix("refs/heads/"), str(linked), old)
        run_git(primary, "rm", "-r", "levels")
        run_git(primary, *AUTHOR, "commit", "-qm", "Delete last tracked file")
        new = run_git(primary, "rev-parse", "HEAD")
        run_git(primary, "update-ref", TRACKER, new)
        directory = linked / "levels"
        original_inode = directory.stat().st_ino
        if alternate is None:
            rc, report = invoke("linked_pull_apply.py", linked, "--tracker", TRACKER, "--expect-old", old,
                                "--expect-incoming", new, "--larger-file-set", "--allow-deletions")
            assert rc == 0 and directory.stat().st_ino == original_inode and not list(directory.iterdir()), report
        else:
            stopped = subprocess.run([sys.executable, __file__, "--kill", "delete:" + alternate, str(linked), old, new],
                                     capture_output=True, timeout=45)
            assert stopped.returncode != 0 and run_git(linked, "rev-parse", BRANCH) == new, stopped.stdout
            assert alternate in os.listdir(linked) and (linked / alternate).stat().st_ino == original_inode
            if "levels" in os.listdir(linked):
                assert (directory / "mine").read_text() == "replacement"
            code, report = invoke("linked_pull_finalize.py", linked, "--expect-old", old, "--expect-incoming", new,
                                  "--archive-published", "--release-journal-index-lock")
            assert code == 0 and report["archive_only"] and (linked / alternate).stat().st_ino == original_inode, report
            if "levels" in os.listdir(linked):
                assert (directory / "mine").read_text() == "replacement"
        print(f"LINKED_PULL_RETAINED_DIRECTORY delete_last_file=true moved={alternate!a} passed", flush=True)


def directory_identity_controls():
    # Model the last check in both rejected directory-removal approaches using
    # disposable empty directories. The production writer never issues either removal.
    for after, guarded in [('moved "Café"', False), ('moved "Café"', True),
                           ("LeVeLs", True), ("Cafe\u0301", True)]:
        before = "Café" if after.startswith("Cafe") else "levels"
        with tempfile.TemporaryDirectory(prefix="godot-directory-guard-") as work:
            root = Path(work).resolve()
            original, moved = root / before, root / after
            original.mkdir()
            info = original.stat()
            by_id = Path("/.vol") / str(info.st_dev) / str(info.st_ino)
            assert by_id.samefile(original)
            original.rename(root / "intermediate")
            (root / "intermediate").rename(moved)
            replaced = not original.exists()
            if replaced:
                original.mkdir()
                (original / "mine").write_text("replacement")
            if guarded:
                profile = '(version 1)(allow default)(deny file-write-unlink)(allow file-write-unlink (literal (param "EXPECTED")))'
                result = subprocess.run(["/usr/bin/sandbox-exec", "-D", "EXPECTED=" + str(original),
                                         "-p", profile, "/bin/rmdir", str(by_id)], capture_output=True)
                print(f"DIRECTORY_IDENTITY_CONTROL original={before!a} moved={after!a} guard=literal "
                      f"rc={result.returncode} original_survived={moved.exists()}", flush=True)
            else:
                os.rmdir(by_id)
                assert not moved.exists()
                print("DIRECTORY_IDENTITY_CONTROL guard=inode-only moved_original_survived=False", flush=True)
            if replaced:
                assert (original / "mine").read_text() == "replacement"


if __name__ == "__main__":
    if sys.argv[1:2] == ["--identity-only"]:
        directory_identity_controls()
    elif sys.argv[1:2] == ["--kill"]:
        stop_at(sys.argv[2], Path(sys.argv[3]), *sys.argv[4:])
    else:
        cases = ("confirmed", "collision", "journal/rollback", "journal/resume", "created-directory/rollback",
                 "created-directory/resume", "file-1/rollback", "file-1/resume", "file-1/foreign", "file-1/replace", "file-1/boundary-move",
                 "file-1/boundary-case", "index/rollback-interrupted", "index/rollback-unlocked")
        for case in cases:
            check(case)
            print(f"LINKED_PULL_CREATED_DIRECTORY case={case} passed", flush=True)
        print(f"LINKED_PULL_CREATED_DIRECTORY_RESULT cases={len(cases)} failures=0")
        mixed_cases = ("confirmed", "collision", "journal/rollback", "before-create-directory/resume",
                       "file-1/resume", "file-2/rollback", "index/rollback")
        for case in mixed_cases:
            check(case, mixed=True)
            print(f"LINKED_PULL_MIXED_DIRECTORY case={case} passed", flush=True)
        print(f"LINKED_PULL_MIXED_DIRECTORY_RESULT cases={len(mixed_cases)} failures=0")
        multiple_cases = ("confirmed", "journal/rollback", "created-directory-1/resume", "created-directory-1/rollback",
                          "created-directory-1/partial-blocked", "created-directory-1/rollback-unlocked",
                          "created-directory-2/rollback", "file-1/resume",
                          "file-3/rollback", "index/rollback-unlocked")
        for case in multiple_cases:
            check(case, mixed=True, multiple=True)
            print(f"LINKED_PULL_MULTI_DIRECTORY case={case} passed", flush=True)
        print(f"LINKED_PULL_MULTI_DIRECTORY_RESULT cases={len(multiple_cases)} failures=0")
        for alternate in (None, 'moved "Café"', "LeVeLs"):
            check_deleted_files(alternate)
        print("LINKED_PULL_RETAINED_DIRECTORY_RESULT cases=3 failures=0")
