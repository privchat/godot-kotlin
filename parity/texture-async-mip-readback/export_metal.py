"""Headless Metal qualification with actual exported bindings and a packaged probe."""
import argparse
import re
import shlex
import json
import os
from itertools import product
from pathlib import Path
import shutil
import runpy
import subprocess
import sys
import tempfile

from headless_metal import verify, verify_staged  # Used by archived acceptance checks.
from mip_contract import check_all_cube_faces, check_readback_threads, check_threads, full_mip_rows
from integer import verify as verify_integer
from tail_pair import verify as verify_pairs, verify_reuse, verify_formats
from macos_launchservices import VARIANTS, configure_presets, dev, make_template, run, verify_product
from macos_passive import ROOT, sha256

sys.path.insert(0, str(ROOT / "parity/compute-readback"))
from verify_dual import expected
from csharp_reference import DOTNET, SOURCE
from run import CSHARP, KOTLIN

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
	if "--pending" in OS.get_cmdline_user_args():
		preload("res://scene/exit_pending.gd").run_pending(get_tree(), target)
		return
	preload("res://scene/tail_pair.gd").run_pairs(root)
	var mips := preload("res://scene/mips.gd").new().run(root, "res://scripts/kotlin_texture_mip_readback.kt")
	var formats := preload("res://scene/mips.gd").new().run(root, "res://scripts/kotlin_texture_mip_readback.kt", true)
	var compute := preload("res://scene/compute.gd").new().run(root, target)
	var draw := preload("res://scene/dual_draw.gd").new().run(root, load(target))
	print("PACKAGED mips=", mips, " compute=", compute, " draw=", draw)
	get_tree().quit(0 if formats and mips and compute and draw else 1)
