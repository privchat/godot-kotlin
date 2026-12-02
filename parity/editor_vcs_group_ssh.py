#!/usr/bin/env python3
"""Verify exact per-endpoint SSH host keys and identities in official group preflight."""
import argparse
from contextlib import ExitStack
import json
from pathlib import Path
import shutil
import tempfile

from editor_vcs import ROOT, SUBMODULE_PREFLIGHT_MENU_PROBE, git, prepare, run
from editor_vcs_advanced import linked_https_source
from editor_vcs_protocols import ssh_remote


SSH_GROUP = "GODOT_KOTLIN_VCS_SUBMODULE_SSH_REMOTE_URLS"
NETWORK_GROUP = "GODOT_KOTLIN_VCS_SUBMODULE_GIT_REMOTE_SOURCES"
AUTHOR = ("-c", "user.name=Parity Probe", "-c", "user.email=parity@example.invalid")
CASES = ("ready", "mixed-https", "missing-endpoint", "duplicate-endpoint", "legacy-conflict",
         "crossed-host-key", "crossed-identity", "wrong-advertised-pin")


def git_control(root, original, remotes, targets, transport_options):
    proof = []
    for index, (url, (branch, pinned), options) in enumerate(zip(remotes, targets, transport_options, strict=True)):
        repo = root / f"control-{index}"
        git(root, "init", "--bare", "--quiet", str(repo))
        advertisement = git(repo, *options, "ls-remote", "--exit-code", "--refs", "--", url, f"refs/heads/{branch}")
        assert advertisement == f"{pinned}\trefs/heads/{branch}\n"
        git(repo, *options, "fetch", "--quiet", "--no-tags", "--no-write-fetch-head", "--", url, pinned)
        git(repo, "merge-base", "--is-ancestor", original, pinned)
        git(repo, "rev-list", "--objects", "--quiet", "--missing=error", f"{pinned}^{{tree}}")
        proof.append({"branch": branch, "commit": pinned, "verified_exact_objects": True, "exit": 0})
    return proof


