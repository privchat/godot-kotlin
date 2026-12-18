#!/usr/bin/env python3
"""Export both variants with passive templates and exercise LaunchServices."""
import argparse
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import zipfile

from mouse_frame import valid_mouse_frame
from metadata_shutdown import shutdown_stats
from mip_contract import check_all_cube_faces, check_readback_threads, check_threads, full_mip_rows, verify_transfers
from macos_passive import require_dedicated_desktop, require_passive_observation
from macos_passive import FIXTURES, PASSIVE, ROOT, sha256

sys.path.insert(0, str(ROOT))
import dev

VARIANTS = {"debug": dev.MACOS_PRESET, "release": dev.MACOS_RELEASE_PRESET}


def run(command, log, *, timeout=120, env=None, cwd=None):
    with log.open("w") as output:
        output.write("$ " + shlex.join(str(arg) for arg in command) + "\n")
        output.flush()
        result = subprocess.run(command, cwd=cwd, env=env, stdout=output, stderr=subprocess.STDOUT, timeout=timeout)
        output.write(f"\n[exit {result.returncode}]\n")
    return result.returncode, log.read_text(errors="replace")


def require_passive_templates(engines):
    release = dev.ENGINE_CONFIG
    commit = json.loads((ROOT / "tools.lock.json").read_text())["engine_commit"][:9]
    expected = f"{release}.kotlin_passive.{commit}"
    for variant, engine in engines.items():
        data = engine.read_bytes()
        if PASSIVE.encode() not in data or b"GODOT_KOTLIN_PASSIVE_POINTER" not in data:
            raise ValueError(f"{variant} template lacks passive window or pointer support")
        version = subprocess.check_output([engine, "--headless", "--version"], text=True).strip()
        if version != expected:
            raise ValueError(f"{variant} template version {version!r}, expected {expected!r}")


def make_template(path, engines):
    stock = dev.TEMPLATE_DIR / "macos.zip"
    archive_sha, stock_sha = dev.verify_macos_export_template(stock)
    replacements = {f"macos_template.app/Contents/MacOS/godot_macos_{variant}.arm64": engine
                    for variant, engine in engines.items()}
    with zipfile.ZipFile(stock) as source, zipfile.ZipFile(path, "w") as output:
        if not replacements.keys() <= set(source.namelist()):
            raise ValueError("The locked template layout changed")
        for entry in source.infolist():
            replacement = replacements.get(entry.filename)
            output.writestr(entry, replacement.read_bytes() if replacement else source.read(entry))
    return {"official_tpz_sha256": archive_sha, "official_template_sha256": stock_sha, "passive_zip_sha256": sha256(path)}


def configure_presets(project, template, bundle_id):
    file = project / "export_presets.cfg"
    text = file.read_text()
    for variant, preset in VARIANTS.items():
        number = re.search(rf'^\[preset\.(\d+)\]\n\s*name="{re.escape(preset)}"$', text, re.M)
        if not number:
            raise ValueError(f"Missing export preset {preset!r}")
        marker = re.escape(f"[preset.{number[1]}.options]")
        update = {f"custom_template/{variant}": str(template), "application/bundle_identifier": bundle_id}

        def replace_options(match):
            options = match[0]
            for key, value in update.items():
                options, matches = re.subn(rf'^{re.escape(key)}="[^"]*"$', lambda _: f'{key}="{value}"', options, flags=re.M)
                if matches != 1:
                    raise ValueError(f"Missing {key!r} in {preset!r}")
            return options

        text, matches = re.subn(rf"^{marker}[^\n]*\n.*?(?=^\[|\Z)", replace_options, text, flags=re.M | re.S)
        if matches != 1:
            raise ValueError(f"Missing options for {preset!r}")
    file.write_text(text)


def verify_product(variant, app, engine, logs, export, expected_sources):
    product = dev.product_executable(app)
    lib = app / "Contents/Frameworks/libgodot_kotlin_binding.dylib"
    deployed = dev.DEPLOYED if variant == "debug" else dev.RELEASE_DEPLOYED
    built = dev.BUILT if variant == "debug" else dev.RELEASE_BUILT
    library_uuid = dev.macho_uuid(lib)
    engine_uuid = dev.macho_uuid(product)
    signature, _ = run(["codesign", "--verify", "--deep", "--strict", app], logs / f"{variant}-codesign.log")
    pck, = (app / "Contents/Resources").glob("*.pck")
    packed_kotlin = bool(re.search(r"Storing File: res://.*\.kt(?:\.remap)?\b", export))
    skipped = re.search(r"GODOT_KOTLIN_EXPORT skipped_kt_sources=(\d+)", export)
    deployed_sha = sha256(deployed)
    built_sha = sha256(built)
    matches = (engine_uuid == dev.macho_uuid(engine) and library_uuid == dev.macho_uuid(deployed)
               and built_sha == deployed_sha)
    result = {"signature_exit": signature, "engine_uuid": engine_uuid, "library_uuid": library_uuid,
              "built_sha256": built_sha, "deployed_sha256": deployed_sha, "product_sha256": sha256(lib),
              "artifact_matches": matches, "pck_sha256": sha256(pck), "pck_bytes": pck.stat().st_size,
              "skipped_kt_sources": int(skipped[1]) if skipped else 0}
    result["passed"] = (signature == 0 and matches and not packed_kotlin
                        and result["skipped_kt_sources"] == expected_sources > 0
                        and "Storing File: res://project.binary" in export)
    return result


