#!/usr/bin/env python3
"""Exercise authorized SSH, native Git fetch and guarded worktree Pull in headless Godot."""
import argparse
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import pwd
import shutil
import socket
import subprocess
import tempfile
import time

from editor_vcs import EXPECTED_VERSION, ROOT, TRANSPORT_PROBE, git, prepare, run
from editor_vcs_advanced import commit, witness


WORKTREE_PULL = r'''@tool
extends EditorPlugin

func _enter_tree() -> void:
	_run.call_deferred()

func _run() -> void:
	await get_tree().process_frame
	await get_tree().process_frame
	var vcs := KotlinGitStatus.new()
	var pulled: bool
	if FileAccess.get_file_as_string("res://transport_action") == "dynamic":
		pulled = vcs.call(&"pull_worktree_branch", "transfer")
	else:
		pulled = vcs.pull_worktree_branch("transfer")
	vcs.free()
	print("VCS_WORKTREE_PULL result=", pulled)
	await get_tree().process_frame
	get_tree().quit()
'''


def free_port():
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        return listener.getsockname()[1]


@contextmanager
def serve(command, port, log):
    with log.open("w") as output:
        process = subprocess.Popen(command, stdout=output, stderr=subprocess.STDOUT)
        try:
            deadline = time.monotonic() + 8
            while True:
                if process.poll() is not None or time.monotonic() >= deadline:
                    raise RuntimeError(f"Loopback service did not start: {log.read_text()}")
                try:
                    with socket.create_connection(("127.0.0.1", port), timeout=0.2):
                        break
                except OSError:
                    time.sleep(0.05)
            yield
        finally:
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()


@contextmanager
def ssh_remote(scratch, bare):
    root = scratch / "ssh-keys"
    root.mkdir(mode=0o700)
    host, identity = root / "host", root / "client"
    for key in (host, identity):
        subprocess.run(["/usr/bin/ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", key], check=True)
    authorized = root / "authorized"
    authorized.write_text("restrict " + identity.with_suffix(".pub").read_text())
    authorized.chmod(0o600)
    port = free_port()
    username = pwd.getpwuid(os.getuid()).pw_name
    known = root / "known_hosts"
    wrong = root / "wrong_known_hosts"
    for key, file in ((host, known), (identity, wrong)):
        key_data = " ".join(key.with_suffix(".pub").read_text().split()[:2])
        file.write_text(f"[127.0.0.1]:{port} {key_data}\n")
    guard = root / "git-only"
    guard.write_text(
        '#!/bin/sh\n'
        'case "$SSH_ORIGINAL_COMMAND" in\n'
        f'  "git-upload-pack \'{bare}\'") exec /usr/bin/git upload-pack "{bare}" ;;\n'
        f'  "git-receive-pack \'{bare}\'") exec /usr/bin/git receive-pack "{bare}" ;;\n'
        '  *) exit 1 ;;\n'
        'esac\n'
    )
    guard.chmod(0o700)
    config = root / "sshd_config"
    config.write_text(
        f"Port {port}\nListenAddress 127.0.0.1\nHostKey {host}\nPidFile {root / 'pid'}\n"
        f"AuthorizedKeysFile {authorized}\nAllowUsers {username}\nForceCommand {guard}\n"
        "StrictModes no\nUsePAM no\nPasswordAuthentication no\nKbdInteractiveAuthentication no\n"
        "PermitTTY no\nDisableForwarding yes\n"
    )
    with serve(["/usr/sbin/sshd", "-D", "-e", "-f", config], port, root / "sshd.log"):
        url = f"ssh://{username}@127.0.0.1:{port}{bare}"
        yield url, known, wrong, identity, host


def initialize(scratch, extension, name):
    project = scratch / name
    prepare(project, extension, True)
    git(project, "reset", "--hard", "-q")
    return project


def transport_action(engine, project, action, expected, options):
    (project / "addons/probe/probe.gd").write_text(TRANSPORT_PROBE)
    (project / "transport_action").write_text(action)
    result = run(engine, project, "--editor", write=True, launch_options=options)
    return witness(result, f"VCS_TRANSPORT action={action} invoked=true", expected)