def verify_case(engine, extension, root, case):
    seed = root / "seed"
    seed.mkdir(parents=True)
    git(seed, "init", "-qb", "main")
    (seed / "asset.txt").write_bytes(b"before\0")
    git(seed, "add", "--", "asset.txt")
    git(seed, *AUTHOR, "commit", "-qm", "Initial checked-out tree")
    original = git(seed, "rev-parse", "HEAD").strip()

    source = root / "source"
    git(root, "clone", "-q", "--no-hardlinks", str(seed), str(source))
    targets = []
    for branch in ("first-pin", "second-pin"):
        git(source, "switch", "-qc", branch, original)
        (source / "asset.txt").write_bytes(f"incoming {branch}\0".encode())
        git(source, *AUTHOR, "commit", "-qam", f"Incoming {branch}")
        targets.append((branch, git(source, "rev-parse", "HEAD").strip()))

    project = root / "project"
    prepare(project, extension, False)
    git(project, "init", "-qb", "main")
    paths = ("first", "second")
    homes = []
    bare_repos = []
    for path, (branch, pinned), (other, _) in zip(paths, targets, reversed(targets), strict=True):
        git(project, "-c", "protocol.file.allow=always", "submodule", "add", "-q", str(seed), path)
        git(project, "update-index", "--cacheinfo", "160000", pinned, path)
        home = root / f"origin-{path}"
        home.mkdir()
        bare = home / "authorized.git"
        git(root, "clone", "--bare", "-q", "--no-hardlinks", str(source), str(bare))
        git(bare, "symbolic-ref", "HEAD", f"refs/heads/{branch}")
        git(bare, "update-ref", "-d", f"refs/heads/{other}")
        homes.append(home)
        bare_repos.append(bare)
    if case == "wrong-advertised-pin":
        git(bare_repos[1], "update-ref", "refs/heads/second-pin", original, targets[1][1])
    git(project, *AUTHOR, "commit", "-qm", "Record both exact Gitlinks")
    shutil.copytree(ROOT / "editor-addons/kotlin-buffer-diff", project / "addons/kotlin-buffer-diff")
    (project / "addons/probe/probe.gd").write_text(SUBMODULE_PREFLIGHT_MENU_PROBE)
    mixed = case == "mixed-https"
    ready = case == "ready" or mixed
    fixture = "group-ssh-" + case
    (project / "submodule-checkout.json").write_text(json.dumps({
        "case": fixture, "paths": paths, "expected": ready, "authorized": True,
    }))
    scratch = root / "private-probes"
    scratch.mkdir()
    repositories = (project, *(project / path for path in paths), *bare_repos)
    admins = [Path(git(repo, "rev-parse", "--absolute-git-dir").strip()) for repo in repositories]
    protected = [admin / name for admin in admins for name in ("HEAD", "index", "config", "FETCH_HEAD", "logs/HEAD")]
    protected += [project / path / "asset.txt" for path in paths]

    def snapshot():
        return (
            tuple((path.stat().st_ino, path.read_bytes()) if path.exists() else None for path in protected),
            tuple(git(repo, "for-each-ref", "--format=%(refname) %(objectname)") for repo in repositories),
            tuple(git(repo, "cat-file", "--batch-all-objects", "--batch-check=%(objectname)").splitlines() for repo in repositories),
        )

    with ExitStack() as transports:
        pin_rows = []
        urls = []
        control_options = []
        commands = []
        for home, bare, host in zip(homes[:1] if mixed else homes, bare_repos[:1] if mixed else bare_repos,
                                    ("127.0.0.1",) if mixed else ("127.0.0.1", "::1"), strict=True):
            log = home / "ssh-commands"
            url, known, _, identity, _ = transports.enter_context(ssh_remote(home, bare, host, upload_log=log))
            urls.append(url)
            pin_rows.append((url, str(known), str(identity)))
            control_options.append(("-c", f"core.sshCommand=/usr/bin/ssh -F /dev/null -oBatchMode=yes "
                f"-oStrictHostKeyChecking=yes -oUserKnownHostsFile={known} -oGlobalKnownHostsFile=/dev/null "
                f"-oIdentitiesOnly=yes -oIdentityAgent=none -i {identity}", "-c", "ssh.variant=ssh"))
            commands.append(log)
        https_requests = []
        https_grants = {}
        if mixed:
            url, https_grants, https_requests, _ = transports.enter_context(linked_https_source(homes[1], host="::1"))
            urls.append(url)
            control_options.append(("-c", "http.sslVerify=true", "-c", "http.followRedirects=false",
                "-c", "credential.helper=", "-c", "credential.useHttpPath=true",
                "-c", f"http.sslCAInfo={https_grants['GODOT_KOTLIN_VCS_HTTPS_CA_FILE']}",
                "-c", f"credential.{url}.helper={https_grants['GODOT_KOTLIN_VCS_HTTPS_HELPER']}"))
        proof = git_control(root, original, urls, targets, control_options) if ready else []
        if proof:
            print("VCS_GROUP_SSH_NATIVE " + json.dumps(proof), flush=True)
        for log in commands:
            if ready:
                assert log.read_text().splitlines() == ["upload-pack", "upload-pack"], case
            log.unlink(missing_ok=True)
        https_requests.clear()
        for path, url in zip(paths, urls, strict=True):
            git(project, "config", "--local", f"submodule.{path}.url", url)
        options = dict(https_grants, GODOT_KOTLIN_VCS_SWITCH_WORKTREE_ROOT=str(project), TMPDIR=str(scratch))
        if case == "missing-endpoint":
            pin_rows.pop()
        elif case == "duplicate-endpoint":
            pin_rows.append(pin_rows[0])
        elif case == "legacy-conflict":
            options["GODOT_KOTLIN_VCS_SSH_IDENTITY"] = pin_rows[0][2]
        elif case == "crossed-host-key":
            pin_rows[1] = (pin_rows[1][0], pin_rows[0][1], pin_rows[1][2])
        elif case == "crossed-identity":
            pin_rows[1] = (pin_rows[1][0], pin_rows[1][1], pin_rows[0][2])
        options[SSH_GROUP] = "\n".join("\t".join(row) for row in pin_rows)
        options[NETWORK_GROUP] = "\n".join(f"{url}\t{branch}\t{commit}" for url, (branch, commit) in zip(urls, targets, strict=True))
        before = snapshot()
        assert all(pinned not in objects for (_, pinned), objects in zip(targets, before[2][1:3], strict=True)), case
        try:
            result = run(engine, project, "--editor", write=True, launch_options=options, timeout=65)
        finally:
            assert snapshot() == before and not any(scratch.iterdir()), case
        marker = f"VCS_SUBMODULE_PREFLIGHT_MENU case={fixture} ready={str(ready).lower()} cancelled=false result=true cleanup=true"
        assert marker in result["output"] and "ERROR:" not in result["output"], case
        ssh_commands = [path.read_text().splitlines() if path.exists() else [] for path in commands]
        assert all(set(rows) <= {"upload-pack"} for rows in ssh_commands), case
        if ready:
            assert all(len(rows) == 2 for rows in ssh_commands), case
            if mixed:
                assert ("authenticated", "GET") in https_requests and ("authenticated", "POST") in https_requests, case
        elif case in ("missing-endpoint", "duplicate-endpoint", "legacy-conflict"):
            assert not any(ssh_commands), case
        else:
            assert len(ssh_commands[0]) == 2 and len(ssh_commands[1]) == int(case == "wrong-advertised-pin"), case
    return {"exit": result["exit"], "ready": ready, "ssh_commands": ssh_commands, "https_requests": https_requests,
            "git_control": proof, "git_unchanged": True, "private_probes_removed": True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--godot-app", type=Path, default=ROOT / "tools/Godot.app")
    parser.add_argument("--extension-dir", type=Path, default=ROOT / "test-project/addons/godot-kotlin")
    parser.add_argument("--case", choices=CASES)
    parser.add_argument("--evidence", type=Path)
    args = parser.parse_args()
    engine = args.godot_app.resolve() / "Contents/MacOS/Godot"
    assert engine.is_file()
    with tempfile.TemporaryDirectory(prefix="godot-group-ssh-") as directory:
        results = {}
        for case in (args.case,) if args.case else CASES:
            results[case] = verify_case(engine, args.extension_dir.resolve(), Path(directory).resolve() / case, case)
            print(f"VCS_SUBMODULE_GROUP_SSH case={case} ready={str(results[case]['ready']).lower()} preserved=true", flush=True)
    if args.evidence:
        args.evidence.write_text(json.dumps(results, indent=2) + "\n")


if __name__ == "__main__":
    main()
