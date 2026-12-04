#!/usr/bin/env python3
"""Compare the terminal debugger's unsigned row values with the same live Kotlin calls."""

import argparse
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENGINE = "tools/Godot.app/Contents/MacOS/Godot"
EXTENSION = "addons/godot-kotlin/godot_kotlin.gdextension"
LIBRARY = "addons/godot-kotlin/bin/debug/libgodot_kotlin_binding.dylib"
REGULAR = "kotlin_ulong_rows.kt"
NULLABLE = "kotlin_nullable_ulong_rows.kt"

DRIVER = """extends SceneTree

func _initialize() -> void:
    var regular = load("res://scripts/kotlin_ulong_rows.kt").new()
    var nullable = load("res://scripts/kotlin_nullable_ulong_rows.kt").new()
    var raw := [0, 9223372036854775807, -9223372036854775807 - 1, -2, -1]
    var rows: Array[Array] = [raw, []]
    var named := {"values": raw, "empty": []}
    var unsigned_text := "0,9223372036854775807,9223372036854775808,18446744073709551614,18446744073709551615"
    var first = regular.call(&"echo_rows", rows)
    var second = regular.call(&"echo_named_rows", named)
    regular.set(&"namedRows", second)
    var preserved: bool = first == rows and second == named and regular.call(&"describe_named_rows") == unsigned_text
    var nullable_rows: Array[Array] = [[null, -1], []]
    var nullable_named := {"values": [null, -1], "empty": []}
    var third = nullable.call(&"echo_rows", nullable_rows)
    var fourth = nullable.call(&"echo_named_rows", nullable_named)
    var nullable_preserved: bool = third == nullable_rows and fourth == nullable_named
    var row_63: Array[int] = []
    row_63.resize(63)
    row_63.fill(-1)
    var row_64 := row_63.duplicate()
    row_64.push_back(-1)
    var accepted: Array[Array] = [row_63]
    var over_budget: Array[Array] = [row_64]
    var accepted_named := {"row": row_63}
    var over_budget_named := {"row": row_64}
    var budget_1 = regular.call(&"echo_rows", accepted)
    var budget_2 = regular.call(&"echo_rows", over_budget)
    var budget_3 = regular.call(&"echo_named_rows", accepted_named)
    var budget_4 = regular.call(&"echo_named_rows", over_budget_named)
    var preview_only: bool = budget_1 == accepted and budget_2 == over_budget \
        and budget_3 == accepted_named and budget_4 == over_budget_named
    regular = null
    nullable = null
    print("DEBUG_UNSIGNED_ROWS_DONE preserved=", preserved, " nullable=", nullable_preserved, " preview_only=", preview_only)
    quit(0 if preserved and nullable_preserved and preview_only else 1)
"""

WIDE = "18446744073709551615"
LIMIT = "<collection exceeds debug limit>"
GROUPS = [
    (REGULAR, "echo_rows", [
        ("p typeof(input)", "28"),
        ("p input[0][1] == 9223372036854775807", "true"),
        ("p str(input[0][2])", "9223372036854775808"),
        ("p str(input[0][3])", "18446744073709551614"),
        ("p str(input[0][4])", WIDE),
        ("p typeof(input[0][4])", "4"),
    ]),
    (REGULAR, "echo_named_rows", [
        ("p typeof(input)", "27"),
        ('p str(input["values"][4])', WIDE),
        ('p input["empty"].size()', "0"),
    ]),
    (NULLABLE, "echo_rows", [
        ("p typeof(value[0][0])", "0"),
        ("p str(value[0][1])", WIDE),
    ]),
    (NULLABLE, "echo_named_rows", [
        ('p typeof(value["values"][0])', "0"),
        ('p str(value["values"][1])', WIDE),
    ]),
    (REGULAR, "echo_rows", [("p input[0].size()", "63"), ("p str(input[0][62])", WIDE)]),
    (REGULAR, "echo_rows", [("p input", LIMIT)]),
    (REGULAR, "echo_named_rows", [('p input["row"].size()', "63"), ('p str(input["row"][62])', WIDE)]),
    (REGULAR, "echo_named_rows", [("p input", LIMIT)]),
]


def verify(workspace: Path, log: Path) -> None:
    anchors = {}
    for script, method, _ in GROUPS:
        source = (workspace / "test-project/scripts" / script).read_text().splitlines()
        line, = [index for index, text in enumerate(source, 1) if f"fun {method}(" in text]
        anchors[script, method] = f"res://scripts/{script}:{line}"
    with tempfile.TemporaryDirectory(prefix="godot-kotlin-debug-unsigned-rows-") as folder:
        project = Path(folder)
        for relative in (EXTENSION, LIBRARY, f"scripts/{REGULAR}", f"scripts/{NULLABLE}"):
            target = project / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(workspace / "test-project" / relative, target)
        (project / ".godot").mkdir()
        (project / ".godot/extension_list.cfg").write_text(f"res://{EXTENSION}\n")
        (project / "project.godot").write_text("config_version=5\n")
        (project / "driver.gd").write_text(DRIVER)
        commands = "".join("".join(command + "\n" for command, _ in watches) + "c\n" for _, _, watches in GROUPS)
        result = subprocess.run(
            [workspace / ENGINE, "--headless", "--disable-crash-handler", "-d", "-b", ",".join(anchors.values()),
             "--path", project, "--script", "res://driver.gd"],
            input=commands, capture_output=True, text=True, timeout=45,
        )
    output = result.stdout + result.stderr
    log.write_text(output + f"\n[engine_exit {result.returncode}]\n")
    observed = output.split("Debugger Break, Reason: 'Breakpoint'")[1:]
    marker = "DEBUG_UNSIGNED_ROWS_DONE preserved=true nullable=true preview_only=true"
    if (result.returncode or "ERROR:" in output or "ObjectDB instances were leaked" in output
            or len(observed) != len(GROUPS) or marker not in output):
        raise RuntimeError(f"Wrong terminal stop count, leaked objects, or changed call results; see {log}")
    for stop, (script, method, watches) in zip(observed, GROUPS, strict=True):
        frame = f"*Frame 0 - {anchors[script, method]} in function '{method}'"
        rows = [row.rstrip() for row in re.findall(r"^debug> (.*)$", stop, re.M)[:len(watches)]]
        if frame not in stop or rows != [expected for _, expected in watches]:
            raise RuntimeError(f"Wrong unsigned row snapshot in {frame}: {rows}; see {log}")
    print(f"TERMINAL_UNSIGNED_ROWS_CONTRACT engine_exit=0 stops={len(observed)} "
          f"watches={sum(len(watches) for _, _, watches in GROUPS)} copied_wire=true nullable=true budget_refused=true")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, default=ROOT)
    parser.add_argument("--log", type=Path, required=True)
    args = parser.parse_args()
    verify(args.workspace.resolve(), args.log)
