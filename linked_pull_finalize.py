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
    DIGEST, FILE_FLAGS, MAX_MANIFEST, OID, SLOTS, Refused, direct_refs, exact_spelling, git, identity, journal_files,
    load_manifest, metadata, need, owned_directory, owned_file, pending_operation_id, pending_publication_evidence,
    retained_archive, verify_branch_owner,
    verify_commit_pair, verify_historical_objects, verify_receipt, verify_tracker_descendant,
    SETTLEMENT,
)


def check_refs(root, admin, manifest, *, require_clear_locks, expected_tracker):
    tip = manifest["new"]
    branch_tip, _ = direct_refs(root, admin, manifest, expected_tracker=expected_tracker)
    need(branch_tip == tip,
         "the linked Pull has not published or its refs changed")
    verify_branch_owner(root, admin, manifest, tip)
    verify_ref_paths(admin, manifest, require_clear_locks=require_clear_locks)


def pending_index_lock(files, entries, journal, manifest):
    if absent(entries, INDEX_LOCK):
        link_index_lock(files, entries, journal, manifest)
        return True
    check_index_lock(entries, journal, manifest)
    return False


def seal_pending(files, root, admin, project, entries, owner, journal, manifest, manifest_record, checkpoint,
                 *, expected_tracker):
    new_lock = pending_index_lock(files, entries, journal, manifest)
    checkpoint("finalize-index-lock")

    def check(*, locked):
        snapshot_matches(root, admin, project, entries, owner, journal, manifest, len(journal_files(manifest)), "new",
                         fresh=True, allow_original_edit=True)
        verify_slot_metadata(files, project, entries, journal, manifest, len(journal_files(manifest)), "new")
        need(owned_file(journal, "manifest.json", limit=MAX_MANIFEST)[1] == manifest_record and
             all(absent(entries, path) for path in GIT_IN_PROGRESS), "the journal or Git operation changed")
        check_refs(root, admin, manifest, require_clear_locks=False, expected_tracker=expected_tracker)
        need(ref_lock_identities(admin, manifest) == ref_locks, "a prepared Git lock changed identity")
        if locked:
            check_index_lock(entries, journal, manifest)
        else:
            need(absent(entries, INDEX_LOCK), "another process now holds the index lock")

    try:
        with ExitStack() as ref_scope:
            refs = PreparedRefs(ref_scope, root, admin, manifest, verify_branch=manifest["new"],
                                verify_tracker=expected_tracker)
            ref_locks = ref_lock_identities(admin, manifest)
            checkpoint("finalize-prepared")
            check(locked=True)
            verify_indexes(root, admin, manifest, "new")
            checkpoint("finalize-before-unlock")
            check(locked=True)
            # Publication has been verified under the locks. Persist its proof
            # before releasing the linked index so later Git changes cannot hide it.
            archive_id = settle_journal(files, journal, "completed")
            checkpoint("finalize-receipt-written")
            check(locked=True)
            os.unlink(INDEX_LOCK, dir_fd=entries)
            files.sync(entries)
            checkpoint("finalize-unlocked")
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


