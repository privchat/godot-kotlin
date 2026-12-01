#!/usr/bin/env python3
"""Inspect linked Pull recovery data and copy verified retained files outside Git."""

import argparse
from contextlib import ExitStack, contextmanager
import fcntl
import hashlib
import io
import json
import os
from pathlib import Path
import re
import secrets
import stat
import subprocess
import sys
import unicodedata
from zipfile import ZIP_STORED, ZipFile, ZipInfo

GIT = "/usr/bin/git"
GIT_ENV = {"PATH": "/usr/bin:/bin", "LC_ALL": "C", "GIT_CONFIG_NOSYSTEM": "1",
           "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_ALLOW_PROTOCOL": "", "GIT_NO_LAZY_FETCH": "1",
           "GIT_NO_REPLACE_OBJECTS": "1", "GIT_TERMINAL_PROMPT": "0"}
DIR_FLAGS = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
FILE_FLAGS = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
MAX_PAYLOAD = 1_048_576
MAX_EXPANDED_PAYLOAD = 4 * MAX_PAYLOAD
MAX_LEGACY_MANIFEST = 16_384
MAX_LARGE_MANIFEST = 65_536
MAX_EXPANDED_MANIFEST = 131_072
MAX_MANIFEST = 524_288
MAX_LARGE_BLOB_BYTES = 16 * MAX_PAYLOAD
MAX_EXPANDED_BLOB_BYTES = 32 * MAX_PAYLOAD
SCHEMA = "godot-kotlin-linked-pull-1"
MULTI_SCHEMA = "godot-kotlin-linked-pull-2"
WIDE_SCHEMA = "godot-kotlin-linked-pull-3"
EXTENDED_SCHEMA = "godot-kotlin-linked-pull-4"
NESTED_SCHEMA = "godot-kotlin-linked-pull-5"
DELETION_SCHEMA = "godot-kotlin-linked-pull-6"
ADDITION_SCHEMA = "godot-kotlin-linked-pull-7"
LARGE_SCHEMA = "godot-kotlin-linked-pull-8"
DEEP_SCHEMA = "godot-kotlin-linked-pull-9"
DEEP_CHANGES_SCHEMA = "godot-kotlin-linked-pull-10"
EXPANDED_SCHEMA = "godot-kotlin-linked-pull-11"
LARGER_SCHEMA = "godot-kotlin-linked-pull-12"
EXPANDED_SCHEMAS = (EXPANDED_SCHEMA, LARGER_SCHEMA)
DEEP_SCHEMAS = (DEEP_SCHEMA, DEEP_CHANGES_SCHEMA, *EXPANDED_SCHEMAS)
ABSENT_SLOT_SCHEMAS = (DELETION_SCHEMA, ADDITION_SCHEMA, DEEP_CHANGES_SCHEMA, *EXPANDED_SCHEMAS)
PARENT_SCHEMAS = (NESTED_SCHEMA, *DEEP_SCHEMAS, DELETION_SCHEMA, ADDITION_SCHEMA)
LARGE_PAYLOAD_SCHEMAS = (LARGE_SCHEMA, *DEEP_SCHEMAS)
DEEP_PARENT_LIMIT = 8
EXPANDED_PARENT_LIMIT = 32
EXPANDED_FILE_LIMIT = 128
LARGER_PARENT_LIMIT = 64
LARGER_FILE_LIMIT = 256
FILE_COUNTS = {
    SCHEMA: range(1, 2), MULTI_SCHEMA: range(2, 5), WIDE_SCHEMA: range(5, 9), EXTENDED_SCHEMA: range(9, 33),
    **{schema: range(1, 33) for schema in PARENT_SCHEMAS},
    LARGE_SCHEMA: range(33, 65), **{schema: range(1, 65) for schema in DEEP_SCHEMAS},
    EXPANDED_SCHEMA: range(1, EXPANDED_FILE_LIMIT + 1),
    LARGER_SCHEMA: range(1, LARGER_FILE_LIMIT + 1),
}
SLOTS = {"pending": "kotlin-pull-pending", "completed": "kotlin-pull-completed",
         "rolled-back": "kotlin-pull-rolled-back"}
OWNER = "kotlin-pull-owner"
OWNER_RECORD = b"godot-kotlin-linked-pull-owner-v1\n"
HISTORY = "kotlin-pull-history"
HISTORY_INIT = "kotlin-pull-history-init"
PUBLICATION = "published.json"
SETTLEMENT = "settled.json"
OBJECT_PROOF = "object-proof"
MAX_PROOF_METADATA = 1_048_576
MAX_DISCOVERY_ARCHIVES = 128
ARCHIVE_ID = re.compile(r"(completed|rolled-back)-[0-9a-f]{64}")
OID = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")
DIGEST = re.compile(r"[0-9a-f]{64}")


class Refused(RuntimeError):
    """The observed state is not a supported, verifiable recovery snapshot."""


def need(condition, reason):
    if not condition:
        raise Refused(reason)


def canonical(path):
    need(path.is_absolute() and path.resolve(strict=True) == path, "path is not physically canonical")
    return path


def owns(info, *, links=1):
    return info.st_uid == os.getuid() and info.st_nlink == links


def identity(info):
    return [info.st_dev, info.st_ino, info.st_uid, info.st_mode]


def unchanged(info, current):
    return (identity(info), info.st_nlink, info.st_mtime_ns, info.st_ctime_ns, info.st_size) == (
        identity(current), current.st_nlink, current.st_mtime_ns, current.st_ctime_ns, current.st_size)


def owned_directory(stack, path, *, private=False):
    descriptor = os.open(canonical(path), DIR_FLAGS)
    stack.callback(os.close, descriptor)
    info = os.fstat(descriptor)
    need(info.st_uid == os.getuid() and os.path.samestat(info, path.lstat()) and
         (not private or stat.S_IMODE(info.st_mode) == 0o700), "directory identity or ownership differs")
    return descriptor


def portable_leaf_name(name):
    return all(char in " ._-" or unicodedata.category(char)[0] in "LMN" for char in name)


def leaf_name(name, *, allow_leading_underscore=False):
    if not isinstance(name, str) or not name or name.endswith(" "):
        return False
    if not name[0].isalnum() and not (allow_leading_underscore and name[0] == "_"):
        return False
    # Keep separators, volume qualifiers, control characters and Unicode
    # formatting controls out of components that are passed to Git and APFS.
    punctuation = " ._-[](){}!#&+@%=,~*?"
    return len(name.encode()) <= 128 and not any(char in "<>|" for char in name) and all(
        char in punctuation or unicodedata.category(char)[0] in "LMNS" for char in name
    )


def folded_spelling(name):
    return unicodedata.normalize("NFKD", unicodedata.normalize("NFKD", name).casefold())


def folded_rename(names):
    """Map each unambiguous canonical or case-folded leaf to its same-parent peer."""
    groups = {}
    for path in names:
        parent, _, leaf = path.rpartition("/")
        group = (parent, unicodedata.normalize("NFD", leaf).casefold())
        groups.setdefault(group, []).append((path, leaf))
    pairs = {}
    for group in groups.values():
        if len(group) == 2:
            (first_path, first_leaf), (second_path, second_leaf) = group
            if first_leaf != second_leaf:
                pairs[first_path] = second_leaf
                pairs[second_path] = first_leaf
    return pairs


def order_folded_paths(names, alternates, deletions, additions):
    ordered = []
    visited = set()
    for path in sorted(names):
        if path in visited:
            continue
        alternate = alternates.get(path)
        if alternate is None:
            ordered.append(path)
            continue
        parent = path.rpartition("/")[0]
        peer = f"{parent}/{alternate}" if parent else alternate
        first, second = (path, peer) if path in deletions else (peer, path)
        need(first in deletions and second in additions, "folded paths must be a deletion and an addition")
        ordered.extend((first, second))
        visited.update((path, peer))
    return ordered


def manifest_rename(manifest):
    if manifest["schema"] != LARGER_SCHEMA:
        return {}
    return folded_rename([row["path"] for row in manifest["paths"]])


def pull_blob_budget(schema):
    if schema == LARGER_SCHEMA:
        return 2 * MAX_EXPANDED_BLOB_BYTES
    return MAX_EXPANDED_BLOB_BYTES if schema == EXPANDED_SCHEMA else MAX_LARGE_BLOB_BYTES


def pull_file_limit(schema):
    if schema == LARGER_SCHEMA:
        return 2 * MAX_EXPANDED_PAYLOAD
    return MAX_EXPANDED_PAYLOAD if schema == EXPANDED_SCHEMA else MAX_PAYLOAD


def pull_parent_limit(schema, *, legacy_nested=False):
    if schema == LARGER_SCHEMA:
        return LARGER_PARENT_LIMIT
    if schema == EXPANDED_SCHEMA:
        return EXPANDED_PARENT_LIMIT
    if schema in DEEP_SCHEMAS:
        return DEEP_PARENT_LIMIT
    return 3 if legacy_nested else 0


def supported_path(name, *, max_parents, allow_leading_underscore=False):
    if not isinstance(name, str):
        return False
    parts = name.split("/")
    return len(parts) <= max_parents + 1 and all(
        leaf_name(part, allow_leading_underscore=allow_leading_underscore) for part in parts
    )


def required_parents(names):
    return sorted({name[:i] for name in names for i, character in enumerate(name) if character == "/"})


