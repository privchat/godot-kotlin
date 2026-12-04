#!/usr/bin/env python3
"""Compare the terminal debugger's Float32 row values with the same live Kotlin calls."""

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
SCRIPT = "kotlin_float32_rows.kt"

DRIVER = """extends SceneTree

func _initialize() -> void:
    var store = load("res://scripts/kotlin_float32_rows.kt").new()
    var row := [16777217.0, 0.1, -0.0]
    var nullable_row := [null, 16777217.0]
    var rows: Array[Array] = [row, []]
    var nullable_rows: Array[Array] = [nullable_row, []]
    var first = store.call(&"echo_rows", rows)
    var second = store.call(&"echo_strings", {"row": row, "empty": []})
    var third = store.call(&"echo_nullable_rows", nullable_rows)
    var fourth = store.call(&"echo_nullable_strings", {"row": nullable_row, "empty": []})
    var row_63: Array[float] = []
    row_63.resize(63)
    row_63.fill(16777217.0)
    var row_64 := row_63.duplicate()
    row_64.push_back(16777217.0)
    var accepted: Array[Array] = [row_63]
    var over_budget: Array[Array] = [row_64]
    var budget_1 = store.call(&"echo_rows", accepted)
    var budget_2 = store.call(&"echo_rows", over_budget)
    var budget_3 = store.call(&"echo_strings", {"row": row_63})
    var budget_4 = store.call(&"echo_strings", {"row": row_64})
    var rounded: bool = first[0][0] == 16777216.0 and first[0][1] != 0.1 and second["row"][0] == 16777216.0
    var nullable_preserved: bool = third[0][0] == null and third[0][1] == 16777216.0 \
        and fourth["row"][0] == null and fourth["row"][1] == 16777216.0
    var preview_only: bool = budget_1[0].size() == 63 and budget_2[0].size() == 64 \
        and budget_3["row"].size() == 63 and budget_4["row"].size() == 64 \
        and budget_2[0][63] == 16777216.0 and budget_4["row"][63] == 16777216.0
    var huge: Array[Array] = [[0.125], [3.5e38]]
    var bad_nullable: Array[Array] = [[null], [NAN]]
    var null_cell: Array[Array] = [[null]]
    var invalid_1 = store.callv(&"echo_rows", [huge])
    var invalid_2 = store.callv(&"echo_strings", [{"valid": [0.125], "bad": [1.0e-60]}])
    var invalid_3 = store.callv(&"echo_nullable_rows", [bad_nullable])
    var invalid_4 = store.callv(&"echo_nullable_strings", [{"valid": [null], "bad": [1]}])
    var invalid_5 = store.callv(&"echo_rows", [null_cell])
    var refused: bool = invalid_1 == null and invalid_2 == null and invalid_3 == null \
        and invalid_4 == null and invalid_5 == null
    store = null
    print("DEBUG_FLOAT32_ROWS_DONE rounded=", rounded, " nullable=", nullable_preserved,
        " preview_only=", preview_only, " refused=", refused)
    quit(0 if rounded and nullable_preserved and preview_only and refused else 1)
"""

LIMIT = "<collection exceeds debug limit>"
UNAVAILABLE = "<collection unavailable>"
GROUPS = [
    ("echo_rows", [
        ("p typeof(values)", "28"),
        ("p values[0][0] == 16777216.0", "true"),
        ("p values[0][1] != 0.1", "true"),
        ("p typeof(values[0][1])", "3"),
        ("p PackedFloat64Array([values[0][2]]).to_byte_array()[7]", "128"),
        ("p values[1].size()", "0"),
    ]),
    ("echo_strings", [
        ("p typeof(values)", "27"),
        ('p values["row"][0] == 16777216.0', "true"),
        ('p values["empty"].size()', "0"),
    ]),
    ("echo_nullable_rows", [
        ("p typeof(values[0][0])", "0"),
        ("p values[0][1] == 16777216.0", "true"),
    ]),
    ("echo_nullable_strings", [
        ('p typeof(values["row"][0])', "0"),
        ('p values["row"][1] == 16777216.0', "true"),
    ]),
    ("echo_rows", [("p values[0].size()", "63"), ("p values[0][62] == 16777216.0", "true")]),
    ("echo_rows", [("p values", LIMIT)]),
    ("echo_strings", [('p values["row"].size()', "63"), ('p values["row"][62] == 16777216.0', "true")]),
    ("echo_strings", [("p values", LIMIT)]),
    ("echo_rows", [("p values", UNAVAILABLE)]),
    ("echo_strings", [("p values", UNAVAILABLE)]),
    ("echo_nullable_rows", [("p values", UNAVAILABLE)]),
    ("echo_nullable_strings", [("p values", UNAVAILABLE)]),
    ("echo_rows", [("p values", UNAVAILABLE)]),
]

