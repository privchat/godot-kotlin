#!/usr/bin/env python3
"""Exercise the stock Godot terminal debugger without reading an unrelated Kotlin getter."""
import argparse
import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENGINE = "tools/Godot.app/Contents/MacOS/Godot"
EXT = "addons/godot-kotlin/godot_kotlin.gdextension"
LIB = "addons/godot-kotlin/bin/debug/libgodot_kotlin_binding.dylib"
DRIVER = """extends SceneTree

func _initialize() -> void:
    var store: Object = load("res://scripts/break_store.kt").new()
    var good: String = store.call("kotlin_debug_accessor_transfers", false)
    var handled: String = store.call("kotlin_debug_accessor_transfers", true)
    store.free()
    var shadow := Node2D.new()
    shadow.set_script(load("res://scripts/debug_store.kt"))
    var parent := Node.new()
    parent.name = "WatchOwner"
    parent.add_child(shadow)
    var callback := func(_note: String, _times: int): pass
    var local: String = shadow.call("debug_capture", callback, "local-note", 4)
    var resumed_hits: int = shadow.call("debug_bump")
    print("WATCH_RESUMED hits=", resumed_hits)
    parent.free()
    print("AUTHOR_WATCH_READ_DONE ", good, " | ", handled, " | ", local)
    quit()
"""
GROUPS = [
    [
        ("p transferAccessor", "33"),
        ("p transferAccessorTrace", "agag"),
        ("p false && $2147483647", ""),
        ("p true || $2147483647", ""),
        ("p $2147483647 + transferAccessor", ""),
        ("p transferAccessorTrace", "agag"),
        ("p $0000", "false"),
        ('p "literal $2147483647"', "literal $2147483647"),
        ("p 1 + 2", "3"),
        ('p {"中transferAccessor": 4}.中transferAccessor', "4"),
        ("p transferAccessorTrace", "agag"),
        ('p {"transferAccessor中": 5}.transferAccessor中', "5"),
        ("p transferAccessorTrace", "agag"),
        ('p {"𐐀transferAccessor": 6}.𐐀transferAccessor', "6"),
        ("p transferAccessorTrace", "agag"),
        ('p {"étransferAccessor": 7}.étransferAccessor', "7"),
        ("p transferAccessorTrace", "agag"),
        ('p {"transferAccessor": 4}.transferAccessor', "4"),
        ('p {"transferAccessor": 4}. transferAccessor', "4"),
        ('p {"outer": {"transferAccessor": 4}}.outer.transferAccessor', "4"),
        ('p {"transferAccessor": 4}["transferAccessor"]', "4"),
        ("p transferAccessor ()", ""),
        ("p transferAccessorTrace", "agag"),
        ("p \"transferAccessor\"", "transferAccessor"),
        ("p 'a\\'transferAccessor$0'", "a'transferAccessor$0"),
        ("p transferAccessor + (", ""),
        ("p transferAccessorTrace + \"\"", "agag"),
        ("p transferAccessor + transferAccessor", "66"),
        ("p transferAccessorTrace", "agagag"),
        ('p str(transferAccessor).length()', "2"),
        ("p transferAccessorTrace", "agagagag"),
        ('p {"transferAccessor": 4}.transferAccessor + transferAccessor', "37"),
        ("p transferAccessorTrace", "agagagagag"),
        ("p transferAccessor?.to_string(?.length()", ""),
        ("p transferAccessor?.missing + transferAccessor", ""),
        ("p transferAccessorTrace", "agagagagag"),
        ("p false && transferAccessor > 0", "false"),
        ("p transferAccessorTrace", "agagagagagag"),
        ("p $0", "false"),
        ("p callerLocal + 1", "8"),
        ("p transferAccessorTrace", "agagagagagag"),
    ],
    [
        ("p transferAccessor", "<IllegalStateException>"),
        ("p transferAccessorTrace", "atat"),
        ('p {"transferAccessor": 4}.transferAccessor', "4"),
        ("p 1 + 2", "3"),
        ("p transferAccessorTrace", "atat"),
    ],
    [
        ("p note", "local-note"),
        ("p note?.length()", "10"),
        ("p note?.to_upper()?.to_lower()?.length()", "10"),
        ("p $1?.to_upper()?.length()", "10"),
        ("p label?.to_upper()", "DEBUGSTORE"),
        ("p hits", "0"),
        ("p self?.debug_bump()", ""),
        ("p self.debug_bump()", ""),
        ("p hits", "0"),
        ("p self?.get_parent()?.name", "WatchOwner"),
        ("p self?.get_parent()?.get_parent()?.name", "<null>"),
        ("p self?.get_parent()?.queue_free()", ""),
        ("p self?.get_parent()?.is_queued_for_deletion()", "false"),
        ("p null?.missing()?.length()", "<null>"),
        ("p note?.unknown()", ""),
        ('p "note?.length()"', "note?.length()"),
        ("p note + \"!\"", "local-note!"),
        ("p $1", "local-note"),
        ("p $3", "debugstore"),
    ],
]


