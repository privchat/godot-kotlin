#!/usr/bin/env python3
"""Apply an explicitly authorized fast-forward from an already-local linked tracker."""

import argparse
import base64
from contextlib import ExitStack
import ctypes
from dataclasses import dataclass
import errno
import fcntl
from functools import partial
import hashlib
import json
import os
from pathlib import Path
import secrets
import selectors
import stat
import subprocess
import sys
import time

from linked_pull_recovery import (
    DIRECTORY_RETAINED, check_created_entries, check_directory_tree, checkout_parent_present, created_directories,
    created_tree_root, directory_custody, directory_tree_children, folded_matches,
    live_created_directories, prepared_directory, required_parents,
    ADDITION_SCHEMA, DEEP_CHANGES_SCHEMA, DEEP_SCHEMA, DEEP_SCHEMAS, DELETION_SCHEMA,
    DIGEST, DIR_FLAGS, EXPANDED_FILE_LIMIT, EXPANDED_PARENT_LIMIT, EXPANDED_SCHEMA, EXPANDED_SCHEMAS,
    EXTENDED_SCHEMA, FILE_COUNTS, FILE_FLAGS, GIT, GIT_ENV, LARGE_PAYLOAD_SCHEMAS, LARGE_SCHEMA, LARGER_FILE_LIMIT,
    LARGER_PARENT_LIMIT, LARGER_SCHEMA, MAX_MANIFEST,
    NESTED_SCHEMA,
    MULTI_SCHEMA, OBJECT_PROOF, OID, OWNER, OWNER_RECORD, PARENT_SCHEMAS,
    PUBLICATION, SCHEMA, SETTLEMENT, SLOTS, WIDE_SCHEMA, Refused, active_file, capture_parents, direct_refs, exact_spelling,
    folded_rename, git, identity, journal_files, manifest_rename, load_manifest, manifest_size_limit, open_recovery_owner, optional_file, order_folded_paths, portable_leaf_name, proof_git_oid,
    pull_blob_budget, pull_file_limit, pull_parent_limit, supported_path, worktree_target,
    metadata, need, orientation, owned_directory, owned_file, pending_operation_id, publication_reflog_message, prepare_object_proof, publication_record, receipt, verify_archived_proof,
    verify_branch_owner, verify_commit_pair, verify_receipt, verify_root_spellings,
)

STAGING = "kotlin-pull-init-"
INDEX_LOCK = "index.lock"
LARGER_CHECKPOINT_INTERVAL = 32
GIT_IN_PROGRESS = ("MERGE_HEAD", "CHERRY_PICK_HEAD", "REVERT_HEAD", "rebase-apply", "rebase-merge",
                   "sequencer", "BISECT_START", "AUTO_MERGE")
RENAME_SWAP = 2
RENAME_EXCL = 4


class MacFiles:
    def __init__(self):
        need(sys.platform == "darwin" and hasattr(fcntl, "F_FULLFSYNC"), "macOS durable file operations required")
        library = ctypes.CDLL(None, use_errno=True)
        self.move = self.function(library, "renameatx_np",
                                  (ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint),
                                  ctypes.c_int)
        self.attributes = self.function(library, "flistxattr",
                                        (ctypes.c_int, ctypes.c_void_p, ctypes.c_size_t, ctypes.c_int),
                                        ctypes.c_ssize_t)
        self.attribute = self.function(library, "fgetxattr",
                                       (ctypes.c_int, ctypes.c_char_p, ctypes.c_void_p, ctypes.c_size_t,
                                        ctypes.c_uint32, ctypes.c_int), ctypes.c_ssize_t)
        self.acl = self.function(library, "acl_get_fd_np", (ctypes.c_int, ctypes.c_int), ctypes.c_void_p)
        self.release_acl = self.function(library, "acl_free", (ctypes.c_void_p,), ctypes.c_int)

    @staticmethod
    def function(library, name, types, result):
        method = getattr(library, name)
        method.argtypes = types
        method.restype = result
        return method

    @staticmethod
    def sync(descriptor):
        os.fsync(descriptor)
        fcntl.fcntl(descriptor, fcntl.F_FULLFSYNC)

    def rename(self, source, source_name, destination, destination_name, operation):
        if self.move(source, os.fsencode(source_name), destination, os.fsencode(destination_name), operation):
            code = ctypes.get_errno()
            raise OSError(code, os.strerror(code))
        self.sync(source)
        if destination != source:
            self.sync(destination)

    def swap_regular(self, source, name, journal, slot, expected):
        # Darwin permits exchanging paths with different kinds or different inodes.
        # A replacement or a newly written file belongs at its observed live path.
        for (directory, item), fingerprint in zip(((source, name), (journal, slot)), expected, strict=True):
            need(exact_spelling(os.listdir(directory), item), "a swap slot has aliased spelling")
            need(owned_file(directory, item, limit=fingerprint[4])[1] == fingerprint,
                 "file identity or contents changed immediately before exchange")
        self.rename(source, name, journal, slot, RENAME_SWAP)

    def exchange_path(self, source, name, journal, slot, expected):
        if all(record is not None for record in expected):
            self.swap_regular(source, name, journal, slot, expected)
            return
        for (directory, item), record in zip(((source, name), (journal, slot)), expected, strict=True):
            need(optional_file(directory, item, limit=record[4] if record is not None else 0)[1] == record, "file or absent slot changed immediately before exchange")
        if expected[0] is None:
            self.rename(journal, slot, source, name, RENAME_EXCL)
        else:
            self.rename(source, name, journal, slot, RENAME_EXCL)

    def provenance(self, descriptor):
        names = ctypes.create_string_buffer(64)
        size = self.attributes(descriptor, names, len(names), 0)
        if size == 0:
            return b""
        # macOS may attach the same protected provenance attribute to every file
        # written by one responsible process. Preserve it by comparing, never by copying it.
        name = b"com.apple.provenance"
        need(size == len(name) + 1 and names.raw[:size] == name + b"\0", "file has extended attributes")
        value = ctypes.create_string_buffer(64)
        size = self.attribute(descriptor, name, value, len(value), 0, 0)
        need(0 < size <= len(value), "file provenance could not be read")
        return value.raw[:size]

    def ordinary(self, directory, name, expected, *, flush=True, stage_only=False):
        descriptor = os.open(name, FILE_FLAGS, dir_fd=directory)
        try:
            info = os.fstat(descriptor)
            need(identity(info) == expected[:4] and info.st_nlink == 1 and info.st_flags == 0 and
                 stat.S_IMODE(info.st_mode) in (0o600, 0o644, 0o700, 0o755) and info.st_gid == os.getegid(),
                 "file has unsupported flags, permissions, group or identity")
            provenance = self.provenance(descriptor)
            ctypes.set_errno(0)
            acl = self.acl(descriptor, 0x00000100)  # ACL_TYPE_EXTENDED
            if acl:
                self.release_acl(acl)
                raise Refused("file has an extended ACL")
            need(ctypes.get_errno() == errno.ENOENT, "could not establish file ACL")
            if stage_only:
                os.fsync(descriptor)
            elif flush:
                self.sync(descriptor)
            return provenance
        finally:
            os.close(descriptor)


def absent(directory, name):
    try:
        os.stat(name, dir_fd=directory, follow_symlinks=False)
    except FileNotFoundError:
        return True
    return False


