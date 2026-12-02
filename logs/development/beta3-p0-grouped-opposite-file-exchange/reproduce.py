#!/usr/bin/env python3
"""Resume more than 32 verified worktree exchanges across witnessed parents."""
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


def scenario(helper, side, variant, stock):
    counts = {"per-parent-limit": (33, 1), "over-limit": (32, 32, 1),
              "upper-limit": (32, 32)}.get(variant, (17, 17))
    groups = tuple(f"sector-{index}" for index in range(len(counts)))
    paths = tuple(f"{group}/cell-{index:02}.bin" for group, count in zip(groups, counts)
                  for index in range(count))
    witnesses = {f"{group}/witness.bin": b"unchanged captured witness" for group in groups}
    if variant == "missing-witness":
        del witnesses[f"{groups[-1]}/witness.bin"]
    original = {name: b"original " + name.encode() for name in (*paths, "active.bin", "staged.bin")}
    target = {name: b"target " + name.encode() for name in (*paths, "active.bin", "staged.bin")}
    original.update(witnesses)
    target.update(witnesses)
    missing_subtree = ("lost/subtree/a.bin", "lost/subtree/b.bin")
    if variant == "missing-directory":
        original.update({name: b"original " + name.encode() for name in missing_subtree})
        target.update({name: b"target " + name.encode() for name in missing_subtree})
        original["lost/witness.bin"] = target["lost/witness.bin"] = b"independent witness"
    source, selected = (target, original) if side == "original" else (original, target)
    with tempfile.TemporaryDirectory(prefix="godot-batched-exchanges-") as scratch:
        upstream, parent = (Path(scratch).resolve() / name for name in ("source", "root"))
        for repo in (upstream, parent):
            repo.mkdir()
            git(repo, "init", "-qb", "main")
        materialize(upstream, original)
        git(upstream, "add", "-A")
        git(upstream, "commit", "-qm", "original")
        old = git(upstream, "rev-parse", "HEAD")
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
            oid = git(child, "rev-parse", f"{new}:staged.bin")
            git(child, "update-index", "--cacheinfo", "100644", oid, "staged.bin")
            git(child, "update-index", "--split-index")
        else:
            git(child, "read-tree", "--reset", "-u", new)
        materialize(child, {name: source[name] for name in paths})
        if variant == "missing":
            (child / "staged.bin").unlink()
        if variant == "missing-directory":
            shutil.rmtree(child / "lost/subtree")
        if variant == "untracked":
            (child / groups[-1] / "untracked.bin").write_bytes(b"protected user file")
        if variant == "edited":
            (child / paths[-1]).write_bytes(b"protected user edit")
        watched = [parent / ".git" / name for name in ("HEAD", "index", "logs/HEAD")]
        watched += [admin / name for name in ("HEAD", "index", "logs/HEAD")]
        watched += [parent / ".git/kotlin-submodule-step-receipts" / record, *admin.glob("sharedindex.*")]
        refs = [git(repo, "show-ref") for repo in (parent, child)]

        def custody(files):
            return {path: (inode(path), path.stat().st_mtime_ns, path.read_bytes()) for path in files}

        metadata = custody(watched)
        live = {name: child / name for name in (*paths, *witnesses, "active.bin", "staged.bin")
                if (child / name).exists()}
        if variant == "missing-directory":
            live["lost/witness.bin"] = child / "lost/witness.bin"
        if variant == "untracked":
            foreign = child / groups[-1] / "untracked.bin"
            live[foreign.relative_to(child).as_posix()] = foreign
        original_live = custody(live.values())
        dir_ids = {child / group: inode(child / group) for group in groups}
        inspected = f"--inspect-complete-{side}-file"
        execute = f"--complete-{side}-file"
        if missing_entry := {"missing": "staged.bin", "missing-directory": "lost/subtree"}.get(variant):
            kind = "file" if variant == "missing" else "directory"
            rc, first = receipt(f"--inspect-missing-{side}-{kind}", record)
            if stock:
                assert rc == 1 and "remaining files do not match" in first["reason"], first
            else:
                assert rc == 0 and first["file"] == missing_entry and first["pending_exchange"] == len(paths), first
                rc, saved = receipt(f"--recover-{side}-{kind}", record, first["index"])
                assert rc == 0 and saved["pending_exchange"] == len(paths), saved
                restored = ("staged.bin",) if kind == "file" else missing_subtree
                assert saved["files"] == len(restored), saved
                for name in restored:
                    assert (child / name).read_bytes() == selected[name]
                    live[name] = child / name
                original_live = custody(live.values())
        if not (missing_entry and stock):
            rc, preview = receipt(inspected, record)
            refusal = "between 1 and 32" if stock else {
                "missing-witness": "between 1 and 32", "per-parent-limit": "between 1 and 32",
                "over-limit": "between 1 and 32", "untracked": "untracked", "edited": "bytes differ",
            }.get(variant)
            if refusal:
                assert rc == 1 and refusal in preview["reason"], preview
            else:
                for offset, name in enumerate(paths):
                    assert rc == 0 and preview["file"] == name and preview["remaining"] == len(paths) - offset - 1, preview
                    assert preview["split_index_preserved"] == preview["mixed_staging"] == (side == "original"), preview
                    if variant == "late-parent":
                        group = groups[-1]
                        retained_parent = admin / "fixture-moved-parent"
                        (child / group).rename(retained_parent)
                        (child / group).mkdir()
                        for retained_file in retained_parent.iterdir():
                            os.link(retained_file, child / group / retained_file.name)
                        # The same file inodes remain visible at both spellings. The parent itself changed.
                        dir_ids[child / group] = inode(child / group)
                        hardlinks = [retained_file for retained_file in retained_parent.iterdir()]
                        for retained_file in hardlinks:
                            retained_file.unlink()
                        original_live = custody(live.values())
                    rc, result = receipt(execute, record, preview["index"])
                    if variant == "late-parent":
                        assert rc == 1 and "changed after confirmation" in result["reason"], result
                        break
                    assert rc == 0 and result["file"] == name and not result["retire"] and custody(watched) == metadata, result
                    held = Path(result["retained"])
                    old_identity = original_live.pop(child / name)
                    assert (inode(held), held.read_bytes()) == (old_identity[0], old_identity[2]), result
                    original_live[held] = custody((held,))[held]
                    assert (child / name).read_bytes() == selected[name]
                    original_live[child / name] = custody((child / name,))[child / name]
                    if offset + 1 < len(paths):
                        rc, preview = receipt(inspected, record)
                if variant in ("complete", "missing", "missing-directory", "upper-limit"):
                    rc, finished = receipt(inspected, record)
                    assert rc == 1 and "between 1 and 32" in finished["reason"], finished
                    assert {p.relative_to(child).as_posix(): p.read_bytes()
                            for p in child.rglob("*") if p.is_file() and p.name != ".git"} == selected
        assert custody(original_live) == original_live and custody(watched) == metadata
        assert {path: inode(path) for path in dir_ids} == dir_ids
        assert refs == [git(repo, "show-ref") for repo in (parent, child)]
        assert not (admin / "index.lock").exists()
        exchanged = len(tuple(admin.glob("kotlin-submodule-exchange-*")))
        assert exchanged == (len(paths) if not stock and variant in ("complete", "missing", "missing-directory", "upper-limit") else 0)
    print(json.dumps({"variant": variant, "side": side, "verified": True, "stock": stock, "exchanged": exchanged}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("helper", type=Path)
    parser.add_argument("--side", choices=("original", "target"), default="target")
    parser.add_argument("--variant", default="complete", choices=("complete", "missing", "missing-directory", "missing-witness",
                        "per-parent-limit", "over-limit", "upper-limit", "untracked", "edited", "late-parent"))
    parser.add_argument("--stock", action="store_true")
    args = parser.parse_args()
    scenario(args.helper.resolve(), args.side, args.variant, args.stock)
