#!/usr/bin/env python3
"""Export and launch real Kotlin Pack standalone Debug and Release apps headlessly.

Build both bindings with dev.py build and dev.py build-release first. The pinned
macos.zip installed by dev.py setup is the default template.
"""
import argparse
import json
import os
from pathlib import Path
import plistlib
import re
import shutil
import subprocess
import tempfile

from custom_export_platform import (
    BINDING, EDITOR_BINARY, GODOT_APP, PLATFORM, PREFIX, PROJECT, ROOT,
    check_ownership, clean, digest, make_project, require, run, warm_editor,
)


DEFAULT_TEMPLATE = Path.home() / "Library/Application Support/Godot/export_templates/4.8.beta3/macos.zip"
TEMPLATE_SHA256 = "9f311ef9cadf62027e9ba59043555edb03eb663c0792e4e414a2a7ac22b172a7"
RELEASE_BINDING = BINDING.parent.parent / "release" / BINDING.name
FEATURES = "kotlin_pack,kotlin_macos_app"
PAYLOAD_SCRIPT = """extends Node

func _ready() -> void:
	var script: Script = load("res://scripts/kotlin_item.kt")
	var item: Resource = script.new()
	var state: String = item.kotlin_state()
	var ok := ClassDB.class_exists("KotlinScript") and OS.has_feature("template") and state.begins_with("script=KotlinItem ")
	print("KOTLIN_STANDALONE loaded=%s template=%s debug=%s state=%s" % [
		ClassDB.class_exists("KotlinScript"), OS.has_feature("template"), OS.is_debug_build(), state])
	item = null
	script = null
	get_tree().quit(0 if ok else 1)
"""


FILTERED_PAYLOAD = """extends Node

func _ready() -> void:
	var script: Script = load("res://scripts/kotlin_item.kt")
	var item: Resource = script.new() if script != null else null
	var ok: bool = item != null and item.kotlin_state().begins_with("script=KotlinItem ")
	item = null
	var include_ok := FileAccess.get_file_as_string("res://markers/keep.txt") == "included"
	var exclude_ok := not FileAccess.file_exists("res://markers/skip.txt")
	var selection_ok := not ResourceLoader.exists("res://omitted.tres")
	var expected_extra := EXPECTED_EXTRA
	var resource_ok := ResourceLoader.exists("res://release_resource.tres") == expected_extra
	var textures_ok := true
	if EXPECT_CUSTOMIZED_TEXTURES:
		var stripped := ResourceLoader.load("res://textures/stripped.tres") as PlaceholderTexture2D
		var kept := ResourceLoader.load("res://textures/kept.tres") as GradientTexture2D
		textures_ok = stripped != null and stripped.get_size() == Vector2(8, 4) and kept != null and kept.gradient != null
		print("KOTLIN_STANDALONE_CUSTOMIZED strip_and_override=%s" % textures_ok)
	print("KOTLIN_STANDALONE_FILTER include=%s exclude=%s selection=%s resource=%s kotlin=%s" % [
		include_ok, exclude_ok, selection_ok, resource_ok, ok])
	get_tree().quit(int(not (include_ok and exclude_ok and selection_ok and resource_ok and ok and textures_ok)))
"""

GRADIENT_TEXTURE = """[gd_resource type="GradientTexture2D" load_steps=2 format=3]

[sub_resource type="Gradient" id="Gradient_test"]

[resource]
gradient = SubResource("Gradient_test")
width = 8
height = 4
"""

FILTER_WITNESS = """@tool
extends EditorPlugin

class Witness extends EditorExportPlugin:
	func _get_name() -> String:
		return "SelectionWitness"

	func _supports_platform(_platform: EditorExportPlatform) -> bool:
		return true

	func _export_begin(_features: PackedStringArray, _debug: bool, _path: String, _flags: int) -> void:
		print("KOTLIN_FILTER_CALLBACK begin")

	func _export_file(path: String, _type: String, _features: PackedStringArray) -> void:
		if path == "res://markers/keep.txt":
			print("KOTLIN_FILTER_CALLBACK payload")

	func _export_end() -> void:
		print("KOTLIN_FILTER_CALLBACK end")

var witness: Witness

func _enter_tree() -> void:
	witness = Witness.new()
	add_export_plugin(witness)

func _exit_tree() -> void:
	remove_export_plugin(witness)
	witness = null
"""


