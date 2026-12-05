#!/usr/bin/env python3
"""Verify a downloaded Actions artifact against its service digest, run and checked-in tool locks."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shlex
import subprocess
import zipfile


ROOT = Path(__file__).resolve().parents[1]


def require(condition, message):
    if not condition:
        raise ValueError(message)


def verify(archive, *, digest, commit, repository, run, attempt, root=ROOT):
    require(re.fullmatch("[0-9a-f]{40}", commit), "expected a full Git commit")
    with archive.open("rb") as source:
        require(hashlib.file_digest(source, "sha256").hexdigest() == digest.removeprefix("sha256:"),
                "download differs from GitHub's artifact digest")
    with zipfile.ZipFile(archive) as bundle:
        names = [entry.filename for entry in bundle.infolist() if not entry.is_dir()]
        require(len(set(names)) == len(names), "duplicate archive member")
        manifest = json.loads(bundle.read("manifest.json"))
        for field, value in (("repository", repository), ("commit", commit), ("run_id", run), ("attempt", attempt),
                             ("machine", "arm64"), ("outcome", "success")):
            require(manifest[field] == value, f"unexpected {field}")
        hashes = manifest["sha256"]
        require(set(names) == set(hashes) | {"manifest.json"}, "artifact inventory mismatch")
        require({"debug.zip", "release.zip", "acceptance.log", "logs/ci-results.json"} <= set(hashes),
                "release evidence incomplete")
        for name, expected in hashes.items():
            with bundle.open(name) as stream:
                require(hashlib.file_digest(stream, "sha256").hexdigest() == expected, f"content mismatch: {name}")
        lock_paths = ["tools.lock.json", "binding/compiler-tools/analysis-probe/dependencies.sha256"]
        tool_lock = json.loads(bundle.read("tools.lock.json"))
        lock_paths.append(f"tools/release-{tool_lock['godot_release']}.json")
        for path in lock_paths:
            checked_in = subprocess.check_output(["git", "show", f"{commit}:{path}"], cwd=root)
            require(bundle.read(Path(path).name) == checked_in, f"input differs from commit: {path}")
        result = json.loads(bundle.read("logs/ci-results.json"))
        require(result["commit"] == commit and result["engine_commit"] == tool_lock["engine_commit"]
                and result["mode"] == "headless" and result["state"] == "finished" and result["passed"] is True,
                "CI result does not match requested run")
        detailed = "tools_lock_sha256" in result
        if detailed:
            require(result["tools_lock_sha256"] == hashlib.sha256(bundle.read("tools.lock.json")).hexdigest(),
                    "CI tool lock fingerprint differs from packaged input")
        steps = result["steps"]
        required_commands = ("dev.py setup --from", "dev.py build", "dev.py verify-native-only", "dev.py check --headless",
                             "dev.py export-macos", "dev.py export-macos-release", "demo.py check --headless",
                             "parity/csharp_reference.py --mono-archive", "parity/editor_tooling.py --analysis-api-dir",
                             "parity/editor_arity_bounds.py --analysis-api-dir")
        require(len(steps) == result["planned_steps"] == len(required_commands), "incomplete acceptance")
        for step, command in zip(steps, required_commands):
            actual = step["command"]
            require(actual == command or actual.startswith(command + " "), f"unexpected step for {command}")
        for step in steps:
            member = "logs/" + Path(step["log"]).name
            require(step["exit"] == 0 and member in hashes, f"failed or missing step: {step['command']}")
            if detailed:
                argv = step["argv"]
                require(isinstance(argv, list) and len(argv) >= 4 and argv[1] == "-u"
                        and shlex.join(argv[2:]) == step["command"], f"CI command differs from argv: {member}")
                require(step.get("log_sha256") == hashes[member],
                        f"CI log fingerprint differs from packaged output: {member}")
        return len(steps)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--digest", required=True, help="digest from the GitHub Actions artifacts API")
    parser.add_argument("--commit", required=True)
    parser.add_argument("--repository", required=True, help="owner/repository")
    parser.add_argument("--run", required=True)
    parser.add_argument("--attempt", required=True)
    args = parser.parse_args()
    try:
        count = verify(**vars(args))
    except (OSError, ValueError, KeyError, TypeError, subprocess.CalledProcessError, zipfile.BadZipFile) as error:
        parser.exit(1, f"CI artifact verification failed: {error}\n")
    print(f"Verified {args.repository} {args.commit} run {args.run}/{args.attempt}, {count} steps and both exports")


if __name__ == "__main__":
    main()
