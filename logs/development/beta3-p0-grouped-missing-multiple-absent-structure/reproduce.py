#!/usr/bin/env python3
"""Verify grouped ordinary recovery after restoring multiple wholly missing structural slots."""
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
parser.add_argument("--stop-after-restoring-slot", action="store_true")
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
    reverse = case.startswith("reverse")
    absent_file = case.endswith("file") or case == "loose-only"
    slot = ("reshape" if reverse else "flatten") if absent_file else ("flatten" if reverse else "reshape")
    mixed_split = case == "reverse-file"
    split = case in ("reverse-file", "reverse-directory")
    absent_count = 3
    witnesses = ["tree/witness.bin", "loose-a/witness.bin", "loose-b/witness.bin"]
    old_only = "finished/retired.bin"
    new_only = "finished/added.bin"
    if case == "loose-only":
        witnesses.append("tree/subtree/witness.bin")
    if case == "no-witness":
        witnesses.remove("loose-b/witness.bin")
    before = {path: b"unchanged witness" for path in witnesses}
    after = before.copy()
    original_structure = {"reshape": b"original file", "flatten/deep/leaf.bin": b"original nested"}
    target_structure = {"reshape/deep/leaf.bin": b"target nested", "flatten": b"target file"}
    original_structure["tail-shape"] = b"retained file inode"
    target_structure["tail-shape/leaf.bin"] = b"retained subtree inode"
    before.update(original_structure)
    after.update(target_structure)
    before[old_only] = b"old-only tracked contents"
    after[new_only] = b"new-only tracked contents"
    absent_names = [f"tree/subtree/file-{n:02d}.bin" for n in range(absent_count)]
    loose_names = [f"{parent}/file-{n:02d}.bin" for parent in ("loose-a", "loose-b") for n in range(17)]
    if case == "loose-only":
        loose_names.extend(absent_names)
        absent_names.clear()
    if case in ("max-total", "combined-limit"):
        loose_names.extend(f"loose-a/extra-{n:02d}.bin" for n in range(13))
        loose_names.extend(f"loose-b/extra-{n:02d}.bin" for n in range(12 + (case == "combined-limit")))
        loose_names.sort()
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
        (upstream / "reshape").unlink()
        shutil.rmtree(upstream / "flatten")
        (upstream / "tail-shape").unlink()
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
        receipt_name = staged["record"]
        if reverse:
            git(child, "update-ref", "--no-deref", "-m", "fixture target publication", "HEAD", target, original)
        else:
            git(child, "read-tree", "--reset", "-u", target)
        if mixed_split:
            blob = git(child, "rev-parse", f"{target}:{loose_names[0]}")
            git(child, "update-index", "--cacheinfo", "100644", blob, loose_names[0])
        if split:
            git(child, "update-index", "--split-index")
        if absent_names:
            shutil.rmtree(child / "tree/subtree")
        for path in loose_names:
            (child / path).unlink()
        opposite_structure = target_structure if reverse else original_structure
        for name in ("flatten", "reshape", "tail-shape"):
            path = child / name
            if path.is_dir():
                shutil.rmtree(path)
            else:
                path.unlink()
        for path_name, contents in opposite_structure.items():
            path = child / path_name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(contents)
        path = child / slot
        if path.is_dir():
            shutil.rmtree(path)
        else:
            path.unlink()
        second_slot = "reshape" if slot == "flatten" else "flatten"
        second_path = child / second_slot
        if second_path.is_dir():
            shutil.rmtree(second_path)
        else:
            second_path.unlink()
        other_slot = "tail-shape"
        if case == "incomplete-directory":
            (child / "reshape/deep").mkdir(parents=True)
        if case == "edited-slot":
            (child / other_slot).write_bytes(b"preserve this user edit")
        if case == "untracked-slot":
            (child / "reshape").mkdir()
            (child / "reshape/untracked.bin").write_bytes(b"leave local bytes untouched")
        expected = before if reverse else after
        expected_recovered = {name: data for name, data in expected.items()
                              if name.split("/", 1)[0] != other_slot}
        expected_recovered.update({name: contents for name, contents in opposite_structure.items()
                                   if name.split("/", 1)[0] == other_slot})
        expected_slot = {name: contents for name, contents in expected.items() if name.split("/")[0] == slot}
        expected_second = {name: contents for name, contents in expected.items() if name.split("/")[0] == second_slot}
        side = "original" if reverse else "target"
        watched = [root / ".git" / name for name in ("HEAD", "index", "logs/HEAD")]
        watched += [admin / name for name in ("HEAD", "index", "logs/HEAD")]
        watched += [root / ".git/kotlin-submodule-step-receipts" / receipt_name]
        watched += list(admin.glob("sharedindex.*"))
        watched += [path for path in child.rglob("*") if path.is_file()]
        assert not split or any(path.name.startswith("sharedindex.") for path in watched)

        def custody():
            return {str(path): (identity(path), path.stat().st_mtime_ns, path.read_bytes()) for path in watched}

        initial = custody()
        parent_paths = ("tree", "loose-a", "loose-b", "reshape", "reshape/deep", "flatten", "flatten/deep", "tail-shape")
        parents = {folder: identity(child / folder) for folder in parent_paths if (child / folder).is_dir()}
        refs = git(root, "show-ref"), git(child, "show-ref")
        kind = "file" if absent_file or case == "two-slots" else "directory"
        rc, preview = run(f"--inspect-missing-{side}-{kind}", receipt_name)
        refused = {"incomplete-directory", "edited-slot", "untracked-slot", "no-witness", "combined-limit"}
        late = case == "late-slot"
        if args.stock or case in refused:
            assert rc == 1 and all(not (child / path).exists() for path in expected_slot), preview
            if args.stock:
                assert ("one independently missing structural slot" in preview["reason"]
                        or "at most 32 files per subtree or loose parent" in preview["reason"]), preview
        else:
            assert rc == 0 and preview["split_index_preserved"] == split and preview["mixed_staging"] == mixed_split, preview
            assert preview["file"] == slot and preview["files"] == len(expected_slot), preview
            assert preview["remaining_missing"] == len(loose_names) + len(absent_names) + len(expected_second), preview
            assert preview["remaining_directories"] == absent_file, preview
            assert preview["remaining_loose_files"] == (not absent_file), preview
            if late:
                for name, contents in expected_second.items():
                    occupied = child / name
                    occupied.parent.mkdir(parents=True, exist_ok=True)
                    occupied.write_bytes(contents)
                    watched.append(occupied)
                initial = custody()
            rc, published = run(f"--recover-{side}-{kind}", receipt_name, preview["index"])
            if late:
                assert rc == 1 and "changed after confirmation" in published["reason"], published
                assert not (child / slot).exists() and not any((child / path).exists() for path in loose_names)
            else:
                assert rc == 0 and published["file"] == slot, published
                for path, data in expected_slot.items():
                    assert (child / path).read_bytes() == data
                assert not any((child / path).exists() for path in loose_names + absent_names)
                assert custody() == initial
                watched.extend(child / path for path in expected_slot)
                initial = custody()
                second_kind = "directory" if absent_file else "file"
                rc, preview = run(f"--inspect-missing-{side}-{second_kind}", receipt_name)
                assert rc == 0 and preview["file"] == second_slot and preview["files"] == len(expected_second), preview
                assert preview["remaining_missing"] == len(loose_names) + len(absent_names), preview
                assert preview["remaining_directories"] == bool(absent_names), preview
                assert preview["remaining_loose_files"] == loose_count, preview
                rc, published = run(f"--recover-{side}-{second_kind}", receipt_name, preview["index"])
                assert rc == 0 and published["file"] == second_slot, published
                assert custody() == initial
                for name, contents in expected_second.items():
                    assert (child / name).read_bytes() == contents
                    watched.append(child / name)
                initial = custody()
                if case == "max-total" or args.stop_after_restoring_slot:
                    if case == "max-total":
                        assert len(expected_slot) + len(expected_second) + loose_count + len(absent_names) == 64
                    assert (git(root, "show-ref"), git(child, "show-ref")) == refs
                    assert not (admin / "index.lock").exists() and not (admin / "HEAD.lock").exists()
                    return
                if absent_names:
                    rc, preview = run(f"--inspect-missing-{side}-directory", receipt_name)
                    assert rc == 0 and preview["file"] == "tree/subtree", preview
                    rc, published = run(f"--recover-{side}-directory", receipt_name, preview["index"])
                    assert rc == 0, published
                    for path in absent_names:
                        assert (child / path).read_bytes() == expected[path]
                    assert custody() == initial
                    watched.extend(child / path for path in absent_names)
                    initial = custody()
            if not late:
                for offset, path in enumerate(loose_names, 1):
                    rc, preview = run(f"--inspect-missing-{side}-file", receipt_name)
                    assert rc == 0 and preview["file"] == path, preview
                    assert preview["remaining_missing"] == loose_count - offset
                    assert preview.get("pending_structural_exchanges", []) == (
                        [other_slot] if offset == loose_count else []), preview
                    rc, result = run(f"--recover-{side}-file", receipt_name, preview["index"])
                    assert rc == 0 and result["file"] == path, result
                    assert result["split_index_preserved"] == split
                    assert (child / path).read_bytes() == expected[path] and custody() == initial
                    watched.append(child / path)
                    initial = custody()
                assert {path.relative_to(child).as_posix(): path.read_bytes() for path in child.rglob("*")
                        if path.is_file() and path != child / ".git"} == expected_recovered
        assert custody() == initial
        assert {folder: identity(child / folder) for folder in parents} == parents
        assert (git(root, "show-ref"), git(child, "show-ref")) == refs
        assert not (admin / "index.lock").exists() and not (admin / "HEAD.lock").exists()
        assert not list(admin.glob("kotlin-submodule-tree-*"))
        if not args.stock and not late and case not in refused:
            for stem in (other_slot,):
                displaced = {name: ((child / name).read_bytes(), identity(child / name))
                             for name in opposite_structure if name.split("/", 1)[0] == stem}
                rc, preview = run(f"--inspect-complete-{side}-file", receipt_name)
                assert rc == 0 and preview["file"] == stem and preview["structural"], preview
                rc, published = run(f"--complete-{side}-file", receipt_name, preview["index"])
                assert rc == 0 and published["file"] == stem and published["structural"], published
                retained = Path(published["retained"])
                for displaced_name, (content, inode) in displaced.items():
                    path = retained if displaced_name == stem else retained / displaced_name[len(stem) + 1:]
                    assert path.read_bytes() == content and identity(path) == inode
                watched = [path for path in watched if path != child / stem and child / stem not in path.parents]
                initial = {str(path): initial[str(path)] for path in watched}
                assert custody() == initial
            assert {path.relative_to(child).as_posix(): path.read_bytes() for path in child.rglob("*")
                    if path.is_file() and path != child / ".git"} == expected
            assert (git(root, "show-ref"), git(child, "show-ref")) == refs
            assert not (admin / "index.lock").exists() and not (admin / "HEAD.lock").exists()


cases = args.case or ["forward-file", "reverse-file", "forward-directory", "reverse-directory", "loose-only",
                     "late-slot", "incomplete-directory", "edited-slot", "untracked-slot",
                     "no-witness", "max-total", "combined-limit"]
for case in cases:
    scenario(case)
print(json.dumps({"verified": list(cases), "stock": args.stock}))
