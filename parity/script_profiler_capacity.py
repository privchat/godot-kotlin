"""Verify which Kotlin samples survive Godot’s remote profiler buffer limit."""
import argparse
import json
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

EXT = "addons/godot-kotlin/godot_kotlin.gdextension"
PROJECT = "config_version=5\n[debug]\nfile_logging/enable_file_logging=false\n"
# Inline the wait so another GDScript function cannot consume a profiler slot.
WAIT_FOR_TOTAL = """    # Keep the debug transport alive until the receiver has read profile_total.
    var deadline := Time.get_ticks_msec() + 10000
    while not FileAccess.file_exists("res://profile.received"):
        if Time.get_ticks_msec() >= deadline:
            push_error("No acknowledgement for servers:profile_total")
            quit(1)
            return
        await process_frame"""
GAME = """extends SceneTree

func _initialize() -> void:
    run_probe.call_deferred()

func run_probe() -> void:
    var store := Node.new()
    store.set_script(load("res://scripts/debug_store.kt"))
    var slow := func(_note: String, _times: int): OS.delay_msec(60)
    EngineDebugger.profiler_enable(&"servers", true, [16, false])
    store.call("debug_bump")
    store.call("debug_capture", slow, "ranked", 1)
    EngineDebugger.profiler_enable(&"servers", false)
    store.free()
""" + WAIT_FOR_TOTAL + """
    quit()
"""
INHERITED_GAME = """extends SceneTree

func _initialize() -> void:
    run_probe.call_deferred()

func run_probe() -> void:
    var base: Node2D = load("res://scripts/cross_target.kt").new()
    var derived: Node2D = load("res://scripts/cross_heir.kt").new()
    EngineDebugger.profiler_enable(&"servers", true, [32, false])
    var first: int = base.call("kotlin_buff", 2)
    var second: int = derived.call("kotlin_buff", 3)
    var third: int = derived.call("kotlin_buff", 4)
    if int(ProjectSettings.get_setting("debug/settings/profiler/max_functions")) == 6:
        for _i in range(48):
            base.call("kotlin_buff", 0)
            derived.call("kotlin_buff", 0)
    var base_state: String = base.call("kotlin_state")
    var derived_state: String = derived.call("kotlin_state")
    EngineDebugger.profiler_enable(&"servers", false)
    base.free()
    derived.free()
    print("INHERITED_PROFILER_RESULT ", first, ":", second, ":", third, " | ", base_state, " | ", derived_state)
""" + WAIT_FOR_TOTAL + """
    quit(0 if first == 12 and second == 13 and third == 17 and base_state.begins_with("script=CrossTarget") and derived_state.begins_with("script=CrossHeir") else 1)
"""
RECEIVER = """extends SceneTree

func _initialize() -> void:
    receive.call_deferred()

func receive() -> void:
    var server := TCPServer.new()
    if server.listen(0, "127.0.0.1") != OK:
        quit(1)
        return
    var port_file := FileAccess.open("res://port", FileAccess.WRITE)
    port_file.store_string(str(server.get_local_port()))
    port_file.close()
    while not server.is_connection_available():
        await process_frame
    var packets := PacketPeerStream.new()
    packets.stream_peer = server.take_connection()
    while true:
        while packets.get_available_packet_count() == 0:
            await process_frame
        var message: Array = packets.get_var(false)
        if message[0] == "servers:function_signature" or message[0] == "servers:profile_total":
            print(JSON.stringify([message[0], message[2]]))
        if message[0] == "servers:profile_total":
            var ack := FileAccess.open(OS.get_cmdline_user_args()[0], FileAccess.WRITE)
            ack.close()
            quit(0)
            return
"""

