#!/usr/bin/env python3
"""Gate an actual compiler host answer to verify CodeEdit stale-result and cancellation behavior."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import time

import editor_tooling as probe

CASES = ("control", "overload-added", "overload-workspace-added", "overload-ignored-added", "disk-replace", "dependency-static", "dependency-replace",
         "dependency-workspace-static", "dependency-workspace-replace", "buffer-edit", "switch-tab", "close-tab", "repath-tab", "disable-editor", "shutdown", "expired", "late-exit")
GATE = '''#!/usr/bin/env python3
import hashlib,json,os,subprocess,sys,time
from pathlib import Path
if sys.argv[1]=="--verify-inputs":
    raise SystemExit(subprocess.call([os.environ["GODOT_KOTLIN_ASYNC_REAL_HOST"],*sys.argv[1:]]))
source,response=map(Path,sys.argv[1:3])
gate=Path(os.environ["GODOT_KOTLIN_ASYNC_GATE"])
Path(str(gate)+".started").touch()
code=subprocess.call([os.environ["GODOT_KOTLIN_ASYNC_REAL_HOST"],*sys.argv[1:]])
answer=response.read_bytes() if response.is_file() else b""
shutdown=os.environ.get("GODOT_KOTLIN_ASYNC_CASE")=="shutdown"
ready=time.monotonic()
tab=bytes([9])
guards=[row.rsplit(tab,1)[-1] for row in answer.splitlines() if row.startswith(b"GUARD"+tab)]
Path(str(gate)+".ready").write_text(json.dumps({"exit":code,"answer_bytes":len(answer),"sha256":hashlib.sha256(answer).hexdigest(),"has_source":b"SOURCE\\t" in answer,"has_dependency_guard":b"res://nav_async/Dependency.kt" in guards,"has_workspace_guard":b"library/workspace-root-1/Dependency.kt" in guards,"request_dir":str(source.parent)}))
while source.is_file() and not Path(str(gate)+".release").exists():
    if shutdown and time.monotonic()-ready>25:
        break
    time.sleep(.02)
if shutdown:
    Path(str(gate)+".elapsed").write_text(str(time.monotonic()-ready))
if os.environ.get("GODOT_KOTLIN_ASYNC_CASE")=="late-exit":
    time.sleep(21)
Path(str(gate)+".finished").write_text("released" if source.is_file() else "cancelled")
raise SystemExit(code)
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--log-dir", type=Path, default=probe.ROOT / "logs/development")
    parser.add_argument("--case", action="append", choices=CASES)
    args = parser.parse_args()
    args.log_dir.mkdir(parents=True, exist_ok=True)
    records, failures = [], []
    for case in args.case or CASES:
        with tempfile.TemporaryDirectory(prefix="godot-kotlin-async-navigation-") as directory:
            scratch = Path(directory).resolve()
            app = scratch / "Godot.app"
            subprocess.run(["cp", "-cR", probe.ROOT / "tools/Godot.app", app], check=True)
            (scratch / "_sc_").touch()
            project = scratch / "project"
            project.mkdir()
            probe.prepare_analysis_project(project)
            saved = project / "scripts/debug_store.kt"
            saved_hash = hashlib.sha256(saved.read_bytes()).hexdigest()
            indexed = project / "nav_async/Target.kt"
            indexed.parent.mkdir()
            if case.startswith("overload-"):
                indexed.write_text("package async.boundary\nfun asyncTarget(value: Any): Int = 17\n")
                competing_directory = scratch / "workspace" if case == "overload-workspace-added" else indexed.parent
                if case == "overload-ignored-added":
                    competing_directory = competing_directory / "ignored"
                competing_directory.mkdir(exist_ok=True)
                if case == "overload-ignored-added":
                    (competing_directory / ".gdignore").touch()
                competing = competing_directory / "Competing.kt"
            elif case.startswith("dependency-"):
                indexed.write_text("package async.boundary\nfun asyncTarget(value: Int): Int = 17\n"
                                   "fun asyncTarget(value: Any): Int = 29\n")
                if case.startswith("dependency-workspace-"):
                    workspace = scratch / "workspace"
                    workspace.mkdir()
                    dependency = workspace / "Dependency.kt"
                else:
                    dependency = indexed.with_name("Dependency.kt")
                dependency.write_text("package async.boundary\nfun asyncDependency(): Int = 7\n")
                dependency_hash = hashlib.sha256(dependency.read_bytes()).hexdigest()
            else:
                indexed.write_text("package async.boundary\nfun asyncTarget(): Int = 17\n")
            source_hash = hashlib.sha256(indexed.read_bytes()).hexdigest()
            gate = scratch / "gate"
            wrapper = scratch / "gated-host.py"
            wrapper.write_text(GATE)
            wrapper.chmod(0o755)
            env = {key: value for key, value in os.environ.items() if not key.startswith("GODOT_KOTLIN_COMPLETION_")}
            env.update(GODOT_KOTLIN_EDITOR_PROBE="kasyncnavigation", GODOT_KOTLIN_ASYNC_CASE=case,
                       GODOT_KOTLIN_ASYNC_GATE=str(gate),
                       GODOT_KOTLIN_ASYNC_REAL_HOST=str(probe.ROOT / "binding/compiler-tools/editor-completion/host.py"),
                       GODOT_KOTLIN_COMPLETION_HOST=str(wrapper),
                       GODOT_KOTLIN_COMPLETION_BUILD_DIR=str(probe.ROOT / "binding/build"),
                       GODOT_KOTLIN_COMPLETION_SOURCE_ROOTS="nav_async",
                       GODOT_KOTLIN_TEST_OPENER=str(scratch / "opener.log"))
            if case.startswith("overload-"):
                env["GODOT_KOTLIN_ASYNC_ADDED_OVERLOAD"] = str(competing)
            if case == "overload-workspace-added":
                env.update(GODOT_KOTLIN_COMPLETION_EXTERNAL_PROJECT=str(project),
                           GODOT_KOTLIN_COMPLETION_EXTERNAL_SOURCE_ROOTS=str(competing_directory))
            if case.startswith("dependency-workspace-"):
                env.update(GODOT_KOTLIN_COMPLETION_EXTERNAL_PROJECT=str(project),
                           GODOT_KOTLIN_COMPLETION_EXTERNAL_SOURCE_ROOTS=str(workspace),
                           GODOT_KOTLIN_ASYNC_WORKSPACE_DEPENDENCY=str(dependency))
            result = subprocess.run([app / "Contents/MacOS/Godot", "--headless", "--editor", "--path", project,
                                     "--log-file", scratch / "engine.log"], capture_output=True, text=True,
                                    env=env, timeout=90)
            output = result.stdout + result.stderr
            answer = json.loads(Path(str(gate) + ".ready").read_text()) if Path(str(gate) + ".ready").exists() else {}
            request_dir = answer.pop("request_dir", None)
            restored = indexed.is_file() and hashlib.sha256(indexed.read_bytes()).hexdigest() == source_hash
            if case.startswith("dependency-"):
                restored = restored and dependency.is_file() and hashlib.sha256(dependency.read_bytes()).hexdigest() == dependency_hash
            if case.startswith("overload-"):
                restored = restored and not competing.exists()
            shutdown = None
            if case == "shutdown":
                finished = Path(str(gate) + ".finished")
                elapsed = Path(str(gate) + ".elapsed")
                deadline = time.monotonic() + 2
                while not finished.exists() and time.monotonic() < deadline:
                    time.sleep(.02)
                shutdown = {
                    "host_observed_cancellation": finished.exists() and finished.read_text() == "cancelled",
                    "request_directory_removed": request_dir is not None and not Path(request_dir).exists(),
                    "saved_buffer_unchanged": saved.is_file() and saved_hash == hashlib.sha256(saved.read_bytes()).hexdigest(),
                    "cancel_seconds": float(elapsed.read_text()) if elapsed.exists() else None,
                }
        log = args.log_dir / f"editor-async-navigation-{case}.log"
        log.write_text(output + f"\n[exit {result.returncode}]\n")
        unexpected = [line for line in output.splitlines() if "ERROR:" in line or "leaked at exit" in line
                      or "Leaked instance" in line or ("[godot-kotlin] save " in line and not line.endswith(" result=0"))]
        passed = (result.returncode == 0 and "KOTLIN_ASYNC_NAVIGATION_RESULT failures=0" in output
                  and not unexpected and answer.get("exit") == 0 and answer.get("has_source") and restored)
        if case.startswith("dependency-workspace-"):
            passed = passed and answer.get("has_workspace_guard") is True
        if shutdown is not None:
            passed = passed and shutdown["host_observed_cancellation"] and shutdown["request_directory_removed"] \
                and shutdown["saved_buffer_unchanged"] and shutdown["cancel_seconds"] is not None \
                and shutdown["cancel_seconds"] < 4 and "KOTLIN_ASYNC_NAVIGATION_SHUTDOWN pending=true" in output
        if not passed:
            failures.append(case)
        records.append({"case": case, "passed": passed, "log": log.name, "compiler_answer": answer,
                        "indexed_source_restored": restored,
                        **({"shutdown": shutdown} if shutdown is not None else {}),
                        "sha256": hashlib.sha256(log.read_bytes()).hexdigest(),
                        "witness": [line for line in output.splitlines() if line.startswith(("KOTLIN_ASYNC_NAVIGATION case=", "KOTLIN_ASYNC_NAVIGATION_REOPEN ", "KOTLIN_ASYNC_NAVIGATION_SHUTDOWN ",
                                                                                                   "KOTLIN_ASYNC_NAVIGATION_DISABLED ", "KOTLIN_ASYNC_NAVIGATION_REPATH "))]})
        print(f"ASYNC_NAVIGATION case={case} passed={bool(passed)}", flush=True)
    (args.log_dir / "editor-async-navigation.json").write_text(json.dumps({"passed": not failures,
        "headless": True, "records": records, "failures": failures,
        "engine_version": subprocess.check_output([probe.ROOT / "tools/Godot.app/Contents/MacOS/Godot", "--version"], text=True).strip(),
        "native_library_sha256": hashlib.sha256((probe.ROOT / "test-project/addons/godot-kotlin/bin/debug/libgodot_kotlin_binding.dylib").read_bytes()).hexdigest()}, indent=2) + "\n")
    return bool(failures)


if __name__ == "__main__":
    raise SystemExit(main())