@contextmanager
def worktree_target(root, name, parents=None, *, allow_absent=False, alternate=None):
    parts = name.split("/")
    with ExitStack() as stack:
        directory = root
        for index, component in enumerate(parts[:-1]):
            need(exact_spelling(os.listdir(directory), component), "checkout parent spelling differs")
            child = os.open(component, DIR_FLAGS, dir_fd=directory)
            stack.callback(os.close, child)
            info = os.fstat(child)
            actual = os.stat(component, dir_fd=directory, follow_symlinks=False)
            need(identity(info) == identity(actual) and info.st_dev == os.fstat(root).st_dev and
                 info.st_uid == os.getuid() and (stat.S_IMODE(info.st_mode) & 0o022) == 0,
                 "checkout parent is not an owned ordinary directory")
            need(not any(folded_spelling(entry) == ".git" for entry in os.listdir(child)),
                 "target belongs to a nested Git checkout")
            prefix = "/".join(parts[:index + 1])
            if parents is not None:
                need(parents.get(prefix) == identity(info), "checkout parent changed identity")
            directory = child
        entries = os.listdir(directory)
        leaf = parts[-1]
        matches = folded_matches(entries, leaf)
        need(matches == [leaf] or (allow_absent and (not matches or matches == [alternate])),
             "checkout target spelling differs")
        yield directory, leaf


def capture_parents(root, names, *, missing=(), alternates=None, new_roots=()):
    result = {}
    for prefix in required_parents((*names, *new_roots)):
        # The path check descends only as far as the parent being captured.
        with worktree_target(root, prefix, result) as (parent, leaf):
            descriptor = os.open(leaf, DIR_FLAGS, dir_fd=parent)
            try:
                result[prefix] = identity(os.fstat(descriptor))
            finally:
                os.close(descriptor)
    for name in names:
        with worktree_target(root, name, result, allow_absent=name in missing, alternate=(alternates or {}).get(name)):
            pass
    return result


PREPARED_DIRECTORY = "prepared-directory"
DIRECTORY_RETAINED = "directory-retained.json"


def checkout_parent_present(root, manifest, name):
    with worktree_target(root, name, manifest["parents"], allow_absent=True) as (parent, leaf):
        try:
            info = os.stat(leaf, dir_fd=parent, follow_symlinks=False)
        except FileNotFoundError:
            return False
        need(identity(info) == manifest["parents"][name], "checkout directory was replaced or aliased")
        return True


def created_directories(manifest):
    if "created_parent" in manifest:
        return (manifest["created_parent"],)
    return tuple(manifest.get("created_parents", manifest.get("created_trees", ())))


def created_tree_root(manifest, path):
    return next((root for root in created_directories(manifest) if path.startswith(root + "/")), None)


def created_tree_children(manifest, root):
    return sorted(name for name in manifest["parents"] if name.startswith(root + "/"))


def prepared_directory(manifest, index):
    return PREPARED_DIRECTORY if "created_parent" in manifest else f"{PREPARED_DIRECTORY}-{index}"


def directory_tree_children(manifest, root):
    children = {path: [] for path in (root, *created_tree_children(manifest, root))}
    for path in children:
        if path != root:
            children[path.rpartition("/")[0]].append(path)
    return children


def check_directory_tree(source, source_name, manifest, root, names=()):
    children = directory_tree_children(manifest, root)
    expected = {path: {child.rpartition("/")[2] for child in items} for path, items in children.items()}
    for name in names:
        parent, _, leaf = name.rpartition("/")
        if parent in expected:
            expected[parent].add(leaf)

    def check(directory, leaf, path):
        descriptor = os.open(leaf, DIR_FLAGS, dir_fd=directory)
        try:
            need(identity(os.fstat(descriptor)) == manifest["parents"][path] and
                 set(os.listdir(descriptor)) == expected[path],
                 "created directory contains untracked files or changed identity")
            for child in children[path]:
                check(descriptor, child.rpartition("/")[2], child)
        finally:
            os.close(descriptor)

    check(source, source_name, root)


def check_created_entries(project, manifest, live, names):
    for root in live:
        with worktree_target(project, root, manifest["parents"]) as (parent, leaf):
            check_directory_tree(parent, leaf, manifest, root, names)


def directory_custody(project, journal, manifest, index, name):
    expected = manifest["parents"][name]
    active = checkout_parent_present(project, manifest, name)
    try:
        info = os.stat(prepared_directory(manifest, index), dir_fd=journal, follow_symlinks=False)
    except FileNotFoundError:
        parked = False
    else:
        need(identity(info) == expected, "prepared checkout directory was replaced")
        if "created_trees" in manifest:
            check_directory_tree(journal, prepared_directory(manifest, index), manifest, name)
        parked = True
    need(active != parked, "checkout directory is missing or occupies two slots")
    return active


def live_created_directories(project, journal, manifest):
    directories = created_directories(manifest)
    live = tuple(name for index, name in enumerate(directories) if directory_custody(project, journal, manifest, index, name))
    need(live == directories[:len(live)], "created checkout directories are not a verified prefix")
    return live


def retained_directory(journal, manifest, *, live=None):
    directories = created_directories(manifest)
    if not directories:
        return {}
    try:
        data, _ = owned_file(journal, DIRECTORY_RETAINED, limit=MAX_MANIFEST)
    except FileNotFoundError:
        return {}
    record = json.loads(data)
    operation = pending_operation_id(manifest)
    if "created_parent" in manifest:
        need(record == {"operation": operation} and (live is None or live == directories),
             "retained directory receipt differs")
        return {"retained_directory": directories[0]}
    retained = record.get("directories") if isinstance(record, dict) else None
    need(isinstance(retained, list) and 0 < len(retained) <= len(directories) and
         retained == list(directories[:len(retained)]) and
         record == {"operation": operation, "directories": retained} and (live is None or retained == list(live)),
         "retained directory receipt differs")
    return {"retained_directories": retained}


def active_file(root, manifest, name, *, alternate=None):
    schema = manifest["schema"]
    directory = created_tree_root(manifest, name)
    if directory is not None and not checkout_parent_present(root, manifest, directory):
        return None, None
    may_be_absent = schema in ABSENT_SLOT_SCHEMAS
    limit = pull_file_limit(schema)
    with worktree_target(root, name, manifest.get("parents"), allow_absent=may_be_absent, alternate=alternate) as (directory, leaf):
        if may_be_absent:
            return optional_file(directory, leaf, limit=limit, alternate=alternate)
        return owned_file(directory, leaf, limit=limit)


def optional_file(directory, name, *, limit=MAX_PAYLOAD, alternate=None):
    matches = folded_matches(os.listdir(directory), name)
    if alternate is not None and matches == [alternate]:
        return None, None
    if not matches:
        try:
            os.stat(name, dir_fd=directory, follow_symlinks=False)
        except FileNotFoundError:
            return None, None
        raise Refused("a purportedly absent slot now exists")
    need(matches == [name], "file identity has an aliased path")
    return owned_file(directory, name, limit=limit)


def folded_matches(names, target):
    folded = folded_spelling(target)
    return [name for name in names if folded_spelling(name) == folded]


def exact_spelling(names, target):
    # Require exact persisted spelling in addition to unique case/normalization
    # identity. Never resolve an alternate spelling via APFS's folded lookup.
    return folded_matches(names, target) == [target]


def owned_file(directory, name, *, links=1, limit=MAX_PAYLOAD):
    descriptor = os.open(name, FILE_FLAGS, dir_fd=directory)
    try:
        info = os.fstat(descriptor)
        need(stat.S_ISREG(info.st_mode) and owns(info, links=links) and 0 <= info.st_size <= limit,
             "file kind, ownership or size differs")
        data = bytearray()
        while chunk := os.read(descriptor, min(65_536, limit + 1 - len(data))):
            data.extend(chunk)
            need(len(data) <= limit, "file grew beyond the recovery limit")
        current = os.stat(name, dir_fd=directory, follow_symlinks=False)
        need(len(data) == info.st_size and unchanged(info, os.fstat(descriptor)) and unchanged(info, current),
             "file changed while reading recovery snapshot")
        return bytes(data), identity(info) + [info.st_size, hashlib.sha256(data).hexdigest()]
    finally:
        os.close(descriptor)


def git(root, admin, *args, status=0, limit=16_384, index=None, input_data=None):
    pin = [f"--git-dir={admin}", f"--work-tree={root}"] if admin else []
    environment = dict(GIT_ENV, GIT_INDEX_FILE=os.fspath(index)) if index is not None else GIT_ENV
    result = subprocess.run(
        [GIT, "--no-optional-locks", "-c", "core.hooksPath=/dev/null", "-c", "core.fsmonitor=false",
         "-C", str(root), *pin, *args], env=environment, capture_output=True, timeout=4,
        check=False, **({"stdin": subprocess.DEVNULL} if input_data is None else {"input": input_data}),
    )
    need(result.returncode == status and len(result.stdout) <= limit, "Git did not confirm the recovery layout or ref")
    return result.stdout


def metadata(stack, root):
    project = owned_directory(stack, root)
    marker, _ = owned_file(project, ".git", limit=4096)
    prefix = b"gitdir: /"
    need(marker.startswith(prefix) and marker.endswith(b"\n") and marker.count(b"\n") == 1,
         "project does not have a conventional linked Gitfile")
    admin = Path(os.fsdecode(marker[len(b"gitdir: "):-1]))
    common = admin.parent.parent
    need(admin.parent.name == "worktrees" and common.name == ".git", "invalid linked admin placement")
    entries = owned_directory(stack, admin)
    owned_directory(stack, common)
    primary = common.parent
    need(primary != root, "linked project cannot be the primary checkout")
    need(owned_file(entries, "gitdir", limit=4096)[0] == os.fsencode(root / ".git") + b"\n" and
         owned_file(entries, "commondir", limit=4096)[0] == b"../..\n", "Gitfile backlink differs")
    layout = ("true", str(root), str(admin), str(common))
    actual = git(root, None, "rev-parse", "--is-inside-work-tree", "--show-toplevel",
                 "--absolute-git-dir", "--path-format=absolute", "--git-common-dir")
    need(actual == ("\n".join(layout) + "\n").encode(), "Git reports another worktree")
    primary_layout = git(primary, None, "rev-parse", "--show-toplevel", "--absolute-git-dir",
                         "--path-format=absolute", "--git-common-dir")
    need(primary_layout == f"{primary}\n{common}\n{common}\n".encode(), "primary repository differs")
    return project, entries, admin, primary


