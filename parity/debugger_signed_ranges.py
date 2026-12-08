#!/usr/bin/env python3
"""Read real Kotlin ranges and progressions through the stock Godot terminal debugger."""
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
BASE_DRIVER = """extends SceneTree

func _initialize() -> void:
    _probe.call_deferred()

func _probe() -> void:
    var store: Object = load("res://scripts/break_store.kt").new()
    var passed: bool = store.call("kotlin_private_member_long_range_negative") == "4:3:4:I:co"
"""
BASE = (SCRIPT, "kotlin_private_member_long_range_negative", "// member range negatives", (
    ("p typeof(closed)", "28"), ("p closed.size()", "3"),
    ("p closed[0]", "2"), ("p closed[2]", "4"),
    ("p opened.size()", "2"), ("p opened[1]", "3"),
    ("p inlined.has(4)", "true"),
))
EDGE = (SCRIPT, "kotlin_debug_signed_range_boundaries", "// debug signed range boundary locals", (
    ("p exact.size()", "64"), ("p exact[0]", "-9223372036854775808"), ("p exact[63]", "-9223372036854775745"),
    ("p fullSpan", "<collection exceeds debug limit>"), ("p fullSpan[0]", ""),
    ("p empty.is_empty()", "true"), ("p descending", "[5, 3, 1]"),
    ("p nearMax[0]", "9223372036854775803"), ("p nearMax[2]", "9223372036854775807"),
    ("p nested[0][1]", "2"), ("p nested[1][1]", "3"),
))

CHAR_UNSIGNED = (SCRIPT, "kotlin_debug_char_unsigned_range_boundaries", "// debug char and unsigned range boundary locals", (
    ("p typeof(characters)", "28"), ("p characters[0]", "β"), ("p characters[1]", "α"),
    ("p exact.size()", "64"), ("p exact[63]", "63"),
    ("p unsigned[0]", "4294967295"), ("p unsigned[2]", "4294967291"),
    ("p longValues[0]", "9223372036854775805"), ("p longValues[2]", "9223372036854775807"),
    ("p overflow", "<collection unavailable>"), ("p overflow[0]", ""),
    ("p fullSpan", "<collection exceeds debug limit>"), ("p fullSpan[0]", ""),
    ("p malformed", "<collection unavailable>"), ("p malformed[0]", ""),
    ("p empty.is_empty()", "true"), ("p nested[0][0]", "雪"), ("p nested[1][2]", "5"),
))


FLOATING = (SCRIPT, "kotlin_debug_floating_range_boundaries", "// debug floating range boundary locals", (
    ("p typeof(closedFloat)", "27"), ("p closedFloat.start == 1.25", "true"),
    ("p closedFloat.end_inclusive == 2.5", "true"), ("p closedFloat.empty", "false"),
    ("p closedDouble.start == -3.5", "true"), ("p closedDouble.end_inclusive == -1.25", "true"),
    ("p openFloat.start == 2.25", "true"), ("p openFloat.end_exclusive == 3.5", "true"),
    ('p openFloat.has("end_inclusive")', "false"), ("p openDouble.empty", "true"),
    ("p nonfinite", "<collection unavailable>"), ("p nonfinite.start", ""),
    ("p nested[0].empty", "true"), ("p nested[1].end_exclusive == 2.5", "true"),
    ("p tuple[0][2]", "3"), ("p tuple[1].start == 1.25", "true"),
    ("p tuple[1].end_exclusive == 2.75", "true"), ("p tuple[2][0][1]", "b"),
    ("p array[0].start == -1.25", "true"), ("p array[1][2]", "1"),
    ("p oversizedArray", "<collection exceeds debug limit>"),
    ("p unavailableTuple[0]", ""), ("p unavailableTuple[1]", ""),
    ("p typeof(packedTuple[0])", "31"), ("p packedTuple[0][0]", "-9223372036854775808"),
    ("p packedTuple[0][1]", "9007199254740995"), ("p typeof(packedTuple[1])", "34"),
    ("p packedTuple[1][0]", "雪"), ("p packedTuple[2].coords[0].y == 4.0", "true"),
    ("p typeof(packedArray[0])", "34"), ("p packedArray[0][1]", "β"),
    ("p oversizedPacked", "<tuple exceeds debug limit>"), ("p oversizedPacked[1]", ""),
    ("p oversizedPackedText", "<collection exceeds debug limit>"),
    ("p setTuple[0]", "[9, 2, 5]"), ("p setTuple[1][0]", "雪"),
    ("p setTuple[2].empty.is_empty()", "true"), ("p setArray[0][0][1]", "4"),
    ("p setArray[0][1][0]", "7"), ("p oversizedSet", "<tuple exceeds debug limit>"),
    ("p oversizedSet[1]", ""), ("p rejectedSet[0]", ""), ("p rejectedSet[1]", ""),
    ("p custom", "<collection unavailable>"), ("p custom.start", ""), ("p reads", "0"),
))


