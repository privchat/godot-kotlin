#!/usr/bin/env python3
"""Publish or inspect a bounded write-ahead witness for one local submodule step."""

import argparse
import base64
import binascii
from contextlib import ExitStack
import hashlib
import json
import os
from pathlib import Path
import secrets
import stat
import sys

from linked_pull_apply import MacFiles, RENAME_EXCL
from linked_pull_recovery import DIGEST, Refused, canonical, git, need, owned_directory, owned_file

RECEIPTS = "kotlin-submodule-step-receipts"
MAX_RECEIPT = 32768
MAX_ENTRIES = 64
SCHEMA = "godot-kotlin-submodule-step-v1"


def unique_keys(pairs):
    values = dict(pairs)
    need(len(values) == len(pairs), "duplicate receipt record key")
    return values


def decode(data, root):
    need(1 <= len(data) <= MAX_RECEIPT, "submodule receipt exceeds the size limit")
    record = json.loads(data.decode("utf-8"), object_pairs_hook=unique_keys)
    need(isinstance(record, dict) and set(record) == {"schema", "plan"} and record["schema"] == SCHEMA,
         "invalid submodule receipt schema")
    plan = record["plan"]
    need(isinstance(plan, dict) and set(plan) == {"ok", "root", "entries", "repositories"} and plan["ok"] is True and
         isinstance(plan["entries"], list) and 1 <= len(plan["entries"]) <= 16 and
         isinstance(plan["repositories"], list) and 1 <= len(plan["repositories"]) <= 128,
         "invalid submodule plan envelope")
    need(isinstance(plan["root"], dict) and plan["root"].get("checkout") == str(root) and
         plan["root"].get("administration") == str(root / ".git"),
         "submodule receipt belongs to a different project")
    return plan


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


def publish(root, data):
    decode(data, root)
    name = hashlib.sha256(data).hexdigest()
    with ExitStack() as stack:
        admin, directory = receipt_directory(stack, root, publish=True)
        count, existing = records(directory)
        if any(prior == name for _, prior in existing):
            receive(directory, name, root)
            MacFiles.sync(directory)
            MacFiles.sync(admin)
            verify_directory_binding(root, admin, directory)
            return {"record": name}
        need(count < MAX_ENTRIES, "submodule receipt directory is full")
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


def latest(root):
    with ExitStack() as stack:
        admin, directory = receipt_directory(stack, root)
        _, names = records(directory)
        need(names, "no published submodule receipt exists")
        _, name = max(names)
        plan = receive(directory, name, root)
        verify_directory_binding(root, admin, directory)
        return {"record": name, "plan": plan}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    options = parser.add_mutually_exclusive_group(required=True)
    options.add_argument("--stage")
    options.add_argument("--latest", action="store_true")
    args = parser.parse_args()
    try:
        if args.latest:
            result = latest(args.project)
        else:
            need(len(args.stage) <= ((MAX_RECEIPT + 2) // 3) * 4, "submodule receipt exceeds the size limit")
            result = publish(args.project, base64.b64decode(args.stage, validate=True))
        print(json.dumps(result))
        return 0
    except (Refused, OSError, ValueError, binascii.Error, RecursionError) as error:
        print(json.dumps({"reason": str(error)}))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
