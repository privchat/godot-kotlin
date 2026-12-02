#!/usr/bin/env python3
"""Exercise authorized SSH, native Git fetch and guarded worktree Pull in headless Godot."""
import argparse
from contextlib import ExitStack, contextmanager
import hashlib
import ipaddress
import json
import os
from pathlib import Path
import pwd
import re
import shutil
import socket
import subprocess
import tempfile
import threading
import time

from editor_vcs import EXPECTED_VERSION, ROOT, TRANSPORT_PROBE, git, prepare, run
from editor_vcs_advanced import check_linked_receive, commit, witness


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


def free_port(host="127.0.0.1"):
    family = socket.AF_INET6 if ":" in host else socket.AF_INET
    address, _, zone = host.partition("%")
    endpoint = (address, 0, 0, socket.if_nametoindex(zone)) if zone else (host, 0)
    with socket.socket(family) as listener:
        listener.bind(endpoint)
        return listener.getsockname()[1]


@contextmanager
def serve(command, port, log, host="127.0.0.1"):
    with log.open("w") as output:
        process = subprocess.Popen(command, stdout=output, stderr=subprocess.STDOUT)
        try:
            deadline = time.monotonic() + 8
            while True:
                if process.poll() is not None or time.monotonic() >= deadline:
                    raise RuntimeError(f"Loopback service did not start: {log.read_text()}")
                try:
                    with socket.create_connection((host, port), timeout=0.2):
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
def ssh_remote(scratch, bare, address, *, upload_log=None):
    root = scratch / "ssh-keys"
    root.mkdir(mode=0o700)
    host, identity = root / "host", root / "client"
    for key in (host, identity):
        subprocess.run(["/usr/bin/ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", key], check=True)
    authorized = root / "authorized"
    authorized.write_text("restrict " + identity.with_suffix(".pub").read_text())
    authorized.chmod(0o600)
    port = free_port(address)
    username = pwd.getpwuid(os.getuid()).pw_name
    known = root / "known_hosts"
    wrong = root / "wrong_known_hosts"
    for key, file in ((host, known), (identity, wrong)):
        key_data = " ".join(key.with_suffix(".pub").read_text().split()[:2])
        file.write_text(f"[{address}]:{port} {key_data}\n")
    guard = root / "git-only"
    if upload_log is None:
        upload = ""
        receive = f'exec /usr/bin/git receive-pack "{bare}"'
        other = "exit 1"
    else:
        upload = f'printf "upload-pack\\n" >> "{upload_log}"; '
        receive = f'printf "receive-pack\\n" >> "{upload_log}"; exit 1'
        other = f'printf "unexpected-command\\n" >> "{upload_log}"; exit 1'
    guard.write_text(
        '#!/bin/sh\n'
        'case "$SSH_ORIGINAL_COMMAND" in\n'
        f'  "git-upload-pack \'{bare}\'") {upload}exec /usr/bin/git upload-pack "{bare}" ;;\n'
        f'  "git-receive-pack \'{bare}\'") {receive} ;;\n'
        f'  *) {other} ;;\n'
        'esac\n'
    )
    guard.chmod(0o700)
    config = root / "sshd_config"
    config.write_text(
        f"Port {port}\nListenAddress {address}\nHostKey {host}\nPidFile {root / 'pid'}\n"
        f"AuthorizedKeysFile {authorized}\nAllowUsers {username}\nForceCommand {guard}\n"
        "StrictModes no\nUsePAM no\nPasswordAuthentication no\nKbdInteractiveAuthentication no\n"
        "PermitTTY no\nDisableForwarding yes\n"
    )
    with serve(["/usr/sbin/sshd", "-D", "-e", "-f", config], port, root / "sshd.log", address):
        authority = f"[{address.replace('%', '%25')}]" if ":" in address else address
        url = f"ssh://{username}@{authority}:{port}{bare}"
        yield url, known, wrong, identity, host


@contextmanager
def linked_ssh_source(home, bare, case, address):
    contacts = home / "linked-ssh-commands"
    with ssh_remote(home, bare, address, upload_log=contacts) as (url, known, wrong, identity, wrong_identity):
        known_key = "GODOT_KOTLIN_VCS_SSH_KNOWN_HOSTS"
        identity_key = "GODOT_KOTLIN_VCS_SSH_IDENTITY"
        options = {"GODOT_KOTLIN_VCS_SSH_REMOTE_URL": url, known_key: str(known), identity_key: str(identity)}
        if case == "fetch-unknown-host-key":
            options[known_key] = str(wrong)
        if case == "fetch-wrong-identity":
            options[identity_key] = str(wrong_identity)
        if case == "fetch-no-identity-grant":
            del options[identity_key]
        yield url, options, contacts, ""


def check_linked_ssh_receive(engine, scratch, extension):
    ipv4, ipv6 = scratch / "linked-ssh-ipv4", scratch / "linked-ssh-ipv6"
    ipv4.mkdir()
    ipv6.mkdir()

    def source_ipv4(home, bare, case):
        return linked_ssh_source(home, bare, case, "127.0.0.1")

    def source_ipv6(home, bare, case):
        return linked_ssh_source(home, bare, case, "::1")

    selected = {"fetch-first", "pull-first", "fetch-unknown-host-key", "fetch-wrong-identity"}
    return {"ipv4": check_linked_receive(engine, ipv4, extension, ssh_source=source_ipv4),
            "ipv6": check_linked_receive(engine, ipv6, extension, ssh_source=source_ipv6, cases=selected)}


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


def check_ssh_and_pull(engine, scratch, extension, *, address="127.0.0.1"):
    scratch.mkdir(exist_ok=True)
    (scratch / "home").mkdir(exist_ok=True)
    project = initialize(scratch, extension, "ssh-client")
    bare = scratch / "ssh.git"
    branch = "refs/heads/parity-main"
    tracking = "refs/remotes/transfer/parity-main"
    git(scratch, "init", "--bare", "-q", str(bare))
    original = git(project, "rev-parse", branch).strip()
    ssh = {}
    pull = {}
    with ssh_remote(scratch, bare, address) as (url, known, wrong, identity, wrong_identity):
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
        if ":" in address:
            alternate_address = url.replace("fe80::1", "fe80:0:0:0:0:0:0:1") if "%" in address else url.replace("[::1]", "[0:0:0:0:0:0:0:1]")
            alternate = {**valid, url_key: alternate_address}
            ssh["alternate-address-refused"] = transport_action(engine, project, "Push", "refused push:", alternate)
            assert git(bare, "for-each-ref").strip() == ""
        if "%" in address:
            for case, invalid in (("raw-zone-refused", url.replace("%25", "%")),
                                  ("unknown-interface-refused", url.replace("lo0", "gknotaniface"))):
                git(project, "config", "remote.transfer.url", invalid)
                ssh[case] = transport_action(engine, project, "Push", "refused push:", {**valid, url_key: invalid})
                assert git(bare, "for-each-ref").strip() == ""
            git(project, "config", "remote.transfer.url", url)
        ssh["push"] = transport_action(engine, project, "Push", "pushed authorized SSH branch", valid)
        assert git(bare, "rev-parse", branch).strip() == original
        ssh["fetch"] = transport_action(engine, project, "Fetch", "fetched authorized SSH branch", valid)
        assert git(project, "rev-parse", tracking).strip() == original

        peer = scratch / "ssh-peer"
        git(scratch, "clone", "-q", "--branch", "parity-main", str(bare), str(peer))
        if ":" in address:
            incoming = commit(peer, "--allow-empty", "-m", "IPv6 SSH same-tree fast-forward")
            git(peer, "push", "-q", "origin", "parity-main")
            ssh["pull"] = transport_action(engine, project, "Pull", "pulled authorized same-tree fast-forward", valid)
            assert git(project, "rev-parse", branch).strip() == incoming
            assert git(project, "rev-parse", tracking).strip() == incoming
            assert git(project, "status", "--porcelain", "--untracked-files=no").strip() == ""
            return ssh, pull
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


RESOLUTION_PROBE = r'''@tool
extends EditorPlugin

func _enter_tree() -> void:
	_run.call_deferred()

func _run() -> void:
	await get_tree().process_frame
	await get_tree().process_frame
	var adapter := KotlinGitStatus.new()
	var request: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://resolution.json"))
	var response: Dictionary
	if FileAccess.file_exists("res://dynamic_resolution"):
		response = adapter.call(&"resolve_worktree_merge", "transfer", request)
	else:
		response = adapter.resolve_worktree_merge("transfer", request)
	adapter.free()
	print("VCS_RESOLUTION ", JSON.stringify(response))
	await get_tree().process_frame
	get_tree().quit()
'''


def escape_resolution_log_controls(match):
    token = match[0]
    if token == r"\v":
        return r"\u000B"
    if len(token) == 1:
        return f"\\u{ord(token):04X}"
    return token