def verify(workspace: Path, log: Path, baseline: bool) -> None:
    anchors = []
    cases = (BASE,) if baseline else (BASE, EDGE, CHAR_UNSIGNED, FLOATING)
    for source, name, marker, watches in cases:
        lines = (workspace / "test-project" / source).read_text().splitlines()
        line, = [i for i, text in enumerate(lines, 1) if marker in text]
        anchors.append((f"res://{source}:{line}", name, watches))
    with tempfile.TemporaryDirectory(prefix="godot-kotlin-debug-signed-range-") as folder:
        project = Path(folder)
        sources = (SCRIPT, "scripts/debug_store.kt")
        for relative in (EXT, LIB, *sources):
            target = project / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(workspace / "test-project" / relative, target)
        (project / ".godot").mkdir()
        (project / ".godot/extension_list.cfg").write_text(f"res://{EXT}\n")
        (project / "project.godot").write_text("config_version=5\n")
        driver = BASE_DRIVER
        if not baseline:
            driver += '    passed = passed and store.call("kotlin_debug_signed_range_boundaries") == "64:true:3:2"\n'
            driver += '    passed = passed and store.call("kotlin_debug_char_unsigned_range_boundaries") == "β:64:3:true:2"\n'
            driver += '    passed = passed and store.call("kotlin_debug_floating_range_boundaries") == "0:true:true:false:true:2"\n'
        driver += "    store.free()\n"
        driver += "    print(\"DEBUG_SIGNED_RANGE_RUNTIME preserved=\", passed)\n    quit(0 if passed else 1)\n"
        (project / "driver.gd").write_text(driver)
        commands = "".join("".join(command + "\n" for command, _ in watches) + "c\n" for _, _, watches in anchors)
        result = subprocess.run(
            [workspace / ENGINE, "--headless", "--disable-crash-handler", "-d", "-b",
             ",".join(dict.fromkeys(anchor for anchor, _, _ in anchors)),
             "--path", project, "--log-file", project / "engine.log", "--script", "res://driver.gd"],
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
            or lock["engine_commit"][:9] not in output or "DEBUG_SIGNED_RANGE_RUNTIME preserved=true" not in output
            or len(stops) != len(anchors)):
        raise RuntimeError(f"Wrong engine, stop count or runtime result; see {log}")
    for stop, (anchor, name, watches) in zip(stops, anchors, strict=True):
        actual = re.findall(r"^debug> (.*)$", stop, re.M)[:len(watches)]
        expected = [answer for _, answer in watches]
        frame = f"*Frame 0 - {anchor} in function '{name}'"
        if frame not in stop or actual != expected:
            raise RuntimeError(f"Wrong Kotlin range snapshot in {frame}: {actual}; expected {expected}; see {log}")
    count = sum(len(watches) for _, _, watches in anchors)
    print(f"DEBUG_SIGNED_RANGE_CONTRACT engine_exit=0 stops={len(anchors)} watches={count} runtime_preserved=true")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, default=ROOT)
    parser.add_argument("--log", type=Path, required=True)
    parser.add_argument("--baseline", action="store_true", help="exercise the deployed author range without the boundary fixture")
    args = parser.parse_args()
    verify(args.workspace.resolve(), args.log, args.baseline)
