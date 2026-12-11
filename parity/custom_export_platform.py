#!/usr/bin/env python3
"""Headless P5-221 acceptance. Build the macOS debug binding first with dev.py build."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT / "test-project"
GODOT_APP = ROOT / "tools/Godot.app"
EDITOR_BINARY = Path("Contents/MacOS/Godot")
EXTENSION = Path("addons/godot-kotlin/godot_kotlin.gdextension")
BINDING = Path("addons/godot-kotlin/bin/debug/libgodot_kotlin_binding.dylib")
PLUGIN = "res://addons/custom_platform/plugin.cfg"
PLATFORM = "Kotlin Pack"
PREFIX = "custom_platform:"
PAYLOAD = "KOTLIN_CUSTOM_PACK:scene-loaded"
FAILURE = re.compile(r"(?m)^(?:SCRIPT )?ERROR:.*|Leaked instance|leaked at exit|ObjectDB instances leaked")

PROJECT_CONFIG = """config_version=5

[application]
config/name="Kotlin Pack Probe"
run/main_scene="res://payload.tscn"

[rendering]
renderer/rendering_method="gl_compatibility"

[debug]
file_logging/enable_file_logging=false
"""

SCENE = """[gd_scene load_steps=2 format=3]

[ext_resource type="Script" path="res://payload.gd" id="1"]

[node name="KotlinPackPayload" type="Node"]
script = ExtResource("1")
"""

PAYLOAD_SCRIPT = """extends Node

func _ready() -> void:
	print("KOTLIN_CUSTOM_PACK:scene-loaded kotlin_platform=%s kotlin_pack=%s extension_loaded=%s" % [
		OS.has_feature("kotlin_platform"), OS.has_feature("kotlin_pack"), ClassDB.class_exists("KotlinScript")])
	get_tree().quit()
"""

LIFECYCLE_DRIVER = """@tool
extends EditorPlugin

func _enter_tree() -> void:
	call_deferred("_probe")

func _probe() -> void:
	var events_path := OS.get_environment("GODOT_KOTLIN_PIPELINE_LOG")
	var ids: Array[int] = []
	for cycle in range(2):
		EditorInterface.set_plugin_enabled("custom_platform", true)
		await get_tree().process_frame
		var events := FileAccess.get_file_as_string(events_path).split("\\n", false)
		var registered := events[-1].get_slice(":", 2).to_int()
		if registered == 0 or not is_instance_id_valid(registered) or ids.has(registered):
			get_tree().quit(1)
			return
		ids.append(registered)
		var platform := instance_from_id(registered)
		var logo: Texture2D = platform._get_logo()
		if platform.get_os_name() != "KotlinPack" or logo == null or logo.get_size() != Vector2(2, 2):
			get_tree().quit(4)
			return
		var logo_id := logo.get_instance_id()
		logo = null
		var echoed: Variant = platform.packed_strings_echo(PackedStringArray(["π", "", "pack"]))
		var empty: Variant = platform.packed_strings_echo(PackedStringArray())
		if typeof(echoed) != TYPE_PACKED_STRING_ARRAY or echoed != PackedStringArray(["π", "", "pack"]) or typeof(empty) != TYPE_PACKED_STRING_ARRAY or not empty.is_empty():
			get_tree().quit(2)
			return
		platform = null
		EditorInterface.set_plugin_enabled("custom_platform", false)
		for frame in range(5):
			await get_tree().process_frame
		if is_instance_id_valid(registered) or is_instance_id_valid(logo_id):
			get_tree().quit(3)
			return
	print("KOTLIN_CUSTOM_PLATFORM:cycles=2 platform_instances_released=2 logos_released=2 packed_strings=nonempty,empty")
	get_tree().quit()
