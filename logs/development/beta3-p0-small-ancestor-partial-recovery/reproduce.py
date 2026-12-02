#!/usr/bin/env python3
"""Recover a mixed missing ancestor before a separate partial structural destination directory."""
import argparse
from base64 import b64encode
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


def git(cwd, *args):
    return subprocess.run(
        ["/usr/bin/git", "--no-optional-locks", "-c", "user.name=Fixture",
         "-c", "user.email=fixture@example.invalid", "-c", "protocol.file.allow=always",
         "-C", str(cwd), *args], check=True, capture_output=True, text=True).stdout.strip()


def inode(path):
    st = path.lstat()
    return f"{st.st_dev}:{st.st_ino}"


def repo_record(root):
    admin = Path(git(root, "rev-parse", "--absolute-git-dir"))
    return {"checkout": str(root), "administration": str(admin), "commit": git(root, "rev-parse", "HEAD"),
            "checkout_identity": inode(root), "administration_identity": inode(admin),
            "metadata": {name: hashlib.sha256((admin / name).read_bytes()).hexdigest()
                         for name in ("HEAD", "index", "config")}}


def materialize(root, files):
    for name, data in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)


def structural_tree(side, counts):
    result = {f"stations/{other}-{slot}": f"{side} file {slot}".encode()
              for other in (("original" if side == "target" else "target"),)
              for slot in ("a", "b")}
    for slot, count in zip(("a", "b"), counts, strict=True):
        path = f"stations/{side}-{slot}"
        result[f"{path}/keep.bin"] = f"{side} keeper {slot}".encode()
        result.update({f"{path}/deep/content-{index:02}.bin": f"{side} {slot} {index}".encode()
                       for index in range(count)})
    return result


