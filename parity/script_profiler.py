#!/usr/bin/env python3
"""Exercise Godot's local script profiler against Kotlin dispatch in a headless copy."""
import re
import subprocess
import sys
import tempfile
from pathlib import Path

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
    for session in range(2):
        EngineDebugger.profiler_enable(&"scripts", true)
        if not EngineDebugger.is_profiling(&"scripts"):
            quit(1)
            return
        var until := Time.get_ticks_msec() + (1250 if session == 0 else 0)
        var count := 0
        while count == 0 or Time.get_ticks_msec() < until:
            store.call("debug_capture", nested, "profile", 3)
            count += 1
            await process_frame
        print("PROFILER_SESSION ", session, " calls=", count)
        EngineDebugger.profiler_enable(&"scripts", false)
        store.call("debug_bump")
    store.free()
    print("PROFILER_RESULT failures=0")
    quit(0)
"""


def main():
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
    if result.returncode or "PROFILER_RESULT failures=0" not in output or "ERROR:" in output:
        raise RuntimeError(f"Godot profiler run failed; see {log}")
    rows = (r"^\d+:res://scripts/debug_store\.kt::(\d+)::(debug_capture|debug_bump)\n"
            r"\s+total: ([\d.eE+-]+)/[^\n]*self: ([\d.eE+-]+)/[^\n]*tcalls: (\d+)")
    sections = re.findall(
        r"PROFILER_SESSION (\d) calls=(\d+)\n(ACCUMULATED:[\s\S]*?)(?=BEGIN PROFILING|PROFILER_RESULT)", output)
    if len(sections) != 2:
        raise RuntimeError(f"expected two accumulated reports; see {log}")
    source = (ROOT / "binding/src/scripts/kotlin/debug_store.kt").read_text().splitlines()
    lines = {method: next(str(line) for line, text in enumerate(source, 1) if f"fun {method}(" in text)
             for method in ("debug_capture", "debug_bump")}
    for session, expected, section in sections:
        measured = re.findall(rows, section, re.MULTILINE)
        calls = [(method, count) for _, method, _, _, count in measured]
        if sorted(calls) != [("debug_bump", expected), ("debug_capture", expected)]:
            raise RuntimeError(f"session {session} expected {expected} calls for both Kotlin methods, got {calls}")
        for line, method, total, self_time, _ in measured:
            if line != lines[method] or not 0 <= float(self_time) <= float(total) or float(total) == 0:
                raise RuntimeError(f"invalid source or timing for {method}; see {log}")
            if method == "debug_capture" and float(self_time) >= float(total):
                raise RuntimeError(f"nested Kotlin time was not excluded from self time; see {log}")
    frame = output.split("PROFILER_SESSION 0", 1)[0]
    if "FRAME: total:" not in frame or len(re.findall(rows, frame, re.MULTILINE)) < 2:
        raise RuntimeError(f"missing engine-consumed frame samples; see {log}")
    print("script profiler: frame samples, exact accumulated call counts, and restart reset passed")


if __name__ == "__main__":
    main()
