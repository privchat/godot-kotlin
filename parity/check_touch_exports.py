"""Run video, touch or mouse paths in arm64 application exports."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import tempfile
from zipfile import ZipFile

from macos_launchservices import (ROOT, VARIANTS, configure_presets, dev, run, sha256,
                                  make_template, shutdown_stats, stage_touch_mapping, stage_tree_probe, stage_unbuffered_output, verify_product)

SCENES = {"subviewport-touch": "touch_pair_probe", "touch-resize": "touch_resize_probe"}


def stage_canvas(driver):
    text = driver.read_text().replace("func _run() -> void:", """func _run() -> void:
	if DisplayServer.get_name() != "headless" or RenderingServer.get_rendering_device() == null:
		get_tree().quit(1)
		return
	get_tree().root.size = Vector2i(960, 540)
	RenderingServer.call_on_render_thread(func():
		print("CANVAS_RENDER_MAIN=", OS.get_thread_caller_id() == OS.get_main_thread_id()))""")
    text = text.replace('var headless := DisplayServer.get_name() == "headless"', 'var headless := false')
    text = text.replace('gpu = DisplayServer.get_name() != "headless"', 'gpu = true')
    driver.write_text(text.replace("await RenderingServer.frame_post_draw", "RenderingServer.force_draw(false)"))


def check_canvas(output, out, folder, mode, method, thread):
    from PIL import Image
    from touch_pixels import PAIR, RESIZE, check

    if ("HEADLESS_LOCAL_METAL device=" not in output or "OFFSCREEN_CANVAS method= " + method not in output
            or [s for s in output.splitlines() if s.startswith("CANVAS_RENDER_MAIN=")] !=
               ["CANVAS_RENDER_MAIN=" + str(thread == "safe").lower()]):
        raise RuntimeError(out.name + " renderer or thread mismatch")
    if folder == "mouse":
        return {"drop": sha256(out / "drop.png")}
    pair = folder == "subviewport-touch"
    frames = {}
    for step in (PAIR if pair else RESIZE):
        path = out / (step + ".png")
        with Image.open(path) as image:
            check(image, "TOUCH_PAIR" if pair else "RESIZE_UI", step, mode == "mapped", False, packaged=True)
        frames[step] = sha256(path)
    return frames


def exercise(app, logs, variant, scene, mode, folder, scratch, method=None, thread=None, official=None):
    key = f"{variant}-{folder}-{mode}"
    env = dict(os.environ, GODOT_KOTLIN_PROBE="")
    flags = []
    if method:
        key += f"-{method}-{thread}"
        out = logs / key
        out.mkdir()
        env.update(GODOT_KOTLIN_HEADLESS_METAL="1", GODOT_KOTLIN_OFFSCREEN_CANVAS="1",
                   MOUSE_LOGS=str(out), TOUCH_PAIR_LOGS=str(out), RESIZE_UI_LOGS=str(out))
        flags = ["--rendering-method", method, "--render-thread", thread]
    home = scratch / key
    home.mkdir()
    args = ["--mapped"] if mode == "mapped" else (["--expect-stale"] if folder == "subviewport-touch" else [])
    if folder == "video":
        if not method:
            out = logs / key
            out.mkdir()
        env["GODOT_KOTLIN_SHOT_DIR"] = str(out)
        flags.extend(["--fixed-fps", "60"])
        args = ["--require-rendering-device", "--video-timeline", "--video-file"] if method else ["--video-file"]
    code, output = run([dev.product_executable(app), "--headless", *flags, "--disable-crash-handler", "--quit-after",
                        "600", "--", "--probe=" + scene, *args], logs / (key + ".log"), cwd=home,
                       env=dict(env, HOME=str(home), CFFIXED_USER_HOME=str(home)))
    verdict = dev.project_user_dir(home) / "probe-result.json"
    if code or not verdict.exists() or "ERROR:" in output or "leaked" in output:
        raise RuntimeError(key)
    cleanup = json.loads(verdict.read_text())
    expected = dict(scene=scene, failures=0, platform="macOS", arm64=True, callables_balanced=True,
                    cleanup=dict.fromkeys(dev.CLEANUP_CELLS, 0))
    if folder == "video":
        from video_canvas import check_clip, clip_events, verify_video
        if clip_events(output) != official["stock"]["events"]:
            raise RuntimeError(key + " differs from official C# Theora playback")
        if method:
            observed = verify_video(out, output, method, thread, file_clip=True, presentation=True, holds=True)
            trace, frames = observed["trace"], observed["frames"]
        else:
            frames = {}
            trace = check_clip(out, output, None)
        reference = official[method + "-" + thread if method else "stock"]
        if frames != reference["frames"]:
            raise RuntimeError(key + " C# frames differ")
    elif folder == "mouse" and not method:
        from mouse_canvas import mouse_trace
        trace = mouse_trace(None, output)
        frames = {}
        reference = dict(passed=official["csharp"]["exit"] == 0, trace=official["csharp"]["trace"])
    elif folder == "mouse":
        from mouse_canvas import mouse_trace
        trace = mouse_trace(out, output)
        frames = check_canvas(output, out, folder, mode, method, thread)
        with ZipFile(ROOT / "logs/development/stable-4.8-mouse-canvas/runs.zip") as z:
            name = f"mouse-csharp-{method}-{thread}"
            reference = json.loads(z.read("mouse-off3/report.json"))["runs"][name]
            reference["passed"] = reference["exit"] == 0 and frames == reference["frames"]
            if z.read(f"mouse-off3/{name}/drop.png") != (out / "drop.png").read_bytes():
                raise RuntimeError(key + " C# frame mismatch")
    else:
        with ZipFile(ROOT / "logs/development/stable-4.8-touch-mapped/runs.zip") as z:
            reference = json.loads(z.read(f"{folder}-{mode}-2/official.json"))["official_headless"]["csharp"]
        frames = {}
        if method:
            frames = check_canvas(output, out, folder, mode, method, thread)
            reference["trace"] = [s.replace("drawn=false", "drawn=true") for s in reference["trace"]]
        trace = [line for line in output.splitlines() if line.startswith(("TOUCH_PAIR", "RESIZE_UI"))]
    if (not reference["passed"] or trace != reference["trace"] or cleanup != expected
            or f"PROBE_REQUEST channel=argv scene={scene}" not in output):
        raise RuntimeError(key + " trace or cleanup mismatch")
    print(key, "passed", flush=True)
    return dict(exit=code, frames=frames, cleanup=cleanup, trace=trace, log_sha256=sha256(logs / (key + ".log")))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--logs", type=Path, required=True)
    parser.add_argument("--canvas-bin", type=Path, help="Local arm64 offscreen Metal template directory")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--mouse", action="store_true")
    modes.add_argument("--video", action="store_true")
    parser.add_argument("--official-mono-app", type=Path, help="Official signed .NET app for stock mouse or Metal video runs")
    args = parser.parse_args()
    if args.mouse and not args.canvas_bin and not args.official_mono_app:
        parser.error("--mouse requires --canvas-bin or --official-mono-app")
    scenes = {"mouse": "mouse_probe"} if args.mouse else SCENES
    if args.video:
        if not args.official_mono_app:
            parser.error("--video requires --official-mono-app")
        scenes = {"video": "video_stream_virtuals_probe"}
    logs = args.logs.resolve()
    logs.mkdir(parents=True)
    template = dev.TEMPLATE_DIR / "macos.zip"
    archive, stock = dev.verify_macos_export_template(template)
    helper = ROOT / "examples/touch/stretch_touch.gd"
    report = dict(tpz=archive, template=stock, helper=sha256(helper), products={})
    with tempfile.TemporaryDirectory() as tmp, ZipFile(template) as package:
        scratch = Path(tmp)
        if args.video:
            from video_canvas import references
            report["video_reference"] = references(scratch, logs, args.official_mono_app.resolve(), args.canvas_bin.resolve() if args.canvas_bin else None)
        if args.mouse and not args.canvas_bin:
            from mouse_canvas import official_mouse
            report["official"] = official_mouse(scratch, logs, args.official_mono_app.resolve())
        if args.canvas_bin:
            engines = {v: args.canvas_bin.resolve() / f"godot.macos.template_{v}.arm64" for v in VARIANTS}
            template = scratch / "canvas.zip"
            report["canvas"] = make_template(template, engines)
            report["local_templates"] = {v: sha256(path) for v, path in engines.items()}
        project = scratch / "project"
        subprocess.run(["cp", "-cR", dev.PROJECT, project], check=True)
        configure_presets(project, template, f"io.godotkotlin.touch.p{os.getpid()}")
        stage_unbuffered_output(project)
        if stage_touch_mapping(project) != report["helper"]:
            raise RuntimeError("mapping changed during staging")
        for folder, scene in scenes.items():
            if args.video:
                from video_canvas import CLIP
                import shutil
                report["clip"] = sha256(CLIP)
                shutil.copy2(CLIP, project)
                continue
            if args.mouse:
                from mouse_canvas import stage_driver
                stage_driver(project / "scene/mouse_probe.gd", packaged=True, gpu=bool(args.canvas_bin))
                continue
            stage_tree_probe(project, folder, scene)
            if args.canvas_bin:
                stage_canvas(project / "scene" / (scene + ".gd"))
        home = scratch / "export-home"
        home.mkdir()
        for variant, preset in VARIANTS.items():
            app = scratch / variant / "Touch.app"
            app.parent.mkdir()
            engine = engines[variant] if args.canvas_bin else package.extract(f"macos_template.app/Contents/MacOS/godot_macos_{variant}.arm64", scratch)
            code, export = run([dev.ENGINE, "--headless", "--verbose", "--disable-crash-handler", "--path", project,
                                f"--export-{variant}", preset, app], logs / f"{variant}-export.log", timeout=240,
                               env=dict(os.environ, HOME=str(home), CFFIXED_USER_HOME=str(home)))
            if code or dev.export_log_errors(export) or not shutdown_stats(export)["passed"]:
                raise RuntimeError(variant + " export")
            product = verify_product(variant, app, Path(engine), logs, export, len(list((project / "scripts").glob("*.kt"))))
            if not product["passed"]:
                raise RuntimeError(product)
            if export.count("Storing File: res://stretch_touch.gd.remap") != 1:
                raise RuntimeError("missing or duplicate mapping script")
            if args.video and export.count("Storing File: res://phases.ogv") != 1:
                raise RuntimeError("missing or duplicate packed Theora file")
            product["export_exit"] = code
            report["products"][variant] = product
        if len({p["library_uuid"] for p in report["products"].values()}) != 2:
            raise RuntimeError("identical binding UUIDs")
        project.rename(scratch / "detached-project")
        for variant, product in report["products"].items():
            app = scratch / variant / "Touch.app"
            product["runs"] = {}
            profiles = [(m, t) for m in ("mobile", "forward_plus") for t in ("safe", "separate")]
            for folder, scene in scenes.items():
                for mode in (("canvas" if args.canvas_bin else "stock",) if args.mouse or args.video else ("stock", "mapped")):
                    for method, thread in (profiles if args.canvas_bin else [(None, None)]):
                        key = "-".join(filter(None, (folder, mode, method, thread)))
                        product["runs"][key] = exercise(app, logs, variant, scene, mode, folder, scratch, method, thread, report.get("video_reference" if args.video else "official"))
        if args.canvas_bin:
            for key, row in report["products"]["debug"]["runs"].items():
                if row["frames"] != report["products"]["release"]["runs"][key]["frames"]:
                    raise RuntimeError("Debug/Release frame mismatch: " + key)
    (logs / "report.json").write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    main()
