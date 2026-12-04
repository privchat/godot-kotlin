"""Verify Kotlin custom-export status through the headless editor's inert device."""

import argparse
import json
import os
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import dev
from parity import csharp_reference as reference

PRESETS = """[runnable_presets]
"Local Preview Fixture"="Local Preview Preset"

[preset.0]
name="Local Preview Preset"
platform="Local Preview Fixture"
export_filter="all_resources"
include_filter=""
exclude_filter=""
export_path=""
custom_features="local_preview_fixture"

[preset.0.options]
fixture_enabled=true
"""


def verify(output):
    fixture = "kotlin_local_device_status_probe.kt"
    env = dict(os.environ, LANG="en_US.UTF-8")
    env.pop("GODOT_KOTLIN_PROBE", None)
    engine = dev.ENGINE
    log = output / "engine.log"

    with tempfile.TemporaryDirectory(prefix="godot-local-device-status-") as workspace:
        workspace = Path(workspace)
        plugin = workspace / "addons/local_device_probe"
        plugin.mkdir(parents=True)
        (plugin / "plugin.cfg").write_text('[plugin]\nname="Local device status"\nscript="probe.gd"\n')
        probe = Path(__file__).with_name("probe.gd").read_text()
        (plugin / "probe.gd").write_text(probe.replace("@SCRIPT@", f"res://scripts/{fixture}"))
        (workspace / "project.godot").write_text(
            'config_version=5\n[application]\nrun/main_scene="res://idle.tscn"\n'
            '[rendering]\nrenderer/rendering_method="gl_compatibility"\n'
            '[editor_plugins]\nenabled=PackedStringArray("res://addons/local_device_probe/plugin.cfg")\n'
        )
        (workspace / "idle.tscn").write_text('[gd_scene format=3]\n[node name="Idle" type="Node"]\n')
        (workspace / "export_presets.cfg").write_text(PRESETS)
        reference.stage_kotlin_extension(workspace, fixture, dev)
        cache = workspace / ".godot"
        cache.mkdir()
        (cache / "extension_list.cfg").write_text("res://addons/godot-kotlin/godot_kotlin.gdextension\n")
        command = [
            str(engine), "--headless", "--disable-crash-handler", "--editor", "--path", str(workspace),
            "--max-fps", "60", "--quit-after", "1200",
        ]
        code, text, seconds = reference.run(command, log, env=env, timeout=60)

    expected = []
    for index, value in enumerate((0, 31, 4294967296, -4294967296, 48, -1, 0)):
        success, failed = ("true", "false") if value == 0 else ("false", "true")
        expected.append(
            f"LOCAL_DEVICE case={index} result={value} success={success} failed={failed} "
            f"state={index + 1}:local_preview_fixture:0:0"
        )
    expected.extend(("LOCAL_DEVICE_CLEANUP removed=true released=true", "LOCAL_DEVICE_RESULT failures=0"))
    trace = reference.prefixed(text, "LOCAL_DEVICE")
    diagnostics = dev.engine_diagnostic_lines(text)
    cleanup = reference.kotlin_instance_cleanup(text)
    passed = code == 0 and trace == expected and not diagnostics and cleanup == reference.EXPECTED_KOTLIN_CLEANUP
    return {
        "passed": passed, "exit": code, "seconds": seconds, "command": command, "trace": trace,
        "diagnostics": diagnostics, "cleanup": cleanup, "engine_log": log.name,
        "engine_sha256": reference.sha256(engine), "native_sha256": reference.sha256(dev.DEPLOYED),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    output = parser.parse_args().out.resolve()
    output.mkdir(parents=True, exist_ok=True)
    report = verify(output)
    encoded = json.dumps(report, indent=2) + "\n"
    (output / "result.json").write_text(encoded)
    print("LOCAL_DEVICE_STATUS_DRIVER " + json.dumps(report))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