def check_conflict_resolution(engine, scratch, extension, *, refused_control=None):
    prefix = f"resolution-control-{ord(refused_control)}" if refused_control else "resolution"
    project = initialize(scratch, extension, f"{prefix}-client")
    bare, peer = scratch / f"{prefix}.git", scratch / f"{prefix}-peer"
    controls = "".join(chr(code) for code in range(1, 0xA0)
                       if (code < 0x20 or code >= 0x7F) and code not in (9, 10, 13))
    names = ("ours\tchoice.txt", f"theirs\t{controls}.txt", '含引号 "manual".txt', "deleted.txt")
    if refused_control:
        ignored = project / "nonresources"
        ignored.mkdir()
        (ignored / ".gdignore").touch()
        git(project, "add", "--", "nonresources/.gdignore")
        names = (f"nonresources/line{refused_control}break.txt", "theirs\tchoice.txt", *names[2:])
    for name in names:
        (project / name).write_text("base\n")
    git(project, "add", "--", *names)
    commit(project, "-m", "Resolution fixture")
    git(scratch, "init", "--bare", "-q", str(bare))
    git(project, "push", "-q", str(bare), "parity-main")
    git(scratch, "clone", "-q", "--branch", "parity-main", str(bare), str(peer))
    git(project, "config", "remote.transfer.url", bare.as_uri())
    git(project, "config", "user.name", "Parity Probe")
    git(project, "config", "user.email", "parity@example.invalid")
    (project / "addons/probe/probe.gd").write_text(RESOLUTION_PROBE)
    options = {
        "GODOT_KOTLIN_VCS_SWITCH_WORKTREE_ROOT": str(project),
        "GODOT_KOTLIN_VCS_MERGE_WORKTREE_ROOT": str(project),
    }
    results = {}
    tracking = "refs/remotes/transfer/parity-main"

    for name in names:
        (project / name).write_text(f"local {name}\n")
    (project / "local-only.txt").write_text("local tree\n")
    git(project, "add", "--", *names, "local-only.txt")
    local = commit(project, "-m", "Local changes")
    for name in names[:-1]:
        (peer / name).write_text(f"remote {name}\n")
    git(peer, "rm", "--", names[-1])
    (peer / "peer-only.txt").write_text("remote tree\n")
    git(peer, "add", "--", *names[:-1], "peer-only.txt")
    incoming = commit(peer, "-m", "Incoming changes")
    git(peer, "push", "-q", "origin", "parity-main")

    def action(case, request, *, ok=False, applied=False, dynamic=False, write=True):
        flag = project / "dynamic_resolution"
        if dynamic:
            flag.touch()
        else:
            flag.unlink(missing_ok=True)
        (project / "resolution.json").write_text(json.dumps(request, ensure_ascii=False))
        index = (project / ".git/index").read_bytes()
        tracked = git(project, "status", "--porcelain=v1", "--untracked-files=no")
        def files():
            return {name: (project / name).read_bytes() if (project / name).is_file() else None for name in names}
        file_bytes = files()
        result = run(engine, project, "--editor", write=write, remote_root=bare, launch_options=options)
        marker = next(line for line in result["output"].split("\n") if line.startswith("VCS_RESOLUTION "))
        # Godot's JSON stringify emits raw C0 bytes and the C-style vertical tab escape.
        # Preserve the exact response values while producing portable JSON witnesses.
        encoded = re.sub(r"\\.|[\x00-\x1f\x7f-\x9f]", escape_resolution_log_controls, marker)
        response = json.loads(encoded.removeprefix("VCS_RESOLUTION "))
        assert response["ok"] == ok and response.get("applied", False) == applied, response
        normalized = {**result, "output": result["output"].replace(marker, encoded, 1)}
        results[case] = witness(normalized, "VCS_RESOLUTION ", encoded, allocations=2)
        assert not (project / ".git/MERGE_HEAD").exists()
        assert not list((project / ".git").glob("kotlin-merge-*"))
        assert git(project, "ls-files", "--unmerged") == ""
        if not applied:
            assert git(project, "rev-parse", "HEAD").strip() == local
            assert (project / ".git/index").read_bytes() == index
            assert git(project, "status", "--porcelain=v1", "--untracked-files=no") == tracked
            assert files() == file_bytes
        return response

    if refused_control:
        label = "carriage-return" if refused_control == "\r" else "line-feed"
        action(f"{label}-path-refused", {})
        return results
    action("preview-without-write-grant", {}, write=False)
    preview = action("typed-preview", {}, ok=True)
    assert preview["local"] == local and preview["incoming"] == incoming
    assert git(project, "rev-parse", tracking).strip() == incoming
    conflicts = {row["path"]: row for row in preview["conflicts"]}
    assert set(conflicts) == set(names)
    for name, row in conflicts.items():
        assert row["ours"] == git(project, "rev-parse", f"{local}:{name}").strip()
        assert row["theirs"] == (git(project, "rev-parse", f"{incoming}:{name}").strip() if name != names[-1] else "")
        assert row["can_edit"] == (name != names[-1])

    text = "resolved λ\nlast line without newline"
    choices = dict(zip(names, ("ours", "theirs", {"text": text}, "theirs")))
    request = {"local": local, "incoming": incoming, "choices": choices}
    action("stale-local", {**request, "local": incoming})
    action("partial-selection", {**request, "choices": {names[0]: "ours"}})
    action("unexpected-path", {**request, "choices": {**choices, "unrelated.txt": "ours"}})
    action("invalid-choice-type", {**request, "choices": {**choices, names[0]: 17}})
    action("text-over-budget", {**request, "choices": {**choices, names[2]: {"text": "a" * 256_001}}})
    action("text-for-deletion", {**request, "choices": {**choices, names[3]: {"text": "invalid mode"}}})

    (peer / "peer-new.txt").write_text("new remote commit\n")
    git(peer, "add", "peer-new.txt")
    newer = commit(peer, "-m", "Advance after the user preview")
    git(peer, "push", "-q", "origin", "parity-main")
    action("stale-incoming", request)
    assert git(project, "rev-parse", tracking).strip() == newer
    preview = action("dynamic-preview", {}, ok=True, dynamic=True)
    assert preview["incoming"] == newer
    request["incoming"] = newer

    ignored = project / "peer-new.txt"
    ignored.write_text("local ignored data\n")
    with (project / ".git/info/exclude").open("a") as excludes:
        excludes.write("\npeer-new.txt\n")
    action("ignored-collision", request)
    assert ignored.read_text() == "local ignored data\n"
    ignored.unlink()
    action("dynamic-resolution", request, ok=True, applied=True, dynamic=True)
    assert git(project, "rev-parse", "HEAD^1", "HEAD^2").split() == [local, newer]
    assert (project / names[0]).read_text() == f"local {names[0]}\n"
    assert (project / names[1]).read_text() == f"remote {names[1]}\n"
    assert (project / names[2]).read_bytes() == text.encode()
    assert not (project / names[3]).exists()
    assert (project / "local-only.txt").read_text() == "local tree\n"
    assert (project / "peer-only.txt").read_text() == "remote tree\n"
    assert (project / "peer-new.txt").read_text() == "new remote commit\n"
    assert git(project, "status", "--porcelain=v1", "--untracked-files=no") == ""
    # Exercise a structural rename conflict alongside an ordinary staged content conflict.
    added = "new\x1b\u0085line.txt"
    original_path, moved_path = f"original/{added}", f"moved/{added}"
    original_dir = project / "original"
    original_dir.mkdir()
    (original_dir / "a").write_text("a")
    (original_dir / "b").write_text("b")
    git(project, "add", "original")
    commit(project, "-m", "Directory rename baseline")
    git(project, "push", "-q", str(bare), "parity-main")
    git(peer, "pull", "-q", "--ff-only", "origin", "parity-main")
    git(peer, "mv", "original", "moved")
    (peer / names[0]).write_text("peer text conflict")
    structural_peer = commit(peer, "-am", "Peer directory rename and text conflict")
    git(peer, "push", "-q", "origin", "parity-main")
    (original_dir / added).write_text("new file within renamed directory")
    (project / names[0]).write_text("local text conflict")
    git(project, "add", original_path)
    local = commit(project, "-am", "Local file addition and text conflict")
    structural = action("mixed-structural-preview", {}, ok=True)
    paths = {row["path"]: row for row in structural["conflicts"]}
    assert paths[original_path]["structure"] == "Directory rename"
    assert paths[original_path]["ours_paths"] == [original_path]
    assert paths[original_path]["theirs_paths"] == [moved_path]
    assert git(project, "rev-parse", tracking).strip() == structural_peer
    assert (original_dir / added).read_text() == "new file within renamed directory"
    assert not (project / "moved").exists()
    resolution = {"local": local, "incoming": structural_peer,
                  "choices": {original_path: "theirs", names[0]: "ours"}}
    action("mixed-structural-resolution", resolution, ok=True, applied=True)
    assert git(project, "rev-parse", "HEAD^1", "HEAD^2").split() == [local, structural_peer]
    assert not original_dir.exists()
    assert (project / moved_path).read_text() == "new file within renamed directory"
    assert (project / "moved/a").read_text() == "a"
    assert (project / names[0]).read_text() == "local text conflict"
    return results



def check_merge_line_endings(engine, scratch, extension):
    project = initialize(scratch, extension, "line-endings-client")
    bare, peer = scratch / "line-endings.git", scratch / "line-endings-peer"
    conventions = {
        "lf.txt": (b"\n", b"common\n"),
        "crlf.txt": (b"\r\n", b"common\r\n"),
        "mixed.txt": (b"\r\n", b"common\n"),
        "bare-cr.txt": (b"\r", b"common\r"),
        "eof-cr.txt": (b"\r", b""),
        "different-styles.txt": (b"", b""),
    }

    def payload(name, version):
        if name == "different-styles.txt":
            return version.encode() + (b"\r\n" if version == "incoming" else b"\n")
        delimiter, tail = conventions[name]
        return version.encode() + delimiter + tail

    for name in conventions:
        (project / name).write_bytes(payload(name, "base"))
    (project / ".gitattributes").write_text("*.txt -text\n")
    git(project, "add", "--", *conventions, ".gitattributes")
    commit(project, "-m", "Conflicting line endings baseline")
    git(scratch, "init", "--bare", "-q", str(bare))
    git(project, "push", "-q", str(bare), "parity-main")
    git(scratch, "clone", "-q", "--branch", "parity-main", str(bare), str(peer))
    git(project, "config", "remote.transfer.url", bare.as_uri())
    git(project, "config", "user.name", "Parity Probe")
    git(project, "config", "user.email", "parity@example.invalid")
    (project / "addons/probe/probe.gd").write_text(RESOLUTION_PROBE)
    tip = {}
    for branch, checkout in (("local", project), ("incoming", peer)):
        for name in conventions:
            (checkout / name).write_bytes(payload(name, branch))
        tip[branch] = commit(checkout, "-am", f"Conflicting {branch} bytes")
    git(peer, "push", "-q", "origin", "parity-main")
    options = {
        "GODOT_KOTLIN_VCS_SWITCH_WORKTREE_ROOT": str(project),
        "GODOT_KOTLIN_VCS_MERGE_WORKTREE_ROOT": str(project),
    }
    results = {}

    def action(case, request, ok=False, applied=False):
        index = (project / ".git/index").read_bytes()
        before = {name: (project / name).read_bytes() for name in conventions}
        (project / "resolution.json").write_text(json.dumps(request))
        result = run(engine, project, "--editor", write=True, remote_root=bare, launch_options=options)
        raw = next(line for line in result["output"].split("\n") if line.startswith("VCS_RESOLUTION "))
        marker = re.sub(r"\\.|[\x00-\x1f\x7f-\x9f]", escape_resolution_log_controls, raw)
        response = json.loads(marker.removeprefix("VCS_RESOLUTION "))
        assert response["ok"] == ok and response.get("applied", False) == applied, (case, response)
        output = result["output"].replace(raw, marker, 1)
        results[case] = witness({**result, "output": output}, "VCS_RESOLUTION ", marker, allocations=2)
        assert git(project, "ls-files", "--unmerged") == ""
        assert not list((project / ".git").glob("kotlin-merge-*"))
        assert not (project / ".git/MERGE_HEAD").exists()
        if not applied:
            assert git(project, "rev-parse", "HEAD").strip() == tip["local"]
            assert (project / ".git/index").read_bytes() == index
            assert {name: (project / name).read_bytes() for name in conventions} == before
        return response

    choices = {name: "theirs" for name in conventions}
    request = {**tip, "choices": choices}
    # The red baseline actually applied the first rewritten payload through this public entry.
    for name in ("mixed.txt", "bare-cr.txt", "eof-cr.txt", "different-styles.txt"):
        action(f"refuse-rewrite-{name}", {**request, "choices": {**choices, name: {"text": "rewritten\n"}}})
    action("refuse-lf-for-crlf", {**request, "choices": {**choices, "crlf.txt": {"text": "rewritten\n"}}})
    action("refuse-crlf-for-lf", {**request, "choices": {**choices, "lf.txt": {"text": "rewritten\r\n"}}})
    action("refuse-exact-for-lf", {**request, "choices": {**choices, "lf.txt": {"exact_text": "rewritten\r"}}})
    action("refuse-ambiguous-edit-shape", {**request, "choices": {**choices, "mixed.txt": {
        "text": "ordinary", "exact_text": "exact"}}})
    action("refuse-bare-cr-payload", {**request, "choices": {**choices, "lf.txt": {"text": "rewritten\r"}}})
    preview = action("preview-with-exact-edit-capability", {}, ok=True)
    rows = {row["path"]: row for row in preview["conflicts"]}
    assert set(rows) == set(conventions)
    for name, row in rows.items():
        if name in ("lf.txt", "crlf.txt"):
            assert row["can_edit"] and "merge_text" in row
            expected_break = "\r\n" if name == "crlf.txt" else "\n"
            assert expected_break in row["merge_text"]
        else:
            assert row["can_edit"] and row["exact_text_required"]
            assert "\r" in row["merge_text"]
    choices["lf.txt"] = {"text": "fixed λ\nno final newline"}
    choices["crlf.txt"] = {"text": "fixed λ\r\nsecond line\r\n"}
    choices["mixed.txt"] = {"exact_text": "fixed λ\r\nkeep LF\nbare CR\rno final newline"}
    choices["bare-cr.txt"] = {"exact_text": "fixed λ\ronly carriage returns\r"}
    choices["eof-cr.txt"] = {"exact_text": "preserved terminal CR\r"}
    action("byte-exact-side-and-compatible-manual-edits", request, ok=True, applied=True)
    expected = {name: payload(name, "incoming") for name in conventions}
    expected.update({name: next(iter(choice.values())).encode()
                     for name, choice in choices.items() if isinstance(choice, dict)})
    for name, contents in expected.items():
        assert (project / name).read_bytes() == contents
        result_oid = git(project, "rev-parse", f"HEAD:{name}").strip()
        assert result_oid == git(project, "hash-object", "--no-filters", "--", name).strip()
    assert git(project, "rev-parse", "HEAD^1", "HEAD^2").split() == [tip["local"], tip["incoming"]]
    assert git(project, "status", "--porcelain=v1", "--untracked-files=no") == ""
    results["byte-exact-side-and-compatible-manual-edits"]["final_hex"] = {name: value.hex() for name, value in expected.items()}
    return results