def new_file(files, directory, name, data, mode=0o600, *, flush=True):
    descriptor = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, mode, dir_fd=directory)
    try:
        os.fchmod(descriptor, mode)
        with os.fdopen(descriptor, "wb", closefd=False) as output:
            need(output.write(data) == len(data), "short transaction file write")
            output.flush()
        (files.sync if flush else os.fsync)(descriptor)
    finally:
        os.close(descriptor)


def install_receipt(files, journal, name, record):
    pending = "receipt-init-" + secrets.token_hex(16)
    new_file(files, journal, pending, json.dumps(record, sort_keys=True).encode() + b"\n")
    files.rename(journal, pending, journal, name, RENAME_EXCL)


def settle_journal(files, journal, slot):
    if absent(journal, SETTLEMENT):
        install_receipt(files, journal, SETTLEMENT, receipt(journal, slot))
    return verify_receipt(journal, slot)


def lock_owner(stack, files, entries):
    try:
        descriptor = os.open(OWNER, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=entries)
    except FileExistsError:
        descriptor = os.open(OWNER, FILE_FLAGS, dir_fd=entries)
    else:
        # Lock before publication of the record. Contenders refuse or observe the live lock.
        stack.callback(os.close, descriptor)
        fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        os.fchmod(descriptor, 0o600)
        need(os.write(descriptor, OWNER_RECORD) == len(OWNER_RECORD), "cannot initialize transaction owner")
        files.sync(descriptor)
        files.sync(entries)
        return check_owner(descriptor, entries)
    stack.callback(os.close, descriptor)
    fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
    return check_owner(descriptor, entries)


def check_owner(descriptor, entries):
    owner = os.fstat(descriptor)
    data, observed = owned_file(entries, OWNER, limit=256)
    need(data == OWNER_RECORD and stat.S_IMODE(owner.st_mode) == 0o600 and identity(owner) == observed[:4],
         "transaction owner file differs")
    return owner


def safe_index(root, admin, entries, old, schema):
    need(all(absent(entries, name) for name in GIT_IN_PROGRESS), "another Git operation is in progress")
    keys = git(root, admin, "config", "--no-includes", "--list", "--name-only").splitlines()
    banned = {b"core.sparsecheckout", b"core.sparsecheckoutcone", b"index.sparse", b"core.splitindex",
              b"core.fsmonitor", b"core.worktree", b"core.attributesfile", b"core.ignorestat", b"core.autocrlf",
              b"core.eol", b"extensions.partialclone", b"include.path"}
    # A standard false fsmonitor override is injected into every controlled Git invocation.
    relevant = [key for key in keys if key != b"core.fsmonitor"]
    need(keys.count(b"core.fsmonitor") == 1 and not any(
        key in banned or key.startswith((b"includeif.", b"filter.")) for key in relevant),
        "repository configuration can alter the checkout or index")
    need(git(root, admin, "rev-parse", "--is-shallow-repository") == b"false\n" and
         git(root, admin, "rev-parse", "--shared-index-path") == b"" and
         git(root, admin, "rev-parse", "--show-ref-format") == b"files\n",
         "shallow repositories, split indexes and alternate ref storage are outside scope")
    listing_limit = manifest_size_limit(schema) if schema in EXPANDED_SCHEMAS else 16_384
    rows = git(root, admin, "ls-files", "-v", "-z", limit=listing_limit).split(b"\0")
    need(rows[-1:] == [b""] and all(row.startswith(b"H ") for row in rows[:-1]), "unsafe index flags")
    indexed = git(root, admin, "ls-files", "--stage", "-z", limit=listing_limit).split(b"\0")
    need(indexed[-1:] == [b""] and all(row.startswith((b"100644 ", b"100755 ")) and
         row.partition(b"\t")[0].endswith(b" 0") for row in indexed[:-1]), "unsafe paths or unresolved index entries")
    # Compare only the index to the parent. Unstaged edits on unaffected paths are preserved,
    # and this indexed query does not run working-tree filters.
    git(root, admin, "diff-index", "--cached", "--quiet", "--no-ext-diff", "--no-textconv", old, "--")


@dataclass(frozen=True)
class PullPath:
    original_blob: str | None
    original_executable: bool
    incoming_bytes: bytes | None
    incoming_executable: bool


def changed_rows(root, admin, old, new, *, limit):
    git(root, admin, "merge-base", "--is-ancestor", old, new)
    raw = git(root, admin, "diff-tree", "-r", "-z", "--raw", "--no-abbrev", "--no-renames", "--no-commit-id",
              old, new, limit=limit)
    rows = raw.split(b"\0")
    need(not rows[-1] and len(rows) % 2 == 1, "invalid changed path list")
    return list(zip(rows[0:-1:2], rows[1:-1:2], strict=True))


def changed_files(root, admin, old, new, schema, rows, *, allow_mode_change, allow_utf8_paths,
                  allow_literal_names, allow_nested_paths, allow_deletions, allow_additions):
    large = schema in LARGE_PAYLOAD_SCHEMAS
    max_parents = pull_parent_limit(schema, legacy_nested=allow_nested_paths)
    limit = pull_file_limit(schema)
    need(len(rows) in FILE_COUNTS[schema], "changed file count does not match the selected transaction mode")
    files = {}
    blob_bytes = 0
    for header, leaf in rows:
        fields = header.split(b" ")
        need(len(fields) == 5, "expected Git path status and blob IDs")
        old_regular = fields[0] in (b":100644", b":100755")
        new_regular = fields[1] in (b"100644", b"100755")
        zero = b"0" * len(old)
        added = fields[4] == b"A" and fields[0] == b":000000" and fields[2] == zero and new_regular
        deleted = fields[4] == b"D" and fields[1] == b"000000" and fields[3] == zero and old_regular
        if added:
            need(allow_additions, "Git additions require explicit authorization")
        elif deleted:
            need(allow_deletions, "Git deletions require explicit authorization")
        else:
            need(old_regular and new_regular and fields[4] == b"M", "expected modified regular files")
            need(allow_mode_change or fields[1] == fields[0][1:], "Git executable-bit changes require explicit authorization")
        name = leaf.decode("utf-8")
        need(supported_path(name, max_parents=max_parents, allow_leading_underscore=schema == LARGER_SCHEMA) and
             name not in files,
             "tracked target must be a unique supported ordinary path")
        need(allow_literal_names or all(portable_leaf_name(part) for part in name.split("/")),
             "literal punctuation or symbols require explicit authorization")
        need(allow_literal_names or allow_utf8_paths or (name.isascii() and " " not in name),
             "non-ASCII or spaced root names require explicit authorization")
        need(not git(root, admin, "--literal-pathspecs", "check-attr", "-z", "--all", "--", name), "tracked target uses Git checkout attributes")
        original_blob = None if added else fields[2].decode("ascii")
        need(original_blob is None or (OID.fullmatch(original_blob) and len(original_blob) == len(old)),
             "malformed original blob")
        oid = None if deleted else fields[3].decode("ascii")
        need(oid is None or (OID.fullmatch(oid) and len(oid) == len(new)), "malformed incoming blob")
        length = 0 if oid is None else int(git(root, admin, "cat-file", "-s", oid))
        need(0 <= length <= limit, "incoming blob exceeds the size limit")
        if large:
            original_length = 0 if original_blob is None else int(git(root, admin, "cat-file", "-s", original_blob))
            blob_bytes += length + original_length
            need(0 <= original_length <= limit and blob_bytes <= pull_blob_budget(schema),
                 "large Pull exceeds its file byte budget")
        data = None if oid is None else git(root, admin, "cat-file", "blob", oid, limit=length)
        files[name] = PullPath(original_blob, fields[0] == b":100755", data, fields[1] == b"100755")

    verify_root_spellings(root, admin, (old, new), files,
                          old_missing={name for name, row in files.items() if row.original_blob is None},
                          new_missing={name for name, row in files.items() if row.incoming_bytes is None},
                          larger=schema == LARGER_SCHEMA)
    alternates = folded_rename(files) if schema == LARGER_SCHEMA else {}
    deleted = {name for name, row in files.items() if row.incoming_bytes is None}
    added = {name for name, row in files.items() if row.original_blob is None}
    return {name: files[name] for name in order_folded_paths(files, alternates, deleted, added)}