def scenario(helper, side, variant, stock):
    counts = (3, 0)
    original = structural_tree("original", counts) | {"tail": b"original inode", "loose.bin": b"original"}
    target = structural_tree("target", counts) | {"tail/data.bin": b"target inode", "loose.bin": b"target"}

    ordinary = {"tables/keep.bin": b"ordinary witness", "tables/content/a.bin": b"ordinary file A",
                "tables/content/b.bin": b"ordinary file B"}
    original |= ordinary
    target |= ordinary
    ancestor = "world/arena"
    original |= {ancestor + "/original/data.bin": b"original directory", ancestor + "/target": b"original file"}
    target |= {ancestor + "/original": b"target file", ancestor + "/target/data.bin": b"target directory"}
    shared = {"world/witness.bin": b"unchanged ancestor witness", ancestor + "/notes/keep.bin": b"shared leaf"}
    original |= shared
    target |= shared
    if variant == "different-path-set":
        target[ancestor + "/notes/target-only.bin"] = b"verified destination addition"

    with tempfile.TemporaryDirectory(prefix="godot-grouped-partials-") as scratch:
        upstream, parent = (Path(scratch).resolve() / name for name in ("source", "root"))
        for repo in (upstream, parent):
            repo.mkdir()
            git(repo, "init", "-qb", "main")
        materialize(upstream, original)
        git(upstream, "add", "-A")
        git(upstream, "commit", "-qm", "original")
        old = git(upstream, "rev-parse", "HEAD")
        shutil.rmtree(upstream / "stations")
        shutil.rmtree(upstream / ancestor)
        (upstream / "tail").unlink()
        materialize(upstream, target)
        git(upstream, "add", "-A")
        git(upstream, "commit", "-qm", "target")
        new = git(upstream, "rev-parse", "HEAD")
        git(parent, "submodule", "add", "-q", str(upstream), "child")
        git(parent, "commit", "-qam", "target gitlink")
        child = parent / "child"
        git(child, "checkout", "--detach", old)
        root, leaf = repo_record(parent), repo_record(child)
        admin = Path(leaf["administration"])
        env = dict(os.environ, GODOT_KOTLIN_VCS_WRITABLE_ROOT=str(parent),
                   GODOT_KOTLIN_VCS_SWITCH_WORKTREE_ROOT=str(parent), PYTHONDONTWRITEBYTECODE="1")

        def receipt(*argv):
            proc = subprocess.run([sys.executable, str(helper), str(parent), *argv], env=env,
                                  capture_output=True, text=True, timeout=35)
            data = json.loads(proc.stdout)
            print(json.dumps({"variant": variant, "side": side, "action": argv[0],
                              "exit": proc.returncode, "result": data}), flush=True)
            return proc.returncode, data

        plan = {"ok": True, "root": root, "repositories": [root, leaf], "entries": [
            {"checked_out": False, "checkout": leaf, "parent": root, "path": "child", "current": old, "target": new}]}
        rc, prepared = receipt("--stage", b64encode(json.dumps({
            "schema": "godot-kotlin-submodule-step-v1", "plan": plan,
        }).encode()).decode())
        assert rc == 0
        record = prepared["record"]
        if side == "original":
            git(child, "update-ref", "--no-deref", "-m", "fixture publishes target", "HEAD", new, old)
            (child / "tail").unlink()
            materialize(child, {"tail/data.bin": target["tail/data.bin"]})
            # Maintain stage-zero mixed custody with a real split index in reverse.
            oid = git(child, "rev-parse", f"{new}:loose.bin")
            git(child, "update-index", "--cacheinfo", "100644", oid, "loose.bin")
            git(child, "update-index", "--split-index")
        else:
            git(child, "read-tree", "--reset", "-u", new)
            shutil.rmtree(child / "tail")
            materialize(child, {"tail": original["tail"]})

        slots = tuple(child / f"stations/{side}-{slot}" for slot in ("a", "b"))
        paths = (child / ancestor, slots[0] / "deep")
        recovery_counts = (3, counts[0])
        for directory in paths:
            shutil.rmtree(directory)
        if variant == "missing-witness":
            (child / "world/witness.bin").unlink()
        if variant == "foreign":
            materialize(slots[0], {"foreign.bin": b"untracked user content"})

        watched = [parent / ".git" / name for name in ("HEAD", "index", "logs/HEAD")]
        watched += [admin / name for name in ("HEAD", "index", "logs/HEAD")]
        watched += [parent / ".git/kotlin-submodule-step-receipts" / record]
        watched += list(admin.glob("sharedindex.*"))
        watched += [path for path in child.rglob("*") if path.is_file()]
        tail = child / ("tail/data.bin" if side == "original" else "tail")
        expected = original if side == "original" else target

        def custody():
            return {path: (inode(path), path.stat().st_mtime_ns, path.read_bytes()) for path in watched}

        initial = custody()
        refs = [git(repo, "show-ref") for repo in (parent, child)]
        parents = {path: inode(path) for path in (child, child / "stations", *slots)}
        inspect = f"--inspect-missing-{side}-directory"
        recover = f"--recover-{side}-directory"
        rc, preview = receipt(inspect, record)
        refusal = ("complete present structural replacements" if stock else {
            "missing-witness": "complete present structural replacements", "foreign": "untracked",
            "different-path-set": "complete present structural replacements",
        }.get(variant))
        if refusal:
            assert rc == 1 and refusal in preview["reason"], preview
        else:
            for index, directory in enumerate(paths):
                selected = directory.relative_to(child).as_posix()
                assert rc == 0 and preview["file"] == selected and preview["files"] == recovery_counts[index], preview
                assert (preview["remaining_directories"], preview["remaining_loose_files"]) == (1 - index, 0), preview
                assert preview["split_index_preserved"] == preview["mixed_staging"] == (side == "original"), preview
                if variant == "late":
                    displaced = admin / "retained-slot"
                    (child / "world").rename(displaced)
                    original_witness = displaced / "witness.bin"
                    materialize(child / "world", {"witness.bin": original_witness.read_bytes()})
                    watched.append(original_witness)
                    initial = custody()
                rc, published = receipt(recover, record, preview["index"])
                if variant == "late":
                    assert rc == 1 and "changed after confirmation" in published["reason"], published
                    break
                assert rc == 0 and published["file"] == selected and custody() == initial, published
                new_files = {name: data for name, data in expected.items() if name.startswith(selected + "/")}
                assert {p.relative_to(child).as_posix(): p.read_bytes() for p in directory.rglob("*") if p.is_file()} == new_files
                watched.extend(child / name for name in new_files)
                initial = custody()
                if index == 0:
                    assert not paths[1].exists()
                    rc, preview = receipt(inspect, record)
            if variant == "positive":
                assert published["pending_structural_exchanges"] == ["tail"], published
                rc, preview = receipt(f"--inspect-complete-{side}-file", record)
                assert rc == 0 and preview["file"] == "tail", preview
                previous = initial.pop(tail)
                rc, exchanged = receipt(f"--complete-{side}-file", record, preview["index"])
                assert rc == 0 and exchanged["file"] == "tail", exchanged
                retained = Path(exchanged["retained"])
                if side == "original":
                    retained /= "data.bin"
                watched[watched.index(tail)] = retained
                initial[retained] = previous
                assert {p.relative_to(child).as_posix(): p.read_bytes()
                        for p in child.rglob("*") if p.is_file() and p.name != ".git"} == expected
        assert custody() == initial
        assert {path: inode(path) for path in parents} == parents
        assert refs == [git(repo, "show-ref") for repo in (parent, child)]
        assert not (admin / "index.lock").exists()
        if stock or variant != "positive":
            assert not any(directory.exists() for directory in paths)
    print(json.dumps({"variant": variant, "side": side, "verified": True, "stock": stock,
                      "recovered": sum(recovery_counts) if not stock and variant == "positive" else 0}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("helper", type=Path)
    parser.add_argument("--side", choices=("original", "target"), default="target")
    parser.add_argument("--variant",
        choices=("positive", "missing-witness", "foreign", "late", "different-path-set"),
        default="positive")
    parser.add_argument("--stock", action="store_true")
    args = parser.parse_args()
    scenario(args.helper.resolve(), args.side, args.variant, args.stock)
