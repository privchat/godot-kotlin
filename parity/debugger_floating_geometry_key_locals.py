#!/usr/bin/env python3
"""Inspect floating geometry and typed Dictionary keys from a real FileAccess Dictionary."""
import argparse
import hashlib
import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from debugger_member_watches import ENGINE, EXT, LIB, ROOT

SCRIPT = "scripts/kotlin_file_integral_keys.kt"
DRIVER = "parity/file-integral-keys/probe.gd"
FILE_WATCHES = (
    ("p typeof(floating)", "27"),
    ("p floating.size()", "12"),
    ("p floating[Vector2(0.1, -2.25)]", "v2"),
    ("p floating[Vector3(3.5, -4.25, 5.125)]", "v3"),
    ("p floating[Vector4(-1.125, 0.25, 2.5, 4.0)]", "v4"),
    ("p floating[Rect2(-2.5, 3.25, 6.5, 4.25)]", "rect"),
    ("p floating[Quaternion(0.125, 0.25, -0.5, 0.875)]", "quat"),
    ("p floating[Plane(0.25, 1.0, -0.5, 2.75)]", "plane"),
    ("p floating[AABB(Vector3(1.5, -2.5, 3.5), Vector3(4.25, 5.5, 6.75))]", "aabb"),
    ("p floating[basis]", "basis"),
    ("p floating[transform2D]", "t2"),
    ("p floating[transform3D]", "t3"),
    ("p floating[projection]", "projection"),
    ("p floating[color]", "color"),
    ("p floating.has(Vector2(0.1, 2.25))", "false"),
    ("p typeof(typed)", "27"),
    ("p typed.get_typed_key_builtin()", "5"),
    ("p typed.get_typed_value_builtin()", "7"),
    ("p typed[Vector2(0.0, 4.5)].size.x", "6.5"),
    ("p typed[Vector2(-0.0, 4.5)].size.x", "6.5"),
    ("p typed[typed.keys()[1]].size.x", "6.5"),
    ("p typed.size()", "2"),
)

BOUNDARY_METHOD = "debug_floating_dictionary_boundaries"
BOUNDARY_WATCHES = (
    ("p distinct.size()", "3"),
    ("p distinct[Vector2(0.1, 1.0)]", "1"),
    ("p distinct[Vector2(-0.0, 1.0)]", "2"),
    ("p distinct[Vector3(0.0, 1.0, 0.0)]", "3"),
    ("p roundedAlias", "<collection unavailable>"),
    ("p signedZeroAlias", "<collection unavailable>"),
    ("p overflow", "<collection unavailable>"),
    ("p nanKey", "<collection unavailable>"),
)


def verify(workspace: Path, log: Path, baseline: bool) -> None:
    source = (workspace / "test-project" / SCRIPT).read_text().splitlines()
    cases = [("copy_dictionary", "val copiedMath = floating", FILE_WATCHES)]
    if not baseline:
        cases.append((BOUNDARY_METHOD, "return distinct.size", BOUNDARY_WATCHES))
    points = []
    for method, marker, watches in cases:
        line, = [i for i, text in enumerate(source, 1) if text.strip().startswith(marker)]
        points.append((f"res://{SCRIPT}:{line}", method, watches))
    with tempfile.TemporaryDirectory(prefix="godot-kotlin-debug-floating-geometry-keys-") as folder:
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
                f'\tprint("DEBUG_GEOMETRY_BOUNDARIES passed=", copy.call("{BOUNDARY_METHOD}"))\n' + marker,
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
            or lock["engine_commit"][:9] not in output or "FILE_INTEGRAL_KEYS_RESULT failures=0" not in output
            or "identical=true cleanup=true" not in output or len(stops) != len(points)
            or not baseline and "DEBUG_GEOMETRY_BOUNDARIES passed=true" not in output):
        raise RuntimeError(f"Wrong engine build, stop count or runtime result; see {log}")
    for stop, (anchor, method, watches) in zip(stops, points, strict=True):
        frame = f"*Frame 0 - {anchor} in function '{method}'"
        actual = re.findall(r"^debug> (.*)$", stop, re.M)[:len(watches)]
        expected = [value for _, value in watches]
        if frame not in stop or actual != expected:
            raise RuntimeError(f"Wrong floating geometry dictionary keys in {frame}: {actual}; expected {expected}; see {log}")
    count = sum(len(watches) for _, _, watches in points)
    print(f"DEBUG_FLOATING_GEOMETRY_KEYS_CONTRACT engine_exit=0 stops={len(stops)} watches={count} runtime_preserved=true")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, default=ROOT)
    parser.add_argument("--log", type=Path, required=True)
    parser.add_argument("--baseline", action="store_true", help="use only the preexisting FileAccess breakpoint")
    args = parser.parse_args()
    verify(args.workspace.resolve(), args.log, args.baseline)