def verify_ref_paths(admin, manifest, *, require_clear_locks):
    common = admin.parent.parent
    branch, tracker = (manifest[key] for key in ("branch", "tracker"))
    # Git takes the final standard locks and appends branch and HEAD reflogs. A linked
    # repo can only grant these specific canonical metadata paths, not an aliased destination.
    paths = (common / branch, common / tracker, common / "logs" / branch, admin / "logs/HEAD")
    for path in paths:
        need(path.resolve(strict=False) == path, "Git reference or reflog path aliases another location")
        try:
            info = path.lstat()
        except FileNotFoundError:
            continue
        need(stat.S_ISREG(info.st_mode) and info.st_uid == os.getuid() and info.st_nlink == 1,
             "Git reference or reflog is not an ordinary owned file")
    if require_clear_locks:
        need(all(not os.path.lexists(common / (ref + ".lock")) for ref in (branch, tracker)),
             "another writer holds the branch or tracker")


def slot_orientations(project, entries, journal, manifest, *, allow_original_edit=False):
    created = created_directories(manifest)
    live = live_created_directories(project, journal, manifest)
    states = []
    alternates = manifest_rename(manifest)
    limit = pull_file_limit(manifest["schema"])
    for name, slot, pair in journal_files(manifest):
        active = active_file(project, manifest, name, alternate=alternates.get(name))[1]
        parked = (optional_file if None in pair else owned_file)(journal, slot, limit=limit)[1]
        state = orientation(active, parked, pair)
        if (allow_original_edit and pair[0] is not None and active == pair[1] and
                parked is not None and parked[:4] == pair[0][:4]):
            state = "new"
        states.append(state)
    prefix = states.count("new")
    if states != ["new"] * prefix + ["old"] * (len(states) - prefix):
        prefix = None
    index_state = orientation(owned_file(entries, "index")[1], owned_file(journal, "swap-index")[1], manifest["index"])
    if live and prefix is not None and not allow_original_edit:
        check_created_entries(project, manifest, live, [name for name, _, _ in journal_files(manifest)[:prefix]])
    if len(live) != len(created) and (prefix != 0 or index_state != "old"):
        prefix = None
    if index_state == "new" and prefix != len(states):
        prefix = None
    return prefix, index_state


def snapshot_matches(root, admin, project, entries, owner_fd, journal, manifest, prefix, index_state, *,
                     fresh=False, slot="pending", allow_original_edit=False, check_slots=True):
    owner = check_owner(owner_fd, entries)
    need(identity(owner) == manifest["owner"], "transaction owner was replaced")
    need(identity(os.fstat(project)) == identity(root.lstat()) and identity(os.fstat(entries)) == identity(admin.lstat()) and
         identity(os.fstat(journal)) == identity(os.stat(SLOTS[slot], dir_fd=entries, follow_symlinks=False)),
         "linked worktree or journal identity changed")
    if fresh:
        with ExitStack() as check:
            fresh_project, fresh_entries, fresh_admin, _ = metadata(check, root)
            need(fresh_admin == admin and identity(os.fstat(fresh_project)) == identity(os.fstat(project)) and
                 identity(os.fstat(fresh_entries)) == identity(os.fstat(entries)), "linked Git registration changed")
    if check_slots:
        need(slot_orientations(project, entries, journal, manifest, allow_original_edit=allow_original_edit) ==
             (prefix, index_state), "file or index changed during Pull")


class PreparedRefTransaction:
    def __init__(self, stack, root, admin, message, operations):
        self.process = subprocess.Popen(
            [GIT, "--no-optional-locks", "-c", "core.hooksPath=/dev/null", "-c", "core.fsync=all",
             "-c", "core.fsyncMethod=fsync", "-C", str(root), f"--git-dir={admin}", f"--work-tree={root}",
             "update-ref", "--stdin", "-m", message],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=GIT_ENV,
        )
        stack.callback(self.close)
        self.reader = stack.enter_context(selectors.DefaultSelector())
        self.reader.register(self.process.stdout, selectors.EVENT_READ)
        self.pending = b""
        self.command(f"start\n{operations}prepare\n")
        self.ack(b"start: ok")
        self.ack(b"prepare: ok")

    def command(self, command):
        self.process.stdin.write(command.encode())
        self.process.stdin.flush()

    def ack(self, expected):
        deadline = time.monotonic() + 4
        while b"\n" not in self.pending:
            remaining = deadline - time.monotonic()
            need(remaining > 0 and self.reader.select(remaining), "Git ref transaction timed out")
            row = os.read(self.process.stdout.fileno(), 128)
            need(row and len(self.pending) + len(row) <= 512, "Git ref transaction did not prepare or publish")
            self.pending += row
        line, self.pending = self.pending.split(b"\n", 1)
        need(line == expected, "unexpected Git ref acknowledgement")

    def finish(self, action):
        self.command(action + "\n")
        self.ack(action.encode() + b": ok")
        self.process.stdin.close()
        need(self.process.wait(timeout=4) == 0, "Git did not exit after the ref transaction")

    def publish(self):
        self.finish("commit")

    def release(self):
        self.finish("abort")

    def close(self):
        # EOF aborts an uncommitted prepared transaction and releases standard Git locks.
        try:
            self.process.stdin.close()
        except BrokenPipeError:
            pass
        try:
            self.process.wait(timeout=2)
        except subprocess.TimeoutExpired:
            self.process.terminate()
            try:
                self.process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait()
        self.process.stdout.close()


class PreparedRefs(PreparedRefTransaction):
    def __init__(self, stack, root, admin, manifest, *, verify_branch=None, verify_tracker=None):
        need(verify_tracker is None or (verify_branch is not None and OID.fullmatch(verify_tracker) and
             len(verify_tracker) == len(manifest["new"])),
             "a different exact tracker expectation is allowed only for verify-only ref transactions")
        branch, tracker, old, new = (manifest[key] for key in ("branch", "tracker", "old", "new"))
        action = f"verify {branch} {verify_branch}" if verify_branch is not None else f"update {branch} {new} {old}"
        tracker_tip = new if verify_tracker is None else verify_tracker
        super().__init__(stack, root, admin, publication_reflog_message(manifest),
                         f"option no-deref\nverify {tracker} {tracker_tip}\noption no-deref\n{action}\n")


