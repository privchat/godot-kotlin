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

def git(cwd, *args, env=None):
    return subprocess.run(
        ["/usr/bin/git", "--no-optional-locks", "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
         "-c", "protocol.file.allow=always", "-C", str(cwd), *args],
        check=True, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE).stdout.decode().strip()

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

def testcase(case):
    with tempfile.TemporaryDirectory(prefix="godot-r101-vcs-") as temporary:
        top = Path(temporary).resolve()
        upstream, root = top / "upstream", top / "project"
        upstream.mkdir()
        root.mkdir()
        git(upstream, "init", "-q")
        descriptor = {"max": (32, 32), "too-many": (22, 22, 21), "single-oversized": (33, 1)}
        counts = descriptor.get(case, (20, 20))
        before, after = {"asset.txt": b"original"}, {"asset.txt": b"target"}
        for group, count in enumerate(counts):
            parent = f"group{group}"
            if not (case == "unwitnessed" and group == 1):
                before[f"{parent}/keep.bin"] = after[f"{parent}/keep.bin"] = b"tracked witness"
            for leaf in range(count):
                path = f"{parent}/missing/{leaf:02d}.bin"
                before[path] = f"original {group}, {leaf}".encode()
                after[path] = f"target {group}, {leaf}".encode()
        if case == "oversized-bytes":
            for path in before.keys():
                if path.endswith(".bin"):
                    before[path] = after[path] = b"x" * 240_000
        if case == "loose":
            before["group1/scatter.bin"] = after["group1/scatter.bin"] = b"tracked loose"
        def write(entries):
            for name, data in entries.items():
                path = upstream / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
        write(before)
        git(upstream, "add", "-A")
        git(upstream, "commit", "-qm", "original")
        old = git(upstream, "rev-parse", "HEAD")
        write(after)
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
        def run(*args):
            p = subprocess.run([sys.executable, str(helper), str(root), *args], env=env, capture_output=True)
            value = json.loads(p.stdout)
            print(case, *args[:1], p.returncode, value, flush=True)
            return p.returncode, value
        plan = {"ok": True, "root": root_record, "repositories": [root_record, child_record],
                "entries": [{"checked_out": False, "checkout": child_record, "parent": root_record,
                             "path": "child", "current": old, "target": new}]}
        rc, stage = run("--stage", base64.b64encode(json.dumps({
            "schema": "godot-kotlin-submodule-step-v1", "plan": plan}).encode()).decode())
        assert rc == 0 and "record" in stage
        name = stage["record"]
        reverse = case in ("reverse", "late")
        if reverse:
            git(child, "update-ref", "--no-deref", "-m", "fixture published target", "HEAD", new, old)
        else:
            private = dict(os.environ, GIT_INDEX_FILE=str(top / "private-index"))
            git(child, "read-tree", old, env=private)
            git(child, "read-tree", "--reset", "-u", new, env=private)
        paths = [root / ".git" / leaf for leaf in ("HEAD", "index", "logs/HEAD")] + [
            admin / leaf for leaf in ("HEAD", "index", "logs/HEAD")]
        paths.append(root / ".git/kotlin-submodule-step-receipts" / name)
        missing = [child / f"group{i}/missing" for i in range(len(counts))]
        for directory in missing:
            shutil.rmtree(directory)
        if case == "loose":
            (child / "group1/scatter.bin").unlink()
        paths.extend(path for path in child.rglob("*") if path.is_file())
        def custody():
            return {path: (path.stat().st_dev, path.stat().st_ino, path.stat().st_mtime_ns, path.read_bytes())
                    for path in paths}
        before_custody = custody()
        parents = [(p.parent.stat().st_dev, p.parent.stat().st_ino) for p in missing]
        refs = (git(root, "show-ref"), git(child, "show-ref"))
        side = "original" if reverse else "target"
        rc, preview = run(f"--inspect-missing-{side}-directory", name)
        if stock or case in ("unwitnessed", "single-oversized", "too-many", "loose", "oversized-bytes"):
            assert rc == 1 and all(not path.exists() for path in missing)
        else:
            selected = before if reverse else after
            for i, directory in enumerate(missing):
                assert rc == 0 and preview["file"] == directory.relative_to(child).as_posix()
                assert preview["files"] == counts[i] and preview["remaining_directories"] == len(counts) - i - 1
                if case == "late":
                    missing[1].mkdir()
                    (missing[1] / "user.bin").write_bytes(b"late user data")
                rc, result = run(f"--recover-{side}-directory", name, preview["index"])
                if case == "late":
                    assert rc == 1 and not missing[0].exists()
                    assert (missing[1] / "user.bin").read_bytes() == b"late user data"
                    break
                assert rc == 0 and result["file"] == preview["file"]
                assert all(not path.exists() for path in missing[i+1:])
                actual = {f.relative_to(child).as_posix(): f.read_bytes()
                          for f in directory.rglob("*") if f.is_file()}
                assert actual == {path: data for path, data in selected.items() if path.startswith(preview["file"] + "/")}
                paths.extend(path for path in directory.rglob("*") if path.is_file())
                for path, fingerprint in before_custody.items():
                    assert custody()[path] == fingerprint
                before_custody = custody()
                if i + 1 < len(missing):
                    rc, preview = run(f"--inspect-missing-{side}-directory", name)
            if case != "late":
                actual = {p.relative_to(child).as_posix(): p.read_bytes() for p in child.rglob("*")
                          if p.is_file() and p != child / ".git"}
                assert actual == selected
        assert custody() == before_custody
        assert [(p.parent.stat().st_dev, p.parent.stat().st_ino) for p in missing] == parents
        assert (git(root, "show-ref"), git(child, "show-ref")) == refs
        assert not (admin / "HEAD.lock").exists() and not (admin / "index.lock").exists()
        assert not list(admin.glob("kotlin-submodule-tree-*"))

testcase("forward")
testcase("reverse")
if not stock:
    for case in ("max", "unwitnessed", "single-oversized", "too-many", "loose", "oversized-bytes", "late"):
        testcase(case)
print("R101_DIRECT_HELPER_COMPLETE", stock)
