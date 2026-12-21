#!/usr/bin/env python3
"""Real CodeEdit navigation at the standalone Analysis API's 0/16/17 argument boundaries."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

import editor_tooling as probe


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--analysis-api-dir", type=Path, required=True)
    parser.add_argument("--log-dir", type=Path, default=probe.ROOT / "logs/development")
    args = parser.parse_args()
    args.log_dir.mkdir(parents=True, exist_ok=True)
    failures = []
    reports = []
    for count in (0, 16, 17):
        with tempfile.TemporaryDirectory(prefix="godot-kotlin-arity-bounds-") as directory:
            scratch = Path(directory).resolve()
            app = scratch / "Godot.app"
            subprocess.run(["cp", "-cR", probe.ROOT / "tools/Godot.app", app], check=True)
            (scratch / "_sc_").touch()
            project = scratch / "project"
            project.mkdir()
            probe.prepare_analysis_project(project)
            env = {key: value for key, value in os.environ.items() if not key.startswith("GODOT_KOTLIN_COMPLETION_")}
            env.update(GODOT_KOTLIN_EDITOR_PROBE="kanalysisaritybounds", GODOT_KOTLIN_ANALYSIS_ARITY=str(count),
                       GODOT_KOTLIN_COMPLETION_HOST=str(probe.ROOT / "binding/compiler-tools/editor-completion/host.py"),
                       GODOT_KOTLIN_COMPLETION_ANALYSIS_API_DIR=str(args.analysis_api_dir.resolve()),
                       GODOT_KOTLIN_COMPLETION_ANALYSIS_API_TRACE="1",
                       GODOT_KOTLIN_COMPLETION_ANALYSIS_HOSTED=env.get("GITHUB_ACTIONS", ""),
                       GODOT_KOTLIN_COMPLETION_BUILD_DIR=str(probe.ROOT / "binding/build"),
                       GODOT_KOTLIN_TEST_OPENER=str(scratch / "opener.log"))
            result = subprocess.run([app / "Contents/MacOS/Godot", "--headless", "--editor", "--max-fps", "60", "--path", project],
                                    capture_output=True, text=True, env=env, timeout=120)
            output = result.stdout + result.stderr
        name = f"editor-arity-{count}.log"
        (args.log_dir / name).write_text(output + f"\n[exit {result.returncode}]\n")
        expected = "KOTLIN_ANALYSIS_CODEEDIT declined" if count > 16 else "KOTLIN_ANALYSIS_CODEEDIT selected"
        witness = f"KOTLIN_ANALYSIS_ARITY count={count} jumped=true unchanged=true"
        unexpected = [line for line in output.splitlines() if "ERROR:" in line or "leaked at exit" in line
                      or "Leaked instance" in line or ("[godot-kotlin] save " in line and not line.endswith(" result=0"))]
        passed = (result.returncode == 0 and witness in output and expected in output.splitlines()
                  and "KOTLIN_ANALYSIS_ARITY_RESULT failures=0" in output and not unexpected)
        if not passed:
            failures.append({"count": count, "exit": result.returncode, "expected_path": expected,
                             "errors": unexpected})
        reports.append({"count": count, "passed": passed, "log": name,
                        "sha256": hashlib.sha256((args.log_dir / name).read_bytes()).hexdigest(),
                        "lookup_path": expected, "witness": witness})
        print(f"ARITY_BOUNDARY count={count} passed={passed}", flush=True)
    (args.log_dir / "editor-arity-bounds.json").write_text(json.dumps({"passed": not failures,
        "cases": reports, "failures": failures, "headless": True,
        "engine_version": subprocess.check_output([probe.ROOT / "tools/Godot.app/Contents/MacOS/Godot", "--version"], text=True).strip(),
        "library_sha256": hashlib.sha256((probe.ROOT / "test-project/addons/godot-kotlin/bin/debug/libgodot_kotlin_binding.dylib").read_bytes()).hexdigest()}, indent=2) + "\n")
    print(f"ARITY_BOUNDARY_RESULT failures={len(failures)}")
    return bool(failures)


if __name__ == "__main__":
    raise SystemExit(main())