def verify(workspace, log, groups=GROUPS):
    sources = {
        "break_store.kt": "// accessor transfer caller resumes",
        "debug_store.kt": "fun debug_capture(",
    }
    anchors = []
    for name, marker in sources.items():
        lines = (workspace / "test-project/scripts" / name).read_text().splitlines()
        anchor, = [index for index, text in enumerate(lines, 1) if marker in text]
        anchors.append(f"res://scripts/{name}:{anchor}")
    with tempfile.TemporaryDirectory(prefix="godot-kotlin-terminal-watches-") as directory:
        project = Path(directory)
        for relative in (EXT, LIB, *(f"scripts/{name}" for name in sources)):
            target = project / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(workspace / "test-project" / relative, target)
        (project / ".godot").mkdir()
        (project / ".godot/extension_list.cfg").write_text(f"res://{EXT}\n")
        (project / "project.godot").write_text('[application]\nconfig/name="Kotlin terminal watches"\n')
        (project / "watch.gd").write_text(DRIVER)
        commands = "".join("".join(command + "\n" for command, _ in group) + "c\n" for group in groups)
        result = subprocess.run(
            [workspace / ENGINE, "--headless", "--disable-crash-handler", "-d", "-b", ",".join(anchors),
             "--path", project, "--script", "res://watch.gd"],
            input=commands, capture_output=True, text=True, timeout=45,
        )
    output = result.stdout + result.stderr
    log.write_text(output + f"\n[exit {result.returncode}]\n")
    lock = json.loads((workspace / "tools.lock.json").read_text())
    observed = output.split("Debugger Break, Reason: 'Breakpoint'")[1:]
    expected_result = "AUTHOR_WATCH_READ_DONE 33:7:33:agagagagagagr | -1:7:33:atatr | fired=true note=local-note times=4"
    rows = [[value.rstrip() for value in re.findall(r"^debug> (.*)$", stop, re.M)] for stop in observed]
    expected = [[value for _, value in group] for group in groups]
    if (result.returncode or output.splitlines().count("debug> WATCH_RESUMED hits=5") != 1 or "ERROR:" in output
            or "leaked" in output or "instances_alive=0" not in output.split() or lock["engine_commit"][:9] not in output
            or len(rows) != len(expected) or expected_result not in output
            or any(actual[:len(want)] != want for actual, want in zip(rows, expected, strict=True))):
        raise RuntimeError(f"Wrong Godot terminal Watch values or reads: {rows}; see {log}")
    print(f"AUTHOR_TERMINAL_WATCH_CONTRACT game_exit=0 stops={len(rows)} watches={sum(map(len, expected))}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, default=ROOT)
    parser.add_argument("--log", type=Path, required=True)
    args = parser.parse_args()
    verify(args.workspace.resolve(), args.log)


if __name__ == "__main__":
    main()
