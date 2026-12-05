#!/usr/bin/env python3
"""Use disposable real Git worktrees to exercise linked Pull recovery after actual SIGKILL."""

from contextlib import ExitStack
import fcntl
import hashlib
import json
import os
from pathlib import Path
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
# Make the tool module visible before this same-named parity entry.
sys.path.insert(0, str(ROOT))
import linked_pull_recovery as tool
import linked_pull_apply as writer

BRANCH = "refs/heads/linked-candidate"
TRACKER = "refs/remotes/fixture/linked-candidate"
LEAF = "asset.bin"
OLD = b"original data\x00\r\n"
NEW = b"changed data\x00\r\n"
EDIT = b"editor newer data\x00\r\n"
CASE_PHASES = {
    "journal": "journal", "index-lock": "index-lock", "prepared": "prepared", "worktree": "worktree",
    "index": "index", "ref": "ref", "unlocked": "unlocked", "completed": "completed",
    "foreign-edit": "worktree", "same-bytes-foreign-inode": "worktree", "copied-journal": "worktree",
    "foreign-owner": "worktree", "foreign-index-lock": "worktree", "late-archived-edit": "completed",
    "lost-index-lock": "worktree", "displaced-lock-owner": "worktree", "index-before-file": "index-lock",
    "case-renamed-after-swap": "worktree",
    "duplicate-manifest": "worktree", "symlink-slot": "worktree", "no-overwrite-copy": "completed",
    "foreign-ref": "completed", "no-pending": "initializing", "busy": "worktree",
    "wrong-manifest-leaf": "worktree", "repo-output-refused": "completed",
}


def run_git(root, *args, index=None, timeout=5):
    env = dict(tool.GIT_ENV, GIT_ALLOW_PROTOCOL="file")
    if index is not None:
        env["GIT_INDEX_FILE"] = str(index)
    result = subprocess.run(
        [tool.GIT, "--no-optional-locks", "-c", "core.hooksPath=/dev/null", "-C", str(root), *args],
        env=env, capture_output=True, check=True, timeout=timeout,
    )
    return result.stdout.decode().strip()


def fixture(root):
    primary = root / "primary"
    linked = root / "linked"
    source = root / "source"
    bare = root / "authorized.git"
    run_git(root, "init", "-qb", "main", str(primary))
    (primary / LEAF).write_bytes(OLD)
    (primary / "protected.txt").write_bytes(b"untouched\n")
    run_git(primary, "add", ".")
    identity = ("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid")
    run_git(primary, *identity, "commit", "-qm", "old")
    old = run_git(primary, "rev-parse", "HEAD")
    run_git(primary, "worktree", "add", "-qb", "linked-candidate", str(linked), old)
    run_git(root, "clone", "--no-hardlinks", "-q", str(primary), str(source))
    run_git(root, "init", "--bare", "-q", str(bare))
    (source / LEAF).write_bytes(NEW)
    run_git(source, "add", LEAF)
    run_git(source, *identity, "commit", "-qm", "incoming")
    new = run_git(source, "rev-parse", "HEAD")
    run_git(source, "push", "-q", str(bare), f"{new}:{BRANCH}")
    run_git(linked, "fetch", "-q", "--no-tags", "--no-write-fetch-head", "--no-auto-maintenance", "--refmap=", str(bare), new)
    run_git(linked, "update-ref", TRACKER, new)
    admin = Path(run_git(linked, "rev-parse", "--absolute-git-dir"))
    return primary, linked, admin, old, new


def directory_id(path):
    details = path.stat(follow_symlinks=False)
    return [details.st_dev, details.st_ino, details.st_uid, details.st_mode]


def grants(linked):
    return {"GODOT_KOTLIN_VCS_WRITABLE_ROOT": str(linked),
            "GODOT_KOTLIN_VCS_SWITCH_WORKTREE_ROOT": str(linked)}


def crash_worker(root, phase):
    linked = root / "linked"
    old, new = (run_git(linked, "rev-parse", ref) for ref in (BRANCH, TRACKER))
    os.environ.update(grants(linked))

    def kill_at_checkpoint(checkpoint):
        if phase == checkpoint:
            os.kill(os.getpid(), signal.SIGKILL)

    writer.apply(linked, TRACKER, old, new, checkpoint=kill_at_checkpoint)
    raise AssertionError(phase)


