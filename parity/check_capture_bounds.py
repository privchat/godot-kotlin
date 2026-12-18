"""Exercise capture helpers from the actual window scripts, without opening a display."""
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile
import shutil
import subprocess
import tempfile

here = Path(__file__).resolve().parent
engine = here.parent / "tools/Godot.app/Contents/MacOS/Godot"
with tempfile.TemporaryDirectory() as tmp:
    project = Path(tmp)
    (project / "project.godot").write_text("config_version=5\n")
    shutil.copy2(here / "check_capture_bounds.gd", project)
    shutil.copy2(here / "macos-passive/export_input.gd", project)
    for name in ("viewport-render-target", "compositor-callback", "surface-material-slots", "xr-vrs-metal",
                 "subviewport-stretch", "subviewport-touch", "graph-connection-hover", "touch-resize",
                 "texture-volume", "editor-kotlin-preview", "editor-preview-pair"):
        (project / name).mkdir()
        shutil.copy2(here / name / "probe.gd", project / name)
    for script in ("texture-volume/probe.gd", "editor-kotlin-preview/probe.gd", "editor-preview-pair/probe.gd", "check_capture_bounds.gd"):
        cmd = [engine, "--headless", "--path", project, "--quit-after", "30", "--log-file", project / "test.log"]
        if script.endswith("/probe.gd"):
            cmd.append("--check-only")
        result = subprocess.run([*cmd, "--script", "res://" + script], text=True, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, timeout=40)
        print(script, result.returncode, result.stdout, flush=True)
        if result.returncode or "ERROR:" in result.stdout or "leaked" in result.stdout or (
                script == "check_capture_bounds.gd" and "CAPTURE_BOUNDS checks=93 failures=0" not in result.stdout):
            raise SystemExit(1)


    lock = json.loads((here.parent / "tools.lock.json").read_text())
    asset, = [v for v in lock["required"].values() if v["name"].endswith(".tpz")]
    archive = here.parent / "tools" / asset["name"]
    with archive.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != asset["sha256"]:
            raise ValueError("unexpected templates")
    print(asset["name"], asset["sha256"])
    with ZipFile(archive) as package:
        templates = package.extract("templates/macos.zip", project)
    driver = project / "check_capture_bounds.gd"
    driver.write_text(driver.read_text().replace("extends SceneTree", "extends Node")
                      .replace("func _initialize()", "func _ready()").replace("quit(", "get_tree().quit("))
    (project / "main.tscn").write_text('[gd_scene load_steps=2 format=3]\n'
        '[ext_resource type="Script" path="res://check_capture_bounds.gd" id="1"]\n'
        '[node name="Check" type="Node"]\nscript = ExtResource("1")\n')
    (project / "project.godot").write_text('config_version=5\n[application]\nrun/main_scene="res://main.tscn"\n')
    (project / "export_presets.cfg").write_text('[preset.0]\nname="Check"\nplatform="macOS"\n'
        'export_filter="all_resources"\ninclude_filter=""\nexclude_filter=""\nscript_export_mode=0\n[preset.0.options]\nbinary_format/architecture="arm64"\n')
    pack = subprocess.run([engine, "--headless", "--path", project, "--export-pack", "Check", project / "check.pck"],
                   check=True, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=60)
    if "ERROR:" in pack.stdout or "leaked" in pack.stdout:
        raise ValueError(pack.stdout)
    print("PCK", hashlib.sha256((project / "check.pck").read_bytes()).hexdigest())
    with ZipFile(templates) as bundle:
        for mode in ("debug", "release"):
            binary = project / mode
            binary.write_bytes(bundle.read(f"macos_template.app/Contents/MacOS/godot_macos_{mode}.arm64"))
            binary.chmod(0o700)
            subprocess.run(["codesign", "-f", "-s", "-", binary], check=True)
            shutil.copyfile(project / "check.pck", binary.with_suffix(".pck"))
            result = subprocess.run([binary, "--headless", "--quit-after", "30"], cwd=project,
                                    text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=40)
            print(mode, result.returncode, result.stdout, flush=True)
            if result.returncode or "ERROR:" in result.stdout or "leaked" in result.stdout or (
                    result.stdout.splitlines().count("CAPTURE_BOUNDS checks=93 failures=0") != 1):
                raise SystemExit(1)
