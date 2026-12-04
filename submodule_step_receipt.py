#!/usr/bin/env python3
"""Publish or inspect a bounded write-ahead witness for one local submodule step."""

import argparse
import base64
import binascii
from collections import Counter
from contextlib import ExitStack
import fcntl
import hashlib
import io
import json
import os
import re
from pathlib import Path
import secrets
import stat
import subprocess
import sys
import tempfile
from zipfile import ZIP_STORED, ZipFile, ZipInfo

from linked_pull_apply import MacFiles, PreparedRefTransaction, RENAME_EXCL, RENAME_SWAP, absent, new_file, stage_directory_tree
from linked_pull_recovery import (
    DIGEST, DIR_FLAGS, OID, Refused, archive_copy, canonical, capture_parents, check_directory_tree,
    exact_spelling, folded_spelling, git, identity, leaf_name, need, owned_directory, owned_file,
    required_parents, worktree_target,
)

RECEIPTS = "kotlin-submodule-step-receipts"
MAX_RECEIPT = 32768
MAX_ENTRIES = 64
MAX_MISSING_FILES = 32
MAX_GROUPED_MISSING_FILES = 2 * MAX_MISSING_FILES
MAX_SHARED_ORDINARY_PARENTS = 4
MAX_GROUPED_RETAINED_SLOTS = 3
MAX_MIXED_FILE_EXCHANGES = 32
MAX_GROUPED_MIXED_FILE_EXCHANGES = 2 * MAX_MIXED_FILE_EXCHANGES
MAX_EXPANDED_ORDINARY_FILES = 96
SCHEMA = "godot-kotlin-submodule-step-v1"
CHAIN_SCHEMA = "godot-kotlin-submodule-step-v2"
MAX_CHAIN_STEPS = 16
EXCHANGE_DIRECTORY = "kotlin-submodule-exchange-"
EXCHANGE_NAME = re.compile(EXCHANGE_DIRECTORY + r"[0-9a-f]{32}")
STRUCTURE_DIRECTORY = "kotlin-submodule-structure-"
STRUCTURE_NAME = re.compile(STRUCTURE_DIRECTORY + r"[0-9a-f]{32}")
STRUCTURE_SCHEMA = "godot-kotlin-submodule-structural-swap-v1"
STRUCTURE_WITNESS_LIMIT = 512 * 1024
STRUCTURE_CONTENT_LIMIT = 8 * 1024 * 1024
FINISH_INDEX_DIRECTORY = "kotlin-submodule-finish-index-"
FINISH_INDEX_SCHEMA = "godot-kotlin-submodule-finish-index-v1"


def unique_keys(pairs):
    values = dict(pairs)
    need(len(values) == len(pairs), "duplicate receipt record key")
    return values


def decode(data, root):
    need(1 <= len(data) <= MAX_RECEIPT, "submodule receipt exceeds the size limit")
    record = json.loads(data.decode("utf-8"), object_pairs_hook=unique_keys)
    need(isinstance(record, dict), "invalid submodule receipt envelope")
    fields = set(record)
    need((fields == {"schema", "plan"} and record["schema"] == SCHEMA) or
         (fields == {"schema", "plan", "previous"} and record["schema"] == CHAIN_SCHEMA and
          isinstance(record["previous"], str) and DIGEST.fullmatch(record["previous"])),
         "invalid submodule receipt schema")
    plan = record["plan"]
    need(isinstance(plan, dict) and set(plan) == {"ok", "root", "entries", "repositories"} and plan["ok"] is True and
         isinstance(plan["entries"], list) and 1 <= len(plan["entries"]) <= 16 and
         isinstance(plan["repositories"], list) and 1 <= len(plan["repositories"]) <= 128,
         "invalid submodule plan envelope")
    need(isinstance(plan["root"], dict) and plan["root"].get("checkout") == str(root) and
         plan["root"].get("administration") == str(root / ".git"),
         "submodule receipt belongs to a different project")
    return record


def receipt_directory(stack, root, publish=False):
    canonical(root)
    admin_path = root / ".git"
    admin = owned_directory(stack, admin_path)
    need(os.fstat(admin).st_mode & (stat.S_IWGRP | stat.S_IWOTH) == 0, "Git administration is not private to this user")
    need(git(root, None, "rev-parse", "--show-toplevel", "--absolute-git-dir") ==
         os.fsencode(root) + b"\n" + os.fsencode(admin_path) + b"\n", "a conventional project worktree is required")
    if publish:
        need(all(os.environ.get(key) == str(root) for key in
                 ("GODOT_KOTLIN_VCS_WRITABLE_ROOT", "GODOT_KOTLIN_VCS_SWITCH_WORKTREE_ROOT")),
             "exact write and worktree-switch grants are required")
        try:
            os.mkdir(RECEIPTS, 0o700, dir_fd=admin)
        except FileExistsError:
            pass
    directory = owned_directory(stack, admin_path / RECEIPTS, private=True)
    verify_directory_binding(root, admin, directory)
    return admin, directory


def verify_directory_binding(root, admin, directory):
    need(os.path.samestat(os.fstat(admin), (root / ".git").lstat()) and
         os.path.samestat(os.fstat(directory), os.stat(RECEIPTS, dir_fd=admin, follow_symlinks=False)),
         "receipt directory was replaced")


def records(directory):
    names = []
    count = 0
    with os.scandir(directory) as entries:
        for entry in entries:
            count += 1
            need(count <= MAX_ENTRIES, "submodule receipt directory exceeds the entry limit")
            if DIGEST.fullmatch(entry.name):
                names.append((entry.stat(follow_symlinks=False).st_mtime_ns, entry.name))
    return count, names


def receive(directory, name, root):
    data, fingerprint = owned_file(directory, name, limit=MAX_RECEIPT)
    need(stat.S_IMODE(fingerprint[3]) == 0o600 and hashlib.sha256(data).hexdigest() == name,
         "submodule receipt integrity or permissions differ")
    return decode(data, root)


def pending_index(rows):
    return next((index for index, row in enumerate(rows) if row["checked_out"] is False), None)


def matches_completed_step(before, after):
    old, new = before["checkout"], after["checkout"]
    target = before["target"]
    return OID.fullmatch(target) and before["current"] != target and after == {
        **before, "checked_out": True, "current": target, "checkout": new,
    } and new == {
        **old, "commit": target,
        "metadata": {**old["metadata"], "HEAD": hashlib.sha256((target + "\n").encode()).hexdigest(),
                     "index": new["metadata"]["index"]},
    }


def with_steps(plan, changed):
    entries = plan["entries"].copy()
    repositories = plan["repositories"].copy()
    for index, observed in changed.items():
        before = entries[index]["checkout"]
        need(repositories.count(before) == 1, "recorded submodule checkout binding is incomplete")
        repositories[repositories.index(before)] = observed["checkout"]
        entries[index] = observed
    return {**plan, "entries": entries, "repositories": repositories}


def verify_continuation(previous, current):
    old_rows, new_rows = previous["entries"], current["entries"]
    need(len(old_rows) == len(new_rows) and pending_index(new_rows) is not None,
         "the continuation changed the selected group")
    index = pending_index(old_rows)
    need(index is not None and matches_completed_step(old_rows[index], new_rows[index]),
         "the continuation does not verify the recorded completed step")
    need(current == with_steps(previous, {index: new_rows[index]}),
         "an unrelated checkout changed before continuing the group")


def read_chain(directory, name, root):
    records = []
    while name:
        need(len(records) < MAX_CHAIN_STEPS and all(prior != name for prior, _ in records),
             "invalid submodule receipt history")
        record = receive(directory, name, root)
        if records:
            verify_continuation(record["plan"], records[-1][1]["plan"])
        records.append((name, record))
        name = record.get("previous")
    return records


def publish(root, data, *, expected_tip=None):
    candidate = decode(data, root)
    name = hashlib.sha256(data).hexdigest()
    with ExitStack() as stack:
        admin, directory = receipt_directory(stack, root, publish=True)
        fcntl.flock(directory, fcntl.LOCK_EX | fcntl.LOCK_NB)
        count, existing = records(directory)
        if expected_tip is not None:
            current_tip = max(existing)[1] if existing else ""
            need(current_tip == expected_tip, "the latest submodule receipt changed after confirmation opened")
            if current_tip and not candidate.get("previous"):
                read_chain(directory, current_tip, root)
        if any(prior == name for _, prior in existing):
            read_chain(directory, name, root)
            MacFiles.sync(directory)
            MacFiles.sync(admin)
            verify_directory_binding(root, admin, directory)
            return {"record": name}
        need(count < MAX_ENTRIES, "submodule receipt directory is full")
        if previous := candidate.get("previous"):
            need(existing and max(existing)[1] == previous, "the previous receipt is no longer the latest")
            chain = read_chain(directory, previous, root)
            need(len(chain) < MAX_CHAIN_STEPS, "submodule receipt history reached its bound")
            verify_continuation(chain[0][1]["plan"], candidate["plan"])
        files = MacFiles()
        temporary = ".pending-" + secrets.token_hex(16)
        descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=directory)
        with os.fdopen(descriptor, "wb") as output:
            os.fchmod(output.fileno(), 0o600)
            output.write(data)
            output.flush()
            MacFiles.sync(output.fileno())
        files.rename(directory, temporary, directory, name, RENAME_EXCL)
        MacFiles.sync(directory)
        MacFiles.sync(admin)
        verify_directory_binding(root, admin, directory)
        return {"record": name}


def group_tip(root, observed=None):
    with ExitStack() as stack:
        try:
            admin, directory = receipt_directory(stack, root)
        except FileNotFoundError:
            # The helper verifies root Git administration before opening the
            # optional receipt directory. A preview must never create it.
            need(not os.path.lexists(root / ".git" / RECEIPTS), "the recovery receipt directory changed")
            need(observed is None, "no published submodule receipt exists")
            return {"tip": "", "available": MAX_ENTRIES, "chain_available": MAX_CHAIN_STEPS, "chain_limit": MAX_CHAIN_STEPS}
        fcntl.flock(directory, fcntl.LOCK_SH | fcntl.LOCK_NB)
        count, names = records(directory)
        tip = max(names)[1] if names else ""
        chain = read_chain(directory, tip, root) if tip else []
        if observed is not None:
            need(chain, "no published submodule receipt exists")
            latest_plan = chain[0][1]["plan"]
            actual = observed["entries"]
            latest_index = pending_index(latest_plan["entries"])
            need(latest_index is not None and len(latest_plan["entries"]) == len(actual) and
                 observed == with_steps(latest_plan, {latest_index: actual[latest_index]}),
                 "the current group changed outside its recorded step")
            for position, (_, receipt) in enumerate(chain):
                rows = receipt["plan"]["entries"]
                index = pending_index(rows)
                need(index is not None and len(rows) == len(actual), "the group checkout paths changed")
                before, after = rows[index], actual[index]
                if position == 0 and before == after:
                    continue
                need(matches_completed_step(before, after), "the current group no longer proves its recorded progress")
                verify_completed_group_step(stack, root, before, after)
        verify_directory_binding(root, admin, directory)
        return {"tip": tip, "available": MAX_ENTRIES - count,
                "chain_available": MAX_CHAIN_STEPS - len(chain), "chain_limit": MAX_CHAIN_STEPS}


def latest(root):
    with ExitStack() as stack:
        admin, directory = receipt_directory(stack, root)
        _, names = records(directory)
        need(names, "no published submodule receipt exists")
        _, name = max(names)
        chain = read_chain(directory, name, root)
        verify_directory_binding(root, admin, directory)
        return {"record": name, "plan": chain[0][1]["plan"],
                "chain": [identifier for identifier, _ in reversed(chain)]}


def recovery_repository(stack, root, record):
    checkout, admin = (Path(record[key]) for key in ("checkout", "administration"))
    need(checkout == root or root in checkout.parents, "receipt checkout escapes the project")
    modules = root / ".git/modules"
    need(admin == root / ".git" if checkout == root else modules in admin.parents,
         "partial recovery requires Git-managed submodule administration")
    checkout_fd = owned_directory(stack, checkout)
    admin_fd = owned_directory(stack, admin)
    need(os.fstat(admin_fd).st_mode & (stat.S_IWGRP | stat.S_IWOTH) == 0, "Git administration must be private")
    for path_name, descriptor in (("checkout", checkout_fd), ("administration", admin_fd)):
        info = os.fstat(descriptor)
        need(record[f"{path_name}_identity"] == f"{info.st_dev}:{info.st_ino}", "repository identity changed")
    for unsupported in ("commondir", "worktrees", "shallow", "index.sparse",
                        "objects/info/alternates", "objects/info/http-alternates",
                        "MERGE_HEAD", "CHERRY_PICK_HEAD", "REVERT_HEAD", "rebase-apply", "rebase-merge"):
        need(not os.path.lexists(admin / unsupported), "unsupported repository metadata for partial recovery")
    expected = f"{checkout}\n{admin}\n{admin}\n".encode()
    need(git(checkout, None, "rev-parse", "--show-toplevel", "--absolute-git-dir",
             "--path-format=absolute", "--git-common-dir") == expected, "submodule checkout registration changed")
    return checkout, admin, admin_fd


def plain_tree(checkout, admin, commit):
    tree = git(checkout, admin, "ls-tree", "-rz", "--full-tree", commit, limit=64 * 1024)
    rows = tree.rstrip(b"\0").split(b"\0")
    need(1 <= len(rows) <= 128 and tree.endswith(b"\0"), "target tree exceeds partial recovery bounds")
    entries = {}
    for row in rows:
        info, raw_path = row.split(b"\t", 1)
        mode, kind, oid = info.split()
        parts = raw_path.decode("utf-8").split("/")
        need(len(parts) <= 8 and all(leaf_name(part, allow_leading_underscore=True) for part in parts) and
             mode == b"100644" and kind == b"blob" and OID.fullmatch(oid.decode()) and len(oid) == len(commit),
             "tree includes an unsupported file type or path")
        entries[raw_path] = oid
    return entries


def verify_tree_spellings(*trees):
    spellings = {}
    for tree in trees:
        for path in tree:
            names = path.decode("utf-8").split("/")
            for depth in range(1, len(names) + 1):
                prefix = "/".join(names[:depth])
                folded = folded_spelling(prefix)
                need(spellings.setdefault(folded, prefix) == prefix,
                     "checkout has an ambiguous case or Unicode path spelling")


def read_index_entries(checkout, admin, *, index=None):
    stage = git(checkout, admin, "ls-files", "--stage", "-z", limit=64 * 1024, index=index)
    actual = {}
    for row in stage.split(b"\0")[:-1]:
        entry, path = row.split(b"\t", 1)
        need(path not in actual, "Git index contains unresolved entries")
        actual[path] = entry
    flags = git(checkout, admin, "ls-files", "-v", "-z", limit=64 * 1024, index=index)
    need(set(flags.split(b"\0")[:-1]) == {b"H " + path for path in actual},
         "Git index contains hidden or skipped entries")
    return actual


def stage_zero(entries):
    return {path: b"100644 " + oid + b" 0" for path, oid in entries.items()}


def verify_index(checkout, admin, expected, *, index=None):
    need(read_index_entries(checkout, admin, index=index) == stage_zero(expected),
         "Git index does not contain the complete expected tree")


def verify_mixed_index(checkout, admin, before, after, *, require_mixed=True):
    old, new = stage_zero(before), stage_zero(after)
    actual = read_index_entries(checkout, admin)
    paths = old.keys() | new.keys()
    need(actual.keys() <= paths and all(actual.get(path) in (old.get(path), new.get(path)) for path in paths),
         "Git index contains an entry or absence outside the two recorded trees")
    if require_mixed:
        need(actual != old and actual != new, "Git index does not need mixed-index recovery")
    # ls-files -v omits the intent-to-add flag. Check the raw printed entry
    # flags too before replacing any stage-zero choices.
    details = git(checkout, admin, "ls-files", "--debug", "-z", limit=128 * 1024)
    need(details.count(b"\tflags: ") == len(actual) == details.count(b"\tflags: 0\n"),
         "Git index contains intent-to-add or other extended entry flags")
    return actual


