#!/usr/bin/env python3
"""Inspect detached PackedArrayKey values from a real FileAccess Dictionary."""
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
WATCHES = (
    ("p typeof(valid)", "34"),
    ("p valid.size()", "1"),
    ("p valid[0]", "β"),
    ("p typeof(a)", "32"),
    ("p typeof(b)", "32"),
    ("p a.size()", "3"),
    ("p is_nan(a[1])", "true"),
    ("p is_nan(b[1])", "true"),
    ("p a.to_byte_array()[3]", "128"),
    ("p b.to_byte_array()[3]", "0"),
    ("p a[2] == b[2]", "true"),
    ("p a[2] != 0.1", "true"),
    ("p aliases", "true"),
)

def verify(workspace: Path, log: Path) -> None:
    source = (workspace / "test-project" / SCRIPT).read_text().splitlines()
    line, = [i for i, text in enumerate(source, 1) if text.strip().startswith("return rawList && byteRange")]
    anchor = f"res://{SCRIPT}:{line}"
    with tempfile.TemporaryDirectory(prefix="godot-kotlin-debug-packed-key-values-") as folder:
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
            or lock["engine_commit"][:9] not in output or "PACKED_FILE_VARIANTS_RESULT failures=0" not in output
            or "identical=true snapshot=true cleanup=true" not in output or len(stops) != 1):
        raise RuntimeError(f"Wrong engine build, stop count or runtime result; see {log}")
    frame = f"*Frame 0 - {anchor} in function 'rejects_invalid_keys'"
    actual = re.findall(r"^debug> (.*)$", stops[0], re.M)[:len(WATCHES)]
    expected = [value for _, value in WATCHES]
    if frame not in stops[0] or actual != expected:
        raise RuntimeError(f"Wrong detached packed key Watch values in {frame}: {actual}; expected {expected}; see {log}")
    print(f"DEBUG_PACKED_KEY_VALUE_CONTRACT engine_exit=0 stops=1 watches={len(WATCHES)} runtime_preserved=true")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, default=ROOT)
    parser.add_argument("--log", type=Path, required=True)
    args = parser.parse_args()
    verify(args.workspace.resolve(), args.log)
