#!/usr/bin/env python3
"""Verify the headless preview queue boundary with a disposable macOS GDScript addon."""

import argparse
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
GODOT_APP = ROOT / "tools/Godot.app"

PROJECT = """config_version=5
[application]
config/name="{name}"
[editor_plugins]
enabled=PackedStringArray("res://addons/preview_boundary/plugin.cfg")
"""

PLUGIN = """[plugin]
name="Preview boundary control"
script="probe.gd"
"""

PROBE = """@tool
extends EditorPlugin

@GENERATOR_CLASS@

var deliveries := 0

func _enter_tree() -> void:
	_run.call_deferred()

func _run() -> void:
	# Let the initial filesystem scan and deferred imports finish before
	# registering a transient generator and shutting down the editor.
	var filesystem := EditorInterface.get_resource_filesystem()
	await get_tree().process_frame
	while filesystem.is_scanning():
		await get_tree().process_frame
	var service := get_editor_interface().get_resource_previewer()
	@INSTANTIATE@
	var witness := weakref(generator)
	@REGISTER@
	generator = null
	var resource := Resource.new()
	var pending_request := weakref(resource)
	service.queue_edited_resource_preview(resource, self, &"_receive", null)
	resource = null
	var display := DisplayServer.get_name()
	print("PREVIEW_QUEUED display=", display, " main=", Thread.is_main_thread())
	await get_tree().create_timer(0.5).timeout
	var registered := witness.get_ref() != null
	if registered:
		@UNREGISTER@
	var released := witness.get_ref() == null
	var pending := pending_request.get_ref() != null
	var failed := display != "headless" or deliveries != 0 or not registered or not released or not pending
	print("PREVIEW_RESULT deliveries=", deliveries, " pending=", pending,
		" registered=", registered, " released=", released, " failed=", failed)
	get_tree().quit(int(failed))

func _receive(_key: String, _texture: Texture2D, _small: Texture2D, _userdata: Variant) -> void:
	deliveries += 1
"""


GDSCRIPT_GENERATOR = """class Generator extends EditorResourcePreviewGenerator:
	func _handles(type: String) -> bool:
		return type == "Resource"

	func _generate(_resource: Resource, _size: Vector2i, _metadata: Dictionary) -> Texture2D:
		print("PREVIEW_GENERATE")
		return null"""

PREVIEW_TRACE = [
    "PREVIEW_QUEUED display=headless main=true",
    "PREVIEW_RESULT deliveries=0 pending=true registered=true released=true failed=false",
]


def probe_source(managed=False):
    if not managed:
        return (PROBE.replace("@GENERATOR_CLASS@", GDSCRIPT_GENERATOR)
                .replace("@INSTANTIATE@", "var generator := Generator.new()")
                .replace("@REGISTER@", "service.add_preview_generator(generator)")
                .replace("@UNREGISTER@", "service.remove_preview_generator(witness.get_ref())"))
    instantiate = """var script := load("res://scripts/PreviewRegistrationReference.cs") as Script
\tif script == null or not script.can_instantiate():
\t\tprint("PREVIEW_MOUNT unavailable=true")
\t\tget_tree().quit(1)
\t\treturn
\tvar generator = script.new()"""
    return (PROBE.replace("@GENERATOR_CLASS@", "")
            .replace("@INSTANTIATE@", instantiate)
            .replace("@REGISTER@", 'generator.call("register_preview", service)')
            .replace("@UNREGISTER@", 'witness.get_ref().call("unregister_preview", service)'))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--godot-app", type=Path, default=GODOT_APP)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="godot-preview-boundary-") as temp:
        scratch = Path(temp)
        # The marker sits outside the signed app bundle. Editor settings and caches stay in scratch/editor_data.
        app = scratch / "Godot.app"
        shutil.copytree(args.godot_app, app, symlinks=True)
        (scratch / "_sc_").touch()
        project = scratch / "project"
        addon = project / "addons/preview_boundary"
        addon.mkdir(parents=True)
        (project / "project.godot").write_text(PROJECT.format(name=scratch.name))
        (addon / "plugin.cfg").write_text(PLUGIN)
        (addon / "probe.gd").write_text(probe_source())
        engine = app / "Contents/MacOS/Godot"
        user_data = Path.home() / "Library/Application Support/Godot/app_userdata" / scratch.name
        if user_data.exists():
            raise RuntimeError(f"Preview probe user-data directory already exists: {user_data}")
        try:
            result = subprocess.run(
                [str(engine), "--headless", "--editor", "--path", str(project), "--log-file", str(scratch / "run.log")],
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=30)
        finally:
            if user_data.exists():
                shutil.rmtree(user_data)
    print(result.stdout, end="")
    print(f"PREVIEW_PROCESS exit={result.returncode}")
    markers = [line for line in result.stdout.splitlines() if line.startswith("PREVIEW_")]
    return int(result.returncode != 0 or "4.8.stable.official.6b1d9928d" not in result.stdout
               or markers != PREVIEW_TRACE
               or re.search(r"(?:SCRIPT )?ERROR:|ObjectDB instances leaked", result.stdout) is not None)


if __name__ == "__main__":
    raise SystemExit(main())