MENU_DRIVER = """@tool
extends EditorPlugin

const LABEL := "Run Kotlin Pack App (Headless)"

func _enter_tree() -> void:
	call_deferred("_probe")

func _menu_item() -> Array:
	for node in get_tree().root.find_children("*", "PopupMenu", true, false):
		var menu := node as PopupMenu
		for index in menu.item_count:
			if menu.get_item_text(index) == LABEL:
				return [menu, index]
	return []

func _probe() -> void:
	await get_tree().process_frame
	var item := _menu_item()
	var config := ConfigFile.new()
	var events_path := OS.get_environment("GODOT_KOTLIN_PIPELINE_LOG")
	if item.is_empty() or config.load("res://export_presets.cfg") != OK:
		get_tree().quit(1)
		return
	if FileAccess.get_file_as_string(events_path).contains("custom_platform:tool_run:start"):
		get_tree().quit(2)
		return
	config.set_value("runnable_presets", "Kotlin Pack", "Kotlin Pack")
	config.set_value("preset.0", "export_path", OS.get_environment("GODOT_KOTLIN_TOOL_RUN_APP"))
	if config.save("res://export_presets.cfg") != OK:
		get_tree().quit(3)
		return
	var menu := item[0] as PopupMenu
	menu.index_pressed.emit(item[1])
	menu.index_pressed.emit(item[1])
	var finished := false
	for frame in range(1200):
		var events := FileAccess.get_file_as_string(events_path)
		if events.contains("custom_platform:tool_run:exit=0"):
			finished = true
			break
		await get_tree().process_frame
	if not finished:
		get_tree().quit(4)
		return
	config.set_value("preset.0", "export_path", OS.get_environment("GODOT_KOTLIN_TOOL_RUN_APP") + "-missing.app")
	if config.save("res://export_presets.cfg") != OK:
		get_tree().quit(5)
		return
	menu.index_pressed.emit(item[1])
	EditorInterface.set_plugin_enabled("custom_platform", false)
	await get_tree().process_frame
	if not _menu_item().is_empty():
		get_tree().quit(6)
		return
	print("KOTLIN_STANDALONE_TOOL_MENU launch=1 refused=2 unregistered=true")
	get_tree().quit()
"""


def app_executable(app):
    contents = app / "Contents"
    with (contents / "Info.plist").open("rb") as plist:
        name = plistlib.load(plist)["CFBundleExecutable"]
    require(isinstance(name, str) and Path(name).name == name and name not in (".", ".."),
            f"invalid CFBundleExecutable in {app}")
    executable = contents / "MacOS" / name
    require(executable.is_file() and os.access(executable, os.X_OK), f"executable missing in {app}")
    return executable


def macho_uuid(path):
    output = subprocess.check_output(["/usr/bin/dwarfdump", "--uuid", path], text=True)
    matches = re.findall(r"UUID: ([0-9A-F-]+) \(arm64\)", output)
    require(len(matches) == 1, f"missing unique arm64 UUID in {path}")
    return matches[0]


def make_app_project(path, *, missing_release=False, broken_release=False, selected_scenes=False):
    make_project(path, FEATURES)
    config = path / "export_presets.cfg"
    if not selected_scenes:
        config.write_text(config.read_text().replace('export_filter="scenes"', 'export_filter="all_resources"'))
    if not missing_release:
        library = path / RELEASE_BINDING
        library.parent.mkdir(parents=True)
        if broken_release:
            library.write_bytes(b"not a Mach-O runtime")
        else:
            shutil.copy2(PROJECT / RELEASE_BINDING, library)
    shutil.copy2(PROJECT / "scripts/kotlin_item.kt", path / "scripts/kotlin_item.kt")
    (path / "payload.gd").write_text(PAYLOAD_SCRIPT)


def export(engine, project, app, logs, case, *, debug=True, template):
    args = ["--export-debug" if debug else "--export-release", PLATFORM, str(app)]
    result, events = run(engine, project, args, logs / f"custom-app-{case}.log",
                         extra_env={"GODOT_KOTLIN_CUSTOM_MACOS_TEMPLATE": str(template)})
    require(not list(app.parent.glob(".godot-kotlin-app-*")), f"{case}: staging directory remains")
    return result, events