def check_rename_and_directory(engine, scratch, extension):
    results = {}
    for shape, side in (("rename", "ours"), ("rename", "theirs"), ("file-directory", "ours"),
                        ("file-directory", "theirs"), ("rename-delete", "ours"), ("rename-delete", "theirs")):
        name = f"{shape}-{side}"
        project = initialize(scratch, extension, name)
        bare, peer = scratch / f"{name}.git", scratch / f"{name}-peer"
        (project / "original.txt").write_text("unchanged name-only rename\n")
        git(project, "add", "original.txt")
        commit(project, "-m", "Structural baseline")
        git(scratch, "init", "--bare", "-q", str(bare))
        git(project, "push", "-q", str(bare), "parity-main")
        git(scratch, "clone", "-q", "--branch", "parity-main", str(bare), str(peer))
        git(project, "config", "remote.transfer.url", bare.as_uri())
        git(project, "config", "user.name", "Parity Probe")
        git(project, "config", "user.email", "parity@example.invalid")
        (project / "addons/probe/probe.gd").write_text(RESOLUTION_PROBE)
        if shape in ("rename", "rename-delete"):
            git(project, "mv", "original.txt", "ours.txt")
            if shape == "rename":
                git(peer, "mv", "original.txt", "theirs.txt")
            else:
                git(peer, "rm", "original.txt")
        else:
            (project / "collision").write_text("file\n")
            (peer / "collision").mkdir()
            (peer / "collision/nested.txt").write_text("directory\n")
        (project / "local-only.txt").write_text("keep local sibling\n")
        (peer / "peer-only.txt").write_text("keep remote sibling\n")
        git(project, "add", "local-only.txt")
        git(peer, "add", "peer-only.txt")
        if shape == "file-directory":
            git(project, "add", "collision")
            git(peer, "add", "collision")
        local = commit(project, "-m", "Local layout")
        incoming = commit(peer, "-m", "Incoming layout")
        git(peer, "push", "-q", "origin", "parity-main")
        options = {
            "GODOT_KOTLIN_VCS_SWITCH_WORKTREE_ROOT": str(project),
            "GODOT_KOTLIN_VCS_MERGE_WORKTREE_ROOT": str(project),
        }

        def action(case, request, *, ok, applied):
            index = (project / ".git/index").read_bytes()
            (project / "resolution.json").write_text(json.dumps(request))
            result = run(engine, project, "--editor", write=True, remote_root=bare, launch_options=options)
            marker = next(line for line in result["output"].splitlines() if line.startswith("VCS_RESOLUTION "))
            response = json.loads(marker.removeprefix("VCS_RESOLUTION "))
            assert response["ok"] == ok and response.get("applied", False) == applied, response
            results[f"{name}-{case}"] = witness(result, "VCS_RESOLUTION ", marker, allocations=2)
            assert not list((project / ".git").glob("kotlin-merge-*"))
            assert not (project / ".git/MERGE_HEAD").exists()
            if not applied:
                assert (project / ".git/index").read_bytes() == index
                assert git(project, "rev-parse", "HEAD").strip() == local
            return response

        preview = action("preview", {}, ok=True, applied=False)
        row, = preview["conflicts"]
        key = "collision" if shape == "file-directory" else "original.txt"
        ours = ["collision"] if shape == "file-directory" else ["ours.txt"]
        theirs = {"rename": ["theirs.txt"], "file-directory": ["collision/nested.txt"], "rename-delete": []}[shape]
        assert row["path"] == key and row["ours_paths"] == ours and row["theirs_paths"] == theirs
        assert not row["can_edit"] and "merge_text" not in row
        request = {"local": local, "incoming": incoming, "choices": {key: side}}
        if name == "rename-ours":
            invalid = {**request, "choices": {key: {"text": "not a layout"}}}
            action("reject-text", invalid, ok=False, applied=False)
        action("apply", request, ok=True, applied=True)
        assert git(project, "rev-parse", "HEAD^1", "HEAD^2").split() == [local, incoming]
        expected = ours if side == "ours" else theirs
        assert all((project / path).is_file() for path in expected)
        assert (project / "local-only.txt").read_text() == "keep local sibling\n"
        assert (project / "peer-only.txt").read_text() == "keep remote sibling\n"
        assert git(project, "status", "--porcelain=v1", "--untracked-files=no") == ""
        tracked = git(project, "ls-files").splitlines()
        assert all(path not in tracked for path in (theirs if side == "ours" else ours))
        assert not any(path.startswith("collision~") for path in tracked)
    return results


def check_overlapping_structure(engine, scratch, extension, *, directory_suggestion_only=False):
    results = {}
    cases = [
        ("rename-rename", "ours", ""), ("rename-rename", "theirs", ""),
        ("rename-delete", "theirs", ""), ("modify-delete", "theirs", ""),
        ("directory-suggestion", "ours", ""), ("directory-suggestion", "theirs", ""),
        ("directory-suggestion-reversed", "ours", ""), ("directory-suggestion-reversed", "theirs", ""),
        ("directory-suggestion", "theirs", "same"), ("directory-suggestion-occupied", "refused", ""),
        ("displaced-modify-delete", "ours", ""), ("displaced-modify-delete-reversed", "ours", ""),
        ("displaced-rename-delete", "ours", ""), ("displaced-rename-delete-reversed", "ours", ""),
        ("displaced-rename-rename", "ours", ""), ("displaced-rename-rename-reversed", "ours", ""),
        ("displaced-rename-delete", "ours", "same"), ("displaced-rename-delete-reversed", "ours", "same"),
        ("displaced-rename-rename", "ours", "same"), ("displaced-rename-rename-reversed", "ours", "same-executable"),
        ("displaced-rename-delete", "refused", "different-content"),
        ("displaced-rename-rename", "refused", "different-mode"),
    ]
    for shape, side, ancestry in cases:
        base_shape = shape.removesuffix("-reversed")
        suggestion = base_shape.startswith("directory-suggestion")
        suggestion_occupied = base_shape == "directory-suggestion-occupied"
        if directory_suggestion_only and not suggestion:
            continue
        displaced = shape.startswith("displaced-")
        rename_delete = base_shape == "displaced-rename-delete"
        rename_rename = base_shape == "displaced-rename-rename"
        displaced_rename = rename_delete or rename_rename
        name = f"overlap-{shape}-{side}"
        if ancestry:
            name += f"-crisscross-{ancestry}"
        project = initialize(scratch, extension, name)
        bare, peer = scratch / f"{name}.git", scratch / f"{name}-peer"
        original = "collision" if displaced and not displaced_rename else (
            "collision/item.txt" if shape == "modify-delete" else "original.txt"
        )
        old_bytes = b"original file with enough unchanged bytes for rename detection\n"
        source = project / original
        source.parent.mkdir(exist_ok=True)
        source.write_bytes(old_bytes)
        if ancestry == "same-executable":
            source.chmod(0o755)
        baseline = [original]
        if suggestion:
            source.unlink()
            baseline = ["old-dir/a.txt", "old-dir/b.txt"]
            (project / "old-dir").mkdir()
            for path in baseline:
                (project / path).write_text(f"Distinct unchanged file for directory rename: {path}\n")
        git(project, "add", "--", *baseline)
        baseline_commit = commit(project, "-m", "Overlapping conflict baseline")
        remote_start = baseline_commit
        bases = []
        if ancestry:
            base_file = baseline[0]
            (project / "base-a.txt").write_text("first independent merge base\n")
            if ancestry == "different-content":
                source.write_bytes(old_bytes + b"changed in just one merge base\n")
            elif ancestry == "different-mode":
                source.chmod(0o755)
            git(project, "add", "--", "base-a.txt", base_file)
            first = commit(project, "-m", "First independent merge base")
            git(project, "reset", "--hard", "-q", baseline_commit)
            (project / "base-b.txt").write_text("second independent merge base\n")
            git(project, "add", "--", "base-b.txt")
            second = commit(project, "-m", "Second independent merge base")
            bases = [first, second]
            tree = git(project, "merge-tree", "--write-tree", first, second).strip()
            local_start = git(project, "commit-tree", tree, "-p", first, "-p", second, "-m", "Local crisscross").strip()
            remote_start = git(project, "commit-tree", tree, "-p", second, "-p", first, "-m", "Peer crisscross").strip()
            git(project, "reset", "--hard", "-q", local_start)
            old_bytes = (project / base_file).read_bytes()
        git(scratch, "init", "--bare", "-q", str(bare))
        git(project, "push", "-q", str(bare), f"{remote_start}:refs/heads/parity-main")
        git(scratch, "clone", "-q", "--branch", "parity-main", str(bare), str(peer))
        git(project, "config", "remote.transfer.url", bare.as_uri())
        git(project, "config", "user.name", "Parity Probe")
        git(project, "config", "user.email", "parity@example.invalid")
        (project / "addons/probe/probe.gd").write_text(RESOLUTION_PROBE)
        ours_paths, theirs_paths = {}, {}
        file_bytes = b"file at the collision root\x00with binary contents"
        if displaced_rename:
            local_has_file = not shape.endswith("-reversed")
            file_side, directory_side = (project, peer) if local_has_file else (peer, project)
            git(file_side, "mv", original, "collision")
            (directory_side / "collision").mkdir()
            directory_file = "collision/item.txt"
            child = old_bytes if rename_rename else b"replacement directory child\n"
            if rename_rename:
                git(directory_side, "mv", original, directory_file)
            else:
                git(directory_side, "rm", "--", original)
                (directory_side / directory_file).write_bytes(child)
            file_paths = {"collision": old_bytes}
            directory_paths = {directory_file: child}
            ours_paths, theirs_paths = (file_paths, directory_paths) if local_has_file else (directory_paths, file_paths)
        elif displaced:
            modified = old_bytes + b"updated on the file side\n"
            child = b"replacement directory child\n"
            local_has_file = not shape.endswith("-reversed")
            file_side, directory_side = (project, peer) if local_has_file else (peer, project)
            (file_side / original).write_bytes(modified)
            git(directory_side, "rm", "--", original)
            (directory_side / original).mkdir()
            (directory_side / original / "item.txt").write_bytes(child)
            file_paths = {original: modified}
            directory_paths = {f"{original}/item.txt": child}
            if local_has_file:
                ours_paths, theirs_paths = file_paths, directory_paths
            else:
                ours_paths, theirs_paths = directory_paths, file_paths
        elif shape == "modify-delete":
            changed = b"modified directory child\n"
            git(project, "rm", "--", original)
            (project / "collision").write_bytes(file_bytes)
            (peer / original).write_bytes(changed)
            ours_paths = {"collision": file_bytes}
            theirs_paths = {original: changed}
        elif suggestion:
            local_has_file = not shape.endswith("-reversed")
            file_side, directory_side = (project, peer) if local_has_file else (peer, project)
            (file_side / "collision").write_bytes(file_bytes)
            git(directory_side, "mv", "old-dir", "collision")
            file_paths = {"collision": file_bytes}
            directory_paths = {f"collision/{Path(path).name}": (file_side / path).read_bytes() for path in baseline}
            for leaf in ("00-new.txt", "new.txt"):
                content = f"suggested move for {leaf} overlaps a real file".encode()
                (file_side / f"old-dir/{leaf}").write_bytes(content)
                file_paths[f"old-dir/{leaf}"] = content
                directory_paths[f"collision/{leaf}"] = content
            if suggestion_occupied:
                occupied = b"Real incoming blob at the proposed move destination\n"
                (directory_side / "collision/new.txt").write_bytes(occupied)
                directory_paths["collision/new.txt"] = occupied
            ours_paths, theirs_paths = (file_paths, directory_paths) if local_has_file else (directory_paths, file_paths)
        else:
            (project / "collision").mkdir()
            git(project, "mv", original, "collision/item.txt")
            ours_paths = {"collision/item.txt": old_bytes}
            if shape == "rename-rename":
                git(peer, "mv", original, "renamed.txt")
                theirs_paths["renamed.txt"] = old_bytes
            else:
                git(peer, "rm", "--", original)
            (peer / "collision").write_bytes(file_bytes)
            theirs_paths["collision"] = file_bytes
        for location, paths, tag in ((project, ours_paths, "local"), (peer, theirs_paths, "incoming")):
            (location / "shared.txt").write_text(f"{tag} independent conflict\n")
            (location / f"{tag}-only.txt").write_text(f"{tag} unaffected\n")
            git(location, "add", "--", *(path for path in paths if (location / path).is_file()),
                "shared.txt", f"{tag}-only.txt")
        local = commit(project, "-m", "Local overlapping layout")
        incoming = commit(peer, "-m", "Incoming overlapping layout")
        git(peer, "push", "-q", "origin", "parity-main")
        options = {
            "GODOT_KOTLIN_VCS_SWITCH_WORKTREE_ROOT": str(project),
            "GODOT_KOTLIN_VCS_MERGE_WORKTREE_ROOT": str(project),
        }
        tracked = set(ours_paths) | set(theirs_paths) | set(baseline) | {"shared.txt", "local-only.txt", "incoming-only.txt"}

        def worktree_files():
            return {path: (project / path).read_bytes() for path in tracked if (project / path).is_file()}

        def action(case, request, *, ok=False, applied=False):
            index = (project / ".git/index").read_bytes()
            before = worktree_files()
            before_modes = {path: (project / path).stat().st_mode for path in before}
            (project / "resolution.json").write_text(json.dumps(request))
            result = run(engine, project, "--editor", write=True, remote_root=bare, launch_options=options)
            marker = next(line for line in result["output"].splitlines() if line.startswith("VCS_RESOLUTION "))
            response = json.loads(marker.removeprefix("VCS_RESOLUTION "))
            assert response["ok"] == ok and response.get("applied", False) == applied, (name, case, response)
            results[f"{name}-{case}"] = witness(result, "VCS_RESOLUTION ", marker, allocations=2)
            assert not list((project / ".git").glob("kotlin-merge-*"))
            assert not (project / ".git/MERGE_HEAD").exists()
            assert git(project, "ls-files", "--unmerged") == ""
            if not applied:
                assert (project / ".git/index").read_bytes() == index
                assert git(project, "rev-parse", "HEAD").strip() == local
                assert worktree_files() == before
                assert {path: (project / path).stat().st_mode for path in before} == before_modes
            return response

        preview = action("preview", {}, ok=side != "refused")
        try:
            git(project, "merge-tree", "--write-tree", "--messages", "-z", local, incoming)
        except subprocess.CalledProcessError as conflict:
            assert conflict.returncode == 1
            conflict_output = conflict.output
            kinds = {
                field for field in conflict_output.split("\0")
                if field.startswith("CONFLICT (") and ":" not in field
            }
        else:
            raise AssertionError("Git unexpectedly merged the overlapping fixture")
        detail = {
            "rename-rename": "rename/rename", "rename-delete": "rename/delete",
            "modify-delete": "modify/delete", "directory-suggestion": "directory rename suggested",
            "directory-suggestion-occupied": "directory rename suggested",
            "displaced-modify-delete": "modify/delete",
            "displaced-rename-delete": "rename/delete", "displaced-rename-rename": "rename/rename",
        }[base_shape]
        assert kinds == {"CONFLICT (contents)", "CONFLICT (file/directory)", f"CONFLICT ({detail})"}, kinds
        results[f"{name}-preview"]["git_conflicts"] = sorted(kinds)
        if suggestion:
            entries = conflict_output.split("\0")
            stage_rows = [row.split("\t") for row in entries[1:entries.index("")]]
            assert entries.count("CONFLICT (directory rename suggested)") == 2
            if suggestion_occupied:
                competing = [header.split()[-1] for header, path in stage_rows if path == "collision/new.txt"]
                assert competing == ["2", "3"]
                results[f"{name}-preview"]["occupied_destination_stages"] = competing
            for leaf in ("00-new.txt", "new.txt"):
                assert any(entries[offset:offset + 4] ==
                           ["2", f"collision/{leaf}", f"old-dir/{leaf}", "CONFLICT (directory rename suggested)"]
                           for offset in range(entries.index("") + 1, len(entries)))
        if displaced:
            entries = conflict_output.split("\0")
            stage_end = entries.index("")
            stage_rows = [row.split("\t") for row in entries[1:stage_end]]
            relocated = {path for _, path in stage_rows if path.startswith("collision~")}
            assert len(relocated) == 1 and "collision" not in {path for _, path in stage_rows}
            displaced_path = next(iter(relocated))
            stages = [header.split()[-1] for header, path in stage_rows if path == displaced_path]
            file_stage = "3" if shape.endswith("-reversed") else "2"
            assert stages == ([file_stage] if rename_rename else ["1", file_stage]), stages
            structural_at = entries.index("CONFLICT (file/directory)")
            detail_at = entries.index(f"CONFLICT ({detail})")
            assert entries[structural_at - 3:structural_at] == ["2", displaced_path, "collision"]
            if rename_rename:
                destinations = ["collision", "collision/item.txt"]
                if file_stage == "3":
                    destinations.reverse()
                assert entries[detail_at - 4:detail_at] == ["3", original, *destinations]
                companion_stages = {path: header.split()[-1] for header, path in stage_rows
                                    if path in {original, "collision/item.txt"}}
                assert companion_stages == {original: "1", "collision/item.txt": "2" if file_stage == "3" else "3"}
            elif rename_delete:
                assert entries[detail_at - 3:detail_at] == ["2", "collision", original]
            else:
                assert entries[detail_at - 2:detail_at] == ["1", displaced_path]
            results[f"{name}-preview"]["relocated_stages"] = stages
        if ancestry:
            assert set(git(project, "merge-base", "--all", local, incoming).split()) == set(bases)
        if ancestry and suggestion:
            for base in bases:
                assert not git(project, "ls-tree", "--full-tree", base, "--",
                               "collision", "old-dir/00-new.txt", "old-dir/new.txt")
            results[f"{name}-preview"]["base_count"] = len(bases)
        elif ancestry:
            base_path = original if rename_rename else displaced_path
            base_header = next(header for header, path in stage_rows if path == base_path and header.endswith(" 1"))
            stage_mode, stage_oid, _ = base_header.split()
            base_entries = [git(project, "ls-tree", "--full-tree", base, "--", original).strip() for base in bases]
            expected_entry = f"{stage_mode} blob {stage_oid}\t{original}"
            assert base_entries.count(expected_entry) == (2 if ancestry.startswith("same") else 1)
            assert len({entry.split()[0] for entry in base_entries}) == (2 if ancestry == "different-mode" else 1)
            assert len({entry.split()[2] for entry in base_entries}) == (2 if ancestry == "different-content" else 1)
            results[f"{name}-preview"]["stage_one_entry"] = expected_entry
            results[f"{name}-preview"]["actual_base_entries"] = base_entries
        if side == "refused":
            if ancestry or suggestion_occupied:
                action("refuse-apply", {"local": local, "incoming": incoming,
                                        "choices": {"collision": "ours", "shared.txt": "theirs"}})
            continue
        assert preview["local"] == local and preview["incoming"] == incoming
        rows = {row["path"]: row for row in preview["conflicts"]}
        assert set(rows) == {"collision", "shared.txt"}
        layout = rows["collision"]
        expected_structure = "Overlapping structural conflicts"
        if displaced:
            expected_structure = "File / directory"
        if suggestion:
            expected_structure = "File / directory + directory rename"
        if rename_delete:
            expected_structure += " + rename / delete"
        if rename_rename:
            expected_structure += " + rename / rename"
        assert layout["structure"] == expected_structure
        assert layout["ours_paths"] == sorted(ours_paths) and layout["theirs_paths"] == sorted(theirs_paths)
        assert not layout["can_edit"] and "merge_text" not in layout
        assert rows["shared.txt"]["can_edit"]
        choices = {"collision": side, "shared.txt": "ours" if side == "theirs" else "theirs"}
        request = {"local": local, "incoming": incoming, "choices": choices}
        if suggestion:
            action("reject-split", {**request, "choices": {**choices, "old-dir/new.txt": "theirs"}})
            if not ancestry and not shape.endswith("-reversed") and side == "ours":
                action("reject-text", {**request, "choices": {**choices, "collision": {"text": "not a layout"}}})
        if name == "overlap-rename-rename-ours":
            action("partial-selection", {**request, "choices": {"collision": side}})
            action("split-selection", {**request, "choices": {**choices, original: "theirs"}})
            action("reject-text", {**request, "choices": {**choices, "collision": {"text": "not a layout"}}})
            action("stale-tip", {**request, "incoming": local})
        if shape == "displaced-modify-delete":
            action("reject-relocated-key", {**request, "choices": {displaced_path: side, "shared.txt": "theirs"}})
            action("reject-text", {**request, "choices": {**choices, "collision": {"text": "not a layout"}}})
        if not ancestry and shape in {"displaced-rename-delete", "displaced-rename-rename"}:
            action("reject-original-key", {**request, "choices": {original: side, "shared.txt": "theirs"}})
            action("reject-text", {**request, "choices": {**choices, "collision": {"text": "not a layout"}}})
        action("apply", request, ok=True, applied=True)
        assert git(project, "rev-parse", "HEAD^1", "HEAD^2").split() == [local, incoming]
        expected = dict(ours_paths if side == "ours" else theirs_paths)
        expected["shared.txt"] = b"incoming independent conflict\n" if side == "ours" else b"local independent conflict\n"
        expected["local-only.txt"] = b"local unaffected\n"
        expected["incoming-only.txt"] = b"incoming unaffected\n"
        assert worktree_files() == expected
        if ancestry == "same-executable":
            assert stage_mode == "100755"
            selected_path = next(iter(ours_paths if side == "ours" else theirs_paths))
            assert (project / selected_path).stat().st_mode & 0o111
        assert not any(path.startswith("collision~") for path in git(project, "ls-files").splitlines())
        assert git(project, "status", "--porcelain=v1", "--untracked-files=no") == ""
    return results


