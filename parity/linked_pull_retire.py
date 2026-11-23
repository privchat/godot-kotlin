#!/usr/bin/env python3
"""Exercise production linked Pull retention and interruption with real Git/APFS."""

from contextlib import ExitStack
import fcntl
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
from parity.linked_pull_recovery import (
    BRANCH, EDIT, LEAF, NEW, OLD, TRACKER, apply_cli, fixture, grants, run_git, snapshot,
)
from parity.linked_pull_rollback import run_rollback, wait_ref_locks

KILL = {"kill-created": "history-created", "kill-prepared": "history-prepared", "kill-history": "history-published",
        "kill-before-rename": "before-retire", "kill-after-rename": "retired"}
REFUSED = {"wrong-id", "wrong-commits", "busy", "pending", "history-alias", "legacy-drift",
           "late-collision", "late-pointer", "mislabeled-terminal"}
HISTORY_REFUSED = {"copied-history", "replaced-inode", "wrong-history-id", "output-exists", "wrong-owner"}
CASES = ("second-apply", "branch-changed", "worktree-moved", "late-completed-fd", "late-rollback-fd", "same-pair",
         "legacy") + tuple(KILL) + tuple(sorted(REFUSED | HISTORY_REFUSED))


def invoke(module, linked, *arguments, timeout=25):
    process = subprocess.run([sys.executable, str(ROOT / module), str(linked), *arguments],
                             env=dict(os.environ, **grants(linked)), capture_output=True, text=True, timeout=timeout)
    assert not process.stderr, process.stderr
    return process.returncode, json.loads(process.stdout)


def retirement(linked, slot, old, new, archive=None):
    selection = ["--archive-id", archive] if archive is not None else ["--preview"]
    return invoke("linked_pull_retire.py", linked, "--slot", slot, "--expect-old", old, "--expect-incoming", new, *selection)


def history(linked, archive, destination):
    return invoke("linked_pull_recovery.py", linked, "--archive", archive, "--copy-directory", str(destination))


def apply_crash(root, admin, case="index"):
    process = subprocess.run([sys.executable, str(ROOT / "parity/linked_pull_recovery.py"),
                              "--worker", str(root), case], capture_output=True, timeout=18)
    assert process.returncode == -signal.SIGKILL, process.stderr
    wait_ref_locks(root / "primary", admin)


def interrupted_retire(root, case, slot, archive):
    linked = root / "linked"
    admin = Path(run_git(linked, "rev-parse", "--absolute-git-dir"))
    manifest = json.loads((admin / tool.SLOTS[slot] / "manifest.json").read_bytes())
    os.environ.update(grants(linked))

    def checkpoint(phase):
        if KILL.get(case) == phase:
            os.kill(os.getpid(), signal.SIGKILL)
        if case == "late-collision" and phase == "before-retire":
            target = admin / tool.HISTORY / archive
            target.mkdir(mode=0o700)
            (target / "foreign").write_bytes(EDIT)
        if case == "late-pointer" and phase == "before-retire":
            source = admin / tool.SLOTS[slot]
            source.rename(admin / "saved-valid-source")
            source.mkdir(mode=0o700)
            (source / "foreign").write_bytes(EDIT)

    try:
        retire(linked, slot, manifest["old"], manifest["new"], archive, checkpoint=checkpoint)
    except (OSError, tool.Refused) as error:
        print(json.dumps({"state": "refused", "reason": str(error)}))
        return 1
    raise AssertionError("fault did not interrupt retirement")


def advance(root, linked):
    source = root / "source"
    (source / LEAF).write_bytes(b"second real change\x00\r\n")
    run_git(source, "add", LEAF)
    run_git(source, "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid", "commit", "-qm", "next")
    incoming = run_git(source, "rev-parse", "HEAD")
    run_git(linked, "fetch", "-q", "--no-tags", "--no-write-fetch-head", "--no-auto-maintenance",
            "--refmap=", str(source), incoming)
    run_git(linked, "update-ref", TRACKER, incoming)
    return incoming


