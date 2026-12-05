#!/usr/bin/env python3
"""Inspect exact serialized FLOAT keys from a real FileAccess Dictionary."""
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
WATCHES = (
    ("p typeof(floats)", "27"),
    ("p floats.size()", "5"),
    ("p floats.get_typed_key_builtin()", "3"),
    ("p floats.get_typed_value_builtin()", "4"),
    ("p floats[1.0000000000000002]", "precision"),
    ("p floats.has(1.0)", "false"),
    ("p floats[0.0]", "zero"),
    ("p floats[-0.0]", "zero"),
    ("p floats[NAN]", "nan"),
    ("p floats[INF]", "positive"),
    ("p floats[-INF]", "negative"),
    ("p PackedFloat64Array([floats.keys()[1]]).to_byte_array()[7]", "128"),
    ("p PackedFloat64Array([floats.keys()[2]]).to_byte_array()[0]", "1"),
)

def verify(workspace: Path, log: Path) -> None:
    source = (workspace / "test-project" / SCRIPT).read_text().splitlines()
    line, = [i for i, text in enumerate(source, 1) if text.strip().startswith("val floating = floats.keyType")]
    anchor = f"res://{SCRIPT}:{line}"
    with tempfile.TemporaryDirectory(prefix="godot-kotlin-debug-file-float-keys-") as folder:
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
            or lock["engine_commit"][:9] not in output or "FILE_DICTIONARY_KEYS_RESULT failures=0" not in output
            or "identical=true cleanup=true" not in output or len(stops) != 1):
        raise RuntimeError(f"Wrong engine build, stop count or runtime result; see {log}")
    frame = f"*Frame 0 - {anchor} in function 'copy_dictionary'"
    actual = re.findall(r"^debug> (.*)$", stops[0], re.M)[:len(WATCHES)]
    expected = [value for _, value in WATCHES]
    if frame not in stops[0] or actual != expected:
        raise RuntimeError(f"Wrong serialized FLOAT Watch values in {frame}: {actual}; expected {expected}; see {log}")
    print(f"DEBUG_FILE_FLOAT_KEYS_CONTRACT engine_exit=0 stops=1 watches={len(WATCHES)} runtime_preserved=true")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, default=ROOT)
    parser.add_argument("--log", type=Path, required=True)
    args = parser.parse_args()
    verify(args.workspace.resolve(), args.log)
