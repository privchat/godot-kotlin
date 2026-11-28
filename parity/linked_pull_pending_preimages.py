#!/usr/bin/env python3
"""Recover matched parked originals from intentionally interrupted Git transactions."""

from contextlib import ExitStack
import fcntl
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import linked_pull_recovery as tool
from parity.linked_pull_finalize import finalize_cli
from parity.linked_pull_multi import LATE, OLD, USER, interrupt, prepare
from parity.linked_pull_recovery import EDIT, LEAF, OLD as SINGLE_OLD, TRACKER, cli, fixture, run_git, snapshot
from parity.linked_pull_retire import apply_crash

CASES = ("published-drift", "partial-swap", "wide-bundle", "before-swap", "missing-commit",
         "replaced-file", "tampered-manifest", "busy", "existing-output", "partial-bundle")
COPY_NAME = "godot-kotlin-retained-file.bin"
BUNDLE_NAME = "godot-kotlin-retained-files.zip"


def invoke(linked, *args):
    result = subprocess.run(
        [sys.executable, str(ROOT / "linked_pull_recovery.py"), str(linked), "--pending-preimages", *args],
        capture_output=True, text=True, timeout=25,
    )
    assert not result.stderr, result.stderr
    return result.returncode, json.loads(result.stdout)


def check(case):
    with tempfile.TemporaryDirectory(prefix="godot-pending-originals-") as directory, ExitStack() as stack:
        root = Path(directory).resolve()
        output = root / "output"
        output.mkdir(mode=0o700)
        if case in ("partial-swap", "partial-bundle", "wide-bundle"):
            wide = case == "wide-bundle"
            primary, linked, admin, old, new, names = prepare(root, case, 5 if wide else 3)
            selected = names[0]
            parked = "swap-file-0"
            contents = OLD[selected]
            descriptor = stack.enter_context((linked / selected).open("ab"))
            interrupt(root, primary, admin, "apply-wide" if wide else "apply", "unlocked" if wide else "file-1")
            suffix = LATE
        else:
            primary, linked, admin, old, new = fixture(root)
            selected = LEAF
            names = (selected,)
            parked = "swap-file"
            contents = SINGLE_OLD
            descriptor = stack.enter_context((linked / selected).open("ab"))
            apply_crash(root, admin, "journal" if case == "before-swap" else "unlocked")
            suffix = EDIT

        pending = admin / tool.SLOTS["pending"]
        owner = admin / tool.OWNER
        index_lock = admin / "index.lock"
        manifest_path = pending / "manifest.json"
        # The writer persists the settlement before releasing its index lock.
        has_settlement = case not in ("partial-swap", "partial-bundle", "before-swap")
        assert (pending / tool.SETTLEMENT).exists() == has_settlement
        if case != "before-swap":
            descriptor.write(suffix)
            descriptor.flush()
            assert os.path.samestat(os.fstat(descriptor.fileno()), (pending / parked).stat())
        if case in ("published-drift", "wide-bundle"):
            run_git(linked, *USER, "commit", "--allow-empty", "-qm", "later commit")
            run_git(linked, "update-ref", "-d", TRACKER)
            run_git(linked, "switch", "-qc", "later-branch")
            index_lock.write_bytes(b"independent Git process")
            assert cli(linked, destination=output)[0] == finalize_cli(linked, old, new)[0] == 1
            assert not list(output.iterdir())
        if case in ("missing-commit", "tampered-manifest"):
            manifest = json.loads(manifest_path.read_text())
            if case == "missing-commit":
                manifest["old"] = "1" * len(old)
            else:
                manifest["file"][0][5] = "0" * 64
            manifest_path.write_text(json.dumps(manifest))
        if case == "replaced-file":
            replacement = root / "replacement"
            replacement.write_bytes(contents + suffix)
            replacement.replace(pending / parked)
        if case == "busy":
            owner_handle = stack.enter_context(owner.open("rb"))
            fcntl.flock(owner_handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        if case == "existing-output":
            (output / COPY_NAME).write_bytes(b"keep user output")
        args = ("--bundle",) if case in ("wide-bundle", "partial-bundle") else ("--file", selected)
        protected = [admin / "HEAD", admin / "index", index_lock, owner, primary / ".git/index", pending, manifest_path,
                     *(linked / name for name in names), *(primary / name for name in names), *pending.iterdir()]
        preserved = snapshot(protected)
        refs = run_git(primary, "show-ref")
        status, result = invoke(linked, *args, "--copy-directory", str(output))
        if case in ("published-drift", "partial-swap", "wide-bundle"):
            assert status == 0 and result["state"] == "pending-preimages", result
            expected_count = 1 if case == "partial-swap" else len(names)
            assert len(result["files"]) == expected_count and result["path_count"] == len(names), result
            assert result["files"][selected]["retained_bytes_changed"], result
            if case == "wide-bundle":
                bundle = output / BUNDLE_NAME
                assert result["bundle_sha256"] == hashlib.sha256(bundle.read_bytes()).hexdigest()
                with ZipFile(bundle) as archive:
                    assert archive.testzip() is None and archive.namelist() == list(names)
                    for name in names:
                        assert archive.read(name) == (contents + suffix if name == selected else OLD[name])
            else:
                assert (output / COPY_NAME).read_bytes() == contents + suffix
                assert result["sha256"] == hashlib.sha256(contents + suffix).hexdigest()
                if case == "partial-swap":
                    assert invoke(linked, "--file", names[-1], "--copy-directory", str(output))[0] == 1
        elif case == "busy":
            assert status == 2 and result["state"] == "busy" and not list(output.iterdir()), result
        else:
            assert status == 1 and result["state"] == "refused", result
            if case == "existing-output":
                assert (output / COPY_NAME).read_bytes() == b"keep user output"
            else:
                assert not list(output.iterdir()), case
        assert snapshot(protected) == preserved and run_git(primary, "show-ref") == refs, case
        print(f"LINKED_PULL_PENDING_PREIMAGES case={case} exit={status} state={result['state']} preserved=true")


if __name__ == "__main__":
    for case in CASES:
        check(case)
    print(f"LINKED_PULL_PENDING_PREIMAGES_RESULT cases={len(CASES)} failures=0")