def check_directory_rename_split(engine, scratch, extension, *, cases=None):
    results = {}
    base_files = {
        "original/a.txt": b"distinct original a file for Git exact move detection\n" * 24,
        "original/b.txt": b"distinct original b file for Git exact move detection\n" * 24,
    }
    base_destinations = {"original/a.txt": "destination-a/a.txt", "original/b.txt": "destination-b/b.txt"}
    additions = {"original/child.txt": b"independent addition without a proven destination\n"}
    for name, local_moved, keep_split, modified, ancestry in (
        ("split-local", True, True, False, ""),
        ("unsplit", True, False, False, ""),
        ("split-incoming", False, True, False, ""),
        ("refuse-similar-rename", True, True, True, ""),
        ("crisscross-split", True, True, False, "same"),
        ("crisscross-unsplit", False, False, False, "same"),
        ("crisscross-refuse-source", True, True, False, "different"),
        ("multi-base-split", True, True, False, "three"),
        ("multi-base-unsplit", False, False, False, "five"),
        ("multi-base-refuse-source", True, True, False, "three-different"),
        ("equal-blobs-split", True, True, False, ""),
        ("equal-blobs-unsplit", False, False, False, "three"),
        ("equal-blobs-refuse-extra-copy", True, True, False, ""),
    ):
        if cases is not None and name not in cases:
            continue
        differs = ancestry.endswith("different")
        duplicate = name.startswith("equal-blobs-")
        extra_copy = name == "equal-blobs-refuse-extra-copy"
        refused = modified or differs or extra_copy
        originals = dict(base_files)
        destinations = dict(base_destinations)
        if duplicate:
            originals["original/c.txt"] = originals["original/a.txt"]
            destinations["original/c.txt"] = "destination-c/c.txt"
        project = initialize(scratch, extension, name)
        bare, peer = scratch / f"{name}.git", scratch / f"{name}-peer"
        git(project, "config", "user.name", "Parity Probe")
        git(project, "config", "user.email", "parity@example.invalid")
        (project / "original").mkdir()
        for path, data in originals.items():
            (project / path).write_bytes(data)
        (project / "original/b.txt").chmod(0o755)
        git(project, "add", "--", *originals)
        base = commit(project, "-m", "Directory split baseline")
        start = base
        expected_bases = {base}
        ancestor_notes = {}
        if ancestry:
            count = 5 if ancestry == "five" else 3 if ancestry.startswith("three") else 2
            parents = []
            for index in range(count):
                git(project, "reset", "--hard", "-q", base)
                name_tag = f"ancestor-{index}.txt"
                data = f"unrelated ancestor {index}\n".encode()
                ancestor_notes[name_tag] = data
                (project / name_tag).write_bytes(data)
                git(project, "add", "--", name_tag)
                if differs and index == count - 1:
                    path = project / "original/a.txt"
                    path.write_bytes(path.read_bytes() + b"one ancestor changed the rename source\n")
                    git(project, "add", "--", "original/a.txt")
                parents.append(commit(project, "-m", f"Independent split ancestor {index}"))
            git(project, "reset", "--hard", "-q", parents[-1])
            for path, data in ancestor_notes.items():
                (project / path).write_bytes(data)
            git(project, "add", "--", *ancestor_notes)
            ancestor_tree = git(project, "write-tree").strip()
            local_parents = [arg for parent in parents for arg in ("-p", parent)]
            incoming_parents = [arg for parent in reversed(parents) for arg in ("-p", parent)]
            old_left = git(project, "commit-tree", ancestor_tree, *local_parents, "-m", "Local cross start").strip()
            start = git(project, "commit-tree", ancestor_tree, *incoming_parents, "-m", "Incoming cross start").strip()
            git(project, "reset", "--hard", "-q", old_left)
            expected_bases = set(parents)
        git(scratch, "init", "--bare", "-q", str(bare))
        git(project, "push", "-q", str(bare), f"{start}:refs/heads/parity-main")
        git(scratch, "clone", "-q", "--branch", "parity-main", str(bare), str(peer))
        git(project, "config", "remote.transfer.url", bare.as_uri())
        (project / "addons/probe/probe.gd").write_text(RESOLUTION_PROBE)
        moved, stayed = (project, peer) if local_moved else (peer, project)
        for origin, destination in destinations.items():
            (moved / destination).parent.mkdir()
            git(moved, "mv", origin, destination)
        if extra_copy:
            extra = "unrelated-copy.txt"
            (moved / extra).write_bytes(originals["original/a.txt"])
            git(moved, "add", "--", extra)
        if modified:
            path = moved / destinations["original/a.txt"]
            path.write_bytes(path.read_bytes() + b"side edit retained only through a similar rename\n")
            git(moved, "add", "--", str(path.relative_to(moved)))
        for path, data in additions.items():
            (stayed / path).write_bytes(data)
        git(stayed, "add", "--", *additions)
        unaffected = {"local-only.txt": b"independent local change\n",
                      "incoming-only.txt": b"independent incoming change\n"}
        for location, (path, data) in zip((project, peer), unaffected.items()):
            (location / path).write_bytes(data)
            git(location, "add", "--", path)
        local = commit(project, "-m", "Local directory layout")
        incoming = commit(peer, "-m", "Incoming directory layout")
        git(peer, "push", "-q", "origin", "parity-main")
        git(project, "fetch", "--no-tags", "--no-write-fetch-head", "-q", str(bare), "parity-main")
        bases = git(project, "merge-base", "--all", local, incoming).split()
        assert set(bases) == expected_bases
        source_blobs = [git(project, "rev-parse", f"{ancestor}:original/a.txt").strip() for ancestor in bases]
        if ancestry:
            assert len({git(project, "rev-parse", f"{ancestor}^{{tree}}").strip() for ancestor in bases}) == len(expected_bases)
            assert len(set(source_blobs)) == (2 if differs else 1)
        try:
            git(project, "merge-tree", "--write-tree", "--messages", "-z", local, incoming)
        except subprocess.CalledProcessError as conflict:
            fields = conflict.output.split("\0")
            assert conflict.returncode == 1 and fields[1:5] == [
                "", "1", "original", "CONFLICT(directory rename unclear split)",
            ], fields
        else:
            raise AssertionError("Git did not report a stage-less directory split")
        options = {
            "GODOT_KOTLIN_VCS_SWITCH_WORKTREE_ROOT": str(project),
            "GODOT_KOTLIN_VCS_MERGE_WORKTREE_ROOT": str(project),
        }
        unsplit = {**originals, **additions}
        split = {**{destinations[path]: data for path, data in originals.items()}, **additions}
        paths = set(split) | set(unsplit) | set(unaffected)
        paths.update(ancestor_notes)
        if extra_copy:
            paths.add("unrelated-copy.txt")
        user_note = project / "preserved-user-note.txt"
        user_note.write_bytes(b"untracked user data\x00\n")
        git(project, "branch", "protected-local", base)
        bare_refs = git(bare, "for-each-ref", "--format=%(refname) %(objectname)")

        def worktree():
            return {path: ((project / path).read_bytes(), (project / path).stat().st_mode)
                    for path in paths if (project / path).is_file()}

        def action(case, request, *, ok=False, applied=False):
            before = worktree()
            index = (project / ".git/index").read_bytes()
            (project / "resolution.json").write_text(json.dumps(request))
            result = run(engine, project, "--editor", write=True, remote_root=bare, launch_options=options)
            marker = next(line for line in result["output"].splitlines() if line.startswith("VCS_RESOLUTION "))
            response = json.loads(marker.removeprefix("VCS_RESOLUTION "))
            assert response["ok"] == ok and response.get("applied", False) == applied, (name, case, response)
            results[f"{name}-{case}"] = witness(result, "VCS_RESOLUTION ", marker, allocations=2)
            if not applied:
                assert (project / ".git/index").read_bytes() == index and worktree() == before
                assert git(project, "rev-parse", "HEAD").strip() == local
            assert not list((project / ".git").glob("kotlin-merge-*"))
            assert not (project / ".git/MERGE_HEAD").exists()
            assert git(project, "ls-files", "--unmerged") == ""
            assert user_note.read_bytes() == b"untracked user data\x00\n"
            assert git(project, "rev-parse", "refs/heads/protected-local").strip() == base
            assert git(bare, "for-each-ref", "--format=%(refname) %(objectname)") == bare_refs
            return response

        preview = action("preview", {}, ok=not refused)
        results[f"{name}-preview"]["merge_bases"] = sorted(bases)
        results[f"{name}-preview"]["source_blobs"] = sorted(source_blobs)
        side = "ours" if keep_split == local_moved else "theirs"
        request = {"local": local, "incoming": incoming, "choices": {"original": side}}
        if refused:
            action("refuse-apply", request)
            continue
        assert preview["local"] == local and preview["incoming"] == incoming
        row, = preview["conflicts"]
        ours, theirs = (split, unsplit) if local_moved else (unsplit, split)
        assert row["path"] == "original" and row["structure"] == "Directory rename split"
        assert set(row["ours_paths"]) == set(ours) and set(row["theirs_paths"]) == set(theirs)
        assert not row["can_edit"] and "merge_text" not in row
        if name == "split-local":
            action("refuse-path", {**request, "choices": {"destination-a/a.txt": side}})
            action("refuse-text", {**request, "choices": {"original": {"text": "wrong layout"}}})
            action("refuse-stale-tip", {**request, "incoming": base})
            (project / "local-only.txt").write_bytes(b"dirty user data\n")
            action("refuse-dirty", request)
            (project / "local-only.txt").write_bytes(unaffected["local-only.txt"])
        action("apply", request, ok=True, applied=True)
        assert git(project, "rev-parse", "HEAD^1", "HEAD^2").split() == [local, incoming]
        actual = worktree()
        expected = {**(split if keep_split else unsplit), **unaffected}
        expected.update(ancestor_notes)
        assert {path: data for path, (data, _) in actual.items()} == expected
        assert actual["destination-b/b.txt" if keep_split else "original/b.txt"][1] & 0o111
        assert git(project, "status", "--porcelain=v1", "--untracked-files=no") == ""
    return results