def stage_journal_proof(stack, files, root, admin, journal, manifest, *, verified_objects=None):
    objects = prepare_object_proof(root, admin, manifest, verified_objects=verified_objects)
    if objects is None:
        return
    os.mkdir(OBJECT_PROOF, mode=0o700, dir_fd=journal)
    proof = os.open(OBJECT_PROOF, DIR_FLAGS, dir_fd=journal)
    stack.callback(os.close, proof)
    saved = os.fstat(proof)
    need(saved.st_uid == os.getuid() and stat.S_IMODE(saved.st_mode) == 0o700,
         "staged proof directory is not private")
    flush = manifest["schema"] != LARGER_SCHEMA
    for label, data in objects.items():
        new_file(files, proof, label, data, flush=flush)
    verify_archived_proof(proof, manifest)
    need(identity(saved) == identity(os.stat(OBJECT_PROOF, dir_fd=journal, follow_symlinks=False)),
         "staged proof directory changed identity")
    files.sync(proof)


def encode_manifest(manifest):
    record = json.dumps(manifest, sort_keys=True, ensure_ascii=False).encode() + b"\n"
    need(len(record) <= manifest_size_limit(manifest["schema"]), "transaction manifest exceeds the recovery limit")
    return record


def stage_directory_tree(files, journal, prepared, manifest, root):
    children = directory_tree_children(manifest, root)

    def stage(directory, leaf, path):
        os.mkdir(leaf, mode=0o755, dir_fd=directory)
        descriptor = os.open(leaf, DIR_FLAGS, dir_fd=directory)
        try:
            manifest["parents"][path] = identity(os.fstat(descriptor))
            for child in children[path]:
                stage(descriptor, child.rpartition("/")[2], child)
            files.sync(descriptor)
        finally:
            os.close(descriptor)

    stage(journal, prepared, root)


def create_journal(stack, files, root, admin, project, entries, owner, manifest, incoming, checkpoint, *, confirmed=None):
    staging_name = STAGING + secrets.token_hex(16)
    os.mkdir(staging_name, mode=0o700, dir_fd=entries)
    staging_path = admin / staging_name
    journal = owned_directory(stack, staging_path, private=True)
    need(not os.listdir(journal), "private preparation is not empty")
    checkpoint("initializing-empty")
    for index, name in enumerate(created_directories(manifest)):
        need(not checkout_parent_present(project, manifest, name), "incoming directory is occupied")
        stage_directory_tree(files, journal, prepared_directory(manifest, index), manifest, name)
    old_index = owned_file(entries, "index")[1]
    if confirmed is not None:
        planned_index, planned_paths = confirmed
        need(old_index == planned_index, "the confirmed index changed before preparing the journal")
    # F_FULLFSYNC on the journal before publication is a device barrier for
    # all preceding fsync calls on this same volume (macOS fcntl(2)).
    flush = manifest["schema"] != LARGER_SCHEMA
    alternates = manifest_rename(manifest)
    for name, slot, pair in journal_files(manifest):
        current = active_file(project, manifest, name, alternate=alternates.get(name))[1]
        if confirmed is not None:
            need(current == planned_paths[name], "a confirmed path changed before preparing the journal")
        path = incoming[name]
        data = path.incoming_bytes
        if path.original_blob is None:
            need(current is None, "an incoming addition would overwrite a local file")
            mode = 0o755 if path.incoming_executable else 0o644
        else:
            need(current is not None, "an original tracked file is missing")
            mode = stat.S_IMODE(current[3])
            need(bool(mode & stat.S_IXUSR) == path.original_executable,
                 "the worktree executable bit differs from the old Git tree")
            if path.original_executable != path.incoming_executable and data is not None:
                mode = mode | ((mode & 0o444) >> 2) if path.incoming_executable else mode & ~0o111
        if data is None:
            pair.extend((current, None))
        else:
            new_file(files, journal, slot, data, mode=mode, flush=flush)
            pair.extend((current, owned_file(journal, slot, limit=len(data))[1]))
    checkpoint("initializing")
    # The CLI is single threaded. Pin the child's cwd to the owned directory
    # inode so moving/replacing its textual path cannot redirect the staged index.
    subprocess.run(
        [GIT, "--no-optional-locks", "-c", "core.hooksPath=/dev/null", "-c", "core.splitIndex=false",
         "-c", "index.sparse=false", "-c", "core.fsmonitor=false", f"--git-dir={admin}",
         f"--work-tree={root}", "read-tree", manifest["new"]],
        env=dict(GIT_ENV, GIT_INDEX_FILE="swap-index"), preexec_fn=partial(os.fchdir, journal),
        pass_fds=(journal,), capture_output=True, check=True, timeout=4, stdin=subprocess.DEVNULL,
    )
    descriptor = os.open("swap-index", FILE_FLAGS, dir_fd=journal)
    try:
        os.fchmod(descriptor, stat.S_IMODE(old_index[3]))
        files.sync(descriptor)
    finally:
        os.close(descriptor)
    fresh_index = owned_file(journal, "swap-index")[1]
    checkpoint("initializing-index")
    new_file(files, journal, "lock-owner", b"Godot linked Pull index lock v1\n")
    manifest.update(directories=[identity(os.fstat(fd)) for fd in (project, entries, journal)], owner=identity(owner),
                    index=[old_index, fresh_index], lock=owned_file(journal, "lock-owner")[1])
    verify_slot_metadata(files, project, entries, journal, manifest, 0, "old")
    # Bind both candidate paths to real Git blobs before publishing a recovery intent.
    verified_objects = verify_commit_pair(root, admin, manifest, retain_blobs=not flush)
    record = encode_manifest(manifest)
    stage_journal_proof(stack, files, root, admin, journal, manifest, verified_objects=verified_objects)
    new_file(files, journal, "manifest.json", record)
    files.sync(journal)
    checkpoint("initializing-ledger")
    if confirmed is not None:
        need(slot_orientations(project, entries, journal, manifest) == (0, "old"),
             "the confirmed checkout changed before publishing its journal")
    expected = identity(os.fstat(journal))
    need(identity(os.stat(staging_name, dir_fd=entries, follow_symlinks=False)) == expected,
         "private preparation changed identity before publication")
    files.rename(entries, staging_name, entries, SLOTS["pending"], RENAME_EXCL)
    need(identity(os.stat(SLOTS["pending"], dir_fd=entries, follow_symlinks=False)) == expected,
         "published private preparation changed identity")
    return journal


def verify_path_metadata(files, directory, leaf, journal, slot, active, parked, *, flush=True, stage_only=False,
                         alternate=None):
    ordinary = partial(files.ordinary, flush=flush, stage_only=stage_only)
    if active is None:
        need(optional_file(directory, leaf, alternate=alternate)[1] is None, "an absent checkout path acquired a file")
        ordinary(journal, slot, parked)
    elif parked is None:
        need(optional_file(journal, slot)[1] is None, "an empty archive slot acquired a file")
        ordinary(directory, leaf, active)
    else:
        need(ordinary(directory, leaf, active) == ordinary(journal, slot, parked),
             "staged and original file provenance differ")


