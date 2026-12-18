"""Negative headless control for the LaunchServices compute workload."""
from pathlib import Path
import argparse
import json
import os
import re
import shutil
import subprocess
import tempfile

from export_metal import VARIANTS, configure_presets, dev, loaded_images, make_template, run, verify_product
from macos_launchservices import stage_input_probe, stage_unbuffered_output
from mip_contract import check_all_cube_faces, check_readback_threads, check_threads, full_mip_rows, verify_transfers
from verify_export_compute import EXPECTED_INSTANCES


def verify_control(text, mode, entry, *, capture=False):
    loaded_images(text, entry)
    check_threads(text, mode, 2)
    verify_transfers(text, True)
    rows = full_mip_rows(text, False, True, integers=True, normalized=True)
    if len(rows) != 106 or not text.rstrip().endswith("[exit 1]"):
        raise ValueError("Expected display rejection after all transfers")
    if capture:
        # The dummy renderer rejects the root texture. Only its one known
        # diagnostic is expected. The fixture must still finish every input.
        errors = [line for line in text.splitlines() if "ERROR:" in line]
        if (errors != ['ERROR: Parameter "t" is null.']
                or text.count("at: texture_2d_get (./servers/rendering/dummy/storage/texture_storage.h:") != 1
                or text.count("INPUT_CAPTURE null=true") != 1):
            raise ValueError(("unexpected dummy capture", errors))
        text = text.replace(errors[0], "")
    if re.search("ERROR:|leaked|PROBE_CLEANUP_FAIL|Never signaled fence", text, re.I):
        raise ValueError("Runtime error or lifecycle failure")
    required = [
        "MOUSE_WINDOW display=headless ", "MOUSE_CLICK script=ControlVirtuals ", " clicks=1 last=",
        "MOUSE_FAIL the product is not in a real macOS window: headless",
        "MOUSE_FAIL the product could not capture its own frame",
        "MOUSE_FAIL Packaged keyboard or touch callback mismatch",
        "MOUSE_FAIL Packaged menu routing mismatch",
        "MOUSE_FAIL GPU texture readback mismatch",
        "MOUSE_FAIL GraphEdit connection lifecycle mismatch",
        "GRAPH_DRAG_TARGET valid=true reverse=true departed=true",
        "GRAPH_DRAG_TARGET_CHANGES disabled=true scrolled=true release_position=true replaced=true",
        "GRAPH_DRAG_TARGET_CALLBACK target_type=true source_type=true changed_rule=true reverse_rename=true recovered=true",
        *[f"DUAL_DRAW first={i} distinct=true retired=true peer_pending=true pixels=true adopted=true closed=true shared=true"
          for i in (0, 1)],
        "dropped=payload@20,30->50,40", "MOUSE_RESULT failures=6",
        "PROBE_CLEANUP scene=mouse_probe failures=6",
        "EXPORT_INPUT keyboard=true drawn=false down=true drag=true finish=true",
        "EXPORT_MENU baseline=true reordered=true suppressed=true opened=true drawn=false selected=true released=true",
        "RD_PARTIAL_SKIPPED dummy_storage", "GRAPH_DRAG_TARGET_RESULT passed=false released=true",
        "COMPUTE_LIFETIME released=true owner_closed=true repeat_refused=true shared_live=true",
    ]
    for marker in required:
        if text.count(marker) != 1:
            raise ValueError(marker)
    if text.count("MOUSE_FAIL ") != 6 or text.count("DUAL_DRAW first=") != 2:
        raise ValueError("Unexpected window verdicts")
    counters, = [line for line in text.splitlines() if "script counters:" in line]
    ledger = dict(re.findall(r"\b(\w+)=(\d+)", counters))
    if (ledger["instance_create"] != str(EXPECTED_INSTANCES) or ledger["instance_free"] != str(EXPECTED_INSTANCES)
            or any(int(ledger[key]) for key in ("instances_alive", "owned_live", "pending_release",
                                               "script_refs_held", "instance_create_fail"))):
        raise ValueError(ledger)



