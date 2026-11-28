#!/usr/bin/env python3
"""Check explicit executable-bit Pull, recovery, and preserved inode contents."""

import json
import os
from pathlib import Path
import signal
import stat
import subprocess
import sys
import tempfile
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import linked_pull_apply as writer
import linked_pull_recovery as recovery
from parity.linked_pull_history_gc import prune
from parity.linked_pull_recovery import BRANCH, TRACKER, grants, run_git, snapshot
from parity.linked_pull_retire import invoke
from parity.linked_pull_rollback import wait_ref_locks

FILES = {"execute.bin": (0o600, 0o700), "plain.bin": (0o755, 0o644)}
CASES = ("publish", "resume", "rollback", "pruned-archive", "requires-opt-in", "local-mode-edit", "nonregular")
AUTHOR = ("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid")


def fixture(root, case):
    primary, linked, source = (root / name for name in ("primary", "linked", "source"))
    run_git(root, "init", "-qb", "main", str(primary))
    for name, (old_mode, _) in FILES.items():
        path = primary / name
        path.write_bytes(name.encode() + b"\x00\r\n")
        path.chmod(old_mode)
    (primary / "unrelated.txt").write_bytes(b"baseline")
    run_git(primary, "add", ".")
    run_git(primary, *AUTHOR, "commit", "-qm", "original modes")
    old = run_git(primary, "rev-parse", "HEAD")
    run_git(primary, "worktree", "add", "-qb", BRANCH.removeprefix("refs/heads/"), str(linked), old)
    # Git stores executable identity only. A private checkout still permits its 0600 base.
    (linked / "execute.bin").chmod(0o600)
    (linked / "unrelated.txt").write_bytes(b"user edit")
    run_git(root, "clone", "--no-hardlinks", "-q", str(primary), str(source))
    for name, (_, new_mode) in FILES.items():
        (source / name).chmod(new_mode)
    (source / "plain.bin").write_bytes(b"changed bytes\x00")
    if case == "nonregular":
        (source / "plain.bin").unlink()
        (source / "plain.bin").symlink_to("execute.bin")
    run_git(source, "add", ".")
    run_git(source, *AUTHOR, "commit", "-qm", "incoming modes")
    new = run_git(source, "rev-parse", "HEAD")
    run_git(linked, "fetch", "-q", "--no-write-fetch-head", str(source), new)
    run_git(linked, "update-ref", TRACKER, new)
    return primary, linked, Path(run_git(linked, "rev-parse", "--absolute-git-dir")), old, new


def worker(root, old, new):
    linked = root / "linked"
    os.environ.update(grants(linked))

    def checkpoint(phase):
        if phase == "file-1":
            os.kill(os.getpid(), signal.SIGKILL)

    writer.apply(linked, TRACKER, old, new, multi=True, allow_mode_change=True, checkpoint=checkpoint)
    raise AssertionError("file exchange did not reach the fault checkpoint")


def check(case):
    with tempfile.TemporaryDirectory(prefix="godot-linked-modes-") as scratch:
        root = Path(scratch).resolve()
        primary, linked, admin, old, new = fixture(root, case)
        paths = [linked / name for name in FILES]
        if case == "local-mode-edit":
            paths[0].chmod(0o700)
        untouched = snapshot([primary / ".git/index", linked / "unrelated.txt", *(primary / name for name in FILES)])
        live = snapshot([admin / "index", admin / "HEAD", *paths])
        preimage = {name: (linked / name).read_bytes() for name in FILES}
        refs = run_git(primary, "show-ref")
        common = ("--tracker", TRACKER, "--expect-old", old, "--expect-incoming", new)
        oldnew = ("--expect-old", old, "--expect-incoming", new)
        allowed = case not in ("requires-opt-in", "local-mode-edit", "nonregular")
        slot = "rolled-back" if case == "rollback" else "completed"
        if case in ("resume", "rollback"):
            killed = subprocess.run([sys.executable, __file__, "--worker", str(root), old, new],
                                    capture_output=True, timeout=20)
            assert killed.returncode == -signal.SIGKILL and not killed.stderr, killed.stderr
            wait_ref_locks(primary, admin)
            if case == "resume":
                result, report = invoke("linked_pull_apply.py", linked, *common, "--resume")
            else:
                result, report = invoke("linked_pull_rollback.py", linked, *oldnew)
        else:
            permission = () if case == "requires-opt-in" else ("--allow-git-mode-change",)
            result, report = invoke("linked_pull_apply.py", linked, *common, "--multi-file", *permission)
        assert result == int(not allowed), (case, report)
        assert snapshot(untouched) == untouched, case
        if not allowed:
            assert report["state"] == "refused" and snapshot(live) == live, case
            assert run_git(primary, "show-ref") == refs, case
            assert not any((admin / path).exists() for path in recovery.SLOTS.values()), case
        else:
            side = 0 if slot == "rolled-back" else 1
            assert run_git(linked, "rev-parse", BRANCH) == (old if side == 0 else new), case
            assert run_git(linked, "diff-index", "--cached", "--quiet", old if side == 0 else new, "--") == "", case
            for name, modes in FILES.items():
                file = linked / name
                assert stat.S_IMODE(file.stat().st_mode) == modes[side], (case, name)
                expected = b"changed bytes\x00" if side == 1 and name == "plain.bin" else preimage[name]
                assert file.read_bytes() == expected, (case, name)
            selection = ("--sealed-slot", slot)
            if case == "pruned-archive":
                code, preview = invoke("linked_pull_retire.py", linked, *oldnew, "--slot", slot, "--preview")
                assert code == 0, preview
                archive_id = preview["archive_id"]
                code, retired = invoke("linked_pull_retire.py", linked, *oldnew, "--slot", slot, "--archive-id", archive_id)
                assert code == 0, retired
                prune(primary, linked, admin, old, new, both=True)
                selection = ("--archive", archive_id)
            output = root / "output"
            output.mkdir(mode=0o700)
            code, copied = invoke("linked_pull_recovery.py", linked, *selection, "--bundle", "--copy-directory", str(output))
            assert code == 0, copied
            if case == "pruned-archive":
                assert copied["object_proof"] == "archived", copied
            with ZipFile(copied["bundle"]) as archive:
                assert archive.namelist() == list(FILES) and archive.testzip() is None, case
                for name, modes in FILES.items():
                    assert stat.S_IMODE(archive.getinfo(name).external_attr >> 16) == modes[1 - side], (case, name)
                    if side == 1:
                        assert archive.read(name) == preimage[name], (case, name)
        print(f"LINKED_PULL_MODE case={case} exit={result} preserved=true")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--worker":
        worker(Path(sys.argv[2]), *sys.argv[3:])
    else:
        for case in CASES:
            check(case)
        print(f"LINKED_PULL_MODE_RESULT cases={len(CASES)} failures=0")