def unique_fields(pairs):
    result = {}
    for key, value in pairs:
        need(key not in result, "duplicate manifest key")
        result[key] = value
    return result


def integers(row, count):
    return isinstance(row, list) and len(row) == count and all(type(item) is int and item >= 0 for item in row)


def file_record(row, limit=MAX_PAYLOAD):
    return (isinstance(row, list) and len(row) == 6 and integers(row[:5], 5) and row[4] <= limit and
            isinstance(row[5], str) and DIGEST.fullmatch(row[5]) and stat.S_ISREG(row[3]))


def journal_files(manifest):
    if manifest["schema"] == SCHEMA:
        return [(manifest["leaf"], "swap-file", manifest["file"])]
    return [(row["path"], f"swap-file-{position}", row["file"]) for position, row in enumerate(manifest["paths"])]


def manifest_size_limit(schema):
    if schema == LARGER_SCHEMA:
        return MAX_MANIFEST
    if schema == EXPANDED_SCHEMA:
        return MAX_EXPANDED_MANIFEST
    return MAX_LARGE_MANIFEST if schema in LARGE_PAYLOAD_SCHEMAS else MAX_LEGACY_MANIFEST


def load_manifest(journal, root, admin, owner):
    data, _ = owned_file(journal, "manifest.json", limit=MAX_MANIFEST)
    manifest = json.loads(data, object_pairs_hook=unique_fields)
    need(isinstance(manifest, dict), "unknown recovery schema")
    schema = manifest.get("schema")
    common = {"schema", "directories", "owner", "branch", "tracker", "old", "new", "index", "lock"}
    need(isinstance(schema, str) and schema in FILE_COUNTS and len(data) <= manifest_size_limit(schema),
         "unknown or oversized recovery schema")
    fields = {"leaf", "file"} if schema == SCHEMA else {"paths"}
    if schema in PARENT_SCHEMAS:
        fields.add("parents")
    if schema == LARGER_SCHEMA:
        if "created_parent" in manifest:
            fields.add("created_parent")
        else:
            field = next((name for name in ("created_parents", "created_trees") if name in manifest), None)
            if field:
                directories = manifest[field]
                minimum = 2 if field == "created_parents" else 1
                need(isinstance(directories, list) and minimum <= len(directories) <= max(FILE_COUNTS[schema]) and
                     all(isinstance(name, str) for name in directories) and directories == sorted(set(directories)) and
                     len({folded_spelling(name) for name in directories}) == len(directories),
                     "invalid created checkout directories")
                fields.add(field)
    need(set(manifest) == common | fields, "unknown recovery schema")
    need(manifest["directories"] == [identity(os.fstat(fd)) for fd in (root, admin, journal)] and
         manifest["owner"] == identity(owner), "journal or owner inode differs")
    for field in ("branch", "tracker", "old", "new"):
        need(isinstance(manifest[field], str), "manifest value has wrong type")
    need(manifest["branch"].startswith("refs/heads/") and manifest["tracker"].startswith("refs/remotes/") and
         len(manifest["branch"]) <= 512 and len(manifest["tracker"]) <= 512, "unsupported ref in recovery manifest")
    old, new = manifest["old"], manifest["new"]
    need(OID.fullmatch(old) and OID.fullmatch(new) and len(old) == len(new) and old != new, "invalid commit pair")
    if schema != SCHEMA:
        paths = manifest["paths"]
        need(isinstance(paths, list) and len(paths) in FILE_COUNTS[schema] and
             all(isinstance(row, dict) and set(row) == {"path", "file"} for row in paths), "malformed path list")
    files = journal_files(manifest)
    names = [name for name, _, _ in files]
    max_parents = pull_parent_limit(schema, legacy_nested=schema in PARENT_SCHEMAS)
    need(all(supported_path(name, max_parents=max_parents, allow_leading_underscore=schema == LARGER_SCHEMA)
             for name in names), "unsupported journal paths")
    rename = manifest_rename(manifest)
    need(len(set(names)) == len(names) and len({folded_spelling(name) for name in names}) == len(names) - len(rename) // 2,
         "unsafe or ambiguous paths")
    if schema in PARENT_SCHEMAS:
        parents = manifest["parents"]
        need(isinstance(parents, dict) and sorted(parents) == required_parents(names) and all(
            integers(record, 4) and record[0] == os.fstat(root).st_dev and record[2] == os.getuid() and
            stat.S_ISDIR(record[3]) for record in parents.values()
        ), "invalid recorded checkout parents")
    pairs = [pair for _, _, pair in files] + [manifest["index"]]
    need(all(isinstance(pair, list) and len(pair) == 2 for pair in pairs), "malformed swap slots")
    created = created_directories(manifest)
    nested = "created_trees" in manifest
    for directory in created:
        need(isinstance(directory, str) and (nested or "/" not in directory) and directory in manifest["parents"],
             "invalid created checkout directory")
        need(not any(directory.startswith(other + "/") for other in created), "overlapping created checkout directories")
        children = [(path, pair) for path, _, pair in files if path.startswith(directory + "/")]
        need(children and all((nested or path.rpartition("/")[0] == directory) and
                              pair[0] is None and pair[1] is not None for path, pair in children),
             "created directory must contain only added regular files")
    deletions = {name for name, _, pair in files if pair[0] is not None and pair[1] is None}
    additions = {name for name, _, pair in files if pair[0] is None and pair[1] is not None}
    need(names == order_folded_paths(names, rename, deletions, additions),
         "rename must park the original before adding the new spelling")
    if schema == DELETION_SCHEMA:
        need(any(pair[1] is None for pair in pairs[:-1]) and all(pair[0] is not None for pair in pairs) and
             pairs[-1][1] is not None, "deletion journal does not describe existing originals and indexes")
    elif schema == ADDITION_SCHEMA:
        need(any(pair[0] is None for pair in pairs[:-1]) and all(any(record is not None for record in pair)
             for pair in pairs[:-1]) and None not in pairs[-1], "invalid absence in added file or index slots")
    elif schema == DEEP_CHANGES_SCHEMA:
        need(any(None in pair for pair in pairs[:-1]) and all(any(record is not None for record in pair)
             for pair in pairs[:-1]) and None not in pairs[-1], "invalid absence in deep file or index slots")
    elif schema in EXPANDED_SCHEMAS:
        need(all(any(record is not None for record in pair) for pair in pairs[:-1]) and None not in pairs[-1],
             "invalid absence in expanded file or index slots")
    else:
        need(all(row is not None for pair in pairs for row in pair), "unexpected absent file slot")
    payloads = [row for pair in pairs[:-1] for row in pair if row is not None]
    metadata = pairs[-1] + [manifest["lock"]]
    records = payloads + metadata
    limit = pull_file_limit(schema)
    need(all(file_record(row, limit) for row in payloads) and all(map(file_record, metadata)) and
         len({tuple(value[:2]) for value in records}) == len(records),
         "invalid or aliased recovery fingerprint")
    if schema in LARGE_PAYLOAD_SCHEMAS:
        need(sum(record[4] for record in payloads) <= pull_blob_budget(schema),
             "large Pull archive exceeds its file byte budget")
    need(all(value[0] == os.fstat(journal).st_dev and value[2] == os.getuid() for value in records),
         "swap data must belong to the same volume and owner")
    return manifest


def receipt(journal, slot):
    need(slot in ("completed", "rolled-back"), "only settled journals have an archive identity")
    data, record = owned_file(journal, "manifest.json", limit=MAX_MANIFEST)
    # The manifest digest includes the physical journal identity and inode fingerprints.
    manifest = json.loads(data, object_pairs_hook=unique_fields)
    schema = manifest.get("schema") if isinstance(manifest, dict) else None
    need(isinstance(schema, str) and schema in FILE_COUNTS and len(data) <= manifest_size_limit(schema),
         "unknown or oversized receipt schema")
    return {"schema": manifest["schema"], "slot": slot, "archive_id": f"{slot}-{record[5]}", "manifest": record}


def publication_record(journal):
    return {"event": "git-ref-commit-acknowledged", "record": receipt(journal, "completed")}


def verify_publication(journal):
    record = publication_record(journal)
    data, state = owned_file(journal, PUBLICATION, limit=16_384)
    need(stat.S_IMODE(state[3]) == 0o600 and json.loads(data, object_pairs_hook=unique_fields) == record,
         "publication receipt does not bind this journal")
    return record["record"]["archive_id"]


def verify_receipt(journal, slot):
    expected = receipt(journal, slot)
    data, state = owned_file(journal, SETTLEMENT, limit=16_384)
    need(stat.S_IMODE(state[3]) == 0o600 and json.loads(data, object_pairs_hook=unique_fields) == expected,
         "settlement receipt does not bind this journal")
    return expected["archive_id"]


def history_binding(project, entries, directory, owner):
    return {"schema": SCHEMA, "directories": [identity(os.fstat(fd)) for fd in (project, entries, directory)],
            "owner": identity(owner)}


def verify_history(project, entries, directory, owner):
    data, state = owned_file(directory, "registry.json", limit=4096)
    need(stat.S_IMODE(state[3]) == 0o600 and json.loads(data, object_pairs_hook=unique_fields) ==
         history_binding(project, entries, directory, owner), "archive history identity differs")


def retained_archive(journal, manifest, slot, *, linked_index_lock=False):
    role = 0 if slot == "completed" else 1
    schema = manifest["schema"]
    remaining = pull_blob_budget(schema) if schema in EXPANDED_SCHEMAS else len(journal_files(manifest)) * MAX_PAYLOAD
    files = {}
    for name, parked, pair in journal_files(manifest):
        if pair[role] is None:
            need(optional_file(journal, parked)[1] is None, "an absent retained slot acquired a file")
            continue
        data, record = owned_file(journal, parked, limit=min(pull_file_limit(schema), remaining))
        remaining -= len(data)
        need(record[:4] == pair[role][:4], "retained file inode differs")
        files[name] = (parked, data, record, record != pair[role])
    retained_index = manifest["index"][role]
    _, archived_index = owned_file(journal, "swap-index")
    need(archived_index[:4] == retained_index[:4] and
         owned_file(journal, "lock-owner", links=2 if linked_index_lock else 1, limit=4096)[1] == manifest["lock"],
         "retained index or lock-owner inode differs")
    return files, archived_index != retained_index