def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bin", type=Path)
    parser.add_argument("logs", type=Path)
    parser.add_argument("--capture", action="store_true", help="Force the original input capture on dummy storage")
    args = parser.parse_args()
    logs = args.logs.resolve()
    logs.mkdir(parents=True)
    engines = {v: args.bin.resolve() / f"godot.macos.template_{v}.arm64" for v in VARIANTS}
    with tempfile.TemporaryDirectory() as tmp:
        scratch = Path(tmp).resolve()
        template = scratch / "metal.zip"
        report = {"template": make_template(template, engines)}
        project = scratch / "project"
        subprocess.run(["cp", "-cR", dev.PROJECT, project], check=True)
        configure_presets(project, template, "io.godotkotlin.control")
        stage_unbuffered_output(project)
        stage_input_probe(project, menu=True, gpu=True, graph=True, compute=True)
        # Dummy storage cannot present frames. Keep the real display and pixel
        # assertions red, while exercising input, teardown and the local RD.
        for name in ("mouse_probe", "export_input", "export_menu", "drag"):
            path = project / "scene" / (name + ".gd")
            source = path.read_text()
            if source.count("await RenderingServer.frame_post_draw") != 1:
                raise ValueError(name)
            if args.capture and name == "export_input":
                hook = "var image := root.get_texture().get_image()"
                if source.count(hook) != 1:
                    raise ValueError("input capture missing")
                source = source.replace("await RenderingServer.frame_post_draw",
                                        "RenderingServer.force_draw.call_deferred(false)\n\t\tawait RenderingServer.frame_post_draw")
                path.write_text(source.replace(hook, hook + '\n\tprint("INPUT_CAPTURE null=", image == null)'))
                continue
            wait = "get_tree()" if name == "mouse_probe" else "root.get_tree()"
            source = source.replace("await RenderingServer.frame_post_draw", f"await {wait}.process_frame")
            texture = "get_viewport()" if name == "mouse_probe" else "root"
            capture = texture + ".get_texture().get_image()"
            if source.count(":= " + capture) != 1:
                raise ValueError(name)
            path.write_text(source.replace(':= ' + capture, ': Image = null'))
        path = project / "scene/readback.gd"
        source = path.read_text()
        anchor = "root.add_child(fixture)"
        if source.count(anchor) != 1:
            raise ValueError("missing RD fixture")
        path.write_text(source.replace(anchor, anchor + """
	if DisplayServer.get_name() == "headless":
		fixture.free()
		print("RD_PARTIAL_SKIPPED dummy_storage")
		return false"""))
        count = len(list((project / "scripts").glob("*.kt")))
        home = scratch / "home"
        home.mkdir()
        env = dict(os.environ, HOME=str(home), CFFIXED_USER_HOME=str(home), GODOT_KOTLIN_HEADLESS_METAL="0",
                   GODOT_KOTLIN_HEADLESS_VULKAN="0", GODOT_KOTLIN_QUEUE_SNAPSHOTS="0")
        for variant, preset in VARIANTS.items():
            app = scratch / variant / "KotlinPreview.app"
            app.parent.mkdir()
            code, output = run([dev.ENGINE, "--headless", "--verbose", "--path", project, "--export-" + variant,
                                preset, app], logs / (variant + "-export.log"), env=env, timeout=240)
            if code or dev.export_log_errors(output):
                raise ValueError("export failed " + variant)
            entry = report[variant] = verify_product(variant, app, engines[variant], logs, output, count)
            (logs / "products.json").write_text(json.dumps(report, indent=2) + "\n")
            if not entry["passed"]:
                raise ValueError(entry)
            for mode in ("safe", "separate"):
                name = variant + "-" + mode
                folder = scratch / name
                folder.mkdir()
                path = logs / (name + ".log")
                code, text = run([dev.product_executable(app), "--headless", "--render-thread", mode,
                                  "--rendering-method", "mobile", "--resolution", "960x540", "--quit-after", "1800",
                                  "--", "--probe=mouse_probe"], path, timeout=150,
                                 env=dict(env, HOME=str(folder), CFFIXED_USER_HOME=str(folder), DYLD_PRINT_LIBRARIES="1",
                                          GODOT_KOTLIN_PASSIVE_WINDOW="1", GODOT_KOTLIN_PASSIVE_POINTER="1",
                                          GODOT_KOTLIN_HEADLESS_METAL="1"))
                text = "".join(line for line in text.splitlines(True) if not line.startswith("dyld[")
                               or line.endswith(("/godot-kotlin-phase1\n", "/libgodot_kotlin_binding.dylib\n")))
                path.write_text(text)
                if code != 1:
                    raise ValueError((name, code))
                check_all_cube_faces(text)
                check_readback_threads(text, mode, 2)
                verify_control(text, mode, entry, capture=args.capture)
                print(name, "display rejected, input and cleanup passed", flush=True)


if __name__ == "__main__":
    main()