def verify_slot_metadata(files, project, entries, journal, manifest, prefix, index_state):
    # The larger profile flushes each staged file and every individual exchange.
    # The complete rescan observes metadata without reflushing unchanged bytes.
    schema = manifest["schema"]
    flush = schema != LARGER_SCHEMA
    paths = journal_files(manifest)
    stage_only = False
    if schema == EXPANDED_SCHEMA:
        device = os.fstat(journal).st_dev
        stage_only = (os.fstat(project).st_dev == os.fstat(entries).st_dev == device and
                      all(record is None or record[0] == device for _, _, pair in paths for record in pair) and
                      all(record[0] == device for record in manifest["index"]))
    absent_parents = {directory for directory in created_directories(manifest)
                      if not checkout_parent_present(project, manifest, directory)}
    alternates = manifest_rename(manifest)
    for position, (name, saved, pair) in enumerate(paths):
        active, parked = pair[::-1] if position < prefix else pair
        if created_tree_root(manifest, name) in absent_parents:
            need(active is None and parked is not None, "absent directory should contain no active files")
            files.ordinary(journal, saved, parked, flush=flush, stage_only=stage_only)
            continue
        alternate = alternates.get(name)
        with worktree_target(project, name, manifest.get("parents"), allow_absent=active is None, alternate=alternate) as (directory, leaf):
            verify_path_metadata(files, directory, leaf, journal, saved, active, parked, flush=flush,
                                 stage_only=stage_only, alternate=alternate)
    active, parked = manifest["index"][::-1] if index_state == "new" else manifest["index"]
    need(files.ordinary(entries, "index", active, flush=flush, stage_only=stage_only) ==
         files.ordinary(journal, "swap-index", parked, flush=flush, stage_only=stage_only),
         "staged and original index provenance differ")
    if stage_only:
        # F_FULLFSYNC drains earlier fsync calls on this device. Complete
        # the barrier before returning to any path, index, or ref exchange.
        files.sync(journal)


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


def transaction(files, root, admin, project, entries, owner_fd, journal, manifest, checkpoint, *, resume=False):
    targets = journal_files(manifest)
    count = len(targets)
    manifest_record = owned_file(journal, "manifest.json", limit=MAX_MANIFEST)[1]
    need(load_manifest(journal, project, entries, check_owner(owner_fd, entries)) == manifest,
         "published manifest differs from transaction")
    prefix, index_state = slot_orientations(project, entries, journal, manifest) if resume else (0, "old")
    need(prefix is not None and index_state != "foreign", "the pending file or index slots are not a verified prefix")
    snapshot_matches(root, admin, project, entries, owner_fd, journal, manifest, prefix, index_state, fresh=True)
    created = created_directories(manifest)
    if created:
        need(absent(journal, DIRECTORY_RETAINED), "directory rollback has begun; finish rollback")
        if live_created_directories(project, journal, manifest):
            check_index_lock(entries, journal, manifest)
    if not resume:
        need(absent(entries, INDEX_LOCK), "another writer holds the index lock")
    new_lock = acquire_index_lock(files, entries, journal, manifest, (prefix, index_state))
    checkpoint("index-lock")
    swapped = prefix != 0 or index_state == "new"
    larger = manifest["schema"] == LARGER_SCHEMA

    def check(expected_prefix, expected_index, *, fresh=False, check_slots=True):
        snapshot_matches(root, admin, project, entries, owner_fd, journal, manifest,
                         expected_prefix, expected_index, fresh=fresh, check_slots=check_slots)
        check_index_lock(entries, journal, manifest)
        need(owned_file(journal, "manifest.json", limit=MAX_MANIFEST)[1] == manifest_record and
             all(absent(entries, path) for path in GIT_IN_PROGRESS), "the manifest or Git operation changed")
        if check_slots:
            verify_slot_metadata(files, project, entries, journal, manifest, expected_prefix, expected_index)
        need(ref_lock_identities(admin, manifest) == ref_locks, "a prepared Git lock changed identity")

    try:
        with ExitStack() as refs_scope:
            refs = PreparedRefs(refs_scope, root, admin, manifest)
            ref_locks = ref_lock_identities(admin, manifest)
            branch = direct_refs(root, admin, manifest)[0]
            need(branch == manifest["old"], "linked branch changed before preparation")
            verify_branch_owner(root, admin, manifest, branch)
            safe_index(root, admin, entries, manifest[index_state], manifest["schema"])
            verify_indexes(root, admin, manifest, index_state)
            need(not git(root, admin, "--literal-pathspecs", "check-attr", "-z", "--all", "--", *(name for name, _, _ in targets)),
                 "tracked target uses Git checkout attributes")
            checkpoint("prepared")
            check(prefix, index_state, fresh=True)
            published = live_created_directories(project, journal, manifest)
            for index in range(len(published), len(created)):
                need(prefix == 0 and index_state == "old", "directory creation must precede file publication")
                checkpoint("before-create-directory")
                check_index_lock(entries, journal, manifest)
                need(ref_lock_identities(admin, manifest) == ref_locks, "a prepared Git lock changed identity")
                name = created[index]
                prepared = prepared_directory(manifest, index)
                check_directory_tree(journal, prepared, manifest, name)
                with worktree_target(project, name, manifest["parents"], allow_absent=True) as (parent, leaf):
                    need(absent(parent, leaf), "incoming directory is occupied")
                    swapped = True
                    files.rename(journal, prepared, parent, leaf, RENAME_EXCL)
                need(directory_custody(project, journal, manifest, index, name), "directory publication failed")
                checkpoint("created-directory")
                if len(created) > 1:
                    checkpoint(f"created-directory-{index + 1}")
            if len(published) != len(created):
                check(prefix, index_state, fresh=True)
            for position, (name, slot, pair) in enumerate(targets[prefix:], prefix + 1):
                checkpoint("before-worktree-swap" if count == 1 else f"before-file-{position}")
                check_index_lock(entries, journal, manifest)
                # Preserve the journal and owned lock if this attempt sees a foreign slot.
                swapped = True
                with worktree_target(project, name, manifest.get("parents"), allow_absent=pair[0] is None) as (directory, leaf):
                    if larger:
                        verify_path_metadata(files, directory, leaf, journal, slot, *pair, flush=False)
                    files.exchange_path(directory, leaf, journal, slot, pair)
                checkpoint("worktree" if count == 1 else f"file-{position}")
                # Larger journals verify the current exchange and locks for each
                # path, with bounded complete rescans before moving the index.
                check(position, "old", check_slots=not larger or position % LARGER_CHECKPOINT_INTERVAL == 0)
            if index_state == "old":
                if larger and count % LARGER_CHECKPOINT_INTERVAL:
                    check(count, "old")
                check_index_lock(entries, journal, manifest)
                files.swap_regular(entries, "index", journal, "swap-index", manifest["index"])
                checkpoint("index")
                swapped = True
            check(count, "new", fresh=True)
            verify_indexes(root, admin, manifest, "new")
            need(direct_refs(root, admin, manifest) == (manifest["old"], manifest["new"]),
                 "a prepared ref is no longer direct or no longer matches")
            verify_branch_owner(root, admin, manifest, manifest["old"])
            verify_ref_paths(admin, manifest, require_clear_locks=False)
            publication = publication_record(journal)
            need(publication["record"]["manifest"] == manifest_record and absent(journal, PUBLICATION),
                 "publication record differs from the verified manifest or already exists")
            refs.publish()
            checkpoint("before-publication-record")
            # Persist the acknowledgement before consulting the live refs again.
            install_receipt(files, journal, PUBLICATION, publication)
        checkpoint("ref")
        need(direct_refs(root, admin, manifest)[0] == manifest["new"], "ref publication could not be verified")
        # An editor can write through its old descriptor even now. Preserve the parked inode.
        snapshot_matches(root, admin, project, entries, owner_fd, journal, manifest, count, "new")
        check_index_lock(entries, journal, manifest)
        # A subsequent Git operation may advance the refs once the lock is gone.
        # Make publication independently provable before exposing that boundary.
        settle_journal(files, journal, "completed")
        checkpoint("receipt-written")
        check_index_lock(entries, journal, manifest)
        os.unlink(INDEX_LOCK, dir_fd=entries)
        files.sync(entries)
        checkpoint("unlocked")
        checkpoint("settled")
        files.rename(entries, SLOTS["pending"], entries, SLOTS["completed"], RENAME_EXCL)
        checkpoint("completed")
    except BaseException:
        if new_lock and not swapped and not absent(entries, INDEX_LOCK):
            # No worktree or index swap happened. Free only the exact lock we installed.
            try:
                check_index_lock(entries, journal, manifest)
                os.unlink(INDEX_LOCK, dir_fd=entries)
                files.sync(entries)
            except (OSError, Refused):
                pass
        raise