def check_rename_delete_competing_addition(engine, scratch, extension):
    scratch = scratch.resolve()
    cases = (("local-rename", "ours"), ("local-rename", "theirs"), ("incoming-rename", "ours"),
             ("incoming-rename", "theirs"), ("binary", "theirs"), ("common-bases", "ours"),
             ("different-bases", "refused"), ("edited-rename", "refused"))
    results = {}
    source = "original/item.txt"
    destination = "moved destination/item.txt"
    for shape, side in cases:
        name = f"rename-occupied-{shape}-{side}"
        project = initialize(scratch, extension, name)
        bare, peer = scratch / f"{name}.git", scratch / f"{name}-peer"
        git(project, "config", "user.name", "Parity Probe")
        git(project, "config", "user.email", "parity@example.invalid")
        (project / source).parent.mkdir()
        original = b"common original payload for rename detection\n" * 8
        if shape == "binary":
            original += b"binary source\0\xff"
        (project / source).write_bytes(original)
        git(project, "add", "--", source)
        start = commit(project, "-m", "Original before competing addition")
        incoming_start = start
        bases = []
        if shape in ("common-bases", "different-bases"):
            (project / "base-a.txt").write_text("A")
            if shape == "different-bases":
                (project / source).write_bytes(original + b"first base has a different original\n")
            git(project, "add", "--", source, "base-a.txt")
            first = commit(project, "-m", "First real base")
            git(project, "reset", "--hard", "-q", start)
            (project / "base-b.txt").write_text("B")
            git(project, "add", "--", "base-b.txt")
            second = commit(project, "-m", "Second real base")
            bases = [first, second]
            tree = git(project, "merge-tree", "--write-tree", first, second).strip()
            new_local = git(project, "commit-tree", tree, "-p", first, "-p", second, "-m", "Local crisscross").strip()
            incoming_start = git(project, "commit-tree", tree, "-p", second, "-p", first, "-m", "Incoming crisscross").strip()
            git(project, "reset", "--hard", "-q", new_local)
        git(scratch, "init", "--bare", "-q", str(bare))
        git(project, "push", "-q", str(bare), f"{incoming_start}:refs/heads/parity-main")
        git(scratch, "clone", "-q", "--branch", "parity-main", str(bare), str(peer))
        git(project, "config", "remote.transfer.url", bare.as_uri())
        (project / "addons/probe/probe.gd").write_text(RESOLUTION_PROBE)
        renamed, added = (peer, project) if shape == "incoming-rename" else (project, peer)
        (renamed / destination).parent.mkdir()
        (added / destination).parent.mkdir()
        git(renamed, "mv", source, destination)
        if shape == "edited-rename":
            with (renamed / destination).open("ab") as stream:
                stream.write(b"not an unchanged rename\n")
        git(added, "rm", "--", source)
        competing = b"independent destination bytes\r\n"
        if shape == "binary":
            competing += b"competing\0\xfe"
        (added / destination).write_bytes(competing)
        for location, filename in ((project, "local-only.txt"), (peer, "incoming-only.txt")):
            (location / filename).write_bytes(filename.encode())
            git(location, "add", "--", destination, filename)
        local = commit(project, "-m", "Local side of destination collision")
        incoming = commit(peer, "-m", "Incoming side of destination collision")
        git(peer, "push", "-q", "origin", "parity-main")
        expected = {"ours": (project / destination).read_bytes(), "theirs": (peer / destination).read_bytes()}
        options = {
            "GODOT_KOTLIN_VCS_SWITCH_WORKTREE_ROOT": str(project),
            "GODOT_KOTLIN_VCS_MERGE_WORKTREE_ROOT": str(project),
        }
        tracked = (source, destination, "local-only.txt", "incoming-only.txt")

        def files():
            return {path: (project / path).read_bytes() if (project / path).is_file() else None for path in tracked}

        def action(case, request, *, ok=False, applied=False):
            parent = (project / ".git/HEAD").read_bytes()
            index = (project / ".git/index").read_bytes()
            snapshot = files()
            (project / "resolution.json").write_text(json.dumps(request))
            result = run(engine, project, "--editor", write=True, remote_root=bare, launch_options=options)
            marker = next(line for line in result["output"].splitlines() if line.startswith("VCS_RESOLUTION "))
            response = json.loads(marker.removeprefix("VCS_RESOLUTION "))
            assert response["ok"] == ok and response.get("applied", False) == applied, (name, case, response)
            results[f"{name}/{case}"] = witness(result, "VCS_RESOLUTION ", marker, allocations=2)
            assert not (project / ".git/MERGE_HEAD").exists() and not list((project / ".git").glob("kotlin-merge-*"))
            assert git(project, "ls-files", "--unmerged") == ""
            if not applied:
                assert (project / ".git/HEAD").read_bytes() == parent
                assert git(project, "rev-parse", "HEAD").strip() == local
                assert (project / ".git/index").read_bytes() == index and files() == snapshot
            return response

        preview = action("preview", {}, ok=side != "refused")
        try:
            git(project, "merge-tree", "--write-tree", "--messages", "-z", local, incoming)
        except subprocess.CalledProcessError as conflict:
            assert conflict.returncode == 1
            fields = conflict.output.split("\0")
        else:
            raise AssertionError("Git unexpectedly resolved the competing destination")
        assert fields.count("CONFLICT (rename/delete)") == fields.count("CONFLICT (contents)") == 1
        r = fields.index("CONFLICT (rename/delete)")
        assert fields[r-3:r] == ["2", destination, source]
        c = fields.index("CONFLICT (contents)")
        assert fields[c-2:c] == ["1", destination]
        if shape == "binary":
            assert fields.count("CONFLICT (binary)") == 1
        elif bases:
            assert set(git(project, "merge-base", "--all", local, incoming).split()) == set(bases)
            base_entries = [git(project, "rev-parse", f"{ancestor}:{source}").strip() for ancestor in bases]
            assert len(set(base_entries)) == (2 if shape == "different-bases" else 1)
            results[f"{name}/preview"]["real_base_original_blobs"] = base_entries
        if side == "refused":
            action("reject-apply", {"local": local, "incoming": incoming, "choices": {source: "ours"}})
            continue
        assert preview["local"] == local and preview["incoming"] == incoming
        row, = preview["conflicts"]
        assert row["path"] == source and row["structure"] == "Rename / delete with competing addition"
        assert row["ours_paths"] == row["theirs_paths"] == [destination]
        assert row["ours"] == git(project, "rev-parse", f"{local}:{destination}").strip()
        assert row["theirs"] == git(project, "rev-parse", f"{incoming}:{destination}").strip()
        assert not row["can_edit"] and "merge_text" not in row
        request = {"local": local, "incoming": incoming, "choices": {source: side}}
        if shape == "local-rename" and side == "ours":
            action("reject-payload", {**request, "choices": {source: {"text": "not a side choice"}}})
            action("reject-destination-key", {**request, "choices": {destination: "ours"}})
            action("reject-stale-tip", {**request, "incoming": local})
        action("apply", request, ok=True, applied=True)
        assert git(project, "rev-parse", "HEAD^1", "HEAD^2").split() == [local, incoming]
        assert files() == {source: None, destination: expected[side],
                           "local-only.txt": b"local-only.txt", "incoming-only.txt": b"incoming-only.txt"}
        assert git(project, "status", "--porcelain=v1", "--untracked-files=no") == ""
    return results


