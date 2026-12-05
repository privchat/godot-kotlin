#!/usr/bin/env python3
"""Inspect detached typed Array and Dictionary keys from a real FileAccess Dictionary."""
import argparse
import hashlib
import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from debugger_member_watches import ENGINE, EXT, LIB, ROOT

SCRIPT = "scripts/kotlin_file_dictionary_keys.kt"
DRIVER = "parity/file-dictionary-keys/probe.gd"
FILE_WATCHES = (
    ("p typeof(ordered)", "28"),
    ("p ordered.size()", "4"),
    ("p ordered[1]", "雪"),
    ("p ordered[2][0]", "9"),
    ("p typeof(ordered[3])", "30"),
    ("p typed.is_typed()", "true"),
    ("p typed.get_typed_builtin()", "2"),
    ("p typed[0]", "3"),
    ("p typeof(first)", "27"),
    ("p first.get_typed_key_builtin()", "4"),
    ("p first.get_typed_value_builtin()", "2"),
    ('p first.keys()[0]', "a"),
    ('p reverse.keys()[0]', "b"),
    ("p arrayValue.get_typed_value_builtin()", "28"),
    ('p arrayValue["array"][1]', "8"),
)
BOUNDARY_METHOD = "debug_compound_dictionary_boundaries"
BOUNDARY_WATCHES = (
    ("p mixed.size()", "5"),
    ('p mixed[{"a": 1, "b": 2}]', "forward"),
    ('p mixed[{"b": 2, "a": 1}]', "reverse"),
    ('p mixed[[{"a": 1, "b": 2}]]', "array"),
    ('p mixed.has([{"b": 2, "a": 1}])', "false"),
    ("p mixed[[1, null]]", "integer"),
    ("p mixed[[1.0, null]]", "float"),
    ("p asArray.get_typed_builtin()", "27"),
    ("p asArray[0].get_typed_value_builtin()", "2"),
    ("p budgetEdge.keys()[0].size()", "63"),
    ("p budgetEdge.values()[0]", "fits"),
    ("p overItems", "<collection exceeds debug limit>"),
    ("p overText", "<collection exceeds debug limit>"),
    ("p invalidText", "<collection unavailable>"),
    ("p aliased", "<collection unavailable>"),
    ("p liveObjects", "<collection unavailable>"),
    ("p liveSignals", "<collection unavailable>"),
)



def verify(workspace: Path, log: Path, baseline: bool) -> None:
    source = (workspace / "test-project" / SCRIPT).read_text().splitlines()
    cases = [("copy_dictionary", "val childForward = DictionaryVariantKey.create", FILE_WATCHES)]
    if not baseline:
        cases.append((BOUNDARY_METHOD, "return budgetEdge.size", BOUNDARY_WATCHES))
    points = []
    for method, marker, watches in cases:
        line, = [i for i, text in enumerate(source, 1) if text.strip().startswith(marker)]
        points.append((f"res://{SCRIPT}:{line}", method, watches))
    with tempfile.TemporaryDirectory(prefix="godot-kotlin-debug-compound-dictionary-keys-") as folder:
        project = Path(folder)
        for relative in (EXT, LIB, SCRIPT):
            target = project / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(workspace / "test-project" / relative, target)
        (project / ".godot").mkdir()
        (project / ".godot/extension_list.cfg").write_text(f"res://{EXT}\n")
        (project / "project.godot").write_text("config_version=5\n")
        driver = (workspace / DRIVER).read_text().replace("user://", "res://")
        if not baseline:
            marker = "\tvar source_removed"
            assert driver.count(marker) == 1
            driver = driver.replace(
                marker,
                f'\tprint("DEBUG_COMPOUND_KEY_BOUNDARIES passed=", copy.call("{BOUNDARY_METHOD}"))\n' + marker,
            )
        (project / "driver.gd").write_text(driver)
        commands = "".join("".join(command + "\n" for command, _ in watches) + "c\n" for _, _, watches in points)
        result = subprocess.run(
            [workspace / ENGINE, "--headless", "--disable-crash-handler", "-d", "-b",
             ",".join(anchor for anchor, _, _ in points),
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
            or lock["engine_commit"][:9] not in output or "FILE_DICTIONARY_KEYS_RESULT failures=0" not in output
            or "identical=true cleanup=true" not in output or len(stops) != len(points)
            or not baseline and "DEBUG_COMPOUND_KEY_BOUNDARIES passed=true" not in output):
        raise RuntimeError(f"Wrong engine build, stop count or runtime result; see {log}")
    for stop, (anchor, method, watches) in zip(stops, points, strict=True):
        frame = f"*Frame 0 - {anchor} in function '{method}'"
        actual = re.findall(r"^debug> (.*)$", stop, re.M)[:len(watches)]
        expected = [value for _, value in watches]
        if frame not in stop or actual != expected:
            raise RuntimeError(f"Wrong detached compound key preview in {frame}: {actual}; expected {expected}; see {log}")
    count = sum(len(watches) for _, _, watches in points)
    print(f"DEBUG_COMPOUND_DICTIONARY_KEYS_CONTRACT engine_exit=0 stops={len(stops)} watches={count} runtime_preserved=true")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, default=ROOT)
    parser.add_argument("--log", type=Path, required=True)
    parser.add_argument("--baseline", action="store_true", help="use only the preexisting FileAccess breakpoint")
    args = parser.parse_args()
    verify(args.workspace.resolve(), args.log, args.baseline)
