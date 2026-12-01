#!/usr/bin/env python3
"""Verify grouped missing-path recovery alongside independent completed additions and retirements."""
import argparse
import hashlib
import json
from pathlib import Path
import os
import shutil
import subprocess
import sys
import tempfile
from base64 import b64encode

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("helper", type=Path)
parser.add_argument("--stock", action="store_true")
parser.add_argument("--case", action="append")
args = parser.parse_args()
helper = args.helper.resolve()


def git(cwd, *args, env=None):
    return subprocess.run(
        ["/usr/bin/git", "--no-optional-locks", "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
         "-c", "protocol.file.allow=always", "-C", str(cwd), *args],
        check=True, env=env, capture_output=True).stdout.decode().strip()


def identity(path):
    info = path.lstat()
    return f"{info.st_dev}:{info.st_ino}"


def record(root):
    admin = Path(git(root, "rev-parse", "--absolute-git-dir"))
    return {"checkout": str(root), "administration": str(admin),
            "checkout_identity": identity(root), "administration_identity": identity(admin),
            "commit": git(root, "rev-parse", "HEAD"),
            "metadata": {name: hashlib.sha256((admin / name).read_bytes()).hexdigest()
                         for name in ("HEAD", "index", "config")}}


def scenario(case):
    reverse = case in ("reverse", "split")
    split = case == "split"
    absent_count = 17
    witnesses = ["tree/witness.bin", "loose-a/witness.bin", "loose-b/witness.bin"]
    old_only = "finished/retired.bin"
    new_only = "finished/added.bin"
    if case == "retired-under-missing":
        old_only = "tree/subtree/retired.bin"
    if case == "loose-only":
        witnesses.append("tree/subtree/witness.bin")
    before = {path: b"unchanged witness" for path in witnesses}
    after = before.copy()
    before[old_only] = b"old-only tracked contents"
    after[new_only] = b"new-only tracked contents"
    absent_names = [f"tree/subtree/file-{n:02d}.bin" for n in range(absent_count)]
    loose_names = [f"{parent}/file-{n:02d}.bin" for parent in ("loose-a", "loose-b") for n in range(17)]
    if case == "loose-only":
        loose_names.extend(absent_names)
        absent_names.clear()
    for path in [*absent_names, *loose_names]:
        before[path] = b"original " + path.encode()
        after[path] = b"target " + path.encode()
    loose_count = len(loose_names)

    with tempfile.TemporaryDirectory(prefix="godot-combined-recovery-") as tmp:
        directory = Path(tmp).resolve()
        upstream, root = directory / "source", directory / "root"
        for path in (upstream, root):
            path.mkdir()
            git(path, "init", "-q")

        def write(files):
            for name, data in files.items():
                path = upstream / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)

        write(before)
        git(upstream, "add", "-A")
        git(upstream, "commit", "-qm", "original")
        original = git(upstream, "rev-parse", "HEAD")
        (upstream / old_only).unlink()
        write(after)
        git(upstream, "add", "-A")
        git(upstream, "commit", "--allow-empty", "-qm", "target")
        target = git(upstream, "rev-parse", "HEAD")
        git(root, "submodule", "add", "-q", str(upstream), "child")
        git(root, "commit", "-qam", "record target gitlink")
        child = root / "child"
        git(child, "checkout", "--detach", original)
        parent, leaf = record(root), record(child)
        admin = Path(leaf["administration"])
        env = dict(os.environ, GODOT_KOTLIN_VCS_WRITABLE_ROOT=str(root),
                   GODOT_KOTLIN_VCS_SWITCH_WORKTREE_ROOT=str(root), PYTHONDONTWRITEBYTECODE="1")

        def run(*argv):
            result = subprocess.run([sys.executable, str(helper), str(root), *argv], env=env, capture_output=True)
            data = json.loads(result.stdout)
            print(json.dumps({"case": case, "action": argv[0], "exit": result.returncode, "result": data}))
            return result.returncode, data

        plan = {"ok": True, "root": parent, "repositories": [parent, leaf],
                "entries": [{"checked_out": False, "checkout": leaf, "parent": parent, "path": "child",
                             "current": original, "target": target}]}
        rc, staged = run("--stage", b64encode(json.dumps({
            "schema": "godot-kotlin-submodule-step-v1", "plan": plan}).encode()).decode())
        assert rc == 0
        name = staged["record"]
        if reverse:
            git(child, "update-ref", "--no-deref", "-m", "fixture target publication", "HEAD", target, original)
        else:
            git(child, "read-tree", "--reset", "-u", target)
        if split:
            git(child, "update-index", "--split-index")
        if absent_names:
            shutil.rmtree(child / "tree/subtree")
        for path in loose_names:
            (child / path).unlink()
        if case == "unfinished-retirement":
            (child / old_only).write_bytes(before[old_only])
        if case == "missing-addition":
            (child / new_only).unlink()
        if case == "altered-addition":
            (child / new_only).write_bytes(b"post-checkout user edit")
        expected = before if reverse else after
        side = "original" if reverse else "target"
        watched = [root / ".git" / name for name in ("HEAD", "index", "logs/HEAD")]
        watched += [admin / name for name in ("HEAD", "index", "logs/HEAD")]
        watched += [root / ".git/kotlin-submodule-step-receipts" / name]
        watched += list(admin.glob("sharedindex.*"))
        watched += [path for path in child.rglob("*") if path.is_file()]
        assert not split or any(path.name.startswith("sharedindex.") for path in watched)

        def custody():
            return {str(path): (identity(path), path.read_bytes()) for path in watched}

        initial = custody()
        parents = {folder: identity(child / folder) for folder in ("tree", "loose-a", "loose-b")}
        refs = git(root, "show-ref"), git(child, "show-ref")
        kind = "directory" if absent_names else "file"
        rc, preview = run(f"--inspect-missing-{side}-{kind}", name)
        refused = {"unfinished-retirement": "finish all recorded additions and retirements",
                   "retired-under-missing": "contains a recorded addition or retirement",
                   "missing-addition": "between 1 and 32 missing files",
                   "altered-addition": "bytes differ from the recorded trees"}
        late = case in ("late-retirement", "late-addition")
        if args.stock or case in refused:
            assert rc == 1 and (not absent_names or not (child / "tree/subtree").exists()), preview
            if not args.stock:
                assert refused[case] in preview["reason"], preview
        else:
            assert rc == 0 and preview["split_index_preserved"] == split, preview
            if absent_names:
                assert preview["file"] == "tree/subtree" and preview["files"] == absent_count
                assert preview["remaining_loose_files"] == preview["remaining_missing"] == loose_count
            if case == "late-retirement":
                (child / old_only).write_bytes(before[old_only])
                watched.append(child / old_only)
                initial = custody()
            if case == "late-addition":
                (child / new_only).write_bytes(b"protected late edit")
                initial = custody()
            if absent_names:
                rc, published = run(f"--recover-{side}-directory", name, preview["index"])
                if late:
                    assert rc == 1 and not (child / "tree/subtree").exists(), published
                else:
                    assert rc == 0 and published["file"] == "tree/subtree", published
                    for path in absent_names:
                        assert (child / path).read_bytes() == expected[path]
                    assert not any((child / path).exists() for path in loose_names)
                    assert custody() == initial
                    watched += [child / path for path in absent_names]
                    initial = custody()
            if not late:
                for offset, path in enumerate(loose_names, 1):
                    rc, preview = run(f"--inspect-missing-{side}-file", name)
                    assert rc == 0 and preview["file"] == path, preview
                    assert preview["remaining_missing"] == loose_count - offset
                    rc, result = run(f"--recover-{side}-file", name, preview["index"])
                    assert rc == 0 and result["file"] == path, result
                    assert result["split_index_preserved"] == split
                    assert (child / path).read_bytes() == expected[path] and custody() == initial
                    watched.append(child / path)
                    initial = custody()
                assert {path.relative_to(child).as_posix(): path.read_bytes() for path in child.rglob("*")
                        if path.is_file() and path != child / ".git"} == expected
        assert custody() == initial
        assert {folder: identity(child / folder) for folder in parents} == parents
        assert (git(root, "show-ref"), git(child, "show-ref")) == refs
        assert not (admin / "index.lock").exists() and not (admin / "HEAD.lock").exists()
        assert not list(admin.glob("kotlin-submodule-tree-*"))


if args.stock:
    cases = "forward", "reverse", "loose-only"
else:
    cases = ("forward", "reverse", "split", "loose-only", "unfinished-retirement", "retired-under-missing",
             "missing-addition", "altered-addition", "late-retirement", "late-addition")
cases = args.case or cases
for case in cases:
    scenario(case)
print(json.dumps({"verified": list(cases), "stock": args.stock}))