def copy_selected(stack, root, primary, journal, files, destination, selected):
    if selected is None and len(files) == 1:
        selected = next(iter(files))
    need(selected in files, "select a recorded retained file with --file")
    parked, data, fingerprint, _ = files[selected]
    need(owned_file(journal, parked, limit=len(data)) == (data, fingerprint), "retained inode changed before copy")
    return {"copy": archive_copy(stack, root, primary, destination, data), "sha256": hashlib.sha256(data).hexdigest()}


def copy_retained_index(stack, root, primary, journal, original, destination):
    data, fingerprint = owned_file(journal, "swap-index")
    need(fingerprint[:4] == original[:4], "retained index inode differs")
    return {"copy": archive_copy(stack, root, primary, destination, data, name="godot-kotlin-retained-index.bin"),
            "sha256": fingerprint[5], "retained_index_bytes_changed": fingerprint != original}


def observe(directory, name, *, limit=MAX_PAYLOAD):
    try:
        return owned_file(directory, name, limit=limit)
    except (OSError, Refused):
        return None, None


def orientation(active, parked, expected):
    pair = [active, parked]
    if pair == expected:
        return "old"
    if pair == expected[::-1]:
        return "new"
    return "foreign"


def direct_refs(root, admin, manifest, *, expected_tracker=None):
    branch, tracker = manifest["branch"], manifest["tracker"]
    for ref in (branch, tracker):
        git(root, admin, "check-ref-format", ref)
        git(root, admin, "symbolic-ref", "--quiet", "--no-recurse", ref, status=1)
    need(git(root, admin, "symbolic-ref", "--quiet", "--no-recurse", "HEAD") == branch.encode() + b"\n",
         "HEAD no longer occupies the recorded branch")
    refs = tuple(git(root, admin, "show-ref", "--verify", "--hash", ref).decode("ascii").strip()
                 for ref in (branch, tracker))
    tracker_tip = manifest["new"] if expected_tracker is None else expected_tracker
    need(refs[0] in (manifest["old"], manifest["new"]) and refs[1] == tracker_tip,
         "the recorded branch or tracker has changed")
    for oid in (manifest["old"], manifest["new"]):
        need(git(root, admin, "cat-file", "-t", oid) == b"commit\n", "recorded commit is no longer available")
    return refs


def verify_tracker_descendant(root, admin, incoming, tracker):
    need(git(root, admin, "cat-file", "-t", tracker) == b"commit\n",
         "expected tracker does not point to a commit")
    git(root, admin, "merge-base", "--is-ancestor", incoming, tracker)


def optional_git_parents(paths, missing):
    # Directories are untracked; only a subtree whose selected leaves are
    # all absent may disappear from this side of the verified Git tree.
    return set(required_parents(paths)) - set(required_parents(path for path in paths if path not in missing))


def verified_git_trees(root, admin, revision, parents, *, optional=(), limit=8 * MAX_PROOF_METADATA):
    queries = (revision + "^{tree}", *(f"{revision}:{parent}" for parent in parents))
    requests = b"".join(os.fsencode(query) + b"\n" for query in queries)
    metadata = git(root, admin, "cat-file", "--batch-check", input_data=requests, limit=MAX_MANIFEST)
    headers = metadata.splitlines(keepends=True)
    need(len(headers) == len(queries), "incomplete Git tree batch")
    sizes = []
    for parent, query, header in zip(("", *parents), queries, headers, strict=True):
        if parent in optional and header == os.fsencode(query) + b" missing\n":
            sizes.append(None)
            continue
        fields = header.rstrip(b"\n").split(b" ")
        need(len(fields) == 3 and fields[1] == b"tree" and len(fields[0]) == len(revision) and
             OID.fullmatch(fields[0].decode("ascii")) and fields[2].isdigit(),
             "a changed path has a missing or non-directory Git parent")
        size = int(fields[2])
        need(size <= MAX_PROOF_METADATA, "Git parent tree exceeds the path proof size")
        sizes.append(size)
    expected = len(metadata) + sum(size + 1 for size in sizes if size is not None)
    need(expected <= limit, "Git parent tree batch exceeds the path proof budget")
    payload = git(root, admin, "cat-file", "--batch", input_data=requests, limit=expected)
    need(len(payload) == expected, "incomplete Git parent tree payload")
    result = {}
    start = 0
    for parent, header, size in zip(("", *parents), headers, sizes, strict=True):
        begin = start + len(header)
        need(payload[start:begin] == header, "Git parent tree metadata changed")
        if size is None:
            start = begin
            continue
        end = begin + size
        oid = header.partition(b" ")[0].decode("ascii")
        data = payload[begin:end]
        need(payload[end:end + 1] == b"\n" and proof_git_oid("tree", data, len(oid)) == oid,
             "Git parent tree payload does not match its ID")
        result[parent] = (oid, data)
        start = end + 1
    return result


