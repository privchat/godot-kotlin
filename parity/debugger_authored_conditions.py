"""Verify native Kotlin branch-condition breakpoints through Godot's remote debugger."""

import argparse
import json
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

PROJECT = "config_version=5\n[debug]\nfile_logging/enable_file_logging=false\n"
STORE = "res://scripts/break_store.kt"
EXT = "addons/godot-kotlin/godot_kotlin.gdextension"
BINDING = "addons/godot-kotlin/bin/debug/libgodot_kotlin_binding.dylib"
FUNCTION = "kotlin_multiline_boolean_calls"
VALUES = ["1:2:ia", "0:4:iab", "0:8:iab"]
GAME = """extends SceneTree

const STORE := "res://scripts/break_store.kt"

func _initialize() -> void:
    run_probe.call_deferred()

func run_probe() -> void:
    var anchors: Array = JSON.parse_string(FileAccess.get_file_as_string("res://anchors.json"))
    EngineDebugger.send_message("authored_conditions_probe:ready", [])
    var deadline := Time.get_ticks_msec() + 10000
    while Time.get_ticks_msec() < deadline:
        if anchors.all(func(line): return EngineDebugger.is_breakpoint(int(line), STORE)):
            break
        await process_frame
    if not anchors.all(func(line): return EngineDebugger.is_breakpoint(int(line), STORE)):
        print("AUTHORED_CONDITIONS_NO_BREAKPOINTS")
        quit(1)
        return
    var store = load(STORE).new()
    var values := [store.call("kotlin_multiline_boolean_calls", true, true),
        store.call("kotlin_multiline_boolean_calls", false, true),
        store.call("kotlin_multiline_boolean_calls", false, false)]
    store.free()
    var state: String = KotlinScript.new().probe_state()
    var live := int(state.get_slice("instances_alive=", 1).get_slice(" ", 0))
    EngineDebugger.send_message("authored_conditions_probe:done", [values, DisplayServer.get_name(), live])
    await create_timer(0.35).timeout
    quit(0 if values == ["1:2:ia", "0:4:iab", "0:8:iab"] and live == 0 else 1)
"""
RECEIVER = """extends SceneTree

const STORE := "res://scripts/break_store.kt"
var packet := PacketPeerStream.new()
var thread := 0
var frame := []
var remaining := 0
var locals := {}

func _initialize() -> void:
    receive.call_deferred()

func send(name: String, values: Array) -> void:
    if packet.put_var([name, thread, values], false) != OK:
        print("AUTHORED_CONDITIONS_REMOTE_SEND_FAILED ", name)
        quit(1)

func receive() -> void:
    var server := TCPServer.new()
    if server.listen(0, "127.0.0.1") != OK:
        quit(1)
        return
    var file := FileAccess.open("res://port", FileAccess.WRITE)
    file.store_string(str(server.get_local_port()))
    file.close()
    var deadline := Time.get_ticks_msec() + 20000
    while not server.is_connection_available() and Time.get_ticks_msec() < deadline:
        await process_frame
    if not server.is_connection_available():
        quit(1)
        return
    packet.stream_peer = server.take_connection()
    while Time.get_ticks_msec() < deadline:
        if packet.get_available_packet_count() == 0:
            await process_frame
            continue
        var msg: Array = packet.get_var(false)
        if msg.size() != 3:
            print("AUTHORED_CONDITIONS_REMOTE_MALFORMED ", msg)
            quit(1)
            return
        var name: String = msg[0]
        var data: Array = msg[2]
        match name:
            "authored_conditions_probe:ready":
                thread = int(msg[1])
                var anchors: Array = JSON.parse_string(FileAccess.get_file_as_string("res://anchors.json"))
                for line in anchors:
                    send("breakpoint", [STORE, int(line), true])
            "debug_enter":
                thread = int(msg[1])
                send("get_stack_dump", [])
            "stack_dump":
                frame = data.slice(1, 4)
                send("get_stack_frame_vars", [0])
            "stack_frame_vars":
                remaining = int(data[0])
                locals.clear()
                if remaining <= 0:
                    print("AUTHORED_CONDITIONS_REMOTE_EMPTY ", frame)
                    quit(1)
                    return
            "stack_frame_var":
                if data.size() == 5 and int(data[1]) in [0, 1]:
                    locals[data[0]] = data[3]
                remaining -= 1
                if remaining == 0:
                    print("AUTHORED_CONDITIONS_REMOTE_STOP ", JSON.stringify([frame, locals]))
                    send("continue", [])
            "authored_conditions_probe:done":
                print("AUTHORED_CONDITIONS_REMOTE_DONE ", JSON.stringify(data))
                quit(0)
                return
    print("AUTHORED_CONDITIONS_REMOTE_TIMEOUT ", frame)
    quit(1)
"""


