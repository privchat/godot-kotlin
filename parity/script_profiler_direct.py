#!/usr/bin/env python3
"""Verify timings for same-instance direct Kotlin calls with authored debugger frames."""
import argparse
import json
import shutil
import tempfile
from pathlib import Path

from script_profiler_capacity import EXT, PROJECT, RECEIVER, WAIT_FOR_TOTAL, run_profile

SCRIPT = "scripts/arity_store.kt"
GAME = """extends SceneTree

func _initialize() -> void:
    run_probe.call_deferred()

func run_probe() -> void:
    var store := Node.new()
    store.set_script(load("res://scripts/arity_store.kt"))
    EngineDebugger.profiler_enable(&"servers", true, [32, false])
    var nested: String = store.call("arity_debug_direct")
    var indirect: String = store.call("kotlin_state")
    var engine_call: int = store.call("arity_plain", 9)
    EngineDebugger.profiler_enable(&"servers", false)
    store.free()
    print("DIRECT_PROFILER_RESULT ", nested, " | ", indirect, " | ", engine_call)
""" + WAIT_FOR_TOTAL + """
    quit(0 if nested == "12:54:98:8:true:87:ba" and indirect == "script=ArityStore marks=0 plain=6" and engine_call == 18 else 1)
"""


def verify_direct(root: Path, engine: Path, engine_commit: str, log: Path) -> None:
    with tempfile.TemporaryDirectory(prefix="godot-kotlin-profiler-direct-") as directory:
        base = Path(directory)
        receiver, game = base / "receiver", base / "game"
        receiver.mkdir()
        (receiver / "project.godot").write_text(PROJECT)
        (receiver / "receiver.gd").write_text(RECEIVER)
        for name in (EXT, "addons/godot-kotlin/bin/debug/libgodot_kotlin_binding.dylib", SCRIPT):
            (game / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(root / "test-project" / name, game / name)
        (game / ".godot").mkdir()
        (game / ".godot/extension_list.cfg").write_text(f"res://{EXT}\n")
        (game / "game.gd").write_text(GAME)
        with log.open("w") as evidence:
            messages = run_profile(engine, receiver, game, 32, engine_commit, evidence)
    signatures = {data[1]: data[0] for kind, data in messages if kind == "servers:function_signature"}
    total, = [data for kind, data in messages if kind == "servers:profile_total"]
    if total[6] != 0 or len(total) != 8 + total[7] or total[7] % 5:
        raise RuntimeError(f"invalid direct profile packet; see {log}")
    rows = {}
    for offset in range(8, len(total), 5):
        identifier, calls, self_time, elapsed, _ = total[offset:offset + 5]
        path, line, method = signatures[identifier].split("::", 2)
        if path != f"res://{SCRIPT}":
            continue
        if method in rows or not 0 <= self_time <= elapsed:
            raise RuntimeError(f"invalid profiler timing or duplicate row for {method}; see {log}")
        rows[method] = (int(line), int(calls), self_time, elapsed)
    expected = {
        "arity_debug_direct": 1, "arity_default_sum": 1, "arity_debug_named": 3,
        "arity_debug_nested": 1, "arity_debug_throwing": 1, "kotlin_state": 1, "arity_plain": 2,
    }
    source = (root / "test-project" / SCRIPT).read_text().splitlines()
    declarations = {method: next(line for line, code in enumerate(source, 1) if f"fun {method}(" in code)
                    for method in expected}
    if {method: row[:2] for method, row in rows.items()} != {
        method: (declarations[method], calls) for method, calls in expected.items()
    }:
        raise RuntimeError(f"incorrect authored direct profile rows {rows}, expected counts {expected}; see {log}")
    # Several children are sub-microsecond; their individually rounded rows can legitimately equal self time.
    _, _, self_time, elapsed = rows["arity_debug_direct"]
    if self_time >= elapsed:
        raise RuntimeError(f"nested time included in arity_debug_direct self duration; see {log}")
    print("DIRECT_PROFILER_CONTRACT declarations=7 named=3 throwing=1 direct_and_engine=2")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, required=True)
    parser.add_argument("--log", type=Path, required=True)
    args = parser.parse_args()
    workspace = args.workspace.resolve()
    version = json.loads((workspace / "tools.lock.json").read_text())["engine_commit"]
    verify_direct(workspace, workspace / "tools/Godot.app/Contents/MacOS/Godot", version, args.log)