def verify_tool_menu(engine, app, logs, temp):
    project = temp / "tool-menu"
    make_app_project(project)
    driver = project / "addons/tool_menu_probe"
    driver.mkdir()
    (driver / "plugin.cfg").write_text('[plugin]\nname="Tool menu probe"\nscript="driver.gd"\n')
    (driver / "driver.gd").write_text(MENU_DRIVER)
    settings = project / "project.godot"
    settings.write_text(settings.read_text().replace(
        '"res://addons/custom_platform/plugin.cfg")',
        '"res://addons/custom_platform/plugin.cfg", "res://addons/tool_menu_probe/plugin.cfg")',
    ))
    result, events = run(engine, project, ["--editor", "--quit-after", "1800"], logs / "custom-app-tool-menu.log",
                         extra_env={"GODOT_KOTLIN_TOOL_RUN_APP": str(app)})
    clean(result.stdout, "standalone tool menu")
    marker = "KOTLIN_STANDALONE_TOOL_MENU launch=1 refused=2 unregistered=true"
    require(result.returncode == 0 and marker in result.stdout, f"tool menu failed ({result.returncode})")
    require("KOTLIN_STANDALONE loaded=true template=true debug=false state=script=KotlinItem " in result.stdout,
            "tool menu did not run the packaged Release payload")
    require(events.count(PREFIX + "tool_run:start") == events.count(PREFIX + "tool_run:exit=0") == 1,
            "tool menu launched a process without exactly one successful finish")
    for diagnostic in ("already active", "missing its bundle"):
        require(any(":tool_run:reject:" in event and diagnostic in event for event in events),
                f"tool menu did not refuse {diagnostic}")
    require(events.count(PREFIX + "unregister") == 1, "tool menu host did not unregister")
    return {"exit": result.returncode, "marker": marker, "callbacks": events,
            "shutdown": check_ownership(result.stdout, 2)}


def verify(engine, template, logs, temp):
    version = subprocess.check_output([engine, "--headless", "--version"], text=True).strip()
    require(version == "4.8.beta3.official.c51ff06e8", f"unexpected Godot version {version}")
    require(digest(template) == TEMPLATE_SHA256, "input template differs from the pinned archive")
    report = {"godot": version, "engine_sha256": digest(engine), "template_sha256": TEMPLATE_SHA256, "apps": {}}
    runtime = temp / "runtime"
    runtime.mkdir()
    for variant, debug, binding in (("debug", True, BINDING), ("release", False, RELEASE_BINDING)):
        project = temp / variant
        make_app_project(project)
        warm_editor(engine, logs, project, "standalone-" + variant)
        app = temp / f"Standalone-{variant}.app"
        result, events = export(engine, project, app, logs, variant, debug=debug, template=template)
        require(result.returncode == 0 and app.is_dir(), f"{variant}: export failed ({result.returncode})")
        clean(result.stdout, variant)
        require(PREFIX + f"standalone:debug={str(debug).lower()}:result=0" in events,
                f"{variant}: did not publish through the Kotlin callback")
        executable = app_executable(app)
        library = app / "Contents/Frameworks" / BINDING.name
        require(macho_uuid(library) == macho_uuid(PROJECT / binding), f"{variant}: wrong deployed native library")
        require(subprocess.check_output(["/usr/bin/lipo", "-archs", executable], text=True).strip() == "arm64",
                f"{variant}: executable is not arm64")
        subprocess.run(["/usr/bin/codesign", "--verify", "--deep", "--strict", app], check=True)
        packs = list((app / "Contents/Resources").glob("*.pck"))
        require(len(packs) == 1 and packs[0].read_bytes()[:4] == b"GDPC", f"{variant}: invalid pack")
        result, _ = run(executable, runtime, ["--quit-after", "300"], logs / f"custom-app-{variant}-runtime.log")
        clean(result.stdout, variant + " runtime")
        marker = f"KOTLIN_STANDALONE loaded=true template=true debug={str(debug).lower()} state=script=KotlinItem "
        require(result.returncode == 0 and marker in result.stdout, f"{variant}: the app did not run its Kotlin payload")
        report["apps"][variant] = {
            "export_exit": 0, "runtime_exit": result.returncode, "runtime": next(line for line in result.stdout.splitlines() if marker in line),
            "engine_sha256": digest(executable), "runtime_dylib_uuid": macho_uuid(library), "pack_sha256": digest(packs[0]),
            "codesign": "strict deep verification passed", "callbacks": events,
        }
        export_output = (logs / f"custom-app-{variant}.log").read_text()
        report["apps"][variant]["shutdown"] = check_ownership(export_output, 2)
    require(report["apps"]["debug"]["runtime_dylib_uuid"] != report["apps"]["release"]["runtime_dylib_uuid"],
            "debug and release shared libraries have the same UUID")

    report["tool_menu"] = verify_tool_menu(engine, temp / "Standalone-release.app", logs, temp)

    bad_template = temp / "wrong.zip"
    bad_template.write_bytes(b"intentionally incompatible")
    report["rejections"] = {}
    for case, opts, debug, archive, diagnostic in (
        ("missing-template", {}, True, temp / "missing.zip", "require the official Godot 4.8-beta3 macos.zip"),
        ("wrong-template", {}, True, bad_template, "template SHA-256 mismatch"),
        ("missing-runtime", {"missing_release": True}, False, template, "runtime is missing"),
        ("broken-runtime", {"broken_release": True}, False, template, "requires a thin arm64 executable and Kotlin dylib"),
        ("unsupported-filter", {"selected_scenes": True}, True, template, "require export all resources"),
        ("existing-destination", {}, True, template, "destination already exists"),
    ):
        project = temp / case
        make_app_project(project, **opts)
        warm_editor(engine, logs, project, "standalone-" + case)
        app = temp / f"{case}.app"
        sentinel = app / "preserve"
        if case == "existing-destination":
            app.mkdir()
            sentinel.write_text("keep this destination")
        result, events = export(engine, project, app, logs, case, debug=debug, template=archive)
        require(result.returncode > 0 and (diagnostic in result.stdout or any(diagnostic in event for event in events)),
                f"{case}: expected explicit refusal")
        if case == "existing-destination":
            require(list(app.iterdir()) == [sentinel] and sentinel.read_text() == "keep this destination",
                    f"{case}: previous destination changed")
        else:
            require(not app.exists(), f"{case}: refused export left an app")
        report["rejections"][case] = {
            "exit": result.returncode, "diagnostic": diagnostic, "callbacks": events,
            "shutdown": check_ownership(result.stdout, 2),
        }
    return report


