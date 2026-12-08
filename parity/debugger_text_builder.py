#!/usr/bin/env python3
"""Read pooled Kotlin StringBuilder snapshots through the stock Godot terminal debugger."""
import argparse
import hashlib
import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from debugger_member_watches import ENGINE, EXT, LIB, ROOT

SCRIPT = "scripts/generic_store.kt"
BOUNDARY = "scripts/break_store.kt"
BASE_DRIVER = """extends SceneTree

func _initialize() -> void:
    _probe.call_deferred()

func _probe() -> void:
    var store := Resource.new()
    store.set_script(load("res://scripts/generic_store.kt"))
    var first: String = store.call("kotlin_top")
    var second: String = store.call("kotlin_top")
    store = null
    var passed := first == "b q 2 2 s" and second == first
"""
BASE = (
    (SCRIPT, "kotlin_top", "val text = sb.toString()", (
        ("p typeof(sb)", "4"), ("p sb.length()", "1"), ("p sb[0]", "b"),
        ('p sb + "!"', "b!"),
    )),
    (SCRIPT, "kotlin_top", 'val pair: Pair<Long, String> = 1L to "x"', (
        ("p sb.length()", "0"), ("p sb.is_empty()", "true"), ('p sb + "!"', "!"),
        ("p text", "b"),
    )),
)
EDGE = (BOUNDARY, "kotlin_debug_text_builder_boundaries", "// debug StringBuilder boundary locals", (
    ("p exact.length()", "4096"), ("p exact[4095]", "β"),
    ("p oversized", "<text exceeds debug limit>"), ("p oversized.length()", ""),
    ("p malformed", "<text unavailable>"), ("p malformed[0]", ""),
    ("p custom", "<text unavailable>"), ("p custom.length()", ""),
    ("p nested[0]", "雪"), ("p nested[1]", "β"),
    ("p tuple[0].length()", "3"), ("p tuple[0][2]", "β"), ("p tuple[1][0]", "応"),
    ("p tuple[2].part", "ok"), ("p tooMuch", "<tuple exceeds debug limit>"), ("p tooMuch[1]", ""),
    ("p invalidTuple[0]", ""), ("p invalidTuple[1]", ""), ("p malformedArray[0]", ""),
    ("p bom", "<text unavailable>"), ("p bomArray[0]", ""),
    ("p plainText.length()", "3"), ("p plainText[2]", "β"), ("p plainNul", "<text unavailable>"),
    ("p plainBom", "<text unavailable>"), ("p plainOversized", "<text exceeds debug limit>"),
    ("p unpaired", "<text unavailable>"), ("p brokenTexts[0]", ""), ("p brokenTuple[1]", ""),
    ("p plainMixed[1][0]", "🙂"),
    ("p typeof(validNames[0])", "21"), ("p typeof(validNames[1])", "22"),
    ('p String(validNames[1]) == "Root/雪:属性"', "true"),
    ("p invalidName", "<text unavailable>"), ("p invalidPath", "<text unavailable>"),
    ("p tooLongPath", "<text exceeds debug limit>"), ("p invalidPacked", "<packed array unavailable>"),
    ("p invalidDynamicPacked", "<collection unavailable>"), ("p invalidDynamicPacked[0]", ""),
    ("p oversizePacked", "<packed array exceeds debug limit>"), ("p invalidKey[1]", ""),
    ("p packedLimits[0][1]", "255"), ("p packedLimits[1][0]", "-2147483648"),
    ("p packedLimits[1][1]", "2147483647"), ("p packedLimits[2][0] == 1.25", "true"),
    ("p is_inf(packedLimits[2][1])", "true"), ("p badByte", "<collection unavailable>"),
    ("p badInt", "<collection unavailable>"), ("p badFloat", "<collection unavailable>"),
    ("p badVector", "<packed array unavailable>"), ("p packedOverflow[0][0]", ""),
    ("p authorReads", "0"),
))

def verify(workspace: Path, log: Path, baseline: bool) -> None:
    anchors = []
    cases = (*BASE, *BASE) if baseline else (*BASE, *BASE, EDGE)
    for source, name, marker, watches in cases:
        lines = (workspace / "test-project" / source).read_text().splitlines()
        line, = [i for i, text in enumerate(lines, 1) if marker in text]
        anchors.append((f"res://{source}:{line}", name, watches))
    with tempfile.TemporaryDirectory(prefix="godot-kotlin-debug-text-builder-") as folder:
        project = Path(folder)
        sources = (SCRIPT,) if baseline else (SCRIPT, BOUNDARY)
        for relative in (EXT, LIB, *sources):
            target = project / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(workspace / "test-project" / relative, target)
        (project / ".godot").mkdir()
        (project / ".godot/extension_list.cfg").write_text(f"res://{EXT}\n")
        (project / "project.godot").write_text("config_version=5\n")
        driver = BASE_DRIVER
        if not baseline:
            driver += """    var fixture: Object = load("res://scripts/break_store.kt").new()
    passed = passed and fixture.call("kotlin_debug_text_builder_boundaries") == "0:4096:4097:1:2"
    fixture.free()
"""
        driver += "    print(\"DEBUG_TEXT_BUILDER_RUNTIME preserved=\", passed)\n    quit(0 if passed else 1)\n"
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
            or lock["engine_commit"][:9] not in output or "DEBUG_TEXT_BUILDER_RUNTIME preserved=true" not in output
            or len(stops) != len(anchors)):
        raise RuntimeError(f"Wrong engine, stop count or runtime result; see {log}")
    for stop, (anchor, name, watches) in zip(stops, anchors, strict=True):
        actual = re.findall(r"^debug> (.*)$", stop, re.M)[:len(watches)]
        expected = [answer for _, answer in watches]
        frame = f"*Frame 0 - {anchor} in function '{name}'"
        if frame not in stop or actual != expected:
            raise RuntimeError(f"Wrong StringBuilder snapshot in {frame}: {actual}; expected {expected}; see {log}")
    count = sum(len(watches) for _, _, watches in anchors)
    print(f"DEBUG_TEXT_BUILDER_CONTRACT engine_exit=0 stops={len(anchors)} watches={count} runtime_preserved=true")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, default=ROOT)
    parser.add_argument("--log", type=Path, required=True)
    parser.add_argument("--baseline", action="store_true", help="exercise the existing pool without the boundary fixture")
    args = parser.parse_args()
    verify(args.workspace.resolve(), args.log, args.baseline)
