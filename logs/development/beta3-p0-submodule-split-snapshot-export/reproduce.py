import base64
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from zipfile import ZipFile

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
    with tempfile.TemporaryDirectory(prefix="godot-r100-vcs-") as temporary:
        top = Path(temporary).resolve()
        upstream, root = top / "upstream", top / "project"
        upstream.mkdir()
        root.mkdir()
        git(upstream, "init", "-q")
        (upstream / "asset.txt").write_bytes(b"original")
        (upstream / "variant.txt").write_bytes(b"original variant")
        for number in range(1, 15):
            (upstream / f"keep-{number}.txt").write_bytes(f"shared {number}".encode())
        git(upstream, "add", "-A")
        git(upstream, "commit", "-qm", "original")
        old = git(upstream, "rev-parse", "HEAD")
        (upstream / "asset.txt").write_bytes(b"target")
        (upstream / "variant.txt").write_bytes(b"target variant")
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
            command_env = env if args[0] == "--stage" else dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
            p = subprocess.run([sys.executable, str(helper), str(root), *args], env=command_env, capture_output=True)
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
        git(child, "restore", f"--source={new}", "--staged", "--", "asset.txt")
        git(child, "restore", f"--source={new}", "--worktree", "--", "variant.txt")
        if case == "foreign":
            raw = root / "candidate-staged-bytes"
            raw.write_bytes(b"user's private stage")
            oid = git(child, "hash-object", "-w", str(raw))
            git(child, "update-index", "--cacheinfo", "100644", oid, "asset.txt")
        elif case == "hidden":
            git(child, "update-index", "--skip-worktree", "asset.txt")
        if case != "full":
            git(child, "update-index", "--split-index")
        shards = set(admin.glob("sharedindex.*"))
        output = top / "export"
        output.mkdir(mode=0o700)
        archive_path = output / "godot-kotlin-mixed-submodule-files.zip"
        receipt = root / ".git/kotlin-submodule-step-receipts" / name
        paths = [root / ".git" / leaf for leaf in ("HEAD", "index", "logs/HEAD")] + [
            admin / leaf for leaf in ("HEAD", "index", "logs/HEAD")]
        paths.extend([receipt, *sorted(shards)])
        paths.extend(path for path in child.rglob("*") if path.is_file())
        def custody():
            return {path: (path.stat().st_dev, path.stat().st_ino, path.stat().st_mtime_ns, path.read_bytes())
                    for path in paths}
        before = custody()
        refs = (git(root, "show-ref"), git(child, "show-ref"))
        rc, preview = run("--inspect-mixed-files", name)
        if stock or case in ("foreign", "hidden"):
            assert rc == 1 and not list(output.iterdir())
        else:
            assert rc == 0 and preview["staged_present"] == len(list(p for p in child.iterdir() if p.name != ".git"))
            if case in ("late-shard", "late-primary"):
                replaced = next(iter(shards)) if case == "late-shard" else admin / "index"
                alternate = admin / "fixture-replacement"
                alternate.write_bytes(replaced.read_bytes())
                alternate.replace(replaced)
                before[replaced] = custody()[replaced]
            if case == "occupied":
                archive_path.write_bytes(b"user pre-existing archive")
            rc, result = run("--export-mixed-files", name, preview["snapshot"], str(output))
            if case.startswith("late"):
                assert rc == 1 and "changed after confirmation opened" in str(result) and not list(output.iterdir())
            elif case == "occupied":
                assert rc == 1 and list(output.iterdir()) == [archive_path]
                assert archive_path.read_bytes() == b"user pre-existing archive"
            else:
                assert rc == 0 and result["state"] == "exported" and list(output.iterdir()) == [archive_path]
                assert hashlib.sha256(archive_path.read_bytes()).hexdigest() == result["sha256"]
                with ZipFile(archive_path) as archive:
                    expected = {path.name for path in child.iterdir() if path.name != ".git"}
                    assert set(archive.namelist()) == {"manifest.json"} | {f"{layer}/{path}" for path in expected for layer in ("files", "staged")}
                    assert archive.read("files/asset.txt") == b"original"
                    assert archive.read("staged/asset.txt") == b"target"
                    assert archive.read("files/variant.txt") == b"target variant"
                    assert archive.read("staged/variant.txt") == b"original variant"
                    manifest = json.loads(archive.read("manifest.json"))
                    assert manifest["receipt"] == name and manifest["head"] == old
                    assert manifest["index_sha256"] == hashlib.sha256((admin / "index").read_bytes()).hexdigest()
                    assert manifest.get("shared_index_sha256", {}) == {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in shards}
        if not stock:
            assert custody() == before
        else:
            assert all(custody()[path][:2] + custody()[path][3:] == value[:2] + value[3:] for path, value in before.items())
        assert (git(root, "show-ref"), git(child, "show-ref")) == refs
        assert set(admin.glob("sharedindex.*")) == shards
        assert not (admin / "HEAD.lock").exists() and not (admin / "index.lock").exists()

testcase("positive")
if not stock:
    for case in ("late-shard", "late-primary", "occupied", "hidden", "foreign", "full"):
        testcase(case)
print("R100_DIRECT_HELPER_COMPLETE", stock)