def check_ssh_and_pull(engine, scratch, extension):
    project = initialize(scratch, extension, "ssh-client")
    bare = scratch / "ssh.git"
    branch = "refs/heads/parity-main"
    tracking = "refs/remotes/transfer/parity-main"
    git(scratch, "init", "--bare", "-q", str(bare))
    original = git(project, "rev-parse", branch).strip()
    ssh = {}
    pull = {}
    with ssh_remote(scratch, bare) as (url, known, wrong, identity, wrong_identity):
        git(project, "config", "remote.transfer.url", url)
        url_key = "GODOT_KOTLIN_VCS_SSH_REMOTE_URL"
        known_key = "GODOT_KOTLIN_VCS_SSH_KNOWN_HOSTS"
        identity_key = "GODOT_KOTLIN_VCS_SSH_IDENTITY"
        valid = {url_key: url, known_key: str(known), identity_key: str(identity)}
        for name, options in (
            ("unauthorized-url", {**valid, url_key: url + "-wrong"}),
            ("unknown-host-key", {**valid, known_key: str(wrong)}),
            ("wrong-identity", {**valid, identity_key: str(wrong_identity)}),
        ):
            ssh[name] = transport_action(engine, project, "Push", "refused push:", options)
            assert git(bare, "for-each-ref", "--format=%(refname)") == ""
        ssh["push"] = transport_action(engine, project, "Push", "pushed authorized SSH branch", valid)
        assert git(bare, "rev-parse", branch).strip() == original
        ssh["fetch"] = transport_action(engine, project, "Fetch", "fetched authorized SSH branch", valid)
        assert git(project, "rev-parse", tracking).strip() == original

        peer = scratch / "ssh-peer"
        git(scratch, "clone", "-q", "--branch", "parity-main", str(bare), str(peer))
        (peer / "shared.txt").write_text("incoming tree")
        (peer / "collision.txt").write_text("incoming new file")
        git(peer, "add", "shared.txt", "collision.txt")
        incoming = commit(peer, "-m", "Different tree")
        git(peer, "push", "-q", "origin", "parity-main")
        worktree = {**valid, "GODOT_KOTLIN_VCS_SWITCH_WORKTREE_ROOT": str(project.resolve())}
        shared = project / "shared.txt"
        collision = project / "collision.txt"
        index = (project / ".git/index").read_bytes()

        def action(case, allowed=False, *, options=worktree, dynamic=False, expected_head=original):
            (project / "addons/probe/probe.gd").write_text(WORKTREE_PULL)
            (project / "transport_action").write_text("dynamic" if dynamic else "typed")
            result = run(engine, project, "--editor", write=True, launch_options=options)
            expected = "pulled authorized different-tree fast-forward" if allowed else "refused worktree pull:"
            pull[case] = witness(result, f"VCS_WORKTREE_PULL result={str(allowed).lower()}", expected, allocations=2)
            assert git(project, "rev-parse", branch).strip() == expected_head
            if not allowed and expected_head == original:
                assert (project / ".git/index").read_bytes() == index

        action("missing-worktree-grant", options=valid)
        assert git(project, "rev-parse", tracking).strip() == original
        shared.write_text("local edit")
        action("dirty-worktree")
        assert shared.read_text() == "local edit"
        shared.write_text("baseline")
        collision.write_text("untracked content")
        action("untracked-collision")
        assert collision.read_text() == "untracked content"
        with (project / ".git/info/exclude").open("a") as exclude:
            exclude.write("\ncollision.txt\n")
        action("ignored-collision")
        assert collision.read_text() == "untracked content"
        collision.unlink()
        lock = project / ".git/index.lock"
        lock.write_text("other process")
        action("index-lock")
        assert lock.read_text() == "other process"
        lock.unlink()
        action("different-tree", allowed=True, expected_head=incoming)
        assert shared.read_text() == "incoming tree" and collision.read_text() == "incoming new file"
        assert git(project, "diff", "--exit-code", "HEAD", "--") == ""

        (peer / "shared.txt").write_text("second incoming tree")
        second = commit(peer, "-am", "Second tree")
        git(peer, "push", "-q", "origin", "parity-main")
        action("dynamic-different-tree", allowed=True, dynamic=True, expected_head=second)
        assert shared.read_text() == "second incoming tree"

        (project / "shared.txt").write_text("local divergent tree")
        local = commit(project, "-am", "Local divergence")
        (peer / "shared.txt").write_text("remote divergent tree")
        remote = commit(peer, "-am", "Remote divergence")
        git(peer, "push", "-q", "origin", "parity-main")
        action("diverged", expected_head=local)
        assert shared.read_text() == "local divergent tree"
        assert git(project, "rev-parse", tracking).strip() == remote
    return ssh, pull