def verify_file_recovery_index(stack, checkout, admin, admin_fd, before, after, index_bytes, oid_length, *,
                               replacement=None, rebuild_from_commit=None):
    """Resolve any shared index in private Git storage without refreshing its live mtime."""
    shared_names = [name for name in os.listdir(admin_fd)
                    if re.fullmatch(rf"sharedindex\.[0-9a-f]{{{oid_length}}}", name)]
    if not shared_names:
        return verify_mixed_index(checkout, admin, before, after, require_mixed=False), {}, None
    probe_admin = new_probe_index(stack).parent
    algorithm = "sha1" if oid_length == 40 else "sha256"
    git(checkout, None, "init", "--quiet", "--bare", "--template=", f"--object-format={algorithm}", str(probe_admin))
    (probe_admin / "index").write_bytes(index_bytes)
    try:
        shared_path = git(checkout, probe_admin, "rev-parse", "--shared-index-path").strip()
    except Refused:
        # Git cannot resolve a split index until its shared base is copied.
        pass
    else:
        need(not shared_path, "Git used a shared index outside the recovery copy")
        return verify_mixed_index(checkout, probe_admin, before, after, require_mixed=False), {}, None
    need(len(shared_names) <= 8, "too many possible shared indexes for file recovery")
    fingerprints = {}
    remaining = 16_777_216
    for name in shared_names:
        data, fingerprints[name] = owned_file(admin_fd, name, limit=remaining)
        remaining -= len(data)
        (probe_admin / name).write_bytes(data)
    active_path = git(checkout, probe_admin, "rev-parse", "--shared-index-path").strip()
    need(active_path, "Git did not identify the shared index for file recovery")
    active = (checkout / os.fsdecode(active_path)).resolve()
    need(active.parent == probe_admin and active.name in fingerprints, "Git reported an unknown shared index")
    contents = active.read_bytes()
    width = oid_length // 2
    need(contents[-width:].hex() == active.name.removeprefix("sharedindex.") and
         hashlib.new(algorithm, contents[:-width]).digest() == contents[-width:],
         "shared index name or bytes do not match its Git checksum")
    entries = read_index_entries(checkout, probe_admin)
    # Git may show split-base bookkeeping flags until its private copy is
    # materialized. Verify the full index using the same entry and flag guards.
    git(checkout, probe_admin, "-c", "core.splitIndex=false", "update-index", "--no-split-index")
    staged = verify_mixed_index(checkout, probe_admin, before, after, require_mixed=False)
    need(staged == entries, "materializing the shared index changed its stage-zero entries")
    prepared = None
    if replacement is not None and (rebuild_from_commit is not None or staged != stage_zero(replacement)):
        # Only a delta against this exact already-published shard can be
        # installed atomically by replacing the ordinary Git index lock.
        base = staged
        if rebuild_from_commit is None:
            (probe_admin / "index").write_bytes(index_bytes)
        else:
            # Rewind must be able to rebuild the exact raw index without
            # relying on the existing delta or on the interrupted primary.
            base_tree = plain_tree(checkout, admin, rebuild_from_commit)
            verify_tree_spellings(replacement, base_tree)
            (probe_admin / "index").write_bytes(contents)
            base = verify_mixed_index(checkout, probe_admin, base_tree, base_tree, require_mixed=False)
            need(base == stage_zero(base_tree), "the shared base is not the complete recorded target tree")
            git(checkout, probe_admin, "-c", "splitIndex.sharedIndexExpire=never", "update-index", "--split-index")
        removed = b"".join(b"0 " + b"0" * oid_length + b"\t" + path + b"\0"
                           for path in sorted(base.keys() - replacement.keys()))
        updated = b"".join(b"100644 " + oid + b"\t" + path + b"\0"
                           for path, oid in sorted(replacement.items()) if base.get(path) != b"100644 " + oid + b" 0")
        git(checkout, probe_admin, "-c", "core.splitIndex=true", "-c", "splitIndex.maxPercentChange=100",
            "-c", "splitIndex.sharedIndexExpire=never", "update-index", "-z", "--index-info",
            input_data=removed + updated)
        proposed = git(checkout, probe_admin, "rev-parse", "--shared-index-path").strip()
        need(proposed and (checkout / os.fsdecode(proposed)).resolve() == active and active.read_bytes() == contents,
             "Git requires a new shared index to represent this staging")
        prepared, _ = owned_file(owned_directory(stack, probe_admin), "index", limit=16_777_216)
        git(checkout, probe_admin, "-c", "core.splitIndex=false", "update-index", "--no-split-index")
        verify_mixed_index(checkout, probe_admin, replacement, replacement, require_mixed=False)
    return staged, {active.name: fingerprints[active.name]}, prepared


def find_recorded_shared_index(stack, checkout, admin_fd, before, after, primary, oid_length):
    """Find an exact content-addressed base for the untouched split delta."""
    algorithm = "sha1" if oid_length == 40 else "sha256"
    width = oid_length // 2
    for tree in (before, after):
        probe = new_probe_index(stack).parent
        git(checkout, None, "init", "--quiet", "--bare", "--template=", f"--object-format={algorithm}", str(probe))
        rows = b"".join(b"100644 " + tree[path] + b"\t" + path + b"\0" for path in sorted(tree))
        git(checkout, probe, "-c", "index.version=2", "update-index", "-z", "--index-info", input_data=rows)
        git(checkout, probe, "-c", "splitIndex.sharedIndexExpire=never", "update-index", "--split-index")
        shards = tuple(probe.glob("sharedindex.*"))
        need(len(shards) == 1, "Git did not generate one deterministic shared index")
        shard, = shards
        name = shard.name
        contents, _ = owned_file(owned_directory(stack, probe), name, limit=16_777_216)
        need(contents[-width:].hex() == name.removeprefix("sharedindex.") and
             hashlib.new(algorithm, contents[:-width]).digest() == contents[-width:],
             "generated shared index name or checksum differs")
        (probe / "index").write_bytes(primary)
        try:
            active = git(checkout, probe, "rev-parse", "--shared-index-path").strip()
        except Refused:
            continue
        need(active and (checkout / os.fsdecode(active)).resolve() == shard,
             "the primary index does not point to a deterministic recorded shared index")
        need(absent(admin_fd, name), "the referenced shared index is already present")
        observed = read_index_entries(checkout, probe)
        git(checkout, probe, "-c", "core.splitIndex=false", "update-index", "--no-split-index")
        verified = verify_mixed_index(checkout, probe, before, after, require_mixed=False)
        need(observed == verified, "materializing the recovered split index changed its stage-zero entries")
        verify_nonoverlapping_tree_paths(verified, {})
        return name, contents, len(verified)
    raise Refused("the missing shared index is not an exact deterministic base of either recorded tree")


def inspect_shared_index_backup(stack, root, backup, oid_length):
    canonical(backup)
    root_stat = root.lstat()
    need(not any(os.path.samestat(root_stat, path.lstat()) for path in backup.parents),
         "the backup must be outside the project checkout")
    need(re.fullmatch(rf"sharedindex\.[0-9a-f]{{{oid_length}}}", backup.name),
         "the backup must retain its exact sharedindex.<Git checksum> filename")
    source = owned_directory(stack, backup.parent, private=True)
    need(exact_spelling(os.listdir(source), backup.name), "the shared index backup filename is missing or aliased")
    contents, fingerprint = owned_file(source, backup.name, limit=16_777_216)
    width = oid_length // 2
    algorithm = "sha1" if oid_length == 40 else "sha256"
    need(contents.startswith(b"DIRC") and len(contents) >= 12 + width and
         contents[-width:].hex() == backup.name.removeprefix("sharedindex.") and
         hashlib.new(algorithm, contents[:-width]).digest() == contents[-width:],
         "the shared index backup bytes do not match the Git checksum in its filename")
    witness = [str(backup), identity(os.fstat(source)), fingerprint]
    return contents, witness


def verify_shared_index_backup(stack, checkout, admin_fd, before, after, primary, oid_length, name, contents):
    need(absent(admin_fd, name), "the referenced shared index is already present")
    algorithm = "sha1" if oid_length == 40 else "sha256"
    probe = new_probe_index(stack).parent
    git(checkout, None, "init", "--quiet", "--bare", "--template=", f"--object-format={algorithm}", str(probe))
    (probe / "index").write_bytes(contents)
    need(not git(checkout, probe, "rev-parse", "--shared-index-path").strip(),
         "the backup must contain a standalone shared Git index")
    verify_mixed_index(checkout, probe, before, after, require_mixed=False)
    (probe / name).write_bytes(contents)
    (probe / "index").write_bytes(primary)
    try:
        active = git(checkout, probe, "rev-parse", "--shared-index-path").strip()
    except Refused as error:
        raise Refused("the primary Git index does not reference this exact backup shard") from error
    need(active and (checkout / os.fsdecode(active)).resolve() == probe / name,
         "the primary Git index does not reference this exact backup shard")
    observed = read_index_entries(checkout, probe)
    git(checkout, probe, "-c", "core.splitIndex=false", "update-index", "--no-split-index")
    verified = verify_mixed_index(checkout, probe, before, after, require_mixed=False)
    need(observed == verified, "materializing the recovered split index changed its stage-zero entries")
    verify_nonoverlapping_tree_paths(verified, {})
    return len(verified)


def verify_worktree(stack, checkout, admin, expected, *, index=None, alternate=None, missing=(), reserved=0,
                    structural_roots=None, parent_identities=None, absent_structural=(), partial_structural=False):
    paths = expected.keys() if alternate is None else expected.keys() | alternate.keys()
    if index is not None or paths == expected.keys() and (alternate is None or paths == alternate.keys()):
        need(not git(checkout, admin, "ls-files", "--others", "-z", index=index), "submodule contains untracked files")
    remaining = 8 * 1024 * 1024 - reserved
    parents = {checkout: owned_directory(stack, checkout)}
    names = {}
    captured = {}
    directories = set()

    def has_name(directory, name):
        if directory not in names:
            names[directory] = os.listdir(parents[directory])
        return exact_spelling(names[directory], name)

    hidden_slots = set(absent_structural) | {path for root in absent_structural for path in structural_roots[root]}
    for root in absent_structural:
        need(not os.path.lexists(checkout / root.decode()), "a missing structural slot now exists")
    for raw_path in sorted(paths):
        if raw_path in hidden_slots:
            continue
        oid = expected.get(raw_path)
        other = alternate.get(raw_path) if alternate is not None else oid
        relative = Path(raw_path.decode())
        if raw_path in missing:
            need(not os.path.lexists(checkout / relative), "a missing target path now exists")
            continue
        if not os.path.lexists(checkout / relative):
            need(oid is None or other is None, "working file is absent from both recorded versions")
            captured[raw_path.decode()] = ("original" if oid is None else "target", None, None)
            continue
        parent = checkout
        for component in relative.parts[:-1]:
            child = parent / component
            if child not in parents:
                need(has_name(parent, component), "directory spelling differs from the expected tree")
                parents[child] = owned_directory(stack, child)
            parent = child
        need(has_name(parent, relative.name), "file spelling differs from the expected tree")
        if structural_roots and raw_path in structural_roots:
            info = os.stat(relative.name, dir_fd=parents[parent], follow_symlinks=False)
            if stat.S_ISDIR(info.st_mode):
                # This name is absent as a blob on the directory side. The
                # descendants must prove the complete recorded directory below.
                side = "original" if oid is None else "target"
                captured[relative.as_posix()] = (side, None, None)
                directories.add(raw_path)
                continue
        data, file = owned_file(parents[parent], relative.name, limit=min(1_048_576, remaining))
        need(file[3] & 0o111 == 0, "tracked file mode differs")
        digest = hashlib.new("sha1" if len(oid or other) == 40 else "sha256")
        digest.update(f"blob {len(data)}\0".encode())
        digest.update(data)
        actual = digest.hexdigest().encode()
        need(actual in (oid, other), "submodule file bytes differ from the recorded trees")
        if alternate is not None:
            side = "shared" if oid == other else "original" if actual == oid else "target"
            captured[raw_path.decode()] = (side, data, file)
        remaining -= len(data)
    if structural_roots:
        for root, descendants in structural_roots.items():
            if root in absent_structural:
                continue
            file_present = captured[root.decode()][1] is not None
            need(root in directories or file_present, "a recorded file or directory is absent")
            need(all((captured.get(path.decode(), (None, None))[1] is not None) == (root in directories)
                     or (partial_structural and root in directories and alternate is not None and
                         root not in alternate and path in missing and path in alternate)
                     for path in descendants),
                 "a recorded file or directory is incomplete")
    if parent_identities is not None:
        for path, descriptor in parents.items():
            info = os.fstat(descriptor)
            need(os.path.samestat(info, path.lstat()), "a verified working directory changed identity")
            parent_identities[path.relative_to(checkout).as_posix()] = identity(info)
    return captured


def new_probe_index(stack):
    temporary = Path(stack.enter_context(tempfile.TemporaryDirectory(prefix="godot-submodule-index-"))).resolve()
    return temporary / "index"


def replacement_index(stack, checkout, admin, commit, expected):
    index = new_probe_index(stack)
    git(checkout, admin, "-c", "core.splitIndex=false", "-c", "index.sparse=false", "read-tree", commit, index=index)
    verify_index(checkout, admin, expected, index=index)
    return index


def overlapping_tree_paths(before, after):
    paths = before.keys() | after.keys()
    roots = {}
    for path in paths:
        components = path.split(b"/")
        for depth in range(1, len(components)):
            parent = b"/".join(components[:depth])
            if parent in paths:
                roots.setdefault(parent, set()).add(path)
    return roots


def verify_nonoverlapping_tree_paths(before, after):
    need(not overlapping_tree_paths(before, after), "mixed trees contain overlapping file and directory paths")


def capture_mixed_recovery_paths(stack, checkout, admin, before, after, probe, *, missing=()):
    # A destination-only index would misclassify a verified source-only file as
    # untracked. Build an isolated index of the observed paths in that case.
    source_only = before.keys() - after.keys()
    if any(os.path.lexists(checkout / path.decode()) for path in source_only):
        captured, _ = mixed_worktree_snapshot(stack, checkout, admin, before, after, missing=missing)
        exclusive = after.keys() - before.keys()
    else:
        verify_nonoverlapping_tree_paths(before, after)
        captured = verify_worktree(stack, checkout, admin, before, index=probe, alternate=after, missing=missing)
        exclusive = before.keys() ^ after.keys()
    need(all(captured[path.decode()][0] == "target" for path in exclusive - set(missing)),
         "working additions or deletions changed outside the recovery plan")
    return captured


def mixed_worktree_snapshot(stack, checkout, admin, before, after, *, missing=(), structural_roots=None,
                            parent_identities=None, absent_structural=(), partial_structural=False):
    if structural_roots is None:
        verify_nonoverlapping_tree_paths(before, after)
    captured = verify_worktree(stack, checkout, admin, before, alternate=after, missing=missing,
                               structural_roots=structural_roots, parent_identities=parent_identities,
                               absent_structural=absent_structural, partial_structural=partial_structural)
    if before.keys() == after.keys():
        return captured, None
    index = new_probe_index(stack)
    options = ("-c", "core.splitIndex=false", "-c", "index.sparse=false")
    git(checkout, admin, *options, "read-tree", "--empty", index=index)
    observed = {raw: (after if side == "target" else before)[raw]
                for path, (side, data, _) in captured.items() if data is not None
                for raw in (path.encode(),)}
    rows = b"".join(b"100644 " + oid + b"\t" + path + b"\0" for path, oid in observed.items())
    if rows:
        git(checkout, admin, *options, "update-index", "-z", "--index-info", index=index, input_data=rows)
    verify_index(checkout, admin, observed, index=index)
    checked_parents = {} if parent_identities is not None else None
    need(verify_worktree(stack, checkout, admin, before, index=index, alternate=after, missing=missing,
                         structural_roots=structural_roots, parent_identities=checked_parents,
                         absent_structural=absent_structural, partial_structural=partial_structural) == captured
         and checked_parents == parent_identities,
         "the observed mixed files changed while building an isolated index")
    return captured, index


def hold_index_lock(stack, admin_fd):
    lock = os.open("index.lock", os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=admin_fd)
    stack.callback(os.close, lock)
    identity = os.fstat(lock)

    def still_owned():
        try:
            return os.path.samestat(identity, os.stat("index.lock", dir_fd=admin_fd, follow_symlinks=False))
        except FileNotFoundError:
            return False

    def release():
        if still_owned():
            os.unlink("index.lock", dir_fd=admin_fd)

    stack.callback(release)
    return lock, still_owned


def verify_restored_step(stack, root, before, observed):
    if before == observed:
        return
    old, current = before["checkout"], observed["checkout"]
    need(observed == {**before, "checkout": current} and current == {
        **old, "metadata": {**old["metadata"], "index": current["metadata"]["index"]},
    }, "a later submodule no longer matches its confirmed original checkout")
    checkout, admin, descriptor = recovery_repository(stack, root, current)
    for name, digest in current["metadata"].items():
        _, actual = owned_file(descriptor, name, limit=16_777_216 if name == "index" else 1_048_576)
        need(actual[-1] == digest, "a restored checkout changed during rollback inspection")
    need(git(checkout, admin, "rev-parse", "--verify", "HEAD^{commit}").strip().decode() == before["current"],
         "a restored checkout moved")
    logs = owned_directory(stack, admin / "logs")
    history, _ = owned_file(logs, "HEAD", limit=1_048_576)
    entries = history.splitlines()
    original, target = before["current"], before["target"]
    need(history.endswith(b"\n") and len(entries) >= 2 and
         entries[-2].startswith(f"{original} {target} ".encode()) and
         entries[-1].startswith(f"{target} {original} ".encode()),
         "a later submodule lacks the exact reverse checkout transition")


def verify_completed_group_step(stack, root, recorded, observed):
    checkout, admin, admin_fd = recovery_repository(stack, root, observed["checkout"])
    for name, digest in observed["checkout"]["metadata"].items():
        _, current = owned_file(admin_fd, name, limit=16_777_216 if name == "index" else 1_048_576)
        need(current[-1] == digest, "a completed submodule changed during group inspection")
    for lock in ("HEAD.lock", "index.lock", "config.lock"):
        need(absent(admin_fd, lock), "a recorded submodule has a competing Git lock")
    logs = owned_directory(stack, admin / "logs")
    history, _ = owned_file(logs, "HEAD", limit=1_048_576)
    original, target = (recorded[key].encode() for key in ("current", "target"))
    transition, _, message = history[:-1].rsplit(b"\n", 1)[-1].partition(b"\t")
    prefix = b"checkout: moving from "
    suffix = b" to " + target
    need(history.endswith(b"\n") and transition.startswith(original + b" " + target + b" ") and
         message.startswith(prefix) and message.endswith(suffix),
         "a completed submodule lacks its verified native checkout transition")
    previous = message[len(prefix):-len(suffix)]
    if previous == original:
        before_head = original + b"\n"
    else:
        branch = git(checkout, admin, "check-ref-format", "--branch", previous.decode()).strip()
        need(branch == previous, "the recorded original branch is not exact")
        reference = "refs/heads/" + previous.decode()
        git(checkout, admin, "symbolic-ref", "--quiet", "--no-recurse", reference, status=1)
        need(git(checkout, admin, "rev-parse", "--verify", reference).strip() == original,
             "the recorded original branch moved")
        before_head = b"ref: " + reference.encode() + b"\n"
    need(hashlib.sha256(before_head).hexdigest() == recorded["checkout"]["metadata"]["HEAD"],
         "the completed submodule no longer proves the recorded original HEAD")


