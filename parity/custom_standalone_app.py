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


DEFAULT_TEMPLATE = Path.home() / "Library/Application Support/Godot/export_templates/4.8.beta2/macos.zip"
TEMPLATE_SHA256 = "f34137578a4930317824aa13cb426e440c4959269f7b66154442c947c49e576c"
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


def verify(engine, template, logs, temp):
    version = subprocess.check_output([engine, "--headless", "--version"], text=True).strip()
    require(version == "4.8.beta2.official.cafc17a19", f"unexpected Godot version {version}")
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

    bad_template = temp / "wrong.zip"
    bad_template.write_bytes(b"intentionally incompatible")
    report["rejections"] = {}
    for case, opts, debug, archive, diagnostic in (
        ("missing-template", {}, True, temp / "missing.zip", "require the official Godot 4.8-beta2 macos.zip"),
        ("wrong-template", {}, True, bad_template, "template SHA-256 mismatch"),
        ("missing-runtime", {"missing_release": True}, False, template, "runtime is missing"),
        ("broken-runtime", {"broken_release": True}, False, template, "native macOS exporter failed"),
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--godot-app", type=Path, default=GODOT_APP)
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
    (args.logs / "custom-standalone-app.json").write_text(json.dumps(report, indent=2) + "\n")
    print("Kotlin Pack standalone Debug and Release apps passed (headless)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