MENU_TRACE = ("EXPORT_MENU baseline=true reordered=true suppressed=true opened=true drawn=true "
              "selected=true released=true hits=[11, 11, 11]")


def stage_launch_receipt(project):
    # Instrument only the private export copy. The watcher supplies a fresh path to open -n.
    script = project / "scene/simulator_acceptance.gd"
    text = script.read_text()
    if text.count("func _ready() -> void:") != 1 or "func _enter_tree(" in text:
        raise ValueError("Unexpected template startup scene")
    script.write_text(text.replace("func _ready() -> void:", LAUNCH_RECEIPT + "func _ready() -> void:"))


LAUNCH_RECEIPT = r"""func _enter_tree() -> void:
	var path := OS.get_environment("GODOT_KOTLIN_LAUNCH_RECEIPT")
	if path.is_empty():
		return
	if not path.is_absolute_path() or not path.get_file().begins_with("godot-window-") or FileAccess.file_exists(path):
		push_error("Invalid LaunchServices receipt destination")
		return
	var receipt := FileAccess.open(path, FileAccess.WRITE)
	if receipt == null:
		push_error("Cannot report the LaunchServices process")
		return
	receipt.store_line(str(OS.get_process_id()))
	receipt.close()


"""


def stage_unbuffered_output(project):
    # Godot defaults to buffered stdout in Release. Kotlin's shutdown
    # diagnostics can otherwise bisect a frame marker at the buffer edge.
    # Set this only in the staged test project, equally for both variants.
    config = project / "project.godot"
    text = config.read_text()
    if text.count("[application]") != 1 or "run/flush_stdout_on_print" in text:
        raise ValueError("Unexpected project stdout settings")
    config.write_text(text.replace("[application]", "[application]\nrun/flush_stdout_on_print=true"))


def stage_input_probe(project, *, menu=False, gpu=False, graph=False, compute=False):
    # Only the exported qualification copy receives this optional extension.
    mouse = project / "scene/mouse_probe.gd"
    source = mouse.read_text()
    marker = '\tprint("MOUSE_RESULT failures=", failures)'
    if source.count(marker) != 1:
        raise ValueError("Expected one mouse probe exit")
    shutil.copy2(FIXTURES / "export_input.gd", project / "scene/export_input.gd")
    call = ('\tvar integrated := await preload("res://scene/export_input.gd").new().run(get_tree().root)\n'
            '\t_check(integrated, "Packaged keyboard or touch callback mismatch")\n')
    if menu:
        # A short tooltip timer may fire before the drag frame on a loaded GPU.
        # Compare the same pointer-out state in editor and template processes.
        capture = "\tawait RenderingServer.frame_post_draw\n\tvar frame := get_viewport().get_texture().get_image()"
        if source.count(capture) != 1:
            raise ValueError("Expected a single post-drop frame")
        source = source.replace(capture, (
            '\tawait _send(_motion(_window_point(target, Vector2(50, 160)), Vector2(0, 120), false))\n'
            '\t_check(get_viewport().gui_get_hovered_control() != target, "Pointer still over drop target")\n'
            + capture))
        shutil.copy2(FIXTURES / "export_menu.gd", project / "scene/export_menu.gd")
        call += ('\tvar actions := await preload("res://scene/export_menu.gd").new().run(get_tree().root)\n'
                 '\t_check(actions, "Packaged menu routing mismatch")\n')
    if gpu:
        shutil.copy2(ROOT / "parity/rd-partial-mips/readback.gd", project / "scene/readback.gd")
        call += ('\tvar gpu := await preload("res://scene/readback.gd").new().run(get_tree().root, '
                 '"res://scripts/kotlin_rd_volume_readback.kt", "user://", false)\n'
                 '\t_check(gpu, "GPU texture readback mismatch")\n')
    if graph:
        shutil.copy2(ROOT / "parity/graph-drag-targets/drag.gd", project / "scene/drag.gd")
        call += ('\tvar drag_ok := await preload("res://scene/drag.gd").new().run(get_tree().root, '
                 '"res://scripts/kotlin_graph_drag_targets.kt", "user://", false)\n'
                 '\t_check(drag_ok, "GraphEdit connection lifecycle mismatch")\n')
    if compute:
        for folder, script in (("compute-readback", "compute"), ("compute-readback", "dual_draw"),
                               ("texture-async-mip-readback", "mips"),
                               ("texture-async-mip-readback", "tail_pair")):
            shutil.copy2(ROOT / "parity" / folder / f"{script}.gd", project / f"scene/{script}.gd")
        call += ('\tvar compute := preload("res://scene/compute.gd").new().run(get_tree().root, '
                 '"res://scripts/kotlin_compute_readback.kt")\n'
                 '\t_check(compute, "Compute buffer or device lifecycle mismatch")\n'
                 '\tvar dual := preload("res://scene/dual_draw.gd").new().run(get_tree().root, '
                 'load("res://scripts/kotlin_compute_readback.kt"))\n'
                 '\t_check(dual, "Metal queue transfer mismatch")\n'
                 '\tvar mips := preload("res://scene/mips.gd").new().run(get_tree().root, '
                 '"res://scripts/kotlin_texture_mip_readback.kt")\n'
                 '\t_check(mips, "Async texture readback mismatch")\n'
                 '\tvar formats := preload("res://scene/mips.gd").new().run_extended(get_tree().root, '
                 '"res://scripts/kotlin_texture_mip_readback.kt")\n'
                 '\tpreload("res://scene/tail_pair.gd").run_pairs(get_tree().root)\n'
                 '\t_check(formats, "Extended texture readback mismatch")\n')
    mouse.write_text(source.replace(marker, call + marker))