MERGE_PANEL_PROBE = r'''@tool
extends EditorPlugin

const ADDON := "kotlin-merge-review"
const LABEL := "Review Kotlin Git Merge Conflicts"

func _enter_tree() -> void:
	_run.call_deferred()

func _menu_action() -> Array:
	for child in EditorInterface.get_base_control().find_children("*", "PopupMenu", true, false):
		var menu := child as PopupMenu
		for index in menu.item_count:
			if menu.get_item_text(index) == LABEL:
				return [menu, index]
	return []

func _panel() -> Control:
	return EditorInterface.get_base_control().find_child("KotlinGitMergeReview", true, false) as Control

func _open_panel() -> Control:
	var action := _menu_action()
	if action.is_empty():
		return null
	action[0].index_pressed.emit(action[1])
	return _panel()

func _run() -> void:
	for frame in 20:
		await get_tree().process_frame
	EditorInterface.set_plugin_enabled(ADDON, true)
	await get_tree().process_frame
	var native := EditorInterface.get_base_control().find_child("KotlinGitNativeMergeReview", true, false) as Button
	var native_selected := false
	if native != null:
		var native_remote := native.get_parent().get_child(1) as OptionButton
		for i in native_remote.item_count:
			if native_remote.get_item_metadata(i) == "transfer":
				native_remote.select(i)
				native.pressed.emit()
				native_selected = _panel() != null
	var panel := _panel()
	if panel == null:
		push_error("Merge review menu did not open the panel.")
		get_tree().quit(1)
		return
	var visible := panel.is_visible_in_tree()
	var remote := panel.find_child("Remote", true, false) as LineEdit
	var preview := panel.find_child("Preview", true, false) as Button
	var apply := panel.find_child("Apply", true, false) as Button
	var conflicts := panel.find_child("Conflicts", true, false) as VBoxContainer
	var status := panel.find_child("Status", true, false) as Label
	native_selected = native_selected and remote.text == "transfer"
	preview.pressed.emit()
	var unchanged := (
		FileAccess.get_file_as_string("res://manual.txt") == "local manual.txt\n"
		and FileAccess.get_file_as_string("res://side\tchoice\u000B\u0085.txt") == "local side\tchoice\u000B\u0085.txt\n"
	)
	var rows := conflicts.get_children()
	var staged := rows.size() == 7 and apply.disabled
	var markers := false
	var refused_markers := false
	var budget := false
	var crlf_editor := false
	var crlf_budget := false
	var exact_mixed_editor := false
	var exact_invalid_escape := false
	var exact_markers_refused := false
	var mixed: VBoxContainer
	var control_display := false
	var structural_layout := false
	var overlapping_layout := false
	var competing_layout := false
	var manual: VBoxContainer
	for row in rows:
		if row.get_child(0).text == "manual.txt":
			manual = row as VBoxContainer
		else:
			var choose := row.get_node("Choice") as OptionButton
			if row.get_child(0).text == "side\\tchoice\\u000B\\u0085.txt":
				control_display = true
			if row.get_child(0).text == "crlf.txt":
				var text := row.get_node("MergedText") as TextEdit
				crlf_editor = (
					choose.item_count == 4 and not text.text.contains("\r")
					and text.text.contains("local crlf.txt\n") and text.text.contains("remote crlf.txt\n")
				)
				if crlf_editor:
					choose.select(3)
					choose.item_selected.emit(3)
					continue
			if row.get_child(0).text == "mixed.txt":
				var text := row.get_node("MergedText") as TextEdit
				exact_mixed_editor = (
					choose.item_count == 4 and not text.text.contains("\r")
					and text.text.contains("local mixed.txt\\r\n") and text.text.contains("unchanged\n")
				)
				if exact_mixed_editor:
					mixed = row as VBoxContainer
					choose.select(3)
					choose.item_selected.emit(3)
					continue
			if row.get_child(0).text == "Rename / rename: renamed.txt":
				structural_layout = (
					choose.item_count == 3 and choose.get_item_text(2) == "Use incoming layout"
					and row.get_child(1).text == "Local: panel-local.txt\nIncoming: panel-incoming\\u007F\\u009F.txt"
				)
			if row.get_child(0).text == "Rename / delete with competing addition: occupied-original.txt":
				competing_layout = (
					choose.item_count == 3 and choose.get_item_text(2) == "Use incoming layout"
					and row.get_child(1).text == "Local: occupied-destination.txt\nIncoming: occupied-destination.txt"
				)
			if row.get_child(0).text == "Overlapping structural conflicts: panel-collision":
				overlapping_layout = (
					choose.item_count == 3 and choose.get_item_text(2) == "Use incoming layout"
					and row.get_child(1).text == "Local: panel-collision/item.txt\nIncoming: panel-collision, panel-overlap-incoming.txt"
				)
			choose.select(2)
			choose.item_selected.emit(2)
	if manual != null:
		var choose := manual.get_node("Choice") as OptionButton
		var text := manual.get_node("MergedText") as TextEdit
		markers = (
			choose.item_count == 4 and text.text.contains("<< ") and not text.text.contains("<<<<<<<")
			and text.text.contains("local manual.txt") and text.text.contains("remote manual.txt")
		)
		choose.select(3)
		choose.item_selected.emit(3)
		var unchanged_refused := apply.disabled
		text.text += "\nchanged but still conflicted"
		text.text_changed.emit()
		refused_markers = unchanged_refused and apply.disabled
		text.text = "x".repeat(256001)
		text.text_changed.emit()
		budget = apply.disabled
		text.text = "resolved by editor"
		text.text_changed.emit()
	for row in rows:
		if row.get_child(0).text == "crlf.txt" and crlf_editor:
			var text := row.get_node("MergedText") as TextEdit
			crlf_editor = apply.disabled
			text.text = "x\n".repeat(90_000)
			text.text_changed.emit()
			crlf_budget = apply.disabled
			text.text = "CRLF resolution\nsecond row\n"
			text.text_changed.emit()
	if mixed != null:
		var text := mixed.get_node("MergedText") as TextEdit
		var suspect := text.text
		text.text = "bad escape \\q"
		text.text_changed.emit()
		exact_invalid_escape = apply.disabled
		text.text = suspect + "\nchanged but still conflicted"
		text.text_changed.emit()
		exact_markers_refused = apply.disabled
		text.text = "resolved \\r\nLF\nbackslash \\\\ and bare CR\\r"
		text.text_changed.emit()
	var ready := not apply.disabled
	apply.pressed.emit()
	var applied := status.text == "Merge committed." and apply.disabled and conflicts.get_child_count() == 0
	var previous := panel
	EditorInterface.set_plugin_enabled(ADDON, false)
	await get_tree().process_frame
	var removed := not is_instance_valid(previous) and not is_instance_valid(native) and _menu_action().is_empty()
	EditorInterface.set_plugin_enabled(ADDON, true)
	var repeated := _open_panel() != null
	EditorInterface.set_plugin_enabled(ADDON, false)
	await get_tree().process_frame
	repeated = repeated and _panel() == null and _menu_action().is_empty()
	var ok := (
		DisplayServer.get_name() == "headless" and visible and unchanged and staged and markers
		and refused_markers and budget and crlf_editor and crlf_budget and exact_mixed_editor and exact_invalid_escape and exact_markers_refused and control_display and structural_layout and overlapping_layout and competing_layout and ready and applied and removed and repeated and native_selected
	)
	print("VCS_MERGE_PANEL native_selected=", native_selected, " visible=", visible, " unchanged=", unchanged, " staged=", staged,
		" markers=", markers, " refused_markers=", refused_markers, " budget=", budget, " crlf_editor=", crlf_editor, " crlf_budget=", crlf_budget, " exact_mixed_editor=", exact_mixed_editor,
		" exact_invalid_escape=", exact_invalid_escape, " exact_markers_refused=", exact_markers_refused,
		" control_display=", control_display, " structural_layout=", structural_layout, " overlapping_layout=", overlapping_layout, " competing_layout=", competing_layout, " ready=", ready, " applied=", applied, " removed=", removed, " repeated=", repeated, " ok=", ok)
	get_tree().quit(int(not ok))
'''


def check_merge_panel(engine, scratch, extension):
    addon = "kotlin-merge-review"
    project = initialize(scratch, extension, "merge-panel")
    bare, peer = scratch / "merge-panel.git", scratch / "merge-panel-peer"
    names = ("manual.txt", "side\tchoice\u000B\u0085.txt", "crlf.txt", "mixed.txt")
    for name in names:
        (project / name).write_bytes(b"base\r\n" if name in ("crlf.txt", "mixed.txt") else b"base\n")
    (project / ".gitattributes").write_text("manual.txt conflict-marker-size=2\n")
    (project / "renamed.txt").write_text("choose exactly one layout")
    (project / "panel-overlap-original.txt").write_text("choose the overlapping layout as one group")
    (project / "occupied-original.txt").write_text("the occupied native panel destination\n" * 6)
    git(project, "add", "--", *names, ".gitattributes", "renamed.txt", "panel-overlap-original.txt", "occupied-original.txt")
    commit(project, "-m", "Panel baseline")
    git(scratch, "init", "--bare", "-q", str(bare))
    git(project, "push", "-q", str(bare), "parity-main")
    git(scratch, "clone", "-q", "--branch", "parity-main", str(bare), str(peer))
    git(project, "config", "remote.transfer.url", bare.as_uri())
    git(project, "config", "user.name", "Parity Probe")
    git(project, "config", "user.email", "parity@example.invalid")
    shutil.copytree(ROOT / "editor-addons" / addon, project / "addons" / addon)
    (project / "addons/probe/probe.gd").write_text(MERGE_PANEL_PROBE)
    for name in names:
        ending = "\r\nunchanged\n" if name == "mixed.txt" else "\r\n" if name == "crlf.txt" else "\n"
        (project / name).write_bytes(f"local {name}{ending}".encode())
        (peer / name).write_bytes(f"remote {name}{ending}".encode())
    git(project, "mv", "renamed.txt", "panel-local.txt")
    git(peer, "mv", "renamed.txt", "panel-incoming\u007f\u009f.txt")
    (project / "panel-collision").mkdir()
    git(project, "mv", "panel-overlap-original.txt", "panel-collision/item.txt")
    git(peer, "mv", "panel-overlap-original.txt", "panel-overlap-incoming.txt")
    (peer / "panel-collision").write_bytes(b"overlapping file\x00")
    git(peer, "add", "panel-collision")
    git(project, "mv", "occupied-original.txt", "occupied-destination.txt")
    git(peer, "rm", "--", "occupied-original.txt")
    (peer / "occupied-destination.txt").write_bytes(b"independent panel bytes\r\n")
    git(peer, "add", "--", "occupied-destination.txt")
    local = commit(project, "-am", "Local conflicts")
    incoming = commit(peer, "-am", "Peer conflicts")
    git(peer, "push", "-q", "origin", "parity-main")
    options = {
        "GODOT_KOTLIN_VCS_SWITCH_WORKTREE_ROOT": str(project),
        "GODOT_KOTLIN_VCS_MERGE_WORKTREE_ROOT": str(project),
    }
    result = run(engine, project, "--editor", write=True, remote_root=bare, launch_options=options)
    marker = ("VCS_MERGE_PANEL native_selected=true visible=true unchanged=true staged=true markers=true refused_markers=true "
              "budget=true crlf_editor=true crlf_budget=true exact_mixed_editor=true exact_invalid_escape=true exact_markers_refused=true control_display=true structural_layout=true overlapping_layout=true competing_layout=true ready=true applied=true removed=true repeated=true ok=true")
    assert git(project, "rev-parse", "HEAD^1", "HEAD^2").split() == [local, incoming]
    assert (project / "manual.txt").read_bytes() == b"resolved by editor"
    assert (project / "side\tchoice\u000B\u0085.txt").read_text() == "remote side\tchoice\u000B\u0085.txt\n"
    assert (project / "crlf.txt").read_bytes() == b"CRLF resolution\r\nsecond row\r\n"
    assert (project / "mixed.txt").read_bytes() == b"resolved \r\nLF\nbackslash \\ and bare CR\r"
    assert (project / "panel-incoming\u007f\u009f.txt").read_text() == "choose exactly one layout"
    assert not (project / "panel-local.txt").exists()
    assert (project / "panel-overlap-incoming.txt").read_text() == "choose the overlapping layout as one group"
    assert (project / "panel-collision").read_bytes() == b"overlapping file\x00"
    assert not (project / "panel-collision/item.txt").exists()
    assert (project / "occupied-destination.txt").read_bytes() == b"independent panel bytes\r\n"
    assert not (project / "occupied-original.txt").exists()
    assert git(project, "status", "--porcelain=v1", "--untracked-files=no") == ""
    assert not list((project / ".git").glob("kotlin-merge-*"))
    return witness(result, marker, "resolved authorized divergent branch", allocations=3)


