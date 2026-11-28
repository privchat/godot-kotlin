#!/usr/bin/env python3
"""Verify bounded multi-file Pull, recovery and inode history with disposable Git/APFS."""

from contextlib import ExitStack
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import linked_pull_apply as writer
import linked_pull_recovery as tool
from linked_pull_rollback import rollback
from parity.linked_pull_finalize import finalize_cli
from parity.linked_pull_recovery import BRANCH, TRACKER, grants, run_git, snapshot
from parity.linked_pull_retire import invoke, retirement
from parity.linked_pull_rollback import run_rollback, wait_ref_locks

NAMES = tuple(f"asset-{letter}.bin" for letter in "abcdefghi")
OLD = {name: f"old {name}\x00\r\n".encode() for name in NAMES}
NEW = {name: f"new {name}\x00\r\n".encode() for name in NAMES}
LATE = b"independent editor bytes\x00\r\n"
USER = ("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid")
REFUSALS = ("default", "single-opt-in", "budget", "addition", "deletion", "nested", "renamed", "alias",
            "local-hardlink", "staged")


def prepare(root, case, count=3, *, object_format="sha1"):
    if case == "budget":
        count = 5
    if case == "single-opt-in":
        count = 1
    names = NAMES[:count]
    primary, linked, source = (root / name for name in ("primary", "linked", "source"))
    run_git(root, "init", f"--object-format={object_format}", "-qb", "main", str(primary))
    for name in names:
        (primary / name).write_bytes(OLD[name])
    (primary / "untouched.txt").write_bytes(b"untouched baseline\n")
    if case == "nested":
        (primary / "directory").mkdir()
        (primary / "directory" / "tracked.bin").write_bytes(b"old nested")
    run_git(primary, "add", ".")
    if case == "alias":
        blob = run_git(primary, "rev-parse", f":{names[0]}")
        run_git(primary, "-c", "core.ignorecase=false", "update-index", "--add", "--cacheinfo",
                f"100644,{blob},{names[0].upper()}")
    run_git(primary, *USER, "commit", "-qm", "original")
    old = run_git(primary, "rev-parse", "HEAD")
    run_git(primary, "worktree", "add", "-qb", BRANCH.removeprefix("refs/heads/"), str(linked), old)
    run_git(root, "clone", "--no-hardlinks", "-q", str(primary), str(source))
    for name in names:
        (source / name).write_bytes(NEW[name])
    if case == "addition":
        (source / "new.bin").write_bytes(b"new unverified path")
    if case == "deletion":
        (source / names[-1]).unlink()
    if case == "nested":
        (source / "directory" / "tracked.bin").write_bytes(b"new nested")
    if case == "renamed":
        (source / names[-1]).rename(source / "renamed.bin")
    run_git(source, "-c", "core.ignorecase=false", "add", "-A")
    run_git(source, *USER, "commit", "-qm", "incoming")
    new = run_git(source, "rev-parse", "HEAD")
    run_git(linked, "fetch", "-q", "--no-tags", "--no-write-fetch-head", "--no-auto-maintenance",
            "--refmap=", str(source), new)
    run_git(linked, "update-ref", TRACKER, new)
    admin = Path(run_git(linked, "rev-parse", "--absolute-git-dir"))
    if case == "local-hardlink":
        (linked / "hardlink").hardlink_to(linked / names[-1])
    if case == "staged":
        (linked / "untouched.txt").write_bytes(LATE)
        run_git(linked, "add", "untouched.txt")
    return primary, linked, admin, old, new, names


def apply_cli(linked, old, new, *, multi=True, wide=False):
    choices = ["--wide-file-set"] if wide else ["--multi-file"] if multi else []
    return invoke("linked_pull_apply.py", linked, "--tracker", TRACKER,
                  "--expect-old", old, "--expect-incoming", new, *choices)


def next_single_file(root, linked, name):
    source = root / "source"
    (source / name).write_bytes(b"later single-file update\x00")
    run_git(source, "add", name)
    run_git(source, *USER, "commit", "-qm", "later")
    new = run_git(source, "rev-parse", "HEAD")
    run_git(linked, "fetch", "-q", "--no-write-fetch-head", str(source), new)
    run_git(linked, "update-ref", TRACKER, new)
    return new


def inspect_cli(linked, *, slot=None, archive=None, selected=None, output=None):
    arguments = ["--archive", archive] if archive else ["--slot", slot or "pending"]
    if selected is not None:
        arguments += ["--file", selected]
    if output is not None:
        arguments += ["--copy-directory", str(output)]
    return invoke("linked_pull_recovery.py", linked, *arguments)


