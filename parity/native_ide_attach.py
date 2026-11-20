"""Headless LLDB DAP attach against official and development-signed Godot beta3."""

import argparse
import asyncio
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AUTHOR_SOURCE = Path("binding/src/scripts/kotlin/debug_store.kt")
EXTENSION = Path("addons/godot-kotlin/godot_kotlin.gdextension")
LIBRARY = EXTENSION.parent / "bin/debug/libgodot_kotlin_binding.dylib"

SCENE = """[gd_scene load_steps=2 format=3]

[ext_resource type="Script" path="res://dap_probe.gd" id="1"]

[node name="DAPProbe" type="Node"]
script = ExtResource("1")
"""

DRIVER = """extends Node

var store: Node
var timer := 0.0

func _ready() -> void:
	store = Node.new()
	add_child(store)
	store.set_script(load("res://scripts/debug_store.kt"))
	print("DAP_PROBE_READY ", store.has_method("debug_capture"))
	if not store.has_method("debug_capture"):
		get_tree().quit(2)

func _process(delta: float) -> void:
	timer += delta
	if timer < 0.15:
		return
	timer = 0.0
	if not FileAccess.file_exists(OS.get_environment("GODOT_KOTLIN_DAP_TRIGGER")):
		return
	set_process(false)
	var result: Variant = store.call("debug_capture", func(_note, _times): pass, "adapter", 17)
	print("DAP_PROBE_RESULT ", result)
	get_tree().quit(0)
"""


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def prepare_project(project, original):
    project.mkdir()
    (project / "project.godot").write_text(
        'config_version=5\n[application]\nconfig/name="Kotlin LLDB DAP Probe"\n'
    )
    (project / "dap_probe.tscn").write_text(SCENE)
    (project / "dap_probe.gd").write_text(DRIVER)
    (project / ".godot").mkdir()
    (project / ".godot/extension_list.cfg").write_text(f"res://{EXTENSION.as_posix()}\n")
    for relative in [EXTENSION, LIBRARY, Path("scripts/debug_store.kt")]:
        target = project / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(original / relative, target)
    symbols = LIBRARY.with_suffix(".dylib.dSYM")
    shutil.copytree(original / symbols, project / symbols)


async def messages(reader, queue):
    while True:
        header = await reader.readuntil(b'\r\n\r\n')
        size = int(next(line.split(b':', 1)[1] for line in header.splitlines()
                        if line.lower().startswith(b'content-length:')))
        await queue.put(json.loads(await reader.readexactly(size)))

async def attach(engine, project, evidence, adapter_path, source, generated, line, version_marker, *, red):
    trigger = project / "allow-call"
    environment = os.environ | {"GODOT_KOTLIN_DAP_TRIGGER": str(trigger)}
    channel = "stock" if red else "development"
    engine_log = evidence / f"{channel}-engine.log"
    print(f"DAP_TARGET mode={channel} program={engine} sha256={digest(engine)}")
    game = await asyncio.create_subprocess_exec(
        str(engine), '--headless', '--disable-crash-handler', '--path', str(project),
        '--log-file', str(engine_log),
        'res://dap_probe.tscn', stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT, env=environment)
    adapter = None
    reader_task = None
    try:
        game_log = []

        async def ready():
            while True:
                line = await game.stdout.readline()
                if not line:
                    raise RuntimeError(b''.join(game_log).decode(errors='replace'))
                game_log.append(line)
                if b'DAP_PROBE_READY true' in line:
                    if version_marker not in b"".join(game_log):
                        raise RuntimeError(f"Expected {version_marker.decode()} in {engine_log}")
                    return
        await asyncio.wait_for(ready(), timeout=12)
        game_output = asyncio.create_task(game.communicate())
        adapter = await asyncio.create_subprocess_exec(
            str(adapter_path),
            stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL)
        inbox = asyncio.Queue()
        reader_task = asyncio.create_task(messages(adapter.stdout, inbox))
        seen = []
        seq = 0

        async def send(command, **arguments):
            nonlocal seq
            seq += 1
            msg = json.dumps(dict(seq=seq, type='request', command=command, arguments=arguments)).encode()
            adapter.stdin.write(f'Content-Length: {len(msg)}\r\n\r\n'.encode() + msg)
            await adapter.stdin.drain()
            return seq
        async def wait(predicate):
            for i, item in enumerate(seen):
                if predicate(item):
                    return seen.pop(i)
            while True:
                item = await asyncio.wait_for(inbox.get(), timeout=15)
                if predicate(item):
                    return item
                if item.get('type') != 'event' or item.get('event') != 'output':
                    seen.append(item)
                elif not item.get('body', {}).get('output', '').startswith('Loaded'):
                    print(item)
        async def response(request):
            value = await wait(lambda item: item.get('request_seq') == request)
            if not value.get('success'):
                raise RuntimeError(value)
            return value
        async def command(name, **arguments):
            return await response(await send(name, **arguments))
        async def event(name):
            return await wait(lambda item: item.get('event') == name)

        async def frame_at(thread, expected_line):
            trace = await command("stackTrace", threadId=thread, levels=1)
            frame = trace["body"]["stackFrames"][0]
            if ("debug_capture" not in frame["name"] or frame["line"] != expected_line
                    or Path(frame["source"]["path"]).resolve() != source):
                raise RuntimeError(f"Wrong Kotlin frame: {frame}")
            return frame

        async def local_values(frame):
            scopes = await command("scopes", frameId=frame["id"])
            locals_ref = next(scope["variablesReference"] for scope in scopes["body"]["scopes"]
                              if scope["name"].lower() == "locals")
            variables = await command("variables", variablesReference=locals_ref)
            return {var["name"]: var["value"] for var in variables["body"]["variables"]}

        await command('initialize', adapterID='lldb', linesStartAt1=True, columnsStartAt1=True,
                      pathFormat='path', supportsRunInTerminalRequest=False)
        request = await send('attach', pid=game.pid, program=str(engine),
                             stopOnEntry=True, sourceMap=[[str(generated), str(source.parent)]])
        try:
            await response(request)
        except RuntimeError as exc:
            print('DAP_ATTACH_DENIED', exc)
            if red and 'Not allowed to attach to process' in str(exc):
                trigger.touch()
                output, _ = await asyncio.wait_for(asyncio.shield(game_output), timeout=12)
                check_game(game, output, "stock")
                return
            raise
        if red:
            raise RuntimeError('Stock engine unexpectedly permitted LLDB attach')
        await event('initialized')
        mapped = await command('setBreakpoints', source={'path': str(source)}, breakpoints=[{'line': line}])
        print('DAP_BREAKPOINT', mapped['body'])
        assert mapped['body']['breakpoints'][0]['verified'], mapped
        await command('configurationDone')
        pause = await event('stopped')
        print('DAP_INITIAL_STOP', pause['body'])
        trigger.touch()
        await command('continue', threadId=pause['body']['threadId'])
        stop = await event('stopped')
        assert stop['body']['reason'] == 'breakpoint', stop
        thread = stop['body']['threadId']
        frame = await frame_at(thread, line)
        print("DAP_KOTLIN_FRAME", frame)
        values = await local_values(frame)
        print("DAP_KOTLIN_LOCALS", values)
        assert values["times"].strip() == "17" and values["fired"] == "false", values
        await command("next", threadId=thread)
        stepped = await event("stopped")
        assert stepped["body"]["reason"] == "step", stepped
        frame = await frame_at(thread, line + 1)
        values = await local_values(frame)
        print("DAP_STEP_OVER", frame["line"], values)
        assert values["fired"] == "true", values
        await command('continue', threadId=thread)
        output, _ = await asyncio.wait_for(asyncio.shield(game_output), timeout=12)
        check_game(game, output, "development")
        print('DAP_DEBUG source_map=true breakpoint=true step=true locals=true')
    finally:
        if adapter is not None and adapter.returncode is None:
            adapter.terminate()
            await adapter.wait()
        if reader_task is not None:
            reader_task.cancel()
        if game.returncode is None:
            game.terminate()
            await game.wait()
        trigger.unlink(missing_ok=True)


