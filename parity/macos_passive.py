#!/usr/bin/env python3
"""Exercise Godot's macOS window and Metal paths without activating the test app."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

from filesystem_editor import kotlin_ledger_balanced, prepare_kotlin_tooltip
from editor_hover_invalidation import prepare_indexed_hover_project
from editor_tooling import compiler_toolchain, prepare_analysis_project

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = Path(__file__).with_name("macos-passive")
PATCHES = tuple(ROOT / "patches/godot-4.8-stable" / name for name in
                ("macos-passive-window.patch", "macos-passive-startup.patch", "resource-preview-wait-trace.patch", "macos-passive-pointer.patch"))
PASSIVE = "GODOT_KOTLIN_PASSIVE_WINDOW"
OBSERVATION = re.compile(
    r"^PASSIVE_OBSERVED activated=false front_unchanged=(true) pointer_unchanged=(true) "
    r"timeout=false child_exit=0$", re.M
)
RUNTIME_CASES = {
    "multimesh": ("api_probe", "API_RESULT failures=0",
                  "MULTIMESH_RENDERER_READBACK transforms=true colors=true custom=true"),
    "video": ("video_stream_virtuals_probe", "VIDEO_STREAM_VIRTUALS_RESULT failures=0",
              "VIDEO_GPU_READBACK frame=0 matches=true", "VIDEO_GPU_READBACK frame=1 matches=true",
              "VIDEO_GPU_CLEAR blank=true"),
    "mouse": ("mouse_probe", "MOUSE_WINDOW display=macOS", "focused=false",
              "MOUSE_CLICK ", "MOUSE_DRAG ", "MOUSE_FRAME ", "MOUSE_RESULT failures=0",
              "PROBE_CLEANUP scene=mouse_probe failures=0"),
    "menu": ("native_menu_probe", "MENU_DISPLAY name=macOS ds_global_menu=true native_menu=true",
             "MENU_RESULT failures=0"),
}
BINARY_TEMPLATE_CASES = ("codeedit-template-binary", "codeedit-template-extension")
TEMPLATE_CASES = ("codeedit-template-call", "codeedit-template-continuation", "codeedit-template-comments",
                  *BINARY_TEMPLATE_CASES)
COMPLETION_CASES = ("codeedit-completion", "codeedit-quoted", "codeedit-string", "codeedit-rich-string", *TEMPLATE_CASES)
EDITOR_CASES = ("preview", "preview-stop", "gutter", "gizmo", "tooltip", "connections", "codeedit-hover", *COMPLETION_CASES, "inspector", "inspector-hover")


def require_dedicated_desktop():
    if os.getenv("GODOT_KOTLIN_DEDICATED_DESKTOP") != "1":
        raise SystemExit("Dedicated graphical session required. No engine launched.")


def passive_observation(output):
    lines = output.splitlines()
    if any(line.lstrip().startswith(("PASSIVE_REFUSED", "PASSIVE_BUSY", "PASSIVE_LAUNCH_ERROR")) for line in lines):
        return None
    records = [line for line in lines if line.lstrip().startswith("PASSIVE_OBSERVED")]
    return OBSERVATION.fullmatch(records[0]) if len(records) == 1 else None


def require_passive_observation(output, name, watcher_exit=0):
    observation = passive_observation(output)
    if watcher_exit or observation is None:
        raise SystemExit(f"{name}: passive window not confirmed (watcher exit {watcher_exit}), stopping the entire matrix")
    return observation


def sha256(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def prepare_binary_template_library(scratch, project, log):
    compiler, env = compiler_toolchain(os.environ)
    build = ROOT / "binding/build"
    model = scratch / "binary-template-build"
    tools = model / "compiler-tools"
    dependencies = tools / "gradle-dependencies"
    dependencies.mkdir(parents=True)
    (model / "classes").symlink_to(build / "classes")
    (tools / "godot-editor-completion.jar").symlink_to(build / "compiler-tools/godot-editor-completion.jar")
    source = scratch / "Widget.kt"
    source.write_text("package completion.fixture\nclass Widget {\n"
                      "    fun binaryFormat(value: Int) = value + 3\n"
                      "    val binaryCount = 4\n"
                      "    private val binarySecret = 7\n}\n"
                      "fun Widget.extraFormat(value: Int) = binaryCount + value\n"
                      "val Widget.extraWeight get() = binaryCount\n")
    library = scratch / "template-fixture.klib"
    with log.open("w") as output:
        subprocess.run([compiler, "-produce", "library", source, "-o", library],
                       env=env, stdout=output, stderr=subprocess.STDOUT, timeout=30, check=True)
    digest = sha256(library)
    destination = f"dep-{digest}.klib"
    library.rename(dependencies / destination)
    (dependencies / "attachments.json").write_text(json.dumps({
        "version": 1, "project": str(project.resolve()), "complete": True,
        "libraries": [{"id": "templatefixture", "klib": destination, "klib_sha256": digest}],
    }) + "\n")
    shutil.copy2(source, log.parent / source.name)
    shutil.copy2(dependencies / "attachments.json", log.parent / "binary-dependency.json")
    return model


def make_preview_project(path):
    addon = path / "addons/passive_preview"
    addon.mkdir(parents=True)
    (path / "project.godot").write_text(
        'config_version=5\n[application]\nconfig/name="Passive GPU preview"\n'
        '[editor_plugins]\nenabled=PackedStringArray("res://addons/passive_preview/plugin.cfg")\n'
    )
    (addon / "plugin.cfg").write_text('[plugin]\nname="Passive GPU preview"\nscript="probe.gd"\n')
    shutil.copyfile(FIXTURES / "preview.gd", addon / "probe.gd")


def run_case(watcher, engine, project, name, environment, log):
    common = ["--path", str(project), "--disable-crash-handler", "--audio-driver", "Dummy",
              "--rendering-method", "mobile", "--rendering-driver", "metal", "--max-fps", "60"]
    shots = log.parent / "inspector-frames" if name == "inspector" else log.parent
    if name in {"preview", "preview-stop"}:
        command = [*common, "--editor", "--single-window", "--quit-after", "2400"]
        markers = ("PASSIVE_PREVIEW_GPU ", "deferred=true initial=true repeat=true same_texture=true mesh_readback=true",
                   "PASSIVE_PREVIEW_RESULT failures=0")
        if name == "preview-stop":
            environment = dict(environment, GODOT_KOTLIN_PREVIEW_WAIT_FILE=str(project.parent / "draw-wait"))
            markers = ("PASSIVE_PREVIEW_DRAW_WAIT", "PASSIVE_PREVIEW_STOP drawing=false pending=true",
                       "PASSIVE_PREVIEW_DRAW_RELEASED")
    elif name == "tooltip":
        command = [*common, "--editor", "--single-window", "--quit-after", "4800"]
        environment = dict(environment, GODOT_KOTLIN_PASSIVE_POINTER="1", GODOT_KOTLIN_TOOLTIP="1",
                           GODOT_KOTLIN_PIPELINE_LOG=str(project.parent / "tooltip-callbacks.log"),
                           GODOT_KOTLIN_SHOT_DIR=str(log.parent))
        markers = ("FILESYSTEM_PARITY_RESULT failures=0 display=macOS cached=1",)
    elif name == "gizmo":
        command = [*common, "--editor", "--single-window", "--quit-after", "2400"]
        environment = dict(environment, GODOT_KOTLIN_EDITOR_PROBE="kgizmodrag",
                           GODOT_KOTLIN_PIPELINE_LOG=str(project.parent / "gizmo-callbacks.log"),
                           GODOT_KOTLIN_SHOT_DIR=str(log.parent))
        markers = ("EDITOR_GIZMO_DRAG_SETUP attached=true", "EDITOR_GIZMO_DRAG_STATE commit=true second=true restored=true",
                   "callbacks=true removed=true balanced=true", "EDITOR_GIZMO_DRAG_RESULT failures=0")
    elif name in ("codeedit-hover", *COMPLETION_CASES):
        command = [*common, "--editor", "--single-window", "--quit-after", "4800"]
        environment = {key: value for key, value in environment.items()
                       if not key.startswith("GODOT_KOTLIN_COMPLETION_")
                       or (name in BINARY_TEMPLATE_CASES and key == "GODOT_KOTLIN_COMPLETION_BUILD_DIR")}
        probe = {"codeedit-hover": "knativehover", "codeedit-completion": "knativecompletion",
                 "codeedit-quoted": "knativequotedcompletion", "codeedit-string": "knativestringcompletion",
                 "codeedit-rich-string": "knativerichstringcompletion",
                 "codeedit-template-call": "knativetemplatecallcompletion",
                 "codeedit-template-continuation": "knativetemplatecontinuationcompletion",
                 "codeedit-template-comments": "knativetemplatecommentscompletion",
                 "codeedit-template-binary": "knativetemplatebinarycompletion",
                 "codeedit-template-extension": "knativetemplateextensioncompletion"}[name]
        environment.update(GODOT_KOTLIN_PASSIVE_POINTER="1", GODOT_KOTLIN_EDITOR_PROBE=probe,
                           GODOT_KOTLIN_COMPLETION_HOST=str(ROOT / "binding/compiler-tools/editor-completion/host.py"),
                           KONAN_DATA_DIR=os.environ.get("KONAN_DATA_DIR", str(Path.home() / ".konan")),
                           GODOT_KOTLIN_SHOT_DIR=str(log.parent))
        if name == "codeedit-hover":
            markers = ("EDITOR_NATIVE_HOVER first=true moved_away=true reopened=true changed=true cleared=true fresh=true unchanged=true",
                       "EDITOR_NATIVE_HOVER_RESULT failures=0")
        elif name == "codeedit-template-comments":
            markers = tuple(f"EDITOR_NATIVE_STRING case={case} offered=true exact=true undone=true"
                            for case in ("bare_nested_comment", "member_line_comment", "safe_call_block_comment")) + tuple(
                f"EDITOR_NATIVE_STRING case={case} refused=true preserved=true"
                for case in ("caret_in_comment", "caret_in_literal", "extra_literal_is_not_trivia")
            ) + ("EDITOR_NATIVE_STRING_RESULT failures=0",)
        elif name == "codeedit-template-continuation":
            markers = tuple(f"EDITOR_NATIVE_STRING case={case} offered=true exact=true undone=true"
                            for case in ("braced_newlines", "member_newline", "safe_call_newline")) + tuple(
                f"EDITOR_NATIVE_STRING case={case} refused=true preserved=true"
                for case in ("raw_text_newline", "unclosed_entry_newline", "invalid_expression_newline")
            ) + ("EDITOR_NATIVE_STRING_RESULT failures=0",)
        elif name == "codeedit-template-extension":
            markers = tuple(f"EDITOR_NATIVE_STRING case={case} offered=true exact=true undone=true"
                            for case in ("stdlib_extension", "alias_extension", "wildcard_extension")) + tuple(
                f"EDITOR_NATIVE_STRING case={case} refused=true preserved=true"
                for case in ("wrong_extension_argument", "extension_not_imported", "extension_prefix_over_budget")
            ) + ("EDITOR_NATIVE_STRING_RESULT failures=0",)
        elif name == "codeedit-template-binary":
            markers = tuple(f"EDITOR_NATIVE_STRING case={case} offered=true exact=true undone=true"
                            for case in ("stdlib_property", "stdlib_call", "dependency_call", "dependency_property")) + tuple(
                f"EDITOR_NATIVE_STRING case={case} refused=true preserved=true"
                for case in ("wrong_binary_argument", "invisible_binary_property", "wrong_binary_receiver")
            ) + ("EDITOR_NATIVE_STRING_RESULT failures=0",)
        elif name == "codeedit-template-call":
            markers = tuple(f"EDITOR_NATIVE_STRING case={case} offered=true exact=true undone=true"
                            for case in ("named_call", "safe_call", "operation")) + tuple(
                f"EDITOR_NATIVE_STRING case={case} refused=true preserved=true"
                for case in ("wrong_argument", "ambiguous", "quoted_text")
            ) + ("EDITOR_NATIVE_STRING_RESULT failures=0",)
        elif name == "codeedit-rich-string":
            markers = tuple(f"EDITOR_NATIVE_STRING case={case} offered=true exact=true undone=true"
                            for case in ("multi", "multi_extra", "multi_raw", "member", "safe_member")) + (
                "EDITOR_NATIVE_STRING case=below_threshold refused=true preserved=true",
                "EDITOR_NATIVE_STRING case=wrong_receiver refused=true preserved=true",
                "EDITOR_NATIVE_STRING_RESULT failures=0",
            )
        elif name == "codeedit-string":
            markers = tuple(f"EDITOR_NATIVE_STRING case={case} offered=true exact=true undone=true"
                            for case in ("open_enter", "open_replace", "closed", "braced", "raw", "raw_braced")) + (
                "EDITOR_NATIVE_STRING case=literal refused=true preserved=true",
                "EDITOR_NATIVE_STRING case=escaped refused=true preserved=true",
                "EDITOR_NATIVE_STRING case=raw_unclosed refused=true preserved=true",
                "EDITOR_NATIVE_STRING case=braced_expression refused=true preserved=true",
                "EDITOR_NATIVE_STRING_RESULT failures=0",
            )
        elif name == "codeedit-quoted":
            supported = b"supports_single_line_completion_edits" in engine.read_bytes()
            mode = "range" if supported else "legacy"
            markers = (f"EDITOR_NATIVE_QUOTED mode={mode} refused=true preserved=true",
                       "EDITOR_NATIVE_QUOTED_RESULT failures=0")
            if supported:
                markers += tuple(f"EDITOR_NATIVE_QUOTED case={case} offered=true exact=true undone=true"
                                 for case in ("call_enter", "call_replace", "annotation"))
        else:
            markers = ("EDITOR_NATIVE_COMPLETION focus=true opened=true initial_index=0 keyboard_selection=true "
                       "accepted=true undo=true escaped=true preserved=true replaced=true replacement_undo=true",
                       "EDITOR_NATIVE_COMPLETION_RESULT failures=0")
    elif name == "inspector-hover":
        command = [*common, "--editor", "--quit-after", "4800"]
        shots.mkdir(exist_ok=True)
        environment = dict(environment, GODOT_KOTLIN_PASSIVE_POINTER="1",
                           GODOT_KOTLIN_EDITOR_PROBE="native-inspector-hover", GODOT_KOTLIN_SHOT_DIR=str(shots))
        markers = ("EDITOR_INSPECTOR_HOVER shown=true native=true first_current=true refreshed=true first_removed=true "
                   "second_current=true reopened=true cleared=true empty=true", "EDITOR_GUI_RESULT failures=0")
    elif name in {"connections", "inspector"}:
        command = [*common, "--editor", "--quit-after", "4800"]
        shots.mkdir(exist_ok=True)
        probe = "native-connections" if name == "connections" else "gui"
        environment = dict(environment, GODOT_KOTLIN_PASSIVE_POINTER="1", GODOT_KOTLIN_EDITOR_PROBE=probe,
                           GODOT_KOTLIN_SHOT_DIR=str(shots))
        markers = ("EDITOR_NATIVE_CONNECTIONS dialog_native=true focused=false",
                   "EDITOR_NATIVE_CONNECTIONS picker_native=true focused=false", "EDITOR_GUI_RESULT failures=0")
        if name == "inspector":
            markers += ("EDITOR_NATIVE_INSPECTOR resource_menu_native=true focused=false",
                        "EDITOR_NATIVE_INSPECTOR node_dialog_native=true focused=false")
    elif name == "gutter":
        command = [*common, "--editor", "--single-window", "--quit-after", "10200"]
        environment = dict(environment, GODOT_KOTLIN_EDITOR_PROBE="kgutterbreak",
                           GODOT_KOTLIN_SHOT_DIR=str(log.parent))
        markers = ("EDITOR_BREAKPOINT_GUTTER setup display=macOS", "EDITOR_BREAKPOINT_GUTTER stale=[]",
                   "EDITOR_BREAKPOINT_GUTTER_CLEARED marks=[] panel=[]", "EDITOR_BREAKPOINT_GUTTER_RESULT failures=0")
    else:
        scene, *markers = RUNTIME_CASES[name]
        command = [*common, "--resolution", "960x540", "--quit-after", "3000", f"res://scene/{scene}.tscn"]
        if name in {"multimesh", "video"}:
            command += ["--", "--require-rendering-device"]
        elif name == "mouse":
            environment = dict(environment, GODOT_KOTLIN_PASSIVE_POINTER="1")
            command += ["--", "--probe=mouse_probe"]
    timeout = 180 if name == "gutter" else 80
    with log.open("w") as output:
        result = subprocess.run([str(watcher), str(timeout), str(engine), *command],
                                stdout=output, stderr=subprocess.STDOUT, env=environment, timeout=timeout + 10)
    output = log.read_text(errors="replace")
    observed = require_passive_observation(output, name, result.returncode)
    missing = [marker for marker in markers if marker not in output]
    runtime = None
    if name == "mouse" and not re.search(r"^MOUSE_DRAG source=drag=1 .*dropped=payload@20,30->50,40$", output, re.M):
        missing.append("exact drop in target Control coordinates")
    if name == "menu" and sorted(re.findall(r"^MENU_CASE (\w+)", output, re.M)) != [
        "ds_item", "ds_key", "nm_close", "nm_item", "nm_key", "nm_open"
    ]:
        missing.append("all six native menu callbacks")
    if name == "gutter":
        clicks = re.findall(r"^EDITOR_BREAKPOINT_GUTTER_CLICK .*detail=ok$", output, re.M)
        stops = re.findall(r"^EDITOR_BREAKPOINT_GUTTER_STOP .*detail=ok$", output, re.M)
        frame = log.parent / "editor-breakpoint-gutter.png"
        if len(clicks) != 6 or len(stops) != 5 or not frame.is_file() or frame.stat().st_size < 20000:
            missing.append("six gutter clicks, five Kotlin stops and the editor frame")
    if name == "gizmo":
        frame = log.parent / "editor-gizmo-drag.png"
        if not frame.is_file() or frame.stat().st_size < 20000:
            missing.append("the Metal editor frame after handle cancellation")
    if name == "codeedit-completion":
        range_marker = "interior_refused=false interior_applied=true" if b"supports_single_line_completion_edits" in engine.read_bytes() \
            else "interior_refused=true interior_applied=false"
        if range_marker not in output:
            missing.append("the engine-specific interior completion result")
    if name in ("codeedit-hover", "codeedit-completion", "codeedit-string", "codeedit-rich-string", *TEMPLATE_CASES) or (
            name == "codeedit-quoted" and b"supports_single_line_completion_edits" in engine.read_bytes()):
        frame = log.parent / f"editor-{name}.png"
        if not frame.is_file() or frame.stat().st_size < 20000:
            missing.append("the CodeEdit render")
    if name == "tooltip":
        frame = log.parent / "editor-filesystem-tooltip.png"
        if (output.count("FILESYSTEM_TOOLTIP round=") != 2 or output.count("FILESYSTEM_KOTLIN_TOOLTIP round=") != 2
                or not kotlin_ledger_balanced(output) or not frame.is_file() or frame.stat().st_size < 20000):
            missing.append("both tooltip lifecycles and the rendered Kotlin tooltip")
    if observed is None or observed.groups() != ("true", "true"):
        missing.append("unchanged desktop focus and pointer")
    if name == "inspector-hover":
        frames = [shots / filename for filename in ("inspector-hover-first.png", "inspector-hover-next.png")]
        if any(not frame.is_file() or frame.stat().st_size < 1000 for frame in frames):
            missing.append("both native resource tooltip frames")
        elif sha256(frames[0]) == sha256(frames[1]):
            missing.append("resource tooltip pixels changed after replacement")
    if name in {"connections", "inspector"}:
        scene = project / "scene/editor_gui.tscn"
        expected = '[connection signal="kotlin_damaged" from="Player" to="Holder" method="kotlin_hit"]'
        if not scene.is_file() or expected not in scene.read_text():
            missing.append("the native-dialog connection persisted in its scene")
        frame = shots / "editor-gui-connect.png"
        if not frame.is_file() or frame.stat().st_size < 3000:
            missing.append("the native ConnectDialog frame")
        if name == "inspector":
            for filename in ("editor-gui-picker.png", "editor-gui-node-picker.png"):
                frame = shots / filename
                if not frame.is_file() or frame.stat().st_size < 3000:
                    missing.append(filename)
        if result.returncode == 0 and not missing:
            saved_scene = log.with_name(f"{name}-saved.tscn")
            shutil.copy2(scene, saved_scene)
            runtime_log = log.with_name(f"{name}-runtime.log")
            official_engine = ROOT / "tools/Godot.app/Contents/MacOS/Godot"
            runtime_command = [str(official_engine), "--headless", "--path", str(project),
                               "--disable-crash-handler", "res://scene/editor_gui_run.tscn"]
            if name == "connections":
                runtime_command += ["--", "--connections-only"]
            with runtime_log.open("w") as stream:
                runtime_run = subprocess.run(runtime_command, stdout=stream, stderr=subprocess.STDOUT,
                                             env=environment, timeout=60)
            runtime_output = runtime_log.read_text(errors="replace")
            runtime = {"argv": runtime_command, "exit": runtime_run.returncode, "log": runtime_log.name,
                       "scene": saved_scene.name, "scene_sha256": sha256(saved_scene)}
            if (runtime_run.returncode != 0 or "hits=5 calls=1" not in runtime_output
                    or "EDITOR_GUI_RUN_RESULT failures=0" not in runtime_output
                    or re.search(r"ERROR:|Leaked instance|ObjectDB instances (?:were )?leaked", runtime_output)):
                missing.append("the saved editor scene passes its Kotlin assertions in the official engine")
    metal = bool(re.search(r"^Metal .*", output, re.M))
    if name == "preview-stop" and not missing:
        if [output.index(marker) for marker in markers] != sorted(output.index(marker) for marker in markers):
            missing.append("wait released only after the stop request")
    if name == "multimesh" and "_multimesh_re_create_aabb" in output:
        missing.append("valid backing meshes for renderer readback and teardown")
    passed = (result.returncode == 0 and observed is not None and metal and not missing
              and not re.search(r"SCRIPT ERROR:|Leaked instance|ObjectDB instances (?:were )?leaked", output)
              and (name == "multimesh" or "ERROR:" not in output))
    return {"passed": passed, "exit": result.returncode, "log": log.name,
            "argv": command, "metal": metal, "missing": missing,
            **({"runtime": runtime} if runtime is not None else {}),
            "front_unchanged": observed[1] == "true" if observed else None,
            "pointer_unchanged": observed[2] == "true" if observed else None}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", required=True, type=Path)
    parser.add_argument("--logs", required=True, type=Path)
    parser.add_argument("--case", action="append", choices=[*RUNTIME_CASES, *EDITOR_CASES])
    args = parser.parse_args()
    require_dedicated_desktop()
    engine = args.engine.resolve(strict=True)
    lock = json.loads((ROOT / "tools.lock.json").read_text())
    version = subprocess.check_output([str(engine), "--headless", "--version"], text=True).strip()
    expected = lock["godot_release"].replace("-", ".") + ".kotlin_passive." + lock["engine_commit"][:9]
    image = engine.read_bytes()
    # The wait trace is only used by the forced shutdown test. A production
    # preview profile can run normal preview and tooltip cases without that hook.
    required = [PASSIVE.encode(), b"GODOT_KOTLIN_PASSIVE_STARTUP_V1 accessory inactive", b"GODOT_KOTLIN_PASSIVE_POINTER",
                b"GODOT_KOTLIN_PASSIVE_PRESENT_V2 refused", b"GODOT_KOTLIN_PASSIVE_ALERT_V2",
                b"GODOT_KOTLIN_PASSIVE_KEY_V2 refused"]
    if not args.case or "preview-stop" in args.case:
        required.append(b"GODOT_KOTLIN_PREVIEW_WAIT_FILE")
    patches = [patch for patch in PATCHES if patch.name != "resource-preview-wait-trace.patch"
               or b"GODOT_KOTLIN_PREVIEW_WAIT_FILE" in image]
    missing = [marker.decode() for marker in required if marker not in image]
    if missing:
        raise SystemExit(f"Missing required engine markers: {', '.join(missing)}")
    if version != expected:
        raise SystemExit(f"Expected passive engine {expected}, found {version}")
    args.logs.mkdir(parents=True, exist_ok=True)
    report = {"engine": version, "engine_sha256": sha256(engine), "patch_sha256": {patch.name: sha256(patch) for patch in patches},
              "base": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
              "cases": {}}
    with tempfile.TemporaryDirectory(prefix="godot-passive-") as temporary:
        scratch = Path(temporary)
        watcher = scratch / "watch"
        subprocess.run(["xcrun", "swiftc", "-module-cache-path", str(scratch / "swift-cache"),
                        str(FIXTURES / "watch.swift"), "-o", str(watcher)], check=True)
        project = scratch / "runtime"
        subprocess.run(["cp", "-cR", str(ROOT / "test-project"), str(project)], check=True)
        editor_cache = project / ".godot/editor"
        if editor_cache.exists():
            shutil.rmtree(editor_cache)
        # The Inspector refresh probe requires its own optional engine patch.
        selected = args.case or [*RUNTIME_CASES, *(name for name in EDITOR_CASES if name != "inspector-hover")]
        gizmo_project = scratch / "gizmo-project"
        if "gizmo" in selected:
            subprocess.run(["cp", "-cR", str(project), str(gizmo_project)], check=True)
            addon = gizmo_project / "addons/kotlin_gizmo_plugin"
            addon.mkdir()
            (addon / "plugin.cfg").write_text(
                '[plugin]\nname="Kotlin Gizmo Probe"\nscript="../../scripts/kotlin_gizmo_host.kt"\n'
            )
            scene = gizmo_project / "gizmo/gizmo_scene.tscn"
            scene.parent.mkdir()
            scene.write_text('[gd_scene format=3]\n\n[node name="GizmoRoot" type="Node3D"]\n')
            settings = gizmo_project / "project.godot"
            config, replaced = re.subn(r"(?m)^run/main_scene=.*$", 'run/main_scene="res://gizmo/gizmo_scene.tscn"',
                                       settings.read_text())
            if replaced != 1:
                raise RuntimeError("Cannot set the Gizmo fixture's startup scene")
            settings.write_text(config)
        source_mirror = scratch / "binding/src/scripts/kotlin"
        source_mirror.mkdir(parents=True)
        shutil.copy2(project / "scripts/break_store.kt", source_mirror)
        preview = scratch / "preview"
        make_preview_project(preview)
        tooltip_project = scratch / "tooltip"
        if "tooltip" in selected:
            subprocess.run(["cp", "-cR", str(project), str(tooltip_project)], check=True)
            prepare_kotlin_tooltip(tooltip_project)
        hover_project = scratch / "codeedit-hover"
        if "codeedit-hover" in selected:
            prepare_indexed_hover_project(hover_project)
        completion_project = scratch / "codeedit-completion"
        if set(COMPLETION_CASES).intersection(selected):
            prepare_analysis_project(completion_project)
            (completion_project / "scripts/CompletionMembers.kt").write_text(
                "package sdk.editor.completion\n"
                "class CompletionReceiver { val windowChoiceAlpha = 1; val windowChoiceBeta = 2 }\n"
                "fun currentReceiver(): CompletionReceiver = TODO()\n"
            )
            (completion_project / "scripts/WindowQuotedLabels.kt").write_text(
                "package audit.labels\n"
                "fun trace(seed: String, `search keys tail`: String, count: Int) = seed + `search keys tail` + count\n"
                "annotation class WindowTag(val `search keys tail`: String)\n"
            )
        case_projects = {"gizmo": gizmo_project, "preview": preview, "preview-stop": preview,
                         "tooltip": tooltip_project, "codeedit-hover": hover_project,
                         **dict.fromkeys(COMPLETION_CASES, completion_project)}
        for name in ("connections", "inspector", "inspector-hover"):
            if name in selected:
                case_projects[name] = scratch / name
                subprocess.run(["cp", "-cR", str(project), str(case_projects[name])], check=True)
                (case_projects[name] / "scene/editor_gui.tscn").unlink(missing_ok=True)
        environment = dict(os.environ, HOME=str(scratch / "home"), **{
            PASSIVE: "1", "GODOT_KOTLIN_TEST_OPENER": str(scratch / "external-opens.log"),
        })
        for name in ("GODOT_KOTLIN_MANUAL_LOADER", "GODOT_KOTLIN_EDITOR_PROBE", "GODOT_KOTLIN_PROBE",
                     "GODOT_KOTLIN_PREVIEW_WAIT_FILE", "GODOT_KOTLIN_PASSIVE_POINTER"):
            environment.pop(name, None)
        Path(environment["HOME"]).mkdir()
        binary_environment = environment
        if set(BINARY_TEMPLATE_CASES).intersection(selected):
            model = prepare_binary_template_library(scratch, completion_project, args.logs / "binary-dependency-build.log")
            binary_environment = dict(environment, GODOT_KOTLIN_COMPLETION_BUILD_DIR=str(model))
        for name in selected:
            case_project = case_projects.get(name, project)
            case_environment = binary_environment if name in BINARY_TEMPLATE_CASES else environment
            entry = run_case(watcher, engine, case_project,
                             name, case_environment, args.logs / f"{name}.log")
            report["cases"][name] = entry
            print(f"{name}: {'passed' if entry['passed'] else 'failed'} ({entry['exit']})", flush=True)
    report["passed"] = all(entry["passed"] for entry in report["cases"].values())
    (args.logs / "results.json").write_text(json.dumps(report, indent=2) + "\n")
    return int(not report["passed"])


if __name__ == "__main__":
    raise SystemExit(main())
