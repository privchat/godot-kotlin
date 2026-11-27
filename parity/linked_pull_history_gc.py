#!/usr/bin/env python3
"""Verify durable Git history copy-out after real garbage collection in disposable repositories."""

from contextlib import ExitStack
import hashlib
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import linked_pull_recovery as tool
from linked_pull_retire import retire
from parity.linked_pull_multi import NEW, NAMES, apply_cli, inspect_cli, interrupt, prepare
from parity.linked_pull_recovery import BRANCH, TRACKER, grants, run_git, snapshot
from parity.linked_pull_retire import retirement
from parity.linked_pull_rollback import run_rollback

LATE = b"late editor saves after Git pruning\x00\r\n"
IDENTITY = ("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid")
CONTROL = ("tamper-commit", "tamper-tree", "tamper-blob", "missing-object", "wrong-mode", "alias-proof",
           "existing-output", "legacy", "large-commit")
CASES = ("sha1", "sha256-multi", "both-commits", "late-descriptor", "kill-before-proof", "kill-after-proof", *CONTROL)


def prune(primary, linked, admin, old, new, *, both):
    run_git(linked, "update-ref", "-d", TRACKER)
    if both:
        tree = run_git(linked, "rev-parse", f"{new}^{{tree}}")
        unrelated = run_git(linked, *IDENTITY, "commit-tree", tree, "-m", "new independent root")
        run_git(linked, "update-ref", BRANCH, unrelated, new)
        run_git(primary, "update-ref", "refs/heads/main", unrelated, old)
    run_git(primary, "reflog", "expire", "--expire=now", "--all")
    run_git(primary, "gc", "--prune=now")
    assert tool.git(linked, admin, "cat-file", "-t", new, status=128) == b""
    if both:
        assert tool.git(linked, admin, "cat-file", "-t", old, status=128) == b""


def worker(root, slot, archive, checkpoint_name):
    linked = root / "linked"
    admin = Path(run_git(linked, "rev-parse", "--absolute-git-dir"))
    manifest = json.loads((admin / tool.SLOTS[slot] / "manifest.json").read_bytes())
    os.environ.update(grants(linked))

    def checkpoint(name):
        if name == checkpoint_name:
            os.kill(os.getpid(), signal.SIGKILL)

    retire(linked, slot, manifest["old"], manifest["new"], archive, checkpoint=checkpoint)
    raise AssertionError("retirement fault checkpoint was not reached")


