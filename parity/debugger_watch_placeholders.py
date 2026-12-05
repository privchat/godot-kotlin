#!/usr/bin/env python3
"""Keep diagnostic placeholder strings out of composite author Watches."""
import argparse
import hashlib
import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from debugger_member_watches import ENGINE, EXT, LIB, ROOT

SCRIPT = "scripts/break_store.kt"
DRIVER = """extends SceneTree

func _initialize() -> void:
    _probe.call_deferred()

func _probe() -> void:
    var store: Object = load("res://scripts/break_store.kt").new()
    var report: String = store.call("kotlin_debug_collection_inspection")
    store.free()
    print("DEBUG_PLACEHOLDER_WATCH runtime_reads=", report)
    quit(0 if report == "0" else 1)
"""
WATCHES = (
    ("p customList", "<collection unavailable>"),
    ("p customMap", "<collection unavailable>"),
    ("p typeof(customList)", ""),
    ("p customList[0]", ""),
    ("p customMap.length()", ""),
    ("p mixedList[1][0]", ""),
    ('p mixedMap["inner"].length()', ""),
    ('p mixedMap["inner"] == null', ""),
    ('p typeof(mixedMap["inner"])', ""),
    ("p mixedList[0]", ""),
    ('p mixedMap["n"]', ""),
    ("p liveList[0]", "7"),
    ('p liveMap["plain"]', "13"),
    ('p "<collection unavailable>"[0]', "<"),
    ('p "<collection unavailable>".length()', "24"),
    ("p false && customList[0]", ""),
)

def verify(workspace: Path, log: Path) -> None:
    source = (workspace / "test-project" / SCRIPT).read_text().splitlines()
    line, = [i for i, text in enumerate(source, 1) if "// ordinary collection debugger stop" in text]
    anchor = f"res://{SCRIPT}:{line}"
    with tempfile.TemporaryDirectory(prefix="godot-kotlin-debug-placeholder-watch-") as folder:
        project = Path(folder)
        for relative in (EXT, LIB, SCRIPT, "scripts/debug_store.kt"):
            target = project / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(workspace / "test-project" / relative, target)
        (project / ".godot").mkdir()
        (project / ".godot/extension_list.cfg").write_text(f"res://{EXT}\n")
        (project / "project.godot").write_text("config_version=5\n")
        (project / "driver.gd").write_text(DRIVER)
        result = subprocess.run(
            [workspace / ENGINE, "--headless", "--disable-crash-handler", "-d", "-b", anchor,
             "--path", project, "--log-file", project / "engine.log", "--script", "res://driver.gd"],
            input="".join(command + "\n" for command, _ in WATCHES) + "c\n",
            capture_output=True, text=True, timeout=45,
        )
    output = result.stdout + result.stderr
    log.write_text(output + f"\n[engine_exit {result.returncode}]\n")
    lock = json.loads((workspace / "tools.lock.json").read_text())
    with log.with_suffix(".sha256").open("w") as hashes:
        for path in (workspace / ENGINE, workspace / "test-project" / LIB):
            with path.open("rb") as stream:
                hashes.write(f"{hashlib.file_digest(stream, 'sha256').hexdigest()}  {path}\n")
    stops = output.split("Debugger Break, Reason: 'Breakpoint'")[1:]
    if (result.returncode or "ERROR:" in output or "ObjectDB instances were leaked" in output
            or lock["engine_commit"][:9] not in output or "DEBUG_PLACEHOLDER_WATCH runtime_reads=0" not in output or len(stops) != 1):
        raise RuntimeError(f"Wrong engine build, stop count or runtime result; see {log}")
    frame = f"*Frame 0 - {anchor} in function 'kotlin_debug_collection_inspection'"
    actual = re.findall(r"^debug> (.*)$", stops[0], re.M)[:len(WATCHES)]
    expected = [value for _, value in WATCHES]
    if frame not in stops[0] or actual != expected:
        raise RuntimeError(f"Wrong debugger placeholder semantics in {frame}: {actual}; expected {expected}; see {log}")
    print(f"DEBUG_PLACEHOLDER_WATCH_CONTRACT engine_exit=0 stops=1 watches={len(WATCHES)} runtime_preserved=true")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, default=ROOT)
    parser.add_argument("--log", type=Path, required=True)
    args = parser.parse_args()
    verify(args.workspace.resolve(), args.log)