def verify_root_spellings(root, admin, revisions, paths, *, old_missing=(), new_missing=(), larger=False):
    paths = tuple(paths)
    saved = {}
    alternates = folded_rename(paths) if larger else {}
    for revision, missing in zip(revisions, (old_missing, new_missing), strict=True):
        names_by_parent = {}
        absent_parents = set()
        if larger:
            optional = optional_git_parents(paths, missing)
            trees = verified_git_trees(root, admin, revision, required_parents(paths), optional=optional)
            names_by_parent = {parent: [os.fsdecode(name) for name in root_tree_entries(data, len(oid) // 2)]
                               for parent, (oid, data) in trees.items()}
            absent_parents = optional - trees.keys()
            names_by_parent.update((path, []) for path in absent_parents)
            saved.update(trees.values())
        for path in paths:
            parents = (*required_parents([path]), path)
            for item in parents:
                parent, _, leaf = item.rpartition("/")
                if parent not in names_by_parent:
                    tree = f"{revision}:{parent}" if parent else revision
                    names_by_parent[parent] = os.fsdecode(git(
                        root, admin, "ls-tree", "-z", "--name-only", tree, limit=MAX_PROOF_METADATA,
                    )).split("\0")[:-1]
                entries = names_by_parent[parent]
                if item in missing or item in absent_parents:
                    matches = folded_matches(entries, leaf)
                    need(not matches or (item in alternates and matches == [alternates[item]]),
                         "an absent Git path has an aliased target path")
                else:
                    need(exact_spelling(entries, leaf), "a Git tree has an aliased target path")
    return saved


def verify_recorded_blobs(root, admin, commit, files, role, limit, *, retain=False):
    # One literal query supplies every expected leaf. Unexpected descendants,
    # missing leaves and aliased names cannot be substituted for a recorded path.
    names = [name for name, _, _ in files]
    raw = git(root, admin, "--literal-pathspecs", "ls-tree", "-r", "-z", commit, "--", *names, limit=limit)
    leaves = {}
    for row in raw.split(b"\0")[:-1]:
        header, separator, name = row.partition(b"\t")
        need(separator and name not in leaves, "invalid recorded Git tree entry")
        leaves[name] = header.split(b" ")
    objects = {}
    for name, _, pair in files:
        record = pair[role]
        fields = leaves.pop(name.encode(), None)
        if record is None:
            need(fields is None, "expected absent path is still in the Git commit")
            continue
        mode = b"100755" if record[3] & stat.S_IXUSR else b"100644"
        need(fields is not None and len(fields) == 3 and fields[:2] == [mode, b"blob"],
             "recorded path is not an ordinary tracked file")
        oid = fields[2]
        need(len(oid) == len(commit) and OID.fullmatch(oid.decode("ascii")), "invalid recorded blob ID")
        fingerprint = (record[4], record[5])
        need(objects.setdefault(oid, fingerprint) == fingerprint, "recorded Git blob fingerprints disagree")
    need(not leaves, "recorded Git tree contains unexpected descendants")
    if not objects:
        return {}
    ids = b"".join(oid + b"\n" for oid in objects)
    headers = [oid + f" blob {size}\n".encode() for oid, (size, _) in objects.items()]
    expected = b"".join(headers)
    actual = git(root, admin, "cat-file", "--batch-check", input_data=ids, limit=len(expected))
    need(actual == expected, "recorded file size disagrees with the Git commit")
    expected_size = len(expected) + sum(size + 1 for size, _ in objects.values())
    blobs = git(root, admin, "cat-file", "--batch", input_data=ids, limit=expected_size)
    need(len(blobs) == expected_size, "incomplete recorded Git blobs")
    start = 0
    saved = {}
    for oid, header, (size, digest) in zip(objects, headers, objects.values(), strict=True):
        offset = start + len(header)
        end = offset + size
        data = memoryview(blobs)[offset:end]
        need(blobs[start:offset] == header and blobs[end:end + 1] == b"\n" and
             hashlib.sha256(data).hexdigest() == digest,
             "recorded file digest disagrees with the Git commit")
        if retain:
            saved[oid.decode("ascii")] = data
        start = end + 1
    return saved


def verify_commit_pair(root, admin, manifest, *, retain_blobs=False):
    old, new = manifest["old"], manifest["new"]
    files = journal_files(manifest)
    git(root, admin, "merge-base", "--is-ancestor", old, new)
    larger = manifest["schema"] == LARGER_SCHEMA
    trees = verify_root_spellings(root, admin, (old, new), (name for name, _, _ in files),
                                  old_missing={name for name, _, pair in files if pair[0] is None},
                                  new_missing={name for name, _, pair in files if pair[1] is None},
                                  larger=larger)
    needed = git(root, admin, "diff-tree", "-r", "-z", "--no-commit-id", "--name-only", "--no-renames", old, new,
                 limit=manifest_size_limit(manifest["schema"]))
    names = [name for name, _, _ in files]
    if manifest_rename(manifest):
        names.sort()
    need(needed == b"".join(name.encode() + b"\0" for name in names),
         "commit pair changes paths outside the recorded files")
    created = created_directories(manifest)
    if created:
        need(not git(root, admin, "--literal-pathspecs", "ls-tree", "-z", old, "--", *created),
             "created checkout directory already exists in the original commit")
    if manifest["schema"] in (EXPANDED_SCHEMA, LARGER_SCHEMA):
        # A bounded literal Git batch proves the complete leaf set for each side.
        retain_objects = larger and retain_blobs
        saved = trees if retain_objects else {}
        limit = manifest_size_limit(manifest["schema"])
        for role, commit in enumerate((old, new)):
            saved.update(verify_recorded_blobs(root, admin, commit, files, role, limit, retain=retain_objects))
        return saved if larger else None
    for leaf, _, pair in files:
        for commit, record in zip((old, new), pair, strict=True):
            leaf_type = git(root, admin, "--literal-pathspecs", "ls-tree", "-z", commit, "--", leaf)
            if record is None:
                need(not leaf_type, "expected absent path is still in the Git commit")
                continue
            mode = b"100755" if record[3] & stat.S_IXUSR else b"100644"
            parts = leaf_type.split(b"\t")
            need(len(parts) == 2 and parts[1] == leaf.encode() + b"\0", "recorded file is missing from the commit")
            fields = parts[0].split(b" ")
            need(len(fields) == 3 and fields[:2] == [mode, b"blob"] and OID.fullmatch(fields[2].decode("ascii")),
                 "recorded path is not an ordinary tracked file")
            object_id = fields[2].decode("ascii")
            need(git(root, admin, "cat-file", "-s", object_id).decode("ascii").strip() == str(record[4]),
                 "recorded file size disagrees with the Git commit")
            blob = git(root, admin, "cat-file", "blob", object_id, limit=record[4])
            need(hashlib.sha256(blob).hexdigest() == record[5], "recorded file digest disagrees with the Git commit")



class ProofTooLarge(RuntimeError):
    """A large commit or tree remains supported via live Git verification."""


def proof_git_oid(kind, data, width):
    header = f"{kind} {len(data)}".encode() + b"\0"
    digest = hashlib.new("sha1" if width == 40 else "sha256", header)
    digest.update(data)
    return digest.hexdigest()


def root_tree_entries(data, width):
    entries = {}
    cursor = 0
    while cursor < len(data):
        end = data.find(b"\0", cursor)
        split = data.find(b" ", cursor, end) if end >= 0 else -1
        oid_start = end + 1
        need(cursor < split < end - 1 and oid_start + width <= len(data), "invalid raw Git root tree")
        path = data[split + 1:end]
        need(b"/" not in path and path not in entries, "duplicate or nested Git root entry")
        entries[path] = data[cursor:split], data[oid_start:oid_start + width].hex()
        cursor = oid_start + width
    return entries


def verify_object_proof(manifest, payload):
    files = journal_files(manifest)
    alternates = manifest_rename(manifest)
    paths = [name for name, _, _ in files]
    parents = required_parents(paths)
    expected_changes = {}
    for path in (*parents, *paths):
        parent, _, leaf = path.rpartition("/")
        expected_changes.setdefault(parent, set()).add(leaf.encode())
    trees = []
    for role, commit_oid in enumerate((manifest["old"], manifest["new"])):
        def object_bytes(label, kind, oid, cap):
            data = payload(label, kind, oid, cap)
            need(len(data) <= cap and proof_git_oid(kind, data, len(oid)) == oid,
                 "archived Git object does not match its ID")
            return data

        commit = object_bytes(f"commit-{role}", "commit", commit_oid, MAX_PROOF_METADATA)
        header, separator, _ = commit.partition(b"\n")
        tree_oid = header.removeprefix(b"tree ").decode("ascii")
        need(separator and header.startswith(b"tree ") and OID.fullmatch(tree_oid) and len(tree_oid) == len(commit_oid),
             "archived commit has no matching root tree")
        tree = object_bytes(f"tree-{role}", "tree", tree_oid, MAX_PROOF_METADATA)
        width = len(tree_oid) // 2
        entries = {"": root_tree_entries(tree, width)}
        remaining = 4 * MAX_PROOF_METADATA - len(tree)
        optional = optional_git_parents(paths, {name for name, _, pair in files if pair[role] is None}) \
            if manifest["schema"] == LARGER_SCHEMA else set()
        for i, name in enumerate(parents):
            parent, _, leaf = name.rpartition("/")
            table = entries[parent]
            entry = table.get(leaf.encode())
            spellings = [os.fsdecode(path) for path in table]
            if role == 0 and name in created_directories(manifest):
                need(entry is None, "archived tree contains an unexpected checkout directory")
            if entry is None and name in optional:
                need(not folded_matches(spellings, leaf), "an archived absent Git parent is aliased")
                entries[name] = {}
                continue
            need(entry is not None and entry[0] == b"40000" and exact_spelling(spellings, leaf),
                 "archived Git parent tree is missing or aliased")
            data = object_bytes(f"tree-{role}-{i}", "tree", entry[1], min(MAX_PROOF_METADATA, remaining))
            remaining -= len(data)
            entries[name] = root_tree_entries(data, width)
        trees.append(entries)
        for i, (name, _, pair) in enumerate(files):
            record = pair[role]
            parent, _, leaf = name.rpartition("/")
            table = entries[parent]
            names = [os.fsdecode(path) for path in table]
            if record is None:
                matches = folded_matches(names, leaf)
                alternate = alternates.get(name)
                need(not matches or (alternate is not None and matches == [alternate]),
                     "an archived absence still has a matching path")
                continue
            need(exact_spelling(names, leaf), "an archived Git tree has an aliased target path")
            entry = table.get(leaf.encode())
            mode = b"100755" if record[3] & stat.S_IXUSR else b"100644"
            need(entry is not None and entry[0] == mode, "archived tree does not contain the recorded ordinary file")
            blob = object_bytes(f"blob-{role}-{i}", "blob", entry[1], record[4])
            need(len(blob) == record[4] and hashlib.sha256(blob).hexdigest() == record[5],
                 "archived Git blob differs from the recorded file digest")
    for parent, expected in expected_changes.items():
        old, new = (revision[parent] for revision in trees)
        changed = {path for path in old.keys() | new.keys() if old.get(path) != new.get(path)}
        need(changed == expected, "archived Git trees changed unrecorded paths")

def prepare_object_proof(root, admin, manifest, *, verified_objects=None):
    objects = {}

    def payload(label, kind, oid, cap):
        if kind != "commit" and verified_objects is not None:
            data = verified_objects.get(oid)
            need(data is not None, "Git object is missing from the verified commit pair")
            if kind == "tree" and len(data) > cap:
                raise ProofTooLarge()
            need(len(data) <= cap, "Git object exceeds the archived size")
            objects[label] = data
            return data
        need(git(root, admin, "cat-file", "-t", oid) == kind.encode() + b"\n", "Git object has the wrong type")
        size = int(git(root, admin, "cat-file", "-s", oid))
        if kind in ("commit", "tree") and size > cap:
            raise ProofTooLarge()
        need(0 <= size <= cap, "Git object exceeds the archived size")
        data = git(root, admin, "cat-file", kind, oid, limit=size)
        need(len(data) == size, "Git object size changed")
        objects[label] = data
        return data

    try:
        verify_object_proof(manifest, payload)
    except ProofTooLarge:
        return None
    return objects


def verify_archived_proof(directory, manifest):
    def payload(label, _kind, _oid, cap):
        data, record = owned_file(directory, label, limit=cap)
        need(stat.S_IMODE(record[3]) == 0o600, "archived proof object is not private")
        return data

    verify_object_proof(manifest, payload)


def historical_objects(root, admin, manifest):
    ids = manifest["old"], manifest["new"]
    response = git(root, admin, "cat-file", "--batch-check=%(objectname) %(objecttype)",
                   input_data=("\n".join(ids) + "\n").encode())
    rows = response.splitlines()
    need(len(rows) == len(ids) and all(row in (oid.encode() + b" commit", oid.encode() + b" missing")
         for row, oid in zip(rows, ids, strict=True)), "unexpected historic Git object status")
    return all(row.endswith(b" commit") for row in rows)


def verify_historical_objects(stack, root, admin, path, journal, manifest):
    if historical_objects(root, admin, manifest):
        verify_commit_pair(root, admin, manifest)
        return False
    proof = owned_directory(stack, path / OBJECT_PROOF, private=True)
    verify_archived_proof(proof, manifest)
    need(identity(os.fstat(proof)) == identity(os.stat(OBJECT_PROOF, dir_fd=journal, follow_symlinks=False)),
         "archived Git proof location changed")
    return True


def verify_branch_owner(root, admin, manifest, branch_oid):
    registry = git(root, admin, "worktree", "list", "--porcelain", "-z")
    branch = b"branch " + manifest["branch"].encode()
    records = [entry.split(b"\0") for entry in registry.split(b"\0\0") if entry]
    owners = [entry for entry in records if branch in entry]
    need(owners == [[b"worktree " + os.fsencode(root), b"HEAD " + branch_oid.encode(), branch]],
         "linked checkout is not the sole registered branch owner")


def archive_copy(stack, root, primary, output, data, *, name="godot-kotlin-retained-file.bin"):
    destination = owned_directory(stack, output, private=True)
    need(not output.is_relative_to(root) and not output.is_relative_to(primary),
         "archive destination must be outside both Git checkouts")
    existing = subprocess.run([GIT, "-C", str(output), "rev-parse", "--git-dir"], env=GIT_ENV,
                              capture_output=True, timeout=4, check=False, stdin=subprocess.DEVNULL)
    need(existing.returncode == 128 and b"not a git repository" in existing.stderr,
         "archive destination is inside a Git repository")
    staging = f".godot-kotlin-copy-{secrets.token_hex(16)}"
    descriptor = os.open(staging, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=destination)
    staged = os.fstat(descriptor)
    try:
        with os.fdopen(descriptor, "wb") as copy:
            need(copy.write(data) == len(data), "short archive write")
            copy.flush()
            os.fsync(copy.fileno())
            current = os.stat(staging, dir_fd=destination, follow_symlinks=False)
            need(os.path.samestat(staged, current) and os.path.samestat(os.fstat(destination), output.lstat()),
                 "archive staging or destination inode changed")
            # Atomic, non-clobbering publication. An interruption leaves at worst a private staging file.
            os.link(staging, name, src_dir_fd=destination, dst_dir_fd=destination, follow_symlinks=False)
            os.fsync(destination)
            published, fingerprint = owned_file(destination, name, links=2, limit=len(data))
            need(fingerprint[:2] == identity(staged)[:2] and published == data, "archive copy changed after publication")
    finally:
        try:
            current = os.stat(staging, dir_fd=destination, follow_symlinks=False)
            if os.path.samestat(staged, current):
                os.unlink(staging, dir_fd=destination)
        except FileNotFoundError:
            pass
    return str(output / name)


def pending_orientation(prefix, count, index, lock):
    if prefix is None or (index != "old" and (index != "new" or prefix != count)):
        return False
    # Before any swap the recovery writer can acquire a new lock. Afterwards
    # it will continue only with the original hard link to the journal owner.
    return lock == "owned" or (lock == "absent" and prefix == 0 and index == "old")


def inspect_multiple(stack, root, primary, project, entries, journal, manifest, refs, slot, destination, selected, check_snapshot):
    files = {}
    copies = {}
    schema = manifest["schema"]
    rows = journal_files(manifest)
    alternates = manifest_rename(manifest)
    remaining = pull_blob_budget(schema) if schema in EXPANDED_SCHEMAS else len(rows) * MAX_PAYLOAD
    for name, parked_name, pair in rows:
        try:
            data, parked = optional_file(journal, parked_name, limit=min(pull_file_limit(schema), remaining))
        except (OSError, Refused):
            data, parked = None, False
        try:
            _, active = active_file(project, manifest, name, alternate=alternates.get(name))
        except (OSError, Refused):
            active = False
        state = orientation(active, parked, pair)
        original = isinstance(parked, list) and pair[0] is not None and parked[:4] == pair[0][:4]
        incoming = isinstance(parked, list) and pair[1] is not None and parked[:4] == pair[1][:4]
        if refs[0] == manifest["new"] and original and active == pair[1]:
            state = "new"
        if slot == "rolled-back" and incoming and active == pair[0]:
            state = "old"
        role = 1 if slot == "rolled-back" else 0
        eligible = incoming if role else original
        edited = eligible and parked != pair[role]
        files[name] = {"file": state, "retained": eligible, "retained_bytes_changed": edited}
        if eligible:
            remaining -= len(data)
            copies[name] = (parked_name, data, parked, edited)
    _, parked_index = observe(journal, "swap-index")
    _, active_index = observe(entries, "index")
    index = orientation(active_index, parked_index, manifest["index"])
    lock = index_lock_state(entries, journal, manifest)
    check_snapshot()
    states = [row["file"] for row in files.values()]
    prefix = states.count("new")
    proven = states == ["new"] * prefix + ["old"] * (len(states) - prefix)
    disposition = "foreign"
    created = created_directories(manifest)
    if created:
        try:
            live = live_created_directories(project, journal, manifest)
            if len(live) != len(created):
                proven = proven and prefix == 0 and index == "old"
            if live and slot == "pending" and refs[0] == manifest["old"]:
                check_created_entries(project, manifest, live, list(files)[:prefix])
                proven = proven and (lock == "owned" or bool(retained_directory(journal, manifest, live=live)))
            if slot == "rolled-back":
                proven = proven and (not live or bool(retained_directory(journal, manifest, live=live)))
        except (OSError, Refused):
            proven = False
    if lock != "foreign" and proven:
        if slot == "pending" and refs[0] == manifest["old"] and pending_orientation(prefix, len(files), index, lock):
            disposition = "pending"
        if slot != "rolled-back" and refs[0] == manifest["new"] and index == "new" and prefix == len(files):
            disposition = "published"
        if slot == "rolled-back" and refs[0] == manifest["old"] and lock == "absent" and index == "old" and prefix == 0:
            disposition = "rolled-back"
    result = {"schema": manifest["schema"], "state": disposition, "files": files, "index": index, "index_lock": lock}
    if slot == "rolled-back" and disposition == "rolled-back":
        result.update(retained_directory(journal, manifest))
    if destination is not None:
        need(selected is not None, "multi-file copy-out requires --file")
        result.update(copy_selected(stack, root, primary, journal, copies, destination, selected))
    return result


def index_lock_state(entries, journal, manifest):
    try:
        _, lock = owned_file(entries, "index.lock", links=2, limit=4096)
    except FileNotFoundError:
        lock = None
    except (OSError, Refused):
        return "foreign"
    try:
        _, owner = owned_file(journal, "lock-owner", links=1 if lock is None else 2, limit=4096)
    except (OSError, Refused):
        return "foreign"
    if owner != manifest["lock"] or (lock is not None and lock != owner):
        return "foreign"
    return "absent" if lock is None else "owned"


def pending_operation_id(manifest):
    # The validated manifest includes the checkout, owner and journal directory
    # identities and the exact tracked path and index fingerprints.
    return hashlib.sha256(json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def inspect(root, *, slot, destination=None, selected=None, identify_operation=False):
    with ExitStack() as stack:
        project, entries, admin, primary = metadata(stack, root)
        journal_path = admin / SLOTS[slot]
        try:
            os.stat(SLOTS[slot], dir_fd=entries, follow_symlinks=False)
        except FileNotFoundError:
            need(destination is None, "no retained journal to copy")
            return {"state": "none", "schema": SCHEMA}
        journal = owned_directory(stack, journal_path, private=True)
        owner_fd = os.open(OWNER, FILE_FLAGS, dir_fd=entries)
        stack.callback(os.close, owner_fd)
        owner = os.fstat(owner_fd)
        need(stat.S_ISREG(owner.st_mode) and owns(owner) and stat.S_IMODE(owner.st_mode) == 0o600,
             "unsafe recovery owner file")
        fcntl.flock(owner_fd, fcntl.LOCK_SH | fcntl.LOCK_NB)
        manifest = load_manifest(journal, project, entries, owner)
        expected_tracker = None
        if identify_operation:
            tracker = git(root, admin, "show-ref", "--verify", "--hash", manifest["tracker"]).decode("ascii").strip()
            need(OID.fullmatch(tracker) and len(tracker) == len(manifest["new"]), "invalid tracker commit ID")
            if tracker != manifest["new"]:
                expected_tracker = tracker
        refs = direct_refs(root, admin, manifest, expected_tracker=expected_tracker)
        if expected_tracker is not None:
            need(refs[0] == manifest["new"], "the linked Pull has not published at the recorded branch tip")
            verify_tracker_descendant(root, admin, manifest["new"], expected_tracker)
        verify_commit_pair(root, admin, manifest)
        verify_branch_owner(root, admin, manifest, refs[0])

        def check_snapshot():
            need(identity(owner) == identity(os.stat(OWNER, dir_fd=entries, follow_symlinks=False)) and
                 identity(os.fstat(project)) == identity(root.lstat()) and identity(os.fstat(entries)) == identity(admin.lstat()) and
                 identity(os.fstat(journal)) == identity(journal_path.lstat()) and
                 refs == direct_refs(root, admin, manifest, expected_tracker=expected_tracker), "snapshot identity changed")

        def report(result):
            if identify_operation and result["state"] in ("pending", "published"):
                result["operation"] = {
                    "id": pending_operation_id(manifest), "state": result["state"],
                    "old": manifest["old"], "incoming": manifest["new"], "tracker": manifest["tracker"],
                    "files": [name for name, _, _ in journal_files(manifest)],
                }
                if expected_tracker is not None:
                    result["operation"]["expected_tracker"] = expected_tracker
            return result

        if manifest["schema"] != SCHEMA:
            result = inspect_multiple(stack, root, primary, project, entries, journal, manifest, refs, slot,
                                      destination, selected, check_snapshot)
            return report(result)
        need(selected is None or selected == manifest["leaf"], "requested retained file differs")
        data, parked = observe(journal, "swap-file")
        _, active = observe(project, manifest["leaf"]) if exact_spelling(os.listdir(project), manifest["leaf"]) else (None, None)
        _, parked_index = observe(journal, "swap-index")
        _, index = observe(entries, "index")
        file_state = orientation(active, parked, manifest["file"])
        index_state = orientation(index, parked_index, manifest["index"])
        lock_state = index_lock_state(entries, journal, manifest)
        check_snapshot()
        original, incoming = manifest["file"]
        retained = parked is not None and parked[:4] == original[:4]
        retained_incoming = parked is not None and parked[:4] == incoming[:4]
        disposition = "foreign"
        if lock_state != "foreign":
            prefix = {"old": 0, "new": 1}.get(file_state)
            if (refs[0] == manifest["old"] and slot == "pending" and
                    pending_orientation(prefix, 1, index_state, lock_state)):
                disposition = "pending"
            if refs[0] == manifest["new"] and index_state == "new" and retained and active == manifest["file"][1]:
                disposition = "published"
            if slot == "rolled-back" and refs[0] == manifest["old"] and index_state == "old" and lock_state == "absent" and (
                retained_incoming and active == original
            ):
                disposition = "rolled-back"
        result = {"schema": SCHEMA, "state": disposition, "file": file_state, "index": index_state, "index_lock": lock_state,
                  "retained_preimage": retained, "retained_bytes_changed": retained and parked != original}
        if slot == "rolled-back":
            result["retained_incoming"] = retained_incoming
            result["retained_incoming_bytes_changed"] = retained_incoming and parked != incoming
        if destination is not None:
            need(retained_incoming if slot == "rolled-back" else retained, "the archived inode cannot be verified")
            need(observe(journal, "swap-file") == (data, parked), "retained inode changed before copy")
            result["copy"] = archive_copy(stack, root, primary, destination, data)
            result["sha256"] = hashlib.sha256(data).hexdigest()
        return report(result)


def copy_bundle(stack, root, primary, journal, files, destination):
    need(len(files) >= 2 or any("/" in name for name in files), "bundle requires multiple files or a nested path")
    buffer = io.BytesIO()
    with ZipFile(buffer, "w", compression=ZIP_STORED, allowZip64=False) as bundle:
        for name, (_, data, fingerprint, _) in files.items():
            entry = ZipInfo(name)
            entry.create_system = 3
            entry.external_attr = fingerprint[3] << 16
            bundle.writestr(entry, data)
    # Recheck every retained inode after collecting the complete bundle. As with
    # single-file copy-out, later outside writes remain on the original inode.
    for parked, data, fingerprint, _ in files.values():
        need(owned_file(journal, parked, limit=len(data)) == (data, fingerprint), "retained inode changed before bundle copy")
    payload = buffer.getvalue()
    return {
        "bundle": archive_copy(stack, root, primary, destination, payload, name="godot-kotlin-retained-files.zip"),
        "bundle_sha256": hashlib.sha256(payload).hexdigest(),
        "bundle_files": {name: {"sha256": fingerprint[5], "retained_bytes_changed": edited}
                         for name, (_, _, fingerprint, edited) in files.items()},
    }


def open_recovery_owner(stack, entries):
    owner_fd = os.open(OWNER, FILE_FLAGS, dir_fd=entries)
    stack.callback(os.close, owner_fd)
    owner = os.fstat(owner_fd)
    need(stat.S_ISREG(owner.st_mode) and owns(owner) and stat.S_IMODE(owner.st_mode) == 0o600,
         "unsafe recovery owner file")
    fcntl.flock(owner_fd, fcntl.LOCK_SH | fcntl.LOCK_NB)
    owner_snapshot = owned_file(entries, OWNER, limit=256)
    need(owner_snapshot[0] == OWNER_RECORD and owner_snapshot[1][:4] == identity(owner), "archive owner identity differs")
    return owner, owner_snapshot


def inspect_pending_preimages(root, destination=None, *, selected=None, bundle=False, copy_index=False,
                              expected_operation=None):
    need(not bundle or (destination is not None and selected is None),
         "bundle requires a destination and cannot select a file")
    need(not copy_index or (destination is not None and not bundle and selected is None),
         "index copy requires a destination and cannot select or bundle files")
    with ExitStack() as stack:
        project, entries, admin, primary = metadata(stack, root)
        owner, owner_snapshot = open_recovery_owner(stack, entries)
        name = SLOTS["pending"]
        journal = owned_directory(stack, admin / name, private=True)
        # Identity and original bytes are tied to the recorded Git commit pair.
        # No live ref or index orientation is inferred from the parked files.
        manifest = load_manifest(journal, project, entries, owner)
        operation = pending_operation_id(manifest)
        need(expected_operation is None or operation == expected_operation,
             "pending journal changed since inspection")
        archived_proof = verify_historical_objects(stack, root, admin, admin / name, journal, manifest)
        rows = journal_files(manifest)
        schema = manifest["schema"]
        remaining = pull_blob_budget(schema) if schema in EXPANDED_SCHEMAS else len(rows) * MAX_PAYLOAD
        files = {}
        for path, parked, (original, _) in rows:
            data, record = observe(journal, parked, limit=min(pull_file_limit(schema), remaining))
            if original is not None and record is not None and record[:4] == original[:4]:
                remaining -= len(data)
                files[path] = (parked, data, record, record != original)
        original_index = manifest["index"][0]
        _, parked_index = observe(journal, "swap-index")
        index_available = parked_index is not None and parked_index[:4] == original_index[:4]
        need(files or index_available, "no parked original inode can be verified")
        need(owned_file(entries, OWNER, limit=256) == owner_snapshot and
             identity(os.fstat(project)) == identity(root.lstat()) and
             identity(os.fstat(entries)) == identity(admin.lstat()) and
             identity(os.fstat(journal)) == identity(os.stat(name, dir_fd=entries, follow_symlinks=False)) and
             load_manifest(journal, project, entries, owner) == manifest, "pending journal or owner identity changed")
        all_originals = len(files) == sum(original is not None for _, _, (original, _) in rows)
        bundle_available = all_originals and (len(files) >= 2 or any("/" in path for path in files))
        result = {"schema": manifest["schema"], "state": "pending-preimages",
                  "old": manifest["old"], "incoming": manifest["new"], "path_count": len(rows),
                  "operation_id": operation, "bundle_available": bundle_available,
                  "index_available": index_available,
                  "retained_index_bytes_changed": index_available and parked_index != original_index,
                  "files": {path: {"retained_bytes_changed": row[3]} for path, row in files.items()}}
        if archived_proof:
            result["object_proof"] = "archived"
        if copy_index:
            need(index_available, "the original index inode is not parked")
            result.update(copy_retained_index(stack, root, primary, journal, original_index, destination))
        elif bundle:
            need(all_originals, "bundle requires every recorded original inode")
            result.update(copy_bundle(stack, root, primary, journal, files, destination))
        elif destination is not None:
            need(len(rows) == 1 or selected is not None, "multi-file copy-out requires --file")
            result.update(copy_selected(stack, root, primary, journal, files, destination, selected))
        return result


def publication_reflog_message(manifest):
    return "Godot linked explicit Pull " + pending_operation_id(manifest)


def pending_publication_evidence(root, admin, journal, manifest):
    if optional_file(journal, SETTLEMENT)[1] is not None:
        return "settlement", verify_receipt(journal, "completed")
    if optional_file(journal, PUBLICATION)[1] is not None:
        return "receipt", verify_publication(journal)
    # A branch update and its checked-out HEAD each record the same transaction.
    # Bind both to the exact journal and old/new IDs before discarding the live-state checks.
    git(root, admin, "check-ref-format", manifest["branch"])
    need(git(root, admin, "rev-parse", "--show-ref-format") == b"files\n",
         "publication reflog proof requires Git files refs")
    logs = (admin.parent.parent / "logs" / manifest["branch"], admin / "logs" / "HEAD")
    message = publication_reflog_message(manifest).encode("ascii")
    commits = (manifest["old"].encode("ascii"), manifest["new"].encode("ascii"))
    for log in logs:
        try:
            with ExitStack() as stack:
                parent = owned_directory(stack, log.parent)
                need(exact_spelling(os.listdir(parent), log.name), "reflog path differs")
                data, _ = owned_file(parent, log.name, limit=MAX_PAYLOAD)
        except FileNotFoundError:
            raise Refused("pending Pull has no durable publication receipt or matching reflogs") from None
        matches = 0
        for line in data.split(b"\n")[:-1]:
            header, _, text = line.partition(b"\t")
            if text != message:
                continue
            fields = header.split(b" ", 2)
            need(len(fields) == 3 and tuple(fields[:2]) == commits,
                 "the journal marker names another reflog transition")
            matches += 1
        need(matches == 1, "pending Pull has no durable publication receipt or matching reflogs")
    return "reflogs", receipt(journal, "completed")["archive_id"]


def inspect_pending_publication(root):
    with ExitStack() as stack:
        project, entries, admin, _ = metadata(stack, root)
        owner, owner_snapshot = open_recovery_owner(stack, entries)
        name = SLOTS["pending"]
        path = admin / name
        journal = owned_directory(stack, path, private=True)
        manifest = load_manifest(journal, project, entries, owner)
        evidence, archive = pending_publication_evidence(root, admin, journal, manifest)
        verify_historical_objects(stack, root, admin, path, journal, manifest)
        lock = index_lock_state(entries, journal, manifest)
        need(lock != "foreign", "the index lock does not belong to this journal")
        for occupied in ("completed", "rolled-back"):
            need(not folded_matches(os.listdir(entries), SLOTS[occupied]), "another Pull journal occupies the worktree")
        retained_archive(journal, manifest, "completed", linked_index_lock=lock == "owned")
        need(owned_file(entries, OWNER, limit=256) == owner_snapshot and
             identity(os.fstat(project)) == identity(root.lstat()) and
             identity(os.fstat(entries)) == identity(admin.lstat()) and
             identity(os.fstat(journal)) == identity(os.stat(name, dir_fd=entries, follow_symlinks=False)) and
             load_manifest(journal, project, entries, owner) == manifest and
             index_lock_state(entries, journal, manifest) == lock and
             pending_publication_evidence(root, admin, journal, manifest) == (evidence, archive),
             "pending publication changed during inspection")
        return {"state": "archive-published", "archive_id": archive, "operation": {
            "id": pending_operation_id(manifest), "state": "archive-published",
            "old": manifest["old"], "incoming": manifest["new"],
            "files": [name for name, _, _ in journal_files(manifest)],
            "owned_index_lock": lock == "owned", "publication_evidence": evidence,
        }}


def inspect_sealed_slot(root, slot, destination=None, *, selected=None, bundle=False, copy_index=False, expected_archive=None):
    need(not bundle or (destination is not None and selected is None),
         "bundle requires a destination and cannot select a file")
    need(not copy_index or (destination is not None and not bundle and selected is None),
         "index copy requires a destination and cannot select or bundle files")
    need(slot in ("completed", "rolled-back"), "select a sealed terminal Pull slot")
    with ExitStack() as stack:
        project, entries, admin, primary = metadata(stack, root)
        owner, owner_snapshot = open_recovery_owner(stack, entries)
        path = admin / SLOTS[slot]
        journal = owned_directory(stack, path, private=True)
        archive = verify_receipt(journal, slot)
        need(expected_archive is None or archive == expected_archive,
             "sealed archive changed since inspection")
        manifest = load_manifest(journal, project, entries, owner)
        archived_proof = verify_historical_objects(stack, root, admin, path, journal, manifest)
        files, index_edited = retained_archive(journal, manifest, slot)
        need(owned_file(entries, OWNER, limit=256) == owner_snapshot and
             identity(os.fstat(project)) == identity(root.lstat()) and identity(os.fstat(entries)) == identity(admin.lstat()) and
             identity(os.fstat(journal)) == identity(os.stat(SLOTS[slot], dir_fd=entries, follow_symlinks=False)) and
             verify_receipt(journal, slot) == archive, "sealed archive or owner identity changed")
        result = {"schema": manifest["schema"], "state": "sealed", "slot": slot, "archive_id": archive,
                  "old": manifest["old"], "incoming": manifest["new"], "branch": manifest["branch"],
                  "retained_index_bytes_changed": index_edited,
                  "files": {name: {"retained_bytes_changed": row[3]} for name, row in files.items()}}
        if archived_proof:
            result["object_proof"] = "archived"
        if copy_index:
            retained = manifest["index"][0 if slot == "completed" else 1]
            result.update(copy_retained_index(stack, root, primary, journal, retained, destination))
        elif bundle:
            result.update(copy_bundle(stack, root, primary, journal, files, destination))
        elif destination is not None:
            result.update(copy_selected(stack, root, primary, journal, files, destination, selected))
        return result


def open_archive_history(stack, root, admin, project, entries):
    owner, owner_snapshot = open_recovery_owner(stack, entries)
    history = owned_directory(stack, admin / HISTORY, private=True)
    verify_history(project, entries, history, owner)

    def check_history():
        need(owned_file(entries, OWNER, limit=256) == owner_snapshot and
             identity(os.fstat(project)) == identity(root.lstat()) and identity(os.fstat(entries)) == identity(admin.lstat()) and
             identity(os.fstat(history)) == identity(os.stat(HISTORY, dir_fd=entries, follow_symlinks=False)),
             "historical path identity changed")
        verify_history(project, entries, history, owner)

    return history, owner, check_history


def list_history(root):
    with ExitStack() as stack:
        project, entries, admin, _ = metadata(stack, root)
        try:
            os.stat(HISTORY, dir_fd=entries, follow_symlinks=False)
        except FileNotFoundError:
            return {"state": "history", "archives": []}
        history, owner, check_history = open_archive_history(stack, root, admin, project, entries)
        initial = os.fstat(history)
        names = []
        with os.scandir(history) as children:
            for child in children:
                if child.name != "registry.json":
                    names.append(child.name)
                    need(len(names) <= MAX_DISCOVERY_ARCHIVES,
                         "history exceeds the discovery limit; inspect an exact archive ID")
        rows = []
        for archive in sorted(names):
            match = ARCHIVE_ID.fullmatch(archive)
            need(match, "invalid entry in archive history")
            slot = match.group(1)
            with ExitStack() as entry:
                journal = owned_directory(entry, admin / HISTORY / archive, private=True)
                manifest = load_manifest(journal, project, entries, owner)
                need(verify_receipt(journal, slot) == archive and
                     identity(os.fstat(journal)) == identity(os.stat(archive, dir_fd=history, follow_symlinks=False)),
                     "historical archive pointer differs")
            rows.append({"archive_id": archive, "slot": slot, "schema": manifest["schema"],
                         "old": manifest["old"], "incoming": manifest["new"], "branch": manifest["branch"],
                         "files": [name for name, _, _ in journal_files(manifest)]})
        check_history()
        need(unchanged(initial, os.fstat(history)), "archive history changed while listing")
        return {"state": "history", "archives": rows}


def inspect_history(root, archive, destination=None, *, selected=None, bundle=False, copy_index=False):
    need(not bundle or (destination is not None and selected is None),
         "bundle requires a destination and cannot select a file")
    need(not copy_index or (destination is not None and not bundle and selected is None),
         "index copy requires a destination and cannot select or bundle files")
    match = ARCHIVE_ID.fullmatch(archive)
    need(match, "invalid archive identity")
    slot = match.group(1)
    with ExitStack() as stack:
        project, entries, admin, primary = metadata(stack, root)
        history, owner, check_history = open_archive_history(stack, root, admin, project, entries)
        archived_path = admin / HISTORY / archive
        journal = owned_directory(stack, archived_path, private=True)
        manifest = load_manifest(journal, project, entries, owner)
        need(verify_receipt(journal, slot) == archive, "historical archive pointer differs")
        archived_proof = verify_historical_objects(stack, root, admin, archived_path, journal, manifest)
        files, index_edited = retained_archive(journal, manifest, slot)
        check_history()
        need(identity(os.fstat(journal)) == identity(os.stat(archive, dir_fd=history, follow_symlinks=False)),
             "historical path identity changed")
        result = {"schema": manifest["schema"], "state": "historical", "slot": slot, "archive_id": archive,
                  "old": manifest["old"], "incoming": manifest["new"], "branch": manifest["branch"],
                  "retained_file_bytes_changed": any(row[3] for row in files.values()),
                  "retained_index_bytes_changed": index_edited}
        if archived_proof:
            result["object_proof"] = "archived"
        if manifest["schema"] != SCHEMA:
            result["files"] = {name: {"retained_bytes_changed": row[3]} for name, row in files.items()}
        if copy_index:
            retained = manifest["index"][0 if slot == "completed" else 1]
            result.update(copy_retained_index(stack, root, primary, journal, retained, destination))
        elif bundle:
            result.update(copy_bundle(stack, root, primary, journal, files, destination))
        elif destination is not None:
            result.update(copy_selected(stack, root, primary, journal, files, destination, selected))
        return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--slot", choices=SLOTS)
    selection.add_argument("--sealed-slot", choices=("completed", "rolled-back"),
                           help="inspect a settled journal independently of the live checkout")
    selection.add_argument("--pending-preimages", action="store_true",
                           help="inspect verified originals in a pending journal without settling it")
    selection.add_argument("--pending-publication", action="store_true",
                           help="inspect a durable publication receipt independently of current Git refs")
    selection.add_argument("--archive")
    selection.add_argument("--list-history", action="store_true", help="list verified historical receipts")
    parser.add_argument("--identify-operation", action="store_true",
                        help="include the exact recovery ID and paths of a verified pending journal")
    parser.add_argument("--expect-archive-id", help="require the exact archive ID in the selected sealed slot")
    parser.add_argument("--expect-operation-id", help="require the exact pending journal ID for original file export")
    files = parser.add_mutually_exclusive_group()
    files.add_argument("--file", help="recorded root filename to copy from a multi-file journal")
    files.add_argument("--bundle", action="store_true", help="bundle all retained files from a verified multi-file journal")
    files.add_argument("--copy-index", action="store_true", help="copy the verified Git index retained by a Pull journal")
    parser.add_argument("--copy-directory", type=Path,
                        help="copy retained data to a preexisting private directory outside Git")
    arguments = parser.parse_args()
    if arguments.identify_operation and (arguments.slot != "pending" or any((
            arguments.copy_directory, arguments.file, arguments.bundle))):
        parser.error("--identify-operation requires a read-only pending-slot inspection")
    if arguments.expect_archive_id is not None and (arguments.sealed_slot is None or
            not ARCHIVE_ID.fullmatch(arguments.expect_archive_id) or
            not arguments.expect_archive_id.startswith(arguments.sealed_slot + "-")):
        parser.error("--expect-archive-id requires a matching archive ID and sealed slot")
    if arguments.expect_operation_id is not None and (not arguments.pending_preimages or
            not DIGEST.fullmatch(arguments.expect_operation_id)):
        parser.error("--expect-operation-id requires --pending-preimages and a SHA-256 ID")
    if arguments.list_history and (arguments.file is not None or arguments.bundle or arguments.copy_directory is not None):
        parser.error("--list-history is read-only and cannot select or copy a file")
    if arguments.pending_publication and (arguments.file is not None or arguments.bundle or arguments.copy_directory is not None):
        parser.error("--pending-publication is read-only and cannot select or copy a file")
    if arguments.copy_index and (arguments.copy_directory is None or not (
            arguments.archive or arguments.sealed_slot or arguments.pending_preimages)):
        parser.error("--copy-index requires --copy-directory and an archive, sealed slot or pending originals")
    if arguments.bundle and (arguments.copy_directory is None or not (
            arguments.archive or arguments.sealed_slot or arguments.pending_preimages)):
        parser.error("--bundle requires --copy-directory and --archive, --sealed-slot, or --pending-preimages")
    try:
        if arguments.list_history:
            state = list_history(arguments.project)
        elif arguments.archive is not None:
            state = inspect_history(arguments.project, arguments.archive, arguments.copy_directory,
                                    selected=arguments.file, bundle=arguments.bundle, copy_index=arguments.copy_index)
        elif arguments.pending_publication:
            state = inspect_pending_publication(arguments.project)
        elif arguments.pending_preimages:
            state = inspect_pending_preimages(arguments.project, arguments.copy_directory,
                                              selected=arguments.file, bundle=arguments.bundle, copy_index=arguments.copy_index,
                                              expected_operation=arguments.expect_operation_id)
        elif arguments.sealed_slot is not None:
            state = inspect_sealed_slot(arguments.project, arguments.sealed_slot, arguments.copy_directory,
                                        selected=arguments.file, bundle=arguments.bundle, copy_index=arguments.copy_index,
                                        expected_archive=arguments.expect_archive_id)
        else:
            state = inspect(arguments.project, slot=arguments.slot or "pending",
                            destination=arguments.copy_directory, selected=arguments.file,
                            identify_operation=arguments.identify_operation)
        print(json.dumps(state, sort_keys=True))
    except BlockingIOError:
        print(json.dumps({"state": "busy"}))
        return 2
    except (OSError, Refused, ValueError, subprocess.SubprocessError) as error:
        print(json.dumps({"state": "refused", "reason": str(error)}))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