def worker(root, action, phase):
    linked = root / "linked"
    old, new = [run_git(linked, "rev-parse", ref) for ref in (BRANCH, TRACKER)]
    os.environ.update(grants(linked))

    def checkpoint(stage):
        if stage != phase:
            return
        if action != "late":
            os.kill(os.getpid(), signal.SIGKILL)
        index = int(phase.rsplit("-", 1)[1]) - 1
        target = linked / NAMES[index]
        tmp = linked / "late-replacement"
        tmp.write_bytes(LATE)
        tmp.replace(target)

    try:
        if action == "rollback":
            rollback(linked, old, new, checkpoint=checkpoint)
        else:
            writer.apply(linked, TRACKER, old, new, multi=action in ("apply", "late"), wide=action == "apply-wide",
                         checkpoint=checkpoint)
    except tool.Refused as error:
        if action != "late":
            raise
        print(json.dumps({"state": "refused", "reason": str(error)}))
        return 1
    raise AssertionError(f"worker did not reach {action} {phase}")


def interrupt(root, primary, admin, action, phase):
    process = subprocess.run([sys.executable, __file__, "--worker", str(root), action, phase],
                             capture_output=True, text=True, timeout=22)
    expected = 1 if action == "late" else -signal.SIGKILL
    assert process.returncode == expected and not process.stderr, (action, phase, process.stdout, process.stderr)
    wait_ref_locks(primary, admin)