def verify(root, engine, log):
    source = (root / "test-project/scripts/break_store.kt").read_text().splitlines()
    scope = next(i for i, line in enumerate(source) if f"fun {FUNCTION}(" in line)
    end = next(i for i, line in enumerate(source[scope + 1:], scope + 1) if line == "    }")
    body = list(enumerate(source[scope:end + 1], scope + 1))
    markers = [f'continuationBoolean("{tag}",' for tag in "iab"]
    anchors = [next(i for i, line in body if mark in line) for mark in markers]
    synthetic = next(i for i, line in body if line.strip() == "else -> 8L")
    toolchain = json.loads((root / "tools.lock.json").read_text())
    release = toolchain["godot_release"].replace("-", ".")
    engine_marker = f"v{release}.official.{toolchain['engine_commit'][:9]}"
    with tempfile.TemporaryDirectory(prefix="godot-kotlin-authored-conditions-") as directory:
        tmp = Path(directory)
        receiver = tmp / "receiver"
        game = tmp / "game"
        receiver.mkdir()
        for name in (EXT, BINDING, "scripts/break_store.kt", "scripts/closure_store.kt"):
            (game / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(root / "test-project" / name, game / name)
        (game / ".godot").mkdir()
        (game / ".godot/extension_list.cfg").write_text(f"res://{EXT}\n")
        (game / "game.gd").write_text(GAME)
        (receiver / "receiver.gd").write_text(RECEIVER)
        for project in (receiver, game):
            (project / "project.godot").write_text(PROJECT)
            (project / "anchors.json").write_text(json.dumps(anchors + [synthetic]))
        host = subprocess.Popen([str(engine), "--headless", "--disable-crash-handler", "--path", str(receiver), "--script", "res://receiver.gd"],
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        try:
            port = receiver / "port"
            for _ in range(200):
                if port.exists() and (address := port.read_text().strip()):
                    break
                if host.poll() is not None:
                    raise RuntimeError(host.communicate()[0])
                time.sleep(0.05)
            else:
                raise RuntimeError("headless debugger receiver never listened")
            result = subprocess.run([str(engine), "--headless", "--disable-crash-handler", "--path", str(game),
                                     "--remote-debug", f"tcp://127.0.0.1:{address}", "--script", "res://game.gd"],
                                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=25)
            output = host.communicate(timeout=8)[0]
            log.write_text(f"game_exit={result.returncode}\n{result.stdout}\n"
                           f"receiver_exit={host.returncode}\n{output}")
        finally:
            if host.poll() is None:
                host.kill()
                host.communicate()
    combined = output + result.stdout
    if result.returncode or host.returncode or engine_marker not in combined or "ERROR:" in combined:
        raise RuntimeError(f"Engine or remote receiver failed, see {log}")
    done = [json.loads(line.partition("AUTHORED_CONDITIONS_REMOTE_DONE ")[2]) for line in output.splitlines()
            if line.startswith("AUTHORED_CONDITIONS_REMOTE_DONE ")]
    if done != [[VALUES, "headless", 0]]:
        raise RuntimeError(f"Wrong callback sequence, display server or ownership state: {done}, see {log}")
    stops = [json.loads(line.partition("AUTHORED_CONDITIONS_REMOTE_STOP ")[2]) for line in output.splitlines()
             if line.startswith("AUTHORED_CONDITIONS_REMOTE_STOP ")]
    first_if, first_when, second_when = anchors
    ordered = [first_if, first_when, first_if, first_when, second_when, first_if, first_when, second_when]
    actual = [(frame, variables.get("continuationTrace"), variables.get("total")) for frame, variables in stops]
    traces = ["", "i", "", "i", "ia", "", "i", "ia"]
    totals = [0, 1, 0, 0, 0, 0, 0, 0]
    expected = [([STORE, line, FUNCTION], trace, total) for line, trace, total in zip(ordered, traces, totals)]
    if actual != expected:
        raise RuntimeError(f"Expected remote stops {expected}, got {actual}, see {log}")
    print(f"AUTHORED_CONDITIONS_REMOTE_CONTRACT game_exit=0 receiver_exit=0 stops={ordered} log={log}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--engine", type=Path)
    parser.add_argument("--log", type=Path, required=True)
    args = parser.parse_args()
    root = args.workspace.resolve()
    engine = (args.engine or root / "tools/Godot.app/Contents/MacOS/Godot").resolve(strict=True)
    log = args.log.resolve()
    log.parent.mkdir(parents=True, exist_ok=True)
    verify(root, engine, log)


if __name__ == "__main__":
    main()
