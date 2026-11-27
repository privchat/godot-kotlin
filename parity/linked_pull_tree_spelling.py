#!/usr/bin/env python3
"""Verify that linked Pull maps each affected Git root entry to one APFS path."""

import json
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import linked_pull_recovery as tool
from parity.linked_pull_multi import OLD, NEW, USER, apply_cli, prepare
from parity.linked_pull_recovery import BRANCH, TRACKER, run_git, snapshot
from parity.linked_pull_retire import apply_crash, invoke

CASES = ("single", "multi", "ascii-alias", "unicode-alias", "directory-alias",
         "unrelated-alias", "live-recovery-alias", "archived-recovery-alias")


def aliased_pair(root, linked, old, new, leaf, alias):
    indexes = [root / "temporary-old-index", root / "temporary-new-index"]
    blob = run_git(linked, "rev-parse", f"{old}:{leaf}")
    commits = []
    for revision, index in zip((old, new), indexes, strict=True):
        run_git(linked, "read-tree", revision, index=index)
        run_git(linked, "-c", "core.ignorecase=false", "update-index", "--add", "--cacheinfo",
                f"100644,{blob},{alias}", index=index)
        tree = run_git(linked, "write-tree", index=index)
        parent = ("-p", commits[0]) if commits else ()
        commits.append(run_git(linked, *USER, "commit-tree", tree, *parent, "-m", "independent tree fixture"))
    run_git(linked, "update-ref", BRANCH, commits[0], old)
    run_git(linked, "update-ref", TRACKER, commits[1], new)
    run_git(linked, "read-tree", commits[0])
    return commits


def check(case):
    with tempfile.TemporaryDirectory(prefix="godot-linked-tree-spelling-") as directory:
        root = Path(directory).resolve()
        multi = case == "multi"
        primary, linked, admin, old, new, names = prepare(root, case, 3 if multi else 1)
        leaf = names[0]
        aliases = {"ascii-alias": leaf.upper(), "unicode-alias": leaf.replace("s", "ſ"),
                   "directory-alias": leaf.upper() + "/child.bin", "unrelated-alias": "UNTOUCHED.TXT"}
        if case in aliases:
            old, new = aliased_pair(root, linked, old, new, leaf, aliases[case])
        legacy = case in ("live-recovery-alias", "archived-recovery-alias")
        if legacy:
            apply_crash(root, admin, "unlocked")
            # Simulate a legacy journal imported from an older writer by changing both
            # recorded objects to valid trees that retain a folded alias.
            (root / "legacy").mkdir()
            _, _, _, alias_old, alias_new, _ = prepare(root / "legacy", "alias-pair", 1)
            alias_linked = root / "legacy/linked"
            alias_old, alias_new = aliased_pair(root / "legacy", alias_linked, alias_old, alias_new, leaf, leaf.upper())
            # Only the old and incoming objects are copied; the retained inodes remain from this transaction.
            run_git(linked, "fetch", "-q", "--no-write-fetch-head", str(alias_linked), alias_old, alias_new)
            pending = admin / tool.SLOTS["pending"]
            path = pending / "manifest.json"
            manifest = json.loads(path.read_bytes())
            manifest.update(old=alias_old, new=alias_new)
            path.write_text(json.dumps(manifest))
            if case == "archived-recovery-alias":
                # Reproduce proof written by the previous verifier before the original
                # Git objects are collected. Match the real objects and parked inodes.
                with patch.object(tool, "exact_spelling", return_value=True):
                    objects = tool.prepare_object_proof(linked, admin, manifest)
                proof = pending / tool.OBJECT_PROOF
                for label, data in objects.items():
                    (proof / label).write_bytes(data)
                run_git(primary, "reflog", "expire", "--expire=now", "--all")
                run_git(primary, "gc", "--prune=now")
                for oid in (alias_old, alias_new):
                    assert tool.git(linked, admin, "cat-file", "-t", oid, status=128) == b""
        else:
            assert run_git(linked, "diff-tree", "-r", "--name-only", "--no-commit-id", old, new).splitlines() == list(names)
            assert (linked / leaf).read_bytes() == OLD[leaf]
            if case in aliases:
                assert leaf in {entry.name for entry in linked.iterdir()} and aliases[case].split("/")[0] not in {
                    entry.name for entry in linked.iterdir()}
        protected = [primary / ".git/index", admin / "HEAD", admin / "index", admin / "index.lock", admin / tool.OWNER,
                     *(admin / name for name in tool.SLOTS.values()), *(linked / name for name in names),
                     *(primary / name for name in names)]
        saved = snapshot(protected)
        before = run_git(primary, "show-ref")
        if legacy:
            code, verdict = invoke("linked_pull_recovery.py", linked, "--pending-preimages")
        else:
            code, verdict = apply_cli(linked, old, new, multi=multi)
        if case in ("single", "multi", "unrelated-alias"):
            assert code == 0 and verdict["state"] == "published", verdict
            assert all((linked / name).read_bytes() == NEW[name] for name in names)
            assert run_git(linked, "rev-parse", BRANCH) == new
        else:
            assert code == 1 and verdict["state"] == "refused", verdict
            assert "aliased target path" in verdict["reason"], verdict
            assert snapshot(protected) == saved and run_git(primary, "show-ref") == before, case
        print(f"LINKED_PULL_TREE_SPELLING case={case} exit={code} state={verdict['state']}")


if __name__ == "__main__":
    for case in CASES:
        check(case)
    print(f"LINKED_PULL_TREE_SPELLING_RESULT cases={len(CASES)} failures=0")