def verify_apply_slots(entries, admin, manifest):
    need(all(absent(entries, name) for name in (*SLOTS.values(), INDEX_LOCK, "HEAD.lock", *GIT_IN_PROGRESS)),
         "a prior archive, published journal or Git lock is present")
    verify_ref_paths(admin, manifest, require_clear_locks=True)


def require_grants(root, old, new):
    need(all(os.environ.get(grant) == str(root) for grant in
             ("GODOT_KOTLIN_VCS_WRITABLE_ROOT", "GODOT_KOTLIN_VCS_SWITCH_WORKTREE_ROOT")),
         "exact write and worktree-switch grants are required")
    need(OID.fullmatch(old) and OID.fullmatch(new) and old != new and len(old) == len(new),
         "explicit expected commit IDs are required")


def editor_text_report(incoming):
    """Report round-trippable replacement hashes and bounded editor-only JSON previews."""
    hashes = {}
    json_sources = {}
    json_budget = 24 * 1024 if os.environ.get("GODOT_KOTLIN_LINKED_PULL_EDITOR_PREVIEW") == "1" else 0
    for path, row in incoming.items():
        data = row.incoming_bytes
        extension = Path(path).suffix.lower()
        if row.original_blob is None or data is None or extension not in (".txt", ".md", ".gd", ".kt", ".cs", ".json"):
            continue
        if b"\r" in data or b"\x00" in data or data.startswith(b"\xef\xbb\xbf"):
            continue
        try:
            data.decode("utf-8")
        except UnicodeDecodeError:
            continue
        if extension == ".json":
            if not data or len(data) > min(16 * 1024, json_budget):
                continue
            json_sources[path] = base64.b64encode(data).decode("ascii")
            json_budget -= len(data)
        hashes[path] = hashlib.sha256(data).hexdigest()
    report = {"editor_text_sha256": hashes}
    if json_sources:
        report["editor_json_base64"] = json_sources
    return report