def group_rollback(root, observed, *, all_steps=False):
    with ExitStack() as stack:
        admin, directory = receipt_directory(stack, root)
        _, names = records(directory)
        need(names, "no published submodule receipt exists")
        tip = max(names)[1]
        chain = read_chain(directory, tip, root)
        need(len(chain) > 1, "no recorded submodule group exists")
        restored = {}
        steps = []
        next_step = {}
        for identifier, receipt in chain:
            plan = receipt["plan"]
            rows = plan["entries"]
            current = observed["entries"]
            index = pending_index(rows)
            need(index is not None and len(rows) == len(current), "the group checkout paths changed")
            before, actual = rows[index], current[index]
            if matches_completed_step(before, actual):
                need(observed == with_steps(plan, {**restored, index: actual}),
                     "a submodule outside the verified reverse progression changed")
                if not all_steps:
                    verify_directory_binding(root, admin, directory)
                    return {"state": "ready", "tip": tip, "record": identifier, "plan": plan, "entry": before}
                verify_completed_group_step(stack, root, before, actual)
                if not steps:
                    next_step = {"record": identifier, "plan": plan, "entry": before}
                steps.append({"record": identifier, "path": before["path"],
                              "from": before["target"], "to": before["current"]})
                # Project only the verified rollback at this position. This is
                # a preview, so the live plan is read again before any step.
                restored[index] = before
                observed = with_steps(plan, restored)
            else:
                verify_restored_step(stack, root, before, actual)
                restored[index] = actual
        need(observed == with_steps(chain[-1][1]["plan"], restored),
             "a submodule outside the restored group changed")
        verify_directory_binding(root, admin, directory)
        if all_steps:
            _, current_names = records(directory)
            need(current_names and max(current_names)[1] == tip and read_chain(directory, tip, root) == chain,
                 "the recorded group changed during preview")
            if steps:
                return {"state": "ready", "tip": tip, "steps": steps, **next_step}
        return {"state": "complete", "tip": tip}


def read_git_blob(checkout, admin, oid, limit):
    size = git(checkout, admin, "cat-file", "-s", oid.decode(), limit=32).strip()
    need(size.isdigit() and int(size) <= limit, "recorded blob exceeds the recovery limit")
    data = git(checkout, admin, "cat-file", "blob", oid.decode(), limit=limit)
    digest = hashlib.new("sha1" if len(oid) == 40 else "sha256")
    digest.update(f"blob {len(data)}\0".encode())
    digest.update(data)
    need(digest.hexdigest().encode() == oid, "blob differs from the recorded object ID")
    return data


def prepare_missing_file(stack, admin_fd, data):
    name = "kotlin-submodule-file-" + secrets.token_hex(16)
    descriptor = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=admin_fd)
    identity = os.fstat(descriptor)

    def remove_preparation():
        try:
            if os.path.samestat(identity, os.stat(name, dir_fd=admin_fd, follow_symlinks=False)):
                os.unlink(name, dir_fd=admin_fd)
        except FileNotFoundError:
            pass

    stack.callback(remove_preparation)
    with os.fdopen(descriptor, "wb") as output:
        need(output.write(data) == len(data), "could not prepare the complete recovered file")
        output.flush()
        os.fchmod(output.fileno(), 0o644)
        MacFiles.sync(output.fileno())
    return name, identity


def read_finish_index_custody(stack, admin, admin_fd, archive, name, old_digest, target_digest):
    if absent(admin_fd, archive):
        return None, None
    directory = owned_directory(stack, admin / archive, private=True)
    need(exact_spelling(os.listdir(admin_fd), archive) and set(os.listdir(directory)) == {"record.json", "original-index"},
         "the completed-index custody directory contains unrelated files")
    raw, record_file = owned_file(directory, "record.json", limit=4096)
    retained_bytes, retained_file = owned_file(directory, "original-index", limit=16_777_216)
    record = json.loads(raw, object_pairs_hook=unique_keys)
    need(isinstance(record, dict) and set(record) == {"schema", "receipt", "original", "target"} and
         record["schema"] == FINISH_INDEX_SCHEMA and record["receipt"] == name and
         record["target"] == target_digest and isinstance(record["original"], list) and
         len(record["original"]) == 6 and all(type(value) is int and value >= 0 for value in record["original"][:5]) and
         record["original"][4:] == retained_file[4:] and
         retained_file[-1] == old_digest and
         all(stat.S_IMODE(item[3]) == 0o600 for item in (record_file, retained_file)) and
         os.path.samestat(os.fstat(directory), os.stat(archive, dir_fd=admin_fd, follow_symlinks=False)),
         "the completed-index custody does not match the recorded original index or target")
    return ({"original": record["original"], "directory": identity(os.fstat(directory)),
             "record": record_file, "retained": retained_file}, retained_bytes)


def save_finish_index_custody(admin, admin_fd, archive, record, original_bytes):
    temporary = "kotlin-submodule-finish-preparing-" + secrets.token_hex(16)
    os.mkdir(temporary, mode=0o700, dir_fd=admin_fd)
    with ExitStack() as stack:
        directory = owned_directory(stack, admin / temporary, private=True)
        for name, data in (("original-index", original_bytes),
                           ("record.json", json.dumps(record, sort_keys=True).encode())):
            descriptor = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=directory)
            with os.fdopen(descriptor, "wb") as output:
                need(output.write(data) == len(data), "could not retain the complete original index")
                output.flush()
                MacFiles.sync(output.fileno())
        MacFiles.sync(directory)
        need(os.path.samestat(os.fstat(directory), os.stat(temporary, dir_fd=admin_fd, follow_symlinks=False)),
             "original index custody preparation moved")
        MacFiles().rename(admin_fd, temporary, admin_fd, archive, RENAME_EXCL)
        MacFiles.sync(admin_fd)


def transition_verified_checkout(stack, checkout, admin, admin_fd, name, entry, index_bytes, current, expected,
                                 verify_context, index_lock, owns_lock, transaction, *, restore, previous, history):
    original, target = entry["current"], entry["target"]
    before, after = (plain_tree(checkout, admin, revision) for revision in (original, target))
    verify_tree_spellings(before, after)
    need(before != after, "this checkout does not require an index transition")
    rows, split, _ = verify_file_recovery_index(stack, checkout, admin, admin_fd, before, after, index_bytes, len(original))
    need(not split, "whole-step recovery requires a regular non-split Git index")
    probe = replacement_index(stack, checkout, admin, target, after)
    target_bytes, target_file = owned_file(owned_directory(stack, probe.parent), probe.name, limit=16_777_216)
    destination = original if restore else target
    tree = before if restore else after
    if restore:
        probe = replacement_index(stack, checkout, admin, destination, tree)
    old_digest = entry["checkout"]["metadata"]["index"]
    archive = FINISH_INDEX_DIRECTORY + name

    def read_custody():
        with ExitStack() as verified:
            return read_finish_index_custody(verified, admin, admin_fd, archive, name, old_digest, target_file[-1])

    def worktree():
        parents = {}
        with ExitStack() as observed:
            captured = verify_worktree(observed, checkout, admin, tree, index=probe, alternate=tree,
                                       parent_identities=parents)
        return [parents, {name: fingerprint for name, (_, _, fingerprint) in captured.items()}]

    custody, original_bytes = read_custody()
    staged_target = rows == stage_zero(after) and index_bytes == target_bytes
    staged_original = rows == stage_zero(before) and current[-1] == old_digest
    staged = staged_original if restore else staged_target
    head_moves = previous != destination
    if restore:
        need(custody is not None, "the interrupted step has no verified original index custody")
        need(staged_target or (staged_original and index_bytes == original_bytes),
             "the live index differs from both verified whole-step versions")
        need(not staged or head_moves, "the original index and detached HEAD are already restored")
    elif staged:
        need(custody is not None, "the staged target has no verified whole-step index custody")
    else:
        need(staged_original and
             (custody is None or current == custody["original"]), "the Git index is not the recorded whole-step preimage")
    desired_bytes = original_bytes if restore else target_bytes
    observed_worktree = worktree()
    token_input = [name, previous, destination, current, target_file[-1], observed_worktree, custody, history]
    token = hashlib.sha256(json.dumps(token_input, sort_keys=True).encode()).hexdigest()
    report = {"state": "ready", "index": token, "entries": len(tree), "staged": staged, "head_moves": head_moves,
              "archive": str(admin / archive / "original-index")}

    def check_live(index_fingerprint, archive_snapshot):
        verify_context()
        need(owned_file(admin_fd, "index", limit=16_777_216)[1] == index_fingerprint and
             read_custody()[0] == archive_snapshot and worktree() == observed_worktree,
             "the index, custody or verified working files changed after confirmation opened")

    check_live(current, custody)
    if expected is None:
        return report
    need(expected == token and owns_lock(), "the index, custody or verified working files changed after confirmation opened")
    if not staged:
        if custody is None:
            save_finish_index_custody(admin, admin_fd, archive,
                                      {"schema": FINISH_INDEX_SCHEMA, "receipt": name,
                                       "original": current, "target": target_file[-1]}, index_bytes)
            custody, _ = read_custody()
            need(custody is not None and custody["original"] == current, "the original index custody changed")
        with os.fdopen(os.dup(index_lock), "wb") as output:
            need(output.write(desired_bytes) == len(desired_bytes), "could not prepare the complete recorded index")
            output.flush()
            MacFiles.sync(output.fileno())
        prepared, prepared_file = owned_file(admin_fd, "index.lock", limit=16_777_216)
        check_live(current, custody)
        need(prepared == desired_bytes and owns_lock() and
             owned_file(admin_fd, "index.lock", limit=16_777_216)[1] == prepared_file,
             "the prepared index lock changed before staging")
        os.replace("index.lock", "index", src_dir_fd=admin_fd, dst_dir_fd=admin_fd)
        try:
            MacFiles.sync(admin_fd)
            _, owns_lock = hold_index_lock(stack, admin_fd)
            current = prepared_file
            check_live(current, custody)
        except (OSError, Refused) as error:
            unmoved = "target" if previous == target else "original"
            raise Refused(f"The index has been staged. HEAD stayed at the {unmoved} commit. "
                          f"Inspect the exact recovery receipt before resuming. {error}") from error
    need(owns_lock(), "the index lock changed before verifying detached HEAD")
    if head_moves:
        transaction.publish()
    else:
        transaction.release()
    need(owned_file(admin_fd, "HEAD", limit=1024)[0] == (destination + "\n").encode() and
         owned_file(admin_fd, "index", limit=16_777_216)[1] == current and read_custody()[0] == custody and
         worktree() == observed_worktree, "verify the published detached HEAD and index before continuing")
    return {**report, "state": "whole-checkout-restored" if restore else "whole-checkout-finished"}


def outer_missing_parent(checkout, name):
    return next((parent.as_posix() for parent in reversed(Path(name).parents)
                 if parent != Path(".") and not os.path.lexists(checkout / parent)), None)


def independent_recovery_entries(entries, retained_slots=()):
    destinations = set(entries)
    parents = {path.rpartition("/")[0] for path in destinations}
    if not 2 <= len(parents) <= MAX_SHARED_ORDINARY_PARENTS or not all(parents):
        return False
    # Existing parents can nest. A publication must never occupy a parent
    # required by another destination in the same captured plan.
    if any(parent == path or parent.startswith(path + "/") for path in destinations for parent in parents):
        return False
    return outside_retained_slots(parents, retained_slots)


def outside_retained_slots(paths, retained_slots):
    return all(path != root and not path.startswith(root + "/") and not root.startswith(path + "/")
               for path in paths for root in retained_slots)


def missing_directory_plan(checkout, missing, paths, *, allow_no_directories=False, grouped=False, structural_files=(),
                           allow_single_loose_parent=False, structural_anchors=(), allow_shared_ordinary_parents=False,
                           allow_expanded_ordinary_roots=False):
    limit = MAX_GROUPED_MISSING_FILES if grouped else MAX_MISSING_FILES
    if grouped and allow_expanded_ordinary_roots:
        limit = MAX_EXPANDED_ORDINARY_FILES
    need(1 <= len(missing) <= limit, f"directory recovery requires between 1 and {limit} missing files")
    roots = {}
    loose = []
    for raw in sorted(missing):
        name = raw.decode()
        # The topmost absent parent is the only root that can be published.
        root = outer_missing_parent(checkout, name)
        if root is None:
            loose.append(name)
        else:
            roots.setdefault(root, set()).add(raw)
    need(bool(roots) or allow_no_directories, "the missing target files have no absent directory root")
    if len(missing) > MAX_GROUPED_MISSING_FILES:
        # Every expanded publication is one whole subtree. Other plans keep
        # their earlier limits, including loose leaves and structural slots.
        parents = {name.rpartition("/")[0] for name in roots}
        need(not loose and len(roots) == len(parents) and 3 <= len(parents) <= MAX_SHARED_ORDINARY_PARENTS and
             independent_recovery_entries(roots) and (len(parents) == 3 or not nested_parents(parents)),
             "expanded recovery requires three or four complete ordinary subtrees under independent existing parents")
    if len(missing) > MAX_MISSING_FILES:
        ordinary_loose = tuple(name for name in loose if name.encode() not in structural_files)
        loose_groups = Counter(name.rpartition("/")[0] for name in ordinary_loose)
        ordinary_roots = roots.keys() - set(structural_anchors)
        # Recovery publishes one absent entry per confirmation. A subtree can
        # share the combined budget with loose files in up to four existing
        # parents, if every absent ordinary root is a direct child of one of
        # those loose-file parents. Their identities and witnesses are checked
        # together against the full captured worktree before any publication.
        shared_parents = (allow_shared_ordinary_parents and ordinary_roots and
                          (len(loose_groups) == 1 and all(loose_groups) or
                           independent_recovery_entries((*ordinary_roots, *ordinary_loose))) and
                          all(root.rpartition("/")[0] in loose_groups for root in ordinary_roots))
        single_loose_parent = (allow_single_loose_parent and not ordinary_roots and
                               len(loose_groups) == 1 and all(loose_groups))
        need(all(len(files) <= MAX_MISSING_FILES for files in roots.values()) and
             (single_loose_parent or shared_parents or (len(roots) + len(loose_groups) > 1 and
              all(parent and count <= MAX_MISSING_FILES for parent, count in loose_groups.items()))),
             f"grouped directory recovery requires at most {MAX_MISSING_FILES} files per subtree or loose parent")
    for root, files in roots.items():
        prefix = root.encode() + b"/"
        need({path for path in paths if path.startswith(prefix)} == files,
             "a missing directory does not account for all its tracked files")
    return roots, tuple(loose)


def verify_absent_directory_roots(checkout, roots, parents):
    for root in roots:
        with worktree_target(checkout, root, parents, allow_absent=True) as (parent, leaf):
            need(absent(parent, leaf), "a planned missing directory now exists")


def nested_parents(parents):
    return any(parent.startswith(other + "/") for parent in parents for other in parents if parent != other)


def grouped_mixed_exchange_witnesses(opposite, captured, source, destination, *, allow_expanded_ordinary_parents=False):
    limit = MAX_EXPANDED_ORDINARY_FILES if allow_expanded_ordinary_parents else MAX_GROUPED_MIXED_FILE_EXCHANGES
    if not MAX_MIXED_FILE_EXCHANGES < len(opposite) <= limit:
        return ()
    # A source-only path can be retained like an exchange when the exact
    # observed file was verified against the recorded source tree.
    if any(path.encode() not in source or captured[path][0] != "original" for path in opposite):
        return ()
    groups = Counter(path.rpartition("/")[0] for path in opposite)
    if not all(parent and count <= MAX_MIXED_FILE_EXCHANGES for parent, count in groups.items()):
        return ()
    if len(opposite) > MAX_GROUPED_MIXED_FILE_EXCHANGES:
        # The expanded batch exchanges only tracked leaves shared by both
        # trees, under three or four disjoint existing parents. Source-only paths
        # continue to use the previous bounds.
        if (not 3 <= len(groups) <= MAX_SHARED_ORDINARY_PARENTS or
                any(path.encode() not in destination for path in opposite) or nested_parents(groups)):
            return ()
    witnesses = {}
    for path, (side, content, _) in captured.items():
        parent = path.rpartition("/")[0]
        if side == "shared" and content is not None and parent in groups:
            witnesses.setdefault(parent, path)
    return tuple(witnesses[parent] for parent in sorted(groups)) if groups.keys() <= witnesses.keys() else ()


def prepare_missing_directory(stack, admin, admin_fd, root, data):
    files = MacFiles()
    wrapper = "kotlin-submodule-tree-" + secrets.token_hex(16)
    os.mkdir(wrapper, mode=0o700, dir_fd=admin_fd)
    workspace = owned_directory(stack, admin / wrapper, private=True)
    witness = os.fstat(workspace)

    def remove_empty_wrapper():
        try:
            if not os.listdir(workspace) and os.path.samestat(witness, os.stat(wrapper, dir_fd=admin_fd, follow_symlinks=False)):
                os.rmdir(wrapper, dir_fd=admin_fd)
        except FileNotFoundError:
            pass

    stack.callback(remove_empty_wrapper)
    prepared = "tree"
    manifest = {"parents": {path: None for path in required_parents(tuple(data)) if path == root or path.startswith(root + "/")}}
    stage_directory_tree(files, workspace, prepared, manifest, root)
    directory = os.open(prepared, DIR_FLAGS, dir_fd=workspace)
    stack.callback(os.close, directory)
    for path, content in data.items():
        with worktree_target(directory, path[len(root) + 1:], allow_absent=True) as (parent, leaf):
            new_file(files, parent, leaf, content, mode=0o644)
            files.sync(parent)
    files.sync(workspace)
    return workspace, prepared, manifest


def verify_recovery_directory(scope, directory, leaf, root, manifest, data):
    check_directory_tree(directory, leaf, manifest, root, names=tuple(data))
    opened = os.open(leaf, DIR_FLAGS, dir_fd=directory)
    scope.callback(os.close, opened)
    need(identity(os.fstat(opened)) == manifest["parents"][root], "prepared directory changed identity")
    for path, content in data.items():
        with worktree_target(opened, path[len(root) + 1:]) as (parent, name):
            actual, fingerprint = owned_file(parent, name, limit=len(content))
            need(actual == content and fingerprint[3] & 0o111 == 0, "prepared directory file differs")
    check_directory_tree(directory, leaf, manifest, root, names=tuple(data))


def prepare_file_exchange(stack, admin, admin_fd, data, witness):
    name = EXCHANGE_DIRECTORY + secrets.token_hex(16)
    os.mkdir(name, mode=0o700, dir_fd=admin_fd)
    home = admin / name
    directory = owned_directory(stack, home, private=True)
    fs = MacFiles()
    fingerprint = None
    if data is not None:
        new_file(fs, directory, "retained", data, mode=0o644)
        fingerprint = owned_file(directory, "retained", limit=len(data))[1]
    record = {**witness, "prepared": fingerprint}
    new_file(fs, directory, "record.json", json.dumps(record, indent=2, sort_keys=True).encode() + b"\n")
    fs.sync(directory)
    fs.sync(admin_fd)
    return home, directory, fingerprint


