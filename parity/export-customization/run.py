#!/usr/bin/env python3
"""Verify real stock export customization and cache invalidation after a debug build."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
LIBRARY = Path("addons/godot-kotlin/bin/debug/libgodot_kotlin_binding.dylib")
MANIFEST = Path("addons/godot-kotlin/godot_kotlin.gdextension")
ERROR = re.compile(r"(?m)^(?:SCRIPT )?ERROR:|Leaked instance|leaked at exit")
CONFIG = '''config_version=5

[application]
config/name="Export Customization"
run/main_scene="res://customization/payload.tscn"

[rendering]
renderer/rendering_method="gl_compatibility"

[debug]
file_logging/enable_file_logging=false

[editor_plugins]
enabled=PackedStringArray("res://addons/customization/plugin.cfg")
'''
PRESET = '''[preset.0]
name="CPU Pack"
platform="macOS"
runnable=false
export_filter="all_resources"
include_filter=""
exclude_filter="addons/*,scripts/*"
custom_features="customization_probe"

[preset.0.options]
binary_format/architecture="arm64"
'''
RESOURCE = '''[gd_resource type="Resource" format=3]

[resource]
resource_name = "AuthorResource"
'''
SCENE = '''[gd_scene load_steps=2 format=3]

[ext_resource type="Resource" path="res://customization/payload.tres" id="1"]

[node name="Payload" type="Node"]
metadata/payload = ExtResource("1")
metadata/customized = "AuthorScene"
'''


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def require(value, message):
    if not value:
        raise RuntimeError(message)


def run(engine, project, args, log, env):
    try:
        result = subprocess.run(
            [str(engine), "--headless", "--path", str(project), *args],
            cwd=project, env=env, text=True, stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT, timeout=150,
        )
    except subprocess.TimeoutExpired as error:
        captured = (error.stdout or b"").decode(errors="replace")
        log.write_text(captured + "\nPROCESS_TIMEOUT=150\n")
        raise RuntimeError(f"Godot did not finish within 150 seconds: {log}") from error
    log.write_text(result.stdout + f"\nPROCESS_EXIT={result.returncode}\n")
    require(result.returncode == 0 and not ERROR.search(result.stdout), str(log))
    return result.stdout


def prepare(project, binding_project, *, managed=False):
    project.mkdir()
    files = (Path("CSharpReference.csproj"), Path("scripts/ExportCustomizationReference.cs"),
             Path("scripts/BuildProfileLifetime.cs"), Path("scripts/ExportCustomizationFactory.cs")) if managed else (
                 MANIFEST, LIBRARY, Path("scripts/kotlin_export_customization.kt"))
    for relative in files:
        destination = project / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(binding_project / relative, destination)
    if managed:
        shutil.copytree(binding_project / ".godot/mono", project / ".godot/mono")
        relative = Path(".godot/mono/temp/bin/Debug/CSharpReference.dll")
        require(digest(binding_project / relative) == digest(project / relative),
                "managed project assembly changed during copying")
    (project / "customization").mkdir()
    (project / "customization/payload.tres").write_text(RESOURCE)
    (project / "customization/payload.tscn").write_text(SCENE)
    (project / "project.godot").write_text(project_config(managed))
    (project / "export_presets.cfg").write_text(PRESET)
    for name, script in (("customization", "host.gd"), ("driver", "lifecycle.gd")):
        addon = project / "addons" / name
        addon.mkdir(parents=True, exist_ok=True)
        shutil.copy2(HERE / script, addon / "plugin.gd")
        (addon / "plugin.cfg").write_text(f'[plugin]\nname="{name}"\nscript="plugin.gd"\n')
    if not managed:
        shutil.copy2(HERE / "kotlin_ledger.gd", project / "addons/driver/kotlin_ledger.gd")
    if managed:
        host = project / "addons/customization/plugin.gd"
        host.write_text(host.read_text().replace("res://scripts/kotlin_export_customization.kt",
                                                 "res://scripts/ExportCustomizationFactory.cs"))


def project_config(managed):
    return CONFIG + '\n[dotnet]\nproject/assembly_name="CSharpReference"\n' if managed else CONFIG


def shutdown(output):
    found = re.findall(r"script counters: (.*)", output)
    require(found, "missing Kotlin shutdown counters")
    values = {key: int(value) for key, value in re.findall(r"(\w+)=(\d+)", found[-1])}
    require(values["instance_create"] == values["instance_free"] >= 1, "exporter instance was not released")
    for key in ("instances_alive", "owned_live", "owned_dropped_on_free", "pending_release", "script_refs_held"):
        require(values[key] == 0, f"export retained {key}")
    return {key: values[key] for key in ("instance_create", "instance_free", "owned_open", "owned_released", "owned_live")}


def verify(engine, binding_project, logs, work, *, managed=False, extra_env=None, runtime_engine=None):
    project = work / "project"
    prepare(project, binding_project, managed=managed)
    events = work / "callbacks.log"
    env = os.environ.copy()
    env.update(extra_env or {})
    env["GODOT_KOTLIN_PIPELINE_LOG"] = str(events)
    env.pop("GODOT_KOTLIN_MANUAL_LOADER", None)
    env.pop("GODOT_KOTLIN_EDITOR_PROBE", None)
    version = subprocess.check_output([engine, "--headless", "--version"], text=True).strip()
    expected_version = "4.8.stable." + ("mono." if managed else "") + "official.6b1d9928d"
    require(version.startswith(expected_version), f"wrong engine {version}")
    runtime_engine = runtime_engine or engine
    config = project_config(managed)
    run(engine, project, ["--editor", "--quit-after", "120"], logs / "prepare.log", env)
    files = [project / "customization/payload.tres", project / "customization/payload.tscn"]
    authored = {path.name: digest(path) for path in files}
    outputs = {}
    # A second export reuses identical source bytes and the same mode/hash. The third changes only the hash's mode.
    for label, mode in (("first", "one"), ("cached", "one"), ("changed", "two"), ("disabled", "off")):
        env["GODOT_KOTLIN_CUSTOMIZATION_MODE"] = mode if mode != "off" else "one"
        settings = config if mode != "off" else config.replace(
            'enabled=PackedStringArray("res://addons/customization/plugin.cfg")', "enabled=PackedStringArray()")
        (project / "project.godot").write_text(settings)
        events.write_text("")
        pack = work / f"{label}.pck"
        try:
            output = run(engine, project, ["--export-pack", "CPU Pack", str(pack)], logs / f"{label}-export.log", env)
        finally:
            callbacks = events.read_text().splitlines()
            (logs / f"{label}-callbacks.log").write_text("\n".join(callbacks) + "\n")
        ledger = shutdown(output) if mode != "off" and not managed else {}
        env["GODOT_KOTLIN_CUSTOMIZATION_EXPECT"] = mode
        played = run(runtime_engine, work, ["--main-pack", str(pack), "--script", str(HERE / "read_pack.gd")],
                     logs / f"{label}-pack.log", env)
        marker = f"EXPORT_CUSTOMIZATION_PAYLOAD mode={mode} direct=true linked=true scene=true"
        require(marker in played, f"pack content wrong for {label}")
        # A separate process checks cached resource reads without loading any editor plugin.
        (project / "project.godot").write_text(config.replace(
            'enabled=PackedStringArray("res://addons/customization/plugin.cfg")', "enabled=PackedStringArray()"))
        original = run(runtime_engine, project, ["--script", str(HERE / "read_source.gd")],
                       logs / f"{label}-source.log", env)
        require("EXPORT_CUSTOMIZATION_SOURCE original=true" in original, f"source changed for {label}")
        require(authored == {path.name: digest(path) for path in files}, f"source bytes changed for {label}")
        if mode != "off":
            if managed:
                require(callbacks.count("customize:factory:sentinel:ExportCustomizationFactory:v1") == 1,
                        f"managed factory did not activate for {label}")
                require(callbacks.count("customize:factory:exporter:KotlinExportCustomization") == 1,
                        f"managed exporter was not constructed for {label}")
            require(callbacks.count("customize:source_cache:original=true") == 1,
                    f"editor's cached authoring resources changed for {label}")
            require(callbacks.count(f"customize:resources:begin:{mode}") == 1, f"resource begin {label}")
            require(callbacks.count(f"customize:scenes:begin:{mode}") == 1, f"scene begin {label}")
            require(callbacks.count(f"customize:scenes:end:{mode}") == 1, f"scene end {label}")
            require(len([event for event in callbacks if event.startswith(f"customize:resources:end:{mode}:")]) == 1,
                    f"resource end {label}")
            scene_calls = [event for event in callbacks if event.startswith(f"customize:scene:{mode}:")]
            resource_calls = [event for event in callbacks if event.startswith(f"customize:resource:{mode}:")]
            if label == "cached":
                require(not scene_calls and not resource_calls, "unchanged source/hash missed the stock export cache")
            else:
                require(scene_calls and resource_calls, f"customization was not invoked for {label}")
        else:
            require(not callbacks, "disabled plugin still received customization callbacks")
        cache = sorted(path.relative_to(project / ".godot/exported").parts[0]
                       for path in (project / ".godot/exported").glob("*/file_cache"))
        outputs[label] = {"mode": mode, "pack_sha256": digest(pack), "callbacks": callbacks,
                          "cache_directories": cache, "shutdown": ledger, "source_unchanged": True}
    require(outputs["first"]["pack_sha256"] == outputs["cached"]["pack_sha256"], "cached pack differs")
    require(outputs["changed"]["pack_sha256"] != outputs["first"]["pack_sha256"], "changed mode reused stale pack")
    require(set(outputs["changed"]["cache_directories"]) > set(outputs["first"]["cache_directories"]),
            "configuration hash did not create a distinct native export cache")
    (project / "project.godot").write_text(config.replace(
        'enabled=PackedStringArray("res://addons/customization/plugin.cfg")',
        'enabled=PackedStringArray("res://addons/driver/plugin.cfg")'))
    lifecycle = run(engine, project, ["--editor", "--quit-after", "3600"], logs / "lifecycle.log", env)
    require("EXPORT_CUSTOMIZATION_LIFECYCLE rounds=2 instances=true released=true" in lifecycle,
            "two-cycle exporter lifetime test failed")
    artifact = (binding_project / ".godot/mono/temp/bin/Debug/CSharpReference.dll"
                if managed else binding_project / LIBRARY)
    report = {"engine": version, "engine_sha256": digest(engine),
              "language": "csharp" if managed else "kotlin", "runtime_engine_sha256": digest(runtime_engine),
              "authored": authored, "exports": outputs, "lifecycle_rounds": 2, "headless": True}
    report["assembly_sha256" if managed else "binding_sha256"] = digest(artifact)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", type=Path, default=ROOT / "tools/Godot.app/Contents/MacOS/Godot")
    parser.add_argument("--binding-project", type=Path, default=ROOT / "test-project")
    parser.add_argument("--logs", type=Path, default=ROOT / "logs/development/export-customization")
    args = parser.parse_args()
    logs = args.logs.resolve()
    logs.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="godot-export-customization-") as directory:
        report = verify(args.engine.resolve(), args.binding_project.resolve(), logs, Path(directory))
    (logs / "evidence.json").write_text(json.dumps(report, indent=2) + "\n")
    print("EXPORT_CUSTOMIZATION_RESULT source=true cache=true hash=true disabled=true lifecycle=true")


if __name__ == "__main__":
    main()