def preview_id(root, project, entries, manifest, index, paths, options):
    snapshot = {
        "format": 1,
        "project": str(root),
        "directories": [identity(os.fstat(fd)) for fd in (project, entries)],
        "manifest": manifest,
        "index": index,
        "paths": paths,
        "options": options,
    }
    return hashlib.sha256(json.dumps(snapshot, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def missing_directory_roots(project, paths):
    roots = []
    for directory in required_parents(paths):
        if any(directory.startswith(root + "/") for root in roots):
            continue
        with worktree_target(project, directory, allow_absent=True) as (parent, leaf):
            if absent(parent, leaf):
                roots.append(directory)
    return roots


def apply(root, tracker, old, new, *, multi=False, wide=False, extended=False, large=False, deep=False,
          expanded=False, larger=False, auto_file_set=False, allow_deep_replacements=False, allow_deep_file_changes=False,
          allow_mode_change=False, allow_utf8_paths=False, allow_literal_names=False, allow_nested_paths=False,
          allow_deletions=False, allow_additions=False, preview=False, expect_plan=None, checkpoint=lambda _: None):
    files = MacFiles()
    require_grants(root, old, new)
    need(not preview or expect_plan is None, "preview and confirmed apply are distinct operations")
    need(expect_plan is None or DIGEST.fullmatch(expect_plan), "a full lowercase SHA-256 preview ID is required")
    needs_plan = preview or expect_plan is not None
    need(sum((multi, wide, extended, large, deep, expanded, larger, auto_file_set)) <= 1, "choose one multi-file transaction mode")
    need(not allow_deep_replacements or auto_file_set,
         "automatic deep replacements require automatic file selection")
    need(not allow_deep_file_changes or auto_file_set,
         "deep additions and deletions require automatic file selection")
    need(not deep or not any((allow_deletions, allow_additions)),
         "deep Pull supports only existing ordinary files")
    need(not large or not any((allow_nested_paths, allow_deletions, allow_additions)),
         "large Pull supports only existing ordinary root paths")
    if larger:
        schema = LARGER_SCHEMA
    elif expanded:
        schema = EXPANDED_SCHEMA
    elif deep:
        schema = DEEP_SCHEMA
    elif large:
        schema = LARGE_SCHEMA
    elif extended:
        schema = EXTENDED_SCHEMA
    elif wide:
        schema = WIDE_SCHEMA
    elif multi:
        schema = MULTI_SCHEMA
    else:
        schema = SCHEMA
    need(tracker.startswith("refs/remotes/") and len(tracker) <= 512, "an explicit local remote-tracking ref is required")
    with ExitStack() as stack:
        project, entries, admin, primary = metadata(stack, root)
        need(not root.is_relative_to(primary) and not primary.is_relative_to(root),
             "linked and primary checkouts must not overlap")
        git(root.parent, None, "rev-parse", "--git-dir", status=128)
        need(os.fstat(project).st_dev == os.fstat(entries).st_dev, "checkout and Git admin must use the same volume")
        branch = git(root, admin, "symbolic-ref", "--quiet", "--no-recurse", "HEAD").decode().strip()
        need(branch.startswith("refs/heads/") and len(branch) <= 512, "a direct attached branch is required")
        manifest = dict(schema=schema, branch=branch, tracker=tracker, old=old, new=new)
        need(direct_refs(root, admin, manifest) == (old, new), "expected refs differ")
        verify_branch_owner(root, admin, manifest, old)
        if preview and not absent(entries, OWNER):
            open_recovery_owner(stack, entries)
        if auto_file_set:
            # Classify the bounded commit diff before inspecting the index. An
            # unsupported change set may already exceed the legacy listing cap.
            rows = changed_rows(root, admin, old, new, limit=manifest_size_limit(LARGE_SCHEMA))
            supported = (SCHEMA, MULTI_SCHEMA, WIDE_SCHEMA, EXTENDED_SCHEMA, LARGE_SCHEMA)
            schema = next((item for item in supported if len(rows) in FILE_COUNTS[item]), None)
            need(schema is not None, "automatic Pull requires one to 64 changed files")
            wider = schema == LARGE_SCHEMA or any(path.count(b"/") > 3 for _, path in rows)
            if allow_deep_file_changes and wider and any(header.endswith((b" A", b" D")) for header, _ in rows):
                schema = DEEP_CHANGES_SCHEMA
            elif allow_deep_replacements and any(
                    path.count(b"/") > (0 if schema == LARGE_SCHEMA else 3) for _, path in rows):
                need(all(header.endswith(b" M") for header, _ in rows),
                     "deeper or more than 32 changed files require ordinary replacements")
                schema = DEEP_SCHEMA
            large = schema == LARGE_SCHEMA
            if large:
                need(all(b"/" not in path and header.endswith(b" M") for header, path in rows),
                     "more than 32 changed files require ordinary root replacements")
            manifest["schema"] = schema
        index = owned_file(entries, "index")[1]
        safe_index(root, admin, entries, old, SCHEMA if auto_file_set else schema)
        if not auto_file_set:
            rows = changed_rows(root, admin, old, new, limit=manifest_size_limit(schema))
        incoming = changed_files(root, admin, old, new, schema, rows, allow_mode_change=allow_mode_change,
                                 allow_utf8_paths=allow_utf8_paths, allow_literal_names=allow_literal_names,
                                 allow_nested_paths=allow_nested_paths,
                                 allow_deletions=allow_deletions and schema != DEEP_SCHEMA,
                                 allow_additions=allow_additions and schema != DEEP_SCHEMA)
        additions = {name for name, row in incoming.items() if row.original_blob is None}
        if schema not in DEEP_SCHEMAS:
            if additions:
                manifest["schema"] = schema = ADDITION_SCHEMA
            elif any(row.incoming_bytes is None for row in incoming.values()):
                manifest["schema"] = schema = DELETION_SCHEMA
            elif any("/" in name for name in incoming):
                manifest["schema"] = schema = NESTED_SCHEMA
        alternates = folded_rename(tuple(incoming)) if schema == LARGER_SCHEMA else {}
        if schema in PARENT_SCHEMAS:
            missing_roots = missing_directory_roots(project, incoming) if schema == LARGER_SCHEMA else []
            inside = {name for name in incoming if any(name.startswith(parent + "/") for parent in missing_roots)}
            if inside:
                need(inside <= additions and not git(root, admin, "--literal-pathspecs", "ls-tree", "-z",
                                                    old, "--", *missing_roots),
                     "an original or aliased checkout directory is missing")
                existing = [name for name in incoming if name not in inside]
                manifest["parents"] = capture_parents(project, existing, missing=additions,
                                                     alternates=alternates, new_roots=missing_roots)
                for directory in required_parents(inside):
                    manifest["parents"].setdefault(directory, None)
                nested = any("/" in parent for parent in missing_roots) or any(
                    name.rpartition("/")[0] not in missing_roots for name in inside)
                if nested:
                    manifest["created_trees"] = missing_roots
                elif len(missing_roots) == 1:
                    manifest["created_parent"] = missing_roots[0]
                else:
                    manifest["created_parents"] = missing_roots
            else:
                manifest["parents"] = capture_parents(project, incoming, missing=additions, alternates=alternates)
        if schema != SCHEMA:
            manifest["paths"] = [{"path": name, "file": []} for name in incoming]
        else:
            manifest.update(leaf=next(iter(incoming)), file=[])
        # Paths and parent identities alone can exceed the journal limit. The
        # staged file and index fingerprints will only increase its size.
        encode_manifest(manifest)
        readiness = []
        editor_preview = preview and os.environ.get("GODOT_KOTLIN_LINKED_PULL_EDITOR_PREVIEW") == "1"
        planned_paths = {}
        for name, row in incoming.items():
            added = name in additions
            parent = created_tree_root(manifest, name)
            if parent is not None:
                need(not checkout_parent_present(project, manifest, parent), "incoming directory is occupied")
                planned_paths[name] = None
                if preview:
                    readiness.append({"path": name, "operation": "add", "old_mode": None,
                                      "incoming_mode": "100755" if row.incoming_executable else "100644"})
                continue
            with worktree_target(project, name, manifest.get("parents"), allow_absent=added, alternate=alternates.get(name)) as (directory, leaf):
                if added:
                    record = optional_file(directory, leaf, alternate=alternates.get(name))[1]
                    need(record is None, "an incoming addition would overwrite a local file")
                else:
                    data, record = owned_file(directory, leaf, limit=pull_file_limit(schema))
                    files.ordinary(directory, leaf, record, flush=not preview,
                                   stage_only=not preview and schema == LARGER_SCHEMA)
                    if needs_plan:
                        need(proof_git_oid("blob", data, len(old)) == row.original_blob and
                             bool(record[3] & stat.S_IXUSR) == row.original_executable,
                             "a changed path has local contents or permissions to preserve")
                if needs_plan:
                    planned_paths[name] = record
                if preview:
                    deleted = row.incoming_bytes is None
                    change = {
                        "path": name,
                        "operation": "add" if added else "delete" if deleted else "replace",
                        "old_mode": None if added else "100755" if row.original_executable else "100644",
                        "incoming_mode": None if deleted else "100755" if row.incoming_executable else "100644",
                    }
                    if editor_preview and not added and not deleted:
                        change["editor_incoming_bytes"] = len(row.incoming_bytes)
                    readiness.append(change)
        files.ordinary(entries, "index", index, flush=not preview)
        if needs_plan:
            verify_apply_slots(entries, admin, manifest)
            need(direct_refs(root, admin, manifest) == (old, new) and owned_file(entries, "index")[1] == index,
                 "the index or expected refs changed during preview")
            verify_branch_owner(root, admin, manifest, old)
            plan = preview_id(root, project, entries, manifest, index, planned_paths,
                              (multi, wide, extended, allow_mode_change, allow_utf8_paths, allow_literal_names,
                               allow_nested_paths, allow_deletions, allow_additions) +
                              (("large",) if large else ()) + (("auto",) if auto_file_set else ()) +
                              (("deep",) if deep else ()) + (("expanded",) if expanded else ()) +
                              (("allow-deep-replacements",) if allow_deep_replacements else ()) +
                              (("allow-deep-file-changes",) if allow_deep_file_changes else ()))
            if preview:
                return {"state": "preview", "old": old, "new": new, "branch": branch, "tracker": tracker,
                        "schema": schema, "changes": readiness, "plan_sha256": plan,
                        **editor_text_report(incoming),
                        **{field: manifest[field] for field in ("created_parent", "created_parents", "created_trees") if field in manifest}}
            need(plan == expect_plan, "the confirmed Pull preview no longer matches the checkout or options")
        owner = lock_owner(stack, files, entries)
        owner_fd = os.open(OWNER, FILE_FLAGS, dir_fd=entries)
        stack.callback(os.close, owner_fd)
        need(identity(os.fstat(owner_fd)) == identity(owner), "owner was replaced")
        # A prior process may have died before renaming its private preparation.
        # Only the published slots and Git locks can claim mutation. The new
        # transaction creates a distinct directory and leaves every old inode alone.
        verify_apply_slots(entries, admin, manifest)
        confirmed = (index, planned_paths) if expect_plan is not None else None
        journal = create_journal(stack, files, root, admin, project, entries, owner, manifest, incoming, checkpoint,
                                 confirmed=confirmed)
        checkpoint("journal")
        transaction(files, root, admin, project, entries, owner_fd, journal, manifest, checkpoint)
        result = {"state": "published", "old": old, "new": new, "archive_slot": "completed", "retained_preimage": True}
        if schema != SCHEMA:
            result["files"] = list(incoming)
        return result


def resume_apply(root, tracker, old, new, *, expected_operation=None, checkpoint=lambda _: None):
    files = MacFiles()
    require_grants(root, old, new)
    with ExitStack() as stack:
        project, entries, admin, primary = metadata(stack, root)
        need(not root.is_relative_to(primary) and not primary.is_relative_to(root),
             "linked and primary checkouts must not overlap")
        git(root.parent, None, "rev-parse", "--git-dir", status=128)
        need(os.fstat(project).st_dev == os.fstat(entries).st_dev and
             git(root, admin, "rev-parse", "--show-ref-format") == b"files\n",
             "resume requires the same volume and Git files refs")
        owner_fd = os.open(OWNER, FILE_FLAGS, dir_fd=entries)
        stack.callback(os.close, owner_fd)
        fcntl.flock(owner_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        owner = check_owner(owner_fd, entries)
        need(all(absent(entries, name) for name in (SLOTS["completed"], SLOTS["rolled-back"], "HEAD.lock", *GIT_IN_PROGRESS)),
             "a terminal archive or other Git operation is present")
        journal = owned_directory(stack, admin / SLOTS["pending"], private=True)
        manifest = load_manifest(journal, project, entries, owner)
        need(expected_operation is None or pending_operation_id(manifest) == expected_operation,
             "pending journal changed since inspection")
        need((manifest["tracker"], manifest["old"], manifest["new"]) == (tracker, old, new),
             "expected refs or the pending journal differ")
        need(direct_refs(root, admin, manifest) == (old, new), "the pending branch is already published or its refs changed")
        verify_branch_owner(root, admin, manifest, old)
        verify_ref_paths(admin, manifest, require_clear_locks=True)
        verify_commit_pair(root, admin, manifest)
        transaction(files, root, admin, project, entries, owner_fd, journal, manifest, checkpoint, resume=True)
        return {"state": "published", "old": old, "new": new, "archive_slot": "completed", "retained_preimage": True,
                "files": [name for name, _, _ in journal_files(manifest)], "resumed": True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    parser.add_argument("--tracker", required=True)
    parser.add_argument("--expect-old", required=True)
    parser.add_argument("--expect-incoming", required=True)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--multi-file", action="store_true", help="allow two to four ordinary existing root files")
    mode.add_argument("--wide-file-set", action="store_true", help="allow five to eight ordinary existing root files")
    mode.add_argument("--extended-file-set", action="store_true", help="allow nine to 32 ordinary existing root files")
    mode.add_argument("--large-file-set", action="store_true", help="allow 33 to 64 ordinary existing root files")
    mode.add_argument("--auto-file-set", action="store_true", help="select the file capacity from the exact commit pair")
    mode.add_argument("--deep-file-set", action="store_true",
                      help="allow up to 64 existing ordinary files under up to eight parent directories")
    mode.add_argument("--expanded-file-set", action="store_true",
                      help=f"allow up to {EXPANDED_FILE_LIMIT} ordinary files under up to {EXPANDED_PARENT_LIMIT} existing parent directories")
    mode.add_argument("--larger-file-set", action="store_true",
                      help=f"allow up to {LARGER_FILE_LIMIT} ordinary files under up to {LARGER_PARENT_LIMIT} existing parent directories")
    mode.add_argument("--resume", action="store_true", help="finish an existing unpublished Pull journal")
    parser.add_argument("--allow-deep-replacements", action="store_true",
                        help="permit automatic selection of the deep existing-file replacement mode")
    parser.add_argument("--allow-deep-file-changes", action="store_true",
                        help="allow automatic selection of a deep or large journal for additions and deletions")
    parser.add_argument("--allow-git-mode-change", action="store_true",
                        help="also allow an explicit executable-bit change for existing regular files")
    parser.add_argument("--allow-utf8-paths", action="store_true",
                        help="also allow bounded UTF-8 or space-containing existing root names")
    parser.add_argument("--allow-literal-root-names", action="store_true",
                        help="also allow bounded literal punctuation and symbols in existing root names")
    parser.add_argument("--allow-nested-paths", action="store_true",
                        help="also allow existing files under up to three ordinary owned directories")
    parser.add_argument("--allow-deletions", action="store_true",
                        help="also allow removal of an existing regular file without discarding the original")
    parser.add_argument("--allow-additions", action="store_true",
                        help="also allow new regular files inside existing owned directories")
    parser.add_argument("--preview", action="store_true",
                        help="report the verified changed paths without writing the checkout, index, refs or journal")
    parser.add_argument("--expect-plan", help="apply only the exact plan_sha256 produced by --preview")
    parser.add_argument("--expect-operation-id", help="require the exact pending journal identity when resuming")
    args = parser.parse_args()
    if args.expect_operation_id is not None and (not args.resume or not DIGEST.fullmatch(args.expect_operation_id)):
        parser.error("--expect-operation-id requires --resume and a SHA-256 recovery ID")
    if args.allow_deep_replacements and not args.auto_file_set:
        parser.error("--allow-deep-replacements requires --auto-file-set")
    if args.allow_deep_file_changes and not args.auto_file_set:
        parser.error("--allow-deep-file-changes requires --auto-file-set")
    if args.resume and (args.preview or args.expect_plan is not None):
        parser.error("preview and plan confirmation apply only to a new Pull")
    if args.preview and args.expect_plan is not None:
        parser.error("--preview cannot be combined with --expect-plan")
    if args.resume and any(( args.allow_git_mode_change, args.allow_utf8_paths,
                            args.allow_literal_root_names, args.allow_nested_paths, args.allow_deletions, args.allow_additions)):
        parser.error("--resume uses the paths and modes already recorded by the original invocation")
    try:
        if args.resume:
            result = resume_apply(args.project, args.tracker, args.expect_old, args.expect_incoming,
                                  expected_operation=args.expect_operation_id)
        else:
            result = apply(args.project, args.tracker, args.expect_old, args.expect_incoming,
                           multi=args.multi_file, wide=args.wide_file_set, extended=args.extended_file_set, large=args.large_file_set,
                           deep=args.deep_file_set, expanded=args.expanded_file_set,
                           larger=args.larger_file_set, auto_file_set=args.auto_file_set,
                           allow_deep_replacements=args.allow_deep_replacements,
                           allow_deep_file_changes=args.allow_deep_file_changes,
                           allow_mode_change=args.allow_git_mode_change, allow_utf8_paths=args.allow_utf8_paths,
                           allow_literal_names=args.allow_literal_root_names, allow_nested_paths=args.allow_nested_paths,
                           allow_deletions=args.allow_deletions, allow_additions=args.allow_additions, preview=args.preview,
                           expect_plan=args.expect_plan)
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
