#!/usr/bin/env python3
"""Verify the explicit 9–32 file linked Pull workflow on disposable Git worktrees."""

from contextlib import ExitStack
import hashlib
import json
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
from parity.linked_pull_multi import LATE, USER
from parity.linked_pull_recovery import BRANCH, TRACKER, grants, run_git, snapshot
from parity.linked_pull_retire import invoke
from parity.linked_pull_rollback import wait_ref_locks

CASES = ("minimum", "maximum", "resume", "rollback", "finalize", "settled-after-gc", "above-limit", "below-limit",
         "prior-mode", "outside-shape")
SCHEMA = "godot-kotlin-linked-pull-4"


def contents(name, incoming):
    return f"{'new' if incoming else 'old'}:{name}\x00\r\n".encode()


def fixture(root, count, *, long=False, nested=False, depth=0, wide_parents=False, separate_parents=False):
    names = tuple(f"asset-{i:02d}{'-' + 'x' * (117 - max(2, len(str(i)))) if long else ''}.bin"
                  for i in range(count))
    if nested:
        names = (*names[:-1], "nested/asset.bin")
    if depth:
        # Shared and distinct parent chains exercise both directory identity and file count limits.
        parents = tuple(f"wide-manifest-directory-{j:02d}" if separate_parents
                        else f"directory-{j:02d}" if wide_parents else f"d{j}" for j in range(1, depth))
        names = tuple("/".join((f"assets-{i if separate_parents else i // 8}", *parents, name))
                      for i, name in enumerate(names))
    primary, linked, source = (root / name for name in ("primary", "linked", "source"))
    run_git(root, "init", "-qb", "main", str(primary))
    for name in names:
        target = primary / name
        if target.parent != primary:
            target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(contents(name, False))
    (primary / "unrelated.txt").write_bytes(b"unrelated original")
    run_git(primary, "add", ".")
    run_git(primary, *USER, "commit", "-qm", "original")
    old = run_git(primary, "rev-parse", "HEAD")
    run_git(primary, "worktree", "add", "-qb", BRANCH.removeprefix("refs/heads/"), str(linked), old)
    # Let Git package the fixture's file set before the Pull acceptance checks start.
    run_git(root, "clone", "--no-local", "-q", str(primary), str(source), timeout=30)
    for name in names:
        (source / name).write_bytes(contents(name, True))
    run_git(source, "add", ".")
    run_git(source, *USER, "commit", "-qm", "incoming")
    new = run_git(source, "rev-parse", "HEAD")
    run_git(linked, "fetch", "-q", "--no-write-fetch-head", str(source), new)
    run_git(linked, "update-ref", TRACKER, new)
    (linked / "unrelated.txt").write_bytes(b"unsaved user work")
    admin = Path(run_git(linked, "rev-parse", "--absolute-git-dir"))
    return primary, linked, admin, old, new, names


def worker(root, old, new, phase):
    linked = root / "linked"
    os.environ.update(grants(linked))

    def checkpoint(stage):
        if stage == phase:
            os.kill(os.getpid(), signal.SIGKILL)

    writer.apply(linked, TRACKER, old, new, extended=True, checkpoint=checkpoint)
    raise AssertionError("transaction did not reach the interruption point")


def apply_cli(linked, old, new, mode):
    return invoke("linked_pull_apply.py", linked, "--tracker", TRACKER, "--expect-old", old,
                  "--expect-incoming", new, mode, timeout=120)


def read_slot(linked, slot):
    return invoke("linked_pull_recovery.py", linked, "--slot", slot, timeout=90)