"""


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def make_project(project, feature, *, plugin=True, lifecycle=False):
    project.mkdir()
    for source in (EXTENSION, BINDING, *(Path("scripts") / name for name in (
            "kotlin_custom_export_platform.kt", "kotlin_custom_export_platform_host.kt"))):
        dest = project / source
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(PROJECT / source, dest)
    (project / "payload.tscn").write_text(SCENE)
    (project / "payload.gd").write_text(PAYLOAD_SCRIPT)
    addon = project / "addons/custom_platform"
    addon.mkdir()
    (addon / "plugin.cfg").write_text(
        '[plugin]\nname="Kotlin Pack"\ndescription="Data pack exporter"\nauthor="godot-kotlin"\n'
        'version="1.0"\nscript="../../scripts/kotlin_custom_export_platform_host.kt"\n'
    )
    config = PROJECT_CONFIG
    if lifecycle:
        driver = project / "addons/driver"
        driver.mkdir()
        (driver / "probe.gd").write_text(LIFECYCLE_DRIVER)
        (driver / "plugin.cfg").write_text('[plugin]\nname="Driver"\nscript="probe.gd"\n')
        config += '\n[editor_plugins]\nenabled=PackedStringArray("res://addons/driver/plugin.cfg")\n'
    elif plugin:
        config += f'\n[editor_plugins]\nenabled=PackedStringArray("{PLUGIN}")\n'
    (project / "project.godot").write_text(config)
    # The pinned EditorExport loader reads the options section even when the platform has no custom options.
    (project / "export_presets.cfg").write_text(f"""[preset.0]
name="{PLATFORM}"
platform="{PLATFORM}"
export_filter="scenes"
export_files=PackedStringArray("res://payload.tscn")
include_filter=""
exclude_filter=""
export_path=""
custom_features="{feature}"

[preset.0.options]
probe/reserved=false
""")


def run(engine, project, args, log, *, extra_env=None):
    events_file = project / "callbacks.log"
    events_file.unlink(missing_ok=True)
    env = dict(os.environ, GODOT_KOTLIN_PIPELINE_LOG=str(events_file))
    env.pop("GODOT_KOTLIN_MANUAL_LOADER", None)
    if extra_env is not None:
        env.update(extra_env)
    result = subprocess.run(
        [str(engine), "--headless", *args], cwd=project, env=env, text=True,
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=150,
    )
    log.write_text(result.stdout + f"EXIT_CODE={result.returncode}\n")
    events = events_file.read_text().splitlines() if events_file.exists() else []
    if events:
        log.with_name(log.stem + "-callbacks.log").write_text("\n".join(events) + "\n")
    return result, events


def clean(output, case):
    require(not FAILURE.search(output), f"{case}: unexpected engine failure: {FAILURE.findall(output)}")


def check_ownership(output, minimum_instances):
    counters = re.findall(r"script counters: (.*)", output)
    require(bool(counters), "missing Kotlin script shutdown counters")
    ledger = {name: int(value) for name, value in re.findall(r"(\w+)=(\d+)", counters[-1])}
    require(ledger["instance_create"] == ledger["instance_free"] >= minimum_instances, f"script ownership: {ledger}")
    require(ledger["owned_open"] == ledger["owned_released"] >= minimum_instances * 2, f"ref ownership: {ledger}")
    empty = ("instances_alive", "owned_live", "owned_dropped_on_free", "owned_gone", "pending_release", "script_refs_held")
    for name in empty:
        require(ledger[name] == 0, f"script ownership {name}: {ledger}")
    return {name: ledger[name] for name in ("instance_create", "instance_free", "owned_open", "owned_released", *empty)}


def warm_editor(engine, logs, project, case, *, extra_env=None):
    # In the first editor launch, allow extension help data to finish its deferred initialization
    # before a fast CLI export can exit. See dev.py import_project for the pinned engine's exit race.
    result, _ = run(engine, project, ["--editor", "--quit-after", "120"], logs / f"p5-221-{case}-prepare.log",
                    extra_env=extra_env)
    require(result.returncode == 0, f"{case}: editor preparation exit {result.returncode}")
    clean(result.stdout, case + " preparation")


PATCH_DRIVER = """extends SceneTree

func _initialize() -> void:
    _mount.call_deferred()

func _mount() -> void:
    var args := OS.get_cmdline_user_args()
    if not args.is_empty() and not ProjectSettings.load_resource_pack(args[0], true):
        quit(2)
        return
    var scene := load("res://payload.tscn") as PackedScene
    if scene == null:
        quit(3)
        return
    root.add_child(scene.instantiate())
