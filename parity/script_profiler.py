#!/usr/bin/env python3
"""Exercise Godot's local script profiler against Kotlin dispatch in a headless copy."""
import argparse
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from script_profiler_capacity import verify_capacity, verify_inherited
from script_profiler_direct import verify_direct

ROOT = Path(__file__).resolve().parents[1]
ENGINE = ROOT / "tools/Godot.app/Contents/MacOS/Godot"
DRIVER = """extends SceneTree

func _initialize() -> void:
    run_probe.call_deferred()

func run_probe() -> void:
    var store := Node.new()
    store.set_script(load("res://scripts/debug_store.kt"))
    root.add_child(store)
    var nested := func(_note: String, _times: int): store.call("debug_bump")
    store.call("debug_bump") # Not part of either profiling session.
    var worker_stores: Array[Object] = []
    for _i in range(2):
        var worker_store := Object.new()
        worker_store.set_script(load("res://scripts/debug_store.kt"))
        worker_stores.append(worker_store)
    for session in range(2):
        EngineDebugger.profiler_enable(&"scripts", true)
        if not EngineDebugger.is_profiling(&"scripts"):
            quit(1)
            return
        var threads: Array[Thread] = []
        for worker_store in worker_stores:
            var thread := Thread.new()
            if thread.start(worker_calls.bind(worker_store, session * 55)) != OK:
                quit(1)
                return
            threads.append(thread)
        var until := Time.get_ticks_msec() + (1250 if session == 0 else 0)
        var count := 0
        while count == 0 or Time.get_ticks_msec() < until:
            store.call("debug_capture", nested, "profile", 3)
            count += 1
            await process_frame
        var worker_count := 0
        for thread in threads:
            var finished := int(thread.wait_to_finish())
            if finished != 11:
                quit(1)
                return
            worker_count += finished
        print("PROFILER_SESSION ", session, " calls=", count, " worker=", worker_count)
        EngineDebugger.profiler_enable(&"scripts", false)
        store.call("debug_bump")
    # Stop and restart while debug_capture is still on the Kotlin stack.
    # The new nested call belongs to the new session. The old surrounding frame does not.
    EngineDebugger.profiler_enable(&"scripts", true)
    store.call("debug_bump")
    var restart := func(_note: String, _times: int):
        print("PROFILER_RESTART before")
        EngineDebugger.profiler_enable(&"scripts", false)
        EngineDebugger.profiler_enable(&"scripts", true)
        return store.call("debug_bump")
    store.call("debug_capture", restart, "restart", 1)
    store.call("debug_capture", nested, "new session", 1)
    print("PROFILER_RESTART after")
    EngineDebugger.profiler_enable(&"scripts", false)
    for worker_store in worker_stores:
        worker_store.free()
    store.free()
    print("PROFILER_RESULT failures=0")
    quit(0)

func worker_calls(store: Object, initial_hits: int) -> int:
    var completed := 0
    for i in range(11):
        if store.call("debug_bump") == initial_hits + (i + 1) * 5:
            completed += 1
    return completed
"""


