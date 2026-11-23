#!/usr/bin/env python3
"""Roll back an explicitly selected, unpublished linked Pull."""

import argparse
from contextlib import ExitStack
import fcntl
import json
import os
from pathlib import Path
import stat
import subprocess
import sys

from linked_pull_apply import (
    GIT_IN_PROGRESS, INDEX_LOCK, OWNER, RENAME_EXCL, RENAME_SWAP, MacFiles, PreparedRefs,
    absent, check_owner, require_grants, settle_journal, slot_orientations, snapshot_matches, verify_ref_paths,
    verify_slot_metadata,
)
from linked_pull_recovery import (
    FILE_FLAGS, SLOTS, Refused, direct_refs, git, journal_files, load_manifest, metadata, need, owned_directory, owned_file,
    verify_branch_owner, verify_commit_pair,
)


def check_refs(root, admin, manifest, *, require_clear_locks):
    old, new = manifest["old"], manifest["new"]
    need(direct_refs(root, admin, manifest) == (old, new), "Pull has published or its refs have changed")
    verify_branch_owner(root, admin, manifest, old)
    verify_ref_paths(admin, manifest, require_clear_locks=require_clear_locks)


def ref_lock_identities(admin, manifest):
    common = admin.parent.parent
    paths = (admin / "HEAD.lock", common / (manifest["branch"] + ".lock"),
             common / (manifest["tracker"] + ".lock"))
    identities = []
    for path in paths:
        info = path.lstat()
        need(path.resolve(strict=True) == path and stat.S_ISREG(info.st_mode) and info.st_uid == os.getuid() and
             info.st_nlink == 1, "Git did not hold an ordinary branch, tracker and HEAD lock")
        identities.append((info.st_dev, info.st_ino))
    return identities


def verify_indexes(root, admin, manifest, index_state, *, slot="pending"):
    current, parked = manifest["old"], manifest["new"]
    if index_state == "new":
        current, parked = parked, current
    journal = admin / SLOTS[slot]
    for location, expected in ((admin / "index", current), (journal / "swap-index", parked)):
        git(root, admin, "diff-index", "--cached", "--quiet", "--no-ext-diff", "--no-textconv",
            expected, "--", index=location)


def check_index_lock(entries, journal, manifest):
    expected = manifest["lock"]
    need(owned_file(entries, INDEX_LOCK, links=2)[1] == expected and
         owned_file(journal, "lock-owner", links=2)[1] == expected,
         "the index lock does not belong to this journal")


def link_index_lock(files, entries, journal, manifest):
    need(owned_file(journal, "lock-owner")[1] == manifest["lock"], "journal index lock identity differs")
    os.link("lock-owner", INDEX_LOCK, src_dir_fd=journal, dst_dir_fd=entries, follow_symlinks=False)
    files.sync(entries)
    check_index_lock(entries, journal, manifest)


def acquire_index_lock(files, entries, journal, manifest, states):
    if not absent(entries, INDEX_LOCK):
        check_index_lock(entries, journal, manifest)
        return False
    need(states == (0, "old"), "an interrupted swap has lost its index lock")
    link_index_lock(files, entries, journal, manifest)
    return True


