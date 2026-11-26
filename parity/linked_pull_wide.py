#!/usr/bin/env python3
"""Exercise the explicit five-to-eight-file window on disposable Git/APFS worktrees."""

from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from linked_pull_recovery import HISTORY, OBJECT_PROOF, SLOTS, WIDE_SCHEMA
from parity.linked_pull_finalize import finalize_cli
from parity.linked_pull_history_gc import prune
from parity.linked_pull_multi import LATE, NEW, OLD, apply_cli, inspect_cli, interrupt, prepare
from parity.linked_pull_recovery import BRANCH, run_git, snapshot
from parity.linked_pull_resume import resume_cli
from parity.linked_pull_retire import retirement
from parity.linked_pull_rollback import run_rollback


REFUSALS = {"below-minimum": 4, "above-maximum": 9, "old-mode": 5, "nested": 5,
            "addition": 5, "deletion": 6, "renamed": 5, "alias": 5, "local-hardlink": 5, "staged": 5}


def apply_wide(linked, old, new):
    return apply_cli(linked, old, new, wide=True)


def check(case, count):
    with tempfile.TemporaryDirectory(prefix="godot-linked-wide-") as directory:
        root = Path(directory).resolve()
        primary, linked, admin, old, new, names = prepare(root, case, count)
        targets = [linked / name for name in names]
        untouched = linked / "untouched.txt"
        if case not in REFUSALS:
            untouched.write_bytes(LATE)
        protected = snapshot([primary / name for name in names] + [
            primary / ".git/index", primary / ".git/config", primary / ".git/HEAD",
            untouched, admin / "gitdir", admin / "HEAD"])
        active_index = admin / "index"
        original = snapshot([*targets, active_index])
        pending = admin / SLOTS["pending"]
        if case in REFUSALS:
            operation = apply_cli if case == "old-mode" else apply_wide
            code, result = operation(linked, old, new)
            assert code == 1 and result["state"] == "refused", result
            assert not any((admin / name).exists() for name in SLOTS.values())
            assert snapshot(original) == original and run_git(linked, "rev-parse", BRANCH) == old
        else:
            slot = "completed"
            if case in ("minimum", "maximum"):
                code, result = apply_wide(linked, old, new)
                assert code == 0 and result["files"] == list(names), result
            elif case == "finalize":
                interrupt(root, primary, admin, "apply-wide", "ref")
                assert inspect_cli(linked)[1]["state"] == "published"
                assert finalize_cli(linked, old, new)[0] == 0
            else:
                # The fifth swap exceeds v2's entire supported range.
                interrupt(root, primary, admin, "apply-wide", "file-5")
                code, result = inspect_cli(linked)
                assert code == 0 and result["schema"] == WIDE_SCHEMA and result["state"] == "pending", result
                assert [row["file"] for row in result["files"].values()] == ["new"] * 5 + ["old"] * (count - 5)
                if case == "rollback":
                    slot = "rolled-back"
                    assert run_rollback(linked, old, new)[0] == 0
                else:
                    code, result = resume_cli(linked, old, new)
                    assert code == 0 and result["resumed"] and result["files"] == list(names), result
            assert not pending.exists() and not (admin / "index.lock").exists()
            terminal = admin / SLOTS[slot]
            if slot == "completed":
                assert run_git(linked, "rev-parse", BRANCH) == new
                assert run_git(linked, "diff-index", "--cached", "--quiet", new) == ""
                assert [target.read_bytes() for target in targets] == [NEW[name] for name in names]
                for position, target in enumerate(targets):
                    parked = terminal / f"swap-file-{position}"
                    assert snapshot([parked])[parked][0] == original[target][0]
                parked_index = terminal / "swap-index"
                assert snapshot([parked_index])[parked_index][0] == original[active_index][0]
            else:
                assert snapshot(original) == original and run_git(linked, "rev-parse", BRANCH) == old
            status, result = retirement(linked, slot, old, new)
            assert status == 0, result
            archive = result["archive_id"]
            assert retirement(linked, slot, old, new, archive)[0] == 0
            history = admin / HISTORY / archive
            assert (history / OBJECT_PROOF).is_dir()
            prune(primary, linked, admin, old, new, both=slot == "completed")
            output = root / "copy"
            output.mkdir(mode=0o700)
            code, result = inspect_cli(linked, archive=archive, selected=names[-1], output=output)
            assert code == 0 and result["schema"] == WIDE_SCHEMA and result["object_proof"] == "archived", result
            assert tuple(result["files"]) == names
            expected = (OLD if slot == "completed" else NEW)[names[-1]]
            assert (output / "godot-kotlin-retained-file.bin").read_bytes() == expected
        assert snapshot(protected) == protected
        print(f"LINKED_PULL_WIDE case={case} paths={count} preserved=true")


if __name__ == "__main__":
    cases = {"minimum": 5, "maximum": 8, "resume": 8, "rollback": 8, "finalize": 8, **REFUSALS}
    for case, count in cases.items():
        check(case, count)
    print(f"LINKED_PULL_WIDE_RESULT cases={len(cases)} failures=0")
