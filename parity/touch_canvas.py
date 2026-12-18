"""Render mouse, touch or graph fixtures with the optional offscreen Metal compositor."""
import argparse
import json
import os
from pathlib import Path
import runpy
import shutil
import tempfile

from PIL import Image
from passive_tooltip_matrix import DOTNET, LOCK, ROOT, run, sha256, stage
from mouse_canvas import prepare_mouse, mouse_trace
from touch_pixels import check, PAIR, RESIZE
from verify_interaction_matrix import expected


def check_drag(image, step):
    # Fixed 100 px nodes at x=24 and x=340, with a horizontal wire at y=109.
    pixels = image.convert("RGB").load()
    snapped = step == "snapped"
    wire = (102, 102, 255) if snapped else (0, 0, 255)
    port = (0, 0, 205)
    if (image.size != (468, 250) or pixels[24, 109] != port
            or any(pixels[x, 109] != wire for x in range(124, 340))
            or any(pixels[x, 109] != (port if snapped else pixels[200, 20]) for x in (340, 440))):
        raise RuntimeError("unexpected ports or wire: " + step)


def prepare(scratch, sdk, folder, guard=False):
    probe = ROOT / "parity" / folder / ("stock.gd" if guard else "probe.gd")
    fixtures = {
        "graph-drag-targets": ("kotlin_graph_drag_targets.kt", "GraphDragTargetsReference.cs", "GraphCanvas"),
        "graph-connection-hover": ("kotlin_graph_connection_snapshots.kt", "GraphConnectionSnapshotsReference.cs", "GraphHover"),
    }
    touch = ("kotlin_touch_surface.kt", "TouchSurfaceReference.cs", "TouchCanvas")
    projects = stage(scratch, sdk, probe, *fixtures.get(folder, touch))
    for project in projects.values():
        if folder == "graph-drag-targets":
            if guard:
                shutil.copy2(ROOT / "examples/graph/drag_guard.gd", project)
            drag = probe.with_name("drag.gd").read_text()
            drag = drag.replace("await RenderingServer.frame_post_draw", "RenderingServer.force_draw(false)")
            drag = drag.replace("Input.parse_input_event(event)", "root.push_input(event)")
            (project / "drag.gd").write_text(drag)
        elif folder not in fixtures:
            shutil.copy2(ROOT / "examples/touch/stretch_touch.gd", project)
        driver = project / "probe.gd"
        text = driver.read_text().replace("func _run() -> void:", """func _run() -> void:
	if DisplayServer.get_name() != "headless" or RenderingServer.get_rendering_device() == null:
		quit(1)
		return
	root.size = Vector2i(480, 260)
	RenderingServer.call_on_render_thread(func():
		print("CANVAS_RENDER_MAIN=", OS.get_thread_caller_id() == OS.get_main_thread_id()))""")
        if folder == "graph-connection-hover":
            # The headless display reports (0, 0). An independent SubViewport
            # retains the actual pointer from push_input through layout changes.
            text = text.replace("extends SceneTree", "extends SceneTree\nvar surface := SubViewport.new()")
            text = text.replace("root.get_final_transform() * at", "at")
            text = text.replace("Input.parse_input_event(event)", "surface.push_input(event, true)")
            text = text.replace("root.get_texture()", "surface.get_texture()")
            text = text.replace("root.get_mouse_position()", "surface.get_mouse_position()")
            text = text.replace("root.add_child(graph)", """surface.size = root.size
	surface.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	root.add_child(surface)
	surface.notify_mouse_entered()
	surface.add_child(graph)""")
            text = text.replace("var stationary := ", "var stationary := pointer.is_equal_approx(at) and ")
            text = text.replace("graph.free()", "graph.free()\n\tsurface.free()")
        text = text.replace('var headless := DisplayServer.get_name() == "headless"', 'var headless := false')
        text = text.replace('gpu = DisplayServer.get_name() != "headless"', 'gpu = true')
        driver.write_text(text.replace("await RenderingServer.frame_post_draw", "RenderingServer.force_draw(false)"))
    return projects


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("bin", "sdk", "logs"):
        parser.add_argument("--" + key, required=True, type=Path)
    parser.add_argument("--stock-control", action="store_true",
                        help="Require the original non-divisible stretch miss without the helper")
    parser.add_argument("--stock-resize", action="store_true", help="Render the original 320x160 resize control")
    parser.add_argument("--graph", action="store_true")
    parser.add_argument("--mouse", action="store_true")
    parser.add_argument("--guard", action="store_true")
    args = parser.parse_args()
    if sum((args.stock_resize, args.stock_control, args.graph, args.mouse, args.guard)) > 1:
        parser.error("select one control at a time")
    logs = args.logs.resolve()
    logs.mkdir(parents=True)
    sdk = args.sdk.resolve() / "Contents/Resources/GodotSharp"
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        mono = base / "Local.app/Contents/MacOS/Godot"
        mono.parent.mkdir(parents=True)
        (mono.parents[1] / "Resources").mkdir()
        (mono.parents[1] / "Resources/GodotSharp").symlink_to(sdk)
        editor = args.bin.resolve() / "godot.macos.editor.arm64"
        shutil.copy2(str(editor) + ".mono", mono)
        home = base / "home"
        home.mkdir()
        env = dict(os.environ, HOME=str(home), CFFIXED_USER_HOME=str(home), DOTNET_ROOT=str(DOTNET.parent),
                   DOTNET_CLI_HOME=str(home), DOTNET_CLI_TELEMETRY_OPTOUT="1", DOTNET_NOLOGO="1",
                   NUGET_PACKAGES=str(base / "packages"), GODOT_KOTLIN_HEADLESS_METAL="1",
                   GODOT_KOTLIN_OFFSCREEN_CANVAS="1", DOTNET_GENERATE_ASPNET_CERTIFICATE="false")
        runs = {}
        if args.guard:
            actions = ("valid", "removed", "disabled", "replaced", "recovered", "reverse",
                       "reverse_removed", "remount_disabled", "detach", "final")
            valid = ("valid", "recovered", "reverse", "final")
            guard_frames = [a + suffix for a in actions for suffix in ("-snap", "-held", "-end")
                            if (a, suffix) != ("remount_disabled", "-held")]
            cases = [("graph-drag-targets", "GRAPH_STOCK", guard_frames)]
        elif args.mouse:
            cases = [("mouse", "MOUSE_", ("drop",))]
        elif args.graph:
            graph = runpy.run_path(str(ROOT / "parity/graph-drag-targets/run.py"))
            hover = runpy.run_path(str(ROOT / "parity/graph-connection-hover/run.py"))
            cases = [("graph-connection-hover", "GRAPH_HOVER", ("initial", "scrolled", "zoom", "moved", "removed")),
                     ("graph-drag-targets", graph["MARKER"], sorted(Path(f).stem for f in graph["FRAMES"]))]
        else:
            cases = (("subviewport-touch", "TOUCH_PAIR", PAIR), ("touch-resize", "RESIZE_UI", RESIZE))
        for folder, marker, steps in cases:
            if (args.stock_control and marker != "TOUCH_PAIR") or (args.stock_resize and marker != "RESIZE_UI"):
                continue
            projects = prepare_mouse(base / folder, sdk) if args.mouse else prepare(base / folder, sdk, folder, args.guard)
            if run([DOTNET, "build"], logs / (folder + "-build.log"), cwd=projects["csharp"], env=env)[0]:
                raise RuntimeError("managed build failed")
            reference = None
            if args.guard:
                mode = "--guard"
                trace = []
                for action in actions:
                    origin = "Target:0:false" if action.startswith("reverse") else "Source:0:true"
                    connect = ",connect:Source:0→Target:0" if action in valid else ""
                    trace.append(f"GRAPH_STOCK {action} start:{origin}{connect},end")
                trace.append("GRAPH_STOCK passed=true")
            elif args.mouse:
                trace, mode = None, "--mouse"
            elif args.graph:
                trace = (hover if marker == "GRAPH_HOVER" else graph)["AFTER"] + [marker + "_RESULT passed=true released=true"]
                mode = "--graph"
            else:
                mode = "--expect-stale" if args.stock_control else ("--stock" if args.stock_resize else "--mapped")
                trace = ([f"TOUCH_PAIR {s} drawn=true edge=true start=true drag=true finish=true" for s in steps]
                         + ["TOUCH_PAIR_RESULT passed=true released=true"] if marker == "TOUCH_PAIR"
                         else expected("touch", marker, steps, False))
                if args.stock_control:
                    for i in (1, 2, 3):
                        trace[i] = trace[i].replace("edge=true", "edge=false")
            for language, engine in (("kotlin", editor), ("csharp", mono)):
                for method in ("mobile", "forward_plus"):
                    for thread in ("safe", "separate"):
                        key = "-".join((folder, language, method, thread))
                        out = logs / key
                        out.mkdir()
                        code, output, _ = run([engine, "--headless", "--rendering-method", method, "--render-thread",
                                               thread, "--path", projects[language], "--quit-after", "600",
                                               "--script", "res://probe.gd", "--", mode], out / "engine.log",
                                              env={**env, marker.rstrip("_") + "_LOGS": str(out)}, timeout=90)
                        if args.mouse:
                            observed = mouse_trace(out, output)
                            if trace is None:
                                trace = observed
                        if (code or "ERROR:" in output or "leaked" in output or "HEADLESS_LOCAL_METAL device=" not in output
                                or output.splitlines().count("CANVAS_RENDER_MAIN=" + str(thread == "safe").lower()) != 1
                                or "OFFSCREEN_CANVAS method= " + method not in output or LOCK["engine_commit"][:9] not in output
                                or [line for line in output.splitlines() if line.startswith(marker)] != trace):
                            raise RuntimeError(key)
                        frames = {}
                        for step in steps:
                            path = out / (step + ".png")
                            with Image.open(path) as image:
                                if marker == "GRAPH_DRAG_TARGET":
                                    check_drag(image, step)
                                elif args.guard:
                                    if step.endswith("-snap") or (step.endswith("-held") and step[:-5] in valid):
                                        check_drag(image, "snapped")
                                    else:
                                        pixels = image.convert("RGB").load()
                                        if image.size != (468, 250) or any(pixels[x, y] != pixels[200, 20]
                                                for x in range(136, 328) for y in range(104, 115)):
                                            raise RuntimeError("residual wire: " + step)
                                elif not args.graph and not args.mouse:
                                    check(image, marker, step, not (args.stock_control or args.stock_resize), False)
                            frames[step] = sha256(path)
                        if marker == "GRAPH_DRAG_TARGET" and len(set(frames.values())) != 2:
                            raise RuntimeError("target removal did not change image")
                        if reference is not None and frames != reference:
                            raise RuntimeError("frame mismatch " + key)
                        reference = frames
                        runs[key] = dict(exit=code, frames=frames, trace=trace)
                        print(key, "passed")
        (logs / "report.json").write_text(json.dumps(dict(editor=sha256(editor), mono=sha256(mono), stock_control=args.stock_control, stock_resize=args.stock_resize, runs=runs), indent=2))


if __name__ == "__main__":
    main()