"""


def verify_patch_exports(engine, project, logs, temp, *, csharp_env=None):
    def command(label, arguments, *, cwd=project):
        return run(engine, cwd, arguments, logs / f"patch-{label}.log", extra_env=csharp_env)

    def callbacks(output, events):
        if csharp_env is None:
            return [event for event in events if event.startswith(PREFIX + "data:") and "_patch:" in event]
        return [line for line in output.splitlines() if line.startswith("CSHARP_DATA_EXPORT ") and "_patch " in line]

    def write_payload(version):
        (project / "payload.gd").write_text(f'''extends Node

func _ready() -> void:
    var retained := FileAccess.get_file_as_string("res://patch_note.txt")
    print("PORTABLE_PATCH payload={version} retained=", retained)
    get_tree().quit(0 if retained == "base-data" else 4)
''')

    config = project / "export_presets.cfg"
    preset = config.read_text().replace('include_filter=""', 'include_filter="*.txt"', 1)
    require('custom_features="kotlin_pack"' in preset, "patch export requires a portable base preset")
    config.write_text(preset)
    (project / "patch_note.txt").write_text("base-data")
    write_payload("base")
    warm_editor(engine, logs, project, "patch-base", extra_env=csharp_env)
    base = temp / "portable-base.pck"
    result, _ = command("base-export", ["--export-pack", PLATFORM, str(base)])
    clean(result.stdout, "patch base")
    require(result.returncode == 0 and base.is_file() and base.read_bytes()[:4] == b"GDPC", "missing patch base")
    base_sha = digest(base)

    driver = temp / "mount_patch.gd"
    driver.write_text(PATCH_DRIVER)
    runtime = temp / "patch-runtime"
    runtime.mkdir()
    runtime_command = ["--main-pack", str(base), "--script", str(driver), "--quit-after", "300"]
    baseline, _ = command("base-runtime", runtime_command, cwd=runtime)
    clean(baseline.stdout, "patch base runtime")
    base_marker = "PORTABLE_PATCH payload=base retained=base-data"
    require(baseline.returncode == 0 and base_marker in baseline.stdout, "base runtime did not load original scene")
    write_payload("changed")

    cases = {}
    for kind, suffix in (("pack", ".pck"), ("zip", ".zip")):
        patch = temp / ("delta" + suffix)
        result, events = command(kind, ["--export-patch", PLATFORM, str(patch), "--patches", str(base)])
        clean(result.stdout, kind + " patch")
        trace = callbacks(result.stdout, events)
        expected = (f"custom_platform:data:{kind}_patch:debug=false:result=0:bases=1" if csharp_env is None
                    else f"CSHARP_DATA_EXPORT {kind}_patch 0 bases=1")
        require(result.returncode == 0 and patch.is_file() and trace == [expected], f"{kind}: patch callback failed: {trace}")
        if kind == "zip":
            with ZipFile(patch) as archive:
                require(archive.testzip() is None and "patch_note.txt" not in archive.namelist(),
                        "ZIP patch copied unchanged base data")
        else:
            require(patch.read_bytes()[:4] == b"GDPC", "invalid PCK patch header")
        loaded, _ = command(kind + "-runtime", runtime_command + ["--", str(patch)], cwd=runtime)
        clean(loaded.stdout, kind + " patch runtime")
        marker = "PORTABLE_PATCH payload=changed retained=base-data"
        require(loaded.returncode == 0 and marker in loaded.stdout and base_marker not in loaded.stdout,
                f"{kind}: overlay runtime did not load patched scene and retained base asset")
        cases[kind] = {"exit": result.returncode, "runtime_exit": loaded.returncode, "bytes": patch.stat().st_size,
                       "sha256": digest(patch), "callback": expected, "runtime_marker": marker}

    missing = temp / "missing-base.pck"
    rejected = temp / "missing-base-output.pck"
    result, events = command("missing-base", ["--export-patch", PLATFORM, str(rejected), "--patches", str(missing)])
    require(result.returncode > 0 and not rejected.exists() and not callbacks(result.stdout, events),
            "engine entered the patch callback with a missing base")
    missing_base = {"exit": result.returncode, "callback_invoked": False, "artifact": False}

    config.write_text(preset.replace('custom_features="kotlin_pack"', 'custom_features=""', 1))
    rejected = temp / "invalid-preset-output.zip"
    result, events = command("invalid-preset", ["--export-patch", PLATFORM, str(rejected), "--patches", str(base)])
    expected = ("custom_platform:data:zip_patch:debug=false:result=31:bases=1" if csharp_env is None
                else "CSHARP_DATA_EXPORT zip_patch 31 bases=1")
    trace = callbacks(result.stdout, events)
    require(result.returncode > 0 and not rejected.exists() and trace == [expected],
            "patch accepted a preset without the required feature")
    require(digest(base) == base_sha, "patch export changed its base pack")
    return {"base_sha256": base_sha, "base_exit": baseline.returncode, "base_marker": base_marker, "patches": cases,
            "missing_base": missing_base, "invalid_preset": {"exit": result.returncode, "callback": expected, "artifact": False}}


def verify(engine, logs, temp):
    runtime = temp / "runtime"
    runtime.mkdir()
    report = {
        "godot": subprocess.check_output([engine, "--headless", "--version"], text=True).strip(),
        "engine_sha256": digest(engine),
        "binding_sha256": digest(PROJECT / BINDING),
        "scope": (
            "Data-only PCK and ZIP with a compatible Godot executable. Standalone platform templates, native libraries, "
            "and one-click deployment are outside this fixture."
        ),
        "reproduce": ["python3 dev.py build", "python3 parity/custom_export_platform.py"],
        "runtime_features": (
            "In the pinned engine, EditorExportPlatform::get_features uses platform and preset virtuals during export. "
            "EditorExportPlatform::export_project_files writes project.binary custom features from preset custom_features "
            "and export plugin features. The runtime sees kotlin_pack while kotlin_platform remains export-only."
        ),
        "exports": {},
    }
    require(report["godot"].startswith("4.8.stable.official.6b1d9928d"), f"unexpected engine {report['godot']}")
    for kind, flag, suffix in (
        ("debug", "--export-debug", ".pck"), ("release", "--export-release", ".pck"),
        ("pack", "--export-pack", ".pck"), ("zip", "--export-pack", ".zip"),
    ):
        project = temp / kind
        make_project(project, "kotlin_pack")
        warm_editor(engine, logs, project, kind)
        pack = temp / (kind + suffix)
        result, events = run(engine, project, [flag, PLATFORM, str(pack)], logs / f"p5-221-{kind}.log")
        require(result.returncode == 0, f"{kind}: export exit {result.returncode}")
        clean(result.stdout, kind)
        require(pack.is_file() and pack.stat().st_size > 32, f"{kind}: missing artifact")
        with pack.open("rb") as archive:
            require(archive.read(4) == (b"PK\x03\x04" if kind == "zip" else b"GDPC"), f"{kind}: wrong artifact header")
        if kind == "zip":
            with ZipFile(pack) as archive:
                require(archive.testzip() is None and "project.binary" in archive.namelist(), f"{kind}: invalid package entries")
        require(events.count(PREFIX + "initialize") == events.count(PREFIX + "cleanup") == 1,
                f"{kind}: wrong initialize/cleanup sequence: {events}")
        require(all(PREFIX + f"features:{name}" in events for name in ("platform", "preset")),
                f"{kind}: engine feature callbacks absent: {events}")
        if kind in ("debug", "release"):
            debug = str(kind == "debug").lower()
            require(PREFIX + f"validate:debug={debug}:valid=true" in events, f"{kind}: Kotlin config callback absent")
            require(PREFIX + f"export:debug={debug}:result=0" in events, f"{kind}: Kotlin export callback absent")
        else:
            require(not any(":export:" in event for event in events), f"{kind}: called the project exporter")
            require(events.count(PREFIX + f"data:{kind}:debug=false:result=0") == 1,
                    f"{kind}: direct archive callback missing: {events}")
        ledger = check_ownership(result.stdout, 2)
        launched, _ = run(engine, runtime, ["--main-pack", str(pack), "--quit-after", "300"],
                          logs / f"p5-221-{kind}-runtime.log")
        clean(launched.stdout, kind + " runtime")
        marker = PAYLOAD + " kotlin_platform=false kotlin_pack=true extension_loaded=false"
        require(launched.returncode == 0 and marker in launched.stdout, f"{kind}: runtime marker absent: {launched.stdout}")
        report["exports"][kind] = {
            "sha256": digest(pack), "bytes": pack.stat().st_size, "exit": result.returncode,
            "runtime_exit": launched.returncode, "runtime_marker": marker, "callbacks": events, "shutdown": ledger,
        }

    invalid = temp / "invalid"
    make_project(invalid, "")
    warm_editor(engine, logs, invalid, "invalid")
    invalid_pack = temp / "invalid.pck"
    result, events = run(engine, invalid, ["--export-debug", PLATFORM, str(invalid_pack)], logs / "p5-221-invalid.log")
    require(result.returncode > 0 and not invalid_pack.exists(), "invalid feature accepted")
    config_error = "Kotlin Pack requires the kotlin_pack preset feature."
    require(config_error in result.stdout, "configuration error missing")
    require(PREFIX + "validate:debug=true:valid=false" in events, f"Kotlin validation callback missing: {events}")
    require(not any(":export:" in event for event in events), f"invalid export entered Kotlin export callback: {events}")
    report["invalid"] = {
        "exit": result.returncode, "artifact": False, "diagnostic": config_error, "callbacks": events,
        "shutdown": check_ownership(result.stdout, 2),
    }

    refused_data = temp / "refused-data"
    refused_data.mkdir()
    report["invalid_data"] = {}
    for kind, suffix in (("pack", ".pck"), ("zip", ".zip")):
        refused = refused_data / (kind + suffix)
        result, events = run(engine, invalid, ["--export-pack", PLATFORM, str(refused)],
                             logs / f"p5-221-invalid-data-{kind}.log")
        require(result.returncode > 0 and not refused.exists(), f"{kind}: missing feature produced data archive")
        require(PREFIX + f"data:{kind}:debug=false:result=31" in events, f"{kind}: expected Kotlin archive refusal")
        report["invalid_data"][kind] = {"exit": result.returncode, "artifact": False, "callbacks": events}

    wrong_suffix = temp / "wrong-suffix"
    make_project(wrong_suffix, "kotlin_pack")
    warm_editor(engine, logs, wrong_suffix, "wrong-suffix")
    wrong_output = temp / "invalid.zip"
    result, events = run(engine, wrong_suffix, ["--export-debug", PLATFORM, str(wrong_output)],
                         logs / "p5-221-wrong-suffix.log")
    require(result.returncode > 0 and not wrong_output.exists(), "wrong suffix accepted")
    require(PREFIX + "reject_suffix" in events, f"Kotlin suffix rejection callback missing: {events}")
    report["wrong_suffix"] = {
        "exit": result.returncode, "artifact": False, "callbacks": events, "shutdown": check_ownership(result.stdout, 2),
    }

    disabled = temp / "disabled"
    make_project(disabled, "kotlin_pack", plugin=False)
    warm_editor(engine, logs, disabled, "disabled")
    disabled_pack = temp / "disabled.pck"
    result, events = run(engine, disabled, ["--export-debug", PLATFORM, str(disabled_pack)], logs / "p5-221-disabled.log")
    require(result.returncode > 0 and not disabled_pack.exists() and not events, "unregistered platform exported")
    disabled_error = f"Invalid export preset name: {PLATFORM}."
    require(disabled_error in result.stdout, "unregistered platform error missing")
    report["disabled"] = {"exit": result.returncode, "artifact": False, "diagnostic": disabled_error, "callbacks": events}

    lifecycle = temp / "lifecycle"
    make_project(lifecycle, "kotlin_pack", lifecycle=True)
    result, events = run(engine, lifecycle, ["--editor", "--quit-after", "1200"], logs / "p5-221-lifecycle.log")
    clean(result.stdout, "lifecycle")
    marker = "KOTLIN_CUSTOM_PLATFORM:cycles=2 platform_instances_released=2 logos_released=2 packed_strings=nonempty,empty"
    require(result.returncode == 0 and marker in result.stdout, f"lifecycle failed with exit {result.returncode}")
    require([event.rsplit(":", 1)[0] if ":register:" in event else event for event in events] == [
        PREFIX + "initialize", PREFIX + "register", PREFIX + "cleanup", PREFIX + "unregister",
        PREFIX + "initialize", PREFIX + "register", PREFIX + "cleanup", PREFIX + "unregister",
    ], f"wrong lifecycle callback order: {events}")
    report["lifecycle"] = {
        "exit": result.returncode, "marker": marker, "callbacks": events, "shutdown": check_ownership(result.stdout, 4),
    }
    patch_project = temp / "patch-project"
    patch_logs = logs / "patches"
    patch_logs.mkdir(exist_ok=True)
    make_project(patch_project, "kotlin_pack")
    report["patches"] = verify_patch_exports(engine, patch_project, patch_logs, temp)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--godot-app", type=Path, default=GODOT_APP)
    parser.add_argument("--logs", type=Path, default=ROOT / "logs/development")
    args = parser.parse_args()
    args.logs.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="godot-kotlin-custom-export-") as temp:
        root = Path(temp)
        app = root / "Godot.app"
        shutil.copytree(args.godot_app, app, symlinks=True)
        (root / "_sc_").touch()
        report = verify(app / EDITOR_BINARY, args.logs, root)
    (args.logs / "p5-221-custom-export-platform.json").write_text(json.dumps(report, indent=2) + "\n")
    print("P5-221 custom export platform passed (headless)")


if __name__ == "__main__":
    main()