def check(case, *, count=3):
    with tempfile.TemporaryDirectory(prefix="godot-linked-multi-") as directory, ExitStack() as stack:
        root = Path(directory).resolve()
        primary, linked, admin, old, new, names = prepare(root, case, count)
        files = [linked / name for name in names]
        pending, complete, reversed_path = (admin / tool.SLOTS[slot] for slot in ("pending", "completed", "rolled-back"))
        protected = [primary / name for name in names] + [
            primary / ".git/index", primary / ".git/config", primary / ".git/HEAD", linked / "untouched.txt",
            admin / "gitdir", admin / "HEAD"]
        baseline = snapshot(protected)
        initial_index = snapshot([admin / "index"])
        existing = snapshot(files)
        if case in REFUSALS:
            status, details = apply_cli(linked, old, new, multi=case != "default")
            assert status == 1 and details["state"] == "refused", (case, details)
            assert not pending.exists() and not complete.exists() and snapshot(files) == existing
            assert snapshot(initial_index) == initial_index and run_git(linked, "rev-parse", BRANCH) == old
        elif case.startswith("late-file-"):
            n = int(case.rsplit("-", 1)[1])
            interrupt(root, primary, admin, "late", f"before-file-{n}")
            foreign = pending / f"swap-file-{n-1}"
            assert foreign.read_bytes() == NEW[names[n-1]] and (linked / names[n-1]).read_bytes() == LATE
            assert run_git(linked, "rev-parse", BRANCH) == old and snapshot(initial_index) == initial_index
            assert inspect_cli(linked)[1]["state"] == "foreign"
            assert run_rollback(linked, old, new)[0] == 1 and foreign.read_bytes() == NEW[names[n-1]]
        elif case == "lost-index-lock":
            interrupt(root, primary, admin, "apply", "file-1")
            (admin / "index.lock").unlink()
            observed = files + [admin / "index", admin / "index.lock", pending / "lock-owner",
                                *(pending / f"swap-file-{i}" for i in range(len(names)))]
            before = snapshot(observed)
            output = root / "saved"
            output.mkdir(mode=0o700)
            status, state = inspect_cli(linked, output=output, selected=names[0])
            assert status == 0 and state["state"] == "foreign" and state["index_lock"] == "absent", state
            assert [row["file"] for row in state["files"].values()] == ["new", "old", "old"], state
            assert (output / "godot-kotlin-retained-file.bin").read_bytes() == OLD[names[0]]
            assert run_rollback(linked, old, new)[0] == 1
            assert snapshot(observed) == before and run_git(linked, "rev-parse", BRANCH) == old
        elif case.startswith(("apply-file-", "rollback-file-")) or case == "non-prefix":
            if case == "non-prefix":
                interrupt(root, primary, admin, "apply", "file-1")
                # Exercise a fully anchored but impossible [new, old, new] mask.
                files_ops = writer.MacFiles()
                fd = os.open(linked, tool.DIR_FLAGS)
                jf = os.open(pending, tool.DIR_FLAGS)
                try:
                    files_ops.rename(fd, names[2], jf, "swap-file-2", writer.RENAME_SWAP)
                finally:
                    os.close(jf)
                    os.close(fd)
                unchanged = snapshot(files + [pending / f"swap-file-{i}" for i in range(len(names))])
                assert inspect_cli(linked)[1]["state"] == "foreign" and run_rollback(linked, old, new)[0] == 1
                assert snapshot(unchanged) == unchanged
            else:
                n = int(case.rsplit("-", 1)[1])
                if case.startswith("apply"):
                    interrupt(root, primary, admin, "apply", f"file-{n}")
                    prefix = n
                else:
                    interrupt(root, primary, admin, "apply", "index")
                    interrupt(root, primary, admin, "rollback", f"rollback-file-{n}")
                    prefix = n - 1
                before_recover, state = inspect_cli(linked)
                assert before_recover == 0 and state["state"] == "pending", state
                assert [r["file"] for r in state["files"].values()] == ["new"] * prefix + ["old"] * (len(names) - prefix)
                assert run_rollback(linked, old, new)[0] == 0 and reversed_path.is_dir()
                assert snapshot(files) == existing and snapshot(initial_index) == initial_index
                assert run_git(linked, "rev-parse", BRANCH) == old
                if case == "rollback-file-2":
                    old_id = retirement(linked, "rolled-back", old, new)[1]["archive_id"]
                    assert retirement(linked, "rolled-back", old, new, old_id)[0] == 0
                    output = root / "returned"
                    output.mkdir(mode=0o700)
                    assert inspect_cli(linked, archive=old_id, selected=names[1], output=output)[0] == 0
                    assert (output / "godot-kotlin-retained-file.bin").read_bytes() == NEW[names[1]]
                    assert apply_cli(linked, old, new)[0] == 0
                    assert [path.read_bytes() for path in files] == [NEW[name] for name in names]
                    assert inspect_cli(linked, archive=old_id)[1]["state"] == "historical"
        else:
            late_descriptors = [stack.enter_context(path.open("r+b")) for path in files] if case == "late-descriptors" else []
            if case in ("finalize", "late-descriptors"):
                interrupt(root, primary, admin, "apply", "ref")
                for descriptor in late_descriptors:
                    descriptor.write(LATE)
                    descriptor.truncate()
                    descriptor.flush()
                    os.fsync(descriptor.fileno())
                assert inspect_cli(linked)[1]["state"] == "published"
                result, flags = finalize_cli(linked, old, new)
                assert result == 0 and flags["retained_original_bytes_changed"] == bool(late_descriptors), flags
            else:
                assert apply_cli(linked, old, new)[0] == 0
            assert [path.read_bytes() for path in files] == [NEW[name] for name in names]
            assert run_git(linked, "rev-parse", BRANCH) == new and run_git(linked, "diff-index", "--cached", "--quiet", new) == ""
            for i, path in enumerate(files):
                parked = complete / f"swap-file-{i}"
                assert snapshot([parked])[parked][0] == existing[path][0]
            old_id = retirement(linked, "completed", old, new)[1]["archive_id"]
            assert retirement(linked, "completed", old, new, old_id)[0] == 0
            if case == "success":
                following = next_single_file(root, linked, names[0])
                assert apply_cli(linked, new, following, multi=False)[0] == 0
                assert inspect_cli(linked, slot="completed")[1]["schema"] == tool.SCHEMA
                v1_id = retirement(linked, "completed", new, following)[1]["archive_id"]
                assert v1_id != old_id and retirement(linked, "completed", new, following, v1_id)[0] == 0
                assert inspect_cli(linked, archive=v1_id)[1]["schema"] == tool.SCHEMA
            outside = root / "outside"
            outside.mkdir(mode=0o700)
            assert inspect_cli(linked, archive=old_id, output=outside)[0] == 1 and not list(outside.iterdir())
            assert inspect_cli(linked, archive=old_id, selected="../asset-a.bin", output=outside)[0] == 1
            for i, name in enumerate(names):
                output = root / f"copy-{i}"
                output.mkdir(mode=0o700)
                read, data = inspect_cli(linked, archive=old_id, selected=name, output=output)
                expected = LATE if late_descriptors else OLD[name]
                assert read == 0 and data["sha256"] == hashlib.sha256(expected).hexdigest(), data
                assert data["files"][name]["retained_bytes_changed"] == bool(late_descriptors)
                assert (output / "godot-kotlin-retained-file.bin").read_bytes() == expected
        assert snapshot(protected) == baseline, case
        print(f"LINKED_PULL_MULTI case={case} paths={len(names)} preserved=true")


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "--worker":
        return worker(Path(sys.argv[2]), sys.argv[3], sys.argv[4])
    cases = ("success", "minimum", "finalize", "late-descriptors", "non-prefix", "lost-index-lock", *REFUSALS,
             *(f"{action}-file-{position}" for action in ("apply", "rollback", "late") for position in range(1, 5)))
    for case in cases:
        count = 2 if case == "minimum" else 4 if case == "success" or "-file-" in case else 3
        check(case, count=count)
    print(f"LINKED_PULL_MULTI_RESULT cases={len(cases)} failures=0")
    return 0


if __name__ == "__main__":
    sys.exit(main())