def filtered_project(project, kind, *, drop_main=False):
    make_app_project(project)
    expected_extra = "false" if kind == "scenes" else "true"
    payload = FILTERED_PAYLOAD.replace("EXPECTED_EXTRA", expected_extra)
    (project / "payload.gd").write_text(payload.replace("EXPECT_CUSTOMIZED_TEXTURES", str(kind == "customized").lower()))
    if kind == "customized":
        textures = project / "textures"
        textures.mkdir()
        for name in ("stripped.tres", "kept.tres"):
            (textures / name).write_text(GRADIENT_TEXTURE)
    markers = project / "markers"
    markers.mkdir()
    (markers / "keep.txt").write_text("included")
    (markers / "skip.txt").write_text("excluded")
    for filename in ("omitted.tres", "release_resource.tres"):
        (project / filename).write_text('[gd_resource type="Resource" format=3]\n\n[resource]\n')
    config = project / "export_presets.cfg"
    selected = {
        "scenes": '"res://payload.tscn"',
        "resources": '"res://payload.tscn", "res://release_resource.tres"',
        "exclude": '"res://omitted.tres"',
        "customized": "",
    }[kind]
    filter_setting = f'export_filter="{kind}"'
    if kind == "customized":
        filter_setting += '\ncustomized_files={"res://": "keep", "res://omitted.tres": "remove", "res://textures/": "strip", "res://textures/kept.tres": "keep"}'
    excluded = "markers/skip.txt,payload.tscn" if drop_main else "markers/skip.txt"
    config.write_text(config.read_text()
                      .replace('export_filter="all_resources"', filter_setting)
                      .replace('PackedStringArray("res://payload.tscn")', f'PackedStringArray({selected})')
                      .replace('include_filter=""',
                               'include_filter="markers/*.txt,addons/godot-kotlin/godot_kotlin.gdextension,scripts/kotlin_item.kt"')
                      .replace('exclude_filter=""', f'exclude_filter="{excluded}"'))
    witness = project / "addons/filter_witness"
    witness.mkdir()
    (witness / "plugin.cfg").write_text('[plugin]\nname="Selection witness"\nscript="driver.gd"\n')
    (witness / "driver.gd").write_text(FILTER_WITNESS)
    settings = project / "project.godot"
    settings.write_text(settings.read_text().replace(
        '"res://addons/custom_platform/plugin.cfg")',
        '"res://addons/custom_platform/plugin.cfg", "res://addons/filter_witness/plugin.cfg")',
    ))


