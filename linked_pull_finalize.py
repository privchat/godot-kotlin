#!/usr/bin/env python3
"""Seal a published linked Pull that was interrupted before archiving."""

import argparse
from contextlib import ExitStack
import fcntl
import json
import os
from pathlib import Path
import subprocess
import sys

from linked_pull_apply import (
    GIT_IN_PROGRESS, INDEX_LOCK, OWNER, RENAME_EXCL, MacFiles, PreparedRefs, absent, check_owner,
    check_index_lock, link_index_lock, ref_lock_identities, require_grants, settle_journal, snapshot_matches,
    verify_indexes, verify_ref_paths, verify_slot_metadata,
)
from linked_pull_recovery import (
    MAX_MANIFEST,
    FILE_FLAGS, SLOTS, Refused, direct_refs, git, journal_files, load_manifest, metadata, need, owned_directory,
    owned_file, retained_archive, verify_branch_owner, verify_commit_pair, verify_receipt,
)


def check_refs(root, admin, manifest, *, require_clear_locks):
    tip = manifest["new"]
    need(direct_refs(root, admin, manifest) == (tip, tip), "the linked Pull has not published or its refs changed")
    verify_branch_owner(root, admin, manifest, tip)
    verify_ref_paths(admin, manifest, require_clear_locks=require_clear_locks)


def pending_index_lock(files, entries, journal, manifest):
    if absent(entries, INDEX_LOCK):
        link_index_lock(files, entries, journal, manifest)
        return True
    check_index_lock(entries, journal, manifest)
    return False


def seal_pending(files, root, admin, project, entries, owner, journal, manifest, manifest_record, checkpoint):
    new_lock = pending_index_lock(files, entries, journal, manifest)
    checkpoint("finalize-index-lock")

    def check(*, locked):
        snapshot_matches(root, admin, project, entries, owner, journal, manifest, len(journal_files(manifest)), "new",
                         fresh=True, allow_original_edit=True)
        verify_slot_metadata(files, project, entries, journal, manifest, len(journal_files(manifest)), "new")
        need(owned_file(journal, "manifest.json", limit=MAX_MANIFEST)[1] == manifest_record and
             all(absent(entries, path) for path in GIT_IN_PROGRESS), "the journal or Git operation changed")
        check_refs(root, admin, manifest, require_clear_locks=False)
        need(ref_lock_identities(admin, manifest) == ref_locks, "a prepared Git lock changed identity")
        if locked:
            check_index_lock(entries, journal, manifest)
        else:
            need(absent(entries, INDEX_LOCK), "another process now holds the index lock")

    try:
        with ExitStack() as ref_scope:
            refs = PreparedRefs(ref_scope, root, admin, manifest, verify_branch=manifest["new"])
            ref_locks = ref_lock_identities(admin, manifest)
            checkpoint("finalize-prepared")
            check(locked=True)
            verify_indexes(root, admin, manifest, "new")
            checkpoint("finalize-before-unlock")
            check(locked=True)
            # The writer already published. File and active index never change here.
            os.unlink(INDEX_LOCK, dir_fd=entries)
            files.sync(entries)
            checkpoint("finalize-unlocked")
            check(locked=False)
            archive_id = settle_journal(files, journal, "completed")
            checkpoint("finalize-settled")
            check(locked=False)
            retained_archive(journal, manifest, "completed")
            files.rename(entries, SLOTS["pending"], entries, SLOTS["completed"], RENAME_EXCL)
            checkpoint("finalize-archived")
            snapshot_matches(root, admin, project, entries, owner, journal, manifest, len(journal_files(manifest)), "new",
                             slot="completed", allow_original_edit=True)
            need(verify_receipt(journal, "completed") == archive_id, "completed archive receipt changed")
            refs.release()
        return archive_id
    except BaseException:
        if new_lock and not absent(entries, INDEX_LOCK):
            # Return only the lock created by this invocation. Leave an existing
            # writer's lock in place when the archive is uncertain.
            try:
                check_index_lock(entries, journal, manifest)
                os.unlink(INDEX_LOCK, dir_fd=entries)
                files.sync(entries)
            except (OSError, Refused):
                pass
        raise


def finalize(root, old, new, *, checkpoint=lambda _: None):
    files = MacFiles()
    require_grants(root, old, new)
    with ExitStack() as stack:
        project, entries, admin, primary = metadata(stack, root)
        need(not root.is_relative_to(primary) and not primary.is_relative_to(root), "linked and primary checkouts overlap")
        git(root.parent, None, "rev-parse", "--git-dir", status=128)
        need(git(root, admin, "rev-parse", "--show-ref-format") == b"files\n" and
             os.fstat(project).st_dev == os.fstat(entries).st_dev, "finalize needs local Git files refs on the same volume")
        owner = os.open(OWNER, FILE_FLAGS, dir_fd=entries)
        stack.callback(os.close, owner)
        fcntl.flock(owner, fcntl.LOCK_EX | fcntl.LOCK_NB)
        owner_info = check_owner(owner, entries)
        need(absent(entries, SLOTS["rolled-back"]), "a rolled-back Pull cannot be finalized")
        slot = "completed" if absent(entries, SLOTS["pending"]) else "pending"
        journal = owned_directory(stack, admin / SLOTS[slot], private=True)
        manifest_record = owned_file(journal, "manifest.json", limit=MAX_MANIFEST)[1]
        manifest = load_manifest(journal, project, entries, owner_info)
        need(owned_file(journal, "manifest.json", limit=MAX_MANIFEST)[1] == manifest_record and
             (manifest["old"], manifest["new"]) == (old, new), "expected commits or journal identity differ")
        check_refs(root, admin, manifest, require_clear_locks=True)
        verify_commit_pair(root, admin, manifest)
        need(absent(entries, "HEAD.lock") and all(absent(entries, name) for name in GIT_IN_PROGRESS),
             "another Git operation is in progress")
        snapshot_matches(root, admin, project, entries, owner, journal, manifest, len(journal_files(manifest)), "new",
                         fresh=True, slot=slot, allow_original_edit=True)
        if slot == "completed":
            need(absent(entries, INDEX_LOCK), "another process holds the index lock")
            archive_id = verify_receipt(journal, "completed")
            verify_indexes(root, admin, manifest, "new", slot=slot)
        else:
            need(absent(entries, SLOTS["completed"]), "another completed archive occupies the slot")
            archive_id = seal_pending(files, root, admin, project, entries, owner, journal, manifest,
                                      manifest_record, checkpoint)
        retained, _ = retained_archive(journal, manifest, "completed")
        late_file = any(row[3] for row in retained.values())
        return {"state": "finalized", "archive_id": archive_id, "archive_slot": "completed",
                "already_finalized": slot == "completed", "retained_original_bytes_changed": late_file,
                "old": old, "incoming": new}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    parser.add_argument("--expect-old", required=True)
    parser.add_argument("--expect-incoming", required=True)
    args = parser.parse_args()
    try:
        print(json.dumps(finalize(args.project, args.expect_old, args.expect_incoming), sort_keys=True))
    except BlockingIOError:
        print(json.dumps({"state": "busy"}))
        return 2
    except (OSError, Refused, ValueError, subprocess.SubprocessError) as error:
        print(json.dumps({"state": "refused", "reason": str(error)}))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