def check_divergent_merge(engine, scratch, extension):
    project = initialize(scratch, extension, "merge-client")
    bare = scratch / "merge.git"
    peer = scratch / "merge-peer"
    branch = "refs/heads/parity-main"
    tracking = "refs/remotes/transfer/parity-main"
    git(scratch, "init", "--bare", "-q", str(bare))
    git(project, "push", "-q", str(bare), f"{branch}:{branch}")
    git(scratch, "clone", "-q", "--branch", "parity-main", str(bare), str(peer))
    git(project, "config", "remote.transfer.url", bare.as_uri())
    git(project, "config", "user.name", "Parity Probe")
    git(project, "config", "user.email", "parity@example.invalid")
    plugin = (WORKTREE_PULL.replace("pull_worktree_branch", "merge_worktree_branch")
              .replace("VCS_WORKTREE_PULL", "VCS_WORKTREE_MERGE"))
    (project / "addons/probe/probe.gd").write_text(plugin)
    options = {
        "GODOT_KOTLIN_VCS_SWITCH_WORKTREE_ROOT": str(project),
        "GODOT_KOTLIN_VCS_MERGE_WORKTREE_ROOT": str(project),
    }
    original = git(project, "rev-parse", "HEAD").strip()
    results = {}

    def action(case, *, allowed=False, grants=options, write=True, dynamic=False):
        head = git(project, "rev-parse", "HEAD").strip()
        index = (project / ".git/index").read_bytes()
        tracked = git(project, "status", "--porcelain=v1", "--untracked-files=no")
        (project / "transport_action").write_text("dynamic" if dynamic else "typed")
        result = run(engine, project, "--editor", write=write, remote_root=bare, launch_options=grants)
        expected = "merged authorized divergent branch" if allowed else "refused worktree merge:"
        results[case] = witness(result, f"VCS_WORKTREE_MERGE result={str(allowed).lower()}",
                                expected, allocations=2)
        assert not (project / ".git/MERGE_HEAD").exists()
        assert git(project, "ls-files", "--unmerged") == ""
        if not allowed:
            assert git(project, "rev-parse", "HEAD").strip() == head
            assert (project / ".git/index").read_bytes() == index
            assert git(project, "status", "--porcelain=v1", "--untracked-files=no") == tracked

    (peer / "remote.txt").write_text("remote branch")
    git(peer, "add", "remote.txt")
    remote = commit(peer, "-m", "Remote independent file")
    git(peer, "push", "-q", "origin", "parity-main")
    action("fast-forward-refused")
    assert git(project, "rev-parse", tracking).strip() == remote
    local_file = project / "local.txt"
    local_file.write_text("local branch")
    git(project, "add", "local.txt")
    local = commit(project, "-m", "Local independent file")

    action("missing-write-grant", write=False)
    action("missing-merge-grant", grants={"GODOT_KOTLIN_VCS_SWITCH_WORKTREE_ROOT": str(project)})
    action("missing-switch-grant", grants={"GODOT_KOTLIN_VCS_MERGE_WORKTREE_ROOT": str(project)})
    local_file.write_text("unsaved worktree edit")
    action("dirty-tracked-file")
    assert local_file.read_text() == "unsaved worktree edit"
    local_file.write_text("local branch")

    git(project, "config", "merge.example.driver", "/usr/bin/false")
    action("external-merge-driver")
    git(project, "config", "--remove-section", "merge.example")
    lock = project / ".git/index.lock"
    lock.write_text("other process")
    action("index-lock")
    assert lock.read_text() == "other process"
    lock.unlink()
    remote_file = project / "remote.txt"
    remote_file.write_text("local untracked content")
    with (project / ".git/info/exclude").open("a") as exclude:
        exclude.write("\nremote.txt\n")
    action("ignored-collision")
    assert remote_file.read_text() == "local untracked content"
    remote_file.unlink()

    git(project, "sparse-checkout", "set", "--no-cone", "/*", "!/remote.txt")
    assert all(line.startswith("H ") for line in git(project, "ls-files", "-v").splitlines())
    action("active-sparse-checkout")
    git(project, "sparse-checkout", "disable")

    git(project, "config", "--unset", "user.email")
    action("missing-commit-identity")
    git(project, "config", "user.email", "parity@example.invalid")

    action("nonconflicting-two-parent-merge", allowed=True)
    merged = git(project, "rev-parse", "HEAD").strip()
    assert git(project, "rev-list", "--parents", "-n", "1", "HEAD").split() == [merged, local, remote]
    assert local_file.read_text() == "local branch" and remote_file.read_text() == "remote branch"
    assert git(project, "status", "--porcelain=v1", "--untracked-files=no") == ""
    assert git(project, "rev-parse", tracking).strip() == remote
    action("already-merged", dynamic=True)

    shared = project / "shared.txt"
    shared.write_text("local divergent edit")
    commit(project, "-am", "Local conflicting edit")
    (peer / "shared.txt").write_text("remote divergent edit")
    conflict = commit(peer, "-am", "Remote conflicting edit")
    git(peer, "push", "-q", "origin", "parity-main")
    action("text-conflict", dynamic=True)
    assert shared.read_text() == "local divergent edit"
    assert git(project, "rev-parse", tracking).strip() == conflict
    assert git(project, "merge-base", "HEAD", tracking).strip() == remote

    # Resolve the disposable peer's change independently, then exercise the Variant call on a clean merge.
    (peer / "shared.txt").write_text("baseline")
    commit(peer, "-am", "Remove conflicting peer edit")
    (peer / "peer-only.txt").write_text("next remote file")
    git(peer, "add", "peer-only.txt")
    second_remote = commit(peer, "-m", "Remote second independent file")
    git(peer, "push", "-q", "origin", "parity-main")
    second_local = git(project, "rev-parse", "HEAD").strip()
    action("dynamic-nonconflicting-merge", allowed=True, dynamic=True)
    assert git(project, "rev-parse", "HEAD^1", "HEAD^2").split() == [second_local, second_remote]
    assert shared.read_text() == "local divergent edit"
    assert (project / "peer-only.txt").read_text() == "next remote file"
    assert git(project, "merge-base", second_local, second_remote).strip() == remote
    assert git(project, "merge-base", local, remote).strip() == original

    local_file.write_text("local regular change")
    commit(project, "-am", "New local edit")
    (peer / "nonregular").symlink_to("shared.txt")
    git(peer, "add", "nonregular")
    commit(peer, "-m", "Remote symlink")
    git(peer, "push", "-q", "origin", "parity-main")
    action("incoming-nonregular-path")
    assert not (project / "nonregular").exists()

    git(peer, "rm", "--", "nonregular")
    git(peer, "update-index", "--add", "--cacheinfo", f"160000,{original},module")
    commit(peer, "-m", "Replace remote symlink with gitlink")
    git(peer, "push", "-q", "origin", "parity-main")
    git(project, "config", "diff.ignoreSubmodules", "all")
    action("hidden-gitlink-refused")
    assert not (project / "module").exists()
    return results