def check_crisscross_merge(engine, scratch, extension, *, shapes=None):
    results = {}
    distinct_shapes = {"sixteen-bases": 16, "sixty-four-bases": 64, "sixty-four-conflict": 64,
                       "sixty-four-nonregular": 64, "too-many-distinct-trees": 65}
    shared_conflicts = {"shared-128-conflict": 128, "shared-256-conflict": 256, "shared-512-conflict": 512}
    base_limit_shapes = {"too-many-bases": 129, "too-many-wide-bases": 257, "too-many-deep-bases": 513}
    shared_shapes = {**shared_conflicts, "shared-128-nonregular": 128, **base_limit_shapes}
    if shapes is None:
        shapes = ("clean", "conflict", "nonregular", *distinct_shapes, *shared_shapes)
    for shape in shapes:
        base_count = distinct_shapes.get(shape)
        conflicting = shape in ("conflict", "sixty-four-conflict", *shared_conflicts)
        project = initialize(scratch, extension, f"crisscross-{shape}")
        bare, peer = scratch / f"crisscross-{shape}.git", scratch / f"crisscross-peer-{shape}"
        git(project, "config", "user.name", "Parity Probe")
        git(project, "config", "user.email", "parity@example.invalid")
        git(scratch, "init", "--bare", "-q", str(bare))
        git(project, "config", "remote.transfer.url", bare.as_uri())
        base = git(project, "rev-parse", "HEAD").strip()
        base_tree = git(project, "rev-parse", "HEAD^{tree}").strip()

        if shape in shared_shapes:
            other_tree = base_tree
            if shape not in base_limit_shapes:
                if shape == "shared-128-nonregular":
                    (project / "nonregular").symlink_to("shared.txt")
                    git(project, "add", "nonregular")
                else:
                    (project / "from-shared-base.txt").write_text("second distinct snapshot\n")
                    git(project, "add", "from-shared-base.txt")
                other_tree = git(project, "write-tree").strip()
            bases = [git(project, "commit-tree", other_tree if index == 0 else base_tree,
                         "-p", base, "-m", f"Independent {index}").strip()
                     for index in range(shared_shapes[shape])]
            merged_tree = other_tree if shape in shared_conflicts else base_tree
        elif base_count is not None:
            bases = []
            for index in range(base_count):
                git(project, "reset", "--hard", "-q", base)
                name = f"from-base-{index}.txt"
                (project / name).write_text(f"merge base {index}\n")
                git(project, "add", name)
                if shape == "sixty-four-nonregular" and index == base_count - 1:
                    (project / "nonregular").symlink_to(name)
                    git(project, "add", "nonregular")
                bases.append(commit(project, "-m", f"Independent {index}"))
            if shape == "sixty-four-nonregular":
                git(project, "rm", "nonregular")
            for index in range(base_count):
                (project / f"from-base-{index}.txt").write_text(f"merge base {index}\n")
            git(project, "add", *[f"from-base-{index}.txt" for index in range(base_count)])
            merged_tree = git(project, "write-tree").strip()
        else:
            (project / "from-a.txt").write_text("first merge base\n")
            git(project, "add", "from-a.txt")
            if shape == "nonregular":
                (project / "nonregular").symlink_to("from-a.txt")
                git(project, "add", "nonregular")
            first = commit(project, "-m", "First independent merge base")
            git(project, "reset", "--hard", "-q", base)
            (project / "from-b.txt").write_text("second merge base\n")
            git(project, "add", "from-b.txt")
            second = commit(project, "-m", "Second independent merge base")
            bases = [first, second]
            merged_tree = git(project, "merge-tree", "--write-tree", first, second).strip()

        def fork(parents, message):
            args = [flag for parent in parents for flag in ("-p", parent)]
            return git(project, "commit-tree", merged_tree, *args, "-m", message).strip()

        local_cross = fork(bases, "Local crisscross ancestor")
        peer_cross = fork(reversed(bases), "Peer crisscross ancestor")
        git(project, "reset", "--hard", "-q", local_cross)
        git(project, "push", "-q", str(bare), f"{peer_cross}:refs/heads/parity-main")
        git(scratch, "clone", "-q", "--branch", "parity-main", str(bare), str(peer))
        (project / "local-tip.txt").write_text("local after crisscross\n")
        (peer / "remote-tip.txt").write_text("remote after crisscross\n")
        git(project, "add", "local-tip.txt")
        git(peer, "add", "remote-tip.txt")
        if conflicting:
            (project / "shared.txt").write_text("local conflict")
            (peer / "shared.txt").write_text("remote conflict")
            (project / "binary.bin").write_bytes(b"local\0binary")
            (peer / "binary.bin").write_bytes(b"remote\0binary")
        local = commit(project, "-am", "Local tip")
        incoming = commit(peer, "-am", "Incoming tip")
        git(peer, "push", "-q", "origin", "parity-main")
        git(project, "fetch", "-q", str(bare), "parity-main")
        assert set(git(project, "merge-base", "--all", local, incoming).split()) == set(bases)
        tree_count = len(set(git(project, "rev-parse", *(f"{item}^{{tree}}" for item in bases)).split()))
        expected_trees = (1 if shape in base_limit_shapes else 2 if shape in shared_shapes else len(bases))
        assert tree_count == expected_trees
        options = {
            "GODOT_KOTLIN_VCS_SWITCH_WORKTREE_ROOT": str(project),
            "GODOT_KOTLIN_VCS_MERGE_WORKTREE_ROOT": str(project),
        }

        def action(case, plugin, expected, request=None, *, wide_root=None, deep_root=None):
            (project / "addons/probe/probe.gd").write_text(plugin)
            if request is not None:
                (project / "resolution.json").write_text(json.dumps(request))
            index = (project / ".git/index").read_bytes()
            grants = options.copy()
            if wide_root is not None:
                grants["GODOT_KOTLIN_VCS_WIDE_MERGE_BASES_ROOT"] = str(wide_root)
            if deep_root is not None:
                grants["GODOT_KOTLIN_VCS_DEEP_MERGE_BASES_ROOT"] = str(deep_root)
            result = run(engine, project, "--editor", write=True, remote_root=bare, launch_options=grants)
            results[f"{shape}-{case}"] = witness(result, expected, expected, allocations=2)
            results[f"{shape}-{case}"].update(merge_base_count=len(bases), distinct_base_trees=tree_count)
            assert not (project / ".git/MERGE_HEAD").exists()
            assert not list((project / ".git").glob("kotlin-merge-*"))
            if case != "apply":
                assert git(project, "rev-parse", "HEAD").strip() == local
                assert (project / ".git/index").read_bytes() == index
                assert git(project, "status", "--porcelain=v1", "--untracked-files=no") == ""
            return result

        merge_plugin = (WORKTREE_PULL.replace("pull_worktree_branch", "merge_worktree_branch")
                        .replace("VCS_WORKTREE_PULL", "VCS_WORKTREE_MERGE"))
        if shape in ("nonregular", "sixty-four-nonregular", "shared-128-nonregular",
                     "too-many-distinct-trees", *base_limit_shapes):
            wide_root = project if shape in ("too-many-wide-bases", "too-many-distinct-trees") else None
            deep_root = project if shape == "too-many-deep-bases" else None
            action("refused", merge_plugin, "VCS_WORKTREE_MERGE result=false", wide_root=wide_root, deep_root=deep_root)
            if shape == "too-many-distinct-trees":
                action("deep-refused", merge_plugin, "VCS_WORKTREE_MERGE result=false", deep_root=project)
            assert not (project / "remote-tip.txt").exists()
            assert git(project, "status", "--porcelain=v1", "--untracked-files=no") == ""
            continue
        if conflicting:
            wide_root = project if shape == "shared-256-conflict" else None
            if wide_root is not None:
                action("missing-grant-refused", RESOLUTION_PROBE, 'VCS_RESOLUTION {"ok":false}', {})
                action("wrong-root-refused", RESOLUTION_PROBE, 'VCS_RESOLUTION {"ok":false}', {}, wide_root=scratch)
            deep_root = project if shape == "shared-512-conflict" else None
            if deep_root is not None:
                action("missing-grant-refused", RESOLUTION_PROBE, 'VCS_RESOLUTION {"ok":false}', {})
                action("wrong-root-refused", RESOLUTION_PROBE, 'VCS_RESOLUTION {"ok":false}', {}, deep_root=scratch)
                action("legacy-wide-refused", RESOLUTION_PROBE, 'VCS_RESOLUTION {"ok":false}', {}, wide_root=project)
            grants = {"wide_root": wide_root, "deep_root": deep_root}
            preview = action("preview", RESOLUTION_PROBE, '"applied":false', {}, **grants)
            record = next(line for line in preview["output"].splitlines() if line.startswith("VCS_RESOLUTION "))
            response = json.loads(record.removeprefix("VCS_RESOLUTION "))
            assert response["local"] == local and response["incoming"] == incoming
            rows = {row["path"]: row for row in response["conflicts"]}
            assert set(rows) == {"binary.bin", "shared.txt"}
            assert not rows["binary.bin"]["can_edit"] and "merge_text" not in rows["binary.bin"]
            request = {"local": local, "incoming": incoming,
                       "choices": {"shared.txt": "theirs", "binary.bin": "ours"}}
            invalid = {**request, "choices": {**request["choices"], "binary.bin": {"text": "not a binary"}}}
            action("binary-text-refused", RESOLUTION_PROBE, 'VCS_RESOLUTION {"ok":false}', invalid, **grants)
            assert (project / "binary.bin").read_bytes() == b"local\0binary"
            action("apply", RESOLUTION_PROBE, 'VCS_RESOLUTION {"applied":true,"ok":true}', request, **grants)
            assert (project / "shared.txt").read_text() == "remote conflict"
            assert (project / "binary.bin").read_bytes() == b"local\0binary"
        else:
            action("apply", merge_plugin, "VCS_WORKTREE_MERGE result=true")
        assert git(project, "rev-parse", "HEAD^1", "HEAD^2").split() == [local, incoming]
        if base_count is not None:
            for index in range(base_count):
                assert (project / f"from-base-{index}.txt").read_text() == f"merge base {index}\n"
        elif shape in shared_conflicts:
            assert (project / "from-shared-base.txt").read_text() == "second distinct snapshot\n"
        else:
            assert (project / "from-a.txt").read_text() == "first merge base\n"
            assert (project / "from-b.txt").read_text() == "second merge base\n"
        assert (project / "local-tip.txt").read_text() == "local after crisscross\n"
        assert (project / "remote-tip.txt").read_text() == "remote after crisscross\n"
        assert git(project, "status", "--porcelain=v1", "--untracked-files=no") == ""
    return results


@contextmanager
def self_only_git_daemon(host, arguments, log):
    """Run stock upload-pack only for connections from this exact local address."""
    stop = threading.Event()
    family = socket.AF_INET6 if ":" in host else socket.AF_INET
    with socket.socket(family, socket.SOCK_STREAM) as listener, log.open("w") as output:
        if family == socket.AF_INET6:
            listener.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 1)
        listener.bind((host, 0))
        listener.listen(4)
        listener.settimeout(0.2)

        def serve_local():
            while not stop.is_set():
                try:
                    client, peer = listener.accept()
                except TimeoutError:
                    continue
                with client:
                    if peer[0] != host:
                        continue
                    try:
                        subprocess.run(arguments, stdin=client, stdout=client, stderr=output, timeout=10, check=False)
                    except subprocess.TimeoutExpired:
                        pass

        worker = threading.Thread(target=serve_local)
        worker.start()
        try:
            yield listener.getsockname()[1]
        finally:
            stop.set()
            worker.join(timeout=11)
            assert not worker.is_alive(), "local Git listener did not exit"


