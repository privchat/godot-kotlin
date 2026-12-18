#!/usr/bin/env python3
"""Exercise stock terminal breakpoints in engine-invoked Kotlin property accessors."""
import argparse
import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from debugger_member_watches import ENGINE, EXT, LIB, ROOT

SCRIPT = "scripts/accessor_meta_store.kt"
DRIVER = """extends SceneTree

func _initialize() -> void:
    var primary := Node2D.new()
    var other := Node2D.new()
    for store in [primary, other]:
        store.set_script(load("res://scripts/accessor_meta_store.kt"))
    primary.set("label", "primary")
    other.set("label", "other")
    primary.set("hp", "wrong")
    var rejected_value: int = primary.get("hp")
    primary.set("hp", 150)
    var effective: String = primary.call("kotlin_accessors")
    var first_value: int = primary.get("doubled")
    var second_value: int = other.get("doubled")
    var unrelated: int = primary.call("kotlin_doubled_extension")
    primary.free()
    other.free()
    print("ENGINE_ACCESSOR_RESULT ", rejected_value, ":", first_value, ":", second_value, ":", effective, ":", unrelated)
    quit(0 if rejected_value == 10 and first_value == 8 and second_value == 8 and effective == "hp=100 writes=1 title=KNIGHT doubled=8" and unrelated == 3 else 1)
"""
SET_WATCHES = [("p value", "150"), ("p label", "primary"), ("p hpWrites", "1"), ("p hp", "10")]
EXTENSION_WATCHES = [("p label", "primary"), ("p doubledReads", "2"), ("p doubled", "8"), ("p doubledReads", "3")]
ACTIVE = "<active getter>"


def getter_watches(label, count):
    return [
        ("p label", label), ("p doubled", ACTIVE), ("p self.doubled", ACTIVE), ("p self?.doubled", ACTIVE),
        ("members", f"label: {label}"), ("p doubledReads", str(count)),
    ]


def verify(workspace, log):
    source = (workspace / "test-project" / SCRIPT).read_text().splitlines()
    setter, = [line for line, text in enumerate(source, 1) if "field = value.coerceIn(0L, 100L)" in text]
    getter, = [line for line, text in enumerate(source, 1)
               if "accessor debugger return" in text or "get() = field * 2" in text]
    extension, = [line for line, text in enumerate(source, 1) if "unrelated extension getter return" in text]
    caller, = [line for line, text in enumerate(source, 1) if "fun kotlin_accessors(" in text]
    internal = getter_watches("primary", 1) + [
        ("fr 1", f"*Frame 1 - res://{SCRIPT}:{caller} in function 'kotlin_accessors'"),
        ("p doubled", ACTIVE),
        ("p self.doubled", ACTIVE), ("p self?.doubled", ACTIVE),
        ("fr 0", f"*Frame 0 - res://{SCRIPT}:{getter} in function 'get doubled'"),
        ("p doubledReads", "1"),
    ]
    anchors = ((setter, "set hp", SET_WATCHES), (getter, "get doubled", internal),
               (getter, "get doubled", getter_watches("primary", 2)),
               (getter, "get doubled", getter_watches("other", 1)),
               (extension, "get doubled", EXTENSION_WATCHES))
    with tempfile.TemporaryDirectory(prefix="godot-kotlin-engine-accessors-") as directory:
        project = Path(directory)
        for relative in (EXT, LIB, SCRIPT):
            target = project / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(workspace / "test-project" / relative, target)
        (project / ".godot").mkdir()
        (project / ".godot/extension_list.cfg").write_text(f"res://{EXT}\n")
        (project / "project.godot").write_text("config_version=5\n[debug]\nfile_logging/enable_file_logging=false\n")
        (project / "accessors.gd").write_text(DRIVER)
        points = ",".join(f"res://{SCRIPT}:{line}" for line in (setter, getter, extension))
        commands = "".join("".join(command + "\n" for command, _ in watches) + "c\n" for _, _, watches in anchors)
        result = subprocess.run(
            [workspace / ENGINE, "--headless", "--disable-crash-handler", "-d", "-b", points,
             "--path", project, "--script", "res://accessors.gd"],
            input=commands, capture_output=True, text=True, timeout=30,
        )
    output = result.stdout + result.stderr
    log.write_text(output + f"\n[exit {result.returncode}]\n")
    lock = json.loads((workspace / "tools.lock.json").read_text())
    observed = output.split("Debugger Break, Reason: 'Breakpoint'")[1:]
    expected = "ENGINE_ACCESSOR_RESULT 10:8:8:hp=100 writes=1 title=KNIGHT doubled=8:3"
    if (result.returncode or "ERROR:" in output or lock["engine_commit"][:9] not in output
            or len(observed) != len(anchors) or expected not in output):
        raise RuntimeError(f"Expected {len(anchors)} accessor stops and successful game, observed {len(observed)}; see {log}")
    for stop, (line, name, watches) in zip(observed, anchors, strict=True):
        frame = f"*Frame 0 - res://{SCRIPT}:{line} in function '{name}'"
        rows = re.findall(r"^debug> (.*)$", stop, re.M)
        if frame not in stop or rows[:len(watches)] != [value for _, value in watches]:
            raise RuntimeError(f"Unexpected accessor frame or Watches: {frame}, {rows}; see {log}")
        if any(command == "members" for command, _ in watches) and f"doubled: {ACTIVE}" not in stop:
            raise RuntimeError(f"Members reentered the active accessor; see {log}")
    print("ENGINE_ACCESSOR_DEBUG_CONTRACT game_exit=0 stops=5 external=3 recursive_reads=0 wrong_type_refused=1 cross_frame=1 extension=1")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, default=ROOT)
    parser.add_argument("--log", type=Path, required=True)
    args = parser.parse_args()
    verify(args.workspace.resolve(), args.log)