def verify_capacity(root: Path, engine: Path, engine_commit: str) -> None:
    with tempfile.TemporaryDirectory(prefix="godot-kotlin-profiler-capacity-") as directory:
        base = Path(directory)
        receiver = base / "receiver"
        receiver.mkdir()
        (receiver / "project.godot").write_text(PROJECT)
        (receiver / "receiver.gd").write_text(RECEIVER)
        game = base / "game"
        for name in (EXT, "addons/godot-kotlin/bin/debug/libgodot_kotlin_binding.dylib", "scripts/debug_store.kt"):
            (game / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(root / "test-project" / name, game / name)
        (game / ".godot").mkdir()
        (game / ".godot/extension_list.cfg").write_text(f"res://{EXT}\n")
        (game / "game.gd").write_text(GAME)
        log = root / "logs/development/script-profiler-capacity.log"
        # In the control GDScript contributes four rows. This leaves two Kotlin ABI slots.
        # Verify that capacity before reducing it to the one slot needed for the ranking check.
        with log.open("w") as evidence:
            full = run_profile(engine, receiver, game, 6, engine_commit, evidence)
            retained = check_profile(full, 6, {"debug_bump", "debug_capture"})
            if not 0 <= retained["debug_bump"] < retained["debug_capture"]:
                raise RuntimeError(f"invalid profiler timing order; see {log}")
            limited = run_profile(engine, receiver, game, 5, engine_commit, evidence)
            check_profile(limited, 5, {"debug_capture"})
        print(f"script profiler capacity: hottest Kotlin method retained in one ABI slot; see {log}")


def run_profile(engine, receiver, game, capacity, engine_commit, evidence):
    (game / "project.godot").write_text(PROJECT + f"settings/profiler/max_functions={capacity}\n")
    port_file = receiver / "port"
    port_file.unlink(missing_ok=True)
    ack = game.resolve() / "profile.received"
    ack.unlink(missing_ok=True)
    host = subprocess.Popen([engine, "--headless", "--path", receiver, "--script", "res://receiver.gd", "--", str(ack)],
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    try:
        for _ in range(200):
            if port_file.exists() and (port := port_file.read_text().strip()):
                break
            if host.poll() is not None:
                raise RuntimeError(f"profiler receiver exited before listening: {host.communicate()[0]}")
            time.sleep(0.05)
        else:
            raise RuntimeError("profiler receiver did not listen")
        result = subprocess.run([engine, "--headless", "--path", game, "--remote-debug",
                                 f"tcp://127.0.0.1:{port}", "--script", "res://game.gd"],
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=20)
        evidence.write(f"capacity={capacity} game_exit={result.returncode}\n{result.stdout}\n")
        if result.returncode or engine_commit[:9] not in result.stdout or "ERROR:" in result.stdout:
            raise RuntimeError(f"profiler game failed at capacity {capacity}; see {evidence.name}")
        output = host.communicate(timeout=10)[0]
        evidence.write(f"receiver_exit={host.returncode}\n{output}\n")
        if host.returncode or engine_commit[:9] not in output or "ERROR:" in output:
            raise RuntimeError(f"profiler receiver failed; see {evidence.name}")
        return [json.loads(line) for line in output.splitlines() if line.startswith('["servers:')]
    finally:
        if host.poll() is None:
            host.kill()
            output = host.communicate()[0]
            evidence.write(f"receiver_killed={host.returncode}\n{output}\n")


def check_profile(messages, capacity, expected):
    signatures = {}
    totals = []
    for kind, data in messages:
        if kind == "servers:function_signature":
            signature, identifier = data
            signatures[identifier] = signature
        elif kind == "servers:profile_total":
            totals.append(data)
    # The final report contains no server categories, then five fields per script row.
    if len(totals) != 1 or totals[0][6:8] != [0, 5 * capacity] or len(totals[0]) != 8 + 5 * capacity:
        raise RuntimeError(f"invalid final profiler report for capacity {capacity}")
    ranked = {}
    other_rows = 0
    for index in range(8, len(totals[0]), 5):
        identifier, calls, self_time, total, _ = totals[0][index:index + 5]
        path, _, method = signatures[identifier].split("::", 2)
        if path == "res://scripts/debug_store.kt":
            if calls != 1 or method in ranked or not 0 <= self_time <= total:
                raise RuntimeError(f"invalid Kotlin profiler row for {method}")
            ranked[method] = total
        elif path == "res://game.gd":
            other_rows += 1
    if set(ranked) != expected or other_rows != 4 or ranked["debug_capture"] < 0.05:
        raise RuntimeError(f"profiler capacity {capacity} returned wrong rows: {ranked}")
    return ranked

def verify_inherited(root: Path, engine: Path, engine_commit: str, log: Path) -> None:
    with tempfile.TemporaryDirectory(prefix="godot-kotlin-profiler-inherited-") as directory:
        base = Path(directory)
        receiver, game = base / "receiver", base / "game"
        receiver.mkdir()
        (receiver / "project.godot").write_text(PROJECT)
        (receiver / "receiver.gd").write_text(RECEIVER)
        for name in (EXT, "addons/godot-kotlin/bin/debug/libgodot_kotlin_binding.dylib",
                     "scripts/cross_target.kt", "scripts/cross_heir.kt"):
            (game / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(root / "test-project" / name, game / name)
        (game / ".godot").mkdir()
        (game / ".godot/extension_list.cfg").write_text(f"res://{EXT}\n")
        (game / "game.gd").write_text(INHERITED_GAME)
        with log.open("w") as evidence:
            full = run_profile(engine, receiver, game, 32, engine_commit, evidence)
            limited = run_profile(engine, receiver, game, 6, engine_commit, evidence)
    check_inherited(root, full, 3, log)
    check_inherited(root, limited, 99, log)
    print("INHERITED_PROFILER_CONTRACT declarations=3 inherited_calls=3,99 overrides=2 constrained_slots=3")


def check_inherited(root: Path, messages: list, inherited_calls: int, log: Path) -> None:
    signatures = {data[1]: data[0] for kind, data in messages if kind == "servers:function_signature"}
    reports = [data for kind, data in messages if kind == "servers:profile_total"]
    total, = reports
    if total[6] != 0 or len(total) != 8 + total[7] or total[7] % 5:
        raise RuntimeError(f"invalid inherited profile packet; see {log}")
    methods = []
    other_rows = 0
    for offset in range(8, len(total), 5):
        identifier, calls, self_time, elapsed, _ = total[offset:offset + 5]
        signature = signatures[identifier]
        path, line, method = signature.split("::", 2)
        if path in {"res://scripts/cross_target.kt", "res://scripts/cross_heir.kt"}:
            if not 0 <= self_time <= elapsed:
                raise RuntimeError(f"invalid debugger timing for {signature}; see {log}")
            methods.append((path, int(line), method, int(calls)))
        elif path == "res://game.gd":
            other_rows += 1
    expected = []
    for script, method, calls in (("cross_target.kt", "kotlin_buff", inherited_calls),
                                  ("cross_target.kt", "kotlin_state", 1), ("cross_heir.kt", "kotlin_state", 1)):
        lines = (root / "test-project/scripts" / script).read_text().splitlines()
        declaration, = [line for line, code in enumerate(lines, 1) if f"fun {method}(" in code]
        expected.append((f"res://scripts/{script}", declaration, method, calls))
    if sorted(methods) != sorted(expected) or other_rows != 3:
        raise RuntimeError(f"expected one profiler row per declaration {expected}, got {methods} and {other_rows} game rows; see {log}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, required=True)
    parser.add_argument("--log", type=Path, required=True)
    args = parser.parse_args()
    workspace = args.workspace.resolve()
    version = json.loads((workspace / "tools.lock.json").read_text())["engine_commit"]
    verify_inherited(workspace, workspace / "tools/Godot.app/Contents/MacOS/Godot", version, args.log)