def check(case):
    with tempfile.TemporaryDirectory(prefix="godot-linked-history-gc-") as directory, ExitStack() as stack:
        root = Path(directory).resolve()
        multi = case == "sha256-multi"
        primary, linked, admin, old, new, names = prepare(root, case, 3 if multi else 1,
                                                         object_format="sha256" if multi else "sha1")
        assert len(old) == len(new) == (64 if multi else 40)
        if case == "large-commit":
            source = root / "source"
            message = root / "large-message"
            message.write_text("bounded proof budget control\n" + "m" * tool.MAX_PROOF_METADATA)
            run_git(source, *IDENTITY, "commit", "--amend", "-qF", str(message))
            new = run_git(source, "rev-parse", "HEAD")
            run_git(linked, "fetch", "-q", "--no-write-fetch-head", str(source), new)
            run_git(linked, "update-ref", TRACKER, new)
        if case == "both-commits":
            slot = "completed"
            assert apply_cli(linked, old, new, multi=False)[0] == 0
        else:
            slot = "rolled-back"
            if multi:
                interrupt(root, primary, admin, "apply", "index")
            else:
                stopped = subprocess.run([sys.executable, __file__, "--apply-worker", str(root)],
                                         capture_output=True, text=True, timeout=15)
                assert stopped.returncode == -signal.SIGKILL and not stopped.stderr, stopped.stderr
            if case == "late-descriptor":
                editor = stack.enter_context((linked / names[0]).open("r+b"))
            assert run_rollback(linked, old, new)[0] == 0
        preview, data = retirement(linked, slot, old, new)
        assert preview == 0, data
        archive = data["archive_id"]
        source = admin / tool.SLOTS[slot]
        retired = admin / tool.HISTORY / archive
        private = root / "output"
        private.mkdir(mode=0o700)
        if case.startswith("kill-"):
            # Older completed journals did not carry proof until retirement.
            shutil.rmtree(source / tool.OBJECT_PROOF)
            point = "object-proof" if case == "kill-after-proof" else "before-object-proof"
            stopped = subprocess.run([sys.executable, __file__, "--worker", str(root), slot, archive, point],
                                     capture_output=True, timeout=20)
            assert stopped.returncode == -signal.SIGKILL and not stopped.stderr, stopped.stderr
            assert source.is_dir() and not retired.exists()
            if case == "kill-after-proof":
                assert (source / tool.OBJECT_PROOF).is_dir()
                prune(primary, linked, admin, old, new, both=False)
            else:
                assert list(source.glob("object-proof-init-*"))
        code, data = retirement(linked, slot, old, new, archive)
        assert code == 0 and retired.is_dir(), data
        proof = retired / tool.OBJECT_PROOF
        if case != "kill-after-proof":
            live, info = inspect_cli(linked, archive=archive)
            assert live == 0 and "object_proof" not in info, info
        if case == "legacy":
            shutil.rmtree(proof)
        elif case != "large-commit":
            assert proof.is_dir()
        else:
            assert not proof.exists()
        if case != "kill-after-proof":
            prune(primary, linked, admin, old, new, both=case == "both-commits")
        if case == "late-descriptor":
            editor.seek(0)
            editor.write(LATE)
            editor.truncate()
            editor.flush()
            os.fsync(editor.fileno())
        if case.startswith("tamper-"):
            label = {"tamper-commit": "commit-1", "tamper-tree": "tree-1", "tamper-blob": "blob-1-0"}[case]
            original = (proof / label).read_bytes()
            (proof / label).write_bytes(bytes([original[0] ^ 1]) + original[1:])
        if case == "missing-object":
            (proof / "blob-1-0").unlink()
        if case == "wrong-mode":
            (proof / "blob-1-0").chmod(0o640)
        if case == "alias-proof":
            proof.rename(root / "foreign-proof")
            proof.symlink_to(root / "foreign-proof")
        output = private / "godot-kotlin-retained-file.bin"
        if case == "existing-output":
            output.write_bytes(b"existing user file")
        protected = [admin / "index", admin / "HEAD", primary / ".git/index", primary / ".git/config",
                     *[linked / name for name in names], *[primary / name for name in names]]
        before = snapshot(protected)
        refs = run_git(primary, "show-ref")
        selected = names[-1] if multi else None
        code, data = inspect_cli(linked, archive=archive, selected=selected, output=private)
        assert snapshot(protected) == before and run_git(primary, "show-ref") == refs
        if case in CONTROL:
            assert code == 1 and data["state"] == "refused", (case, data)
            if case == "existing-output":
                assert output.read_bytes() == b"existing user file"
            else:
                assert not output.exists()
        else:
            expected = (LATE if case == "late-descriptor" else
                        f"old {names[0]}\x00\r\n".encode() if slot == "completed" else NEW[names[-1]])
            assert code == 0 and data["object_proof"] == "archived", (case, data)
            assert data["sha256"] == hashlib.sha256(expected).hexdigest() and output.read_bytes() == expected
            assert data["retained_file_bytes_changed"] == (case == "late-descriptor")
            again, item = retirement(linked, slot, old, new, archive)
            assert again == 0 and item["already_retired"], item
        print(f"LINKED_PULL_HISTORY_GC case={case} copy_exit={code} git_pruned=true preserved=true")


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "--worker":
        worker(Path(sys.argv[2]), sys.argv[3], sys.argv[4], sys.argv[5])
        return 0
    if len(sys.argv) > 1 and sys.argv[1] == "--apply-worker":
        from parity.linked_pull_recovery import crash_worker
        crash_worker(Path(sys.argv[2]), "index")
        return 0
    for case in CASES:
        check(case)
    print(f"LINKED_PULL_HISTORY_GC_RESULT cases={len(CASES)} failures=0")
    return 0


if __name__ == "__main__":
    sys.exit(main())
