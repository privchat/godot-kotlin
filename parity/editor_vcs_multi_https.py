#!/usr/bin/env python3
"""Official editor proof for a group with two independent HTTPS Git endpoints."""
import argparse
from contextlib import ExitStack
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
from urllib.parse import urlsplit

from editor_vcs import ROOT, SUBMODULE_PREFLIGHT_MENU_PROBE, git, prepare, run
from editor_vcs_advanced import https_connect_proxy, linked_https_source, socks_proxy, tls_server_identity


CA = "GODOT_KOTLIN_VCS_HTTPS_CA_FILE"
HELPER = "GODOT_KOTLIN_VCS_HTTPS_HELPER"
URL = "GODOT_KOTLIN_VCS_HTTPS_REMOTE_URL"
HTTPS_GROUP = "GODOT_KOTLIN_VCS_SUBMODULE_HTTPS_REMOTE_URLS"
NETWORK_GROUP = "GODOT_KOTLIN_VCS_SUBMODULE_GIT_REMOTE_SOURCES"
AUTHOR = ("-c", "user.name=Parity Probe", "-c", "user.email=parity@example.invalid")
CASES = ("ready", "ungranted-url", "duplicate-url", "legacy-conflict", "wrong-helper",
         "untrusted-endpoint", "redirect", "wrong-branch")


PROXY_CASES = ("proxy-ready", "proxy-direct-mixed", "proxy-crossed", "proxy-global-conflict",
               "proxy-auth-conflict", "proxy-invalid-authority", "proxy-invalid-port",
               "proxy-untrusted-endpoint", "proxy-missing-origin-helper")
SOCKS_CASES = ("socks-remote-ready", "socks-local-and-remote", "socks-direct-mixed", "socks-crossed",
               "socks-embedded-auth", "socks-untrusted-endpoint")
CA_CASES = ("ca-ready", "ca-mixed-proxy", "ca-shared-bundle", "ca-crossed", "ca-global-conflict",
            "ca-noncanonical", "ca-missing-file")
TLS_PROXY_CASES = ("tls-proxy-ready", "tls-proxy-mixed-direct", "tls-proxy-crossed-ca",
                   "tls-proxy-crossed-origin-ca", "tls-proxy-no-ca", "tls-proxy-global-ca",
                   "tls-proxy-same-authority", "tls-proxy-auth-required", "tls-proxy-wrong-origin-helper")
PROXY = "GODOT_KOTLIN_VCS_HTTPS_PROXY"


def control(scratch, urls, grants, proxies, ca_files, proxy_ca_files, original, targets):
    """Real Git independently authenticates each origin and fetches its pinned branch."""
    proof = []
    for index, (url, (branch, pinned)) in enumerate(zip(urls, targets, strict=True)):
        repo = scratch / f"control-{index}"
        git(scratch, "init", "--bare", "--quiet", str(repo))
        options = ("-c", "http.sslVerify=true", "-c", f"http.sslCAInfo={ca_files[index]}",
                   "-c", "http.followRedirects=false", "-c", f"http.proxy={proxies[index] or ''}",
                   "-c", "credential.helper=",
                   "-c", f"credential.{url}.helper={grants[index][HELPER]}", "-c", "credential.useHttpPath=true")
        if proxy_ca_files[index]:
            options += ("-c", "http.proxySSLVerify=true", "-c", f"http.proxySSLCAInfo={proxy_ca_files[index]}")
        remote = git(repo, *options, "ls-remote", "--exit-code", "--refs", "--", url, f"refs/heads/{branch}").strip()
        assert remote == f"{pinned}\trefs/heads/{branch}"
        git(repo, *options, "fetch", "--quiet", "--no-tags", "--no-write-fetch-head", "--", url, pinned)
        git(repo, "merge-base", "--is-ancestor", original, pinned)
        git(repo, "rev-list", "--objects", "--quiet", "--missing=error", f"{pinned}^{{tree}}")
        proof.append({"branch": branch, "commit": pinned, "verified_exact_objects": True, "exit": 0})
    return proof