def publish_file_exchange(checkout_fd, path, parents, previous, archive, directory, replacement):
    fs = MacFiles()
    if replacement is None:
        return publish_file_retirement(fs, checkout_fd, path, parents, previous, archive, directory)
    # Keep both slots even if the exchange or its final verification cannot be confirmed.
    kept = f"See retained recovery files at {archive}."
    try:
        with worktree_target(checkout_fd, path, parents) as (parent, name):
            fs.ordinary(parent, name, previous, flush=False)
            fs.ordinary(directory, "retained", replacement, flush=False)
            fs.exchange_path(parent, name, directory, "retained", (previous, replacement))
            published = owned_file(parent, name, limit=1_048_576)[1]
            displaced = owned_file(directory, "retained", limit=1_048_576)[1]
            if published == replacement and displaced != previous:
                fs.ordinary(directory, "retained", displaced, flush=False)
                fs.exchange_path(parent, name, directory, "retained", (published, displaced))
                need(owned_file(parent, name, limit=1_048_576)[1] == displaced and
                     owned_file(directory, "retained", limit=1_048_576)[1] == replacement,
                     "could not verify the reverse exchange")
                raise Refused("the live file changed during exchange; the later file was restored")
            need(published == replacement and displaced == previous, "one of the exchanged files changed")
        with worktree_target(checkout_fd, path, parents) as (parent, name):
            need(owned_file(parent, name, limit=replacement[4])[1] == replacement,
                 "the published target path moved")
    except (OSError, Refused) as error:
        raise Refused(f"{error}. {kept}") from error


def publish_file_retirement(fs, checkout_fd, path, parents, previous, archive, directory):
    try:
        with worktree_target(checkout_fd, path, parents) as (parent, name):
            fs.ordinary(parent, name, previous, flush=False)
            fs.exchange_path(parent, name, directory, "retained", (previous, None))
            displaced = owned_file(directory, "retained", limit=1_048_576)[1]
            if displaced != previous:
                fs.ordinary(directory, "retained", displaced, flush=False)
                fs.exchange_path(parent, name, directory, "retained", (None, displaced))
                need(owned_file(parent, name, limit=displaced[4])[1] == displaced,
                     "could not verify the restored live file")
                raise Refused("the live file changed during retirement; the later file was restored")
            need(absent(parent, name), "the retired live path was reoccupied")
        with worktree_target(checkout_fd, path, parents, allow_absent=True) as (parent, name):
            need(absent(parent, name), "the retired path is no longer absent")
    except (OSError, Refused) as error:
        raise Refused(f"{error}. See retained recovery files at {archive}.") from error


def exchange_fingerprint(row):
    need(isinstance(row, list) and len(row) == 6 and all(type(value) is int and value >= 0 for value in row[:5])
         and row[2] == os.getuid() and stat.S_ISREG(row[3]) and row[3] & 0o111 == 0 and row[4] <= 1_048_576
         and isinstance(row[5], str) and DIGEST.fullmatch(row[5]), "invalid recorded file identity")
    return row


def inspect_exchange_archive(stack, checkout, admin, admin_fd, name, receipt, trees):
    directory = owned_directory(stack, admin / name, private=True)
    contents = set(os.listdir(directory))
    need(exact_spelling(os.listdir(admin_fd), name) and contents in ({"record.json"}, {"retained", "record.json"}),
         "retained archive contents differ")
    raw, witness = owned_file(directory, "record.json", limit=8192)
    need(stat.S_IMODE(witness[3]) == 0o600, "retained archive witness permissions differ")
    data = json.loads(raw, object_pairs_hook=unique_keys)
    need(isinstance(data, dict), "invalid retained exchange witness")
    if data.get("receipt") != receipt:
        return None
    schema = data.get("schema")
    if schema == "godot-kotlin-submodule-file-exchange-v1":
        source, destination = "original", "target"
        recorded, object_id = data["original"], data["target_blob"]
    else:
        need(schema in ("godot-kotlin-submodule-file-exchange-v2", "godot-kotlin-submodule-file-retirement-v1"),
             "unknown retained exchange witness")
        source, destination = data["retained_side"], data["destination_side"]
        recorded, object_id = data["retained_file"], data["destination_blob"]
    need((source, destination) in (("original", "target"), ("target", "original")),
         "the retained exchange direction is invalid")
    previous = exchange_fingerprint(recorded)
    retiring = schema == "godot-kotlin-submodule-file-retirement-v1"
    prepared = None if retiring else exchange_fingerprint(data["prepared"])
    path = data["path"]
    need(isinstance(path, str), "invalid retained archive path")
    raw_path = path.encode()
    old_object = trees[source].get(raw_path)
    new_object = trees[destination].get(raw_path)
    if retiring:
        need(old_object and new_object is None and object_id is None and data["prepared"] is None,
             "the retired path must exist only in the recorded source tree")
    else:
        need(old_object and new_object and old_object != new_object and new_object.decode() == object_id,
             "the retained path does not match the recorded Git trees")
    blobs = [(old_object, previous)]
    if prepared is not None:
        blobs.append((new_object, prepared))
    for oid, expected in blobs:
        content = read_git_blob(checkout, admin, oid, expected[4])
        need(len(content) == expected[4] and hashlib.sha256(content).hexdigest() == expected[5],
             "the retained witness does not match a recorded Git blob")
    if retiring and contents == {"record.json"}:
        return None
    content, current = owned_file(directory, "retained")
    if prepared is not None and current[:3] == prepared[:3]:
        return None
    need(current[:3] == previous[:3] and (prepared is None or previous[:3] != prepared[:3]),
         "the displaced inode is unknown")
    need(owned_file(directory, "record.json", limit=8192)[1] == witness and
         os.path.samestat(os.fstat(directory), os.stat(name, dir_fd=admin_fd, follow_symlinks=False)),
         "retained archive changed during inspection")
    token = hashlib.sha256(json.dumps([receipt, name, witness[-1], current], sort_keys=True).encode()).hexdigest()
    return {"archive": name, "path": path, "side": source, "size": len(content),
            "edited": current[-1] != previous[-1], "sha256": current[-1], "snapshot": token}, content


def retained_archive_name(name):
    return EXCHANGE_NAME.fullmatch(name) or STRUCTURE_NAME.fullmatch(name)


def structural_recorded_slot(checkout, admin, paths, stem, tree, files, parents, device):
    expected = {path.decode() for path in paths & tree.keys()}
    expected_parents = {name for name in required_parents(expected) if name == stem or name.startswith(stem + "/")}
    need(isinstance(files, dict) and files.keys() == expected and
         isinstance(parents, dict) and parents.keys() == expected_parents,
         "retained structural witness paths differ from the recorded Git layout")
    remaining = STRUCTURE_CONTENT_LIMIT
    identities = set()
    for name, row in parents.items():
        need(isinstance(row, list) and len(row) == 4 and all(type(value) is int and value >= 0 for value in row)
             and row[0] == device and row[2] == os.getuid() and stat.S_ISDIR(row[3]) and row[3] & 0o022 == 0,
             f"invalid recorded directory identity for {name}")
        need(tuple(row[:2]) not in identities, "retained structural identities overlap")
        identities.add(tuple(row[:2]))
    for name, row in files.items():
        exchange_fingerprint(row)
        need(row[0] == device and tuple(row[:2]) not in identities, "retained structural identities overlap")
        identities.add(tuple(row[:2]))
        need(row[4] <= remaining, "recorded retained structural content exceeds the byte budget")
        content = read_git_blob(checkout, admin, tree[name.encode()], row[4])
        need(len(content) == row[4] and hashlib.sha256(content).hexdigest() == row[5],
             "the retained structural witness does not match a recorded Git blob")
        remaining -= len(content)
    return identities


def read_retained_structure(directory, stem, files, parents):
    if not parents:
        content, current = owned_file(directory, "retained", limit=1_048_576)
        need(current[:4] == files[stem][:4], "the displaced structural file inode is unknown")
        return {stem: content}, {stem: current}

    manifest = {"parents": parents}
    check_directory_tree(directory, "retained", manifest, stem, names=tuple(files))
    descriptor = os.open("retained", DIR_FLAGS, dir_fd=directory)
    try:
        need(identity(os.fstat(descriptor)) == parents[stem], "the displaced structural directory inode is unknown")
        contents, fingerprints = {}, {}
        prefix = len(stem) + 1
        relative_parents = {name[prefix:]: row for name, row in parents.items() if name != stem}
        remaining = STRUCTURE_CONTENT_LIMIT
        for path, previous in files.items():
            with worktree_target(descriptor, path[prefix:], relative_parents) as (parent, leaf):
                content, current = owned_file(parent, leaf, limit=min(1_048_576, remaining))
                need(current[:4] == previous[:4], "a retained structural file has changed identity")
                contents[path], fingerprints[path] = content, current
                remaining -= len(content)
        for path, prior in fingerprints.items():
            with worktree_target(descriptor, path[prefix:], relative_parents) as (parent, leaf):
                need(owned_file(parent, leaf, limit=prior[4])[1] == prior,
                     "retained structural bytes changed during inspection")
    finally:
        os.close(descriptor)
    check_directory_tree(directory, "retained", manifest, stem, names=tuple(files))
    return contents, fingerprints


def inspect_structural_archive(stack, checkout, admin, admin_fd, name, receipt, trees, *, directory_proof=None):
    directory = owned_directory(stack, admin / name, private=True)
    need(exact_spelling(os.listdir(admin_fd), name) and set(os.listdir(directory)) == {"record.json", "retained"},
         "retained structural archive contents differ")
    raw, witness = owned_file(directory, "record.json", limit=STRUCTURE_WITNESS_LIMIT)
    need(stat.S_IMODE(witness[3]) == 0o600, "retained archive witness permissions differ")
    data = json.loads(raw, object_pairs_hook=unique_keys)
    need(isinstance(data, dict) and data.get("schema") == STRUCTURE_SCHEMA and
         set(data) == {"schema", "receipt", "path", "destination", "retained_files", "retained_directories",
                       "prepared_files", "prepared_directories"}, "invalid retained structural witness")
    if data["receipt"] != receipt:
        return None
    stem, destination = data["path"], data["destination"]
    need(isinstance(stem, str) and destination in ("original", "target"), "invalid retained structural direction or path")
    if directory_proof is not None and (stem, destination) != directory_proof:
        return None
    source = "target" if destination == "original" else "original"
    roots = overlapping_tree_paths(trees[source], trees[destination])
    raw_path = stem.encode()
    need(raw_path in roots and not (roots[raw_path] & roots.keys()), "retained structural path is outside the recorded layout")
    paths = {raw_path, *roots[raw_path]}
    old_files, old_dirs = data["retained_files"], data["retained_directories"]
    new_files, new_dirs = data["prepared_files"], data["prepared_directories"]
    device = os.fstat(admin_fd).st_dev
    old_ids = structural_recorded_slot(checkout, admin, paths, stem, trees[source], old_files, old_dirs, device)
    new_ids = structural_recorded_slot(checkout, admin, paths, stem, trees[destination], new_files, new_dirs, device)
    need(not (old_ids & new_ids), "displaced and prepared structural identities overlap")
    current_root = identity(os.stat("retained", dir_fd=directory, follow_symlinks=False))
    if current_root == (new_dirs[stem] if new_dirs else new_files[stem][:4]):
        return None
    need(current_root == (old_dirs[stem] if old_dirs else old_files[stem][:4]),
         "the displaced structural inode is unknown")
    contents, files = read_retained_structure(directory, stem, old_files, old_dirs)
    need(owned_file(directory, "record.json", limit=STRUCTURE_WITNESS_LIMIT)[1] == witness and
         set(os.listdir(directory)) == {"record.json", "retained"} and
         os.path.samestat(os.fstat(directory), os.stat(name, dir_fd=admin_fd, follow_symlinks=False)),
         "retained structural archive changed during inspection")
    token = hashlib.sha256(json.dumps([receipt, name, witness, old_dirs, files], sort_keys=True).encode()).hexdigest()
    if directory_proof is not None:
        need(new_dirs and files == old_files, "the displaced structural archive no longer proves the directory")
        return {"archive": name, "snapshot": token, "archive_identity": identity(os.fstat(directory)),
                "prepared_directories": new_dirs}
    if old_dirs:
        manifest = {"schema": "godot-kotlin-retained-submodule-directory-v1", "receipt": receipt,
                    "archive": name, "path": stem, "side": source,
                    "files": {path: {"size": row[4], "sha256": row[5], "edited": row != old_files[path]}
                              for path, row in files.items()}}
        payload = io.BytesIO()
        with ZipFile(payload, "w", compression=ZIP_STORED, allowZip64=False) as bundle:
            # A fixed timestamp makes identical retained bytes produce the same ZIP digest on a later confirmation.
            bundle.writestr(ZipInfo("manifest.json"), json.dumps(manifest, sort_keys=True, indent=2) + "\n")
            for path, content in sorted(contents.items()):
                bundle.writestr(ZipInfo(f"files/{path}"), content)
        content = payload.getvalue()
    else:
        content = contents[stem]
    return {"archive": name, "path": stem, "side": source, "size": sum(row[4] for row in files.values()),
            "edited": files != old_files, "sha256": hashlib.sha256(content).hexdigest(), "snapshot": token,
            "directory": bool(old_dirs)}, content


def archived_destination_directory(checkout, checkout_fd, admin, admin_fd, receipt, trees, stem, side, parents,
                                   reviewed=None):
    names = sorted(name for name in os.listdir(admin_fd) if STRUCTURE_NAME.fullmatch(name))
    need(len(names) <= 32, "retained structural archive list exceeds the inspection bound")
    proofs = []
    for name in names:
        if reviewed is not None and name != reviewed["archive"]:
            continue
        with ExitStack() as archive_stack:
            proof = inspect_structural_archive(archive_stack, checkout, admin, admin_fd, name, receipt, trees,
                                              directory_proof=(stem, side))
        if proof is not None:
            proofs.append(proof)
    need(len(proofs) == 1, "an incomplete destination directory has no verified remaining file or unique archive")
    proof, = proofs
    recorded = proof.pop("prepared_directories")
    checked = {} if reviewed is None else reviewed["parents"]
    for path, expected in sorted(recorded.items()):
        if reviewed is not None and path not in checked:
            continue
        if path != stem and path in parents and reviewed is None:
            # A directory already verified through its live contents needs no archive witness.
            continue
        if reviewed is None and path != stem and not os.path.lexists(checkout / path):
            continue
        with worktree_target(checkout_fd, path) as (parent, leaf):
            descriptor = os.open(leaf, DIR_FLAGS, dir_fd=parent)
            try:
                need(identity(os.fstat(descriptor)) == expected and parents.get(path, expected) == expected,
                     "recorded destination directory inode changed")
            finally:
                os.close(descriptor)
        if reviewed is None:
            checked[path] = expected
    need(stem in checked, "the archive does not bind the existing destination directory")
    proof["parents"] = checked
    need(reviewed is None or proof == reviewed, "structural archive changed after confirmation opened")
    return proof


def retained_exchange_files(root, receipt, selected=None, expected=None, output=None, *, source_receipt=None, exact=False):
    need(DIGEST.fullmatch(receipt) and
         (selected is None or retained_archive_name(selected) and DIGEST.fullmatch(expected)) and
         (source_receipt is None or not exact and selected is not None and DIGEST.fullmatch(source_receipt)),
         "invalid retained archive selection")
    with ExitStack() as stack:
        root_fd, receipts = receipt_directory(stack, root)
        if not exact:
            _, names = records(receipts)
            need(names and max(names)[1] == receipt, "the latest recovery receipt changed")
        chain = read_chain(receipts, receipt, root)
        requested = source_receipt or receipt
        if selected is not None:
            need(any(identifier == requested for identifier, _ in chain),
                 "the selected receipt is outside the verified recovery chain")
        archives = []
        verified_administrations = []
        remaining = 32
        for identifier, record in chain:
            if (exact or selected is not None) and identifier != requested:
                continue
            pending = [entry for entry in record["plan"]["entries"] if not entry["checked_out"]]
            need(bool(pending), "the recorded submodule step has no pending checkout")
            entry = pending[0]
            checkout, admin, admin_fd = recovery_repository(stack, root, entry["checkout"])
            verified_administrations.append((admin, admin_fd))
            if selected is not None:
                need(exact_spelling(os.listdir(admin_fd), selected), "the requested retained archive is missing or aliased")
                names = [selected]
            else:
                names = sorted(name for name in os.listdir(admin_fd) if retained_archive_name(name))
                remaining -= len(names)
                need(remaining >= 0, "retained archive list exceeds the inspection bound")
            if not names:
                continue
            trees = {"original": plain_tree(checkout, admin, entry["current"]),
                     "target": plain_tree(checkout, admin, entry["target"])}
            verify_tree_spellings(*trees.values())
            for name in names:
                with ExitStack() as archive_stack:
                    inspect = inspect_structural_archive if STRUCTURE_NAME.fullmatch(name) else inspect_exchange_archive
                    item = inspect(archive_stack, checkout, admin, admin_fd, name, identifier, trees)
                    if item is None:
                        continue
                    report, data = item
                    if selected is not None:
                        need(report["snapshot"] == expected, "retained bytes changed after confirmation opened")
                    archives.append({**report, "receipt": identifier, "submodule": entry["path"]})
        verify_directory_binding(root, root_fd, receipts)
        if not exact:
            _, names = records(receipts)
            need(names and max(names)[1] == receipt, "the latest recovery receipt changed")
        need(read_chain(receipts, receipt, root) == chain and
             all(os.path.samestat(os.fstat(admin_fd), admin.lstat()) for admin, admin_fd in verified_administrations),
             "recorded submodule exchange state changed")
        if selected is None:
            return {"state": "ready", "archives": archives}
        need(len(archives) == 1, "no displaced file is available in the retained archive")
        directory = archives[0].get("directory", False)
        extension = "zip" if directory else "bin"
        bundle = archive_copy(stack, root, checkout, Path(output), data, name=f"{selected}.{extension}")
        return {"state": "exported", "bundle": bundle, "sha256": archives[0]["sha256"], "directory": directory}


