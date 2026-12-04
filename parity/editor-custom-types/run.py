"""Verify custom node types with an optional icon in the headless editor."""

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

FIXTURE = "kotlin_editor_custom_types.kt"
HERE = Path(__file__).resolve().parent
EXPECTED = [
    "EDITOR_CUSTOM_TYPE_SHARED absent=true ordinary=true custom_icon=true retained=true removed=true "
    "saved=true object_stays=true reloaded=true still_removed=true reregistered=true gone=true "
    "icon_released=true cleaned=true",
    "EDITOR_CUSTOM_TYPE_RESULT failures=0",
]


def verify(output):
    env = dict(os.environ, LANG="en_US.UTF-8")
    env.pop("GODOT_KOTLIN_PROBE", None)
    log = output / "engine.log"
    deployed_hash = reference.sha256(dev.DEPLOYED)
    built_hash = reference.sha256(dev.BUILT)
    with tempfile.TemporaryDirectory(prefix="godot-editor-custom-types-") as workspace:
        workspace = Path(workspace)
        reference.stage_kotlin_extension(workspace, FIXTURE, dev)
        cache = workspace / ".godot"
        cache.mkdir()
        (cache / "extension_list.cfg").write_text("res://addons/godot-kotlin/godot_kotlin.gdextension\n")
        addon = workspace / "addons/custom_type_probe"
        addon.mkdir(parents=True)
        (addon / "plugin.cfg").write_text('[plugin]\nname="Custom type probe"\nscript="probe.gd"\n')
        probe = (HERE / "probe.gd").read_text()
        (addon / "probe.gd").write_text(probe.replace("@SCRIPT@", f"res://scripts/{FIXTURE}"))
        (workspace / "registered_types.tscn").write_text('[gd_scene format=3]\n\n[node name="Root" type="Node2D"]\n')
        for filename in ("payload.gd", "payload_with_icon.gd"):
            shutil.copy2(HERE / "payload.gd", workspace / filename)
        (workspace / "project.godot").write_text(
            'config_version=5\n[application]\nconfig/name="godot-kotlin-editor-custom-types"\n'
            '[rendering]\nrenderer/rendering_method="gl_compatibility"\n'
            '[editor_plugins]\nenabled=PackedStringArray("res://addons/custom_type_probe/plugin.cfg")\n')
        staged_hash = reference.sha256(workspace / dev.DEPLOYED.relative_to(dev.PROJECT))
        command = [str(dev.ENGINE), "--headless", "--disable-crash-handler", "--editor", "--single-window",
                   "--path", str(workspace), "--max-fps", "60", "--quit-after", "1600"]
        code, text, seconds = reference.run(command, log, env=env, timeout=45)
        scene = output / "registered_types.tscn"
        shutil.copy2(workspace / scene.name, scene)
    trace = reference.prefixed(text, "EDITOR_CUSTOM_TYPE_")
    diagnostics = dev.engine_diagnostic_lines(text)
    cleanup = reference.kotlin_instance_cleanup(text)
    native_matches = built_hash == deployed_hash == staged_hash
    passed = (code == 0 and trace == EXPECTED and not diagnostics
              and cleanup == reference.EXPECTED_KOTLIN_CLEANUP and native_matches)
    return {
        "passed": passed, "exit": code, "seconds": seconds, "command": command, "trace": trace,
        "diagnostics": diagnostics, "cleanup": cleanup, "engine_log": log.name,
        "engine_sha256": reference.sha256(dev.ENGINE), "native_sha256": deployed_hash,
        "deployed_matches_build": native_matches, "scene_sha256": reference.sha256(scene),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    output = parser.parse_args().out.resolve()
    output.mkdir(parents=True, exist_ok=True)
    report = verify(output)
    encoded = json.dumps(report, indent=2) + "\n"
    (output / "result.json").write_text(encoded)
    print("EDITOR_CUSTOM_TYPE_DRIVER " + json.dumps(report))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
