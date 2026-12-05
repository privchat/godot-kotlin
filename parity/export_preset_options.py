"""Shared isolated editor project for authoring and exporting an actual custom platform preset."""

import re
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = "kotlin_export_preset_options.kt"
MANAGED_SCRIPT = "ExportPresetOptionsReference.cs"
WORKFLOW = ("EXPORT_PRESET_OPTIONS_WORKFLOW defaults=true visible=true warnings=true refused=true "
            "packed=true preserved=true persisted=true cleaned=true")
RELEASE = "EXPORT_PRESET_OPTIONS_RELEASE unregistered=true cleanup=true detached=true independent=true"
HOST_LIFETIME = re.compile(r"EXPORT_PRESET_OPTIONS_HOST_LIFETIME platform_released=(true|false) preset_released=(true|false)")
RESULT = "EXPORT_PRESET_OPTIONS_RESULT failures=0"
REJECTION = "EXPORT_PRESET_OPTIONS_REJECTION atomic=true recovery=true"


def prepare(workspace, source, *, managed=False):
    addon = workspace / "addons/preset_probe"
    addon.mkdir(parents=True)
    scripts = workspace / "scripts"
    scripts.mkdir()
    driver = (ROOT / "parity/export-preset-options/driver.gd").read_text()
    if managed:
        driver = driver.replace(SCRIPT, MANAGED_SCRIPT)
        shutil.copy2(source / "scripts" / MANAGED_SCRIPT, scripts / MANAGED_SCRIPT)
        shutil.copytree(source / ".godot/mono", workspace / ".godot/mono",
                        ignore=shutil.ignore_patterns("obj"))
    else:
        shutil.copy2(source / "scripts" / SCRIPT, scripts / SCRIPT)
        shutil.copytree(source / "addons/godot-kotlin", workspace / "addons/godot-kotlin",
                        ignore=shutil.ignore_patterns("*.dSYM"))

    (addon / "driver.gd").write_text(driver)
    (addon / "plugin.cfg").write_text('[plugin]\nname="Preset Options Probe"\nscript="driver.gd"\n')
    project = """config_version=5

[application]
config/name="PresetOptionsProbe"
run/main_scene="res://payload.tscn"

[editor_plugins]
enabled=PackedStringArray("res://addons/preset_probe/plugin.cfg")

[rendering]
renderer/rendering_method="gl_compatibility"
"""
    if managed:
        project += '\n[dotnet]\nproject/assembly_name="CSharpReference"\n'
    (workspace / "project.godot").write_text(project)
    (workspace / "payload.tscn").write_text('[gd_scene format=3]\n\n[node name="Payload" type="Node"]\n')
    (workspace / "export_presets.cfg").write_text("""[preset.0]
name="Preset Options Probe"
platform="Preset Options Probe"
export_filter="scenes"
export_files=PackedStringArray("res://payload.tscn")
include_filter=""
exclude_filter=""
export_path=""

[preset.0.options]
probe/enabled=false
""")


def command(engine, workspace):
    return [str(engine), "--headless", "--editor", "--disable-crash-handler", "--path", str(workspace),
            "--max-fps", "60", "--quit-after", "960"]


def trace(output):
    return [line for line in output.splitlines() if line.startswith("EXPORT_PRESET_OPTIONS_")]


def trace_passed(markers, *, managed=False):
    if len(markers) != (4 if managed else 5) or not HOST_LIFETIME.fullmatch(markers[-2]):
        return False
    shared = markers[:-2] + markers[-1:]
    return shared == ([WORKFLOW, RELEASE, RESULT] if managed else [WORKFLOW, REJECTION, RELEASE, RESULT])
