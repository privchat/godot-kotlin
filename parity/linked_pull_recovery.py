#!/usr/bin/env python3
"""Use disposable real Git worktrees to exercise linked Pull recovery after actual SIGKILL."""

from contextlib import ExitStack
import ctypes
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
    "duplicate-manifest": "worktree", "symlink-slot": "worktree", "no-overwrite-copy": "completed",
    "foreign-ref": "completed", "no-pending": "initializing", "busy": "worktree",
    "wrong-manifest-leaf": "worktree", "repo-output-refused": "completed",
}


def run_git(root, *args, index=None):
    env = dict(tool.GIT_ENV, GIT_ALLOW_PROTOCOL="file")
    if index is not None:
        env["GIT_INDEX_FILE"] = str(index)
    result = subprocess.run(
        [tool.GIT, "--no-optional-locks", "-c", "core.hooksPath=/dev/null", "-C", str(root), *args],
        env=env, capture_output=True, check=True, timeout=5,
    )
    return result.stdout.decode().strip()


def durable(path):
    with path.open("rb") as source:
        os.fsync(source.fileno())
        fcntl.fcntl(source.fileno(), fcntl.F_FULLFSYNC)


def sync_directory(path):
    fd = os.open(path, tool.DIR_FLAGS)
    try:
        os.fsync(fd)
        fcntl.fcntl(fd, fcntl.F_FULLFSYNC)
    finally:
        os.close(fd)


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


def file_id(path):
    details = path.stat(follow_symlinks=False)
    payload = path.read_bytes()
    return [details.st_dev, details.st_ino, details.st_uid, details.st_mode, details.st_size, hashlib.sha256(payload).hexdigest()]


def directory_id(path):
    details = path.stat(follow_symlinks=False)
    return [details.st_dev, details.st_ino, details.st_uid, details.st_mode]


def exchange(path, parked):
    rename = ctypes.CDLL(None, use_errno=True).renameatx_np
    rename.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint]
    rename.restype = ctypes.c_int
    with ExitStack() as stack:
        first, second = (os.open(entry.parent, tool.DIR_FLAGS) for entry in (path, parked))
        stack.callback(os.close, first)
        stack.callback(os.close, second)
        assert rename(first, os.fsencode(path.name), second, os.fsencode(parked.name), 2) == 0, ctypes.get_errno()
        for handle in (first, second):
            os.fsync(handle)
            fcntl.fcntl(handle, fcntl.F_FULLFSYNC)


def crash_worker(root, phase):
    linked = root / "linked"
    admin = Path(run_git(linked, "rev-parse", "--absolute-git-dir"))
    old, new = [run_git(linked, "rev-parse", ref) for ref in (BRANCH, TRACKER)]
    owner_path = admin / "kotlin-pull-owner"
    owner_fd = os.open(owner_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    fcntl.flock(owner_fd, fcntl.LOCK_EX)
    os.fsync(owner_fd)
    sync_directory(admin)

    def pause(at):
        if phase == at:
            os.kill(os.getpid(), signal.SIGKILL)

    journal = Path(tempfile.mkdtemp(prefix="kotlin-pull-init-", dir=admin))
    (journal / "swap-file").write_bytes(NEW)
    (journal / "swap-file").chmod(stat.S_IMODE((linked / LEAF).stat().st_mode))
    pause("initializing")
    run_git(linked, "read-tree", new, index=journal / "swap-index")
    (journal / "lock-owner").write_bytes(b"controlled Git index lock\n")
    manifest = {
        "schema": tool.SCHEMA, "directories": [directory_id(path) for path in (linked, admin, journal)],
        "owner": directory_id(owner_path), "branch": BRANCH, "tracker": TRACKER,
        "old": old, "new": new, "leaf": LEAF, "lock": file_id(journal / "lock-owner"),
        "file": [file_id(linked / LEAF), file_id(journal / "swap-file")],
        "index": [file_id(admin / "index"), file_id(journal / "swap-index")],
    }
    (journal / "manifest.json").write_text(json.dumps(manifest) + "\n")
    for entry in journal.iterdir():
        durable(entry)
    sync_directory(journal)
    pending = admin / tool.SLOTS["pending"]
    journal.rename(pending)
    journal = pending
    sync_directory(admin)
    pause("journal")
    (admin / "index.lock").hardlink_to(journal / "lock-owner")
    sync_directory(admin)
    pause("index-lock")
    with subprocess.Popen([tool.GIT, "--no-optional-locks", "-c", "core.hooksPath=/dev/null", "-c", "core.fsync=all",
                          "-C", str(linked), "update-ref", "--stdin"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL, text=True, env=tool.GIT_ENV) as refs:
        refs.stdin.write(f"start\noption no-deref\nverify {TRACKER} {new}\n"
                         f"option no-deref\nupdate {BRANCH} {new} {old}\nprepare\n")
        refs.stdin.flush()
        assert refs.stdout.readline() == "start: ok\n"
        assert refs.stdout.readline() == "prepare: ok\n"
        pause("prepared")
        exchange(linked / LEAF, journal / "swap-file")
        pause("worktree")
        exchange(admin / "index", journal / "swap-index")
        pause("index")
        refs.stdin.write("commit\n")
        refs.stdin.flush()
        assert refs.stdout.readline() == "commit: ok\n"
        refs.stdin.close()
        assert refs.wait(timeout=4) == 0
    pause("ref")
    (admin / "index.lock").unlink()
    sync_directory(admin)
    pause("unlocked")
    journal.rename(admin / tool.SLOTS["completed"])
    sync_directory(admin)
    pause("completed")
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
                     journal, journal / "manifest.json", journal / "swap-file", journal / "swap-index"]
        before = snapshot(protected)
        before_refs = run_git(primary, "show-ref")
        wants_copy = case in ("worktree", "completed", "foreign-edit", "late-archived-edit", "no-overwrite-copy",
                              "repo-output-refused")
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
        elif case in {"foreign-edit", "same-bytes-foreign-inode", "foreign-index-lock", "symlink-slot"}:
            expected = "foreign"
        elif case in {"ref", "unlocked", "completed", "late-archived-edit"}:
            expected = "published"
        else:
            expected = "pending"
        assert report["state"] == expected, (case, report)
        assert snapshot(protected) == before and run_git(primary, "show-ref") == before_refs, case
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


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "--worker":
        crash_worker(Path(sys.argv[2]), sys.argv[3])
    else:
        for case, phase in CASE_PHASES.items():
            check(case, phase)
        print(f"LINKED_PULL_RECOVERY_RESULT cases={len(CASE_PHASES)} failures=0")


if __name__ == "__main__":
    main()