def check(case):
    count = {"minimum": 9, "maximum": 32, "resume": 18, "rollback": 18, "finalize": 9, "settled-after-gc": 9, "above-limit": 33,
             "below-limit": 8, "prior-mode": 9, "outside-shape": 9}[case]
    with tempfile.TemporaryDirectory(prefix="godot-linked-extended-") as folder, ExitStack() as stack:
        root = Path(folder).resolve()
        primary, linked, admin, old, new, names = fixture(root, count, long=case == "maximum",
                                                           nested=case == "outside-shape")
        unaffected = snapshot([primary / ".git/index", linked / "unrelated.txt",
                               *(primary / name for name in names)])
        if case in ("above-limit", "below-limit", "prior-mode", "outside-shape"):
            snapshots = snapshot([admin / "index", admin / "HEAD", *(linked / path for path in names)])
            refs = run_git(primary, "show-ref")
            mode = "--wide-file-set" if case == "prior-mode" else "--extended-file-set"
            code, report = apply_cli(linked, old, new, mode)
            assert code == 1 and report["state"] == "refused", report
            assert snapshot(snapshots) == snapshots and run_git(primary, "show-ref") == refs
            assert not any((admin / slot).exists() for slot in recovery.SLOTS.values())
            print(f"LINKED_PULL_EXTENDED case={case} files={count} exit={code} preserved=true")
            return

        editor = stack.enter_context((linked / names[0]).open("ab"))
        slot = "completed"
        saved_name = names[0]
        if case in ("resume", "rollback", "finalize", "settled-after-gc"):
            phase = {"finalize": "ref", "settled-after-gc": "settled"}.get(case, "file-9")
            stopped = subprocess.run(
                [sys.executable, __file__, "--worker", str(root), old, new, phase],
                capture_output=True, text=True, timeout=110,
            )
            assert stopped.returncode == -signal.SIGKILL and not stopped.stderr, stopped.stderr
            wait_ref_locks(primary, admin)
            code, pending = read_slot(linked, "pending")
            assert code == 0 and pending["schema"] == SCHEMA, pending
            assert pending["state"] == ("published" if case in ("finalize", "settled-after-gc") else "pending"), pending
            if case == "resume":
                code, report = apply_cli(linked, old, new, "--resume")
                assert report["resumed"] and report["files"] == list(names), report
            elif case == "rollback":
                slot = "rolled-back"
                editor.close()
                editor = stack.enter_context((linked / saved_name).open("ab"))
                code, report = invoke("linked_pull_rollback.py", linked, "--expect-old", old,
                                      "--expect-incoming", new, timeout=120)
            else:
                finalization = ["--expect-old", old, "--expect-incoming", new]
                if case == "settled-after-gc":
                    prune(primary, linked, admin, old, new, both=True)
                    current = snapshot([admin / "index", admin / "HEAD", *(linked / path for path in names)])
                    live_refs = run_git(primary, "show-ref")
                    finalization.append("--archive-settled")
                code, report = invoke("linked_pull_finalize.py", linked, *finalization, timeout=120)
                if case == "settled-after-gc":
                    assert report.get("archive_only"), report
                    assert snapshot(current) == current and run_git(primary, "show-ref") == live_refs
        else:
            code, report = apply_cli(linked, old, new, "--extended-file-set")
            assert report.get("files") == list(names), report

        assert code == 0, report
        if case != "settled-after-gc":
            assert run_git(linked, "rev-parse", BRANCH) == (old if slot == "rolled-back" else new)
            assert run_git(linked, "rev-parse", TRACKER) == new
        assert all((linked / name).read_bytes() == contents(name, slot == "completed") for name in names)
        assert not (admin / "index.lock").exists()
        terminal = admin / recovery.SLOTS[slot]
        manifest = json.loads((terminal / "manifest.json").read_bytes())
        assert manifest["schema"] == SCHEMA and len(manifest["paths"]) == count
        editor.write(LATE)
        editor.flush()
        assert os.path.samestat(os.fstat(editor.fileno()), (terminal / "swap-file-0").stat())

        output = root / "output"
        output.mkdir(mode=0o700)
        selection = ("--sealed-slot", slot)
        if case == "minimum":
            flags = ("--slot", slot, "--expect-old", old, "--expect-incoming", new)
            code, preview = invoke("linked_pull_retire.py", linked, *flags, "--preview", timeout=120)
            assert code == 0, preview
            code, retired = invoke("linked_pull_retire.py", linked, *flags, "--archive-id", preview["archive_id"],
                                   timeout=120)
            assert code == 0 and retired["state"] == "retired", retired
            assert not terminal.exists()
            prune(primary, linked, admin, old, new, both=True)
            selection = ("--archive", preview["archive_id"])
        saved = snapshot([admin / "HEAD", admin / "index", *(linked / name for name in names)])
        refs = run_git(primary, "show-ref")
        code, copied = invoke("linked_pull_recovery.py", linked, *selection, "--bundle", "--copy-directory",
                              str(output), timeout=120)
        assert code == 0, copied
        if case in ("minimum", "settled-after-gc"):
            assert copied["object_proof"] == "archived", copied
        archive = Path(copied["bundle"])
        assert copied["bundle_sha256"] == hashlib.sha256(archive.read_bytes()).hexdigest()
        with ZipFile(archive) as entries:
            assert entries.namelist() == list(names) and entries.testzip() is None
            for name in names:
                expected = contents(name, slot == "rolled-back") + (LATE if name == saved_name else b"")
                assert entries.read(name) == expected
        assert snapshot(saved) == saved and run_git(primary, "show-ref") == refs
        assert snapshot(unaffected) == unaffected
        print(f"LINKED_PULL_EXTENDED case={case} files={count} exit=0 slot={slot} preserved=true")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--worker":
        worker(Path(sys.argv[2]), *sys.argv[3:])
    else:
        for case in CASES:
            check(case)
        print(f"LINKED_PULL_EXTENDED_RESULT cases={len(CASES)} failures=0")
