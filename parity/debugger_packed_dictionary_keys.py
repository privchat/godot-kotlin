#!/usr/bin/env python3
"""Inspect serialized packed array Dictionary keys from a real FileAccess Dictionary."""
import argparse
import hashlib
import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from debugger_member_watches import ENGINE, EXT, LIB, ROOT

SCRIPT = "scripts/kotlin_packed_file_variants.kt"
DRIVER = "parity/packed-file-variants/probe.gd"
FILE_WATCHES = (
    ("p typeof(dictionary)", "27"),
    ("p dictionary.size()", "18"),
    ("p dictionary[PackedByteArray([0, 255])]", "0"),
    ("p dictionary[PackedInt32Array([-2147483648, 2147483647])]", "1"),
    ("p dictionary[PackedInt64Array([-9223372036854775807 - 1, 9223372036854775807])]", "2"),
    ("p dictionary[PackedFloat32Array([-1.25, 0.75])]", "3"),
    ("p dictionary[PackedFloat64Array([-1.0000000001, 0.0000000001])]", "4"),
    ('p dictionary[PackedStringArray(["雪", "", "alpha"])]', "5"),
    ("p dictionary[PackedVector2Array([Vector2(1.5, -2.5)])]", "6"),
    ("p dictionary[PackedVector3Array([Vector3(-1.0, 0.5, 2.0)])]", "7"),
    ("p dictionary[PackedColorArray([Color(0.25, 0.5, 0.75, 1.0)])]", "8"),
    ("p dictionary[PackedVector4Array([Vector4(0.5, -2.0, 3.0, 4.0)])]", "9"),
    ("p dictionary[PackedByteArray([1])]", "bytes"),
    ("p dictionary[PackedInt32Array([1])]", "int32"),
    ("p dictionary[PackedInt64Array([1])]", "int64"),
    ("p dictionary[PackedByteArray()]", "empty_bytes"),
    ("p dictionary[PackedInt32Array()]", "empty_int32"),
    ("p dictionary.has([1])", "false"),
    ("p dictionary[PackedFloat32Array([0.0, dictionary.keys()[15][1]])]", "float32_zeros"),
    ("p dictionary[PackedFloat64Array([0.0, dictionary.keys()[16][1]])]", "float64_zeros"),
    ("p typedKeys.get_typed_key_builtin()", "30"),
    ("p typedKeys.get_typed_value_builtin()", "34"),
    ("p typedKeys[PackedInt32Array([17])][0]", "β"),
)
BOUNDARY_METHOD = "debug_packed_dictionary_boundaries"
BOUNDARY_WATCHES = (
    ("p budgetEdge.keys()[0].size()", "63"),
    ("p budgetEdge.values()[0]", "1"),
    ("p overItems", "<collection exceeds debug limit>"),
    ("p overText", "<collection exceeds debug limit>"),
    ("p invalidText", "<collection unavailable>"),
    ("p rawPacked", "<collection unavailable>"),
)



def verify(workspace: Path, log: Path, baseline: bool) -> None:
    source = (workspace / "test-project" / SCRIPT).read_text().splitlines()
    cases = [("copy_variants", "val keys = indexed", FILE_WATCHES)]
    if not baseline:
        cases.append((BOUNDARY_METHOD, "return budgetEdge.size", BOUNDARY_WATCHES))
    points = []
    for method, marker, watches in cases:
        line, = [i for i, text in enumerate(source, 1) if text.strip().startswith(marker)]
        points.append((f"res://{SCRIPT}:{line}", method, watches))
    with tempfile.TemporaryDirectory(prefix="godot-kotlin-debug-packed-dictionary-keys-") as folder:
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
                f'\tprint("DEBUG_PACKED_KEY_BOUNDARIES passed=", copy.call("{BOUNDARY_METHOD}"))\n' + marker,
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
            or lock["engine_commit"][:9] not in output or "PACKED_FILE_VARIANTS_RESULT failures=0" not in output
            or "keyed=true identical=true snapshot=true cleanup=true" not in output or len(stops) != len(points)
            or not baseline and "DEBUG_PACKED_KEY_BOUNDARIES passed=true" not in output):
        raise RuntimeError(f"Wrong engine build, stop count or runtime result; see {log}")
    for stop, (anchor, method, watches) in zip(stops, points, strict=True):
        frame = f"*Frame 0 - {anchor} in function '{method}'"
        actual = re.findall(r"^debug> (.*)$", stop, re.M)[:len(watches)]
        expected = [value for _, value in watches]
        if frame not in stop or actual != expected:
            raise RuntimeError(f"Wrong PackedArray dictionary keys in {frame}: {actual}; expected {expected}; see {log}")
    count = sum(len(watches) for _, _, watches in points)
    print(f"DEBUG_PACKED_DICTIONARY_KEYS_CONTRACT engine_exit=0 stops={len(stops)} watches={count} runtime_preserved=true")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, default=ROOT)
    parser.add_argument("--log", type=Path, required=True)
    parser.add_argument("--baseline", action="store_true", help="use only the preexisting FileAccess breakpoint")
    args = parser.parse_args()
    verify(args.workspace.resolve(), args.log, args.baseline)
