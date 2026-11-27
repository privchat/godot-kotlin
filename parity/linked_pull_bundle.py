#!/usr/bin/env python3
"""Verify whole-archive copy-out on disposable Git/APFS worktrees."""

from contextlib import ExitStack
import hashlib
from pathlib import Path
import stat
import sys
import tempfile
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from linked_pull_recovery import HISTORY, MAX_PAYLOAD, SLOTS
from parity.linked_pull_history_gc import prune
from parity.linked_pull_multi import LATE, NEW, OLD, apply_cli, interrupt, prepare
from parity.linked_pull_recovery import run_git, snapshot
from parity.linked_pull_retire import invoke, retirement
from parity.linked_pull_rollback import run_rollback


CASES = ("legacy-multi", "wide-pruned", "rollback", "late-edit", "large-bundle",
         "existing-output", "output-symlink", "archive-symlink", "inside-checkout", "inside-other-repo", "single-refused",
         "sealed-completed", "sealed-wide", "sealed-rollback", "sealed-existing-output",
         "sealed-archive-symlink", "sealed-inside-other-repo", "sealed-single-refused")
BUNDLE = "godot-kotlin-retained-files.zip"


def check(case):
    with tempfile.TemporaryDirectory(prefix="godot-linked-bundle-") as directory, ExitStack() as stack:
        root = Path(directory).resolve()
        sealed = case.startswith("sealed-")
        kind = case.removeprefix("sealed-")
        count = 8 if kind in ("wide", "wide-pruned") else 1 if kind == "single-refused" else 3
        primary, linked, admin, old, new, names = prepare(root, case, count)
        original = stack.enter_context((linked / names[0]).open("r+b"))
        if case == "large-bundle":
            # Recognize a real parked-file save through an editor's original descriptor.
            contents = bytes(range(256)) * (MAX_PAYLOAD // 256)
        else:
            contents = LATE
        slot = "completed"
        if kind == "rollback":
            interrupt(root, primary, admin, "apply", "file-2")
            assert run_rollback(linked, old, new)[0] == 0
            slot = "rolled-back"
        else:
            assert apply_cli(linked, old, new, multi=count == 3, wide=count == 8)[0] == 0
        if sealed:
            archived = admin / SLOTS[slot]
            selection = ("--sealed-slot", slot)
            run_git(linked, "-c", "user.name=probe", "-c", "user.email=probe@example.invalid",
                    "commit", "--allow-empty", "-qm", "advance after settlement")
            (admin / "index.lock").write_bytes(b"independent Git operation")
        else:
            status, result = retirement(linked, slot, old, new)
            assert status == 0, result
            archive = result["archive_id"]
            assert retirement(linked, slot, old, new, archive)[0] == 0
            archived = admin / HISTORY / archive
            selection = ("--archive", archive)
        late_edit = kind in ("late-edit", "large-bundle") or (sealed and slot == "completed")
        if late_edit:
            original.write(contents)
            original.truncate()
            original.flush()
        if case == "wide-pruned":
            prune(primary, linked, admin, old, new, both=True)
        if kind == "archive-symlink":
            (archived / "swap-file-0").unlink()
            (archived / "swap-file-0").symlink_to(linked / names[0])

        output = (linked if kind == "inside-checkout" else root) / "bundle"
        output.mkdir(mode=0o700)
        copied = output / BUNDLE
        if kind == "inside-other-repo":
            run_git(output, "init", "-q")
        elif kind == "existing-output":
            copied.write_bytes(LATE)
        elif kind == "output-symlink":
            copied.symlink_to(linked / names[0])
        expected_entries = sorted(p.name for p in output.iterdir())
        refs_before = run_git(primary, "show-ref")
        protected = snapshot([*(linked / n for n in names), *(primary / n for n in names),
                              admin / "HEAD", admin / "index", admin / "index.lock", primary / ".git/index",
                              archived, archived / "manifest.json", archived / "swap-index"])
        code, evidence = invoke("linked_pull_recovery.py", linked, *selection, "--bundle",
                                "--copy-directory", str(output))
        if kind in ("existing-output", "output-symlink", "archive-symlink", "inside-checkout",
                    "inside-other-repo", "single-refused"):
            assert code == 1 and evidence["state"] == "refused", evidence
            assert sorted(p.name for p in output.iterdir()) == expected_entries
            if kind == "existing-output":
                assert copied.read_bytes() == LATE
            elif kind == "output-symlink":
                assert copied.is_symlink() and copied.readlink() == linked / names[0]
        else:
            assert code == 0 and Path(evidence["bundle"]) == copied, evidence
            assert evidence["state"] == ("sealed" if sealed else "historical"), evidence
            assert evidence["bundle_sha256"] == hashlib.sha256(copied.read_bytes()).hexdigest()
            assert stat.S_IMODE(copied.stat().st_mode) == 0o600 and copied.stat().st_nlink == 1
            assert sorted(p.name for p in output.iterdir()) == [BUNDLE]
            expected = {name: (NEW if slot == "rolled-back" else OLD)[name] for name in names}
            if late_edit:
                expected[names[0]] = contents
            with ZipFile(copied) as bundle:
                assert bundle.namelist() == list(names) and bundle.testzip() is None
                for name, data in expected.items():
                    assert bundle.read(name) == data
                    archived_mode = stat.S_IMODE((archived / f"swap-file-{names.index(name)}").stat().st_mode)
                    assert stat.S_IMODE(bundle.getinfo(name).external_attr >> 16) == archived_mode
                    observed = evidence["bundle_files"][name]
                    assert observed == {"sha256": hashlib.sha256(data).hexdigest(),
                                        "retained_bytes_changed": late_edit and name == names[0]}
            if case == "wide-pruned":
                assert evidence["object_proof"] == "archived"
        assert snapshot(protected) == protected and run_git(primary, "show-ref") == refs_before
        print(f"LINKED_PULL_BUNDLE case={case} exit={code} preserved=true")


if __name__ == "__main__":
    for case in CASES:
        check(case)
    print(f"LINKED_PULL_BUNDLE_RESULT cases={len(CASES)} failures=0")