def verify_selection(engine, template, logs, temp):
    version = subprocess.check_output([engine, "--headless", "--version"], text=True).strip()
    require(version.startswith("4.8.beta3.") and version.endswith(".c51ff06e8"), f"selection engine differs from pinned source: {version}")
    report = {"godot": version, "engine_sha256": digest(engine), "apps": {}}
    runtime = temp / "filtered-runtime"
    runtime.mkdir()
    for variant, debug, kind in (("selected-scenes-debug", True, "scenes"),
                                 ("selected-resources-release", False, "resources"),
                                 ("excluded-resources-debug", True, "exclude"),
                                 ("customized-resources-release", False, "customized")):
        project = temp / variant
        filtered_project(project, kind)
        warm_editor(engine, logs, project, variant)
        config = project / "export_presets.cfg"
        before = config.read_bytes()
        app = temp / f"{variant}.app"
        result, events = export(engine, project, app, logs, variant, debug=debug, template=template)
        require(result.returncode == 0 and app.is_dir(), f"{variant}: filtered export failed")
        clean(result.stdout, variant)
        callbacks = re.findall(r"^KOTLIN_FILTER_CALLBACK (\w+)$", result.stdout, re.M)
        require(callbacks == ["begin", "payload", "end"], f"{variant}: unexpected callback sequence {callbacks}")
        require(config.read_bytes() == before, f"{variant}: export changed the live preset")
        executable = app_executable(app)
        subprocess.run(["/usr/bin/codesign", "--verify", "--deep", "--strict", app], check=True)
        result, _ = run(executable, runtime, ["--quit-after", "300"], logs / f"{variant}-runtime.log")
        clean(result.stdout, variant + " runtime")
        marker = "KOTLIN_STANDALONE_FILTER include=true exclude=true selection=true resource=true kotlin=true"
        require(result.returncode == 0 and marker in result.stdout, f"{variant}: runtime selection differs")
        report["apps"][variant] = {"runtime_exit": 0, "marker": marker, "callbacks": callbacks,
                                   "platform_events": events, "source_preset_unchanged": True}
        if kind == "customized":
            texture_marker = "KOTLIN_STANDALONE_CUSTOMIZED strip_and_override=true"
            require(texture_marker in result.stdout, "customized-resources-release: expected strip and keep override")
            report["apps"][variant]["texture_marker"] = texture_marker
    project = temp / "main-scene-excluded"
    filtered_project(project, "scenes", drop_main=True)
    warm_editor(engine, logs, project, "main-scene-excluded")
    app = temp / "main-scene-excluded.app"
    result, events = export(engine, project, app, logs, "main-scene-excluded", template=template)
    reason = "resource selection omits the project main scene"
    require(result.returncode != 0 and not app.exists() and any(reason in event for event in events),
            "main-scene exclusion must fail without publishing a partial app")
    report["excluded_main"] = {"exit": result.returncode, "diagnostic": reason, "app_published": False}
    return report


def verify_stock_filters(engine, template, logs, temp):
    report = {}
    for kind in ("exclude", "customized"):
        case = f"stock-{kind}-refused"
        project = temp / case
        filtered_project(project, kind)
        warm_editor(engine, logs, project, case)
        config = project / "export_presets.cfg"
        before = config.read_bytes()
        app = temp / f"{case}.app"
        result, _ = export(engine, project, app, logs, case, template=template)
        reason = "require export all resources on stock Godot"
        require(result.returncode > 0 and not app.exists() and reason in result.stdout,
                f"{case}: stock editor must reject filtered export without publishing")
        require(config.read_bytes() == before, f"{case}: export changed the live preset")
        report[kind] = {"exit": result.returncode, "diagnostic": reason, "app_published": False,
                        "source_preset_unchanged": True}
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--godot-app", type=Path, default=GODOT_APP)
    parser.add_argument("--selection-engine", type=Path, help="Pinned editor with the optional resource selection patch.")
    parser.add_argument("--template", type=Path, default=DEFAULT_TEMPLATE)
    parser.add_argument("--logs", type=Path, default=ROOT / "logs/development")
    parser.add_argument("--launch-app", type=Path, help="Run the bundle's own executable headlessly from an empty directory.")
    args = parser.parse_args()
    if args.launch_app:
        with tempfile.TemporaryDirectory(prefix="godot-kotlin-app-launch-") as directory:
            return subprocess.call([app_executable(args.launch_app.resolve()), "--headless", "--quit-after", "300"],
                                   cwd=directory)

    args.logs.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="godot-kotlin-standalone-") as directory:
        root = Path(directory)
        app = root / "Godot.app"
        shutil.copytree(args.godot_app, app, symlinks=True)
        (root / "_sc_").touch()
        report = verify(app / EDITOR_BINARY, args.template.resolve(), args.logs, root)
        if args.selection_engine:
            report["stock_resource_selection"] = verify_stock_filters(app / EDITOR_BINARY, args.template.resolve(), args.logs, root)
            selection = root / "selection"
            selection.mkdir()
            (selection / "_sc_").touch()
            engine = selection / "Godot"
            shutil.copy2(args.selection_engine, engine)
            report["resource_selection"] = verify_selection(engine, args.template.resolve(), args.logs, root)
    (args.logs / "custom-standalone-app.json").write_text(json.dumps(report, indent=2) + "\n")
    print("Kotlin Pack standalone Debug and Release apps passed (headless)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