def archived_stage_files(checkout, admin, before, after, index):
    files = {}
    contents = {}
    remaining = 8 * 1024 * 1024
    for path in sorted(before.keys() | after.keys()):
        old, new = before.get(path), after.get(path)
        oid = index[path].split()[1] if path in index else None
        side = "shared" if old == new else "original" if oid == old else "target"
        name = path.decode()
        if oid is None:
            files[name] = {"side": side, "sha256": None, "present": False}
            continue
        data = read_git_blob(checkout, admin, oid, min(1_048_576, remaining))
        remaining -= len(data)
        contents[name] = data
        files[name] = {"side": side, "mode": "100644", "object": oid.decode(), "sha256": hashlib.sha256(data).hexdigest()}
    return files, contents


def mixed_file_manifest(name, entry, previous, index, files, staged):
    return {
        "schema": "godot-kotlin-mixed-submodule-files-v2", "receipt": name, "submodule": entry["path"],
        "original": entry["current"], "target": entry["target"], "head": previous, "index_sha256": index,
        "files": {path: ({"side": side, "sha256": fingerprint[-1]} if fingerprint is not None
                         else {"side": side, "sha256": None, "present": False})
                  for path, (side, _, fingerprint) in files.items()},
        "staged": staged,
    }


def publish_mixed_file_export(stack, root, output, manifest, files, staged):
    payload = io.BytesIO()
    with ZipFile(payload, "w", compression=ZIP_STORED, allowZip64=False) as zip_file:
        zip_file.writestr("manifest.json", json.dumps(manifest, sort_keys=True, indent=2) + "\n")
        for path, (_, data, _) in files.items():
            if data is not None:
                zip_file.writestr(f"files/{path}", data)
        for path, data in staged.items():
            zip_file.writestr(f"staged/{path}", data)
    bytes_to_copy = payload.getvalue()
    bundle = archive_copy(stack, root, root, output, bytes_to_copy, name="godot-kotlin-mixed-submodule-files.zip")
    return {"state": "exported", "bundle": bundle, "sha256": hashlib.sha256(bytes_to_copy).hexdigest()}


def structural_fingerprints(path, fingerprints):
    return {name: value for name, value in fingerprints.items() if name == path or name.startswith(path + "/")}


def verify_structural_slot(stem, directory, leaf, files, parents, fs):
    if stem in files:
        fs.ordinary(directory, leaf, files[stem], flush=False)
        need(owned_file(directory, leaf, limit=files[stem][4])[1] == files[stem],
             "structural file identity or bytes changed")
        return
    manifest = {"parents": parents}
    check_directory_tree(directory, leaf, manifest, stem, names=tuple(files))
    descriptor = os.open(leaf, DIR_FLAGS, dir_fd=directory)
    try:
        need(identity(os.fstat(descriptor)) == parents[stem], "structural directory was replaced")
        for name, fingerprint in files.items():
            with worktree_target(descriptor, name[len(stem) + 1:]) as (parent, basename):
                fs.ordinary(parent, basename, fingerprint, flush=False)
                need(owned_file(parent, basename, limit=fingerprint[4])[1] == fingerprint,
                     "structural directory file identity or bytes changed")
    finally:
        os.close(descriptor)
    check_directory_tree(directory, leaf, manifest, stem, names=tuple(files))


def prepare_structural_slot(stack, admin, admin_fd, stem, incoming, witness, fs):
    folder = STRUCTURE_DIRECTORY + secrets.token_hex(16)
    os.mkdir(folder, mode=0o700, dir_fd=admin_fd)
    archive = admin / folder
    directory = owned_directory(stack, archive, private=True)
    files, parents = {}, {}
    if stem in incoming:
        new_file(fs, directory, "retained", incoming[stem], mode=0o644)
        files[stem] = owned_file(directory, "retained", limit=len(incoming[stem]))[1]
    else:
        manifest = {"parents": {path: None for path in required_parents(tuple(incoming))
                                if path == stem or path.startswith(stem + "/")}}
        stage_directory_tree(fs, directory, "retained", manifest, stem)
        parents = manifest["parents"]
        descriptor = os.open("retained", DIR_FLAGS, dir_fd=directory)
        stack.callback(os.close, descriptor)
        for name, content in incoming.items():
            with worktree_target(descriptor, name[len(stem) + 1:], allow_absent=True) as (parent, leaf):
                new_file(fs, parent, leaf, content, mode=0o644)
                fs.sync(parent)
                files[name] = owned_file(parent, leaf, limit=len(content))[1]
    record = {**witness, "prepared_files": files, "prepared_directories": parents}
    new_file(fs, directory, "record.json", json.dumps(record, sort_keys=True, indent=2).encode() + b"\n")
    fs.sync(directory)
    fs.sync(admin_fd)
    return archive, directory, files, parents


def complete_structural_slot(stack, checkout, checkout_fd, admin, admin_fd, before, after, *, roots, context,
                             expected, verify_metadata):
    need(os.fstat(checkout_fd).st_dev == os.fstat(admin_fd).st_dev,
         "structural recovery requires checkout and Git administration on the same volume")
    need(all(not descendants & roots.keys() for descendants in roots.values()),
         "nested structural replacement roots are unsupported")
    parents = {}
    captured, _ = mixed_worktree_snapshot(stack, checkout, admin, before, after, structural_roots=roots,
                                          parent_identities=parents)
    candidates = [root for root in sorted(roots) if captured[root.decode()][0] == "original"]
    if not candidates:
        return None
    stem = candidates[0].decode()
    paths = {candidates[0], *roots[candidates[0]]}
    remaining = 8 * 1024 * 1024 - sum(len(data) for name, (_, data, _) in captured.items()
                                      if data is not None and name.encode() not in paths)
    incoming = {}
    for path in sorted(paths & after.keys()):
        data = read_git_blob(checkout, admin, after[path], min(1_048_576, remaining))
        incoming[path.decode()] = data
        remaining -= len(data)
    old_files = structural_fingerprints(stem, {name: fingerprint for name, (_, _, fingerprint) in captured.items()
                                              if fingerprint is not None})
    old_dirs = structural_fingerprints(stem, parents)
    witness = {"schema": STRUCTURE_SCHEMA, "receipt": context["receipt"],
               "path": stem, "destination": context["destination"], "retained_files": old_files,
               "retained_directories": old_dirs}
    snapshot = [context, witness, parents, {name: fingerprint for name, (_, _, fingerprint) in captured.items()}]
    token = hashlib.sha256(json.dumps(snapshot, sort_keys=True).encode()).hexdigest()
    fs = MacFiles()
    with worktree_target(checkout_fd, stem, parents) as (parent, leaf):
        verify_structural_slot(stem, parent, leaf, old_files, old_dirs, fs)
    verify_metadata()
    structural_names = set(roots) | {path for descendants in roots.values() for path in descendants}
    remaining_regular = sum(side == "original" and name.encode() not in structural_names
                            for name, (side, _, _) in captured.items())
    result = {"file": stem, "structural": True, "files": len(incoming),
              "retained_directory": stem not in old_files, "replacement_directory": stem not in incoming,
              "remaining": len(candidates) - 1, "remaining_regular": remaining_regular}
    if expected is None:
        return {"state": "ready", "index": token, "head": context["head"], **result}
    need(token == expected, "structural workspace changed after confirmation opened")
    archive, directory, new_files, new_dirs = prepare_structural_slot(stack, admin, admin_fd, stem, incoming, witness, fs)
    def verify_archive():
        need(os.path.samestat(os.fstat(directory), archive.lstat()), "retained structural directory changed identity")

    try:
        fresh_parents = {}
        current, _ = mixed_worktree_snapshot(stack, checkout, admin, before, after, structural_roots=roots,
                                             parent_identities=fresh_parents)
        need(current == captured and fresh_parents == parents, "worktree changed during structural recovery preparation")
        verify_metadata()
        with worktree_target(checkout_fd, stem, parents) as (parent, leaf):
            verify_structural_slot(stem, parent, leaf, old_files, old_dirs, fs)
            verify_structural_slot(stem, directory, "retained", new_files, new_dirs, fs)
            verify_archive()
            # One same-volume exchange keeps either inode in a named slot even
            # if publication or its postcondition is interrupted.
            fs.rename(parent, leaf, directory, "retained", RENAME_SWAP)
            verify_structural_slot(stem, parent, leaf, new_files, new_dirs, fs)
            verify_structural_slot(stem, directory, "retained", old_files, old_dirs, fs)
        current_parents = {}
        current, _ = mixed_worktree_snapshot(stack, checkout, admin, before, after, structural_roots=roots,
                                             parent_identities=current_parents)
        need(all(current[path.decode()][0] == "target" for path in paths) and
             all(current[path] == value for path, value in captured.items() if path.encode() not in paths) and
             {name: value for name, value in current_parents.items() if not (name == stem or name.startswith(stem + "/"))} ==
             {name: value for name, value in parents.items() if not (name == stem or name.startswith(stem + "/"))},
             "unexpected worktree change during structural exchange")
        verify_metadata()
        verify_archive()
    except (OSError, Refused) as error:
        raise Refused(f"{error}. See retained structural recovery slots at {archive}.") from error
    retained = "target" if context["destination"] == "original" else "original"
    return {"state": f"{context['destination']}-file-completed", "retained": str(archive / "retained"),
            "retained_side": retained, **result}