def check_game(game, output, mode):
    if game.returncode != 0 or b"DAP_PROBE_RESULT fired=true note=adapter times=17" not in output:
        raise RuntimeError(f"Game did not finish successfully ({game.returncode}): {output.decode(errors='replace')}")
    print(f"DAP_ENGINE mode={mode} exit={game.returncode} callback=true")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, default=ROOT, help="Built checkout providing the debug library and dSYM")
    parser.add_argument("--stock-engine", type=Path, help="Path to the official Godot executable")
    parser.add_argument("--development-engine", type=Path, required=True, help="Path to an existing development-signed copy")
    parser.add_argument("--development-stamp", type=Path, required=True, help="Godot-debuggable.json stamped by the existing development tool")
    parser.add_argument("--adapter", type=Path, help="Path to LLDB DAP (defaults to Xcode's lldb-dap)")
    parser.add_argument("--evidence", type=Path, required=True, help="Directory for isolated engine logs")
    args = parser.parse_args()
    checkout = args.workspace.resolve()
    stock = (args.stock_engine or checkout / "tools/Godot.app/Contents/MacOS/Godot").resolve(strict=True)
    development = args.development_engine.resolve(strict=True)
    if development == stock or json.loads(args.development_stamp.read_text())["official_sha256"] != digest(stock):
        parser.error("development engine stamp must refer to the selected official engine")
    adapter = args.adapter or Path(subprocess.check_output(["xcrun", "--find", "lldb-dap"], text=True).strip())
    source = (checkout / AUTHOR_SOURCE).resolve(strict=True)
    generated = (checkout / "binding/build/generated/godotScriptSources").resolve(strict=True)
    line = next(number for number, text in enumerate(source.read_text().splitlines(), start=1)
                if "val fired = hook.callWith(note, times)" in text)
    lock = json.loads((checkout / "tools.lock.json").read_text())
    release = lock["godot_release"].replace("-", ".")
    version_marker = f"v{release}.official.{lock['engine_commit'][:9]}".encode()
    evidence = args.evidence.resolve()
    evidence.mkdir(parents=True, exist_ok=True)
    print(subprocess.check_output([str(adapter), "--version"], text=True).strip())
    print(f"DAP_LIBRARY sha256={digest(checkout / 'test-project' / LIBRARY)}")
    with tempfile.TemporaryDirectory(prefix="godot-kotlin-dap-") as temporary:
        project = Path(temporary) / "project"
        prepare_project(project, checkout / "test-project")
        asyncio.run(attach(stock, project, evidence, adapter, source, generated, line, version_marker, red=True))
        asyncio.run(attach(development, project, evidence, adapter, source, generated, line, version_marker, red=False))


if __name__ == "__main__":
    main()
