#!/usr/bin/env python3
"""Exercise exact punctuation and symbol filenames through the full Pull journal."""

import os
from pathlib import Path
import signal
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
from parity.linked_pull_unicode import EDIT, NEW, OLD, fixture

CASES = ("publish", "resume", "rollback", "pruned-archive", "utf8-grant-only", "backslash", "volume-qualifier", "checkout-attributes")
NAMES = ("unrelat*.txt", "场景 #1 [贴图] 🎮.data")


def worker(root, old, new):
    linked = root / "linked"
    os.environ.update(grants(linked))

    def checkpoint(phase):
        if phase == "file-1":
            os.kill(os.getpid(), signal.SIGKILL)

    writer.apply(linked, TRACKER, old, new, multi=True, allow_literal_names=True, checkpoint=checkpoint)
    raise AssertionError("file exchange did not reach the interruption point")


def check(case):
    with tempfile.TemporaryDirectory(prefix="godot-linked-literal-") as scratch:
        root = Path(scratch).resolve()
        first = {"backslash": r"unsafe\name.bin", "volume-qualifier": "unsafe:name.bin"}.get(case, NAMES[0])
        names = (first, NAMES[1])
        primary, linked, admin, old, new = fixture(root, names)
        paths = [linked / name for name in names]
        attribute_file = linked / ".gitattributes"
        if case == "checkout-attributes":
            attribute_file.write_text("* text\n")
        # The decoy matches the first path as a Git pathspec, but is not part of the diff.
        unrelated = snapshot([primary / ".git/index", linked / "unrelated.txt", attribute_file,
                              *(primary / name for name in names)])
        live = snapshot([admin / "index", admin / "HEAD", *paths])
        refs = run_git(primary, "show-ref")
        command = ("--tracker", TRACKER, "--expect-old", old, "--expect-incoming", new)
        commits = ("--expect-old", old, "--expect-incoming", new)
        allowed = case in ("publish", "resume", "rollback", "pruned-archive")
        slot = "rolled-back" if case == "rollback" else "completed"
        if case in ("resume", "rollback"):
            interrupted = subprocess.run([sys.executable, __file__, "--worker", str(root), old, new],
                                         capture_output=True, timeout=20)
            assert interrupted.returncode == -signal.SIGKILL and not interrupted.stderr, interrupted.stderr
            wait_ref_locks(primary, admin)
            if case == "resume":
                code, report = invoke("linked_pull_apply.py", linked, *command, "--resume")
            else:
                code, report = invoke("linked_pull_rollback.py", linked, *commits)
        else:
            opt_in = "--allow-utf8-paths" if case == "utf8-grant-only" else "--allow-literal-root-names"
            with paths[0].open("r+b") as editor:
                code, report = invoke("linked_pull_apply.py", linked, *command, "--multi-file", opt_in)
                if case == "pruned-archive":
                    assert code == 0, report
                    editor.write(EDIT)
                    editor.flush()
                    os.fsync(editor.fileno())
        assert code == int(not allowed), (case, report)
        assert snapshot(unrelated) == unrelated, case
        if not allowed:
            assert report["state"] == "refused" and snapshot(live) == live, case
            assert run_git(primary, "show-ref") == refs, case
            assert not any((admin / name).exists() for name in recovery.SLOTS.values()), case
        else:
            assert run_git(linked, "rev-parse", BRANCH) == (old if slot == "rolled-back" else new), case
            assert all(path.read_bytes() == (OLD if slot == "rolled-back" else NEW) for path in paths), case
            selection = ("--sealed-slot", slot)
            if case == "pruned-archive":
                status, preview = invoke("linked_pull_retire.py", linked, *commits, "--slot", slot, "--preview")
                assert status == 0, preview
                archive_id = preview["archive_id"]
                status, retired = invoke("linked_pull_retire.py", linked, *commits, "--slot", slot,
                                         "--archive-id", archive_id)
                assert status == 0, retired
                prune(primary, linked, admin, old, new, both=True)
                selection = ("--archive", archive_id)
            output = root / "output"
            output.mkdir(mode=0o700)
            status, copied = invoke("linked_pull_recovery.py", linked, *selection, "--bundle", "--copy-directory", str(output))
            assert status == 0, copied
            if case == "pruned-archive":
                assert copied["object_proof"] == "archived", copied
            with ZipFile(copied["bundle"]) as archive:
                assert archive.namelist() == list(names) and archive.testzip() is None, case
                for name in names:
                    expected = NEW if slot == "rolled-back" else OLD
                    if case == "pruned-archive" and name == names[0]:
                        expected = EDIT
                    assert archive.read(name) == expected, (case, name)
        print(f"LINKED_PULL_LITERAL_NAME case={case} exit={code} preserved=true")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--worker":
        worker(Path(sys.argv[2]), *sys.argv[3:])
    else:
        for case in CASES:
            check(case)
        print(f"LINKED_PULL_LITERAL_NAME_RESULT cases={len(CASES)} failures=0")