def recover_partial(root, name, expected=None, *, operation, output=None, shared_index_backup=None):
    rewind = operation == "rewind"
    finish_index = operation == "finish-index"
    restore_whole = operation == "restore-whole"
    whole_transition = restore_whole or operation == "finish-whole"
    restore_index = operation == "restore-index"
    mixed_index = operation == "repair-index"
    recover_shared = operation == "recover-shared-index"
    exporting = operation == "export-mixed"
    recover_original = operation in ("recover-original-file", "recover-original-directory", "complete-original-file")
    recover_directory = operation in ("recover-target-directory", "recover-original-directory")
    completing_file = operation in ("complete-target-file", "complete-original-file")
    restore_worktree = recover_directory or completing_file or operation in ("recover-target-file", "recover-original-file")
    restage = finish_index or restore_index or mixed_index
    published_head = rewind
    need(DIGEST.fullmatch(name) and (expected is None or DIGEST.fullmatch(expected)), "invalid recovery identifier")
    if not exporting:
        need(all(os.environ.get(key) == str(root) for key in
                 ("GODOT_KOTLIN_VCS_WRITABLE_ROOT", "GODOT_KOTLIN_VCS_SWITCH_WORKTREE_ROOT")),
             "exact write and worktree-switch grants are required")
    with ExitStack() as stack:
        root_fd, directory = receipt_directory(stack, root)
        _, names = records(directory)
        need(names and max(names)[1] == name, "the latest recovery record changed")
        chain = read_chain(directory, name, root)
        plan = chain[0][1]["plan"]
        pending = [entry for entry in plan["entries"] if not entry["checked_out"]]
        need(pending and len(plan["repositories"]) <= 16, "unsupported partial recovery plan size")
        entry = pending[0]
        original, target = entry["current"], entry["target"]
        need(OID.fullmatch(original) and OID.fullmatch(target) and len(original) == len(target) and original != target,
             "invalid commit pair in recovery record")
        leaf = entry["checkout"]
        need(leaf["commit"] == original and Path(leaf["checkout"]) == root / entry["path"] and
             hashlib.sha256((original + "\n").encode()).hexdigest() == leaf["metadata"]["HEAD"],
             "partial recovery requires the original detached HEAD")
        repositories = [(record, *recovery_repository(stack, root, record)) for record in plan["repositories"]]
        selected = [repo for repo in repositories if repo[0] == leaf]
        need(len(selected) == 1 and entry["parent"] in plan["repositories"] and plan["root"] in plan["repositories"],
             "recorded repository bindings are incomplete")
        _, checkout, admin, admin_fd = selected[0]
        parent = Path(entry["parent"]["checkout"])
        parent_admin = Path(entry["parent"]["administration"])
        relative = checkout.relative_to(parent).as_posix()
        link = b"160000 " + target.encode() + b" 0\t" + relative.encode() + b"\0"
        previous = target if published_head else original
        destination = original if rewind or restore_index or recover_original or restore_whole else target
        if restage or restore_worktree or exporting or recover_shared or restore_whole:
            head = owned_file(admin_fd, "HEAD", limit=1024)[0]
            need(head in ((original + "\n").encode(), (target + "\n").encode()), "HEAD is not a recorded detached commit")
            previous = head.rstrip(b"\n").decode()
            if mixed_index or exporting or recover_shared:
                destination = previous
            published_head = previous == target
        previous_head = (previous + "\n").encode()
        git(checkout, admin, "merge-base", "--is-ancestor", original, target)
        git(checkout, admin, "rev-list", "--objects", "--quiet", "--missing=error", f"{destination}^{{tree}}")
        if restore_whole:
            git(checkout, admin, "rev-list", "--objects", "--quiet", "--missing=error", f"{target}^{{tree}}")
        if expected is not None and not exporting:
            index_lock, owns_lock = hold_index_lock(stack, admin_fd)
            verify_only = restage or restore_worktree or recover_shared or (restore_whole and previous == destination)
            ref_action = f"verify HEAD {previous}" if verify_only else f"update HEAD {destination} {previous}"
            transaction = PreparedRefTransaction(stack, checkout, admin, f"Godot Kotlin {operation} recorded step {name}",
                f"option no-deref\n{ref_action}\n")
        else:
            index_lock = owns_lock = transaction = None
        reflog_witness = None
        if published_head:
            logs = owned_directory(stack, admin / "logs")
            history, history_file = owned_file(logs, "HEAD", limit=1_048_576)
            prefix = f"{original} {target} ".encode()
            last = history[:-1].rsplit(b"\n", 1)[-1]
            need(history.endswith(b"\n") and last.startswith(prefix),
                 "last HEAD transition differs from the recorded checkout")
            if restore_whole:
                need(last.endswith(f"\tGodot Kotlin finish-whole recorded step {name}".encode()),
                     "the last detached HEAD update was not the verified whole-step completion")
                reflog_witness = history_file
        def verify_repository_metadata(record, repo, repo_admin, descriptor):
            need(os.path.samestat(os.fstat(descriptor), repo_admin.lstat()), "repository administration changed")
            for key in ("config", "HEAD", "index"):
                if record == leaf and key in ("HEAD", "index"):
                    continue
                _, fingerprint = owned_file(descriptor, key, limit=16_777_216 if key == "index" else 1_048_576)
                need(fingerprint[-1] == record["metadata"][key], "recorded repository metadata changed")
            expected_commit = previous if record == leaf else record["commit"]
            need(git(repo, repo_admin, "rev-parse", "--verify", "HEAD^{commit}").strip().decode() == expected_commit,
                 "recorded repository commit changed")
        for repository in repositories:
            verify_repository_metadata(*repository)
        need(owned_file(admin_fd, "HEAD", limit=1024)[0] == previous_head, "the detached HEAD moved")
        need(git(parent, parent_admin, "--literal-pathspecs", "ls-files", "--stage", "-z", "--", relative) == link,
             "parent index no longer records the target Gitlink")
        index_bytes, fingerprint = owned_file(admin_fd, "index", limit=16_777_216)
        index = fingerprint[-1]
        if whole_transition:
            def verify_whole_context():
                verify_directory_binding(root, root_fd, directory)
                _, current_names = records(directory)
                need(current_names and max(current_names)[1] == name and read_chain(directory, name, root) == chain,
                     "the latest recovery record changed")
                for repository in repositories:
                    verify_repository_metadata(*repository)
                checkout_info = checkout.lstat()
                need(leaf["checkout_identity"] == f"{checkout_info.st_dev}:{checkout_info.st_ino}" and
                     owned_file(admin_fd, "HEAD", limit=1024)[0] == previous_head and
                     git(parent, parent_admin, "--literal-pathspecs", "ls-files", "--stage", "-z", "--", relative) == link,
                     "the submodule checkout identity, detached HEAD or parent Gitlink changed")
                if reflog_witness is not None:
                    need(owned_file(logs, "HEAD", limit=1_048_576)[1] == reflog_witness,
                         "the recorded HEAD history changed after confirmation opened")

            return transition_verified_checkout(stack, checkout, admin, admin_fd, name, entry, index_bytes, fingerprint,
                                                expected, verify_whole_context, index_lock, owns_lock, transaction,
                                                restore=restore_whole, previous=previous, history=reflog_witness)
        if not (mixed_index or exporting or restore_worktree or recover_shared):
            if finish_index:
                need(index == leaf["metadata"]["index"], "the original index bytes have changed")
            elif not rewind:
                need(index != leaf["metadata"]["index"], "the shared index has not reached the target")
        if recover_shared:
            opened_checkout = os.fstat(owned_directory(stack, checkout))
            need(leaf["checkout_identity"] == f"{opened_checkout.st_dev}:{opened_checkout.st_ino}",
                 "the recorded submodule checkout moved")
            other_commit = target if previous == original else original
            git(checkout, admin, "rev-list", "--objects", "--quiet", "--missing=error", f"{other_commit}^{{tree}}")
            before = plain_tree(checkout, admin, original)
            after = plain_tree(checkout, admin, target)
            verify_tree_spellings(before, after)
            backup_witness = None
            if shared_index_backup is None:
                shard, contents, entries = find_recorded_shared_index(stack, checkout, admin_fd, before, after,
                                                                     index_bytes, len(previous))
            else:
                contents, backup_witness = inspect_shared_index_backup(stack, root, shared_index_backup, len(previous))
                shard = shared_index_backup.name
                entries = verify_shared_index_backup(stack, checkout, admin_fd, before, after, index_bytes,
                                                     len(previous), shard, contents)
            digest = hashlib.sha256(contents).hexdigest()
            snapshot = [operation, name, previous, fingerprint, shard, digest]
            if backup_witness is not None:
                snapshot.append(backup_witness)
            token = hashlib.sha256(json.dumps(snapshot).encode()).hexdigest()

            def verify_shard_context():
                verify_directory_binding(root, root_fd, directory)
                _, current = records(directory)
                need(current and max(current)[1] == name and read_chain(directory, name, root) == chain and
                     os.path.samestat(os.fstat(admin_fd), admin.lstat()) and
                     os.path.samestat(opened_checkout, checkout.lstat()) and
                     owned_file(admin_fd, "index", limit=16_777_216)[1] == fingerprint and
                     owned_file(admin_fd, "HEAD", limit=1024)[0] == previous_head and
                     git(parent, parent_admin, "--literal-pathspecs", "ls-files", "--stage", "-z", "--", relative) == link,
                     "the recorded split index or recovery layout changed")
                if published_head:
                    need(owned_file(logs, "HEAD", limit=1_048_576)[0] == history, "HEAD history changed during inspection")

            verify_shard_context()
            result = {"shard": shard, "sha256": digest, "entries": entries}
            if expected is None:
                return {"state": "ready", "index": token, **result}
            need(token == expected and owns_lock(), "the split index or lock changed after confirmation opened")
            prepared, prepared_identity = prepare_missing_file(stack, admin_fd, contents)
            verify_shard_context()
            if backup_witness is not None:
                with ExitStack() as source:
                    need(inspect_shared_index_backup(source, root, shared_index_backup, len(previous)) ==
                         (contents, backup_witness), "the shared index backup changed before publication")
            need(owns_lock() and absent(admin_fd, shard), "the shared index path is no longer absent or the lock changed")
            MacFiles().rename(admin_fd, prepared, admin_fd, shard, RENAME_EXCL)
            try:
                MacFiles.sync(admin_fd)
                verify_shard_context()
                installed_bytes, installed = owned_file(admin_fd, shard, limit=16_777_216)
                need(installed_bytes == contents and installed[:2] == [prepared_identity.st_dev, prepared_identity.st_ino],
                     "published shared index changed")
            except (OSError, Refused) as error:
                raise Refused(f"{error}. Inspect the published content-addressed index at {admin / shard}.") from error
            transaction.release()
            return {"state": "shared-index-recovered", **result}
        if exporting:
            old_tree = plain_tree(checkout, admin, original)
            target_tree = plain_tree(checkout, admin, target)
            verify_tree_spellings(old_tree, target_tree)
            staged_entries, shared_index, _ = verify_file_recovery_index(
                stack, checkout, admin, admin_fd, old_tree, target_tree, index_bytes, len(previous))
            verify_nonoverlapping_tree_paths(staged_entries, {})
            structural_roots = overlapping_tree_paths(old_tree, target_tree)
            parent_identities = {} if structural_roots or shared_index else None
            if shared_index and old_tree.keys() == target_tree.keys():
                # Equal paths need a private index only to check for untracked files.
                # A live Git command would refresh the shared shard timestamp.
                observed_index = replacement_index(stack, checkout, admin, original, old_tree)
                captured = verify_worktree(stack, checkout, admin, old_tree, index=observed_index,
                                           alternate=target_tree, parent_identities=parent_identities)
            else:
                captured, observed_index = mixed_worktree_snapshot(
                    stack, checkout, admin, old_tree, target_tree, structural_roots=structural_roots,
                    parent_identities=parent_identities,
                )
            files_mixed = {side for side, _, _ in captured.values()} >= {"original", "target"}
            staged_mixed = staged_entries not in (stage_zero(old_tree), stage_zero(target_tree))
            need(files_mixed or staged_mixed, "the working files and index contain no mixed original and target state")
            staged, staged_bytes = archived_stage_files(checkout, admin, old_tree, target_tree, staged_entries)
            manifest = mixed_file_manifest(name, entry, previous, index, captured, staged)
            witness = manifest
            if parent_identities is not None:
                witness = {"manifest": manifest, "parents": parent_identities,
                           "files": {path: fingerprint for path, (_, _, fingerprint) in captured.items()}}
            if shared_index:
                manifest["shared_index_sha256"] = {shard: identity[-1] for shard, identity in shared_index.items()}
                witness.update(primary_index=fingerprint, shared_index=shared_index)
            token = hashlib.sha256(json.dumps(witness, sort_keys=True).encode()).hexdigest()
            if expected is not None:
                checked_parents = {} if parent_identities is not None else None
                need(token == expected and verify_worktree(
                    stack, checkout, admin, old_tree, index=observed_index, alternate=target_tree,
                    structural_roots=structural_roots, parent_identities=checked_parents,
                ) == captured and checked_parents == parent_identities,
                     "mixed submodule snapshot changed after confirmation opened")
            current_bytes, current_index = owned_file(admin_fd, "index", limit=16_777_216)
            current_stage, current_shared, _ = verify_file_recovery_index(
                stack, checkout, admin, admin_fd, old_tree, target_tree, current_bytes, len(previous))
            need(owned_file(admin_fd, "HEAD", limit=1024)[0] == previous_head and
                 current_index == fingerprint and current_stage == staged_entries and current_shared == shared_index and
                 owned_file(admin_fd, "index", limit=16_777_216)[1] == fingerprint and
                 all(owned_file(admin_fd, shard, limit=16_777_216)[1] == identity
                     for shard, identity in shared_index.items()),
                 "the recorded checkout metadata changed during export")
            if published_head:
                need(owned_file(logs, "HEAD", limit=1_048_576)[0] == history, "HEAD history changed during export")
            verify_directory_binding(root, root_fd, directory)
            _, names = records(directory)
            need(names and max(names)[1] == name and read_chain(directory, name, root) == chain,
                 "the latest recovery record changed")
            if expected is None:
                return {"state": "ready", "snapshot": token, "files": manifest["files"],
                        "present": sum(data is not None for _, data, _ in captured.values()),
                        "staged_present": len(staged_bytes), "staged_absent": len(staged) - len(staged_bytes)}
            return publish_mixed_file_export(stack, root, Path(output), manifest, captured, staged_bytes)
        files = plain_tree(checkout, admin, destination)
        if restore_worktree:
            other_tree = plain_tree(checkout, admin, target if recover_original else original)
            verify_tree_spellings(other_tree, files)
            staged, shared_index, _ = verify_file_recovery_index(stack, checkout, admin, admin_fd, other_tree, files,
                                                                index_bytes, len(previous))
            structural_roots = overlapping_tree_paths(other_tree, files)
            structural_paths = set(structural_roots).union(*structural_roots.values())
            mixed_staging = staged not in (stage_zero(other_tree), stage_zero(files))
            if mixed_staging:
                # Only accept a single coherent path namespace, even when its
                # independent stage-zero choices come from both recorded trees.
                verify_nonoverlapping_tree_paths(staged, {})
            checkout_fd = owned_directory(stack, checkout)
            checkout_info = os.fstat(checkout_fd)
            need(f"{checkout_info.st_dev}:{checkout_info.st_ino}" == leaf["checkout_identity"],
                 "the recorded checkout changed during file recovery")
            def verify_completion_metadata():
                need(os.path.samestat(checkout_info, checkout.lstat()) and
                     owned_file(admin_fd, "HEAD", limit=1024)[0] == previous_head and
                     owned_file(admin_fd, "index", limit=16_777_216)[1] == fingerprint and
                     all(owned_file(admin_fd, name, limit=16_777_216)[1] == expected_index
                         for name, expected_index in shared_index.items()) and
                     (expected is None or owns_lock()), "recorded checkout metadata or lock changed")
                if published_head:
                    need(owned_file(logs, "HEAD", limit=1_048_576)[0] == history,
                         "HEAD history changed during file completion")
                verify_directory_binding(root, root_fd, directory)
                _, receipts = records(directory)
                need(receipts and max(receipts)[1] == name and read_chain(directory, name, root) == chain,
                     "the latest recovery record changed")

            if completing_file and structural_roots:
                context = {"receipt": name, "head": previous, "index": index,
                           "destination": "original" if recover_original else "target"}
                if mixed_staging:
                    context["mixed_index"] = fingerprint
                if shared_index:
                    context["shared_index"] = shared_index
                result = complete_structural_slot(stack, checkout, checkout_fd, admin, admin_fd, other_tree, files,
                                                  roots=structural_roots, context=context, expected=expected,
                                                  verify_metadata=verify_completion_metadata)
                if result is not None:
                    if expected is not None:
                        transaction.release()
                    return {**result, "mixed_staging": mixed_staging, "split_index_preserved": bool(shared_index)}
            probe = replacement_index(stack, checkout, admin, destination, files)

            def capture_completion():
                if not structural_roots:
                    return capture_mixed_recovery_paths(stack, checkout, admin, other_tree, files, probe), {}
                layouts = {}
                captured, _ = mixed_worktree_snapshot(stack, checkout, admin, other_tree, files, structural_roots=structural_roots,
                                                      parent_identities=layouts)
                need(all(captured[path.decode()][0] == "target" for path in structural_roots),
                     "all structural replacements must be completed before exchanging ordinary files")
                return captured, layouts

            def absent_structural_roots():
                return tuple(sorted(root for root in structural_roots if not os.path.lexists(checkout / root.decode())))

            def structural_anchors(absent_roots):
                return {outer_missing_parent(checkout, root.decode()) or root.decode() for root in absent_roots}

            def verify_captured_slots(captured, parents, stems):
                fingerprints = {path: fingerprint for path, (_, _, fingerprint) in captured.items()
                                if fingerprint is not None}
                for raw in stems:
                    stem = raw.decode()
                    with worktree_target(checkout_fd, stem, parents) as (parent, leaf):
                        verify_structural_slot(stem, parent, leaf, structural_fingerprints(stem, fingerprints),
                                               structural_fingerprints(stem, parents), MacFiles())

            archive_custody = {}
            desired_side = "original" if recover_original else "target"
            archived_trees = ({"target": other_tree, "original": files} if recover_original
                              else {"original": other_tree, "target": files})

            def verify_archived_destination(raw_stem, parents):
                stem = raw_stem.decode()
                reviewed = archive_custody.get(raw_stem)
                proof = archived_destination_directory(checkout, checkout_fd, admin, admin_fd, name, archived_trees,
                                                        stem, desired_side, parents, reviewed)
                archive_custody[raw_stem] = proof
                parents.update(proof["parents"])

            def verify_archive_custody(parents):
                for stem in archive_custody:
                    verify_archived_destination(stem, parents)

            def capture_missing(missing_files, destination_roots=()):
                if not structural_roots:
                    return capture_mixed_recovery_paths(stack, checkout, admin, other_tree, files, probe,
                                                        missing=missing_files), {}, (), ()
                absent_roots = absent_structural_roots()
                need(all(not descendants & structural_roots.keys() for descendants in structural_roots.values()),
                     "nested structural replacement roots are unsupported")
                need(all((({root} | structural_roots[root]) & files.keys()) <= missing_files for root in absent_roots),
                     "an absent structural slot is not fully accounted for")
                absent_names = tuple(sorted(structural_anchors(absent_roots)))
                absent_parents = capture_parents(checkout_fd, absent_names, missing=absent_names)
                verify_absent_directory_roots(checkout_fd, absent_names, absent_parents)
                parents = {}
                captured, _ = mixed_worktree_snapshot(stack, checkout, admin, other_tree, files, missing=missing_files,
                    structural_roots=structural_roots, parent_identities=parents, absent_structural=absent_roots,
                    partial_structural=True)
                need(all(parents.get(path, known) == known for path, known in absent_parents.items()),
                     "a structural slot parent changed identity")
                parents.update(absent_parents)
                opposite_roots = tuple(sorted(root for root in structural_roots if root not in absent_roots and
                                              captured[root.decode()][0] == "original"))
                verify_archive_custody(parents)
                if grouped_recovery:
                    absent_paths = set(absent_roots).union(*(structural_roots[root] for root in absent_roots))
                    partial = (missing_files & structural_paths) - absent_paths
                    if partial:
                        for stem, descendants in structural_roots.items():
                            if not descendants & partial:
                                continue
                            need(stem not in files and stem not in opposite_roots,
                                 "an incomplete destination directory is not on the requested side")
                            remaining_parents = required_parents(path.decode() for path in descendants & partial)
                            stem_prefix = stem.decode() + "/"
                            unseen_parent = any(path not in parents and path.startswith(stem_prefix) and
                                                os.path.lexists(checkout / path) for path in remaining_parents)
                            surviving_file = any(captured.get(path.decode(), (None, None))[1] is not None
                                                 for path in descendants)
                            if (not surviving_file or unseen_parent) and stem not in archive_custody:
                                verify_archived_destination(stem, parents)
                    destination_roots = tuple(sorted(structural_roots.keys() - set(opposite_roots) - set(absent_roots)))
                verify_captured_slots(captured, parents, (*opposite_roots, *destination_roots))
                need(all(captured[path.decode()][0] == "target" for path in (files.keys() ^ other_tree.keys()) -
                         structural_paths - missing_files),
                     "working additions or deletions changed outside the recovery plan")
                return captured, parents, absent_roots, opposite_roots

            missing = {path for path in files if not os.path.lexists(checkout / path.decode())}
            if not completing_file:
                # Descendants blocked by a present opposite-side file belong to
                # its eventual exchange, not the missing-path menu.
                for structural_root, descendants in structural_roots.items():
                    if structural_root not in files and (checkout / structural_root.decode()).is_file():
                        missing.difference_update(descendants)
            retiring = False
            grouped_paths = missing - structural_paths
            grouped_recovery = (not completing_file and len(missing) > MAX_MISSING_FILES and
                                grouped_paths <= other_tree.keys())
            grouped_absent = absent_structural_roots() if grouped_recovery else ()
            grouped_anchors = structural_anchors(grouped_absent)
            planned_interior = set()
            if grouped_recovery:
                for stem, descendants in structural_roots.items():
                    if stem in grouped_absent or stem in files:
                        continue
                    for path in missing & descendants:
                        directory_name = outer_missing_parent(checkout, path.decode())
                        if directory_name and directory_name.startswith(stem.decode() + "/"):
                            planned_interior.add(directory_name)
            grouped_partial = False
            exchange_witnesses = ()
            if completing_file:
                need(not missing, "file completion requires the complete destination working paths")
                captured, layout_parents = capture_completion()
                unchanged = [path for path, (side, _, _) in captured.items() if side == "original"]
                source_only = [path for path in unchanged if path.encode() not in files]
                counterpart = "target" if recover_original else "original"
                desired_side = "original" if recover_original else "target"
                exchange_witnesses = grouped_mixed_exchange_witnesses(unchanged, captured, other_tree, files,
                                                                      allow_expanded_ordinary_parents=not structural_roots)
                need((1 <= len(unchanged) <= MAX_MIXED_FILE_EXCHANGES or exchange_witnesses) and
                     (source_only or any(side == "target" for side, _, _ in captured.values())),
                     f"between 1 and {MAX_MIXED_FILE_EXCHANGES} {counterpart} files and at least one {desired_side} file must be present")
                remaining_files = len(unchanged) - 1
                recovered_path = source_only[0] if source_only else unchanged[0]
                retiring = recovered_path.encode() not in files
                candidates = set() if retiring else {recovered_path.encode()}
                old_file = captured[recovered_path][2]
            elif recover_directory:
                # Select only recorded structural anchors here. The full capture below
                # must still prove the structure, all ordinary paths and their witness.
                structural_directory_choices = grouped_anchors | planned_interior
                roots, loose = missing_directory_plan(
                    checkout, missing, files, grouped=grouped_recovery,
                    structural_files=structural_paths if structural_directory_choices else structural_roots,
                    allow_single_loose_parent=bool(structural_directory_choices),
                    structural_anchors=structural_directory_choices, allow_shared_ordinary_parents=grouped_recovery,
                    allow_expanded_ordinary_roots=not structural_roots)
                # Independent paths can only resume after structural recovery. Do not
                # let an earlier-sorting ordinary subtree hide an actionable prerequisite.
                structural_directories = [path for path in roots if any(
                    path.encode() == stem or path.encode().startswith(stem + b"/") or stem.startswith(path.encode() + b"/")
                    for stem in structural_roots)]
                if grouped_anchors:
                    structural_directories = [path for path in structural_directories if path in grouped_anchors]
                    need(structural_directories, "use the file recovery action for a missing structural file")
                absent_anchors = structural_anchors(absent_structural_roots())
                whole_directories = [path for path in structural_directories if path in absent_anchors]
                recovered_path = min(whole_directories or structural_directories or roots)
                candidates = roots[recovered_path]
            else:
                limit = MAX_GROUPED_MISSING_FILES if grouped_recovery else MAX_MISSING_FILES
                need(1 <= len(missing) <= limit, f"file recovery requires between 1 and {limit} missing files")
                structural_missing = missing & structural_paths
                absent_slots = absent_structural_roots()
                hidden_children = {path for stem in absent_slots for path in structural_roots[stem]}
                hidden_children.update(stem for stem in absent_slots
                                       if outer_missing_parent(checkout, stem.decode()) is not None)
                whole_files = (structural_missing & set(absent_slots)) - hidden_children
                if grouped_anchors:
                    need(whole_files, "use the directory recovery action for a missing structural subtree")
                    candidate = min(whole_files)
                elif grouped_recovery and structural_missing:
                    ready = {path for path in structural_missing
                             if outer_missing_parent(checkout, path.decode()) is None}
                    need(ready, "use the directory recovery action for a missing structural subtree")
                    candidate = min(ready)
                else:
                    candidate = min(whole_files or (structural_missing - hidden_children) or structural_missing or missing)
                recovered_path = candidate.decode()
                candidates = {candidate}
            remaining_missing = missing - candidates
            ordinary_missing = set()
            ordinary_directories = {}
            single_ordinary_parent = False
            grouped_ordinary_parents = False
            partial_destination_roots = ()
            partial_missing = set()
            partial_directories, partial_loose = {}, ()
            if not completing_file:
                if not recover_directory:
                    # Do not publish a single descendant of a wholly missing structural directory.
                    need(not any(candidate in structural_roots[stem] or
                                 (candidate == stem and outer_missing_parent(checkout, stem.decode()) is not None)
                                 for stem in absent_structural_roots()),
                         "use the directory recovery action for a missing structural directory")
                captured, layout_parents, absent_roots, opposite_roots = capture_missing(missing)
                if grouped_recovery:
                    need(absent_roots == grouped_absent,
                         "a missing structural slot changed during recovery inspection")
                    # capture_missing checked every disjoint opposite slot. Keep their
                    # identities bound until the missing paths have all been restored.
                    retained_names = tuple(root.decode() for root in opposite_roots)
                    bounded_retained_slots = len(opposite_roots) <= MAX_GROUPED_RETAINED_SLOTS
                    if len(opposite_roots) == MAX_GROUPED_RETAINED_SLOTS:
                        # Extend the previous envelope only when all witnessed
                        # ordinary parents are distinct from every retained layout.
                        ordinary_parents = {path.decode().rpartition("/")[0] for path in grouped_paths}
                        bounded_retained_slots = outside_retained_slots(ordinary_parents, retained_names)
                    exclusive = (files.keys() ^ other_tree.keys()) - structural_paths
                    need(all(captured.get(path.decode(), (None,))[0] == "target" for path in exclusive),
                         "finish all recorded additions and retirements before grouped recovery")
                    witnessed = {path.rpartition("/")[0] for path, (side, content, _) in captured.items()
                                 if side == "shared" and content is not None}
                    if absent_roots:
                        anchors = structural_anchors(absent_roots)
                        need(recovered_path in anchors,
                             "restore a whole missing structural slot before grouped ordinary recovery")
                        for anchor in anchors:
                            stem = anchor.encode()
                            if stem in absent_roots:
                                expected_slot = ({stem} | structural_roots[stem]) & files.keys()
                            else:
                                prefix = stem + b"/"
                                expected_slot = {path for path in files if path.startswith(prefix)}
                                need(len(expected_slot) <= MAX_MISSING_FILES,
                                     f"a missing structural ancestor exceeds {MAX_MISSING_FILES} files")
                                original_ordinary = {path for path in other_tree if path.startswith(prefix)} - structural_paths
                                need(anchor.rpartition("/")[0] in witnessed and
                                     expected_slot - structural_paths == original_ordinary,
                                     "each missing structural ancestor needs matching ordinary paths and an unchanged tracked witness")
                            if anchor == recovered_path:
                                need(candidates == expected_slot,
                                     "restore the complete structural slot or its missing ancestor")
                    absent_paths = set(absent_roots).union(*(structural_roots[root] for root in absent_roots))
                    partial_missing = (missing & structural_paths) - absent_paths
                    if partial_missing:
                        if not absent_roots:
                            need(candidates <= partial_missing,
                                 "restore an incomplete destination directory before grouped ordinary recovery")
                        grouped_partial = True
                        partial_directories, partial_loose = missing_directory_plan(
                            checkout, partial_missing, files, allow_no_directories=True, grouped=True)
                        need(partial_directories.keys() == planned_interior,
                             "the missing structural interior directories changed during inspection")
                    if grouped_paths and (recover_directory or grouped_absent or grouped_partial):
                        # A fully missing interior directory must have a surviving
                        # structural sibling in its existing parent, not just a nearby path.
                        structural_witnesses = {path.rpartition("/")[0] for path, (side, content, _) in captured.items()
                                                if path.encode() in structural_paths and side == "target" and
                                                content is not None}
                        for proof in archive_custody.values():
                            structural_witnesses.update(proof["parents"])
                        verified_interiors = all(path.rpartition("/")[0] in structural_witnesses
                                                 for path in partial_directories)
                        partial_slots = grouped_partial and (bool(partial_directories) or not recover_directory)
                        single_loose_parent = (bounded_retained_slots and verified_interiors and
                                               (grouped_absent or partial_slots))
                        recover_shared_parents = not opposite_roots
                        if opposite_roots and bounded_retained_slots:
                            # A retained slot is verified separately. Never treat a path
                            # inside or covering that slot as an ordinary recovery parent.
                            ordinary_names = (path.decode() for path in grouped_paths)
                            ordinary_entries = (outer_missing_parent(checkout, name) or name for name in ordinary_names)
                            recover_shared_parents = independent_recovery_entries(ordinary_entries, retained_names)
                        directories, loose_paths = missing_directory_plan(
                            checkout, grouped_paths, files.keys() - structural_paths, allow_no_directories=True,
                            grouped=True, allow_single_loose_parent=single_loose_parent,
                            structural_anchors=grouped_anchors,
                            allow_shared_ordinary_parents=recover_shared_parents and verified_interiors,
                            allow_expanded_ordinary_roots=recover_directory and not structural_roots)
                        prefixes = tuple(root.encode() + b"/" for root in directories)
                        need(not any(path.startswith(prefixes) for path in exclusive),
                             "a grouped missing directory contains a recorded addition or retirement")
                        required = {path.rpartition("/")[0] for path in (*directories, *loose_paths)}
                        need(all(parent and parent in witnessed for parent in required),
                             "each existing subtree or loose-file parent needs an unchanged tracked witness")
                        if grouped_absent or grouped_partial:
                            ordinary_directories = directories
                            ordinary_missing = {path.encode() for path in loose_paths}
                    elif grouped_paths:
                        ordinary_names = tuple(path.decode() for path in grouped_paths)
                        groups = Counter(path.rpartition("/")[0] for path in ordinary_names)
                        # Recorded opposite slots can stay in place while a witnessed parent
                        # is restored after its structural prerequisites.
                        single_ordinary_parent = (len(groups) == 1 and "" not in groups and
                                                  not absent_roots and bounded_retained_slots and
                                                  structural_paths.isdisjoint(missing))
                        grouped_ordinary_parents = (bounded_retained_slots and
                                                   independent_recovery_entries(ordinary_names, retained_names) and
                                                   structural_paths.isdisjoint(missing) and
                                                   all(outer_missing_parent(checkout, path) is None
                                                       for path in ordinary_names))
                        need(single_ordinary_parent or grouped_ordinary_parents or (len(groups) > 1 and
                             all(parent and count <= MAX_MISSING_FILES for parent, count in groups.items())),
                             f"grouped file recovery requires a witnessed ordinary parent or multiple existing parents "
                             f"with at most {MAX_MISSING_FILES} missing files each")
                        need(groups.keys() <= witnessed,
                             "each existing parent of grouped missing files needs an unchanged tracked witness")
                if structural_roots:
                    # Recover a leaf only within the recorded destination directory. The
                    # subsequent parent capture binds every existing ancestor for publication.
                    partial_leaf = not recover_directory and any(
                        root not in absent_roots and root not in files and candidate in descendants
                        for root, descendants in structural_roots.items())
                    # A missing interior subtree is safe only when every tracked
                    # leaf was selected by missing_directory_plan and the existing
                    # structural root is already the verified destination directory.
                    recovered_raw = recovered_path.encode()
                    absent_children = {path for stem in absent_roots for path in structural_roots[stem]}
                    absent_anchors = structural_anchors(absent_roots)
                    whole_slot = recovered_raw in absent_roots or (
                        recover_directory and recovered_path in absent_anchors and
                        (candidates <= structural_paths or bool(grouped_absent)))
                    uncovered = missing - set(absent_roots) - absent_children
                    retained_slot_recovery = opposite_roots and not (grouped_absent or grouped_partial)
                    mixed_ancestor = recover_directory and not whole_slot and recovered_path in absent_anchors
                    if uncovered and (retained_slot_recovery or mixed_ancestor):
                        # Each ordinary missing leaf needs a surviving tracked file
                        # from the same existing parent in the verified capture.
                        witnessed_parents = {path.rpartition("/")[0] for path, (_, data, _) in captured.items()
                                             if data is not None and path.encode() in files and
                                             path.encode() in other_tree and path.encode() not in structural_paths}
                        witnessed_parents.intersection_update(layout_parents)
                        witnessed_parents.discard("")
                        # A selected absent ancestor can also restore ordinary descendants
                        # in the same exclusive directory publication. Require its existing
                        # parent's witness and the same complete ordinary path set in both trees.
                        parent = recovered_path.rpartition("/")[0]
                        if recover_directory and recovered_path in absent_anchors and parent in witnessed_parents:
                            prefix = recovered_raw + b"/"
                            after_ordinary = candidates - structural_paths
                            before_ordinary = {path for path in other_tree if path.startswith(prefix) and
                                               path not in structural_paths}
                            if after_ordinary and after_ordinary <= uncovered and after_ordinary == before_ordinary:
                                uncovered -= after_ordinary
                                whole_slot = True
                    if retained_slot_recovery or (mixed_ancestor and whole_slot):
                        partial_candidates = uncovered & structural_paths
                        # Verify structural prerequisites separately from the remaining ordinary paths.
                        if (not absent_roots or whole_slot) and partial_candidates:
                            by_destination = {raw_root: descendants & partial_candidates
                                              for raw_root, descendants in structural_roots.items()
                                              if raw_root not in files and raw_root not in absent_roots and
                                              descendants & partial_candidates}
                            if (set().union(*by_destination.values()) == partial_candidates and
                                    (whole_slot or any(candidates <= group for group in by_destination.values()))):
                                # Each missing file belongs to a witnessed, already present
                                # destination directory. The menu still restores one slot at a time.
                                partial_destination_roots = tuple(sorted(by_destination))
                                for raw_root in partial_destination_roots:
                                    if not any(captured.get(path.decode(), (None, None))[1] is not None
                                               for path in structural_roots[raw_root]) and raw_root not in archive_custody:
                                        verify_archived_destination(raw_root, layout_parents)
                                verify_captured_slots(captured, layout_parents, partial_destination_roots)
                                partial_missing = partial_candidates
                                uncovered -= partial_missing
                        if uncovered and structural_paths.isdisjoint(uncovered):
                            # The file action can publish a structural prerequisite
                            # while witnessed ordinary subtrees stay wholly absent.
                            if recover_directory:
                                directory_candidates = roots
                            elif grouped_ordinary_parents:
                                # All witnessed parents still exist and no absent subtree
                                # may be restored a file at a time.
                                directory_candidates = {}
                            else:
                                directory_candidates = missing_directory_plan(
                                    checkout, missing, files, allow_no_directories=True, grouped=grouped_recovery,
                                    allow_single_loose_parent=single_ordinary_parent)[0]
                            for directory_name, group in directory_candidates.items():
                                parent = directory_name.rpartition("/")[0]
                                if parent not in witnessed_parents or not group <= uncovered:
                                    continue
                                raw = directory_name.encode()
                                before = {path for path in other_tree if path == raw or path.startswith(raw + b"/")}
                                # Capture has proved recorded retirements absent.
                                # Restore shared leaves without creating additions.
                                if group <= before:
                                    ordinary_directories[directory_name] = group
                                    uncovered -= group
                            ordinary_missing = {leaf for leaf in uncovered if leaf in files and leaf in other_tree and
                                                leaf.decode().rpartition("/")[0] in witnessed_parents}
                        need(uncovered == ordinary_missing and
                             (whole_slot or partial_destination_roots or
                              (not absent_roots and
                               (recovered_raw in ordinary_missing or recovered_path in ordinary_directories))),
                             "complete present structural replacements before recovering other missing paths")
                    interior_subtree = recover_directory and any(
                        root not in absent_roots and root not in files and
                        recovered_raw.startswith(root + b"/") and candidates <= descendants
                        for root, descendants in structural_roots.items())
                    # Independent missing paths can be created once the captured
                    # worktree proves every structural replacement is complete.
                    independent = structural_paths.isdisjoint(missing)
                    need(whole_slot or partial_leaf or interior_subtree or independent,
                         "complete structural replacements before restoring independent missing paths")
                pending_exchange = [path for path, (side, _, _) in captured.items() if side == "original" and
                                    not (opposite_roots and path.encode() in structural_paths)]
                exchange_witnesses = grouped_mixed_exchange_witnesses(pending_exchange, captured, other_tree, files,
                                                                      allow_expanded_ordinary_parents=not structural_roots)
                need(len(pending_exchange) <= MAX_MIXED_FILE_EXCHANGES or exchange_witnesses,
                     "the remaining files do not match the verified missing-path recovery shape")
                for path in pending_exchange:
                    with worktree_target(checkout_fd, path) as (parent_fd, name_in_parent):
                        MacFiles().ordinary(parent_fd, name_in_parent, captured[path][2], flush=False)
            if completing_file:
                checked_names = (recovered_path,)
            elif recover_directory:
                checked_names = (*sorted(roots), *loose)
            else:
                names = (missing - absent_children - set(absent_roots)) | {
                    path.encode() for path in absent_anchors} if structural_roots else missing
                for directory_name, group in (ordinary_directories | partial_directories).items():
                    names.difference_update(group)
                    names.add(directory_name.encode())
                checked_names = tuple(path.decode() for path in sorted(names))
            initially_missing = () if completing_file else checked_names
            parent_identities = capture_parents(checkout_fd, checked_names, missing=initially_missing)
            exchange_parents = capture_parents(checkout_fd, exchange_witnesses) if exchange_witnesses else {}

            def verify_exchange_parents():
                if exchange_parents:
                    need(capture_parents(checkout_fd, exchange_witnesses) == exchange_parents,
                         "a grouped exchange parent changed identity")

            missing_roots = roots if recover_directory else ordinary_directories | partial_directories
            verify_absent_directory_roots(checkout_fd, missing_roots, parent_identities)
            if completing_file:
                with worktree_target(checkout_fd, recovered_path, parent_identities) as (parent_fd, name_in_parent):
                    MacFiles().ordinary(parent_fd, name_in_parent, old_file, flush=False)
            remaining = 8 * 1024 * 1024
            data = {}
            for path in sorted(candidates):
                data[path.decode()] = read_git_blob(checkout, admin, files[path], min(1_048_576, remaining))
                remaining -= len(data[path.decode()])
            for path in sorted(remaining_missing):
                remaining -= len(read_git_blob(checkout, admin, files[path], min(1_048_576, remaining)))
            reserved = (8 * 1024 * 1024) - remaining
            need(sum(len(content) for path, (_, content, _) in captured.items()
                     if path != recovered_path and content is not None) + reserved
                 <= 8 * 1024 * 1024, "the complete worktree exceeds the recovery byte limit")
            blobs = {path: files[path.encode()].decode() for path in data}
            missing_blobs = {path.decode(): files[path].decode() for path in sorted(missing)}
            snapshot = [operation, name, previous, index, recovered_path, blobs, parent_identities, missing_blobs]
            snapshot.append({path: fingerprint for path, (_, _, fingerprint) in captured.items()})
            if layout_parents:
                snapshot.append(layout_parents)
            if not completing_file and structural_roots:
                snapshot.append([root.decode() for root in absent_roots])
            if mixed_staging:
                snapshot.append(fingerprint)
            if shared_index:
                snapshot.append(shared_index)
            if exchange_parents:
                snapshot.append(exchange_parents)
            if archive_custody:
                snapshot.append({stem.decode(): proof for stem, proof in archive_custody.items()})
            token = hashlib.sha256(json.dumps(snapshot, sort_keys=True).encode()).hexdigest()
            if expected is not None:
                need(token == expected and owns_lock(), "working path, staging or detached HEAD changed after confirmation opened")
                if completing_file:
                    schema = "godot-kotlin-submodule-file-retirement-v1" if retiring else "godot-kotlin-submodule-file-exchange-v2"
                    witness = {"schema": schema, "receipt": name, "path": recovered_path,
                               "retained_side": counterpart, "retained_file": old_file, "destination_side": desired_side,
                               "destination_blob": blobs.get(recovered_path)}
                    archive, source, replacement = prepare_file_exchange(stack, admin, admin_fd, data.get(recovered_path), witness)
                    need(capture_completion() == (captured, layout_parents),
                         f"the checkout changed during preparation; see {archive}")
                elif recover_directory:
                    source, prepared, manifest = prepare_missing_directory(stack, admin, admin_fd, recovered_path, data)
                else:
                    prepared, inode = prepare_missing_file(stack, admin_fd, data[recovered_path])
                    source = admin_fd
                if not completing_file:
                    need(capture_missing(missing, partial_destination_roots) ==
                         (captured, layout_parents, absent_roots, opposite_roots),
                         "the checkout changed during missing-path recovery preparation")
            need(owned_file(admin_fd, "HEAD", limit=1024)[0] == previous_head and
                 owned_file(admin_fd, "index", limit=16_777_216)[1] == fingerprint and
                 all(owned_file(admin_fd, name, limit=16_777_216)[1] == expected_index
                     for name, expected_index in shared_index.items()),
                 "the recorded checkout metadata changed during file recovery")
            if published_head:
                need(owned_file(logs, "HEAD", limit=1_048_576)[0] == history, "HEAD history changed during inspection")
            verify_directory_binding(root, root_fd, directory)
            _, names = records(directory)
            need(names and max(names)[1] == name and read_chain(directory, name, root) == chain,
                 "the latest recovery record changed")
            result = {"file": recovered_path, "files": len(data), "split_index_preserved": bool(shared_index)}
            if completing_file:
                result.update(remaining=remaining_files, retire=retiring, mixed_staging=mixed_staging)
            else:
                result["pending_exchange"] = len(pending_exchange) if not remaining_missing and not opposite_roots else 0
                if opposite_roots and not remaining_missing:
                    result["pending_structural_exchanges"] = [root.decode() for root in opposite_roots]
                result["remaining_missing"] = len(remaining_missing)
                result["mixed_staging"] = mixed_staging
                pending_absent = structural_anchors(grouped_absent) - {recovered_path}
                pending_partial = partial_missing & remaining_missing if grouped_partial else set()
                if pending_absent:
                    pending_files = sum(path.encode() in files for path in pending_absent)
                    result.update(remaining_directories=len(pending_absent) - pending_files,
                                  remaining_loose_files=pending_files)
                elif pending_partial:
                    next_dirs = sum(group <= pending_partial for group in partial_directories.values())
                    next_files = sum(path.encode() in pending_partial for path in partial_loose)
                    result.update(remaining_directories=next_dirs, remaining_loose_files=next_files)
                elif recover_directory:
                    result.update(remaining_directories=len(roots) - 1, remaining_loose_files=len(loose))
                elif (opposite_roots or grouped_absent or grouped_partial) and remaining_missing:
                    next_roots = set(absent_roots) - candidates
                    remaining_partial = partial_missing & remaining_missing
                    if remaining_partial and not next_roots and ordinary_directories:
                        # An ordinary directory does not precede a verified structural leaf.
                        result.update(remaining_directories=0, remaining_loose_files=len(remaining_partial))
                    else:
                        next_names = structural_anchors(next_roots) | ordinary_directories.keys()
                        remaining_files = sum(path.encode() in files for path in next_names)
                        result.update(remaining_directories=len(next_names) - remaining_files,
                                      remaining_loose_files=remaining_files + len((ordinary_missing | partial_missing) & remaining_missing))
            if expected is None:
                return {"state": "ready", "index": token, "head": previous, **result}

            if completing_file:
                need(owns_lock() and os.path.samestat(checkout_info, checkout.lstat()),
                     f"the recorded checkout changed; see {archive}")
                if mixed_staging or shared_index:
                    verify_completion_metadata()
                verify_exchange_parents()
                publish_file_exchange(checkout_fd, recovered_path, parent_identities, old_file, archive, source, replacement)
                try:
                    verify_exchange_parents()
                    if mixed_staging or shared_index:
                        verify_completion_metadata()
                    need(os.path.samestat(checkout_info, checkout.lstat()), "the recovered checkout path moved")
                    observed, observed_layout = capture_completion()
                    need(observed_layout == layout_parents and observed[recovered_path][0] == "target" and
                         all(observed[path] == original for path, original in captured.items() if path != recovered_path),
                         "another working file changed during recovery")
                except (OSError, Refused) as error:
                    raise Refused(f"{error}. See retained recovery files at {archive}.") from error
                transaction.release()
                return {"state": f"{desired_side}-file-completed", "retained": str(archive / "retained"),
                        "retained_side": counterpart, **result}

            def verify_prepared(directory, leaf_name):
                if recover_directory:
                    with ExitStack() as checked:
                        verify_recovery_directory(checked, directory, leaf_name, recovered_path, manifest, data)
                else:
                    content = data[recovered_path]
                    actual, known = owned_file(directory, leaf_name, limit=len(content))
                    need(actual == content and known[:2] == [inode.st_dev, inode.st_ino], "the recovery file changed")

            verify_prepared(source, prepared)
            verify_exchange_parents()
            if mixed_staging or shared_index:
                verify_completion_metadata()
            need(capture_parents(checkout_fd, checked_names, missing=initially_missing) == parent_identities,
                 "a recovery parent changed identity")
            verify_absent_directory_roots(checkout_fd, missing_roots, parent_identities)
            verify_archive_custody(layout_parents)
            with worktree_target(checkout_fd, recovered_path, parent_identities, allow_absent=True) as (parent_fd, leaf_name):
                need(owns_lock() and os.path.samestat(checkout_info, checkout.lstat()) and absent(parent_fd, leaf_name),
                     "the missing path is now occupied or the checkout changed")
                MacFiles().rename(source, prepared, parent_fd, leaf_name, RENAME_EXCL)
            with worktree_target(checkout_fd, recovered_path, parent_identities) as (parent_fd, leaf_name):
                verify_prepared(parent_fd, leaf_name)
                need(os.path.samestat(checkout_info, checkout.lstat()), "verify the recovered path in the recorded checkout")
            verify_exchange_parents()
            still_absent = tuple(path for path in checked_names if path != recovered_path)
            need(capture_parents(checkout_fd, checked_names, missing=still_absent) == parent_identities,
                 "a recovery parent changed after publication")
            verify_absent_directory_roots(checkout_fd, (root for root in missing_roots if root != recovered_path),
                                          parent_identities)
            observed, observed_parents, observed_absent, observed_opposite = capture_missing(
                remaining_missing, partial_destination_roots)
            need(all(observed_parents.get(path) == identity for path, identity in layout_parents.items()) and
                 observed_opposite == opposite_roots and
                 observed_absent == tuple(root for root in absent_roots if root.decode() != recovered_path and
                                          not root.decode().startswith(recovered_path + "/")),
                 "a structural slot or verified directory changed after publication")
            need(all(observed[path][1] == content for path, content in data.items()) and
                 all(observed[path] == original_state for path, original_state in captured.items()),
                 "the worktree changed after publishing the recovered path")
            if mixed_staging or shared_index:
                # An outside writer that ignores the index lock can still race the rename.
                # The published file stays available for inspection if verification fails.
                try:
                    verify_completion_metadata()
                except (OSError, Refused) as error:
                    raise Refused(f"{error}. Inspect the published recovery path {recovered_path}.") from error
            transaction.release()
            side = "original" if recover_original else "target"
            kind = "directory" if recover_directory else "file"
            return {"state": f"{side}-{kind}-recovered", **result}
        staged_side = original if finish_index or (mixed_index and published_head) else target
        staged = plain_tree(checkout, admin, staged_side) if restage else files
        verify_tree_spellings(files, staged)
        split_repair, split_replacement = {}, None
        if restage:
            rebuild_from_commit = staged_side if restore_index and previous != destination else None
            actual, split_repair, split_replacement = verify_file_recovery_index(
                stack, checkout, admin, admin_fd, files, staged, index_bytes, len(previous),
                replacement=files, rebuild_from_commit=rebuild_from_commit)
            if mixed_index:
                need(actual not in (stage_zero(files), stage_zero(staged)), "Git index does not need mixed-index recovery")
            else:
                side = "target" if restore_index else "original"
                need(actual == stage_zero(staged), f"Git index does not contain the complete {side} tree")
        else:
            rebuilding = rewind and index != leaf["metadata"]["index"]
            actual, split_repair, rebuilt_index = verify_file_recovery_index(
                stack, checkout, admin, admin_fd, files, files, index_bytes, len(previous),
                replacement=files if rebuilding else None, rebuild_from_commit=target if rebuilding else None)
            need(actual == stage_zero(files), "Git index does not contain the complete expected tree")
            if rebuilding:
                if not split_repair:
                    rebuilt = replacement_index(stack, checkout, admin, original, files)
                    rebuilt_index, _ = owned_file(owned_directory(stack, rebuilt.parent), rebuilt.name, limit=16_777_216)
                need(index_bytes == rebuilt_index, "the index is neither the recorded nor the rebuilt original")
        if restage:
            need(staged != files, "the recorded index trees have no distinct staging state")
        # Inspect the complete tree without resolving the live split index again.
        probe_index = replacement_index(stack, checkout, admin, destination, files) if restage or split_repair else None
        verify_worktree(stack, checkout, admin, files, index=probe_index)
        if restage and expected is not None:
            prepared_index = split_replacement
            if prepared_index is None:
                prepared_index, _ = owned_file(owned_directory(stack, probe_index.parent), probe_index.name, limit=16_777_216)
            with os.fdopen(os.dup(index_lock), "wb") as output:
                need(output.write(prepared_index) == len(prepared_index), "incomplete recovery index write")
                output.flush()
                MacFiles.sync(output.fileno())
            verify_worktree(stack, checkout, admin, files, index=probe_index)
        need(owned_file(admin_fd, "index", limit=16_777_216)[1] == fingerprint, "index changed during inspection")
        need(all(owned_file(admin_fd, name, limit=16_777_216)[1] == identity
                 for name, identity in split_repair.items()), "the shared index changed during inspection")
        verify_directory_binding(root, root_fd, directory)
        _, names = records(directory)
        need(names and max(names)[1] == name and read_chain(directory, name, root) == chain,
             "the latest recovery record changed")
        if split_repair:
            index = hashlib.sha256(json.dumps([previous, fingerprint, split_repair], sort_keys=True).encode()).hexdigest()
        elif restage:
            index = hashlib.sha256(f"{index}\n{previous}\n".encode()).hexdigest()
        if expected is None:
            result = {"state": "ready", "index": index}
            if restage:
                result["head"] = previous
                result["split_index_preserved"] = bool(split_repair)
            return result
        need(index == expected and owns_lock(), "the staged state or index lock changed after confirmation opened")
        need(owned_file(admin_fd, "HEAD", limit=1024)[0] == previous_head, "the detached HEAD changed during inspection")
        if published_head:
            need(owned_file(logs, "HEAD", limit=1_048_576)[0] == history, "HEAD history changed during inspection")
        if restage:
            if split_repair:
                locked = os.fstat(index_lock)
                pending, pending_identity = owned_file(admin_fd, "index.lock", limit=16_777_216)
                need(pending == split_replacement and pending_identity[:2] == [locked.st_dev, locked.st_ino] and
                     owned_file(admin_fd, "index", limit=16_777_216)[1] == fingerprint and
                     all(owned_file(admin_fd, name, limit=16_777_216)[1] == identity
                         for name, identity in split_repair.items()) and owns_lock(),
                     "the staged state, shared index or index lock changed before publication")
            os.replace("index.lock", "index", src_dir_fd=admin_fd, dst_dir_fd=admin_fd)
            MacFiles.sync(admin_fd)
            if split_repair:
                installed, installed_identity = owned_file(admin_fd, "index", limit=16_777_216)
                need(installed == split_replacement and installed_identity[:2] == [locked.st_dev, locked.st_ino] and
                     all(owned_file(admin_fd, name, limit=16_777_216)[1] == identity
                         for name, identity in split_repair.items()),
                     "verify the published split index before continuing")
            transaction.release()
            state = "index-repaired" if mixed_index else "index-finished" if finish_index else "index-restored"
            return {"state": state, "split_index_preserved": bool(split_repair)}
        if split_repair:
            # The ref-only continuation must still use the split layout accepted
            # at preview. Standard Git writers honor the held index and HEAD locks.
            need(owned_file(admin_fd, "index", limit=16_777_216)[1] == fingerprint and
                 all(owned_file(admin_fd, name, limit=16_777_216)[1] == identity
                     for name, identity in split_repair.items()) and owns_lock(),
                 "the staged state, shared index or index lock changed before publishing HEAD")
        transaction.publish()
        need(owned_file(admin_fd, "HEAD", limit=1024)[0] == (destination + "\n").encode(),
             "verify the detached checkout after Git publication")
        if split_repair:
            need(owned_file(admin_fd, "index", limit=16_777_216)[1] == fingerprint and
                 all(owned_file(admin_fd, name, limit=16_777_216)[1] == identity
                     for name, identity in split_repair.items()),
                 "HEAD was published, but the split index changed; inspect the detached checkout")
        return {"state": "rewound" if rewind else "finished"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    options = parser.add_mutually_exclusive_group(required=True)
    options.add_argument("--stage")
    options.add_argument("--latest", action="store_true")
    options.add_argument("--group-tip", action="store_true")
    options.add_argument("--observe-group")
    options.add_argument("--inspect-partial")
    options.add_argument("--finish-partial", nargs=2)
    options.add_argument("--inspect-rewind")
    options.add_argument("--rewind-partial", nargs=2)
    options.add_argument("--inspect-restore-index")
    options.add_argument("--restore-index", nargs=2)
    options.add_argument("--inspect-finish-index")
    options.add_argument("--finish-index", nargs=2)
    options.add_argument("--inspect-finish-whole")
    options.add_argument("--finish-whole", nargs=2)
    options.add_argument("--inspect-restore-whole")
    options.add_argument("--restore-whole", nargs=2)
    options.add_argument("--inspect-missing-target-file")
    options.add_argument("--recover-target-file", nargs=2)
    options.add_argument("--inspect-missing-original-file")
    options.add_argument("--recover-original-file", nargs=2)
    options.add_argument("--inspect-missing-target-directory")
    options.add_argument("--recover-target-directory", nargs=2)
    options.add_argument("--inspect-missing-original-directory")
    options.add_argument("--recover-original-directory", nargs=2)
    options.add_argument("--inspect-complete-target-file")
    options.add_argument("--complete-target-file", nargs=2)
    options.add_argument("--inspect-complete-original-file")
    options.add_argument("--complete-original-file", nargs=2)
    options.add_argument("--inspect-missing-shared-index")
    options.add_argument("--recover-shared-index", nargs=2)
    options.add_argument("--inspect-repair-index")
    options.add_argument("--repair-index", nargs=2)
    options.add_argument("--inspect-mixed-files")
    options.add_argument("--export-mixed-files", nargs=3)
    options.add_argument("--inspect-retained-exchange-files")
    options.add_argument("--export-retained-exchange-file", nargs=4)
    options.add_argument("--export-historical-retained-exchange-file", nargs=5)
    options.add_argument("--inspect-retained-exchange-at-receipt")
    options.add_argument("--export-retained-exchange-at-receipt", nargs=4)
    options.add_argument("--inspect-group-rollback")
    options.add_argument("--inspect-all-group-rollback")
    parser.add_argument("--shared-index-backup", type=Path)
    parser.add_argument("--expect-tip")
    args = parser.parse_args()
    if args.shared_index_backup is not None and not (args.inspect_missing_shared_index or args.recover_shared_index):
        parser.error("--shared-index-backup requires a shared index recovery action")
    if args.expect_tip is not None and (not args.stage or (args.expect_tip and not DIGEST.fullmatch(args.expect_tip))):
        parser.error("--expect-tip requires staging and an exact receipt ID or an empty value")
    try:
        if args.inspect_partial:
            result = recover_partial(args.project, args.inspect_partial, operation="finish")
        elif args.finish_partial:
            result = recover_partial(args.project, *args.finish_partial, operation="finish")
        elif args.inspect_rewind:
            result = recover_partial(args.project, args.inspect_rewind, operation="rewind")
        elif args.rewind_partial:
            result = recover_partial(args.project, *args.rewind_partial, operation="rewind")
        elif args.inspect_restore_index:
            result = recover_partial(args.project, args.inspect_restore_index, operation="restore-index")
        elif args.restore_index:
            result = recover_partial(args.project, *args.restore_index, operation="restore-index")
        elif args.inspect_finish_index:
            result = recover_partial(args.project, args.inspect_finish_index, operation="finish-index")
        elif args.finish_index:
            result = recover_partial(args.project, *args.finish_index, operation="finish-index")
        elif args.inspect_finish_whole:
            result = recover_partial(args.project, args.inspect_finish_whole, operation="finish-whole")
        elif args.finish_whole:
            result = recover_partial(args.project, *args.finish_whole, operation="finish-whole")
        elif args.inspect_restore_whole:
            result = recover_partial(args.project, args.inspect_restore_whole, operation="restore-whole")
        elif args.restore_whole:
            result = recover_partial(args.project, *args.restore_whole, operation="restore-whole")
        elif args.inspect_missing_target_file:
            result = recover_partial(args.project, args.inspect_missing_target_file, operation="recover-target-file")
        elif args.recover_target_file:
            result = recover_partial(args.project, *args.recover_target_file, operation="recover-target-file")
        elif args.inspect_missing_original_file:
            result = recover_partial(args.project, args.inspect_missing_original_file, operation="recover-original-file")
        elif args.recover_original_file:
            result = recover_partial(args.project, *args.recover_original_file, operation="recover-original-file")
        elif args.inspect_missing_target_directory:
            result = recover_partial(args.project, args.inspect_missing_target_directory, operation="recover-target-directory")
        elif args.recover_target_directory:
            result = recover_partial(args.project, *args.recover_target_directory, operation="recover-target-directory")
        elif args.inspect_missing_original_directory:
            result = recover_partial(args.project, args.inspect_missing_original_directory, operation="recover-original-directory")
        elif args.recover_original_directory:
            result = recover_partial(args.project, *args.recover_original_directory, operation="recover-original-directory")
        elif args.inspect_complete_target_file:
            result = recover_partial(args.project, args.inspect_complete_target_file, operation="complete-target-file")
        elif args.complete_target_file:
            result = recover_partial(args.project, *args.complete_target_file, operation="complete-target-file")
        elif args.inspect_complete_original_file:
            result = recover_partial(args.project, args.inspect_complete_original_file, operation="complete-original-file")
        elif args.complete_original_file:
            result = recover_partial(args.project, *args.complete_original_file, operation="complete-original-file")
        elif args.inspect_missing_shared_index:
            result = recover_partial(args.project, args.inspect_missing_shared_index, operation="recover-shared-index",
                                     shared_index_backup=args.shared_index_backup)
        elif args.recover_shared_index:
            result = recover_partial(args.project, *args.recover_shared_index, operation="recover-shared-index",
                                     shared_index_backup=args.shared_index_backup)
        elif args.inspect_repair_index:
            result = recover_partial(args.project, args.inspect_repair_index, operation="repair-index")
        elif args.repair_index:
            result = recover_partial(args.project, *args.repair_index, operation="repair-index")
        elif args.inspect_mixed_files:
            result = recover_partial(args.project, args.inspect_mixed_files, operation="export-mixed")
        elif args.export_mixed_files:
            name, snapshot, directory = args.export_mixed_files
            result = recover_partial(args.project, name, snapshot, operation="export-mixed", output=directory)
        elif args.inspect_retained_exchange_files:
            result = retained_exchange_files(args.project, args.inspect_retained_exchange_files)
        elif args.export_retained_exchange_file:
            result = retained_exchange_files(args.project, *args.export_retained_exchange_file)
        elif args.export_historical_retained_exchange_file:
            receipt, source, archive, expected, output = args.export_historical_retained_exchange_file
            result = retained_exchange_files(args.project, receipt, archive, expected, output, source_receipt=source)
        elif args.inspect_retained_exchange_at_receipt:
            result = retained_exchange_files(args.project, args.inspect_retained_exchange_at_receipt, exact=True)
        elif args.export_retained_exchange_at_receipt:
            result = retained_exchange_files(args.project, *args.export_retained_exchange_at_receipt, exact=True)
        elif args.inspect_group_rollback or args.inspect_all_group_rollback:
            encoded = args.inspect_group_rollback or args.inspect_all_group_rollback
            need(len(encoded) <= ((MAX_RECEIPT + 2) // 3) * 4, "submodule plan exceeds the size limit")
            observed = decode(base64.b64decode(encoded, validate=True), args.project)["plan"]
            result = group_rollback(args.project, observed, all_steps=args.inspect_all_group_rollback is not None)
        elif args.latest:
            result = latest(args.project)
        elif args.observe_group:
            need(len(args.observe_group) <= ((MAX_RECEIPT + 2) // 3) * 4, "submodule plan exceeds the size limit")
            observed = decode(base64.b64decode(args.observe_group, validate=True), args.project)["plan"]
            result = group_tip(args.project, observed)
        elif args.group_tip:
            result = group_tip(args.project)
        else:
            need(len(args.stage) <= ((MAX_RECEIPT + 2) // 3) * 4, "submodule receipt exceeds the size limit")
            result = publish(args.project, base64.b64decode(args.stage, validate=True), expected_tip=args.expect_tip)
        print(json.dumps(result))
        return 0
    except (Refused, OSError, ValueError, binascii.Error, RecursionError, KeyError, TypeError, subprocess.TimeoutExpired) as error:
        print(json.dumps({"reason": str(error)}))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