def verify_case(engine, root, extension, case):
    seed = root / "seed"
    seed.mkdir(parents=True)
    git(seed, "init", "-qb", "main")
    (seed / "asset.txt").write_bytes(b"before\0")
    git(seed, "add", "--", "asset.txt")
    git(seed, *AUTHOR, "commit", "-qm", "Original")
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
    for path, (branch, pinned), (other, _) in zip(paths, targets, reversed(targets), strict=True):
        git(project, "-c", "protocol.file.allow=always", "submodule", "add", "-q", str(seed), path)
        git(project, "update-index", "--cacheinfo", "160000", pinned, path)
        home = root / f"server-{path}"
        home.mkdir()
        bare = home / "authorized.git"
        git(root, "clone", "--bare", "-q", "--no-hardlinks", str(source), str(bare))
        git(bare, "symbolic-ref", "HEAD", f"refs/heads/{branch}")
        git(bare, "update-ref", "-d", f"refs/heads/{other}")
        homes.append(home)
    git(project, *AUTHOR, "commit", "-qm", "Record exact Gitlinks")
    shutil.copytree(ROOT / "editor-addons/kotlin-buffer-diff", project / "addons/kotlin-buffer-diff")
    (project / "addons/probe/probe.gd").write_text(SUBMODULE_PREFLIGHT_MENU_PROBE)
    ready = case in ("ready", "proxy-ready", "proxy-direct-mixed", "socks-remote-ready",
                     "socks-local-and-remote", "socks-direct-mixed", "ca-ready", "ca-mixed-proxy",
                     "tls-proxy-ready", "tls-proxy-mixed-direct")
    socks_case = case in SOCKS_CASES
    ca_case = case in CA_CASES
    tls_proxy_case = case in TLS_PROXY_CASES
    proxy_case = socks_case or tls_proxy_case or case in PROXY_CASES or case == "ca-mixed-proxy"
    fixture = "multi-https-" + case
    (project / "submodule-checkout.json").write_text(json.dumps({
        "case": fixture, "paths": paths, "expected": ready, "authorized": True,
    }))
    private_probes = root / "private-probes"
    private_probes.mkdir()
    repositories = (project, *(project / path for path in paths), *(home / "authorized.git" for home in homes))
    admins = [Path(git(repo, "rev-parse", "--absolute-git-dir").strip()) for repo in repositories]
    protected = [admin / name for admin in admins for name in ("HEAD", "index", "config", "FETCH_HEAD", "logs/HEAD")]
    protected += [project / path / "asset.txt" for path in paths]

    def snapshot():
        metadata = tuple((path.stat().st_ino, path.read_bytes()) if path.exists() else None for path in protected)
        refs = tuple(git(repo, "for-each-ref", "--format=%(refname) %(objectname)") for repo in repositories)
        objects = tuple(git(repo, "cat-file", "--batch-all-objects", "--batch-check=%(objectname)").splitlines()
                        for repo in repositories)
        return metadata, refs, objects

    with ExitStack() as stack:
        addresses = ("127.0.0.1", "127.0.0.1") if ca_case else ("127.0.0.1", "::1")
        first, second = (stack.enter_context(linked_https_source(home, host=host))
                         for home, host in zip(homes, addresses, strict=True))
        urls = [first[0], second[0]]
        grants = [first[1], second[1]]
        requests = (first[2], second[2])
        assert urls[0].split("/")[2] != urls[1].split("/")[2]
        certificates = [Path(grant[CA]).read_bytes() for grant in grants]
        if ca_case:
            subjects = [subprocess.check_output(["/usr/bin/openssl", "x509", "-in", grant[CA], "-noout", "-subject"])
                        for grant in grants]
            assert subjects[0] == subjects[1] and certificates[0] != certificates[1], case
        bundle = root / "bundle.pem"
        bundle.write_bytes(b"".join(certificates))
        proxy_requests = [[], []]
        proxy_connections = [[], []]
        proxy_headers = [[], []]
        proxy_ca_files = [None, None]
        proxies = [None, None]
        if tls_proxy_case:
            for index, (origin, host) in enumerate(zip(urls, addresses, strict=True)):
                if index == 0 and case == "tls-proxy-mixed-direct":
                    continue
                proxy_home = root / f"proxy-{index}"
                proxy_home.mkdir()
                proxy_ca, key = tls_server_identity(proxy_home, host, f"IP:{host}")
                auth_required = index == 1 and case == "tls-proxy-auth-required"
                authenticate = (lambda _header, _target: False) if auth_required else None
                proxies[index], proxy_requests[index] = stack.enter_context(https_connect_proxy(
                    origin, certificate=proxy_ca, key=key, authenticate=authenticate,
                    challenge='Basic realm="Fixture proxy"', header_presence=proxy_headers[index]))
                proxy_ca_files[index] = str(proxy_ca)
        elif socks_case:
            local_resolution = case == "socks-local-and-remote"
            direct_second = case == "socks-direct-mixed"
            for index, origin in enumerate(urls):
                if index == 1 and direct_second:
                    continue
                remote_resolution = not (local_resolution and index == 0)
                proxy, trace, connections = stack.enter_context(socks_proxy(origin, resolve_at_proxy=remote_resolution))
                proxies[index] = proxy
                proxy_requests[index] = trace
                proxy_connections[index] = connections
                if remote_resolution:
                    target = urlsplit(origin)
                    urls[index] = f"https://godot-origin.invalid:{target.port}{target.path}"
        elif case == "ca-mixed-proxy":
            proxies[1], proxy_requests[1] = stack.enter_context(https_connect_proxy(urls[1]))
        elif proxy_case:
            proxy_routes = [stack.enter_context(https_connect_proxy(url)) for url in urls]
            proxies = [item[0] for item in proxy_routes]
            proxy_requests = tuple(item[1] for item in proxy_routes)
            if case == "proxy-direct-mixed":
                proxies[1] = None
        ca_files = [grant[CA] for grant in grants] if ca_case or tls_proxy_case else [str(bundle)] * len(urls)
        git_control = control(root, urls, grants, proxies, ca_files, proxy_ca_files, original, targets) if ready else []
        if git_control:
            if proxy_case:
                for index, proxy in enumerate(proxies):
                    assert bool(proxy_requests[index]) == bool(proxy), case
            print("VCS_MULTI_HTTPS_NATIVE " + json.dumps(git_control), flush=True)
        assert all(not any(headers) for rows in proxy_headers for headers in rows), case
        for request_log in (*requests, *proxy_requests, *proxy_connections, *proxy_headers):
            request_log.clear()
        if case == "redirect":
            urls[1] = urls[1].replace("/authorized.git", "/redirect.git")
        for path, url in zip(paths, urls, strict=True):
            git(project, "config", "--local", f"submodule.{path}.url", url)
        options = {
            CA: grants[0][CA] if case.endswith("untrusted-endpoint") else str(bundle),
            "GODOT_KOTLIN_VCS_SWITCH_WORKTREE_ROOT": str(project),
            "TMPDIR": str(private_probes),
        }
        entries = [f"{url}\t{grant[HELPER]}" for url, grant in zip(urls, grants, strict=True)]
        if proxy_case:
            if case in ("proxy-crossed", "socks-crossed"):
                proxies[1] = proxies[0]
            elif case == "proxy-invalid-authority":
                proxies[1] = "http://proxy.invalid:3128"
            elif case == "proxy-invalid-port":
                proxies[1] = "http://[::1]:0"
            elif case == "socks-embedded-auth":
                proxies[1] = proxies[1].replace("socks5h://", "socks5h://placeholder@")
            elif case == "proxy-missing-origin-helper":
                entries[1] = urls[1] + "\t"
            elif case == "proxy-global-conflict":
                options[PROXY] = proxies[0]
            elif case == "proxy-auth-conflict":
                options[PROXY + "_USER"] = "parity"
            entries = [f"{row}\t{proxy}" if proxy else row for row, proxy in zip(entries, proxies, strict=True)]
        if case == "ungranted-url":
            entries.pop()
        elif case == "duplicate-url":
            entries.append(entries[0])
        elif case == "legacy-conflict":
            options[URL] = urls[0]
        elif case == "wrong-helper":
            entries[1] = f"{urls[1]}\t{grants[0][HELPER]}"
        if ca_case and case != "ca-shared-bundle":
            if case != "ca-global-conflict":
                options.pop(CA)
            if case == "ca-crossed":
                ca_files[1] = ca_files[0]
            elif case == "ca-noncanonical":
                alias = root / "ca-alias.pem"
                alias.symlink_to(ca_files[1])
                ca_files[1] = str(alias)
            elif case == "ca-missing-file":
                ca_files[1] = str(root / "missing.pem")
            entries = [f"{url}\t{grant[HELPER]}\t{proxy or ''}\t{ca}" for url, grant, proxy, ca in
                       zip(urls, grants, proxies, ca_files, strict=True)]
        if tls_proxy_case:
            options.pop(CA)
            if case == "tls-proxy-crossed-ca":
                proxy_ca_files[1] = proxy_ca_files[0]
            elif case == "tls-proxy-crossed-origin-ca":
                ca_files[1] = ca_files[0]
            elif case == "tls-proxy-global-ca":
                options[PROXY + "_CA_FILE"] = proxy_ca_files[0]
            elif case == "tls-proxy-no-ca":
                proxy_ca_files[1] = None
            elif case == "tls-proxy-same-authority":
                proxies[1] = urls[1].removesuffix("/authorized.git")
            helpers = [grant[HELPER] for grant in grants]
            if case == "tls-proxy-wrong-origin-helper":
                helpers[1] = helpers[0]
            entries = ["\t".join((url, helper, proxy or "", ca, *([proxy_ca] if proxy_ca else [])))
                       for url, helper, proxy, ca, proxy_ca in zip(urls, helpers, proxies, ca_files, proxy_ca_files, strict=True)]
        options[HTTPS_GROUP] = "\n".join(entries)
        pins = [f"{url}\t{branch}\t{pinned}" for url, (branch, pinned) in zip(urls, targets, strict=True)]
        if case == "wrong-branch":
            pins[1] = pins[1].replace("second-pin", "first-pin")
        options[NETWORK_GROUP] = "\n".join(pins)
        before = snapshot()
        assert all(pinned not in objects for (_, pinned), objects in zip(targets, before[2][1:3], strict=True)), case
        try:
            result = run(engine, project, "--editor", write=True, launch_options=options, timeout=65)
        finally:
            assert snapshot() == before and not any(private_probes.iterdir()), case
        assert all(server[3] not in result["output"] for server in (first, second)), case
        marker = f"VCS_SUBMODULE_PREFLIGHT_MENU case={fixture} ready={str(ready).lower()} cancelled=false result=true cleanup=true"
        assert marker in result["output"] and "ERROR:" not in result["output"], case
        authorities = [url.split("/")[2] for url in urls]
        expected_peers = [(urlsplit(url).hostname, urlsplit(url).port) for url in urls] if socks_case else authorities
        if ready:
            assert all(("authenticated", "GET") in log and ("authenticated", "POST") in log for log in requests), case
            if proxy_case:
                for rows, proxy, peer in zip(proxy_requests, proxies, expected_peers, strict=True):
                    assert set(rows) == ({peer} if proxy else set()), case
        elif case in ("proxy-global-conflict", "proxy-auth-conflict", "proxy-invalid-authority",
                      "proxy-invalid-port", "socks-embedded-auth", "ca-global-conflict",
                      "ca-noncanonical", "ca-missing-file"):
            assert not any(requests) and not any(proxy_requests) and not any(proxy_connections), case
        elif case in ("proxy-crossed", "socks-crossed"):
            assert set(proxy_requests[0]) == set(expected_peers) and not proxy_requests[1], case
            assert requests[0] and not requests[1], case
        elif case in ("proxy-untrusted-endpoint", "socks-untrusted-endpoint"):
            assert all(set(rows) == {peer} for rows, peer in zip(proxy_requests, expected_peers, strict=True)), case
            assert requests[0] and not requests[1], case
        elif case == "proxy-missing-origin-helper":
            assert all(set(rows) == {authority} for rows, authority in zip(proxy_requests, authorities, strict=True)), case
            assert requests[1] and all(state == "authentication_required" for state, _ in requests[1]), case
        elif case in ("ungranted-url", "duplicate-url", "legacy-conflict"):
            assert not any(requests), case
        elif case == "wrong-helper":
            assert requests[1] and all(state == "authentication_required" for state, _ in requests[1]), case
        elif case in ("untrusted-endpoint", "ca-crossed"):
            assert requests[0] and not requests[1], case
        elif case == "ca-shared-bundle":
            assert not requests[1], case
        elif case == "tls-proxy-crossed-ca":
            assert requests[0] and not requests[1] and set(proxy_requests[0]) == {authorities[0]} and not proxy_requests[1], case
        elif case in ("tls-proxy-crossed-origin-ca", "tls-proxy-auth-required", "tls-proxy-wrong-origin-helper"):
            assert all(set(rows) == {authority} for rows, authority in zip(proxy_requests, authorities, strict=True)), case
            if case == "tls-proxy-wrong-origin-helper":
                assert requests[1] and all(state == "authentication_required" for state, _ in requests[1]), case
            else:
                assert not requests[1], case
        elif case in ("tls-proxy-no-ca", "tls-proxy-global-ca", "tls-proxy-same-authority"):
            assert not any(requests) and not any(proxy_requests), case
        elif case == "redirect":
            assert requests[1] == [("redirect", "GET")], case
        else:
            assert ("authenticated", "GET") in requests[1], case

        assert all(not any(headers) for rows in proxy_headers for headers in rows), case

    return {"exit": result["exit"], "ready": ready, "distinct_authorities": 2,
            "git_control": git_control, "https_requests": requests,
            **({"proxy_connects": proxy_requests, "origin_authorities": authorities, "proxy_expected_peers": expected_peers}
               if proxy_case else {}),
            **({"proxy_connection_counts": list(map(len, proxy_connections))} if socks_case else {}),
            **({"same_certificate_subject": True, "per_endpoint_ca_granted": case != "ca-shared-bundle"}
               if ca_case else {}),
            **({"proxy_tls": True, "proxy_headers_present": proxy_headers} if tls_proxy_case else {}),
            "git_unchanged": True, "private_probes_removed": True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--godot-app", type=Path, default=ROOT / "tools/Godot.app")
    parser.add_argument("--extension-dir", type=Path, default=ROOT / "test-project/addons/godot-kotlin")
    selected = parser.add_mutually_exclusive_group()
    selected.add_argument("--case", choices=(*CASES, *PROXY_CASES, *SOCKS_CASES, *CA_CASES, *TLS_PROXY_CASES))
    selected.add_argument("--proxy-cases", action="store_true")
    selected.add_argument("--socks-cases", action="store_true")
    selected.add_argument("--ca-cases", action="store_true")
    selected.add_argument("--tls-proxy-cases", action="store_true")
    parser.add_argument("--evidence", type=Path)
    args = parser.parse_args()
    engine = args.godot_app.resolve() / "Contents/MacOS/Godot"
    assert engine.is_file()
    with tempfile.TemporaryDirectory(prefix="godot-group-https-") as scratch:
        results = {}
        cases = (TLS_PROXY_CASES if args.tls_proxy_cases else CA_CASES if args.ca_cases else
                 SOCKS_CASES if args.socks_cases else PROXY_CASES if args.proxy_cases else CASES)
        for case in (args.case,) if args.case else cases:
            results[case] = verify_case(engine, Path(scratch).resolve() / case, args.extension_dir.resolve(), case)
            print(f"VCS_SUBMODULE_MULTI_HTTPS case={case} ready={str(results[case]['ready']).lower()} preserved=true", flush=True)
    if args.evidence:
        args.evidence.write_text(json.dumps(results, indent=2) + "\n")


if __name__ == "__main__":
    main()
