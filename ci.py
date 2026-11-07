#!/usr/bin/env python3
"""P5-4 — the one step list a clean checkout is accepted by, locally and in CI.

  python3 ci.py --tools <dir with the archives tools.lock.json pins>

Runs, in order and stopping at the first failure: dev.py setup → build → check → export-macos →
export-macos-release → verify-macos-app → demo.py check. Each step's command, exit code and seconds go to
logs/development/ci-results.json, which is the record a reviewer reads. The iOS-simulator, Android and
Linux/Windows pipelines need host assets this list does not install (see tools.lock.json "not_covered_by_setup").
"""
import argparse
import json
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


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--tools", required=True, help="directory holding the pinned archives")
    parser.add_argument("--headless", action="store_true", help="run only non-window acceptance")
    args = parser.parse_args()
    logs = ROOT / "logs/development"
    logs.mkdir(parents=True, exist_ok=True)
    # A clean checkout downloads Gradle and the Kotlin/Native toolchain on its first build.
    import os
    os.environ.setdefault("GODOT_KOTLIN_BUILD_TIMEOUT", "7200")
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    steps = STEPS
    results = {"commit": head, "steps": []}
    if args.headless:
        steps = [step + ["--headless"] if step in (["dev.py", "check"], ["demo.py", "check"]) else step
                 for step in STEPS if step != ["dev.py", "verify-macos-app"]]
        results["mode"] = "headless"
        results["window_checks_skipped"] = True
    ok = True
    for step in steps:
        command = [sys.executable] + [part.replace("{tools}", args.tools) for part in step]
        name = "ci-" + "-".join(step[:2]).replace(".py", "")
        started = time.time()
        with open(logs / (name + ".log"), "w") as out:
            code = subprocess.run(command, cwd=ROOT, stdout=out, stderr=subprocess.STDOUT).returncode
        results["steps"].append({"command": " ".join(step), "exit": code, "seconds": round(time.time() - started),
                                 "log": f"logs/development/{name}.log"})
        print(f"{' '.join(step)}: exit {code} ({round(time.time() - started)} s)", flush=True)
        if code != 0:
            ok = False
            break
    results["passed"] = ok and len(results["steps"]) == len(steps)
    (logs / "ci-results.json").write_text(json.dumps(results, indent=2) + "\n")
    print("CI_RESULT", "passed" if results["passed"] else "failed")
    return 0 if results["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