def check(case):
    with tempfile.TemporaryDirectory(prefix="godot-linked-retirement-") as scratch, ExitStack() as stack:
        root = Path(scratch).resolve()
        primary, linked, admin, old, new = fixture(root)
        root_history = admin / tool.HISTORY
        slot = "rolled-back" if case in ("late-rollback-fd", "same-pair") else "completed"
        source = admin / tool.SLOTS[slot]
        if case == "late-completed-fd":
            owner_file = stack.enter_context((linked / LEAF).open("r+b"))
        if slot == "rolled-back":
            apply_crash(root, admin)
            if case == "late-rollback-fd":
                owner_file = stack.enter_context((linked / LEAF).open("r+b"))
            assert run_rollback(linked, old, new)[0] == 0, case
        elif case in ("pending", "mislabeled-terminal"):
            apply_crash(root, admin)
            if case == "mislabeled-terminal":
                pending = admin / tool.SLOTS["pending"]
                pending.rename(source)
                (admin / "index.lock").unlink()
        else:
            assert apply_cli(linked, old, new)[0] == 0, case
        if case in ("legacy", "legacy-drift"):
            (source / tool.SETTLEMENT).unlink()
        if case in ("branch-changed", "legacy-drift"):
            run_git(linked, "switch", "-c", "different-worktree-branch")
            run_git(linked, "update-ref", "-d", TRACKER)
            (linked / LEAF).write_bytes(EDIT)
        if case == "history-alias":
            alias = root / "foreign-history"
            alias.mkdir(mode=0o700)
            (alias / "foreign").write_bytes(EDIT)
            root_history.symlink_to(alias)
        protected_paths = [primary / LEAF, primary / ".git/index", primary / ".git/config", primary / ".git/HEAD",
                           linked / LEAF, linked / "protected.txt", admin / "index", admin / "HEAD", admin / "gitdir",
                           primary / ".git/logs" / BRANCH, admin / "logs/HEAD",
                           primary / ".git" / BRANCH, primary / ".git" / TRACKER]
        before = snapshot(protected_paths)
        before_refs = run_git(primary, "show-ref")
        if case in ("pending", "legacy-drift", "mislabeled-terminal"):
            result, detail = retirement(linked, slot, old, new)
            assert result == 1 and detail["state"] == "refused" and not root_history.exists(), (case, detail)
            assert snapshot(protected_paths) == before and run_git(primary, "show-ref") == before_refs
            print(f"LINKED_PULL_RETIRE case={case} exit=1 preserved=true")
            return
        before_history = snapshot([root_history])
        preview, detail = retirement(linked, slot, old, new)
        assert preview == 0 and detail["state"] == "ready" and snapshot([root_history]) == before_history, (case, detail)
        archive = detail["archive_id"]
        before_archive = snapshot([source, source / "swap-file", source / "swap-index", source / "manifest.json"])
        archived = root_history / archive
        if case in KILL or case in ("late-collision", "late-pointer"):
            stopped = subprocess.run([sys.executable, __file__, "--worker", str(root), case, slot, archive],
                                     capture_output=True, text=True, timeout=20)
            assert not stopped.stderr, stopped.stderr
            assert stopped.returncode == (-signal.SIGKILL if case in KILL else 1), (case, stopped.stdout)
        if case == "busy":
            actor = stack.enter_context((admin / tool.OWNER).open("rb"))
            fcntl.flock(actor.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        if case in ("late-collision", "late-pointer"):
            result = 1
            foreign = archived if case == "late-collision" else source
            original = source if case == "late-collision" else admin / "saved-valid-source"
            assert (foreign / "foreign").read_bytes() == EDIT
            assert snapshot([original / "swap-file"])[original / "swap-file"] == before_archive[source / "swap-file"]
        else:
            selected = f"{slot}-" + "0" * 64 if case == "wrong-id" else archive
            result, detail = retirement(linked, slot, new if case == "wrong-commits" else old,
                                        old if case == "wrong-commits" else new, selected)
        expected = 2 if case == "busy" else int(case in REFUSED)
        assert result == expected, (case, detail)
        assert snapshot(protected_paths) == before and run_git(primary, "show-ref") == before_refs, case
        if expected:
            if case not in ("late-collision", "late-pointer"):
                assert snapshot(before_archive) == before_archive
            if case == "history-alias":
                assert (root_history / "foreign").read_bytes() == EDIT
            print(f"LINKED_PULL_RETIRE case={case} exit={result} preserved=true")
            return

        assert detail["state"] == "retired" and detail["already_retired"] == (case == "kill-after-rename"), (case, detail)
        assert not source.exists()
        if case in ("kill-created", "kill-prepared"):
            incomplete = list(admin.glob(f"{tool.HISTORY_INIT}-*"))
            assert len(incomplete) == 1 and not (incomplete[0] / archive).exists(), case
        for path, expected_file in before_archive.items():
            moved = archived / path.relative_to(source)
            assert snapshot([moved])[moved] == expected_file, (case, moved)
        if case in ("late-completed-fd", "late-rollback-fd"):
            owner_file.seek(0)
            owner_file.write(EDIT)
            owner_file.truncate()
            owner_file.flush()
            os.fsync(owner_file.fileno())
        if case == "second-apply":
            following = advance(root, linked)
            assert apply_cli(linked, new, following)[0] == 0
            second = snapshot([source, source / "swap-file", source / "swap-index"])
            assert retirement(linked, slot, old, new, archive)[1]["already_retired"], case
            assert snapshot(second) == second and run_git(linked, "rev-parse", BRANCH) == following
        if case == "same-pair":
            apply_crash(root, admin)
            assert run_rollback(linked, old, new)[0] == 0
            other = retirement(linked, slot, old, new)[1]["archive_id"]
            assert other != archive and retirement(linked, slot, old, new, other)[0] == 0 and archived.exists()
        if case == "worktree-moved":
            relocated = root / "relocated-linked"
            run_git(primary, "worktree", "move", str(linked), str(relocated))
            linked = relocated
        if case == "copied-history":
            moved = root_history.with_name("old-history")
            root_history.rename(moved)
            shutil.copytree(moved, root_history)
        if case == "replaced-inode":
            clone = archived / "replacement"
            clone.write_bytes((archived / "swap-file").read_bytes())
            clone.replace(archived / "swap-file")
        if case == "wrong-owner":
            owner = admin / tool.OWNER
            owner.write_bytes(b"foreign record at the same inode\n")
        output = root / "private"
        output.mkdir(mode=0o700)
        exported = output / "godot-kotlin-retained-file.bin"
        if case == "output-exists":
            exported.write_bytes(b"foreign output")
        read, info = history(linked, f"{slot}-" + "0" * 64 if case == "wrong-history-id" else archive, output)
        if case in HISTORY_REFUSED:
            assert read == 1 and info["state"] == "refused", (case, info)
            assert not exported.exists() if case != "output-exists" else exported.read_bytes() == b"foreign output"
        else:
            late = case in ("late-completed-fd", "late-rollback-fd")
            content = EDIT if late else OLD if slot == "completed" else NEW
            assert read == 0 and info["state"] == "historical" and info["sha256"] == hashlib.sha256(content).hexdigest(), (case, info)
            assert info["retained_file_bytes_changed"] == late and exported.read_bytes() == content
        print(f"LINKED_PULL_RETIRE case={case} exit={result} history_exit={read} preserved=true")


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "--worker":
        return interrupted_retire(Path(sys.argv[2]), sys.argv[3], sys.argv[4], sys.argv[5])
    for case in CASES:
        check(case)
    print(f"LINKED_PULL_RETIRE_RESULT cases={len(CASES)} failures=0")
    return 0


if __name__ == "__main__":
    sys.exit(main())
