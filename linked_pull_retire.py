#!/usr/bin/env python3
"""Move a verified settled linked Pull journal into private non-destructive history."""

import argparse
from contextlib import ExitStack
import fcntl
import json
import os
import secrets
from pathlib import Path
import subprocess
import sys

from linked_pull_apply import (
    GIT_IN_PROGRESS, INDEX_LOCK, OWNER, RENAME_EXCL, MacFiles, absent, check_owner, new_file,
    require_grants, settle_journal,
)
from linked_pull_recovery import (
    ARCHIVE_ID, FILE_FLAGS, HISTORY, HISTORY_INIT, OBJECT_PROOF, SCHEMA, SETTLEMENT, SLOTS, Refused, direct_refs, git, history_binding,
    identity, load_manifest, metadata, need, owned_directory, owned_file, prepare_object_proof, receipt, retained_archive,
    verify_archived_proof, verify_branch_owner, verify_historical_objects, verify_history, verify_receipt,
)


def open_history(stack, files, admin, project, entries, owner, checkpoint):
    if absent(entries, HISTORY):
        # A crash during initialization retains only private staging metadata. A
        # retry creates its own exclusive staging directory and adopts no old path.
        staging = f"{HISTORY_INIT}-{secrets.token_hex(16)}"
        os.mkdir(staging, mode=0o700, dir_fd=entries)
        prepared = owned_directory(stack, admin / staging, private=True)
        checkpoint("history-created")
        binding = history_binding(project, entries, prepared, owner)
        new_file(files, prepared, "registry.json", json.dumps(binding, sort_keys=True).encode() + b"\n")
        files.sync(prepared)
        files.sync(entries)
        verify_history(project, entries, prepared, owner)
        checkpoint("history-prepared")
        files.rename(entries, staging, entries, HISTORY, RENAME_EXCL)
        checkpoint("history-published")
    history = owned_directory(stack, admin / HISTORY, private=True)
    verify_history(project, entries, history, owner)
    return history


def store_object_proof(stack, files, root, admin, source_path, source, manifest, checkpoint):
    if absent(source, OBJECT_PROOF):
        objects = prepare_object_proof(root, admin, manifest)
        if objects is None:
            return
        temporary = "object-proof-init-" + secrets.token_hex(16)
        os.mkdir(temporary, mode=0o700, dir_fd=source)
        staging = owned_directory(stack, source_path / temporary, private=True)
        for label, data in objects.items():
            new_file(files, staging, label, data)
        files.sync(staging)
        checkpoint("before-object-proof")
        need(identity(os.fstat(staging)) == identity(os.stat(temporary, dir_fd=source, follow_symlinks=False)),
             "Git proof staging location changed")
        files.rename(source, temporary, source, OBJECT_PROOF, RENAME_EXCL)
        checkpoint("object-proof")
    proof = owned_directory(stack, source_path / OBJECT_PROOF, private=True)
    verify_archived_proof(proof, manifest)
    need(identity(os.fstat(proof)) == identity(os.stat(OBJECT_PROOF, dir_fd=source, follow_symlinks=False)),
         "Git proof location changed")


def allowed_source(entries):
    need(all(absent(entries, name) for name in (SLOTS["pending"], INDEX_LOCK, "HEAD.lock", *GIT_IN_PROGRESS)),
         "the linked worktree has an unfinished Pull or Git operation")


def legacy_scope(root, admin, project, entries, journal, manifest, slot):
    need(manifest["schema"] == SCHEMA, "multi-file archive has no settlement receipt")
    role = 1 if slot == "completed" else 0
    expected = (manifest["new"] if role else manifest["old"], manifest["new"])
    need(direct_refs(root, admin, manifest) == expected, "an older archive requires current settled refs")
    verify_branch_owner(root, admin, manifest, expected[0])
    need(owned_file(project, manifest["leaf"])[1] == manifest["file"][role] and
         owned_file(entries, "index")[1] == manifest["index"][role], "an older archive requires current settled slots")
    retained_archive(journal, manifest, slot)


def verify_location(root, admin, project, entries, owner_fd, expected_owner, journal, directory, name):
    owner = check_owner(owner_fd, entries)
    need(identity(owner) == identity(expected_owner) and identity(os.fstat(project)) == identity(root.lstat()) and
         identity(os.fstat(entries)) == identity(admin.lstat()) and
         identity(os.fstat(journal)) == identity(os.stat(name, dir_fd=directory, follow_symlinks=False)),
         "the linked worktree or archive identity changed")