def check_git_daemon(engine, scratch, extension):
    project = initialize(scratch, extension, "git-daemon-client")
    bare = scratch / "daemon.git"
    git(scratch, "init", "--bare", "-q", str(bare))
    branch = "refs/heads/parity-main"
    git(project, "push", "-q", str(bare), f"{branch}:{branch}")
    original = git(project, "rev-parse", branch).strip()
    port = free_port()
    url = f"git://127.0.0.1:{port}/daemon.git"
    git(project, "config", "remote.transfer.url", url)
    valid = {"GODOT_KOTLIN_VCS_GIT_REMOTE_URL": url}
    result = {}
    # Push must refuse even when this disposable daemon permits receive-pack.
    cmd = ["/usr/bin/git", "daemon", "--reuseaddr", "--listen=127.0.0.1", f"--port={port}",
           f"--base-path={scratch}", "--export-all", "--enable=receive-pack", "--strict-paths", str(bare)]
    with serve(cmd, port, scratch / "git-daemon.log"):
        result["missing-grant"] = transport_action(engine, project, "Fetch", "refused fetch:", {})
        git(project, "config", "core.gitProxy", "/usr/bin/false")
        result["project-proxy-refused"] = transport_action(engine, project, "Fetch", "refused fetch:", valid)
        git(project, "config", "--unset", "core.gitProxy")
        result["fetch"] = transport_action(engine, project, "Fetch", "fetched authorized Git daemon branch", valid)
        assert git(project, "rev-parse", "refs/remotes/transfer/parity-main").strip() == original
        (project / "shared.txt").write_text("must not upload")
        commit(project, "-am", "Do not push to daemon")
        result["push-refused"] = transport_action(engine, project, "Push", "refused push:", valid)
        assert git(bare, "rev-parse", branch).strip() == original
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence", type=Path, required=True)
    args = parser.parse_args()
    extension = ROOT / "test-project/addons/godot-kotlin"
    with tempfile.TemporaryDirectory(prefix="godot-vcs-protocols-") as directory:
        scratch = Path(directory).resolve()
        (scratch / "home").mkdir()
        app = scratch / "Godot.app"
        shutil.copytree(ROOT / "tools/Godot.app", app, symlinks=True)
        (scratch / "_sc_").touch()
        engine = app / "Contents/MacOS/Godot"
        ssh, pull = check_ssh_and_pull(engine, scratch, extension)
        daemon = check_git_daemon(engine, scratch, extension)
        merge = check_divergent_merge(engine, scratch, extension)
        data = {
            "engine": EXPECTED_VERSION,
            "library_sha256": hashlib.sha256((extension / "bin/debug/libgodot_kotlin_binding.dylib").read_bytes()).hexdigest(),
            "ssh": ssh,
            "worktree_pull": pull,
            "git_daemon": daemon,
            "divergent_merge": merge,
        }
    args.evidence.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")
    print(f"VCS_PROTOCOLS_RESULT ssh={len(ssh)} worktree_pull={len(pull)} git_daemon={len(daemon)} divergent_merge={len(merge)} failures=0")


if __name__ == "__main__":
    main()