'''


def loaded_images(text, entry):
    cmd = shlex.split(text.splitlines()[0].removeprefix("$ "))
    binary = Path(cmd[0])
    library = binary.parents[1] / "Frameworks/libgodot_kotlin_binding.dylib"
    found = []
    for line in text.splitlines():
        match = re.fullmatch(r"dyld\[(\d+)\]: <([0-9A-Fa-f-]+)> (.+)", line)
        if match and Path(match[3]).name in (binary.name, library.name):
            found.append((match[1], match[2].upper(), Path(match[3])))
    if len(found) != 2 or found[0][0] != found[1][0] or [row[1:] for row in found] != [
        (entry["engine_uuid"], binary), (entry["library_uuid"], library)
    ]:
        raise ValueError("wrong or missing loaded template/binding pair")


def snapshots(text):
    actual = [line for line in text.splitlines() if line.startswith("QUEUE_SNAPSHOT ")]
    wanted = []
    for line in expected():
        if line.startswith("DRAW_IMPORT ") or (len(wanted) % 2 and line.startswith("DRAW_BYTES ")):
            _, width, _, digest = line.split()
            wanted.append(f"QUEUE_SNAPSHOT first={len(wanted) // 2} index={len(wanted) % 2} {width} {digest}")
    if actual != wanted or len(actual) != 4:
        raise ValueError("cross-queue snapshot mismatch")
    return actual


def language_snapshots(text):
    rows = [line for line in text.splitlines() if line.startswith("LANGUAGE_SNAPSHOT ")]
    if rows != ["LANGUAGE_SNAPSHOT " + line.split(" ", 2)[2] for line in snapshots(text)]:
        raise ValueError("script callback payloads differ from independent texture reads")
    return rows


def exit_rows(text):
    rows = [line for line in text.splitlines() if line.startswith(("EXIT_DEVICE ", "EXIT_READ "))]
    drained = "EXIT_READ count=1 matched=true closed=true"
    if rows != ["EXIT_DEVICE phase=idle released=true shared=true", drained,
                "EXIT_DEVICE phase=detach released=true shared=true", drained,
                "EXIT_DEVICE phase=free released=true shared=true"]:
        raise ValueError("in-flight device exit or callback drain mismatch")
    return rows


def compute_rows(text, kotlin, backend="metal"):
    lines = text.splitlines()
    common = [s for s in lines if s.startswith(("COMPUTE_", "LOCAL_BACKEND ", "DRAW_", "DUAL_DRAW "))]
    if [s for s in common if s.startswith(("DRAW_", "DUAL_DRAW "))] != list(expected()):
        raise ValueError("draw pixels or queue lifetime mismatch")
    if [s for s in common if s.startswith("COMPUTE_") and not s.startswith("COMPUTE_DEVICE ")] != compute["MARKERS"]:
        raise ValueError("compute or release mismatch")
    if kotlin and [s for s in lines if s.startswith("LOCAL_DEVICE_")] != compute["KOTLIN_OWNERSHIP"]:
        raise ValueError("device ownership mismatch")
    marker = "LOCAL_BACKEND vulkan-staged uploaded=true" if backend == "vulkan" else "LOCAL_BACKEND metal-driver-"
    if len([s for s in common if s.startswith(marker)]) != 2:
        raise ValueError("missing backend checks")
    return common


def texture_rows(text, backend, *, depth=False, bc=False):
    verify_pairs(text, True, backend)
    verify_reuse(text, True)
    verify_formats(text, volumes=True, depth=depth, bc=bc)
    return [s for s in text.splitlines() if s.startswith(("PAIR ", "REUSE ", "FORMAT_"))]


def packaged_texture_rows(text, backend, *, kotlin):
    # Editor and exported game execute the same groups in different orders.
    verify_pairs(text, True, backend)
    verify_reuse(text, True)
    pairs = [line for line in text.splitlines() if line.startswith(("PAIR ", "REUSE "))]
    return pairs + full_mip_rows(text, original=False, kotlin=kotlin)


def reference(scratch, args, logs, env):
    projects, resources = compute["stage_projects"](scratch, args.official_mono_app.resolve())
    mono = scratch / "Mono.app/Contents/MacOS/Godot"
    mono.parent.mkdir(parents=True)
    (mono.parents[1] / "Resources").mkdir()
    (mono.parents[1] / "Resources/GodotSharp").symlink_to(resources)
    shutil.copy2(args.mono, mono)
    managed = projects["csharp"]
    here = Path(__file__).resolve().parent
    shutil.copy2(SOURCE / "scripts" / CSHARP, managed / "scripts")
    shutil.copy2(here / "mips.gd", managed)
    if args.integer:
        (managed / "integer.gd").write_text((here / "integer.gd").read_text().replace(KOTLIN, CSHARP))
    (managed / "all_textures.gd").write_text((here / "probe.gd").read_text().replace(KOTLIN, CSHARP))
    (managed / "tail_pair.gd").write_text((here / "tail_pair.gd").read_text().replace(KOTLIN, CSHARP))
    env = dict(env, DOTNET_ROOT=str(DOTNET.parent), DOTNET_CLI_HOME=env["HOME"],
               DOTNET_CLI_TELEMETRY_OPTOUT="1", NUGET_PACKAGES=str(scratch / "packages"),
               GODOT_KOTLIN_HEADLESS_METAL="1")
    with (logs / "managed.log").open("w") as output:
        subprocess.run([DOTNET, "build"], cwd=managed, check=True, env=env, stdout=output,
                       stderr=subprocess.STDOUT, timeout=120)
    shutil.copy2(ROOT / "parity/compute-readback/exit_pending.gd", managed)
    backend = args.backend
    env["GODOT_KOTLIN_HEADLESS_METAL"] = str(int(backend == "metal"))
    env["GODOT_KOTLIN_HEADLESS_VULKAN"] = str(int(backend == "vulkan"))
    traces = {}
    for mode in ("safe", "separate"):
        code, text = run([mono, "--headless", "--path", managed, "--render-thread", mode,
                          "--script", "res://probe.gd", "--", "--dual-draw"], logs / ("cs-" + mode + ".log"), env=env)
        if code or "ERROR:" in text or "leaked" in text or f"HEADLESS_LOCAL_{backend.upper()} device=" not in text:
            raise ValueError("managed reference failed " + mode)
        traces[mode] = compute_rows(text, False, backend) + language_snapshots(text) + exit_rows(text)
        code, text = run([mono, "--headless", "--path", managed, "--render-thread", mode,
                          "--script", "res://all_textures.gd"], logs / ("textures-cs-" + mode + ".log"), env=env)
        if code:
            raise ValueError("managed texture reference failed " + mode)
        check_all_cube_faces(text)
        check_readback_threads(text, mode, 2)
        traces[mode] += packaged_texture_rows(text, backend, kotlin=False)
        if args.integer:
            for family in ("integer", "normalized"):
                log = logs / f"{family}-cs-{mode}.log"
                run([mono, "--headless", "--path", managed, "--render-thread", mode,
                     "--script", "res://integer.gd", "--", "--" + family], log, env=env)
                check_readback_threads(log.read_text(), mode, 1)
                verify_integer(log.read_text(), backend, "csharp", normalized=family == "normalized")
        code, text = run([mono, "--headless", "--path", managed, "--render-thread", mode,
                          "--script", "res://exit_pending.gd", "--quit-after", "60"],
                         logs / ("pending-cs-" + mode + ".log"), env=env)
        if code:
            raise ValueError("managed pending exit failed")
        pending_rows(text, backend=backend)
    return traces


def pending_rows(text, variant=None, backend="metal"):
    lines = text.splitlines()
    rows = [line for line in lines if line.startswith("EXIT_")]
    if ("[exit 0]" not in lines or "ERROR:" in text or "leaked" in text
            or f"HEADLESS_LOCAL_{backend.upper()} device=" not in text
            or rows != ["EXIT_PENDING submitted=true", "EXIT_READ count=1 matched=true closed=true"]):
        raise ValueError("missing or incorrect GPU shutdown callback")
    if variant:
        if lines.count("PACKAGED mode=" + variant) != 1:
            raise ValueError("wrong template")
        for field in ("conn_open", "conn_live", "conn_handout_live", "cb_held_live", "instances_alive"):
            if field + "=0" not in text.split():
                raise ValueError("unclean shutdown " + field)
    return rows


def check(text, variant, mode, backend="metal", *, archived=True):
    enabled = mode != "disabled"
    rows = verify(text, enabled, mode == "separate", backend=backend, archived=archived)
    lines = text.splitlines()
    if lines.count("PACKAGED mode=" + variant) != 1 or "[exit 0]" not in lines:
        raise ValueError("template mode or exit mismatch")
    if enabled:
        if lines.count("PACKAGED mips=true compute=true draw=true") != 1:
            raise ValueError("missing packed result")
        compute_rows(text, True, backend)
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("debug", "release", "logs", "mono", "official-mono-app"):
        parser.add_argument("--" + key, required=True, type=Path)
    parser.add_argument("--integer", action="store_true", help="Include integer and normalized array and volume mip chains")
    parser.add_argument("--clip-drag", action="store_true", help="Exercise Control virtuals in both packaged GPU modes")
    parser.add_argument("--vulkan-icd", type=Path)
    args = parser.parse_args()
    backend = args.backend = "vulkan" if args.vulkan_icd else "metal"
    logs = args.logs.resolve()
    logs.mkdir(parents=True)
    engines = {k: getattr(args, k).resolve() for k in VARIANTS}
    # Keep the long-lived export fixture alongside build products. Validate it
    # again after the first pack's GPU runs, before opening the second preset.
    with tempfile.TemporaryDirectory(prefix="rd-", dir=ROOT / "binding/build") as tmp:
        scratch = Path(tmp).resolve()
        template = scratch / "metal.zip"
        report = {"template": make_template(template, engines)}
        project = scratch / "project"
        subprocess.run(["cp", "-cR", dev.PROJECT, project], check=True)
        configure_presets(project, template, "io.godotkotlin.offscreen")
        scene = project / "scene"
        for folder, script in (("texture-async-mip-readback", "tail_pair"), ("texture-async-mip-readback", "mips"), ("compute-readback", "compute"),
                               ("compute-readback", "exit_pending"), ("compute-readback", "dual_draw")):
            shutil.copy2(ROOT / "parity" / folder / (script + ".gd"), scene)
        driver = DRIVER
        if args.integer:
            script = Path(__file__).with_name("integer.gd").read_text()
            script = script.replace("extends SceneTree", "extends Node").replace("_initialize()", "_ready()")
            script = script.replace("probe.run(root,", "probe.run(get_tree().root,").replace("res://mips.gd", "res://scene/mips.gd")
            (scene / "integer.gd").write_text(script.replace("quit(", "get_tree().quit("))
            pending = '\tif "--pending"'
            driver = driver.replace(pending, '\tif "--integer" in OS.get_cmdline_user_args():\n'
                                    '\t\tadd_child(preload("res://scene/integer.gd").new())\n'
                                    '\t\treturn\n' + pending)
        if args.clip_drag:
            folder = ROOT / "parity/clip-hover"
            sys.path.insert(0, str(folder))
            from virtual_rows import check_drag_rows
            from window_pair import check_embedded, check_routes, check_source_exit
            from window_pair import expected as drops, OVERLAY_GROUPS, ready_order
            from receiver_pixels import check_folder
            from mask import expected_snapshots
            from passive_tooltip_matrix import frame_matches
            (scene / "mask.gd").write_text((folder / "mask.gd").read_text().replace(
                "res://dual_draw.gd", "res://scene/dual_draw.gd"))
            pending = '\tif "--pending"'
            for case, filename in (("clip", "virtual_drag.gd"), ("window", "window_drag.gd")):
                probe = (folder / filename).read_text().replace("res://mask.gd", "res://scene/mask.gd")
                probe = probe.replace("extends SceneTree", "extends Node", 1).replace("func _initialize()", "func _ready()", 1)
                probe = re.sub(r"\b(root|process_frame|quit)\b", r"get_tree().\1", probe)
                (scene / filename).write_text(probe)
                driver = driver.replace(pending, f'\tif "--{case}-drag" in OS.get_cmdline_user_args():\n'
                                        f'\t\tadd_child(preload("res://scene/{filename}").new())\n'
                                        '\t\treturn\n' + pending)
        (scene / "simulator_acceptance.gd").write_text(driver)
        cfg = project / "project.godot"
        cfg.write_text(cfg.read_text().replace("[application]", "[application]\nrun/flush_stdout_on_print=true"))
        count = len(list((project / "scripts").glob("*.kt")))
        home = scratch / "home"
        home.mkdir()
        env = dict(os.environ, HOME=str(home), CFFIXED_USER_HOME=str(home), GODOT_KOTLIN_HEADLESS_METAL="0",
                   GODOT_KOTLIN_QUEUE_SNAPSHOTS="1")
        env["GODOT_KOTLIN_HEADLESS_VULKAN"] = "0"
        if args.vulkan_icd:
            env["VK_DRIVER_FILES"] = str(args.vulkan_icd.resolve(strict=True))
        traces = reference(scratch, args, logs, env)
        report["mono_sha256"] = sha256(args.mono)
        inputs = {name: sha256(project / name) for name in ("icon.svg", "project.godot", "export_presets.cfg")}
        uid_files = {f.relative_to(project) for f in project.rglob("*.uid")}
        for variant, preset in VARIANTS.items():
            if sha256(template) != report["template"]["passive_zip_sha256"]:
                raise ValueError("Offscreen export template changed before " + variant)
            changed = [name for name, digest in inputs.items() if sha256(project / name) != digest]
            missing = sorted(str(name) for name in uid_files if not (project / name).is_file())
            if changed or missing:
                raise ValueError((variant, "export inputs changed", changed, missing[:5]))
            print(variant, "export inputs verified", len(uid_files), "UIDs", flush=True)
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
            if args.clip_drag:
                for case, mode in product(("clip", "window", "source-exit", "pixels"), ("safe", "separate")):
                    name = f"{variant}-{case}-{mode}"
                    flags = ["--window-drag", "--source-exit"] if case == "source-exit" else [f"--{case}-drag"]
                    if case in ("clip", "window"):
                        flags.append("--mirror")
                    if case == "pixels":
                        flags = ["--window-drag", "--gpu-mask", "--mirror"]
                        (logs / name).mkdir()
                    code, text = run([dev.product_executable(app), "--headless", "--render-thread", mode,
                                      "--", *flags], logs / (name + ".log"),
                                     env=dict(env, DYLD_PRINT_LIBRARIES="1", WINDOW_DROP_LOGS=str(logs / name),
                                              GODOT_KOTLIN_HEADLESS_METAL=str(int(backend == "metal")),
                                              GODOT_KOTLIN_HEADLESS_VULKAN=str(int(backend == "vulkan"))))
                    loaded_images(text, entry)
                    if (code or "OFFSCREEN display=headless rd=true" not in text
                            or "PACKAGED mode=" + variant not in text or "ERROR:" in text or "leaked" in text):
                        raise ValueError(name)
                    if case == "pixels":
                        check_routes(text, kotlin=True, native=False, restored=True, mirror=True, stacked=True)
                        rows = list(drops(False, layout=True, transitions=True, roundtrip=True, mirror=True))
                        order = ready_order([row.split()[1] + ".png" for row in rows if row.split()[1] + ".png" in OVERLAY_GROUPS])
                        frames = {p.name: sha256(p) for p in (logs / name).glob("*.png")}
                        check_folder(logs / name, OVERLAY_GROUPS)
                        if not frame_matches(frames, set(OVERLAY_GROUPS), OVERLAY_GROUPS):
                            raise ValueError(name)
                        for prefix, wanted in (
                            ("WINDOW_DROP", [*rows, "WINDOW_DROP_RESULT passed=true released=true"]),
                            ("LANGUAGE_SNAPSHOT ", expected_snapshots(OVERLAY_GROUPS, order)),
                            ("MASK_CHECK ", [f"MASK_CHECK {Path(f).stem} damaged_refused=true" for f in order]),
                        ):
                            if [r for r in text.splitlines() if r.startswith(prefix)] != wanted:
                                raise ValueError((name, prefix))
                    elif case == "source-exit":
                        check_source_exit(text, stock=False, kotlin=True)
                    elif case == "window":
                        check_embedded(text, stock=False, kotlin=True, mirror=True)
                    else:
                        check_drag_rows(text, stock=False, kotlin=True, layout=True, mirror=True)
                    print(name, "passed")
            cases = ["disabled", "safe", "separate", "pending-safe", "pending-separate"]
            if args.integer:
                cases.extend(["integer-safe", "integer-separate", "normalized-safe", "normalized-separate"])
            for case in cases:
                mode = case.rsplit("-", 1)[-1]
                key = variant + "-" + case
                cmd = [dev.product_executable(app), "--headless", "--quit-after", "600"]
                if mode != "disabled":
                    cmd += ["--render-thread", mode]
                if case.startswith("pending-"):
                    cmd += ["--", "--pending"]
                if case.startswith(("integer-", "normalized-")):
                    cmd += ["--", "--integer"]
                    if case.startswith("normalized-"):
                        cmd.append("--normalized")
                code, text = run(cmd, logs / (key + ".log"),
                                 env=dict(env, DYLD_PRINT_LIBRARIES="1", GODOT_KOTLIN_HEADLESS_METAL=str(int(mode != "disabled" and backend == "metal")),
                                          GODOT_KOTLIN_HEADLESS_VULKAN=str(int(mode != "disabled" and backend == "vulkan"))))
                text = "".join(line for line in text.splitlines(True) if not line.startswith("dyld[")
                               or "libvulkan" in line or "MoltenVK" in line or line.endswith(("/godot-kotlin-phase1\n", "/libgodot_kotlin_binding.dylib\n")))
                (logs / (key + ".log")).write_text(text)
                loaded_images(text, entry)
                if code:
                    raise ValueError(key)
                if case.startswith("pending-"):
                    print(key, pending_rows(text, variant, backend))
                    continue
                if case.startswith(("integer-", "normalized-")):
                    check_readback_threads(text, mode, 1)
                    verify_integer(text, backend, "kotlin", normalized=case.startswith("normalized-"))
                    if f"PACKAGED mode={variant}" not in text:
                        raise ValueError(key)
                    print(key, "passed")
                    continue
                checked = check(text, variant, mode, backend, archived=False)
                if mode != "disabled":
                    check_all_cube_faces(text)
                    check_readback_threads(text, mode, 2)
                    textures = packaged_texture_rows(text, backend, kotlin=True)
                elif any(line.startswith(("PAIR ", "REUSE ", "FORMAT_", "STAGED_MIPS ")) for line in text.splitlines()):
                    raise ValueError("unexpected tail transfers with disabled device")
                print(key, len(textures) if mode != "disabled" else len(checked))
                if mode != "disabled" and compute_rows(text, True, backend) + language_snapshots(text) + exit_rows(text) + textures != traces[mode]:
                    raise ValueError("C# mismatch " + key)
        if report["debug"]["pck_sha256"] != report["release"]["pck_sha256"]:
            raise ValueError("packed inputs differ")
        if report["debug"]["library_uuid"] == report["release"]["library_uuid"]:
            raise ValueError("identical binding UUIDs")


if __name__ == "__main__":
    main()
