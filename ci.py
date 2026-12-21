#!/usr/bin/env python3
"""P5-4 — the one step list a clean checkout is accepted by, locally and in CI.

  python3 ci.py --tools <dir with the archives tools.lock.json pins>

Runs, in order and stopping at the first failure: dev.py setup → build → check → export-macos →
export-macos-release → verify-macos-app → demo.py check. Each step's command, exit code and seconds go to
logs/development/ci-results.json, which is the record a reviewer reads. The iOS-simulator, Android and
Linux/Windows pipelines need host assets this list does not install (see tools.lock.json "not_covered_by_setup").
"""
import argparse
import hashlib
import json
import os
import shlex
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
STEPS = [
    ["dev.py", "setup", "--from", "{tools}"],
    ["dev.py", "build"],
    # Kotlin/Native only: the JVM-regression gate on the real tree, its negative cases, and the products' linkage.
    ["dev.py", "verify-native-only"],
    ["dev.py", "check"],
    ["dev.py", "export-macos"],
    ["dev.py", "export-macos-release"],
    # P5-110 — both exported .app bundles launched through LaunchServices into a real window (matrix 7.1).
    ["dev.py", "verify-macos-app"],
    ["demo.py", "check"],
]


def plan(args):
    steps = STEPS
    if args.headless:
        steps = [step + ["--headless"] if step in (["dev.py", "check"], ["demo.py", "check"]) else step
                 for step in STEPS if step != ["dev.py", "verify-macos-app"]]
    if args.suite:
        if args.suite == "exports":
            steps = [step for step in steps if step[:2] != ["dev.py", "check"]]
        else:
            steps = [STEPS[0], ["dev.py", "check", "--headless", "--check-suite", args.suite]]
    if args.mono_archive is not None:
        steps = [*steps, ["parity/csharp_reference.py", "--mono-archive", str(args.mono_archive.resolve())]]
    if args.analysis_api_dir is not None:
        jars = str(args.analysis_api_dir.resolve())
        steps = [*steps,
                 ["parity/editor_tooling.py", "--analysis-api-dir", jars, "--analysis-jobs", "1" if args.suite == "exports" else "2",
                  "--prepare-analysis-helper", *(["--analysis-suite"] if args.suite == "exports" else [])],
                 ["parity/editor_arity_bounds.py", "--analysis-api-dir", jars]]
    return steps


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--tools", required=True, help="directory holding the pinned archives")
    parser.add_argument("--headless", action="store_true", help="run only non-window acceptance")
    parser.add_argument("--preflight-only", action="store_true",
                        help="verify pinned source and local archives without setup, builds, or engine launches")
    parser.add_argument("--engine-source", type=Path, default=ROOT.parent / "godot",
                        help="checkout of the Godot commit pinned by tools.lock.json")
    parser.add_argument("--mono-archive", type=Path,
                        help="also run the shared C# comparison using this official Godot .NET archive")
    parser.add_argument("--analysis-api-dir", type=Path,
                        help="also run the Analysis API CodeEdit probes with the supplied pinned jars")
    parser.add_argument("--suite", choices=("runtime", "editor", "recovery", "compiler", "context", "navigation", "submodules", "integration", "debugger", "expressions", "exports"),
                        help="one headless CI shard; omit for complete acceptance")
    args = parser.parse_args()
    if args.suite and not args.headless:
        parser.error("--suite requires --headless")
    if args.suite and args.suite != "exports" and (args.mono_archive or args.analysis_api_dir):
        parser.error("C# and analysis comparisons belong to the exports shard")
    if args.mono_archive is not None and not args.mono_archive.is_file():
        parser.error(f"Godot .NET archive not found: {args.mono_archive}")
    if args.analysis_api_dir is not None and not args.analysis_api_dir.is_dir():
        parser.error(f"Analysis API jar directory not found: {args.analysis_api_dir}")
    source = args.engine_source.resolve()
    tools = Path(args.tools).expanduser().resolve()
    lock_data = (ROOT / "tools.lock.json").read_bytes()
    lock = json.loads(lock_data)
    source_head = subprocess.run(["git", "-C", str(source), "rev-parse", "HEAD"],
                                 capture_output=True, text=True)
    if source_head.returncode or source_head.stdout.strip() != lock["engine_commit"]:
        parser.error(f"check out Godot {lock['engine_commit']} at {source}, or supply --engine-source")
    if args.preflight_only:
        from dev import find_locked_archives
        from parity.api_virtual_census import engine_commit
        from parity.csharp_reference import provenance

        engine_commit(source)
        try:
            archives = find_locked_archives(tools, lock)
            for key, path in archives.items():
                print(f"{key}: verified {path.name}")
            if args.mono_archive is not None:
                record = provenance(args.mono_archive)
                print(f"mono: verified {record['asset']}")
            if args.analysis_api_dir is not None:
                from runpy import run_path

                analysis = run_path(str(ROOT / "binding/compiler-tools/analysis-probe/run.py"))
                classpath = analysis["verified_classpath"](args.analysis_api_dir)
                print(f"analysis API: verified {len(classpath)} pinned jars")
        except (OSError, RuntimeError) as error:
            parser.error(str(error))
        print(f"CI_PREFLIGHT passed ({lock['godot_release']} {lock['engine_commit']})")
        return 0

    logs = ROOT / "logs/development"
    logs.mkdir(parents=True, exist_ok=True)
    # A clean checkout downloads Gradle and the Kotlin/Native toolchain on its first build.
    os.environ["GODOT_KOTLIN_ENGINE_SOURCE"] = str(source)
    os.environ.setdefault("GODOT_KOTLIN_BUILD_TIMEOUT", "7200")
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    results = {
        "commit": head,
        "engine_commit": lock["engine_commit"],
        "tools_lock_sha256": hashlib.sha256(lock_data).hexdigest(),
        "working_directory": str(ROOT),
        "steps": [],
    }
    if args.headless:
        results.update(mode="headless", window_checks_skipped=True)
    if args.suite:
        results["suite"] = args.suite
    steps = plan(args)
    result_file = logs / (f"ci-{args.suite}-results.json" if args.suite else "ci-results.json")
    staged_result = result_file.with_suffix(".json.tmp")

    def save_results():
        staged_result.write_text(json.dumps(results, indent=2) + "\n")
        staged_result.replace(result_file)

    results.update(passed=False, state="running", planned_steps=len(steps))
    save_results()
    for step in steps:
        command = [sys.executable, "-u", *(str(tools) if part == "{tools}" else part for part in step)]
        if step[0] == "parity/csharp_reference.py":
            name = "ci-csharp-reference"
        elif step[0] == "parity/editor_tooling.py":
            name = "ci-editor-tooling"
        elif step[0] == "parity/editor_arity_bounds.py":
            name = "ci-editor-arity-bounds"
        else:
            name = "ci-" + "-".join(step[:2]).replace(".py", "")
        started = time.monotonic()
        details = {"command": shlex.join(command[2:]), "argv": command, "log": f"logs/development/{name}.log"}
        results["active_step"] = {**details, "started_unix_seconds": round(time.time())}
        save_results()
        print(f"{details['command']}: started", flush=True)
        log_path = ROOT / details["log"]
        with log_path.open("w") as out:
            code = subprocess.run(command, cwd=ROOT, stdout=out, stderr=subprocess.STDOUT).returncode
        with log_path.open("rb") as recorded:
            log_hash = hashlib.file_digest(recorded, "sha256").hexdigest()
        results.pop("active_step")
        elapsed = round(time.monotonic() - started)
        results["steps"].append({**details, "exit": code, "seconds": elapsed, "log_sha256": log_hash})
        print(f"{details['command']}: exit {code} ({elapsed} s)", flush=True)
        save_results()
        if code != 0:
            with log_path.open("rb") as failed:
                failed.seek(max(0, log_path.stat().st_size - 16000))
                print(failed.read().decode(errors="replace"), flush=True)
            break
    results["passed"] = len(results["steps"]) == len(steps) and all(step["exit"] == 0 for step in results["steps"])
    results["state"] = "finished"
    save_results()
    print("CI_RESULT", "passed" if results["passed"] else "failed")
    return 0 if results["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
