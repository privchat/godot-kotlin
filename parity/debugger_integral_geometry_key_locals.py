#!/usr/bin/env python3
"""Inspect exact integral geometry keys from a real FileAccess Dictionary."""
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
WATCHES = (
    ("p typeof(dictionary)", "27"),
    ("p dictionary[Vector2i(-2147483648, 2147483647)]", "pair"),
    ("p dictionary[Vector3i(-1, 2, -3)]", "triple"),
    ("p dictionary[Vector4i(4, -5, 6, -7)]", "quad"),
    ("p dictionary[Rect2i(-8, 9, 10, 11)]", "rectangle"),
    ("p dictionary[true]", "bool"),
    ("p dictionary[1]", "int"),
    ("p dictionary.has(Vector2i(-2147483647, 2147483647))", "false"),
    ("p dictionary.has(Vector2(-2147483648, 2147483647))", "false"),
)

def verify(workspace: Path, log: Path) -> None:
    source = (workspace / "test-project" / SCRIPT).read_text().splitlines()
    line, = [i for i, text in enumerate(source, 1) if text.strip().startswith("val bools = dictionary")]
    anchor = f"res://{SCRIPT}:{line}"
    with tempfile.TemporaryDirectory(prefix="godot-kotlin-debug-integral-geometry-keys-") as folder:
        project = Path(folder)
        for relative in (EXT, LIB, SCRIPT):
            target = project / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(workspace / "test-project" / relative, target)
        (project / ".godot").mkdir()
        (project / ".godot/extension_list.cfg").write_text(f"res://{EXT}\n")
        (project / "project.godot").write_text("config_version=5\n")
        (project / "driver.gd").write_text((workspace / DRIVER).read_text().replace("user://", "res://"))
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
            or lock["engine_commit"][:9] not in output or "FILE_INTEGRAL_KEYS_RESULT failures=0" not in output
            or "identical=true cleanup=true" not in output or len(stops) != 1):
        raise RuntimeError(f"Wrong engine build, stop count or runtime result; see {log}")
    frame = f"*Frame 0 - {anchor} in function 'copy_dictionary'"
    actual = re.findall(r"^debug> (.*)$", stops[0], re.M)[:len(WATCHES)]
    expected = [value for _, value in WATCHES]
    if frame not in stops[0] or actual != expected:
        raise RuntimeError(f"Wrong integral geometry keys in {frame}: {actual}; expected {expected}; see {log}")
    print(f"DEBUG_INTEGRAL_GEOMETRY_KEYS_CONTRACT engine_exit=0 stops=1 watches={len(WATCHES)} runtime_preserved=true")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, default=ROOT)
    parser.add_argument("--log", type=Path, required=True)
    args = parser.parse_args()
    verify(args.workspace.resolve(), args.log)
