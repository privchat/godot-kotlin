#!/usr/bin/env python3
"""Exercise read-only discovery after actual linked Pull retirement."""

from contextlib import ExitStack
import fcntl
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import linked_pull_recovery as tool
from parity.linked_pull_history_gc import prune
from parity.linked_pull_multi import apply_cli, prepare
from parity.linked_pull_recovery import BRANCH, run_git, snapshot
from parity.linked_pull_retire import apply_crash, retirement
from parity.linked_pull_rollback import run_rollback

CASES = ("empty", "pending", "before-retirement", "lost-response", "both-slots", "pruned-wide", "busy",
         "forged-receipt", "archive-alias", "history-registry", "bounded")


def discover(linked, program):
    env = {key: value for key, value in os.environ.items()
           if key not in ("GODOT_KOTLIN_VCS_WRITABLE_ROOT", "GODOT_KOTLIN_VCS_SWITCH_WORKTREE_ROOT")}
    process = subprocess.run([sys.executable, str(program), str(linked), "--list-history"],
                             env=env, capture_output=True, text=True, timeout=25)
    # The baseline has no discovery option.
    if program != ROOT / "linked_pull_recovery.py":
        return process.returncode, process.stderr
    assert not process.stderr, process.stderr
    return process.returncode, json.loads(process.stdout)


def move_to_history(root, linked, slot, old, new, names, *, interrupt_at=None):
    status, expected = retirement(linked, slot, old, new)
    assert status == 0, expected
    archive = expected["archive_id"]
    if interrupt_at:
        worker = subprocess.run([sys.executable, str(ROOT / "parity/linked_pull_retire.py"), "--worker",
                                 str(root), interrupt_at, slot, archive], capture_output=True, timeout=25)
        assert worker.returncode == -signal.SIGKILL and not worker.stderr, worker.stderr
    else:
        assert retirement(linked, slot, old, new, archive)[0] == 0
    return {"archive_id": archive, "slot": slot, "schema": tool.WIDE_SCHEMA if len(names) == 5 else tool.SCHEMA,
            "old": old, "incoming": new, "branch": BRANCH, "files": list(names)}


def check(case, program):
    with tempfile.TemporaryDirectory(prefix="godot-linked-history-list-") as directory, ExitStack() as stack:
        root = Path(directory).resolve()
        count = 5 if case == "pruned-wide" else 1
        primary, linked, admin, old, new, names = prepare(root, case, count)
        history = admin / tool.HISTORY
        expected = []
        if case == "pending":
            apply_crash(root, admin, "worktree")
        elif case != "empty":
            if case == "both-slots":
                apply_crash(root, admin)
                assert run_rollback(linked, old, new)[0] == 0
                expected.append(move_to_history(root, linked, "rolled-back", old, new, names))
            assert apply_cli(linked, old, new, multi=False, wide=count == 5)[0] == 0
            attempt = {"lost-response": "kill-after-rename", "before-retirement": "kill-before-rename"}.get(case)
            registered = move_to_history(root, linked, "completed", old, new, names, interrupt_at=attempt)
            archive = history / registered["archive_id"]
            if case == "before-retirement":
                assert not archive.exists() and (admin / tool.SLOTS["completed"]).is_dir()
            else:
                expected.append(registered)
            if case == "pruned-wide":
                prune(primary, linked, admin, old, new, both=True)
            elif case == "busy":
                owner = stack.enter_context((admin / tool.OWNER).open("rb"))
                fcntl.flock(owner.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            elif case == "forged-receipt":
                (archive / tool.SETTLEMENT).write_text("{}\n")
            elif case == "archive-alias":
                moved = history / "moved"
                archive.rename(moved)
                archive.symlink_to(moved, target_is_directory=True)
            elif case == "history-registry":
                (history / "registry.json").write_text("{}\n")
            elif case == "bounded":
                for index in range(tool.MAX_DISCOVERY_ARCHIVES):
                    (history / f"completed-{index:064x}").mkdir(mode=0o700)

        protected = snapshot([*(linked / name for name in names), *(primary / name for name in names),
                              admin / "index", admin / "HEAD", primary / ".git/index",
                              admin / tool.OWNER, admin / "index.lock", history / "registry.json",
                              *(p for p in history.glob("*/settled.json") if p.parent.is_dir())])
        before_refs = run_git(primary, "show-ref")
        slots = snapshot([admin / entry for entry in tool.SLOTS.values()])
        before_listing = sorted(path.name for path in history.iterdir()) if history.exists() else []
        code, result = discover(linked, program)
        assert snapshot(protected) == protected and run_git(primary, "show-ref") == before_refs
        assert snapshot(slots) == slots
        assert (sorted(path.name for path in history.iterdir()) if history.exists() else []) == before_listing
        if program != ROOT / "linked_pull_recovery.py":
            assert code == 2 and "unrecognized arguments: --list-history" in result, result
        elif case == "busy":
            assert code == 2 and result == {"state": "busy"}, result
        elif case in ("forged-receipt", "archive-alias", "history-registry", "bounded"):
            assert code == 1 and result["state"] == "refused" and "archives" not in result, result
            if case == "bounded":
                assert "discovery limit" in result["reason"]
        else:
            assert code == 0 and result == {"state": "history", "archives": sorted(
                expected, key=lambda row: row["archive_id"])}, result
        print(f"LINKED_PULL_HISTORY_LIST case={case} exit={code} preserved=true")


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--baseline":
        check("lost-response", Path(sys.argv[2]))
    else:
        for case in CASES:
            check(case, ROOT / "linked_pull_recovery.py")
        print(f"LINKED_PULL_HISTORY_LIST_RESULT cases={len(CASES)} failures=0")