def rollback_locked(files, root, admin, project, entries, owner, journal, manifest, manifest_record, states, checkpoint):
    new_lock = acquire_index_lock(files, entries, journal, manifest, states)
    checkpoint("rollback-index-lock")
    exchanged = False
    prefix, index_state = states
    targets = journal_files(manifest)

    def check(*, fresh=False):
        snapshot_matches(root, admin, project, entries, owner, journal, manifest, prefix, index_state, fresh=fresh)
        check_index_lock(entries, journal, manifest)
        need(owned_file(journal, "manifest.json", limit=16_384)[1] == manifest_record and
             all(absent(entries, path) for path in GIT_IN_PROGRESS), "the manifest or current Git operation changed")
        verify_slot_metadata(files, project, entries, journal, manifest, prefix, index_state)
        check_refs(root, admin, manifest, require_clear_locks=False)
        need(ref_lock_identities(admin, manifest) == ref_locks, "a prepared Git lock changed identity")

    try:
        with ExitStack() as ref_scope:
            refs = PreparedRefs(ref_scope, root, admin, manifest, verify_branch=manifest["old"])
            ref_locks = ref_lock_identities(admin, manifest)
            checkpoint("rollback-prepared")
            check(fresh=True)
            verify_indexes(root, admin, manifest, index_state)
            check()
            if index_state == "new":
                checkpoint("rollback-before-index-swap")
                exchanged = True
                files.rename(entries, "index", journal, "swap-index", RENAME_SWAP)
                index_state = "old"
                checkpoint("rollback-index")
                check()
            while prefix:
                name, slot, _ = targets[prefix - 1]
                checkpoint("rollback-before-file-swap" if len(targets) == 1 else f"rollback-before-file-{prefix}")
                exchanged = True
                files.rename(project, name, journal, slot, RENAME_SWAP)
                checkpoint("rollback-file" if len(targets) == 1 else f"rollback-file-{prefix}")
                prefix -= 1
                check()
            check(fresh=True)
            verify_indexes(root, admin, manifest, index_state)
            check()
            check_index_lock(entries, journal, manifest)
            os.unlink(INDEX_LOCK, dir_fd=entries)
            files.sync(entries)
            checkpoint("rollback-unlocked")
            snapshot_matches(root, admin, project, entries, owner, journal, manifest, 0, "old")
            need(absent(entries, INDEX_LOCK), "another Git process now holds the index lock")
            settle_journal(files, journal, "rolled-back")
            files.rename(entries, SLOTS["pending"], entries, SLOTS["rolled-back"], RENAME_EXCL)
            checkpoint("rollback-archived")
            refs.release()
    except BaseException:
        if new_lock and not exchanged and not absent(entries, INDEX_LOCK):
            # On early refusal, remove only the lock established by this invocation.
            try:
                check_index_lock(entries, journal, manifest)
                os.unlink(INDEX_LOCK, dir_fd=entries)
                files.sync(entries)
            except (OSError, Refused):
                pass
        raise


def rollback(root, old, new, *, checkpoint=lambda _: None):
    files = MacFiles()
    require_grants(root, old, new)
    with ExitStack() as stack:
        project, entries, admin, primary = metadata(stack, root)
        need(not root.is_relative_to(primary) and not primary.is_relative_to(root), "linked checkout intersects its primary")
        git(root.parent, None, "rev-parse", "--git-dir", status=128)
        need(git(root, admin, "rev-parse", "--show-ref-format") == b"files\n",
             "rollback requires Git's files ref backend")
        need(os.fstat(project).st_dev == os.fstat(entries).st_dev, "checkout and Git admin must use the same volume")
        owner = os.open(OWNER, FILE_FLAGS, dir_fd=entries)
        stack.callback(os.close, owner)
        fcntl.flock(owner, fcntl.LOCK_EX | fcntl.LOCK_NB)
        owner_info = check_owner(owner, entries)
        need(absent(entries, SLOTS["completed"]), "a published archive requires inspection, not rollback")
        slot = "rolled-back" if absent(entries, SLOTS["pending"]) else "pending"
        journal = owned_directory(stack, admin / SLOTS[slot], private=True)
        manifest_record = owned_file(journal, "manifest.json", limit=16_384)[1]
        manifest = load_manifest(journal, project, entries, owner_info)
        need(owned_file(journal, "manifest.json", limit=16_384)[1] == manifest_record,
             "journal manifest changed")
        need((manifest["old"], manifest["new"]) == (old, new), "expected commits do not match the pending journal")
        check_refs(root, admin, manifest, require_clear_locks=True)
        verify_commit_pair(root, admin, manifest)
        states = slot_orientations(project, entries, journal, manifest)
        need(states[0] is not None and states[1] != "foreign", "the file or index differs from a recoverable state")
        need(absent(entries, "HEAD.lock") and all(absent(entries, path) for path in GIT_IN_PROGRESS),
             "another Git operation is in progress")
        snapshot_matches(root, admin, project, entries, owner, journal, manifest, *states, fresh=True, slot=slot)
        verify_slot_metadata(files, project, entries, journal, manifest, *states)
        if slot == "rolled-back":
            need(states == (0, "old") and absent(entries, INDEX_LOCK), "rolled-back archive or active state has changed")
        else:
            need(absent(entries, SLOTS["rolled-back"]), "another rolled-back archive already occupies the slot")
            rollback_locked(files, root, admin, project, entries, owner, journal, manifest, manifest_record, states, checkpoint)
        return {"state": "rolled-back", "archive_slot": "rolled-back", "already_rolled_back": slot == "rolled-back",
                "old": old, "incoming": new}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    parser.add_argument("--expect-old", required=True)
    parser.add_argument("--expect-incoming", required=True)
    args = parser.parse_args()
    try:
        print(json.dumps(rollback(args.project, args.expect_old, args.expect_incoming), sort_keys=True))
    except BlockingIOError:
        print(json.dumps({"state": "busy"}))
        return 2
    except (OSError, Refused, ValueError, subprocess.SubprocessError) as error:
        print(json.dumps({"state": "refused", "reason": str(error)}))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
