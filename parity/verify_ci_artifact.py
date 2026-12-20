#!/usr/bin/env python3
"""Verify a downloaded Actions artifact against its service digest, run and checked-in tool locks."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import tempfile
import zipfile


ROOT = Path(__file__).resolve().parents[1]


def require(condition, message):
    if not condition:
        raise ValueError(message)


def verify_exports(bundle, tool_lock):
    """Bind each uploaded application to the actual headless probe records."""
    reports = []
    counters = {"cb_held_live", "conn_handout_live", "conn_live", "instances_alive",
                "owned_live", "pending_release", "script_refs_held"}
    for variant, tag in (("debug", "macos"), ("release", "macos-release")):
        report = json.loads(bundle.read(f"logs/{tag}-export.json"))
        reports.append(report)
        require(report["preset"] == "macOS " + variant.title() and report["binary_arch"] == "arm64"
                and report["template_tpz_sha256"] == tool_lock["required"]["export_templates"]["sha256"]
                and report["packed_script_sources"] == [], f"incorrect {variant} export inputs")
        scenes = report["scenes"]
        require(len(set(scenes)) == len(scenes) >= 65 and [r["scene"] for r in report["results"]] == scenes,
                f"incomplete {variant} probe inventory")
        for row in report["results"]:
            scene = row["scene"]
            require(row["platform"] == "macOS" and row["arm64"] is True and row["failures"] == 0
                    and row["callables_balanced"] is True and counters <= row["cleanup"].keys()
                    and all(value == 0 for value in row["cleanup"].values()), f"failed {variant} scene: {scene}")
            require(bundle.read(f"logs/{tag}-product-{scene}.log").rstrip().endswith(b"DEVELOPMENT_EXIT_CODE=0"),
                    f"missing {variant} exit: {scene}")
        # Seeking repeatedly inside a compressed outer member would re-inflate the entire app.
        with bundle.open(variant + ".zip") as source, tempfile.TemporaryFile() as tmp:
            shutil.copyfileobj(source, tmp)
            with zipfile.ZipFile(tmp) as app:
                prefix = "KotlinPreview.app/Contents/"
                names = app.namelist()
                require(len(names) == len(set(names)), f"duplicate {variant} application member")
                executable = app.getinfo(prefix + "MacOS/" + report["binary"])
                require(executable.file_size == report["binary_bytes"] and executable.external_attr >> 16 & 0o111,
                        f"invalid {variant} executable")
                with app.open(executable) as binary:
                    # MH_MAGIC_64, CPU_TYPE_ARM64, CPU_SUBTYPE_ARM64_ALL, MH_EXECUTE.
                    require(binary.read(16) == bytes.fromhex("cffaedfe0c0000010000000002000000"),
                            f"unexpected {variant} architecture")
                    # Drain the executable so zipfile validates its CRC as well as the header.
                    while binary.read(1024 * 1024):
                        pass
                for path, field in (("Frameworks/libgodot_kotlin_binding.dylib", "product_dylib_sha256"),
                                    ("Resources/" + report["binary"] + ".pck", "pck_sha256")):
                    with app.open(prefix + path) as member:
                        require(hashlib.file_digest(member, "sha256").hexdigest() == report[field],
                                f"{variant} export mismatch: {field}")
    debug, release = reports
    for key in ("scenes", "project_state", "pck_sha256"):
        require(debug[key] == release[key], f"different product inputs: {key}")
    for key in ("product_dylib_uuid", "product_dylib_sha256"):
        require(debug[key] != release[key], f"repeated product: {key}")


def verify(archive, *, digest, commit, repository, run, attempt, root=ROOT, suite=None):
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
        require(manifest.get("suite") == suite, "unexpected CI suite")
        result_name = f"logs/ci-{suite}-results.json" if suite else "logs/ci-results.json"
        hashes = manifest["sha256"]
        require(set(names) == set(hashes) | {"manifest.json"}, "artifact inventory mismatch")
        require({"acceptance.log", result_name} <= set(hashes), "CI evidence incomplete")
        if suite in (None, "exports"):
            require({"debug.zip", "release.zip"} <= set(hashes), "release evidence incomplete")
        for name, expected in hashes.items():
            with bundle.open(name) as stream:
                require(hashlib.file_digest(stream, "sha256").hexdigest() == expected, f"content mismatch: {name}")
        lock_paths = ["tools.lock.json", "binding/compiler-tools/analysis-probe/dependencies.sha256"]
        tool_lock = json.loads(bundle.read("tools.lock.json"))
        lock_paths.append(f"tools/release-{tool_lock['godot_release']}.json")
        for path in lock_paths:
            checked_in = subprocess.check_output(["git", "show", f"{commit}:{path}"], cwd=root)
            require(bundle.read(Path(path).name) == checked_in, f"input differs from commit: {path}")
        result = json.loads(bundle.read(result_name))
        require(result.get("suite") == suite, "wrong CI result suite")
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
        if suite == "exports":
            required_commands = tuple(c for c in required_commands if c != "dev.py check --headless")
        elif suite:
            required_commands = ("dev.py setup --from", f"dev.py check --headless --check-suite {suite}")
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
        if suite in (None, "exports"):
            verify_exports(bundle, tool_lock)
        return len(steps)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--suite", choices=("runtime", "editor", "recovery", "compiler", "context", "navigation", "submodules", "integration", "debugger", "expressions", "exports"),
                        help="expected CI shard; omit only for an unsharded run")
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
    print(f"Verified {args.repository} {args.commit} run {args.run}/{args.attempt}, {args.suite or 'full'}: {count} steps")


if __name__ == "__main__":
    main()
