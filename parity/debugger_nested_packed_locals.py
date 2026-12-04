#!/usr/bin/env python3
"""Verify native packed-array types and the shared budget in Kotlin debugger locals."""

import argparse
import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from debugger_member_watches import ENGINE, EXT, LIB, ROOT

SCRIPT = "scripts/kotlin_ogg_packet_pages.kt"
SAMPLE = "two-tone.ogg"
LIMIT = "<collection exceeds debug limit>"
DRIVER = """extends SceneTree

func _initialize() -> void:
    var config = load("res://scripts/kotlin_ogg_packet_pages.kt").new()
    var stream := AudioStreamOggVorbis.load_from_buffer(FileAccess.get_file_as_bytes("res://two-tone.ogg"))
    var sequence := stream.packet_sequence
    var preserved := true
    for width in [58, 59]:
        var packet := PackedByteArray()
        packet.resize(width)
        packet[0] = 128
        packet[width - 1] = 255
        var packets: Array = [packet, PackedByteArray([2, 3]), PackedByteArray()]
        sequence.packet_data = [packets]
        sequence.granule_positions = PackedInt64Array([0])
        var imported: bool = config.call(&"import_stream", stream)
        var stored: Array = config.get(&"pages")
        preserved = preserved and imported and stored.size() == 1 and stored[0] == packets
    var rejected: bool = config.call(&"test_rejected_write", sequence)
    config = null
    stream = null
    sequence = null
    print("DEBUG_NESTED_PACKED_LOCALS preserved=", preserved, " rejected=", rejected)
    quit(0 if preserved and rejected else 1)
"""

IMPORT_WATCHES = [
    ("p typeof(packetPages)", "28"),
    ("p typeof(packetPages[0][0])", "29"),
    ("p packetPages[0][0].size()", "58"),
    ("p packetPages[0][0][0]", "128"),
    ("p packetPages[0][0][57]", "255"),
    ("p packetPages[0][1][1]", "3"),
    ("p typeof(packetPages[0][2])", "29"),
    ("p packetPages[0][2].size()", "0"),
]


def verify(workspace: Path, log: Path) -> None:
    source = (workspace / "test-project" / SCRIPT).read_text().splitlines()
    read_line, = [line for line, text in enumerate(source, 1) if "val positions =" in text]
    write_line, = [line for line, text in enumerate(source, 1) if "val rejected =" in text]
    expected = [
        (read_line, "import_stream", IMPORT_WATCHES),
        (read_line, "import_stream", [("p packetPages", LIMIT)]),
        (write_line, "test_rejected_write", [("p oversize", LIMIT)]),
    ]
    with tempfile.TemporaryDirectory(prefix="godot-kotlin-debug-nested-packed-") as folder:
        project = Path(folder)
        for relative in (EXT, LIB, SCRIPT):
            target = project / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(workspace / "test-project" / relative, target)
        shutil.copy2(workspace / "parity/ogg-packet-pages" / SAMPLE, project / SAMPLE)
        (project / ".godot").mkdir()
        (project / ".godot/extension_list.cfg").write_text(f"res://{EXT}\n")
        (project / "project.godot").write_text("config_version=5\n[debug]\nfile_logging/enable_file_logging=false\n")
        (project / "driver.gd").write_text(DRIVER)
        points = ",".join(f"res://{SCRIPT}:{line}" for line in (read_line, write_line))
        commands = "".join("".join(command + "\n" for command, _ in watches) + "c\n"
                           for _, _, watches in expected)
        result = subprocess.run(
            [workspace / ENGINE, "--headless", "--disable-crash-handler", "-d", "-b", points,
             "--path", project, "--script", "res://driver.gd"],
            input=commands, capture_output=True, text=True, timeout=45,
        )
    output = result.stdout + result.stderr
    log.write_text(output + f"\n[engine_exit {result.returncode}]\n")
    lock = json.loads((workspace / "tools.lock.json").read_text())
    stops = output.split("Debugger Break, Reason: 'Breakpoint'")[1:]
    marker = "DEBUG_NESTED_PACKED_LOCALS preserved=true rejected=true"
    if (result.returncode or "ERROR:" in output or "ObjectDB instances were leaked" in output
            or lock["engine_commit"][:9] not in output or marker not in output
            or len(stops) != len(expected)):
        raise RuntimeError(f"Wrong engine build, stop count or runtime result; see {log}")
    for stop, (line, method, watches) in zip(stops, expected, strict=True):
        frame = f"*Frame 0 - res://{SCRIPT}:{line} in function '{method}'"
        rows = re.findall(r"^debug> (.*)$", stop, re.M)[:len(watches)]
        if frame not in stop or rows != [value for _, value in watches]:
            raise RuntimeError(f"Wrong author frame or packed locals in {frame}: {rows}; see {log}")
    print("DEBUG_NESTED_PACKED_CONTRACT engine_exit=0 stops=3 watches=10 packed_bytes=true "
          "exact_budget=64 over_budget=65 oversized=true game_state_preserved=true")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, default=ROOT)
    parser.add_argument("--log", type=Path, required=True)
    args = parser.parse_args()
    verify(args.workspace.resolve(), args.log)