def snapshot(paths):
    def capture(path):
        try:
            inf = path.lstat()
        except FileNotFoundError:
            return None
        data = path.readlink() if stat.S_ISLNK(inf.st_mode) else path.read_bytes() if stat.S_ISREG(inf.st_mode) else None
        return directory_id(path), data
    return {path: capture(path) for path in paths}


def rename_case_only(linked):
    exact = linked / LEAF
    intermediate = linked / "case-change-intermediate"
    alias = linked / LEAF.upper()
    before = exact.stat()
    exact.rename(intermediate)
    intermediate.rename(alias)
    assert os.path.samestat(before, alias.stat()) and LEAF not in os.listdir(linked)
    assert exact.exists(), "the fixture requires case-insensitive APFS lookup"
    return alias


def cli(linked, *, slot="pending", destination=None):
    args = [sys.executable, str(ROOT / "linked_pull_recovery.py"), str(linked), "--slot", slot]
    if destination is not None:
        args += ["--copy-directory", str(destination)]
    result = subprocess.run(args, capture_output=True, text=True, timeout=20)
    assert not result.stderr, result.stderr
    return result.returncode, json.loads(result.stdout)


def check(case, phase):
    with tempfile.TemporaryDirectory(prefix="godot-linked-recovery-") as directory:
        root = Path(directory).resolve()
        primary, linked, admin, old, new = fixture(root)
        original_editor = (linked / LEAF).open("r+b") if case == "late-archived-edit" else None
        try:
            worker = subprocess.run([sys.executable, __file__, "--worker", str(root), phase], capture_output=True,
                                    start_new_session=True, timeout=12)
            assert worker.returncode == -signal.SIGKILL, worker.stderr
            if original_editor is not None:
                original_editor.seek(0)
                original_editor.write(EDIT)
                original_editor.truncate()
                original_editor.flush()
                os.fsync(original_editor.fileno())
        finally:
            if original_editor is not None:
                original_editor.close()
        deadline = time.monotonic() + 3
        for ref in (BRANCH, TRACKER):
            while (primary / ".git" / f"{ref}.lock").exists():
                assert time.monotonic() < deadline
                time.sleep(0.02)
        complete_slot = phase == "completed"
        slot = "completed" if complete_slot else "pending"
        journal = admin / tool.SLOTS[slot]
        if case == "case-renamed-after-swap":
            rename_case_only(linked)
        if case == "foreign-edit":
            (linked / LEAF).write_bytes(EDIT)
        if case == "same-bytes-foreign-inode":
            new_leaf = linked / "replacement"
            new_leaf.write_bytes((linked / LEAF).read_bytes())
            new_leaf.replace(linked / LEAF)
        if case == "copied-journal":
            displaced = journal.with_name("displaced")
            journal.rename(displaced)
            shutil.copytree(displaced, journal)
            journal.chmod(0o700)
        if case == "foreign-owner":
            owner = admin / "kotlin-pull-owner"
            owner.rename(admin / "displaced-owner")
            owner.touch(mode=0o600)
        if case == "foreign-index-lock":
            lock = admin / "index.lock"
            lock.unlink()
            lock.write_bytes(b"held by another writer")
        if case == "lost-index-lock":
            (admin / "index.lock").unlink()
        if case == "displaced-lock-owner":
            lock_owner = journal / "lock-owner"
            lock_owner.rename(journal / "displaced-lock-owner")
            lock_owner.write_bytes((admin / "index.lock").read_bytes())
            lock_owner.chmod(0o600)
        if case == "index-before-file":
            admin_fd = os.open(admin, tool.DIR_FLAGS)
            journal_fd = os.open(journal, tool.DIR_FLAGS)
            try:
                writer.MacFiles().rename(admin_fd, "index", journal_fd, "swap-index", writer.RENAME_SWAP)
            finally:
                os.close(journal_fd)
                os.close(admin_fd)
        if case == "duplicate-manifest":
            manifest = journal / "manifest.json"
            manifest.write_bytes(b'{"schema":"foreign",' + manifest.read_bytes()[1:])
        if case == "wrong-manifest-leaf":
            manifest = journal / "manifest.json"
            rows = json.loads(manifest.read_bytes())
            rows["leaf"] = "protected.txt"
            manifest.write_text(json.dumps(rows) + "\n")
        if case == "symlink-slot":
            parked = journal / "swap-file"
            parked.rename(journal / "parked-original")
            parked.symlink_to(primary / LEAF)
        if case == "foreign-ref":
            run_git(linked, "update-ref", TRACKER, old)
        private = root / "output"
        private.mkdir(mode=0o700)
        destination = private / "godot-kotlin-retained-file.bin"
        if case == "no-overwrite-copy":
            destination.write_bytes(b"user-owned destination")
        protected = [primary / LEAF, primary / "protected.txt", primary / ".git/index", primary / ".git/config",
                     linked / LEAF, linked / "protected.txt", admin / "index", admin / "index.lock",
                     journal, journal / "manifest.json", journal / "swap-file", journal / "swap-index",
                     journal / "lock-owner", journal / "displaced-lock-owner"]
        before = snapshot(protected)
        before_refs = run_git(primary, "show-ref")
        wants_copy = case in ("worktree", "completed", "foreign-edit", "late-archived-edit", "no-overwrite-copy",
                              "repo-output-refused", "lost-index-lock", "displaced-lock-owner", "case-renamed-after-swap")
        output = linked / "private-repo-output" if case == "repo-output-refused" else private
        output.mkdir(mode=0o700, exist_ok=True)
        with ExitStack() as stack:
            if case == "busy":
                owner = stack.enter_context((admin / "kotlin-pull-owner").open("rb"))
                fcntl.flock(owner.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            exit_code, report = cli(linked, slot=slot, destination=output if wants_copy else None)
        refusals = {"copied-journal", "foreign-owner", "duplicate-manifest", "foreign-ref", "no-overwrite-copy",
                    "wrong-manifest-leaf", "repo-output-refused"}
        assert exit_code == (2 if case == "busy" else int(case in refusals)), (case, report)
        if case == "busy":
            expected = "busy"
        elif case in refusals:
            expected = "refused"
        elif case == "no-pending":
            expected = "none"
        elif case in {"foreign-edit", "same-bytes-foreign-inode", "foreign-index-lock", "symlink-slot",
                      "lost-index-lock", "displaced-lock-owner", "index-before-file", "case-renamed-after-swap"}:
            expected = "foreign"
        elif case in {"ref", "unlocked", "completed", "late-archived-edit"}:
            expected = "published"
        else:
            expected = "pending"
        assert report["state"] == expected, (case, report)
        if case in ("lost-index-lock", "displaced-lock-owner", "index-before-file", "case-renamed-after-swap"):
            assert report["index_lock"] == {
                "lost-index-lock": "absent", "displaced-lock-owner": "foreign", "index-before-file": "owned",
                "case-renamed-after-swap": "owned",
            }[case], report
            original = [sys.executable, str(ROOT / "linked_pull_apply.py"), str(linked), "--tracker", TRACKER,
                        "--expect-old", old, "--expect-incoming", new, "--resume"]
            attempted = subprocess.run(original, env={**os.environ, **grants(linked)}, capture_output=True,
                                       text=True, timeout=20)
            assert attempted.returncode == 1 and json.loads(attempted.stdout)["state"] == "refused", attempted.stdout
        assert snapshot(protected) == before and run_git(primary, "show-ref") == before_refs, case
        if case == "case-renamed-after-swap":
            assert (linked / LEAF.upper()).read_bytes() == NEW and LEAF not in os.listdir(linked), case
        assert not list(private.glob(".godot-kotlin-copy-*")), case
        if case == "no-overwrite-copy":
            assert destination.read_bytes() == b"user-owned destination"
        elif wants_copy and case not in refusals:
            data = EDIT if case == "late-archived-edit" else OLD
            assert destination.read_bytes() == data, case
            assert report["sha256"] == hashlib.sha256(data).hexdigest()
            assert report["retained_bytes_changed"] == (case == "late-archived-edit"), case
        else:
            assert not destination.exists()
        print(f"LINKED_PULL_RECOVERY case={case} crash={worker.returncode} exit={exit_code} state={expected} preserved=true")



APPLY_CASES = ("success", "unrelated-dirty", "staged-index", "dirty-target", "missing-write", "missing-switch",
               "held-index", "held-tracker", "symlink-reflog", "user-hardlink", "user-xattr", "gitattributes",
               "late-target-inode", "late-target-bytes", "late-index-lock", "late-symbolic-tracker", "archive-capacity", "case-renamed", "late-case-rename")


def edit_worker(root, case):
    linked = root / "linked"
    primary = root / "primary"
    old, new = (run_git(linked, "rev-parse", ref) for ref in (BRANCH, TRACKER))
    os.environ.update(grants(linked))

    def edit_at_checkpoint(phase):
        if case == "late-target-inode" and phase == "before-worktree-swap":
            replacement = linked / "new-save"
            replacement.write_bytes(EDIT)
            replacement.replace(linked / LEAF)
        elif case == "late-target-bytes" and phase == "before-worktree-swap":
            (linked / LEAF).write_bytes(EDIT)
        elif case == "late-index-lock" and phase == "before-worktree-swap":
            admin = Path(run_git(linked, "rev-parse", "--absolute-git-dir"))
            index_lock = admin / "index.lock"
            index_lock.unlink()
            index_lock.write_bytes(b"other writer")
        elif case == "late-case-rename" and phase == "before-worktree-swap":
            rename_case_only(linked)
        elif case == "late-symbolic-tracker" and phase == "index":
            (primary / ".git" / TRACKER).write_text("ref: refs/heads/main\n")

    try:
        writer.apply(linked, TRACKER, old, new, checkpoint=edit_at_checkpoint)
    except tool.Refused as refusal:
        print(json.dumps({"state": "refused", "reason": str(refusal)}))
        return 1
    return 0


def apply_cli(linked, old, new, *, missing=None, controlled_edit=None):
    if controlled_edit:
        command = [sys.executable, __file__, "--worker-edit", str(linked.parent), controlled_edit]
    else:
        command = [sys.executable, str(ROOT / "linked_pull_apply.py"), str(linked), "--tracker", TRACKER,
                   "--expect-old", old, "--expect-incoming", new]
    env = dict(os.environ, **grants(linked))
    if missing:
        del env[missing]
    result = subprocess.run(command, capture_output=True, text=True, timeout=20, env=env)
    assert not result.stderr, result.stderr
    return result.returncode, json.loads(result.stdout)


def check_apply(case):
    with tempfile.TemporaryDirectory(prefix="godot-linked-public-apply-") as directory:
        root = Path(directory).resolve()
        primary, linked, admin, old, new = fixture(root)
        if case == "case-renamed":
            rename_case_only(linked)
        if case == "unrelated-dirty":
            (linked / "protected.txt").write_bytes(EDIT)
        if case == "staged-index":
            (linked / "protected.txt").write_bytes(EDIT)
            run_git(linked, "add", "protected.txt")
        if case == "dirty-target":
            (linked / LEAF).write_bytes(EDIT)
        if case == "held-index":
            (admin / "index.lock").write_bytes(b"separate index writer")
        if case == "held-tracker":
            (primary / ".git" / f"{TRACKER}.lock").write_bytes(b"separate tracker writer")
        if case == "symlink-reflog":
            original_log = primary / ".git/logs" / BRANCH
            external_log = root / "externally-owned-reflog"
            original_log.rename(external_log)
            original_log.symlink_to(external_log)
        if case == "user-hardlink":
            (linked / "outside-hardlink").hardlink_to(linked / LEAF)
        if case == "user-xattr":
            subprocess.run(["/usr/bin/xattr", "-w", "com.example.godot.recovery", "saved", str(linked / LEAF)], check=True)
        if case == "gitattributes":
            (linked / ".gitattributes").write_text("asset.bin text eol=crlf\n")
        protected = [primary / LEAF, primary / "protected.txt", primary / ".git/index", primary / ".git/config",
                     linked / "protected.txt", admin / "HEAD", admin / "gitdir", admin / "commondir"]
        if case == "symlink-reflog":
            protected.extend((original_log, external_log))
        before = snapshot(protected)
        before_active = snapshot([linked / LEAF, admin / "index", admin / "index.lock"])
        previous_refs = run_git(primary, "show-ref")
        pending = admin / tool.SLOTS["pending"]
        archived = admin / tool.SLOTS["completed"]
        missing = {"missing-write": "GODOT_KOTLIN_VCS_WRITABLE_ROOT",
                   "missing-switch": "GODOT_KOTLIN_VCS_SWITCH_WORKTREE_ROOT"}.get(case)
        late_edit = case if case.startswith("late-") else None
        result, report = apply_cli(linked, old, new, missing=missing, controlled_edit=late_edit)
        success = case in ("success", "unrelated-dirty", "archive-capacity")
        assert result == int(not success) and report["state"] == ("published" if success else "refused"), (case, report)
        assert snapshot(protected) == before, case
        if success:
            assert not pending.exists() and archived.is_dir() and not (admin / "index.lock").exists(), case
            assert run_git(linked, "rev-parse", BRANCH) == new and run_git(linked, "rev-parse", TRACKER) == new, case
            assert run_git(linked, "diff-index", "--cached", "--quiet", new, "--") == "", case
            assert (linked / LEAF).read_bytes() == NEW and (archived / "swap-file").read_bytes() == OLD, case
            assert snapshot([archived / "swap-file"])[archived / "swap-file"] == before_active[linked / LEAF], case
            assert cli(linked, slot="completed")[1]["state"] == "published", case
            if case == "archive-capacity":
                outside = root / "source"
                (outside / LEAF).write_bytes(b"next update\n")
                run_git(outside, "add", LEAF)
                run_git(outside, "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                        "commit", "-qm", "third")
                third = run_git(outside, "rev-parse", "HEAD")
                run_git(linked, "fetch", "-q", "--no-write-fetch-head", str(outside), third)
                run_git(linked, "update-ref", TRACKER, third)
                archive_before = snapshot([archived / "swap-file", archived / "swap-index", archived / "manifest.json",
                                           linked / LEAF, admin / "index"])
                refused, detail = apply_cli(linked, new, third)
                assert refused == 1 and "prior archive" in detail["reason"], detail
                assert snapshot(archive_before) == archive_before and run_git(linked, "rev-parse", BRANCH) == new
        elif late_edit:
            assert pending.is_dir() and not archived.exists() and run_git(linked, "rev-parse", BRANCH) == old, case
            if case == "late-index-lock":
                assert (admin / "index.lock").read_bytes() == b"other writer"
                assert not (admin / "index.lock").samefile(pending / "lock-owner")
                assert (linked / LEAF).read_bytes() == OLD and (pending / "swap-file").read_bytes() == NEW
                assert snapshot([admin / "index"])[admin / "index"] == before_active[admin / "index"]
                assert cli(linked)[1]["state"] == "foreign" and run_git(primary, "show-ref") == previous_refs
            else:
                assert (admin / "index.lock").samefile(pending / "lock-owner"), case
            if case in ("late-target-inode", "late-target-bytes"):
                assert (pending / "swap-file").read_bytes() == NEW and (linked / LEAF).read_bytes() == EDIT
                assert snapshot([admin / "index"])[admin / "index"] == before_active[admin / "index"]
                assert cli(linked)[1]["state"] == "foreign" and run_git(primary, "show-ref") == previous_refs
                if case == "late-target-bytes":
                    assert directory_id(linked / LEAF) == before_active[linked / LEAF][0]
            elif case == "late-case-rename":
                assert (pending / "swap-file").read_bytes() == NEW and (linked / LEAF.upper()).read_bytes() == OLD
                assert snapshot([admin / "index"])[admin / "index"] == before_active[admin / "index"]
                assert snapshot([linked / LEAF]) == {linked / LEAF: before_active[linked / LEAF]}
                assert LEAF not in os.listdir(linked) and cli(linked)[1]["state"] == "foreign"
                assert run_git(primary, "show-ref") == previous_refs
            elif case == "late-symbolic-tracker":
                assert run_git(linked, "symbolic-ref", "--no-recurse", TRACKER) == "refs/heads/main"
                assert (pending / "swap-file").read_bytes() == OLD and (linked / LEAF).read_bytes() == NEW
                assert snapshot([pending / "swap-index"])[pending / "swap-index"] == before_active[admin / "index"]
        else:
            assert not pending.exists() and not archived.exists(), case
            assert snapshot(before_active) == before_active and run_git(primary, "show-ref") == previous_refs, case
            if case == "case-renamed":
                assert LEAF not in os.listdir(linked) and (linked / LEAF.upper()).read_bytes() == OLD
        print(f"LINKED_PULL_APPLY case={case} exit={result} preserved=true")


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "--worker":
        crash_worker(Path(sys.argv[2]), sys.argv[3])
    elif len(sys.argv) > 1 and sys.argv[1] == "--worker-edit":
        sys.exit(edit_worker(Path(sys.argv[2]), sys.argv[3]))
    elif len(sys.argv) > 1 and sys.argv[1] == "--apply-only":
        for case in APPLY_CASES:
            check_apply(case)
        print(f"LINKED_PULL_APPLY_RESULT cases={len(APPLY_CASES)} failures=0")
    else:
        for case, phase in CASE_PHASES.items():
            check(case, phase)
        print(f"LINKED_PULL_RECOVERY_RESULT cases={len(CASE_PHASES)} failures=0")
        for case in APPLY_CASES:
            check_apply(case)
        print(f"LINKED_PULL_APPLY_RESULT cases={len(APPLY_CASES)} failures=0")


if __name__ == "__main__":
    main()
