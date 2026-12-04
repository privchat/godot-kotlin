"""Verify clearing global and local inspectors through the headless editor."""

import argparse
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import dev
from parity import csharp_reference as reference

FIXTURE = "kotlin_editor_inspector_clear.kt"
HERE = Path(__file__).resolve().parent
EXPECTED = [
    "EDITOR_INSPECTOR_CLEAR_EDIT_NODE selected=true cleared=true repeat_stable=true first_preserved=true "
    "rebound=true final_clear=true",
    "EDITOR_INSPECTOR_CLEAR_SHARED bypassed=true global=true connected=true isolated=true "
    "local_clear=true local_target_preserved=true independent=true global_clear=true global_target_preserved=true "
    "recovered=true clear_requested=true scoped=true released=true scene_clean=true",
    "EDITOR_INSPECTOR_CLEAR_RESULT failures=0",
]
EVENTS = 'INSPECTOR_EDIT_EVENTS global=["B", "B", "C", "C", "-"] local=["C", "-", "A", "-"]'



def verify(output):
    env = dict(os.environ, LANG="en_US.UTF-8")
    env.pop("GODOT_KOTLIN_PROBE", None)
    log = output / "engine.log"
    deployed_hash = reference.sha256(dev.DEPLOYED)
    built_hash = reference.sha256(dev.BUILT)
    with tempfile.TemporaryDirectory(prefix="godot-editor-inspector-clear-") as workspace:
        workspace = Path(workspace)
        reference.stage_kotlin_extension(workspace, FIXTURE, dev)
        cache = workspace / ".godot"
        cache.mkdir()
        (cache / "extension_list.cfg").write_text("res://addons/godot-kotlin/godot_kotlin.gdextension\n")
        addon = workspace / "addons/inspector_clear_probe"
        addon.mkdir(parents=True)
        (addon / "plugin.cfg").write_text('[plugin]\nname="Inspector clear probe"\nscript="probe.gd"\n')
        probe = (HERE / "probe.gd").read_text()
        (addon / "probe.gd").write_text(probe.replace("@SCRIPT@", f"res://scripts/{FIXTURE}"))
        shutil.copy2(HERE / "inspected.tscn", workspace / "inspected.tscn")
        (workspace / "project.godot").write_text(
            'config_version=5\n[application]\nconfig/name="godot-kotlin-editor-inspector-clear"\n'
            '[rendering]\nrenderer/rendering_method="gl_compatibility"\n'
            '[editor_plugins]\nenabled=PackedStringArray("res://addons/inspector_clear_probe/plugin.cfg")\n')
        staged_hash = reference.sha256(workspace / dev.DEPLOYED.relative_to(dev.PROJECT))
        command = [str(dev.ENGINE), "--headless", "--disable-crash-handler", "--editor", "--single-window",
                   "--path", str(workspace), "--max-fps", "60", "--quit-after", "1600"]
        code, text, seconds = reference.run(command, log, env=env, timeout=45)
    trace = reference.prefixed(text, "EDITOR_INSPECTOR_CLEAR_")
    events = reference.prefixed(text, "INSPECTOR_EDIT_EVENTS")
    diagnostics = dev.engine_diagnostic_lines(text)
    cleanup = reference.kotlin_instance_cleanup(text)
    native_matches = built_hash == deployed_hash == staged_hash
    passed = (code == 0 and trace == EXPECTED and events == [EVENTS] and not diagnostics
              and cleanup == reference.EXPECTED_KOTLIN_CLEANUP and native_matches)
    return {
        "passed": passed, "exit": code, "seconds": seconds, "command": command, "trace": trace,
        "diagnostics": diagnostics, "cleanup": cleanup, "engine_log": log.name,
        "engine_sha256": reference.sha256(dev.ENGINE), "native_sha256": deployed_hash,
        "deployed_matches_build": native_matches, "scene_sha256": reference.sha256(HERE / "inspected.tscn"),
        "callback_events": events,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    output = parser.parse_args().out.resolve()
    output.mkdir(parents=True, exist_ok=True)
    report = verify(output)
    encoded = json.dumps(report, indent=2) + "\n"
    (output / "result.json").write_text(encoded)
    print("EDITOR_INSPECTOR_CLEAR_DRIVER " + json.dumps(report))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