def main():
    lock = json.loads((ROOT / "tools.lock.json").read_text())
    profiler = (ROOT / "binding/src/nativeMain/kotlin/godot/binding/ScriptProfiler.kt").read_text()
    engine_pin = re.search(r'private const val ENGINE = "([0-9a-f]{40})"', profiler)
    if engine_pin is None or engine_pin.group(1) != lock["engine_commit"]:
        raise RuntimeError("ScriptProfiler ABI guard differs from tools.lock.json")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skip-build", action="store_true", help="use the binding already built in this checkout")
    if not parser.parse_args().skip_build:
        subprocess.run([sys.executable, ROOT / "dev.py", "build"], check=True)
    with tempfile.TemporaryDirectory(prefix="godot-kotlin-profiler-") as directory:
        project = Path(directory) / "project"
        subprocess.run(["cp", "-cR", str(ROOT / "test-project"), str(project)], check=True)
        (project / "profiler_probe.gd").write_text(DRIVER)
        result = subprocess.run([ENGINE, "--headless", "-d", "--max-fps", "60", "--path", project,
                                 "--script", "res://profiler_probe.gd"], input="", capture_output=True,
                                text=True, timeout=30)
    output = result.stdout + result.stderr
    log = ROOT / "logs/development/script-profiler.log"
    log.write_text(output + f"\n[exit {result.returncode}]\n")
    if (result.returncode or lock["engine_commit"][:9] not in output
            or "PROFILER_RESULT failures=0" not in output or "ERROR:" in output):
        raise RuntimeError(f"Godot profiler run failed; see {log}")
    rows = (r"^\d+:res://scripts/debug_store\.kt::(\d+)::(debug_capture|debug_bump)\n"
            r"\s+total: ([\d.eE+-]+)/[^\n]*self: ([\d.eE+-]+)/[^\n]*tcalls: (\d+)")
    sections = re.findall(
        r"PROFILER_SESSION (\d) calls=(\d+) worker=(\d+)\n(ACCUMULATED:[\s\S]*?)(?=BEGIN PROFILING|PROFILER_RESULT)", output)
    if len(sections) != 2:
        raise RuntimeError(f"expected two accumulated reports; see {log}")
    source = (ROOT / "binding/src/scripts/kotlin/debug_store.kt").read_text().splitlines()
    lines = {method: next(str(line) for line, text in enumerate(source, 1) if f"fun {method}(" in text)
             for method in ("debug_capture", "debug_bump")}
    for session, expected, worker, section in sections:
        measured = re.findall(rows, section, re.MULTILINE)
        calls = [(method, count) for _, method, _, _, count in measured]
        if worker != "22" or sorted(calls) != [("debug_bump", str(int(expected) + 22)), ("debug_capture", expected)]:
            raise RuntimeError(f"session {session} expected {expected} main calls and 22 worker calls, got {calls}")
        for line, method, total, self_time, _ in measured:
            if line != lines[method] or not 0 <= float(self_time) <= float(total) or float(total) == 0:
                raise RuntimeError(f"invalid source or timing for {method}; see {log}")
            if method == "debug_capture" and float(self_time) >= float(total):
                raise RuntimeError(f"nested Kotlin time was not excluded from self time; see {log}")
    restart_sections = re.findall(
        r"^PROFILER_RESTART (before|after)\n(ACCUMULATED:[\s\S]*?)(?=BEGIN PROFILING|PROFILER_RESULT)",
        output, re.MULTILINE)
    expected_restart = {
        "before": [("debug_bump", "1")],
        "after": [("debug_bump", "2"), ("debug_capture", "1")],
    }
    if [phase for phase, _ in restart_sections] != ["before", "after"]:
        raise RuntimeError(f"missing profiler restart reports; see {log}")
    for phase, section in restart_sections:
        calls = sorted((method, count) for _, method, _, _, count in re.findall(rows, section, re.MULTILINE))
        if calls != expected_restart[phase]:
            raise RuntimeError(f"profiler restart {phase} expected {expected_restart[phase]}, got {calls}; see {log}")
    frame = output.split("PROFILER_SESSION 0", 1)[0]
    if "FRAME: total:" not in frame or len(re.findall(rows, frame, re.MULTILINE)) < 2:
        raise RuntimeError(f"missing engine-consumed frame samples; see {log}")
    verify_capacity(ROOT, ENGINE, lock["engine_commit"])
    verify_inherited(ROOT, ENGINE, lock["engine_commit"], ROOT / "logs/development/script-profiler-inherited.log")
    verify_direct(ROOT, ENGINE, lock["engine_commit"], ROOT / "logs/development/script-profiler-direct.log")
    print("script profiler: frame samples, exact main/worker counts, in-flight restart, and ABI capacity passed")


if __name__ == "__main__":
    main()
