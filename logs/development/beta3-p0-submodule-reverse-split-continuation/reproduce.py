import base64
import hashlib
import json
import os
from pathlib import Path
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
    with tempfile.TemporaryDirectory(prefix="godot-r99-vcs-") as temporary:
        top = Path(temporary).resolve()
        upstream, root = top / "upstream", top / "project"
        upstream.mkdir()
        root.mkdir()
        git(upstream, "init", "-q")
        (upstream / "asset.txt").write_bytes(b"original")
        (upstream / "removed.txt").write_bytes(b"removed")
        for number in range(1, 15):
            (upstream / f"keep-{number}.txt").write_bytes(f"shared {number}".encode())
        git(upstream, "add", "-A")
        git(upstream, "commit", "-qm", "original")
        old = git(upstream, "rev-parse", "HEAD")
        (upstream / "asset.txt").write_bytes(b"target")
        (upstream / "removed.txt").unlink()
        (upstream / "new.txt").write_bytes(b"added")
        git(upstream, "add", "-A")
        git(upstream, "commit", "-qm", "target")
        new = git(upstream, "rev-parse", "HEAD")
        git(root, "init", "-q")
        git(root, "submodule", "add", "-q", str(upstream), "child")
        git(root, "commit", "-qam", "record target Gitlink")
        child = root / "child"
        git(child, "checkout", "-q", "--detach", old)
        if case == "recorded-split":
            git(child, "update-index", "--split-index")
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
        if case == "wrong-shard":
            git(child, "update-index", "--split-index")
            from_entries = {}
            for line in git(child, "ls-tree", "-r", new).splitlines():
                fields, path = line.split("\t")
                from_entries[path] = fields.split()[2]
            git(child, "-c", "core.splitIndex=true", "-c", "splitIndex.maxPercentChange=100",
                "-c", "splitIndex.sharedIndexExpire=never", "update-index", "--force-remove", "removed.txt")
            for path in ("asset.txt", "new.txt"):
                git(child, "-c", "core.splitIndex=true", "-c", "splitIndex.maxPercentChange=100",
                    "-c", "splitIndex.sharedIndexExpire=never", "update-index", "--add", "--cacheinfo",
                    "100644", from_entries[path], path)
        elif case != "recorded-split":
            git(child, "read-tree", new)
            if case != "full":
                git(child, "update-index", "--split-index")
        git(child, "update-ref", "--no-deref", "-m", "fixture reached target HEAD", "HEAD", new, old)

        def fingerprints(paths):
            return {str(p): (p.stat().st_dev, p.stat().st_ino, p.read_bytes()) for p in paths}
        def shard_files():
            return set(admin.glob("sharedindex.*"))
        def shared_index():
            return git(child, "rev-parse", "--shared-index-path")
        shards = shard_files()
        frozen_shards = fingerprints(shards)
        initial_shard = shared_index()
        initial_index = fingerprints([admin / "index"])
        protected = tuple(root / ".git" / p for p in ("HEAD", "index", "logs/HEAD"))
        receipt = root / ".git/kotlin-submodule-step-receipts" / name
        protected += (receipt,)
        frozen = fingerprints(protected)
        initial_head = fingerprints([admin / "HEAD", admin / "logs/HEAD"])
        worktree = fingerprints(p for p in child.rglob("*") if p.is_file())
        refs = (git(root, "show-ref"), git(child, "show-ref"))
        if case == "recorded-split":
            rc, preview = run("--inspect-rewind", name)
            assert rc == 0
            rc, answer = run("--rewind-partial", name, preview["index"])
            assert rc == 0 and answer["state"] == "rewound"
            assert not git(child, "status", "--porcelain")
            assert (admin / "HEAD").read_text() == old + "\n"
            assert shared_index() == initial_shard and fingerprints(shards) == frozen_shards
            assert fingerprints([admin / "index"]) == initial_index and fingerprints(protected) == frozen
            assert fingerprints(Path(path) for path in worktree) == worktree
            assert (git(root, "show-ref"), git(child, "show-ref")) == refs
            assert not (admin / "HEAD.lock").exists() and not (admin / "index.lock").exists()
            return
        rc, preview = run("--inspect-restore-index", name)
        if case == "wrong-shard" or (stock and rc == 1):
            assert rc == 1 and ("outside the two recorded trees" if not stock else "entry flags") in str(preview)
            assert fingerprints(protected) == frozen and fingerprints([admin / "index"]) == initial_index
            assert fingerprints([admin / "HEAD", admin / "logs/HEAD"]) == initial_head
            assert fingerprints(shards) == frozen_shards
            return
        assert rc == 0 and preview["head"] == new and preview["split_index_preserved"] == (not stock and case != "full")
        rc, answer = run("--restore-index", name, preview["index"])
        assert rc == 0 and answer["state"] == "index-restored"
        assert fingerprints([admin / "HEAD", admin / "logs/HEAD"]) == initial_head
        assert shard_files() == shards and fingerprints(shards) == frozen_shards
        assert shared_index() == ("" if stock else initial_shard)
        assert fingerprints([admin / "index"]) != initial_index
        target_files = {path for path in git(child, "ls-tree", "-r", "--name-only", old).splitlines()}
        observed = set(git(child, "ls-files").splitlines())
        assert observed == target_files
        assert not git(child, "diff", "--cached", old, "--")
        if case == "noncanonical":
            primary = admin / "index"
            canonical = primary.read_bytes()
            # Git ignores uppercase optional extensions. Its resolved entries and
            # live shard therefore stay identical across this raw format change.
            changed_body = canonical[:-20] + b"TEST" + (4).to_bytes(4, "big") + b"user"
            primary.write_bytes(changed_body + hashlib.sha1(changed_body).digest())
            assert shared_index() == initial_shard
            assert not git(child, "diff", "--cached", old, "--")
            assert primary.read_bytes() != canonical
            changed = fingerprints([admin / "index"])
            rc, preview = run("--inspect-rewind", name)
            assert rc == 1 and "the index is neither the recorded nor the rebuilt original" in str(preview)
            assert fingerprints(protected) == frozen and fingerprints([admin / "index"]) == changed
            assert fingerprints([admin / "HEAD", admin / "logs/HEAD"]) == initial_head
            return
        rc, preview = run("--inspect-rewind", name)
        assert rc == 0
        final_index = fingerprints([admin / "index"])
        if case == "late-shard":
            [shard] = shards
            alternate = admin / "candidate-replaced-shard"
            alternate.write_bytes(shard.read_bytes())
            alternate.replace(shard)
            frozen_shards = fingerprints(shards)
        if case == "late-primary":
            primary = admin / "index"
            alternate = admin / "candidate-replaced-index"
            alternate.write_bytes(primary.read_bytes())
            alternate.replace(primary)
            final_index = fingerprints([primary])
        if case == "existing-lock":
            lock = admin / "index.lock"
            lock.write_bytes(b"user lock")
            frozen.update(fingerprints([lock]))
        rc, result = run("--rewind-partial", name, preview["index"])
        if case in ("late-shard", "late-primary", "existing-lock"):
            assert rc == 1, result
            assert fingerprints([admin / "HEAD", admin / "logs/HEAD"]) == initial_head
        else:
            assert rc == 0 and result["state"] == "rewound"
            assert (admin / "HEAD").read_text() == old + "\n"
            assert (admin / "logs/HEAD").read_text().splitlines()[-1].startswith(f"{new} {old} ")
            assert not git(child, "status", "--porcelain")
        assert shared_index() == ("" if stock else initial_shard)
        assert fingerprint_safe(protected, case, admin, fingerprints) == frozen
        assert fingerprints([admin / "index"]) == final_index
        assert shard_files() == shards and fingerprints(shards) == frozen_shards
        assert fingerprints(Path(path) for path in worktree) == worktree
        assert (git(root, "show-ref"), git(child, "show-ref")) == refs
        assert not (admin / "HEAD.lock").exists()
        assert (admin / "index.lock").exists() == (case == "existing-lock")

def fingerprint_safe(paths, case, admin, fingerprints):
    if case == "existing-lock":
        return fingerprints((*paths, admin / "index.lock"))
    return fingerprints(paths)

testcase("positive")
if not stock:
    for item in ("late-shard", "late-primary", "existing-lock", "full", "wrong-shard", "noncanonical", "recorded-split"):
        testcase(item)
print("R99_DIRECT_HELPER_COMPLETE", stock)