def retire(root, slot, old, new, archive, *, checkpoint=lambda _: None):
    files = MacFiles()
    require_grants(root, old, new)
    need(slot in ("completed", "rolled-back"), "select a settled Pull slot")
    if archive is not None:
        match = ARCHIVE_ID.fullmatch(archive)
        need(match and match.group(1) == slot, "archive identity and requested slot differ")
    with ExitStack() as stack:
        project, entries, admin, primary = metadata(stack, root)
        need(not root.is_relative_to(primary) and not primary.is_relative_to(root), "linked and primary checkouts overlap")
        git(root.parent, None, "rev-parse", "--git-dir", status=128)
        owner_fd = os.open(OWNER, FILE_FLAGS, dir_fd=entries)
        stack.callback(os.close, owner_fd)
        fcntl.flock(owner_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        owner = check_owner(owner_fd, entries)

        if archive is not None and not absent(entries, HISTORY):
            history = owned_directory(stack, admin / HISTORY, private=True)
            verify_history(project, entries, history, owner)
            if not absent(history, archive):
                previous = owned_directory(stack, admin / HISTORY / archive, private=True)
                manifest = load_manifest(previous, project, entries, owner)
                need((manifest["old"], manifest["new"]) == (old, new) and verify_receipt(previous, slot) == archive,
                     "an existing history entry did not match the requested retirement")
                verify_historical_objects(stack, root, admin, admin / HISTORY / archive, previous, manifest)
                retained_archive(previous, manifest, slot)
                verify_location(root, admin, project, entries, owner_fd, owner, previous, history, archive)
                need(identity(os.fstat(history)) == identity(os.stat(HISTORY, dir_fd=entries, follow_symlinks=False)),
                     "archive history location changed")
                return {"state": "retired", "archive_id": archive, "already_retired": True}

        allowed_source(entries)
        need(absent(entries, SLOTS["rolled-back" if slot == "completed" else "completed"]),
             "both terminal Pull slots are present")
        source = owned_directory(stack, admin / SLOTS[slot], private=True)
        manifest = load_manifest(source, project, entries, owner)
        need((manifest["old"], manifest["new"]) == (old, new), "expected commits do not match the settled journal")
        verify_historical_objects(stack, root, admin, admin / SLOTS[slot], source, manifest)
        retained_archive(source, manifest, slot)
        legacy = absent(source, SETTLEMENT)
        computed = receipt(source, slot)["archive_id"]
        if legacy:
            legacy_scope(root, admin, project, entries, source, manifest, slot)
        else:
            need(verify_receipt(source, slot) == computed, "settled archive identity changed")
        verify_location(root, admin, project, entries, owner_fd, owner, source, entries, SLOTS[slot])
        if archive is None:
            return {"state": "ready", "archive_id": computed, "slot": slot, "old": old, "incoming": new}

        need(archive == computed, "explicit archive identity does not match the source")
        history = open_history(stack, files, admin, project, entries, owner, checkpoint)
        allowed_source(entries)
        if legacy:
            legacy_scope(root, admin, project, entries, source, manifest, slot)
            need(settle_journal(files, source, slot) == archive, "legacy receipt changed archive identity")
        store_object_proof(stack, files, root, admin, admin / SLOTS[slot], source, manifest, checkpoint)
        retained_archive(source, manifest, slot)
        need(verify_receipt(source, slot) == archive, "archive receipt changed")
        verify_location(root, admin, project, entries, owner_fd, owner, source, entries, SLOTS[slot])
        need(identity(os.fstat(history)) == identity(os.stat(HISTORY, dir_fd=entries, follow_symlinks=False)),
             "archive history location changed")
        verify_history(project, entries, history, owner)
        checkpoint("before-retire")
        verify_location(root, admin, project, entries, owner_fd, owner, source, entries, SLOTS[slot])
        need(identity(os.fstat(history)) == identity(os.stat(HISTORY, dir_fd=entries, follow_symlinks=False)),
             "archive history location changed")
        files.rename(entries, SLOTS[slot], history, archive, RENAME_EXCL)
        checkpoint("retired")
        verify_location(root, admin, project, entries, owner_fd, owner, source, history, archive)
        need(identity(os.fstat(history)) == identity(os.stat(HISTORY, dir_fd=entries, follow_symlinks=False)) and
             verify_receipt(source, slot) == archive, "retired archive path or receipt changed")
        return {"state": "retired", "archive_id": archive, "already_retired": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    parser.add_argument("--slot", choices=("completed", "rolled-back"), required=True)
    parser.add_argument("--expect-old", required=True)
    parser.add_argument("--expect-incoming", required=True)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--preview", action="store_true")
    mode.add_argument("--archive-id")
    args = parser.parse_args()
    try:
        print(json.dumps(retire(args.project, args.slot, args.expect_old, args.expect_incoming, args.archive_id),
                         sort_keys=True))
    except BlockingIOError:
        print(json.dumps({"state": "busy"}))
        return 2
    except (OSError, Refused, ValueError, subprocess.SubprocessError) as error:
        print(json.dumps({"state": "refused", "reason": str(error)}))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
