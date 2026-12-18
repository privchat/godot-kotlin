"""Test captured Float arguments and Long locals in actual terminal watch expressions."""
import argparse
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

from debugger_member_watches import ENGINE, EXT, LIB, ROOT

SCRIPT = "scripts/arity_store.kt"
DRIVER = """extends SceneTree
func _initialize() -> void:
    var store: Object = load("res://scripts/arity_store.kt").new()
    print("LIVE_RESULT ", store.call("arity_debug_fixed_live", 2.75, "abcdef"))
    if not store is RefCounted:
        store.free()
    quit()
"""
WATCHES = [
    ("label?.left(int(weight))", "ab"),
    ("label?.right(int(weight * 2))", "bcdef"),
    ("label?.substr(int(weight - 1.0), int(weight + amount))", "bcde"),
    ("label?.left(weight)", ""),
    ("label?.left(int(weight / (amount - 2)))", ""),
    ("label?.left(int(weight * 1000000000))", ""),
    ("label?.left(int(label))", ""),
    ("label?.left(int(weight + 0.25))", "abc"),
]


def verify(log):
    source = ROOT / "test-project"
    line, = [i for i, text in enumerate((source / SCRIPT).read_text().splitlines(), 1)
             if "// engine fixed returns" in text]
    anchor = f"res://{SCRIPT}:{line}"
    with tempfile.TemporaryDirectory() as tmp:
        project = Path(tmp)
        for relative in (EXT, LIB, SCRIPT):
            (project / relative).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source / relative, project / relative)
        (project / ".godot").mkdir()
        (project / ".godot/extension_list.cfg").write_text(f"res://{EXT}\n")
        (project / "project.godot").write_text("config_version=5\n")
        (project / "driver.gd").write_text(DRIVER)
        result = subprocess.run([ROOT / ENGINE, "--headless", "--disable-crash-handler", "-d", "-b", anchor,
                                 "--path", project, "--log-file", project / "engine.log", "--script", "res://driver.gd"],
                                input="".join(f"p {q}\n" for q, _ in WATCHES) + "c\n",
                                capture_output=True, text=True, timeout=45)
    output = result.stdout + result.stderr
    log.write_text(output + f"\n[engine_exit {result.returncode}]\n")
    check(output, result.returncode)


def check(output, code):
    actual = re.findall(r"^debug> (.*)$", output, re.M)[:len(WATCHES)]
    if (code or "4.8.stable.official.6b1d9928d" not in output or "ERROR:" in output or "leaked" in output
            or output.count("Debugger Break, Reason: 'Breakpoint'") != 1 or "LIVE_RESULT 2:abcdef" not in output
            or [v.rstrip() for v in actual] != [v for _, v in WATCHES]):
        raise RuntimeError(actual)
    print("LIVE_MIXED_WATCH", len(actual), "passed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--log", type=Path, required=True)
    verify(parser.parse_args().log)
