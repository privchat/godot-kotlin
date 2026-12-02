#!/usr/bin/env python3
"""Exercise grouped recovery combining absent and incomplete destination slots."""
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


def scenario(helper, side, first, variant, stock):
    ancestor = "world/arena"
    stable = ("world/witness.bin", "paths-a/keep.bin", "paths-b/keep.bin")
    common = {name: b"preserved recorded sibling\0" for name in stable}
    ordinary = [f"{directory}/file-{index:02}.bin" for directory in ("paths-a", "paths-b")
                for index in range(31 if variant == "oversized" else 16)]
    original = {
        f"{ancestor}/flatten/deep/data.bin": b"original interior leaf",
        f"{ancestor}/flatten/deep/keep.bin": b"original interior witness",
        f"{ancestor}/flatten/second.bin": b"original directory witness",
        f"{ancestor}/reshape": b"original file",
        f"{ancestor}/notes/deep/keep.bin": b"original nested ordinary",
        "tail": b"original inode",
    }
    target = {
        f"{ancestor}/flatten": b"target file",
        f"{ancestor}/reshape/deep/data.bin": b"target interior leaf",
        f"{ancestor}/reshape/deep/keep.bin": b"target interior witness",
        f"{ancestor}/reshape/second.bin": b"target directory witness",
        f"{ancestor}/notes/deep/keep.bin": b"target nested ordinary",
        "tail/deep/data.bin": b"target inode",
    }
    absent_slot = f"{ancestor}/z-absent"
    if (side == "original") == (first == "directory"):
        original[f"{absent_slot}/content.bin"] = b"original structural directory"
        target[absent_slot] = b"target structural file"
    else:
        original[absent_slot] = b"original structural file"
        target[f"{absent_slot}/content.bin"] = b"target structural directory"
    original.update({name: b"original" + name.encode() for name in ordinary})
    target.update({name: b"target" + name.encode() for name in ordinary})

    with tempfile.TemporaryDirectory(prefix="godot-grouped-present-") as scratch:
        directory = Path(scratch).resolve()
        upstream, parent = directory / "source", directory / "root"
        for repo in (upstream, parent):
            repo.mkdir()
            git(repo, "init", "-qb", "main")
        materialize(upstream, common | original)
        git(upstream, "add", "-A")
        git(upstream, "commit", "-qm", "original")
        old = git(upstream, "rev-parse", "HEAD")
        shutil.rmtree(upstream / ancestor)
        (upstream / "tail").unlink()
        materialize(upstream, common | target)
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
            materialize(child, {"tail/deep/data.bin": target["tail/deep/data.bin"]})
            # Retain a mixed stage-zero split index in the reverse direction.
            oid = git(child, "rev-parse", f"{new}:{ordinary[0]}")
            git(child, "update-index", "--cacheinfo", "100644", oid, ordinary[0])
            git(child, "update-index", "--split-index")
        else:
            git(child, "read-tree", "--reset", "-u", new)
            shutil.rmtree(child / "tail")
            materialize(child, {"tail": original["tail"]})
        slot = f"{ancestor}/" + ("flatten" if side == "original" else "reshape")
        selected = absent_slot
        partial = f"{slot}/deep"
        shutil.rmtree(child / partial)
        if first == "directory":
            shutil.rmtree(child / selected)
        else:
            (child / selected).unlink()
        if variant == "missing-witness":
            (child / slot / "second.bin").unlink()
        if variant == "foreign":
            materialize(child, {f"{slot}/foreign.bin": b"untracked content"})
        for name in ordinary:
            (child / name).unlink()
        watched = [parent / ".git" / name for name in ("HEAD", "index", "logs/HEAD")]
        watched += [admin / name for name in ("HEAD", "index", "logs/HEAD")]
        watched += [parent / ".git/kotlin-submodule-step-receipts" / record]
        watched += list(admin.glob("sharedindex.*"))
        watched += [path for path in child.rglob("*") if path.is_file()]
        tail = child / ("tail/deep/data.bin" if side == "original" else "tail")
        expected = original if side == "original" else target
        recovered = {name: data for name, data in expected.items()
                     if name == selected or name.startswith(selected + "/")}

        def custody():
            return {path: (inode(path), path.stat().st_mtime_ns, path.read_bytes()) for path in watched}

        initial = custody()
        refs = [git(repo, "show-ref") for repo in (parent, child)]
        parents = {str(path): inode(path) for path in (child, child / ancestor, child / slot,
                                                        child / "paths-a", child / "paths-b")}
        other_kind = "directory" if first == "file" else "file"
        if not stock and variant != "oversized":
            wrong_rc, wrong_action = receipt(f"--inspect-missing-{side}-{other_kind}", record)
            assert wrong_rc == 1 and f"use the {first} recovery action" in wrong_action["reason"], wrong_action
        rc, preview = receipt(f"--inspect-missing-{side}-{first}", record)
        if stock or variant in ("missing-witness", "foreign", "oversized"):
            assert rc == 1 and not (child / selected).exists(), preview
            rep = ("recovery requires between 1 and 32 missing files" if stock else
                   "no verified remaining file" if variant == "missing-witness" else
                   "between 1 and 64 missing files" if variant == "oversized" else "untracked")
            assert rep in preview["reason"], preview
        else:
            assert rc == 0 and preview["file"] == selected and preview["files"] == len(recovered), preview
            expected_next = (1, 0)
            assert (preview["remaining_directories"], preview["remaining_loose_files"]) == expected_next, preview
            assert preview["split_index_preserved"] == (side == "original"), preview
            assert preview["mixed_staging"] == (side == "original"), preview
            if variant == "late":
                displaced = admin / "directory-retained"
                (child / slot).rename(displaced)
                for path in watched.copy():
                    if (child / slot) in path.parents:
                        relative = path.relative_to(child / slot)
                        materialize(child, {path.relative_to(child).as_posix(): (displaced / relative).read_bytes()})
                        watched.append(displaced / relative)
                initial = custody()
                parents[str(child / slot)] = inode(child / slot)
            rc, published = receipt(f"--recover-{side}-{first}", record, preview["index"])
            if variant == "late":
                assert rc == 1 and not (child / selected).exists() and "changed after confirmation" in published["reason"], published
            else:
                assert rc == 0 and published["file"] == selected, published
                assert all((child / name).read_bytes() == data for name, data in recovered.items())
                assert custody() == initial
                watched.extend(child / name for name in recovered)
                initial = custody()
                rc, preview = receipt(f"--inspect-missing-{side}-directory", record)
                assert rc == 0 and preview["file"] == partial and preview["files"] == 2, preview
                assert (preview["remaining_directories"], preview["remaining_loose_files"]) == (0, len(ordinary)), preview
                rc, published = receipt(f"--recover-{side}-directory", record, preview["index"])
                assert rc == 0 and published["file"] == partial and custody() == initial, published
                for name in (partial + "/data.bin", partial + "/keep.bin"):
                    assert (child / name).read_bytes() == expected[name]
                    watched.append(child / name)
                initial = custody()
                for name in ordinary:
                    rc, preview = receipt(f"--inspect-missing-{side}-file", record)
                    assert rc == 0 and preview["file"] == name, preview
                    rc, publication = receipt(f"--recover-{side}-file", record, preview["index"])
                    assert rc == 0 and publication["file"] == name, publication
                    assert (child / name).read_bytes() == expected[name] and custody() == initial
                    watched.append(child / name)
                    initial = custody()
                assert publication["pending_structural_exchanges"] == ["tail"], publication
                rc, preview = receipt(f"--inspect-complete-{side}-file", record)
                assert rc == 0 and preview["file"] == "tail", preview
                previous = initial[tail]
                tail_index = watched.index(tail)
                rc, exchanged = receipt(f"--complete-{side}-file", record, preview["index"])
                assert rc == 0 and exchanged["file"] == "tail", exchanged
                retained = Path(exchanged["retained"])
                if side == "original":
                    retained /= "deep/data.bin"
                assert (inode(retained), retained.stat().st_mtime_ns, retained.read_bytes()) == previous
                watched[tail_index] = retained
                initial[retained] = initial.pop(tail)
                assert {path.relative_to(child).as_posix(): path.read_bytes()
                        for path in child.rglob("*") if path.is_file() and path.name != ".git"} == common | expected
        assert initial == custody()
        assert {path: inode(Path(path)) for path in parents} == parents
        assert refs == [git(repo, "show-ref") for repo in (parent, child)]
        assert not (admin / "index.lock").exists()
        if stock or variant != "positive":
            assert not (child / selected).exists() and not (child / partial).exists()
            assert not any((child / name).exists() for name in ordinary)
    print(json.dumps({"variant": variant, "side": side, "first": first, "verified": True, "stock": stock}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("helper", type=Path)
    parser.add_argument("--side", choices=("original", "target"), default="target")
    parser.add_argument("--first", choices=("file", "directory"), default="directory")
    parser.add_argument("--variant", choices=("positive", "missing-witness", "foreign", "late", "oversized"), default="positive")
    parser.add_argument("--stock", action="store_true")
    args = parser.parse_args()
    scenario(args.helper.resolve(), args.side, args.first, args.variant, args.stock)