def stage_touch_mapping(project):
    mapping = ROOT / "examples/touch/stretch_touch.gd"
    return sha256(Path(shutil.copy2(mapping, project)))


def stage_tree_probe(project, folder, name, *, media=False):
    # Templates use the project scene router. Adapt only the SceneTree lifecycle and
    # member access, keeping all interactions and checks shared with the language pair.
    if media:
        from macos_video_reference import driver_path, set_tooltip_delay
        if folder in {"word-hover", "control-hover", "tooltip"}:
            set_tooltip_delay(project)
        # The engine package is read-only. Round-trip the same resources in the
        # per-launch user directory, retaining the shared script and all checks.
        probe = driver_path(folder).read_text().replace("res://volume_", "user://volume_")
        probe = probe.replace("res://path-keyed-", "user://path-keyed-")
    else:
        probe = (ROOT / "parity" / folder / "probe.gd").read_text()
    probe = probe.replace("extends SceneTree", "extends Node", 1).replace("func _initialize()", "func _ready()", 1)
    probe = re.sub(r"\b(root|process_frame|create_timer|quit)\b", r"get_tree().\1", probe)
    if media or name in ("shortcut_context_probe", "shortcut_probe", "rebind_probe", "method_callback_probe", "touch_resize_probe", "touch_pair_probe", "slot_roundtrip_probe"):
        stop = "get_tree().quit("
        expected_stops = 2 if name in ("shortcut_probe", "touch_pair_probe") else 1
        if stop not in probe or (not media and probe.count(stop) != expected_stops):
            raise ValueError(f"Unexpected {name} lifecycle")
        probe = probe.replace(stop, f'preload("res://scene/probe_result.gd").finish(get_tree(), "{name}", ')
    (project / f"scene/{name}.gd").write_text(probe)
    (project / f"scene/{name}.tscn").write_text(
        f'[gd_scene load_steps=2 format=3]\n\n[ext_resource type="Script" path="res://scene/{name}.gd" id="1"]\n'
        '\n[node name="QualificationProbe" type="Node"]\nscript = ExtResource("1")\n')


def check_bundle_receipt(observed, variant):
    owners = [line for line in observed.splitlines() if line.lstrip().startswith("PASSIVE_OWNERSHIP")]
    if len(owners) != 1 or not re.fullmatch(
            r"PASSIVE_OWNERSHIP confirmed=true registered_pid=([1-9][0-9]*) reported_pid=\1", owners[0]):
        raise ValueError(f"{variant}: launch ownership unconfirmed, stopping the entire matrix")
    records = [line for line in observed.splitlines() if line.lstrip().startswith("PASSIVE_LAUNCHSERVICES")]
    if records != ["PASSIVE_LAUNCHSERVICES registered=true window=true"]:
        raise ValueError(f"{variant}: window registration unconfirmed, stopping the entire matrix")


def bundle_output(stdout, stderr, engine_log, marker):
    def read(path):
        return path.read_text(errors="replace") if path.exists() else ""
    primary, engine, diagnostics = map(read, (stdout, engine_log, stderr))
    for path, text in zip((stdout, engine_log, stderr), (primary, engine, diagnostics)):
        if re.search(r"ERROR:|MOUSE_FAIL|leaked at exit|Leaked instance|ObjectDB instances (?:were )?leaked|RIDs? of type .* leaked|Never signaled fence\.", text, re.I):
            raise ValueError(f"Application diagnostics in {path}")
    return (primary if marker in primary or not engine else engine), diagnostics


def observe_bundle(variant, app, watcher, home, logs, **options):
    # Keep the existing evidence layout, including the failed attempt on abort.
    folder = logs / f"{variant}-attempt-0"
    folder.mkdir()
    observation = _observe_once(variant, app, watcher, home.with_name(f"{home.name}-0"), folder, **options)
    if observation.pop("desktop_changed_only"):
        raise SystemExit(f"{variant}: desktop changed, stopping the entire matrix")
    for path in folder.iterdir():
        path.rename(logs / path.name)
    folder.rmdir()
    observation["desktop_changes"] = []
    return observation


