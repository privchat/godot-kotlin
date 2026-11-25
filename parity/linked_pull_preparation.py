#!/usr/bin/env python3
"""Retry linked Pull after real interruptions before the journal is published."""

import json
import os
from pathlib import Path
import selectors
import signal
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import linked_pull_apply as writer
import linked_pull_recovery as tool
from parity.linked_pull_multi import apply_cli, prepare
from parity.linked_pull_recovery import BRANCH, NEW, TRACKER, fixture, grants, run_git, snapshot

PHASES = ("initializing-empty", "initializing", "initializing-index", "initializing-ledger")


def staging(admin):
    return next(admin.glob(f"{writer.STAGING}*"))


def worker(root, mode, phase, multi):
    linked = root / "linked"
    admin = Path(run_git(linked, "rev-parse", "--absolute-git-dir"))
    old, new = [run_git(linked, "rev-parse", ref) for ref in (BRANCH, TRACKER)]
    os.environ.update(grants(linked))

    def checkpoint(current):
        if current != phase:
            return
        if mode == "kill":
            os.kill(os.getpid(), signal.SIGKILL)
        if mode == "hold":
            print("ready", flush=True)
            sys.stdin.read()
        if mode == "substitute":
            abandoned = staging(admin)
            retired = admin / "detached-preparation"
            abandoned.rename(retired)
            abandoned.symlink_to(root / "outside")

    original_run = subprocess.run

    def stop_real_git(command, **options):
        if "read-tree" not in command:
            return original_run(command, **options)
        # The production cwd pin and GIT_INDEX_FILE are inherited by the paused
        # launcher. After SIGCONT it execs the actual pinned Git command.
        assert options["env"]["GIT_INDEX_FILE"] == "swap-index" and len(options["pass_fds"]) == 1
        child = subprocess.Popen(
            ["/bin/sh", "-c", 'kill -STOP $$; exec "$@"', "git-fixture", *command],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            env=options["env"], preexec_fn=options["preexec_fn"], pass_fds=options["pass_fds"],
        )
        _, state = os.waitpid(child.pid, os.WUNTRACED)
        assert os.WIFSTOPPED(state)
        print(child.pid, flush=True)
        child.wait(timeout=15)
        raise AssertionError("writer was expected to die before Git returned")

    if mode == "late-git":
        subprocess.run = stop_real_git
    try:
        writer.apply(linked, TRACKER, old, new, multi=multi, checkpoint=checkpoint)
    except (OSError, tool.Refused) as error:
        if mode != "substitute":
            raise
        print(json.dumps({"state": "refused", "reason": str(error)}))
        return 1
    raise AssertionError(f"did not exercise {mode} {phase}")


def stop_in_phase(root, mode="kill", phase=None, multi=True):
    command = [sys.executable, __file__, "--worker", str(root), mode, phase or "initializing", "1" if multi else "0"]
    return subprocess.run(command, capture_output=True, text=True, timeout=20)


