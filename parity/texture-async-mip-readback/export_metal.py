"""Headless Metal qualification with actual exported bindings and a packaged probe."""
import argparse
import json
import os
from pathlib import Path
import shutil
import runpy
import subprocess
import sys
import tempfile

from headless_metal import verify
from macos_launchservices import VARIANTS, configure_presets, dev, make_template, run, verify_product
from macos_passive import ROOT, sha256

sys.path.insert(0, str(ROOT / "parity/compute-readback"))
from verify_dual import expected
from csharp_reference import DOTNET

compute = runpy.run_path(str(ROOT / "parity/compute-readback/run.py"))

DRIVER = '''extends Node

func _ready() -> void:
	call_deferred("_check_gpu")

func _check_gpu() -> void:
	var rd := RenderingServer.get_rendering_device()
	print("OFFSCREEN display=", DisplayServer.get_name(), " rd=", rd != null)
	print("PACKAGED mode=", "debug" if OS.has_feature("debug") else "release")
	if rd == null:
		get_tree().quit(0)
		return
	var root := get_tree().root
	var target := "res://scripts/kotlin_compute_readback.kt"
	var mips := preload("res://scene/mips.gd").new().run(root, "res://scripts/kotlin_texture_mip_readback.kt")
	var compute := preload("res://scene/compute.gd").new().run(root, target)
	var draw := preload("res://scene/dual_draw.gd").new().run(root, load(target))
	print("PACKAGED mips=", mips, " compute=", compute, " draw=", draw)
	get_tree().quit(0 if mips and compute and draw else 1)
'''


def compute_rows(text, kotlin):
    lines = text.splitlines()
    common = [s for s in lines if s.startswith(("COMPUTE_", "LOCAL_BACKEND ", "DRAW_", "DUAL_DRAW "))]
    if [s for s in common if s.startswith(("DRAW_", "DUAL_DRAW "))] != list(expected()):
        raise ValueError("draw pixels or queue lifetime mismatch")
    if [s for s in common if s.startswith("COMPUTE_") and not s.startswith("COMPUTE_DEVICE ")] != compute["MARKERS"]:
        raise ValueError("compute or release mismatch")
    if kotlin and [s for s in lines if s.startswith("LOCAL_DEVICE_")] != compute["KOTLIN_OWNERSHIP"]:
        raise ValueError("device ownership mismatch")
    if len([s for s in common if s.startswith("LOCAL_BACKEND metal-driver-")]) != 2:
        raise ValueError("missing Metal device checks")
    return common


def reference(scratch, args, logs, env):
    projects, resources = compute["stage_projects"](scratch, args.official_mono_app.resolve())
    mono = scratch / "Mono.app/Contents/MacOS/Godot"
    mono.parent.mkdir(parents=True)
    (mono.parents[1] / "Resources").mkdir()
    (mono.parents[1] / "Resources/GodotSharp").symlink_to(resources)
    shutil.copy2(args.mono, mono)
    managed = projects["csharp"]
    env = dict(env, DOTNET_ROOT=str(DOTNET.parent), DOTNET_CLI_HOME=env["HOME"],
               DOTNET_CLI_TELEMETRY_OPTOUT="1", NUGET_PACKAGES=str(scratch / "packages"),
               GODOT_KOTLIN_HEADLESS_METAL="1")
    with (logs / "managed.log").open("w") as output:
        subprocess.run([DOTNET, "build"], cwd=managed, check=True, env=env, stdout=output,
                       stderr=subprocess.STDOUT, timeout=120)
    traces = {}
    for mode in ("safe", "separate"):
        code, text = run([mono, "--headless", "--path", managed, "--render-thread", mode,
                          "--script", "res://probe.gd", "--", "--dual-draw"], logs / ("cs-" + mode + ".log"), env=env)
        if code or "ERROR:" in text or "leaked" in text or "HEADLESS_LOCAL_METAL device=" not in text:
            raise ValueError("managed reference failed " + mode)
        traces[mode] = compute_rows(text, False)
    return traces


def check(text, variant, mode):
    enabled = mode != "disabled"
    rows = verify(text, enabled, mode == "separate")
    lines = text.splitlines()
    if lines.count("PACKAGED mode=" + variant) != 1 or "[exit 0]" not in lines:
        raise ValueError("template mode or exit mismatch")
    if enabled:
        if lines.count("PACKAGED mips=true compute=true draw=true") != 1:
            raise ValueError("missing packed result")
        compute_rows(text, True)
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("debug", "release", "logs", "mono", "official-mono-app"):
        parser.add_argument("--" + key, required=True, type=Path)
    args = parser.parse_args()
    logs = args.logs.resolve()
    logs.mkdir(parents=True)
    engines = {k: getattr(args, k).resolve() for k in VARIANTS}
    with tempfile.TemporaryDirectory() as tmp:
        scratch = Path(tmp)
        template = scratch / "metal.zip"
        report = {"template": make_template(template, engines)}
        project = scratch / "project"
        subprocess.run(["cp", "-cR", dev.PROJECT, project], check=True)
        configure_presets(project, template, "io.godotkotlin.offscreen")
        scene = project / "scene"
        for folder, script in (("texture-async-mip-readback", "mips"), ("compute-readback", "compute"),
                               ("compute-readback", "dual_draw")):
            shutil.copy2(ROOT / "parity" / folder / (script + ".gd"), scene)
        (scene / "simulator_acceptance.gd").write_text(DRIVER)
        cfg = project / "project.godot"
        cfg.write_text(cfg.read_text().replace("[application]", "[application]\nrun/flush_stdout_on_print=true"))
        count = len(list((project / "scripts").glob("*.kt")))
        home = scratch / "home"
        home.mkdir()
        env = dict(os.environ, HOME=str(home), CFFIXED_USER_HOME=str(home), GODOT_KOTLIN_HEADLESS_METAL="0")
        traces = reference(scratch, args, logs, env)
        report["mono_sha256"] = sha256(args.mono)
        for variant, preset in VARIANTS.items():
            app = scratch / variant / "KotlinPreview.app"
            app.parent.mkdir()
            code, output = run([dev.ENGINE, "--headless", "--verbose", "--path", project, "--export-" + variant,
                                preset, app], logs / (variant + "-export.log"), env=env, timeout=240)
            if code or dev.export_log_errors(output):
                raise ValueError("export failed " + variant)
            entry = report[variant] = verify_product(variant, app, engines[variant], logs, output, count)
            entry["template_sha256"] = sha256(engines[variant])
            (logs / "products.json").write_text(json.dumps(report, indent=2) + "\n")
            if not entry["passed"]:
                raise ValueError(entry)
            for mode in ("disabled", "safe", "separate"):
                key = variant + "-" + mode
                cmd = [dev.product_executable(app), "--headless", "--quit-after", "600"]
                if mode != "disabled":
                    cmd += ["--render-thread", mode]
                code, text = run(cmd, logs / (key + ".log"),
                                 env=dict(env, GODOT_KOTLIN_HEADLESS_METAL=str(int(mode != "disabled"))))
                if code:
                    raise ValueError(key)
                print(key, len(check(text, variant, mode)))
                if mode != "disabled" and compute_rows(text, True) != traces[mode]:
                    raise ValueError("C# mismatch " + key)
        if report["debug"]["pck_sha256"] != report["release"]["pck_sha256"]:
            raise ValueError("packed inputs differ")
        if report["debug"]["library_uuid"] == report["release"]["library_uuid"]:
            raise ValueError("identical binding UUIDs")


if __name__ == "__main__":
    main()