def _observe_once(variant, app, watcher, home, logs, *, integrated=False, menu=False, gpu=False,
                  graph=False, compute=False, thread="safe", method="mobile", shortcut=None, viewport=None, rebind=None, media=None):
    home.mkdir()
    stdout = logs / f"{variant}-app.log"
    stderr = logs / f"{variant}-app-stderr.log"
    engine_log = logs / f"{variant}-engine.log"
    gl = method == "gl_compatibility"
    driver = "opengl3" if gl else "metal"
    child_timeout = 90 if compute else 35
    command = [watcher, str(child_timeout), app, "--stdout", stdout, "--stderr", stderr,
               "--env", f"{PASSIVE}=1", "--env", "GODOT_KOTLIN_PASSIVE_POINTER=1",
               "--env", f"HOME={home}", "--env", f"CFFIXED_USER_HOME={home}", "--env", "GODOT_KOTLIN_PROBE=",
               "--args", "--disable-crash-handler", "--audio-driver", "Dummy", "--log-file", engine_log,
               "--rendering-method", method, "--rendering-driver", driver, "--max-fps", "60",
               "--resolution", "960x540", "--quit-after", "1800", "--", "--probe=mouse_probe"]
    if shortcut:
        command[-1] = "--probe=shortcut_probe"
        command[command.index("--args"):command.index("--args")] = ["--env", f"KEY_TOOLTIP_LOGS={home}"]
    if viewport:
        command[-1] = "--probe=viewport_probe"
        command[command.index("--args"):command.index("--args")] = ["--env", f"GODOT_KOTLIN_SHOT_DIR={home}"]
    if rebind:
        scene, prefix = rebind[:2]
        command[-1] = f"--probe={scene}"
        command.extend(rebind[4:])
        command[command.index("--args"):command.index("--args")] = ["--env", f"{prefix}_LOGS={home}"]
    if media:
        from media_products import scene_name
        case, reference = media
        if case == "tooltip":
            command[command.index("--resolution") + 1] = "320x180"
        command[-1] = "--probe=" + scene_name(case)
        command.append("--require-opengl" if gl else "--require-rendering-device")
        if case in {"xr-vrs-metal", "compositor-callback"} and thread == "separate":
            command.append("--separate")
        if case == "animation-blank":
            position = command.index("--")
            command[position:position] = ["--fixed-fps", "60"]
        if case == "visual-shader":
            command.append("--shared")
        command[command.index("--args"):command.index("--args")] = ["--env", f"GODOT_KOTLIN_SHOT_DIR={home}"]
    if compute or viewport or rebind or gl or media or shortcut:
        command[command.index("--"):command.index("--")] = ["--render-thread", thread]
    quiet = media or shortcut or rebind or os.getenv("GODOT_KOTLIN_WAIT_QUIET") == "1"
    # The watcher can wait up to 180 seconds before starting the child.
    wait_budget = 180 if os.getenv("GODOT_KOTLIN_LONG_QUIET") == "1" else 30
    code, observed = run(command, logs / f"{variant}-launcher.log", timeout=child_timeout + (wait_budget + 15 if quiet else 10),
                         env=dict(os.environ, GODOT_KOTLIN_WAIT_QUIET="1") if quiet else None)
    # Verify before dispatching to any panel-specific parser or launching a second window.
    observation = require_passive_observation(observed, variant)
    if code:
        raise SystemExit(f"{variant}: window watcher exited {code}, stopping the entire matrix")
    try:
        check_bundle_receipt(observed, variant)
    except ValueError as failure:
        raise SystemExit(str(failure)) from failure
    marker = "KEY_TOOLTIP_RESULT" if shortcut else ("VIEWPORT_RESULT" if viewport else "MOUSE_RESULT")
    if rebind:
        marker = prefix + "_RESULT"
    if media:
        marker = "PROBE_CLEANUP scene="
    output, diagnostics = bundle_output(stdout, stderr, engine_log, marker)
    if media:
        from media_products import observe
        return observe(case, reference, variant, method, home, logs, code, observed, output, diagnostics)
    if rebind:
        from rebind_products import observe
        return observe(rebind, variant, method, home, logs, code, observed, output, diagnostics)
    if viewport:
        from macos_video_reference import BAD_OUTPUT, outcome, VIEWPORT_PIXELS

        shots = logs / variant
        shots.mkdir()
        for step in VIEWPORT_PIXELS:
            image = home / (step + ".png")
            if image.is_file():
                shutil.copy2(image, shots)
        device_key = "opengl_device" if gl else "metal_device"
        capture = outcome(code, output + "\n" + diagnostics + "\n" + observed,
                          gpu=True, kotlin=True, case="viewport-target", shot_dir=shots,
                          device_key=device_key, device_prefix="OpenGL API " if gl else "Metal ")
        reference = viewport[f"{method}-{thread}"]["runs"]["csharp"]
        matches = (capture["images"] == reference["images"] and capture["frame"] == reference["frame"]
                   and capture["behavior"] == reference["behavior"] and capture[device_key] == reference[device_key]
                   and "PROBE_REQUEST channel=argv scene=viewport_probe" in output
                   and "PASSIVE_LAUNCHSERVICES registered=true window=true" in observed)
        changed = bool(code == 0 and matches and observation and observation.groups() != ("true", "true")
                       and not BAD_OUTPUT.search(output + diagnostics)
                       and capture["kotlin_ledger"] == viewport[f"{method}-{thread}"]["runs"]["kotlin"]["kotlin_ledger"])
        return {**capture, "passed": capture["passed"] and matches, "desktop_changed_only": changed}
    if shortcut:
        reference = shortcut
        verdict = dev.project_user_dir(home) / "probe-result.json"
        cleanup = json.loads(verdict.read_text()) if verdict.is_file() else None
        if verdict.is_file():
            shutil.copy2(verdict, logs / f"{variant}-probe-result.json")
        expected = {"scene": "shortcut_probe", "failures": 0, "platform": "macOS", "arm64": True,
                    "callables_balanced": True, "cleanup": dict.fromkeys(dev.CLEANUP_CELLS, 0)}
        trace = [line for line in output.splitlines() if line.startswith("KEY_TOOLTIP")]
        frames = {}
        for file in ("initial.png", "updated.png", "plain.png", "key-only.png"):
            image = home / file
            if image.is_file():
                shutil.copy2(image, logs / f"{variant}-{file}")
                frames[file] = sha256(image)
        renderer = {"mobile": "Forward Mobile", "forward_plus": "Forward+", "gl_compatibility": "Compatibility"}[method]
        valid = bool(code == 0 and observation and "PROBE_REQUEST channel=argv scene=shortcut_probe" in output
                     and cleanup == expected and "PROBE_CLEANUP scene=shortcut_probe failures=0" in output
                     and "PASSIVE_LAUNCHSERVICES registered=true window=true" in observed
                     and f" - {renderer} - Using Device" in output and trace == reference["trace"]
                     and frames == reference["screenshots"] and len(frames) == 4
                     and not re.search(r"ERROR:|leaked at exit|Leaked instance", output + diagnostics, re.I))
        changed = valid and observation.groups() != ("true", "true")
        return {"passed": valid and not changed, "desktop_changed_only": changed, "launcher_exit": code,
                "window": observation[0] if observation else None, "frames": frames, "trace": trace}
    user = dev.project_user_dir(home)
    result_file = user / "probe-result.json"
    verdict = json.loads(result_file.read_text()) if result_file.is_file() else None
    expected = {"scene": "mouse_probe", "failures": 0, "platform": "macOS", "arm64": True,
                "callables_balanced": True, "cleanup": dict.fromkeys(dev.CLEANUP_CELLS, 0)}
    capture = user / "mouse_probe_frame.png"
    png = logs / f"{variant}-frame.png"
    captured = capture.is_file()
    if captured:
        shutil.copy2(capture, png)
    if result_file.is_file():
        shutil.copy2(result_file, logs / f"{variant}-probe-result.json")
    expected_lines = ("PROBE_REQUEST channel=argv scene=mouse_probe", "MOUSE_RESULT failures=0",
                      "PROBE_CLEANUP scene=mouse_probe failures=0")
    window = re.search(r"^MOUSE_WINDOW display=macOS .* focused=false$", output, re.M)
    click = re.search(r"^MOUSE_CLICK .* clicks=1 ", output, re.M)
    drag = re.search(r"^MOUSE_DRAG source=drag=1 .*dropped=payload@20,30->50,40$", output, re.M)
    backend = {"mobile": "Forward Mobile", "forward_plus": "Forward+", "gl_compatibility": "Compatibility"}[method]
    prefix = "OpenGL API" if gl else "Metal"
    device = re.search(rf"^{prefix} [^\r\n]*{re.escape(backend)}[^\r\n]*Using Device[^\r\n]*$", output, re.M)
    registered = "PASSIVE_LAUNCHSERVICES registered=true window=true" in observed
    integrated_hash = None
    if integrated:
        evidence = user / "export_input.png"
        marker = "EXPORT_INPUT keyboard=true drawn=true down=true drag=true finish=true"
        if output.splitlines().count(marker) == 1 and evidence.is_file() and evidence.stat().st_size > 1000:
            shutil.copy2(evidence, logs / f"{variant}-input.png")
            integrated_hash = sha256(evidence)
    menu_hash = None
    if menu:
        frame = user / "export_menu.png"
        if output.splitlines().count(MENU_TRACE) == 1 and frame.is_file() and frame.stat().st_size > 1000:
            shutil.copy2(frame, logs / f"{variant}-menu.png")
            menu_hash = sha256(frame)
    textures = {}
    if gpu:
        for label in ("partial", "complete"):
            frame = user / f"{label}.png"
            if frame.is_file() and frame.stat().st_size > 64:
                shutil.copy2(frame, logs / f"{variant}-{label}.png")
                textures[label] = sha256(frame)
    gpu_ok = (len(textures) == 2 and textures["partial"] == textures["complete"]
              and output.splitlines().count("RD_PARTIAL_RESULT passed=true") == 1)
    graph_frames = {}
    if graph:
        for label in ("snapped", "departed"):
            frame = user / f"{label}.png"
            if frame.is_file() and frame.stat().st_size > 256:
                shutil.copy2(frame, logs / f"{variant}-{label}.png")
                graph_frames[label + ".png"] = sha256(frame)
    graph_ok = (len(set(graph_frames.values())) == 2
                and output.splitlines().count("GRAPH_DRAG_TARGET_RESULT passed=true released=true") == 1
                and "DRAG MISMATCH" not in output)
    mip_threads = None
    mip_rows = []
    if compute:
        try:
            check_all_cube_faces(output)
            mip_threads = check_readback_threads(output, thread, 2)
            verify_transfers(output, True)
            mip_rows = full_mip_rows(output, original=False, kotlin=True, integers=True, normalized=True)
        except ValueError as failure:
            (logs / f"{variant}-mips-error.log").write_text(str(failure) + "\n")
    compute_ok = (bool(mip_rows)
                  and "Never signaled fence." not in output + diagnostics
                  and "COMPUTE_IDLE cycles=4 released=true active_live=true" in output
                  and [s for s in output.splitlines() if s.startswith("DUAL_DRAW ")] == [
                      f"DUAL_DRAW first={i} distinct=true retired=true peer_pending=true pixels=true adopted=true closed=true shared=true"
                      for i in (0, 1)]
                  and output.count("COMPUTE_READBACK groups=") == 2
                  and "LOCAL_DEVICE_OWNERSHIP wrong_thread=true worker_owned=true owner_live=true scope_released=true shared_live=true" in output
                  and "LOCAL_DEVICE_EXTERNAL freed=true" in output
                  and "COMPUTE_LIFETIME released=true owner_closed=true repeat_refused=true shared_live=true" in output
                  and not re.search(r"RIDs? of type .* (?:was|were) leaked", output + diagnostics, re.I))
    passed = (code == 0 and (not compute or compute_ok) and (not graph or graph_ok) and (not gpu or gpu_ok) and (not menu or menu_hash) and observation
              and (not integrated or integrated_hash) and registered and window and click and drag and device and verdict == expected
              and all(line in output for line in expected_lines)
              and not re.search(r"ERROR:|MOUSE_FAIL|leaked at exit", output + diagnostics, re.I)
              and captured and valid_mouse_frame(png, output))
    changed = bool(passed and observation.groups() != ("true", "true"))
    return {"passed": bool(passed and not changed), "desktop_changed_only": changed, "launcher_exit": code, "window_observation": observation[0] if observation else None,
            "launchservices_window": registered, ("opengl" if gl else "metal"): device[0] if device else None,
            "window": window[0] if window else None, "clicked": bool(click), "dragged": bool(drag),
            "mip_rows": mip_rows, "mip_threads": mip_threads, "graph_frames": graph_frames, "texture_frames": textures, "verdict": verdict, "menu_frame_sha256": menu_hash, "input_frame_sha256": integrated_hash, "frame_png_sha256": sha256(png) if captured else None}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for variant in VARIANTS:
        parser.add_argument(f"--{variant}-engine", type=Path, required=True)
    parser.add_argument("--logs", type=Path, required=True)
    parser.add_argument("--integrated-input", action="store_true",
                        help="Exercise the focus and subviewport patches in both Metal backends")
    parser.add_argument("--menu-actions", action="store_true", help="Include same-title menu routing and integrated input")
    parser.add_argument("--gpu-readback", action="store_true", help="Include RD partial and complete mip chains")
    parser.add_argument("--graph-drag", action="store_true", help="Include GraphEdit drag callbacks after GPU readback")
    parser.add_argument("--compute-readback", action="store_true", help="Check local GPU compute and async texture reads")
    parser.add_argument("--render-thread", choices=("safe", "separate"), default="safe")
    parser.add_argument("--shortcut-tooltip", type=Path, help="Also run the exported button probe against a paired reference JSON")
    parser.add_argument("--viewport-target", type=Path, help="Compare packaged SubViewport frames with four ref-<backend>-<thread> runs")
    parser.add_argument("--viewport-compatibility", action="store_true",
                        help="Also check both OpenGL thread modes, keyboard, touch and menu in the same app")
    parser.add_argument("--script-rebind", type=Path, help="Compare both apps with archived script-rebind references")
    parser.add_argument("--method-callback", type=Path, help="Verify packaged Button.pressed against paired method references")
    parser.add_argument("--touch-pair", type=Path, help="Compare mapped dual-touch edges with paired window captures")
    parser.add_argument("--touch-resize", type=Path, help="Verify multitouch capture across live viewport changes")
    parser.add_argument("--shortcut-context", type=Path, help="Check shared shortcuts after context removal and reassignment")
    parser.add_argument("--slot-roundtrip", type=Path, help="Check nullable exported slots after scene reload")
    parser.add_argument("--media", type=Path, help="Compare media, shader and texture panels across six rendering modes")
    parser.add_argument("--word-hover", type=Path, help="Check TextEdit word hints in exported games")
    parser.add_argument("--control-hover", type=Path, help="Verify native popup ownership after layout and text changes")
    parser.add_argument("--control-tooltip", type=Path, help="Verify packaged Control tooltip language changes")
    parser.add_argument("--compositor", type=Path, help="Check packaged compositor effects on both Metal backends")
    parser.add_argument("--xr-rate-map", type=Path, help="Check native Metal XR rate maps on both render thread modes")
    parser.add_argument("--render-panels", type=Path, help="Check packaged Metal XR maps, decals, surfaces and animation frames")
    args = parser.parse_args()
    require_dedicated_desktop()
    panels = {}
    if args.media:
        import media_products
        panels = media_products.references(args.media)
    if args.render_panels:
        import media_products
        panels.update(media_products.references(args.render_panels, cases=media_products.RENDER_FRAMES))
    if args.word_hover:
        import media_products
        panels.update(media_products.references(args.word_hover, cases=media_products.WORD_PANELS))
    if args.control_hover:
        import media_products
        panels.update(media_products.references(args.control_hover, cases=media_products.HOVER_PANELS))
    if args.control_tooltip:
        import media_products
        panels.update(media_products.references(args.control_tooltip, cases=media_products.TOOLTIP_PANELS))
    if args.compositor:
        import media_products
        panels.update(media_products.references(args.compositor, cases=media_products.CALLBACK_FRAMES))
    if args.xr_rate_map:
        import media_products
        panels.update(media_products.references(args.xr_rate_map, cases=media_products.RENDER_FRAMES, xr_threads_only=True))
    interactions = {}
    for key, folder, scene, directory in (
        ("context", "shortcut-context", "shortcut_context_probe", args.shortcut_context),
        ("rebind", "script-rebind", "rebind_probe", args.script_rebind),
        ("slots", "slot-roundtrip", "slot_roundtrip_probe", args.slot_roundtrip),
        ("touch_pair", "subviewport-touch", "touch_pair_probe", args.touch_pair),
        ("touch", "touch-resize", "touch_resize_probe", args.touch_resize),
        ("callback", "method-callback", "method_callback_probe", args.method_callback),
    ):
        if directory:
            from rebind_products import references
            interactions[key] = (folder, scene, references(directory, scene))
    viewport = {}
    if args.viewport_compatibility:
        if not args.viewport_target or args.gpu_readback or args.graph_drag or args.compute_readback:
            parser.error("--viewport-compatibility requires --viewport-target without RD-only input stages")
        args.menu_actions = True
    if args.viewport_target:
        backends = ["mobile", "forward_plus"]
        if args.viewport_compatibility:
            backends.append("gl_compatibility")
        for backend in backends:
            for mode in ("safe", "separate"):
                key = f"{backend}-{mode}"
                ref = json.loads((args.viewport_target / ("ref-" + key) / "result.json").read_text())
                if not (ref["case"] == "viewport-target" and ref["passed"] and ref["renderer"] == backend
                        and ref["render_thread"] == mode and ref["viewport_target_frame_matches"]
                        and ref["runs"]["kotlin"]["images"] == ref["runs"]["csharp"]["images"]
                        and ref["binary_sha256"]["official_kotlin"] == sha256(dev.ENGINE)):
                    parser.error(f"Invalid viewport reference {key}")
                viewport[key] = ref
    shortcut_cases = {}
    if args.shortcut_tooltip:
        shortcut = json.loads(args.shortcut_tooltip.read_text())
        if not (shortcut["passed"] and shortcut["same_language_frames"]
                and shortcut["engine_commit"] == json.loads((ROOT / "tools.lock.json").read_text())["engine_commit"]
                and shortcut["kotlin_dylib_sha256"] == sha256(dev.DEPLOYED)):
            parser.error("Expected matching shortcut references for this deployment")
        profiles = ("safe", "separate") if "safe-kotlin-mobile" in shortcut["runs"] else ("after",)
        methods = ["mobile", "forward_plus"]
        if shortcut.get("compatibility"):
            methods.append("gl_compatibility")
        for profile in profiles:
            for method in methods:
                kotlin, managed = (shortcut["runs"][f"{profile}-{lang}-{method}"] for lang in ("kotlin", "csharp"))
                if not (kotlin["passed"] and managed["passed"] and kotlin["trace"] == managed["trace"]
                        and kotlin["screenshots"] == managed["screenshots"]):
                    parser.error("Different shortcut references")
                key = method if profile == "after" else f"{method}-{profile}"
                shortcut_cases[key] = (method, "safe" if profile == "after" else profile, kotlin)
    if args.render_thread != "safe" and not args.compute_readback:
        parser.error("--render-thread separate requires --compute-readback")
    args.graph_drag |= args.compute_readback
    args.gpu_readback |= args.graph_drag
    args.menu_actions |= args.gpu_readback
    args.integrated_input |= args.menu_actions
    logs = args.logs.resolve()
    logs.mkdir(parents=True, exist_ok=False)
    engines = {variant: getattr(args, f"{variant}_engine").resolve(strict=True) for variant in VARIANTS}
    require_passive_templates(engines)
    report = {"engine_sha256": {variant: sha256(engine) for variant, engine in engines.items()}, "products": {}}
    if args.viewport_compatibility:
        report["viewport_compatibility"] = True
    with tempfile.TemporaryDirectory(prefix="godot-launchservices-") as directory:
        scratch = Path(directory)
        watcher = scratch / "watch"
        subprocess.run(["xcrun", "swiftc", "-module-cache-path", scratch / "swift-cache",
                        FIXTURES / "watch.swift", "-o", watcher], check=True)
        template = scratch / "passive.zip"
        report["template"] = make_template(template, engines)
        project = scratch / "project"
        subprocess.run(["cp", "-cR", dev.PROJECT, project], check=True)
        stage_launch_receipt(project)
        if args.integrated_input:
            stage_input_probe(project, menu=args.menu_actions, gpu=args.gpu_readback, graph=args.graph_drag, compute=args.compute_readback)
        if args.compute_readback or "xr-vrs-metal" in panels:
            stage_unbuffered_output(project)
            report["flush_stdout_on_print"] = True
        if "xr-vrs-metal" in panels:
            from macos_video_reference import stage_rate_map_fixture
            report["metal_fixture_sha256"] = stage_rate_map_fixture(scratch, (project,), logs)
        for case in panels:
            if case != "video":
                stage_tree_probe(project, case, media_products.scene_name(case), media=True)
        if any("--mapped" in ref[4:] for _, _, refs in interactions.values() for ref in refs.values()):
            report["touch_mapping_sha256"] = stage_touch_mapping(project)
        for folder, scene, _ in interactions.values():
            stage_tree_probe(project, folder, scene)
        if shortcut_cases:
            stage_tree_probe(project, "shortcut-tooltip", "shortcut_probe")
        if viewport:
            stage_tree_probe(project, "viewport-render-target", "viewport_probe")
        expected_sources = len(list((project / "scripts").glob("*.kt")))
        configure_presets(project, template, f"io.godotkotlin.launchprobe.p{os.getpid()}")
        home = scratch / "export-home"
        home.mkdir()
        env = dict(os.environ, HOME=str(home), CFFIXED_USER_HOME=str(home))
        for variant, preset in VARIANTS.items():
            app = scratch / variant / "KotlinPreview.app"
            app.parent.mkdir()
            code, export = run([dev.ENGINE, "--headless", "--verbose", "--disable-crash-handler", "--path", project,
                                f"--export-{variant}", preset, app], logs / f"{variant}-export.log", timeout=240, env=env)
            entry = {"export_exit": code, "metadata": shutdown_stats(export)}
            if code == 0 and app.is_dir() and entry["metadata"]["passed"] and not dev.export_log_errors(export):
                entry.update(verify_product(variant, app, engines[variant], logs, export, expected_sources))
                if "xr-vrs-metal" in panels:
                    name = "libxr_rate_map_fixture.dylib"
                    fixture = app / "Contents/Frameworks" / name
                    entry["fixture_matches"] = fixture.is_file() and dev.macho_uuid(fixture) == dev.macho_uuid(project / name)
                    entry["passed"] &= entry["fixture_matches"]
                if entry["passed"]:
                    launch = observe_bundle(variant, app, watcher, scratch / f"{variant}-home", logs,
                                            integrated=args.integrated_input, menu=args.menu_actions, gpu=args.gpu_readback, graph=args.graph_drag,
                                            compute=args.compute_readback, thread=args.render_thread)
                    entry["launch"] = launch
                    entry["passed"] = launch["passed"]
                    if args.integrated_input and launch["passed"]:
                        name = f"{variant}-forward-plus"
                        second = observe_bundle(name, app, watcher, scratch / f"{name}-home", logs,
                                                integrated=True, menu=args.menu_actions, gpu=args.gpu_readback, graph=args.graph_drag,
                                                compute=args.compute_readback, thread=args.render_thread, method="forward_plus")
                        entry["forward_plus"] = second
                        entry["passed"] = second["passed"]
                    if args.viewport_compatibility and entry["passed"]:
                        for mode in ("safe", "separate"):
                            key = f"gl_compatibility-{mode}"
                            name = f"{variant}-{key}"
                            interaction = observe_bundle(name, app, watcher, scratch / name, logs,
                                                         method="gl_compatibility", thread=mode, integrated=True, menu=True)
                            entry[key] = interaction
                            entry["passed"] &= interaction["passed"]
                    if shortcut_cases and entry["passed"]:
                        entry["shortcut"] = {}
                        for key, (method, mode, ref) in shortcut_cases.items():
                            name = f"{variant}-shortcut-{key}"
                            observed = observe_bundle(name, app, watcher, scratch / name, logs,
                                                      method=method, thread=mode, shortcut=ref)
                            entry["shortcut"][key] = observed
                            entry["passed"] &= observed["passed"]
                    for case, (_, _, paired) in interactions.items():
                        if not entry["passed"]:
                            break
                        entry[case] = {}
                        for key, reference in paired.items():
                            method, mode = key.split("-")
                            name = f"{variant}-{case}-{key}"
                            observed = observe_bundle(name, app, watcher, scratch / name, logs,
                                                      method=method, thread=mode, rebind=reference)
                            entry[case][key] = observed
                            entry["passed"] &= observed["passed"]
                    if panels and entry["passed"]:
                        entry["media"] = {}
                        for case, references in panels.items():
                            entry["media"][case] = {}
                            for key, reference in references.items():
                                method, mode = key.split("-")
                                name = f"{variant}-{case}-{key}"
                                observed = observe_bundle(name, app, watcher, scratch / name, logs,
                                                          method=method, thread=mode, media=(case, reference))
                                entry["media"][case][key] = observed
                                entry["passed"] &= observed["passed"]
                    if viewport and entry["passed"]:
                        entry["viewport"] = {}
                        for key in viewport:
                            method, mode = key.split("-")
                            name = f"{variant}-viewport-{key}"
                            observed = observe_bundle(name, app, watcher, scratch / name, logs,
                                                      method=method, thread=mode, viewport=viewport)
                            entry["viewport"][key] = observed
                            entry["passed"] &= observed["passed"]
            report["products"][variant] = entry
        products = report["products"]
        report["pck_matches"] = ("pck_sha256" in products["debug"] and
                                 products["debug"]["pck_sha256"] == products["release"].get("pck_sha256"))
        report["distinct_uuids"] = all(len({product.get(key) for product in products.values()}) == 2
                                       and all(key in product for product in products.values())
                                       for key in ("engine_uuid", "library_uuid"))
        report["passed"] = (report["pck_matches"] and report["distinct_uuids"]
                            and all(product.get("passed") for product in products.values()))
        input_backends = ["launch", "forward_plus"]
        if args.viewport_compatibility:
            input_backends.extend(("gl_compatibility-safe", "gl_compatibility-separate"))
        if args.integrated_input:
            report["same_input_frames"] = all(
                products["debug"].get(backend, {}).get("input_frame_sha256") and
                products["debug"][backend]["input_frame_sha256"] ==
                products["release"].get(backend, {}).get("input_frame_sha256")
                for backend in input_backends)
            report["passed"] = report["passed"] and report["same_input_frames"]
        if args.menu_actions:
            report["same_menu_frames"] = all(
                products["debug"].get(backend, {}).get("menu_frame_sha256") and
                products["debug"][backend]["menu_frame_sha256"] ==
                products["release"].get(backend, {}).get("menu_frame_sha256")
                for backend in input_backends)
            report["passed"] = report["passed"] and report["same_menu_frames"]
        if args.gpu_readback:
            report["same_texture_frames"] = all(
                products["debug"].get(backend, {}).get("texture_frames") and
                products["debug"][backend]["texture_frames"] ==
                products["release"].get(backend, {}).get("texture_frames")
                for backend in ("launch", "forward_plus"))
            report["passed"] = report["passed"] and report["same_texture_frames"]
        if args.graph_drag:
            report["same_graph_frames"] = all(
                products["debug"].get(backend, {}).get("graph_frames") and
                products["debug"][backend]["graph_frames"] == products["release"].get(backend, {}).get("graph_frames")
                for backend in ("launch", "forward_plus"))
            report["passed"] = bool(report["passed"] and report["same_graph_frames"])
    (logs / "result.json").write_text(json.dumps(report, indent=2) + "\n")
    for variant, entry in report["products"].items():
        print(f"{variant}: {'passed' if entry.get('passed') else 'failed'}")
    return int(not report["passed"])


if __name__ == "__main__":
    raise SystemExit(main())
