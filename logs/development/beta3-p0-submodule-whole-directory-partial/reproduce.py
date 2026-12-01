import base64
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

helper = Path(sys.argv[1])
stock = sys.argv[2] == "stock"

def git(cwd, *args):
    return subprocess.run(
        ["/usr/bin/git", "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
         "-c", "protocol.file.allow=always", "-C", str(cwd), *args],
        check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE).stdout.decode().strip()

def write_tree(root, entries):
    for name, content in entries.items():
        path = root / name
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_bytes(content)

def repository_record(root):
    admin = Path(git(root, "rev-parse", "--absolute-git-dir"))
    def identity(path):
        info = path.stat()
        return f"{info.st_dev}:{info.st_ino}"
    return {"checkout": str(root), "administration": str(admin),
            "checkout_identity": identity(root), "administration_identity": identity(admin),
            "commit": git(root, "rev-parse", "HEAD"),
            "metadata": {name: hashlib.sha256((admin / name).read_bytes()).hexdigest()
                         for name in ("HEAD", "index", "config")}}

def testcase(reverse, refusal=None):
    with tempfile.TemporaryDirectory(prefix="godot-r97-vcs-") as temporary:
        top = Path(temporary).resolve()
        upstream, root = top / "upstream", top / "project"
        upstream.mkdir()
        root.mkdir()
        git(upstream, "init", "-q")
        before = {"flatten/deep/original.bin": b"original flatten", "flatten/keep.bin": b"original keep",
                  "reshape": b"original reshape", "tail-shape": b"original tail",
                  "vault/side.bin": b"original vault", "vault/keep.bin": b"original witness",
                  "asset.txt": b"old"}
        after = {"flatten": b"target flatten", "reshape/deep/target.bin": b"target reshape",
                 "reshape/keep.bin": b"target keep", "tail-shape/deep/leaf.bin": b"target leaf",
                 "tail-shape/deep/keep.bin": b"target witness", "vault": b"target vault", "asset.txt": b"new"}
        write_tree(upstream, before)
        git(upstream, "add", "-A")
        git(upstream, "commit", "-qm", "original")
        old = git(upstream, "rev-parse", "HEAD")
        for path in ("flatten", "vault"):
            shutil.rmtree(upstream / path)
        for path in ("reshape", "tail-shape"):
            (upstream / path).unlink()
        write_tree(upstream, after)
        git(upstream, "add", "-A")
        git(upstream, "commit", "-qm", "target")
        new = git(upstream, "rev-parse", "HEAD")
        git(root, "init", "-q")
        git(root, "submodule", "add", "-q", str(upstream), "child")
        git(root, "commit", "-qam", "record target Gitlink")
        child = root / "child"
        git(child, "checkout", "-q", "--detach", old)
        child_record, root_record = repository_record(child), repository_record(root)
        admin = Path(child_record["administration"])
        env = dict(os.environ, GODOT_KOTLIN_VCS_WRITABLE_ROOT=str(root),
                   GODOT_KOTLIN_VCS_SWITCH_WORKTREE_ROOT=str(root), PYTHONDONTWRITEBYTECODE="1")

        def run(*args, stdin=None):
            p = subprocess.run([sys.executable, str(helper), str(root), *args],
                               input=stdin, env=env, capture_output=True)
            value = json.loads(p.stdout)
            print("reverse", reverse, refusal, *args[:1], p.returncode, value, flush=True)
            return p.returncode, value

        plan = {"ok": True, "root": root_record, "repositories": [root_record, child_record],
                "entries": [{"checked_out": False, "checkout": child_record, "parent": root_record,
                             "path": "child", "current": old, "target": new}]}
        rc, stage = run("--stage", base64.b64encode(json.dumps({"schema": "godot-kotlin-submodule-step-v1", "plan": plan}).encode()).decode())
        if rc or "record" not in stage:
            raise ValueError(stage)
        name = stage["record"]
        desired, other = (old, new) if reverse else (new, old)
        if reverse:
            git(child, "update-ref", "--no-deref", "-m", "fixture published HEAD", "HEAD", new, old)
        git(child, "read-tree", "--reset", "-u", desired)
        git(child, "restore", "--staged", f"--source={other}", "--", "asset.txt")
        directory, opposite, partial = (("flatten", "reshape", "vault/side.bin") if reverse else
                                        ("reshape", "flatten", "tail-shape/deep/leaf.bin"))
        git(child, "restore", f"--source={other}", "--worktree", "--", opposite)
        shutil.rmtree(child / directory)
        (child / partial).unlink()
        if refusal == "foreign":
            (child / partial).parent.joinpath("foreign-directory").mkdir()
        side = "original" if reverse else "target"
        metadata_paths = [root / ".git/index", root / ".git/HEAD", root / ".git/logs/HEAD",
                          admin / "HEAD", admin / "index", admin / "logs/HEAD",
                          root / ".git/kotlin-submodule-step-receipts" / name]
        def fingerprints(paths):
            return {str(p): (p.stat().st_dev, p.stat().st_ino, p.read_bytes()) for p in paths}
        frozen = fingerprints(metadata_paths)
        refs = (git(root, "show-ref"), git(child, "show-ref"))
        surviving = fingerprints(p for p in child.rglob("*") if p.is_file())
        parent_info = (child / partial).parent.stat()
        expected = before if reverse else after
        rc, preview = run(f"--inspect-missing-{side}-directory", name)
        if stock or refusal == "foreign":
            assert rc != 0 and ("complete present structural replacements" if stock else "untracked files or changed identity") in str(preview)
            assert not (child / directory).exists() and not (child / partial).exists()
        else:
            assert rc == 0 and preview["file"] == directory and preview["remaining_loose_files"] == 1
            if refusal == "late":
                late = (child / partial).parent / "keep.bin"
                assert late.is_file()
                with late.open("r+b") as stream:
                    stream.write(b"non-recorded bytes")
                    stream.truncate()
                surviving[str(late)] = fingerprints([late])[str(late)]
            if refusal == "late-file":
                (child / partial).write_bytes(b"late user file")
            rc, result = run(f"--recover-{side}-directory", name, preview["index"])
            if refusal == "late":
                assert rc != 0 and not (child / directory).exists() and not (child / partial).exists()
            elif refusal == "late-file":
                assert rc != 0 and not (child / directory).exists() and (child / partial).read_bytes() == b"late user file"
            else:
                assert rc == 0 and result["file"] == directory and not (child / partial).exists()
                assert {p.relative_to(child).as_posix(): p.read_bytes() for p in (child / directory).rglob("*") if p.is_file()} == {
                    p: data for p, data in expected.items() if p.startswith(directory + "/")}
                rc, leaf = run(f"--inspect-missing-{side}-file", name)
                assert rc == 0 and leaf["file"] == partial and leaf["pending_structural_exchanges"] == [opposite]
                rc, result = run(f"--recover-{side}-file", name, leaf["index"])
                assert rc == 0 and (child / partial).read_bytes() == expected[partial]
                current_parent = (child / partial).parent.stat()
                assert (current_parent.st_dev, current_parent.st_ino) == (parent_info.st_dev, parent_info.st_ino)
                assert fingerprints(Path(p) for p in surviving) == surviving
                counterpart_inode = (child / opposite).stat().st_ino
                counterpart_paths = [p for p in surviving if p == str(child / opposite) or p.startswith(str(child / opposite) + "/")]
                counterpart = {p: surviving.pop(p) for p in counterpart_paths}
                archives = set(admin.glob("kotlin-submodule-structure-*"))
                rc, exchange = run(f"--inspect-complete-{side}-file", name)
                assert rc == 0 and exchange["file"] == opposite
                rc, result = run(f"--complete-{side}-file", name, exchange["index"])
                assert rc == 0 and result["file"] == opposite
                [archive] = set(admin.glob("kotlin-submodule-structure-*")) - archives
                retained = archive / "retained"
                assert retained.stat().st_ino == counterpart_inode
                assert all(fingerprints([retained / Path(p).relative_to(child / opposite)])[
                    str(retained / Path(p).relative_to(child / opposite))] == data for p, data in counterpart.items())
                seen = {p.relative_to(child).as_posix(): p.read_bytes() for p in child.rglob("*")
                        if p.is_file() and p != child / ".git"}
                assert seen == expected
        assert fingerprints(metadata_paths) == frozen
        assert (git(root, "show-ref"), git(child, "show-ref")) == refs
        assert fingerprints(Path(p) for p in surviving) == surviving
        assert not (admin / "index.lock").exists() and not (admin / "HEAD.lock").exists()

for reverse in (False, True):
    testcase(reverse)
if not stock:
    testcase(False, "foreign")
    testcase(True, "late")
    testcase(False, "late-file")
print("R97_DIRECT_HELPER_COMPLETE", stock)
