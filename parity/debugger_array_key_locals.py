#!/usr/bin/env python3
"""Check the stock Godot terminal debugger's Array-of-text keys for contextual Translation messages."""
import argparse
import hashlib
import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from debugger_member_watches import ENGINE, EXT, LIB, ROOT

SCRIPT = "scripts/api_store.kt"
DRIVER = """extends SceneTree

func _initialize() -> void:
    var store = load("res://scripts/api_store.kt").new()
    get_root().add_child(store)
    var translation := Translation.new()
    translation.messages = {["ctx1", "shared"]: ["打开"], ["ctx2", "shared"]: ["开门"]}
    var state := str(store.call(&"api_array_key_dictionary", translation.get_instance_id()))
    var boundaries := true
    if store.has_method(&"api_debug_array_key_preview"):
        boundaries = store.call(&"api_debug_array_key_preview")
    var preserved := translation.messages.size() == 2 and translation.get_message("shared", "ctx1") == "打开"
    preserved = preserved and translation.get_message("shared", "ctx2") == "开门"
    preserved = preserved and state == "size=2 rows=ctx1|shared=>打开;ctx2|shared=>开门 ctx1=打开 key_is_list=true"
    store.free()
    translation = null
    print("DEBUG_ARRAY_KEYS preserved=", preserved and boundaries)
    quit(0 if preserved and boundaries else 1)
"""
BASE = ("api_array_key_dictionary", "val rows = messages.entries.map", (
    ("p typeof(messages)", "27"),
    ("p typeof(messages.keys()[0])", "28"),
    ("p typeof(messages.keys()[0][0])", "4"),
    ('p messages[["ctx1", "shared"]][0]', "打开"),
    ('p messages[["ctx2", "shared"]][0]', "开门"),
))
BOUNDARIES = ("api_debug_array_key_preview", "return exact.size", (
    ("p exactlyFull.keys()[0].size()", "63"),
    ("p exactlyFull.values()[0]", "7"),
    ("p overItems", "<collection exceeds debug limit>"),
    ("p overText", "<collection exceeds debug limit>"),
    ('p exact[[]]', "1"),
    ('p exact[["📖", "Open"]]', "2"),
    ('p exact["not an array"]', "3"),
    ("p aliased", "<collection unavailable>"),
    ("p nestedKey", "<collection unavailable>"),
    ("p invalidText", "<collection unavailable>"),
))

def verify(workspace: Path, log: Path, baseline: bool) -> None:
    source = (workspace / "test-project" / SCRIPT).read_text().splitlines()
    points = []
    for method, marker, watches in (BASE,) if baseline else (BASE, BOUNDARIES):
        line, = [i for i, text in enumerate(source, 1) if text.strip().startswith(marker)]
        points.append((f"res://{SCRIPT}:{line}", method, watches))
    with tempfile.TemporaryDirectory(prefix="godot-kotlin-debug-array-keys-") as folder:
        project = Path(folder)
        for relative in (EXT, LIB, SCRIPT):
            target = project / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(workspace / "test-project" / relative, target)
        (project / ".godot").mkdir()
        (project / ".godot/extension_list.cfg").write_text(f"res://{EXT}\n")
        (project / "project.godot").write_text("config_version=5\n")
        (project / "driver.gd").write_text(DRIVER)
        commands = "".join("".join(command + "\n" for command, _ in rows) + "c\n" for _, _, rows in points)
        result = subprocess.run(
            [workspace / ENGINE, "--headless", "--disable-crash-handler", "-d", "-b",
             ",".join(anchor for anchor, _, _ in points), "--path", project,
             "--log-file", project / "engine.log", "--script", "res://driver.gd"],
            input=commands, capture_output=True, text=True, timeout=45,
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
            or lock["engine_commit"][:9] not in output or "DEBUG_ARRAY_KEYS preserved=true" not in output
            or len(stops) != len(points)):
        raise RuntimeError(f"Wrong engine build, stop count or runtime result; see {log}")
    for stop, (anchor, method, watches) in zip(stops, points, strict=True):
        frame = f"*Frame 0 - {anchor} in function '{method}'"
        rows = re.findall(r"^debug> (.*)$", stop, re.M)[:len(watches)]
        expected = [value for _, value in watches]
        if frame not in stop or rows != expected:
            raise RuntimeError(f"Wrong text Array key snapshot in {frame}: {rows}; expected {expected}; see {log}")
    count = sum(len(watches) for _, _, watches in points)
    print(f"DEBUG_ARRAY_KEYS_CONTRACT engine_exit=0 stops={len(stops)} watches={count} runtime_preserved=true")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, default=ROOT)
    parser.add_argument("--log", type=Path, required=True)
    parser.add_argument("--baseline", action="store_true", help="test the existing API breakpoint before boundary fixture deployment")
    args = parser.parse_args()
    verify(args.workspace.resolve(), args.log, args.baseline)
