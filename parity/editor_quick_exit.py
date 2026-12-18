#!/usr/bin/env python3
"""Check editor teardown after two reloads without waiting for documentation generation."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

from macos_launchservices import require_passive_templates, dev
from macos_passive import FIXTURES, require_dedicated_desktop, require_passive_observation, PASSIVE, sha256
from metadata_shutdown import prepare_reload


def exercise(engine, watcher, project, method, log):
    command = [str(engine), "--editor", "--verbose", "--disable-crash-handler", "--path", str(project),
               "--quit-after", "1800", "--audio-driver", "Dummy"]
    env = dict(os.environ, GODOT_KOTLIN_QUICK_EXIT="1")
    if method == "headless":
        command.append("--headless")
    else:
        command = [str(watcher), "90", *command, "--single-window", "--rendering-driver", "metal",
                   "--rendering-method", method, "--max-fps", "60"]
        env.update({PASSIVE: "1", "GODOT_KOTLIN_PASSIVE_POINTER": "1"})
    with log.open("w") as stream:
        code = subprocess.run(command, stdout=stream, stderr=subprocess.STDOUT, env=env, timeout=105).returncode
    output = log.read_text(errors="replace")
    rows = re.findall(r"^TABLE_(?!WINDOW).*", output, re.M)
    releases = re.findall(r"scene metadata released: slots=([1-9]\d*) names=([1-9]\d*) hints=([1-9]\d*)", output)
    observed = require_passive_observation(output, method, code) if method != "headless" else None
    window = re.search(r"^TABLE_WINDOW method=(\w+) drawn=([1-9]\d*) focused=false$", output, re.M)
    shown = (method == "headless" or bool(observed and observed.groups() == ("true", "true")
             and window and window[1] == method and "Metal" in output))
    passed = (code == 0 and shown and len(releases) == 3 and rows == [
        "TABLE_DEFAULT [5]", "TABLE_RELOAD 0 status=0", "TABLE_DEFAULT [5]",
        "TABLE_RELOAD 1 status=0", "TABLE_DEFAULT [5]", "TABLE_RESULT passed=true"]
        and not re.search(r"ERROR:|Orphan StringName:|unclaimed string names|leaked at exit", output))
    return {"passed": passed, "exit": code, "releases": releases, "method": method,
            "observation": observed[0] if observed else None, "window": window[0] if window else None,
            "log_sha256": sha256(log)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", type=Path, required=True, help="4.8-stable with editor-help-deferred-shutdown")
    parser.add_argument("--passive", type=Path, help="optional editor with the passive window and pointer patches")
    parser.add_argument("--logs", type=Path, required=True)
    args = parser.parse_args()
    if args.passive:
        require_dedicated_desktop()
    args.logs.mkdir(parents=True, exist_ok=False)
    engines = {"headless": args.engine.resolve()}
    cases = {}
    with tempfile.TemporaryDirectory() as temp:
        scratch = Path(temp)
        watcher = scratch / "watch"
        if args.passive:
            engines.update(mobile=args.passive.resolve(), forward_plus=args.passive.resolve())
            require_passive_templates({"editor": engines["mobile"]})
            subprocess.run(["xcrun", "swiftc", "-module-cache-path", scratch / "cache",
                            FIXTURES / "watch.swift", "-o", watcher], check=True)
        for method, engine in engines.items():
            project = scratch / method
            prepare_reload(project, dev)
            cases[method] = exercise(engine, watcher, project, method, args.logs / (method + ".log"))
            print(method, cases[method]["passed"], flush=True)
    passed = all(case["passed"] for case in cases.values())
    report = {"passed": passed, "cases": cases, "engines": {k: sha256(v) for k, v in engines.items()},
              "binding": sha256(dev.DEPLOYED)}
    (args.logs / "result.json").write_text(json.dumps(report, indent=2) + "\n")
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