@contextmanager
def linked_daemon_source(scratch, bare, case, base, incoming, host, *, loopback_fixture=True, self_only=False):
    log = scratch / "linked-git-daemon.log"
    # Loopback controls deliberately offer receive-pack. Non-loopback fixtures never do.
    receive = "--enable=receive-pack" if loopback_fixture else "--disable=receive-pack"
    options = ["--verbose", f"--base-path={scratch}", "--export-all", receive, "--strict-paths", str(bare)]
    executable = ["/usr/bin/git", "daemon"]
    with ExitStack() as stack:
        if self_only:
            port = stack.enter_context(self_only_git_daemon(
                host, [*executable, "--inetd", "--log-destination=stderr", *options], log))
        else:
            port = free_port(host)
            command = [*executable, "--reuseaddr", f"--listen={host}", f"--port={port}", *options]
            stack.enter_context(serve(command, port, log, host))
        authority = f"[{host.replace('%', '%25')}]" if ":" in host else host
        url = f"git://{authority}:{port}/{bare.name}"
        if case == "fetch-nonnumeric-authority":
            url = f"git://localhost:{port}/{bare.name}"
        elif case == "fetch-noncanonical-ipv6":
            literal = ipaddress.IPv6Address(host).exploded.upper()
            url = f"git://[{literal}]:{port}/{bare.name}"
        key = "GODOT_KOTLIN_VCS_LINKED_GIT_REMOTE_COMMIT"
        grants = {"GODOT_KOTLIN_VCS_GIT_REMOTE_URL": url, key: incoming}
        if case == "fetch-no-commit-pin":
            del grants[key]
        elif case == "fetch-invalid-commit-pin":
            grants[key] = "0" * len(incoming)
        elif case == "fetch-wrong-hash-format":
            grants[key] = "a" * (64 if len(incoming) == 40 else 40)
        elif case == "fetch-wrong-commit-pin":
            grants[key] = base
        yield url, grants, log, ""


def check_linked_git_daemon_receive(engine, scratch, extension):
    ipv4, ipv6, scoped = [scratch / name for name in ("linked-git-ipv4", "linked-git-ipv6", "linked-git-scoped")]
    for directory in (ipv4, ipv6, scoped):
        directory.mkdir()

    def source(host):
        return lambda home, bare, case, base, incoming: linked_daemon_source(home, bare, case, base, incoming, host)

    chosen = {"fetch-first", "pull-first", "fetch-no-commit-pin", "fetch-wrong-commit-pin"}
    return {"ipv4": check_linked_receive(engine, ipv4, extension, daemon_source=source("127.0.0.1")),
            "ipv6": check_linked_receive(engine, ipv6, extension, daemon_source=source("::1"), cases=chosen),
            "scoped_ipv6": check_linked_receive(engine, scoped, extension, daemon_source=source("fe80::1%lo0"),
                                                 cases=chosen)}


def check_git_daemon(engine, scratch, extension, *, host="127.0.0.1"):
    scratch.mkdir(exist_ok=True)
    (scratch / "home").mkdir(exist_ok=True)
    project = initialize(scratch, extension, "git-daemon-client")
    bare = scratch / "daemon.git"
    git(scratch, "init", "--bare", "-q", str(bare))
    branch = "refs/heads/parity-main"
    git(project, "push", "-q", str(bare), f"{branch}:{branch}")
    original = git(project, "rev-parse", branch).strip()
    port = free_port(host)
    authority = f"[{host.replace('%', '%25')}]" if ":" in host else host
    url = f"git://{authority}:{port}/daemon.git"
    git(project, "config", "remote.transfer.url", url)
    valid = {"GODOT_KOTLIN_VCS_GIT_REMOTE_URL": url}
    result = {}
    # Push must refuse even when this disposable daemon permits receive-pack.
    cmd = ["/usr/bin/git", "daemon", "--reuseaddr", f"--listen={host}", f"--port={port}",
           f"--base-path={scratch}", "--export-all", "--enable=receive-pack", "--strict-paths", str(bare)]
    with serve(cmd, port, scratch / "git-daemon.log", host):
        result["missing-grant"] = transport_action(engine, project, "Fetch", "refused fetch:", {})
        if ":" in host:
            alternate = url.replace("fe80::1", "fe80:0:0:0:0:0:0:1") if "%" in host else url.replace("[::1]", "[0:0:0:0:0:0:0:1]")
            git(project, "config", "remote.transfer.url", alternate)
            result["alternate-address-refused"] = transport_action(engine, project, "Fetch", "refused fetch:", valid)
            assert git(project, "for-each-ref", "refs/remotes/transfer").strip() == ""
            git(project, "config", "remote.transfer.url", url)
        if "%" in host:
            for case, invalid in (("raw-zone-refused", url.replace("%25", "%")),
                                  ("unknown-interface-refused", url.replace("lo0", "gknotaniface"))):
                git(project, "config", "remote.transfer.url", invalid)
                result[case] = transport_action(engine, project, "Fetch", "refused fetch:",
                                                {"GODOT_KOTLIN_VCS_GIT_REMOTE_URL": invalid})
                assert git(project, "for-each-ref", "refs/remotes/transfer").strip() == ""
            git(project, "config", "remote.transfer.url", url)
        git(project, "config", "core.gitProxy", "/usr/bin/false")
        result["project-proxy-refused"] = transport_action(engine, project, "Fetch", "refused fetch:", valid)
        git(project, "config", "--unset", "core.gitProxy")
        result["fetch"] = transport_action(engine, project, "Fetch", "fetched authorized Git daemon branch", valid)
        tracking = "refs/remotes/transfer/parity-main"
        assert git(project, "rev-parse", tracking).strip() == original
        if ":" in host:
            peer = scratch / "daemon-peer"
            git(scratch, "clone", "-q", "--branch", "parity-main", str(bare), str(peer))
            incoming = commit(peer, "--allow-empty", "-m", "IPv6 same-tree fast-forward")
            git(peer, "push", "-q", "origin", "parity-main")
            contents = (project / "shared.txt").read_bytes()
            result["pull"] = transport_action(engine, project, "Pull", "pulled authorized same-tree fast-forward", valid)
            assert git(project, "rev-parse", branch).strip() == incoming
            assert git(project, "rev-parse", tracking).strip() == incoming
            assert (project / "shared.txt").read_bytes() == contents
            assert git(project, "status", "--porcelain", "--untracked-files=no").strip() == ""
            original = incoming
        (project / "shared.txt").write_text("must not upload")
        commit(project, "-am", "Do not push to daemon")
        result["push-refused"] = transport_action(engine, project, "Push", "refused push:", valid)
        assert git(bare, "rev-parse", branch).strip() == original
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence", type=Path, required=True)
    focusing = parser.add_mutually_exclusive_group()
    focusing.add_argument("--directory-split-only", action="store_true")
    focusing.add_argument("--linked-ssh-receive-only", action="store_true")
    focusing.add_argument("--linked-git-daemon-receive-only", action="store_true")
    focusing.add_argument("--linked-git-private-ipv4", type=ipaddress.IPv4Address,
                          help="run the read-only daemon fixture on this private IPv4 interface")
    focusing.add_argument("--linked-git-local-ipv6", type=ipaddress.IPv6Address,
                          help="run the self-only read-only Git fixture on an existing local IPv6 address")
    args = parser.parse_args()
    ipv4 = args.linked_git_private_ipv4
    ipv6 = args.linked_git_local_ipv6
    address = ipv4 or ipv6
    if ipv4 is not None and (not ipv4.is_private or ipv4.is_loopback or ipv4.is_unspecified
                             or ipv4.is_reserved or ipv4.is_multicast):
        parser.error("--linked-git-private-ipv4 requires a private non-loopback IPv4 interface")
    if ipv6 is not None and (ipv6.scope_id is not None or not any(
            ipv6 in ipaddress.IPv6Network(prefix) for prefix in ("fc00::/7", "2000::/3"))):
        parser.error("--linked-git-local-ipv6 requires a local unscoped unicast IPv6 address")
    extension = ROOT / "test-project/addons/godot-kotlin"
    with tempfile.TemporaryDirectory(prefix="godot-vcs-protocols-") as directory:
        scratch = Path(directory).resolve()
        (scratch / "home").mkdir()
        app = scratch / "Godot.app"
        shutil.copytree(ROOT / "tools/Godot.app", app, symlinks=True)
        (scratch / "_sc_").touch()
        engine = app / "Contents/MacOS/Godot"
        if args.linked_ssh_receive_only:
            results = check_linked_ssh_receive(engine, scratch, extension)
            library = extension / "bin/debug/libgodot_kotlin_binding.dylib"
            data = {"engine": EXPECTED_VERSION, "library_sha256": hashlib.sha256(library.read_bytes()).hexdigest(),
                    "linked_ssh_receive": results}
            args.evidence.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")
            print(f"VCS_LINKED_SSH_RECEIVE ipv4={len(results['ipv4'])} ipv6={len(results['ipv6'])} failures=0")
            return
        if address is not None or args.linked_git_daemon_receive_only:
            if address is None:
                results = check_linked_git_daemon_receive(engine, scratch, extension)
            else:
                def local_peer(home, bare, case, base, incoming):
                    return linked_daemon_source(home, bare, case, base, incoming, str(address),
                                               loopback_fixture=False, self_only=ipv6 is not None)

                chosen = {"fetch-first", "pull-first", "fetch-no-commit-pin", "fetch-invalid-commit-pin",
                          "fetch-wrong-commit-pin", "pull-different-tree", "push-refused"}
                if ipv6 is not None:
                    chosen.update(("fetch-nonnumeric-authority", "fetch-noncanonical-ipv6", "fetch-sha256"))
                family = "local_ipv6" if ipv6 is not None else "private_ipv4"
                results = {family: check_linked_receive(engine, scratch, extension, cases=chosen,
                                                        daemon_source=local_peer)}
            library = extension / "bin/debug/libgodot_kotlin_binding.dylib"
            data = {"engine": EXPECTED_VERSION, "library_sha256": hashlib.sha256(library.read_bytes()).hexdigest(),
                    "linked_git_daemon_receive": results}
            args.evidence.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")
            print("VCS_LINKED_GIT_DAEMON_RECEIVE " + " ".join(f"{family}={len(cases)}" for family, cases in results.items())
                  + " failures=0")
            return
        directory_splits = check_directory_rename_split(engine, scratch, extension)
        if args.directory_split_only:
            library = extension / "bin/debug/libgodot_kotlin_binding.dylib"
            data = {
                "engine": EXPECTED_VERSION,
                "library_sha256": hashlib.sha256(library.read_bytes()).hexdigest(),
                "directory_rename_splits": directory_splits,
            }
            args.evidence.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")
            print(f"VCS_DIRECTORY_RENAME_SPLIT_RESULT cases={len(directory_splits)} failures=0")
            return
        ssh, pull = check_ssh_and_pull(engine, scratch, extension)
        ssh_ipv6, _ = check_ssh_and_pull(engine, scratch / "ipv6-ssh", extension, address="::1")
        daemon = check_git_daemon(engine, scratch, extension)
        daemon.update({f"ipv6-{key}": value for key, value in
                       check_git_daemon(engine, scratch / "ipv6", extension, host="::1").items()})
        ssh_scoped_ipv6, _ = check_ssh_and_pull(engine, scratch / "scoped-ipv6-ssh", extension, address="fe80::1%lo0")
        daemon_scoped_ipv6 = check_git_daemon(engine, scratch / "scoped-ipv6-git", extension, host="fe80::1%lo0")
        merge = check_divergent_merge(engine, scratch, extension)
        resolution = check_conflict_resolution(engine, scratch, extension)
        line_endings = check_merge_line_endings(engine, scratch, extension)
        for control in ("\r", "\n"):
            resolution.update(check_conflict_resolution(engine, scratch, extension, refused_control=control))
        structural = check_rename_and_directory(engine, scratch, extension)
        overlaps = check_overlapping_structure(engine, scratch, extension)
        competing_renames = check_rename_delete_competing_addition(engine, scratch, extension)
        panel = check_merge_panel(engine, scratch, extension)
        crisscross = check_crisscross_merge(engine, scratch, extension)
        data = {
            "engine": EXPECTED_VERSION,
            "library_sha256": hashlib.sha256((extension / "bin/debug/libgodot_kotlin_binding.dylib").read_bytes()).hexdigest(),
            "ssh": ssh,
            "ssh_ipv6": ssh_ipv6,
            "ssh_scoped_ipv6": ssh_scoped_ipv6,
            "worktree_pull": pull,
            "git_daemon": daemon,
            "git_daemon_scoped_ipv6": daemon_scoped_ipv6,
            "divergent_merge": merge,
            "conflict_resolution": resolution,
            "merge_line_endings": line_endings,
            "structural_conflicts": structural,
            "overlapping_conflicts": overlaps,
            "directory_rename_splits": directory_splits,
            "rename_delete_competing_additions": competing_renames,
            "merge_panel": panel,
            "crisscross": crisscross,
        }
    args.evidence.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")
    print(f"VCS_PROTOCOLS_RESULT ssh={len(ssh)} ssh_ipv6={len(ssh_ipv6)} ssh_scoped_ipv6={len(ssh_scoped_ipv6)} git_daemon_scoped_ipv6={len(daemon_scoped_ipv6)} worktree_pull={len(pull)} git_daemon={len(daemon)} divergent_merge={len(merge)} conflict_resolution={len(resolution)} merge_line_endings={len(line_endings)} structural_conflicts={len(structural)} overlapping_conflicts={len(overlaps)} merge_panel=1 crisscross={len(crisscross)} failures=0")


if __name__ == "__main__":
    main()