def start_held(root, mode):
    process = subprocess.Popen([sys.executable, __file__, "--worker", str(root), mode, "initializing", "1"],
                               stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    try:
        with selectors.DefaultSelector() as selectors_ready:
            selectors_ready.register(process.stdout, selectors.EVENT_READ)
            assert selectors_ready.select(10), "writer did not reach the requested preparation point"
            marker = process.stdout.readline().strip()
        assert marker, process.stderr.read() if process.poll() is not None else "missing worker marker"
        return process, marker
    except BaseException:
        process.kill()
        process.communicate(timeout=5)
        raise


def stop_held(process):
    process.kill()
    output, stderr = process.communicate(timeout=5)
    assert process.returncode == -signal.SIGKILL and not output and not stderr, (output, stderr)


def check(case, *, phase=None, multi=True):
    with tempfile.TemporaryDirectory(prefix="godot-linked-preparation-") as directory:
        root = Path(directory).resolve()
        if multi:
            primary, linked, admin, old, new, names = prepare(root, case, 4)
        else:
            primary, linked, admin, old, new = fixture(root)
            names = ("asset.bin",)
        protected = [primary / name for name in names] + [
            primary / ".git/index", primary / ".git/config", primary / ".git/HEAD", admin / "gitdir", admin / "HEAD"]
        before = snapshot(protected)
        allowed = case not in ("index-lock", "durable-intent")
        pending = admin / tool.SLOTS["pending"]
        if phase:
            killed = stop_in_phase(root, phase=phase, multi=multi)
            assert killed.returncode == -signal.SIGKILL and not killed.stderr
            if case == "index-lock":
                (admin / "index.lock").write_bytes(b"external index lock")
        if case == "foreign-names":
            outside = root / "foreign"
            outside.mkdir()
            (outside / "asset.bin").write_bytes(b"unrelated bytes")
            (admin / (writer.STAGING + "foreign-link")).symlink_to(outside)
            (admin / (writer.STAGING + "foreign-file")).write_bytes(b"unrelated private metadata")
            protected.append(outside / "asset.bin")
            before = snapshot(protected)
        if case == "live-owner":
            process, readiness = start_held(root, "hold")
            try:
                assert readiness == "ready"
                code, status = apply_cli(linked, old, new)
                assert code == 2 and status["state"] == "busy" and not pending.exists()
            finally:
                stop_held(process)
        if case == "substituted-stage":
            outside = root / "outside"
            outside.mkdir()
            replaced = stop_in_phase(root, mode="substitute", phase="initializing")
            assert replaced.returncode == 1 and not replaced.stderr, replaced.stderr
            assert not list(outside.iterdir()) and (admin / "detached-preparation/swap-index").is_file()
            assert run_git(linked, "diff-index", "--cached", "--quiet", new, "--",
                           index=admin / "detached-preparation/swap-index") == ""
            assert not pending.exists() and run_git(linked, "rev-parse", BRANCH) == old
        if case == "late-git":
            process, child_ready = start_held(root, "late-git")
            child = int(child_ready)
            stop_held(process)
            # Relocate the held cwd after its owning writer dies. The orphaned
            # Git can complete, but any write through its old pathname is unsafe.
            abandoned = staging(admin)
            parked = admin / "parked-preparation"
            outside = root / "outside"
            outside.mkdir()
            abandoned.rename(parked)
            abandoned.symlink_to(outside)
            try:
                code, status = apply_cli(linked, old, new)
                assert code == 0 and status["state"] == "published"
                current = snapshot([admin / "index", *[linked / name for name in names]])
                os.kill(child, signal.SIGCONT)
                limit = time.monotonic() + 4
                while not (parked / "swap-index").is_file():
                    assert time.monotonic() < limit, "the old Git child never finished"
                    time.sleep(0.02)
                assert not list(outside.iterdir()) and snapshot(current) == current
                assert run_git(linked, "diff-index", "--cached", "--quiet", new, "--", index=parked / "swap-index") == ""
                git_hash = run_git(linked, "rev-parse", BRANCH)
                assert git_hash == new
            finally:
                # If a failure left the shell paused, release it. The process can
                # only write into the fixture's parked directory.
                try:
                    os.kill(child, signal.SIGCONT)
                except ProcessLookupError:
                    pass
            assert snapshot(protected) == before
            print("LINKED_PULL_PREPARATION case=late-git retry_exit=0 orphan_git_wrote_only_to_its_old_inode=true preserved=true")
            return
        leftovers = list(admin.glob(f"{writer.STAGING}*"))
        preserved = snapshot(leftovers + [entry for stage in leftovers if stage.is_dir() and not stage.is_symlink()
                                          for entry in stage.iterdir()])
        if case == "durable-intent":
            preserved.update(snapshot([pending, *pending.iterdir()]))
        if case == "index-lock":
            preserved.update(snapshot([admin / "index.lock"]))
        code, status = apply_cli(linked, old, new, multi=multi)
        assert code == int(not allowed), (case, status)
        assert snapshot(protected) == before and snapshot(preserved) == preserved
        assert run_git(linked, "rev-parse", BRANCH) == (new if allowed else old)
        if allowed:
            assert (admin / tool.SLOTS["completed"]).is_dir() and not pending.exists()
            assert run_git(linked, "diff-index", "--cached", "--quiet", new) == ""
            if not multi:
                assert (linked / "asset.bin").read_bytes() == NEW
        elif case == "index-lock":
            assert (admin / "index.lock").read_bytes() == b"external index lock"
        print(f"LINKED_PULL_PREPARATION case={case} retry_exit={code} preserved=true")


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "--worker":
        return worker(Path(sys.argv[2]), sys.argv[3], sys.argv[4], sys.argv[5] == "1")
    for phase in PHASES:
        for multi in (False, True):
            check(f"{phase}-v{'2' if multi else '1'}", phase=phase, multi=multi)
    for case in ("foreign-names", "live-owner", "late-git", "substituted-stage"):
        check(case)
    check("index-lock", phase="initializing-index")
    check("durable-intent", phase="journal")
    print(f"LINKED_PULL_PREPARATION_RESULT cases={len(PHASES) * 2 + 6} failures=0")
    return 0


if __name__ == "__main__":
    sys.exit(main())