def archive_settled_journal(stack, files, root, admin, project, entries, owner, owner_info, journal,
                            manifest, manifest_record, slot, checkpoint, *, release_journal_index_lock,
                            recover_publication=False):
    # A completed receipt is written only after verified branch publication.
    # This path never infers publication from the current checkout or moves live files.
    needs_settlement = recover_publication and absent(journal, SETTLEMENT)
    if needs_settlement:
        need(slot == "pending", "publication recovery requires a pending journal")
        publication_evidence, archive_id = pending_publication_evidence(root, admin, journal, manifest)
    else:
        archive_id = verify_receipt(journal, "completed")
    verify_historical_objects(stack, root, admin, admin / SLOTS[slot], journal, manifest)

    def check(location, *, allow_owned_lock=False):
        name = SLOTS[location]
        need(identity(check_owner(owner, entries)) == identity(owner_info) and
             identity(os.fstat(project)) == identity(root.lstat()) and
             identity(os.fstat(entries)) == identity(admin.lstat()) and exact_spelling(os.listdir(entries), name) and
             identity(os.fstat(journal)) == identity(os.stat(name, dir_fd=entries, follow_symlinks=False)),
             "the linked worktree or archive identity changed")
        if needs_settlement:
            proof = pending_publication_evidence(root, admin, journal, manifest)
            need(proof == (publication_evidence, archive_id), "publication evidence changed")
        else:
            need(verify_receipt(journal, "completed") == archive_id, "archive receipt changed")
        need(owned_file(journal, "manifest.json", limit=MAX_MANIFEST)[1] == manifest_record,
             "archive manifest changed")
        need(all(absent(entries, path) for path in ("HEAD.lock", *GIT_IN_PROGRESS)),
             "the linked worktree has another Git operation in progress")
        if allow_owned_lock:
            check_index_lock(entries, journal, manifest)
        else:
            need(absent(entries, INDEX_LOCK), "a Git index lock is still present")
        need(absent(entries, SLOTS["rolled-back"]) and
             absent(entries, SLOTS["completed" if location == "pending" else "pending"]),
             "another Pull journal occupies the worktree")
        retained, _ = retained_archive(journal, manifest, "completed", linked_index_lock=allow_owned_lock)
        return any(row[3] for row in retained.values())

    if needs_settlement:
        checkpoint("before-publication-seal")
        own_lock = release_journal_index_lock and not absent(entries, INDEX_LOCK)
        check(slot, allow_owned_lock=own_lock)
        need(settle_journal(files, journal, "completed") == archive_id, "publication and settlement receipts disagree")
        needs_settlement = False
        checkpoint("publication-sealed")
    if slot == "pending":
        if release_journal_index_lock and not absent(entries, INDEX_LOCK):
            checkpoint("before-settled-unlock")
            check(slot, allow_owned_lock=True)
            # Git's exclusive index lock excludes cooperating writers here. Release only
            # the hard link proved by the receipt's journal and never touch the live index.
            check_index_lock(entries, journal, manifest)
            os.unlink(INDEX_LOCK, dir_fd=entries)
            files.sync(entries)
            checkpoint("settled-unlocked")
        checkpoint("before-settled-archive")
        check(slot)
        files.rename(entries, SLOTS["pending"], entries, SLOTS["completed"], RENAME_EXCL)
        checkpoint("settled-archived")
    late_file = check("completed")
    return {"state": "finalized", "archive_id": archive_id, "archive_slot": "completed", "archive_only": True,
            "already_finalized": slot == "completed", "retained_original_bytes_changed": late_file,
            "old": manifest["old"], "incoming": manifest["new"]}


def finalize(root, old, new, *, archive_settled=False, archive_published=False, expected_tracker=None,
             release_journal_index_lock=False, expected_operation=None, checkpoint=lambda _: None):
    archive_only = archive_settled or archive_published
    need(not (archive_settled and archive_published), "choose one archive-only mode")
    need(not release_journal_index_lock or archive_only, "journal lock release requires archive-only mode")
    need(not archive_only or expected_tracker is None, "archive-only mode does not consult the tracker")
    need(expected_tracker is None or (OID.fullmatch(expected_tracker) and len(expected_tracker) == len(new)),
         "an exact tracker commit ID is required")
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
        need(expected_operation is None or pending_operation_id(manifest) == expected_operation,
             "pending journal changed since inspection")
        if archive_only:
            return archive_settled_journal(stack, files, root, admin, project, entries, owner, owner_info, journal,
                                           manifest, manifest_record, slot, checkpoint,
                                           release_journal_index_lock=release_journal_index_lock,
                                           recover_publication=archive_published)
        check_refs(root, admin, manifest, require_clear_locks=True, expected_tracker=expected_tracker)
        if expected_tracker is not None:
            # A verified live branch stays at the publication commit while fetch advances
            # the tracker. Refuse a rewind, divergent tip or non-commit even under opt-in.
            verify_tracker_descendant(root, admin, new, expected_tracker)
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
                                      manifest_record, checkpoint, expected_tracker=expected_tracker)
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
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--expect-tracker", help="verify this exact descendant when only the tracker moved after publication")
    mode.add_argument("--archive-settled", action="store_true",
                      help="archive a verified completed receipt without changing the current checkout")
    mode.add_argument("--archive-published", action="store_true",
                      help="recover an acknowledged Git ref commit and archive its journal without changing the checkout")
    parser.add_argument("--release-journal-index-lock", action="store_true",
                        help="with an archive-only mode, release only the verified pending journal's own index lock")
    parser.add_argument("--expect-operation-id", help="require the exact inspected journal identity")
    args = parser.parse_args()
    if args.expect_operation_id is not None and not DIGEST.fullmatch(args.expect_operation_id):
        parser.error("--expect-operation-id requires a full lowercase SHA-256 recovery ID")
    if args.release_journal_index_lock and not (args.archive_settled or args.archive_published):
        parser.error("--release-journal-index-lock requires an archive-only mode")
    try:
        result = finalize(args.project, args.expect_old, args.expect_incoming,
                          archive_settled=args.archive_settled, archive_published=args.archive_published,
                          expected_tracker=args.expect_tracker, release_journal_index_lock=args.release_journal_index_lock,
                          expected_operation=args.expect_operation_id)
        print(json.dumps(result, sort_keys=True))
    except BlockingIOError:
        print(json.dumps({"state": "busy"}))
        return 2
    except (OSError, Refused, ValueError, subprocess.SubprocessError) as error:
        print(json.dumps({"state": "refused", "reason": str(error)}))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
