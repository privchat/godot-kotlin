"""Verify which Kotlin samples survive Godot’s remote profiler buffer limit."""
import json
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

EXT = "addons/godot-kotlin/godot_kotlin.gdextension"
PROJECT = "config_version=5\n[debug]\nfile_logging/enable_file_logging=false\n"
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
    await create_timer(0.2).timeout
    quit()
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
    host = subprocess.Popen([engine, "--headless", "--path", receiver, "--script", "res://receiver.gd"],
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
            host.communicate()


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