def verify(workspace: Path, log: Path) -> None:
    anchors = {}
    for method, _ in GROUPS:
        source = (workspace / "test-project/scripts" / SCRIPT).read_text().splitlines()
        line, = [index for index, text in enumerate(source, 1) if f"fun {method}(" in text]
        anchors[method] = f"res://scripts/{SCRIPT}:{line}"
    with tempfile.TemporaryDirectory(prefix="godot-kotlin-debug-float32-rows-") as folder:
        project = Path(folder)
        for relative in (EXTENSION, LIBRARY, f"scripts/{SCRIPT}"):
            target = project / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(workspace / "test-project" / relative, target)
        (project / ".godot").mkdir()
        (project / ".godot/extension_list.cfg").write_text(f"res://{EXTENSION}\n")
        (project / "project.godot").write_text("config_version=5\n")
        (project / "driver.gd").write_text(DRIVER)
        commands = "".join("".join(command + "\n" for command, _ in watches) + "c\n" for _, watches in GROUPS)
        result = subprocess.run(
            [workspace / ENGINE, "--headless", "--disable-crash-handler", "-d", "-b", ",".join(anchors.values()),
             "--path", project, "--script", "res://driver.gd"],
            input=commands, capture_output=True, text=True, timeout=45,
        )
    output = result.stdout + result.stderr
    log.write_text(output + f"\n[engine_exit {result.returncode}]\n")
    observed = output.split("Debugger Break, Reason: 'Breakpoint'")[1:]
    marker = "DEBUG_FLOAT32_ROWS_DONE rounded=true nullable=true preview_only=true refused=true"
    diagnostics = [line for line in output.splitlines() if "ERROR:" in line]
    refused = [("echo_rows", "Array"), ("echo_strings", "Dictionary"), ("echo_nullable_rows", "Array"),
               ("echo_nullable_strings", "Dictionary"), ("echo_rows", "Array")]
    expected_diagnostics = [
        f"ERROR: Error calling method from 'callv': 'Resource({SCRIPT})::{method}': "
        f"Cannot convert argument 1 from {kind} to {kind}."
        for method, kind in refused
    ]
    if (result.returncode or diagnostics != expected_diagnostics or "ObjectDB instances were leaked" in output
            or len(observed) != len(GROUPS) or marker not in output):
        raise RuntimeError(f"Wrong terminal stop count, leaked objects, or changed call results; see {log}")
    for stop, (method, watches) in zip(observed, GROUPS, strict=True):
        frame = f"*Frame 0 - {anchors[method]} in function '{method}'"
        rows = [row.rstrip() for row in re.findall(r"^debug> (.*)$", stop, re.M)[:len(watches)]]
        if frame not in stop or rows != [expected for _, expected in watches]:
            raise RuntimeError(f"Wrong Float32 row snapshot in {frame}: {rows}; see {log}")
    print(f"TERMINAL_FLOAT32_ROWS_CONTRACT engine_exit=0 stops={len(observed)} "
          f"watches={sum(len(watches) for _, watches in GROUPS)} rounded=true nullable=true budget_refused=true invalid_refused=true")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, default=ROOT)
    parser.add_argument("--log", type=Path, required=True)
    args = parser.parse_args()
    verify(args.workspace.resolve(), args.log)
