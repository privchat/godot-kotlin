#!/usr/bin/env python3
"""Verify read-only linked Pull preview with real Git trees and checkout state."""

from contextlib import ExitStack
import fcntl
import os
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import linked_pull_recovery as recovery
from parity.linked_pull_additions import NESTED_ADD, ORIGINAL, ROOT_ADD, fixture as additions
from parity.linked_pull_modes import fixture as modes
from parity.linked_pull_recovery import BRANCH, EDIT, LEAF, NEW, TRACKER, fixture, grants, run_git, snapshot
from parity.linked_pull_retire import advance, apply_crash, invoke

SIMPLE = dict(path=LEAF, operation="replace", old_mode="100644", incoming_mode="100644")
CASES = ("plain", "mode", "mixed", "preview-then-apply", "affected-edit", "staged-edit", "unrelated-edit",
         "missing-old-path", "untracked-addition", "wrong-tip", "missing-grant", "concurrent-owner",
         "index-lock", "pending", "terminal", "disallowed-mode", "disallowed-additions")
POSITIVE = ("plain", "mode", "mixed", "preview-then-apply", "unrelated-edit")


def check(case):
    with tempfile.TemporaryDirectory(prefix="godot-linked-preview-") as work, ExitStack() as stack:
        root = Path(work).resolve()
        options = []
        if case in ("mixed", "untracked-addition", "disallowed-additions"):
            primary, linked, admin, old, new, _ = additions(root, "rename")
            options.extend(("--multi-file", "--allow-nested-paths", "--allow-deletions"))
            if case != "disallowed-additions":
                options.append("--allow-additions")
        elif case in ("mode", "disallowed-mode"):
            primary, linked, admin, old, new = modes(root, "publish")
            options.append("--multi-file")
            if case == "mode":
                options.append("--allow-git-mode-change")
        else:
            primary, linked, admin, old, new = fixture(root)
        if case in ("affected-edit", "staged-edit"):
            (linked / LEAF).write_bytes(EDIT)
            if case == "staged-edit":
                run_git(linked, "add", LEAF)
        elif case == "missing-old-path":
            (linked / LEAF).unlink()
        elif case == "unrelated-edit":
            (linked / "protected.txt").write_bytes(EDIT)
        elif case == "untracked-addition":
            (linked / ROOT_ADD).write_bytes(EDIT)
        elif case == "index-lock":
            (admin / "index.lock").write_bytes(b"other writer")
        elif case == "pending":
            apply_crash(root, admin, "journal")
        elif case == "terminal":
            apply_crash(root, admin, "completed")
        elif case == "concurrent-owner":
            owned = admin / recovery.OWNER
            owned.write_bytes(recovery.OWNER_RECORD)
            owned.chmod(0o600)
            fd = stack.enter_context(owned.open("rb"))
            fcntl.flock(fd.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        targets = (LEAF, "protected.txt", ORIGINAL, ROOT_ADD, NESTED_ADD, "execute.bin", "plain.bin", "drop.bin")
        protected_paths = [primary / name for name in targets] + [linked / name for name in targets]
        protected_paths.extend((admin / "index", admin / "HEAD", admin / "gitdir", admin / "index.lock",
                                primary / ".git/index", primary / ".git/logs" / TRACKER, admin / "logs/HEAD"))
        protected = snapshot(protected_paths)
        refs = run_git(primary, "show-ref")
        names = sorted(os.listdir(admin))
        base = new if case == "terminal" else old
        tip = "f" * len(old) if case == "wrong-tip" else new
        args = ("--tracker", TRACKER, "--expect-old", base, "--expect-incoming", tip, *options)
        if case == "terminal":
            # Move the tracker to a real next commit; the current completed slot must still block a second Pull.
            tip = advance(root, linked)
            refs = run_git(primary, "show-ref")
            protected = snapshot(protected_paths)
            args = ("--tracker", TRACKER, "--expect-old", new, "--expect-incoming", tip)
        if case == "missing-grant":
            env = dict(os.environ, **grants(linked))
            env.pop("GODOT_KOTLIN_VCS_SWITCH_WORKTREE_ROOT")
            command = [sys.executable, str(Path(__file__).resolve().parents[1] / "linked_pull_apply.py"),
                       str(linked), *args, "--preview"]
            child = subprocess.run(command, env=env, capture_output=True, text=True, timeout=20)
            assert not child.stderr and child.returncode == 1 and "exact write and worktree-switch grants" in child.stdout
            status, detail = child.returncode, {}
        else:
            status, detail = invoke("linked_pull_apply.py", linked, *args, "--preview")
        assert sorted(os.listdir(admin)) == names, case
        assert snapshot(protected_paths) == protected and run_git(primary, "show-ref") == refs, case
        expected = 0 if case in POSITIVE else 2 if case == "concurrent-owner" else 1
        assert status == expected, (case, detail)
        reasons = {
            "affected-edit": "local contents or permissions",
            "untracked-addition": "overwrite a local file",
            "wrong-tip": "recorded branch or tracker has changed",
            "index-lock": "archive, published journal or Git lock",
            "pending": "archive, published journal or Git lock",
            "terminal": "archive, published journal or Git lock",
            "disallowed-mode": "executable-bit changes require explicit authorization",
            "disallowed-additions": "additions require explicit authorization",
        }
        if case in reasons:
            assert reasons[case] in detail.get("reason", ""), (case, detail)
        if expected == 0:
            assert detail["state"] == "preview" and detail["old"] == old and detail["new"] == new, detail
            assert detail["tracker"] == TRACKER and detail["branch"] == BRANCH, detail
            changes = detail["changes"]
            if case == "mixed":
                assert detail["schema"] == recovery.ADDITION_SCHEMA and changes == [
                    dict(path=ROOT_ADD, operation="add", old_mode=None, incoming_mode="100644"),
                    dict(path=NESTED_ADD, operation="add", old_mode=None, incoming_mode="100755"),
                    dict(path=ORIGINAL, operation="delete", old_mode="100644", incoming_mode=None),
                ], detail
            elif case == "mode":
                executable = next(row for row in changes if row["path"] == "execute.bin")
                assert executable == dict(path="execute.bin", operation="replace", old_mode="100644",
                                          incoming_mode="100755"), detail
            else:
                assert detail["schema"] == recovery.SCHEMA and changes == [SIMPLE], detail
            if case == "preview-then-apply":
                status, applied = invoke("linked_pull_apply.py", linked, *args)
                assert status == 0 and applied["state"] == "published" and (linked / LEAF).read_bytes() == NEW, applied
        print(f"LINKED_PULL_PREVIEW case={case} exit={expected} preserved=true")


if __name__ == "__main__":
    for scenario in CASES:
        check(scenario)
    print(f"LINKED_PULL_PREVIEW_RESULT cases={len(CASES)} failures=0")
