#!/usr/bin/env python3
"""Apply only the exact plan confirmed from a read-only linked Pull preview."""

import os
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import linked_pull_apply as writer
import linked_pull_recovery as recovery
from parity.linked_pull_recovery import BRANCH, EDIT, LEAF, NEW, OLD, TRACKER, fixture, grants, run_git, snapshot
from parity.linked_pull_retire import invoke

PROCEED = ("stable", "unrelated-edits")
REFUSE = ("local-bytes", "same-bytes-new-inode", "index-replaced", "permission-change", "changed-options",
          "wrong-id", "copied-worktree", "late-original", "late-index", "late-ledger")


def preview(linked, old, new):
    options = ("--tracker", TRACKER, "--expect-old", old, "--expect-incoming", new)
    result, detail = invoke("linked_pull_apply.py", linked, *options, "--preview")
    assert result == 0 and detail["state"] == "preview", detail
    return detail["plan_sha256"], options


def replace(path, data):
    draft = path.with_name("same-bytes-replacement")
    draft.write_bytes(data)
    draft.chmod(path.stat().st_mode & 0o777)
    draft.replace(path)


def check(case):
    with tempfile.TemporaryDirectory(prefix="godot-linked-confirmed-preview-") as work:
        root = Path(work).resolve()
        scoped = root / "observed"
        scoped.mkdir()
        primary, linked, admin, old, new = fixture(scoped)
        plan, options = preview(linked, old, new)
        assert recovery.DIGEST.fullmatch(plan) and preview(linked, old, new)[0] == plan, case
        path = linked / LEAF
        index = admin / "index"
        if case in ("local-bytes", "unrelated-edits"):
            (path if case == "local-bytes" else linked / "protected.txt").write_bytes(EDIT)
        elif case == "same-bytes-new-inode":
            replace(path, OLD)
        elif case == "index-replaced":
            replace(index, index.read_bytes())
        elif case == "permission-change":
            path.chmod(0o600)
        elif case == "changed-options":
            options += ("--allow-nested-paths",)
        elif case == "copied-worktree":
            other_primary, other_linked = (root / name for name in ("unrelated-primary", "unrelated-linked"))
            run_git(root, "clone", "--no-hardlinks", "-q", str(primary), str(other_primary))
            run_git(other_primary, "worktree", "add", "-qb", BRANCH.removeprefix("refs/heads/"), str(other_linked), old)
            run_git(other_linked, "fetch", "-q", "--no-write-fetch-head", str(primary), new)
            run_git(other_linked, "update-ref", TRACKER, new)
            primary, linked = other_primary, other_linked
            admin = Path(run_git(linked, "rev-parse", "--absolute-git-dir"))
            path, index = linked / LEAF, admin / "index"
        intent_before = sorted(os.listdir(admin))
        paths = [path, index, linked / "protected.txt", primary / LEAF, primary / ".git/index", admin / "HEAD"]
        before = snapshot(paths)
        refs = run_git(primary, "show-ref")
        if case in ("late-original", "late-index", "late-ledger"):
            original_env = os.environ.copy()
            os.environ.update(grants(linked))

            def checkpoint(phase):
                if phase == "initializing-empty" and case in ("late-original", "late-index"):
                    changed = path if case == "late-original" else index
                    replace(changed, changed.read_bytes())
                if phase == "initializing-ledger" and case == "late-ledger":
                    path.write_bytes(EDIT)

            try:
                writer.apply(linked, TRACKER, old, new, expect_plan=plan, checkpoint=checkpoint)
            except recovery.Refused as error:
                assert "confirmed" in str(error), error
                status, detail = 1, {"state": "refused"}
            else:
                raise AssertionError("changed confirmed path was accepted")
            finally:
                os.environ.clear()
                os.environ.update(original_env)
            modified = index if case == "late-index" else path
            before[modified] = snapshot([modified])[modified]
        else:
            expected_plan = "0" * 64 if case == "wrong-id" else plan
            status, detail = invoke("linked_pull_apply.py", linked, *options, "--expect-plan", expected_plan)
        success = case in PROCEED
        assert status == int(not success), (case, detail)
        if success:
            assert detail["state"] == "published" and path.read_bytes() == NEW, detail
            assert snapshot(paths[2:]) == {name: before[name] for name in paths[2:]}, case
            code, archive = invoke("linked_pull_recovery.py", linked, "--sealed-slot", "completed")
            assert code == 0 and archive["state"] == "sealed", archive
        else:
            assert detail["state"] == "refused" and snapshot(paths) == before and run_git(primary, "show-ref") == refs, case
            assert not any((admin / slot).exists() for slot in recovery.SLOTS.values()), case
            assert not (admin / "index.lock").exists(), case
            if not case.startswith("late-"):
                assert sorted(os.listdir(admin)) == intent_before, case
        print(f"LINKED_PULL_CONFIRMED_PREVIEW case={case} exit={status} preserved=true")


if __name__ == "__main__":
    for scenario in (*PROCEED, *REFUSE):
        check(scenario)
    print(f"LINKED_PULL_CONFIRMED_PREVIEW_RESULT cases={len(PROCEED) + len(REFUSE)} failures=0")
