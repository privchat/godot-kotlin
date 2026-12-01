#!/usr/bin/env python3
"""Exercise combined loose-file and whole-directory recovery using actual Git."""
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
    reverse = case in ("reverse", "late", "split")
    absent_count, loose_count = {"max": (32, 32), "over-total": (32, 33), "over-tree": (33, 1),
                                 "over-loose": (1, 33)}.get(case, (20, 20))
    witnesses = ["tree/witness.bin", "loose/witness.bin"]
    before = {path: b"unchanged witness" for path in witnesses}
    after = before.copy()
    if case == "missing-loose-witness":
        after[witnesses[1]] = b"target-only supporting bytes"
    if case == "missing-tree-witness":
        after[witnesses[0]] = b"target-only supporting bytes"
    absent_names = [f"tree/subtree/file-{n:02d}.bin" for n in range(absent_count)]
    loose_names = [f"loose/file-{n:02d}.bin" for n in range(loose_count)]
    if case == "root-loose":
        loose_names[-1] = "root-loose.bin"
    if case == "different-paths":
        after["unrelated-addition.bin"] = b"added"
    for path in [*absent_names, *loose_names]:
        before[path] = b"original " + path.encode()
        after[path] = b"target " + path.encode()
    if case == "over-bytes":
        for path in [*absent_names, *loose_names]:
            before[path] = after[path] = b"x" * 220_000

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
        if case == "split":
            git(child, "update-index", "--split-index")
        shutil.rmtree(child / "tree/subtree")
        for path in loose_names:
            (child / path).unlink()
        expected = before if reverse else after
        side = "original" if reverse else "target"
        watched = [root / ".git" / name for name in ("HEAD", "index", "logs/HEAD")]
        watched += [admin / name for name in ("HEAD", "index", "logs/HEAD")]
        watched += [root / ".git/kotlin-submodule-step-receipts" / name]
        watched += list(admin.glob("sharedindex.*"))
        watched += [path for path in child.rglob("*") if path.is_file()]
        assert case != "split" or any(path.name.startswith("sharedindex.") for path in watched)

        def custody():
            return {str(path): (identity(path), path.read_bytes()) for path in watched}

        initial = custody()
        parents = {folder: identity(child / folder) for folder in ("tree", "loose")}
        refs = git(root, "show-ref"), git(child, "show-ref")
        rc, preview = run(f"--inspect-missing-{side}-directory", name)
        refused = {"over-total", "over-tree", "over-loose", "over-bytes", "root-loose", "different-paths",
                   "missing-loose-witness", "missing-tree-witness"}
        if args.stock or case in refused:
            assert rc == 1 and not (child / "tree/subtree").exists()
        else:
            assert rc == 0 and preview["file"] == "tree/subtree" and preview["files"] == absent_count
            assert preview["remaining_loose_files"] == preview["remaining_missing"] == loose_count
            if case == "late":
                occupied = child / loose_names[-1]
                occupied.write_bytes(b"new user data")
            if case == "parent-replaced":
                loose = child / "loose"
                parked = child / "parked"
                loose.rename(parked)
                loose.mkdir()
                (parked / "witness.bin").rename(loose / "witness.bin")
            rc, published = run(f"--recover-{side}-directory", name, preview["index"])
            if case in ("late", "parent-replaced"):
                assert rc == 1 and not (child / "tree/subtree").exists()
                if case == "late":
                    assert occupied.read_bytes() == b"new user data"
                else:
                    assert "changed after confirmation opened" in published["reason"]
                    (loose / "witness.bin").rename(parked / "witness.bin")
                    loose.rmdir()
                    parked.rename(loose)
            else:
                assert rc == 0 and published["file"] == "tree/subtree"
                for path in absent_names:
                    assert (child / path).read_bytes() == expected[path]
                assert not any((child / path).exists() for path in loose_names)
                assert custody() == initial
                watched += [child / path for path in absent_names]
                initial = custody()
                for offset, path in enumerate(loose_names, 1):
                    rc, preview = run(f"--inspect-missing-{side}-file", name)
                    assert rc == 0 and preview["file"] == path
                    assert preview["remaining_missing"] == loose_count - offset
                    rc, result = run(f"--recover-{side}-file", name, preview["index"])
                    assert rc == 0 and result["file"] == path
                    assert result["split_index_preserved"] == (case == "split")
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
    cases = "forward", "reverse"
else:
    cases = ("forward", "reverse", "max", "split", "late", "parent-replaced", "missing-loose-witness",
             "missing-tree-witness", "over-tree", "over-loose", "over-total", "over-bytes", "root-loose",
             "different-paths")
cases = args.case or cases
for case in cases:
    scenario(case)
print(json.dumps({"verified": list(cases), "stock": args.stock}))
