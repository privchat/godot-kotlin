#!/usr/bin/env python3
"""Verify exact, self-only private IPv4 daemon endpoints in official group preflight."""
import argparse
from contextlib import ExitStack
import ipaddress
import json
from pathlib import Path
import shutil
import tempfile

from editor_vcs import ROOT, SUBMODULE_PREFLIGHT_MENU_PROBE, git, prepare, run
from editor_vcs_protocols import linked_daemon_source


PRIVATE_GROUP = "GODOT_KOTLIN_VCS_SUBMODULE_PRIVATE_GIT_REMOTE_URLS"
NETWORK_GROUP = "GODOT_KOTLIN_VCS_SUBMODULE_GIT_REMOTE_SOURCES"
AUTHOR = ("-c", "user.name=Parity Probe", "-c", "user.email=parity@example.invalid")
CASES = ("ready", "mixed-loopback", "missing-endpoint", "duplicate-endpoint", "legacy-conflict", "changed-url",
         "noncanonical-address", "wrong-advertised-pin")


def private_ipv4(text):
    try:
        address = ipaddress.IPv4Address(text)
    except ipaddress.AddressValueError as error:
        raise argparse.ArgumentTypeError("use a canonical private IPv4 address configured on this Mac") from error
    ranges = ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")
    if not any(address in ipaddress.IPv4Network(network) for network in ranges):
        raise argparse.ArgumentTypeError("use this Mac's address from the RFC 1918 IPv4 ranges")
    return str(address)


def git_control(root, original, remotes, targets):
    proof = []
    for index, (url, (branch, pinned)) in enumerate(zip(remotes, targets, strict=True)):
        repo = root / f"control-{index}"
        git(root, "init", "--bare", "--quiet", str(repo))
        advertisement = git(repo, "ls-remote", "--exit-code", "--refs", "--", url, f"refs/heads/{branch}")
        assert advertisement == f"{pinned}\trefs/heads/{branch}\n"
        git(repo, "fetch", "--quiet", "--no-tags", "--no-write-fetch-head", "--", url, pinned)
        git(repo, "merge-base", "--is-ancestor", original, pinned)
        git(repo, "rev-list", "--objects", "--quiet", "--missing=error", f"{pinned}^{{tree}}")
        proof.append({"branch": branch, "commit": pinned, "verified_exact_objects": True, "exit": 0})
    return proof


def verify_case(engine, extension, root, case, private_host):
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
    mixed = case == "mixed-loopback"
    ready = case == "ready" or mixed
    fixture = "group-private-daemon-" + case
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
        urls = []
        contacts = []
        hosts = ("127.0.0.1", private_host) if mixed else (private_host, private_host)
        for home, bare, host, (_, pinned) in zip(homes, bare_repos, hosts, targets, strict=True):
            url, _, log, _ = transports.enter_context(
                linked_daemon_source(home, bare, case, original, pinned, host, loopback_fixture=False, self_only=True))
            urls.append(url)
            contacts.append(log)
        assert len(set(urls)) == 2
        proof = git_control(root, original, urls, targets) if ready else []
        if proof:
            print("VCS_GROUP_PRIVATE_DAEMON_NATIVE " + json.dumps(proof), flush=True)
        prior_logs = [log.read_text() for log in contacts]
        if ready:
            assert all(data.count("Request upload-pack") == 2 for data in prior_logs), case
        pins = urls.copy()
        grants = [url for url, host in zip(urls, hosts, strict=True) if host == private_host]
        options = dict(GODOT_KOTLIN_VCS_SWITCH_WORKTREE_ROOT=str(project), TMPDIR=str(scratch))
        if case == "missing-endpoint":
            grants.pop()
        elif case == "duplicate-endpoint":
            grants.append(grants[0])
        elif case == "legacy-conflict":
            options["GODOT_KOTLIN_VCS_GIT_REMOTE_URL"] = urls[0]
        elif case == "changed-url":
            urls[1] += "-ungranted"
        elif case == "noncanonical-address":
            urls[1] = urls[1].replace(private_host, "0" + private_host)
            pins[1] = grants[1] = urls[1]
        for path, url in zip(paths, urls, strict=True):
            git(project, "config", "--local", f"submodule.{path}.url", url)
        options[PRIVATE_GROUP] = "\n".join(grants)
        options[NETWORK_GROUP] = "\n".join(
            f"{url}\t{branch}\t{commit}" for url, (branch, commit) in zip(pins, targets, strict=True))
        before = snapshot()
        assert all(pinned not in objects for (_, pinned), objects in zip(targets, before[2][1:3], strict=True)), case
        try:
            result = run(engine, project, "--editor", write=True, launch_options=options, timeout=65)
        finally:
            assert snapshot() == before and not any(scratch.iterdir()), case
        marker = f"VCS_SUBMODULE_PREFLIGHT_MENU case={fixture} ready={str(ready).lower()} cancelled=false result=true cleanup=true"
        assert marker in result["output"] and "ERROR:" not in result["output"], case
        after_logs = [log.read_text() for log in contacts]
        assert all(after.startswith(prior) for after, prior in zip(after_logs, prior_logs, strict=True)), case
        traces = [after[len(prior):] for after, prior in zip(after_logs, prior_logs, strict=True)]
        calls = [trace.count("Request upload-pack") for trace in traces]
        assert all("Request receive-pack" not in trace for trace in traces), case
        if ready:
            assert calls == [2, 2], case
        elif case in ("missing-endpoint", "duplicate-endpoint", "legacy-conflict", "noncanonical-address"):
            assert calls == [0, 0], case
        else:
            assert calls == [2, int(case == "wrong-advertised-pin")], case
    return {"exit": result["exit"], "ready": ready, "upload_pack_calls": calls,
            "endpoint_profiles": ["private-ipv4" if host == private_host else "loopback-ipv4" for host in hosts],
            "git_control": proof, "git_unchanged": True, "private_probes_removed": True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--godot-app", type=Path, default=ROOT / "tools/Godot.app")
    parser.add_argument("--extension-dir", type=Path, default=ROOT / "test-project/addons/godot-kotlin")
    parser.add_argument("--private-host", type=private_ipv4, required=True)
    parser.add_argument("--case", choices=CASES)
    parser.add_argument("--evidence", type=Path)
    args = parser.parse_args()
    engine = args.godot_app.resolve() / "Contents/MacOS/Godot"
    assert engine.is_file()
    with tempfile.TemporaryDirectory(prefix="godot-group-private-daemon-") as directory:
        results = {}
        for case in (args.case,) if args.case else CASES:
            results[case] = verify_case(engine, args.extension_dir.resolve(), Path(directory).resolve() / case, case, args.private_host)
            print(f"VCS_SUBMODULE_GROUP_PRIVATE_DAEMON case={case} ready={str(results[case]['ready']).lower()} preserved=true", flush=True)
    if args.evidence:
        args.evidence.write_text(json.dumps(results, indent=2) + "\n")


if __name__ == "__main__":
    main()
