#!/usr/bin/env python3
"""Official editor proof for a group with two independent HTTPS Git endpoints."""
import argparse
import base64
from contextlib import ExitStack
import json
import os
from pathlib import Path
import secrets
from shlex import quote
import shutil
import subprocess
import tempfile
from urllib.parse import urlsplit

from editor_vcs import ROOT, SUBMODULE_PREFLIGHT_MENU_PROBE, git, prepare, run
from editor_vcs_advanced import (digest_proxy_auth, https_connect_proxy, linked_https_source,
                                 socks_proxy, tls_server_identity)


CA = "GODOT_KOTLIN_VCS_HTTPS_CA_FILE"
HELPER = "GODOT_KOTLIN_VCS_HTTPS_HELPER"
URL = "GODOT_KOTLIN_VCS_HTTPS_REMOTE_URL"
HTTPS_GROUP = "GODOT_KOTLIN_VCS_SUBMODULE_HTTPS_REMOTE_URLS"
NETWORK_GROUP = "GODOT_KOTLIN_VCS_SUBMODULE_GIT_REMOTE_SOURCES"
AUTHOR = ("-c", "user.name=Parity Probe", "-c", "user.email=parity@example.invalid")
CASES = ("ready", "encoded-ready", "invalid-envelope", "ungranted-url", "duplicate-url", "legacy-conflict", "wrong-helper",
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
TLS_AUTH_CASES = ("tls-auth-basic", "tls-auth-mixed-digest", "tls-auth-mixed-anonymous", "tls-auth-crossed-helper",
                  "tls-auth-wrong-password", "tls-auth-wrong-origin-helper", "tls-auth-digest-no-fallback",
                  "tls-auth-no-helper", "tls-auth-legacy-conflict", "tls-auth-wrong-ca")
SOCKS_AUTH_CASES = ("socks-auth-loopback", "socks-auth-sockets", "socks-auth-mixed-anonymous",
                    "socks-auth-crossed-sockets", "socks-auth-wrong-password", "socks-auth-http-method",
                    "socks-auth-aliased-socket", "socks-auth-legacy-conflict")
PROXY = "GODOT_KOTLIN_VCS_HTTPS_PROXY"


def write_proxy_helper(helper, scope_log, proxy, user, password):
    route = urlsplit(proxy)
    required = [f"host={route.netloc}", f"username={user}"]
    if route.scheme.startswith("socks"):
        required.append(f"protocol={route.scheme}")
        if route.path:
            required.append(f"path={route.path.lstrip('/')}")
    scope = " && ".join(f'printf "%s\n" "$request" | /usr/bin/grep -Fx {quote(field)} >/dev/null' for field in required)
    helper.write_text(
        '#!/bin/sh\n[ "$1" = get ] || exit 0\nrequest=$(cat)\n'
        f'if {scope}; then\n'
        f'  printf "matched\n" >> {quote(str(scope_log))}\n'
        f'  printf "%s\n" {quote(f"username={user}")} {quote(f"password={password}")}\n'
        'else\n'
        f'  printf "scope-refused\n" >> {quote(str(scope_log))}\n'
        'fi\n'
    )
    helper.chmod(0o700)


def controlled_proxy_auth(user, password, digest, observations):
    if digest:
        verify, challenge = digest_proxy_auth(user, password, secrets.token_hex(16))
    else:
        expected = "Basic " + base64.b64encode(f"{user}:{password}".encode()).decode()
        verify = lambda header, _target: secrets.compare_digest(header, expected)
        challenge = 'Basic realm="Fixture proxy"'

    empty_password = "Basic " + base64.b64encode(f"{user}:".encode()).decode()

    def authenticate(header, target):
        accepted = verify(header, target)
        if accepted:
            observations.append("accepted")
        elif not header:
            observations.append("challenge")
        elif secrets.compare_digest(header, empty_password):
            observations.append("empty-password")
        else:
            observations.append("rejected")
        return accepted

    return authenticate, challenge


def control(scratch, urls, grants, proxies, ca_files, proxy_ca_files, proxy_grants, original, targets):
    """Real Git independently authenticates each origin and fetches its pinned branch."""
    proof = []
    for index, (url, (branch, pinned)) in enumerate(zip(urls, targets, strict=True)):
        repo = scratch / f"control-{index}"
        git(scratch, "init", "--bare", "--quiet", str(repo))
        proxy = proxies[index]
        auth_options = ()
        if proxy_grants[index]:
            user, helper, method = proxy_grants[index]
            protocol, authority = proxy.split("://", 1)
            proxy = f"{protocol}://{user}@{authority}"
            auth_options = ("-c", f"credential.{proxy}.helper={helper}")
            if protocol == "https":
                auth_options += ("-c", f"http.proxyAuthMethod={method or 'basic'}")
        options = ("-c", "http.sslVerify=true", "-c", f"http.sslCAInfo={ca_files[index]}",
                   "-c", "http.followRedirects=false", "-c", f"http.proxy={proxy or ''}",
                   "-c", "credential.helper=",
                   "-c", f"credential.{url}.helper={grants[index][HELPER]}", "-c", "credential.useHttpPath=true")
        if proxy_ca_files[index]:
            options += ("-c", "http.proxySSLVerify=true", "-c", f"http.proxySSLCAInfo={proxy_ca_files[index]}")
        options += auth_options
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
    ready = case in ("ready", "encoded-ready", "proxy-ready", "proxy-direct-mixed", "socks-remote-ready",
                     "socks-local-and-remote", "socks-direct-mixed", "ca-ready", "ca-mixed-proxy",
                     "tls-proxy-ready", "tls-proxy-mixed-direct", "tls-auth-basic",
                     "tls-auth-mixed-digest", "tls-auth-mixed-anonymous", "socks-auth-loopback",
                     "socks-auth-sockets", "socks-auth-mixed-anonymous")
    socks_auth_case = case in SOCKS_AUTH_CASES
    socks_case = case in SOCKS_CASES or socks_auth_case
    ca_case = case in CA_CASES
    tls_auth_case = case in TLS_AUTH_CASES
    tls_proxy_case = case in TLS_PROXY_CASES or tls_auth_case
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
        origin_proxy_headers = [[], []]
        first, second = (stack.enter_context(linked_https_source(home, host=host, proxy_header_presence=headers))
                         for home, host, headers in zip(homes, addresses, origin_proxy_headers, strict=True))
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
        proxy_grants = [None, None]
        proxy_auth_events = [[], []]
        proxy_scope_logs = [None, None]
        socks_credential_matches = [[], []]
        socks_socket_paths = [None, None]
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
                challenge = 'Basic realm="Fixture proxy"'
                scoped_auth = tls_auth_case and (index == 0 or case != "tls-auth-mixed-anonymous")
                if scoped_auth:
                    user, password = f"fixture-proxy-{index}", secrets.token_hex(20)
                    digest = index == 1 and case == "tls-auth-mixed-digest"
                    method = "digest" if digest or index == 1 and case == "tls-auth-digest-no-fallback" else None
                    authenticate, challenge = controlled_proxy_auth(user, password, digest, proxy_auth_events[index])
                proxies[index], proxy_requests[index] = stack.enter_context(https_connect_proxy(
                    origin, certificate=proxy_ca, key=key, authenticate=authenticate,
                    challenge=challenge, header_presence=proxy_headers[index]))
                proxy_ca_files[index] = str(proxy_ca)
                if scoped_auth:
                    helper, scope_log = proxy_home / "scoped-helper", proxy_home / "helper-calls.log"
                    supplied = secrets.token_hex(20) if index == 1 and case == "tls-auth-wrong-password" else password
                    write_proxy_helper(helper, scope_log, proxies[index], user, supplied)
                    proxy_grants[index] = (user, str(helper), method)
                    proxy_scope_logs[index] = scope_log
        elif socks_case:
            local_resolution = case in ("socks-local-and-remote", "socks-auth-loopback")
            direct_second = case == "socks-direct-mixed"
            sockets = None
            if case in ("socks-auth-sockets", "socks-auth-mixed-anonymous",
                        "socks-auth-crossed-sockets", "socks-auth-aliased-socket"):
                sockets = Path(stack.enter_context(tempfile.TemporaryDirectory(dir="/tmp", prefix="gks-"))).resolve()
            for index, origin in enumerate(urls):
                if index == 1 and direct_second:
                    continue
                remote_resolution = not (local_resolution and index == 0)
                scoped = socks_auth_case and (index == 0 or case != "socks-auth-mixed-anonymous")
                user = "fixture-socks"  # Same username, with separate proxy authorities or paths.
                password = secrets.token_hex(20) if scoped else None
                if sockets is not None:
                    socks_socket_paths[index] = sockets / f"{index}.sock"
                proxy, trace, connections = stack.enter_context(socks_proxy(
                    origin, resolve_at_proxy=remote_resolution, socket_path=socks_socket_paths[index],
                    credentials=(user.encode(), password.encode()) if scoped else None,
                    credential_matches=socks_credential_matches[index]))
                proxies[index] = proxy
                proxy_requests[index] = trace
                proxy_connections[index] = connections
                if scoped:
                    helper, scope_log = root / f"socks-helper-{index}", root / f"socks-helper-scope-{index}"
                    supplied = secrets.token_hex(20) if index == 1 and case == "socks-auth-wrong-password" else password
                    write_proxy_helper(helper, scope_log, proxy, user, supplied)
                    proxy_grants[index] = (user, str(helper), None)
                    proxy_scope_logs[index] = scope_log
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
        ca_files = [grant[CA] for grant in grants] if ca_case or tls_proxy_case or socks_auth_case else [str(bundle)] * len(urls)
        git_control = control(root, urls, grants, proxies, ca_files, proxy_ca_files, proxy_grants, original, targets) if ready else []
        if git_control:
            if proxy_case:
                for index, proxy in enumerate(proxies):
                    assert bool(proxy_requests[index]) == bool(proxy), case
            print("VCS_MULTI_HTTPS_NATIVE " + json.dumps(git_control), flush=True)
        assert all(not origin and (tls_auth_case or not proxy) for rows in proxy_headers for origin, proxy in rows), case
        assert not any(value for rows in origin_proxy_headers for value in rows), case
        for request_log in (*requests, *proxy_requests, *proxy_connections, *proxy_headers, *origin_proxy_headers,
                            *proxy_auth_events, *socks_credential_matches):
            request_log.clear()
        for scope_log in proxy_scope_logs:
            if scope_log is not None:
                scope_log.unlink(missing_ok=True)
        if case == "redirect":
            urls[1] = urls[1].replace("/authorized.git", "/redirect.git")
        for path, url in zip(paths, urls, strict=True):
            git(project, "config", "--local", f"submodule.{path}.url", url)
        options = {
            CA: grants[0][CA] if case.endswith("untrusted-endpoint") else str(bundle),
            "GODOT_KOTLIN_VCS_SWITCH_WORKTREE_ROOT": str(project),
            "TMPDIR": str(private_probes),
            "GODOT_KOTLIN_VCS_TRACE_PREFLIGHT": "1",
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
            if case in ("tls-proxy-wrong-origin-helper", "tls-auth-wrong-origin-helper"):
                helpers[1] = helpers[0]
            if case == "tls-auth-crossed-helper":
                _, wrong_helper, _ = proxy_grants[0]
                user, _, method = proxy_grants[1]
                proxy_grants[1] = user, wrong_helper, method
            elif case == "tls-auth-legacy-conflict":
                options[PROXY + "_USER"] = proxy_grants[0][0]
            elif case == "tls-auth-wrong-ca":
                proxy_ca_files[1] = proxy_ca_files[0]
            entries = []
            for index, (url, helper, proxy, ca, proxy_ca, auth) in enumerate(
                    zip(urls, helpers, proxies, ca_files, proxy_ca_files, proxy_grants, strict=True)):
                fields = [url, helper, proxy or "", ca]
                if proxy_ca:
                    fields.append(proxy_ca)
                if auth:
                    user, proxy_helper, method = auth
                    fields.append(user)
                    if index != 1 or case != "tls-auth-no-helper":
                        fields.append(proxy_helper)
                    if method:
                        fields.append(method)
                entries.append("\t".join(fields))
        if socks_auth_case:
            options.pop(CA)
            if case == "socks-auth-crossed-sockets":
                proxy_grants[1] = (proxy_grants[1][0], proxy_grants[0][1], None)
            elif case == "socks-auth-http-method":
                proxy_grants[1] = (*proxy_grants[1][:2], "basic")
            elif case == "socks-auth-legacy-conflict":
                options[PROXY + "_USER"] = proxy_grants[0][0]
            elif case == "socks-auth-aliased-socket":
                alias = socks_socket_paths[1].with_name("alias.sock")
                alias.symlink_to(socks_socket_paths[1])
                proxies[1] = f"socks5h://localhost{alias}"
            entries = []
            for url, grant, proxy, ca, auth in zip(urls, grants, proxies, ca_files, proxy_grants, strict=True):
                fields = [url, grant[HELPER], proxy, ca]
                if auth:
                    user, proxy_helper, method = auth
                    fields.extend(("", user, proxy_helper))
                    if method:
                        fields.append(method)
                entries.append("\t".join(fields))
        options[HTTPS_GROUP] = "\n".join(entries)
        pins = [f"{url}\t{branch}\t{pinned}" for url, (branch, pinned) in zip(urls, targets, strict=True)]
        if case == "wrong-branch":
            pins[1] = pins[1].replace("second-pin", "first-pin")
        options[NETWORK_GROUP] = "\n".join(pins)
        if case == "encoded-ready":
            for key in (HTTPS_GROUP, NETWORK_GROUP):
                options[key] = "b64:" + base64.b64encode(options[key].encode()).decode("ascii")
        elif case == "invalid-envelope":
            options[HTTPS_GROUP] = "b64:!!!"
        before = snapshot()
        assert all(pinned not in objects for (_, pinned), objects in zip(targets, before[2][1:3], strict=True)), case
        try:
            result = run(engine, project, "--editor", write=True, launch_options=options, timeout=65)
        except RuntimeError:
            print("VCS_MULTI_HTTPS_FAILURE", case, "origin request counts", [len(log) for log in requests],
                  "proxy counts", [len(log) for log in proxy_requests], flush=True)
            raise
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
        elif case in ("ungranted-url", "duplicate-url", "legacy-conflict", "invalid-envelope"):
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
        elif case in ("tls-proxy-no-ca", "tls-proxy-global-ca", "tls-proxy-same-authority",
                      "tls-auth-no-helper", "tls-auth-legacy-conflict", "socks-auth-http-method",
                      "socks-auth-aliased-socket", "socks-auth-legacy-conflict"):
            assert not any(requests) and not any(proxy_requests) and not any(proxy_connections), case
        elif case in ("socks-auth-crossed-sockets", "socks-auth-wrong-password"):
            assert requests[0] and not requests[1] and not proxy_requests[1], case
            assert socks_credential_matches[0] and all(socks_credential_matches[0]), case
            if case == "socks-auth-wrong-password":
                assert set(socks_credential_matches[1]) == {False}, case
            else:
                assert not socks_credential_matches[1], case
        elif case in TLS_AUTH_CASES:
            assert requests[0] and "accepted" in proxy_auth_events[0], case
            if case == "tls-auth-wrong-origin-helper":
                assert "accepted" in proxy_auth_events[1], case
                assert requests[1] and all(state == "authentication_required" for state, _ in requests[1]), case
            else:
                assert not requests[1] and "accepted" not in proxy_auth_events[1], case
                if case == "tls-auth-wrong-password":
                    assert "rejected" in proxy_auth_events[1], case
                elif case == "tls-auth-wrong-ca":
                    assert not proxy_requests[1], case
                elif case == "tls-auth-crossed-helper":
                    # Git may present the configured username with an empty
                    # password after the helper refuses an unfamiliar scope.
                    assert set(proxy_auth_events[1]) <= {"challenge", "empty-password"}, (case, proxy_auth_events[1])
                else:
                    assert set(proxy_auth_events[1]) == {"challenge"}, (case, proxy_auth_events[1])
        elif case == "redirect":
            assert requests[1] == [("redirect", "GET")], case
        else:
            assert ("authenticated", "GET") in requests[1], case

        assert all(not origin and (tls_auth_case or not proxy) for rows in proxy_headers for origin, proxy in rows), case
        assert not any(value for rows in origin_proxy_headers for value in rows), case
        helper_calls = [path.read_text().splitlines() if path is not None and path.is_file() else []
                        for path in proxy_scope_logs]
        if socks_auth_case:
            if ready:
                for matches, calls, auth in zip(socks_credential_matches, helper_calls, proxy_grants, strict=True):
                    if auth:
                        assert matches and all(matches) and set(calls) == {"matched"}, case
                    else:
                        assert not matches and not calls, case
            elif case == "socks-auth-crossed-sockets":
                assert "scope-refused" in helper_calls[0] and not helper_calls[1], case
            elif case == "socks-auth-wrong-password":
                assert set(helper_calls[1]) == {"matched"}, case
            else:
                assert not any(helper_calls) and not any(socks_credential_matches), case
        if tls_auth_case:
            if ready:
                for events, calls, auth, headers in zip(proxy_auth_events, helper_calls, proxy_grants, proxy_headers, strict=True):
                    if auth:
                        assert "accepted" in events and set(calls) == {"matched"}, case
                    else:
                        assert not events and not calls and not any(proxy for _, proxy in headers), case
            elif case == "tls-auth-crossed-helper":
                assert "scope-refused" in helper_calls[0] and not helper_calls[1], case
            elif case == "tls-auth-wrong-ca":
                # Local credential lookup may precede TLS verification, but
                # only for the granted authority. No CONNECT may carry it.
                assert set(helper_calls[1]) <= {"matched"} and not proxy_headers[1], case
            elif case in ("tls-auth-no-helper", "tls-auth-legacy-conflict"):
                assert not any(helper_calls), case

    return {"exit": result["exit"], "ready": ready, "distinct_authorities": 2,
            "git_control": git_control, "https_requests": requests,
            **({"proxy_connects": proxy_requests, "origin_authorities": authorities, "proxy_expected_peers": expected_peers}
               if proxy_case else {}),
            **({"proxy_connection_counts": list(map(len, proxy_connections))} if socks_case else {}),
            **({"same_certificate_subject": True, "per_endpoint_ca_granted": case != "ca-shared-bundle"}
               if ca_case else {}),
            **({"proxy_tls": True, "proxy_headers_present": proxy_headers} if tls_proxy_case else {}),
            **({"proxy_auth_events": proxy_auth_events} if tls_auth_case else {}),
            **({"proxy_helper_scope": helper_calls, "origin_proxy_headers_present": origin_proxy_headers}
               if tls_auth_case or socks_auth_case else {}),
            **({"socks_credential_matches": socks_credential_matches,
                "private_socket_routes": [path is not None for path in socks_socket_paths]} if socks_auth_case else {}),
            "git_unchanged": True, "private_probes_removed": True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--godot-app", type=Path, default=ROOT / "tools/Godot.app")
    parser.add_argument("--extension-dir", type=Path, default=ROOT / "test-project/addons/godot-kotlin")
    selected = parser.add_mutually_exclusive_group()
    selected.add_argument("--case", choices=(*CASES, *PROXY_CASES, *SOCKS_CASES, *CA_CASES, *TLS_PROXY_CASES,
                                             *TLS_AUTH_CASES, *SOCKS_AUTH_CASES))
    selected.add_argument("--proxy-cases", action="store_true")
    selected.add_argument("--socks-cases", action="store_true")
    selected.add_argument("--ca-cases", action="store_true")
    selected.add_argument("--tls-proxy-cases", action="store_true")
    selected.add_argument("--tls-proxy-auth-cases", action="store_true")
    selected.add_argument("--socks-auth-cases", action="store_true")
    parser.add_argument("--evidence", type=Path)
    args = parser.parse_args()
    engine = args.godot_app.resolve() / "Contents/MacOS/Godot"
    assert engine.is_file()
    # Keep the nested helper and private probe paths short and canonical on Darwin.
    with tempfile.TemporaryDirectory(prefix="gk-https-", dir="/private/tmp" if os.path.isdir("/private/tmp") else None) as scratch:
        results = {}
        cases = (SOCKS_AUTH_CASES if args.socks_auth_cases else TLS_AUTH_CASES if args.tls_proxy_auth_cases else
                 TLS_PROXY_CASES if args.tls_proxy_cases else
                 CA_CASES if args.ca_cases else
                 SOCKS_CASES if args.socks_cases else PROXY_CASES if args.proxy_cases else CASES)
        for case in (args.case,) if args.case else cases:
            results[case] = verify_case(engine, Path(scratch).resolve() / case, args.extension_dir.resolve(), case)
            print(f"VCS_SUBMODULE_MULTI_HTTPS case={case} ready={str(results[case]['ready']).lower()} preserved=true", flush=True)
    if args.evidence:
        args.evidence.write_text(json.dumps(results, indent=2) + "\n")


if __name__ == "__main__":
    main()
