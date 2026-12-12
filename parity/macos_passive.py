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

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = Path(__file__).with_name("macos-passive")
PATCHES = tuple(ROOT / "patches/godot-4.8-stable" / name for name in
                ("macos-passive-window.patch", "resource-preview-wait-trace.patch"))
PASSIVE = "GODOT_KOTLIN_PASSIVE_WINDOW"
OBSERVATION = re.compile(
    r"^PASSIVE_OBSERVED activated=false front_unchanged=(true|false) pointer_unchanged=(true|false) "
    r"timeout=false child_exit=0$", re.M
)
RUNTIME_CASES = {
    "multimesh": ("api_probe", "API_RESULT failures=0",
                  "MULTIMESH_RENDERER_READBACK transforms=true colors=true custom=true"),
    "video": ("video_stream_virtuals_probe", "VIDEO_STREAM_VIRTUALS_RESULT failures=0",
              "VIDEO_GPU_READBACK frame=0 matches=true", "VIDEO_GPU_READBACK frame=1 matches=true"),
    "mouse": ("mouse_probe", "MOUSE_WINDOW display=macOS", "focused=false",
              "MOUSE_CLICK ", "MOUSE_DRAG ", "MOUSE_FRAME ", "MOUSE_RESULT failures=0",
              "PROBE_CLEANUP scene=mouse_probe failures=0"),
    "menu": ("native_menu_probe", "MENU_DISPLAY name=macOS ds_global_menu=true native_menu=true",
             "MENU_RESULT failures=0"),
}
EDITOR_CASES = ("preview", "preview-stop", "gutter", "gizmo")


def sha256(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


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
    if name in {"preview", "preview-stop"}:
        command = [*common, "--editor", "--single-window", "--quit-after", "2400"]
        markers = ("PASSIVE_PREVIEW_GPU ", "deferred=true initial=true repeat=true same_texture=true mesh_readback=true",
                   "PASSIVE_PREVIEW_RESULT failures=0")
        if name == "preview-stop":
            environment = dict(environment, GODOT_KOTLIN_PREVIEW_WAIT_FILE=str(project.parent / "draw-wait"))
            markers = ("PASSIVE_PREVIEW_DRAW_WAIT", "PASSIVE_PREVIEW_STOP drawing=false pending=true",
                       "PASSIVE_PREVIEW_DRAW_RELEASED")
    elif name == "gizmo":
        command = [*common, "--editor", "--single-window", "--quit-after", "2400"]
        environment = dict(environment, GODOT_KOTLIN_EDITOR_PROBE="kgizmodrag",
                           GODOT_KOTLIN_PIPELINE_LOG=str(project.parent / "gizmo-callbacks.log"),
                           GODOT_KOTLIN_SHOT_DIR=str(log.parent))
        markers = ("EDITOR_GIZMO_DRAG_SETUP attached=true", "EDITOR_GIZMO_DRAG_STATE commit=true second=true restored=true",
                   "callbacks=true removed=true balanced=true", "EDITOR_GIZMO_DRAG_RESULT failures=0")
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
            command += ["--", "--probe=mouse_probe"]
    timeout = 180 if name == "gutter" else 80
    with log.open("w") as output:
        result = subprocess.run([str(watcher), str(timeout), str(engine), *command],
                                stdout=output, stderr=subprocess.STDOUT, env=environment, timeout=timeout + 10)
    output = log.read_text(errors="replace")
    observed = OBSERVATION.search(output)
    missing = [marker for marker in markers if marker not in output]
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
            "front_unchanged": observed[1] == "true" if observed else None,
            "pointer_unchanged": observed[2] == "true" if observed else None}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", required=True, type=Path)
    parser.add_argument("--logs", required=True, type=Path)
    parser.add_argument("--case", action="append", choices=[*RUNTIME_CASES, *EDITOR_CASES])
    args = parser.parse_args()
    engine = args.engine.resolve(strict=True)
    lock = json.loads((ROOT / "tools.lock.json").read_text())
    version = subprocess.check_output([str(engine), "--headless", "--version"], text=True).strip()
    expected = lock["godot_release"].replace("-", ".") + ".kotlin_passive." + lock["engine_commit"][:9]
    image = engine.read_bytes()
    if version != expected or any(witness not in image for witness in
                                  (PASSIVE.encode(), b"GODOT_KOTLIN_PREVIEW_WAIT_FILE")):
        raise SystemExit(f"Expected passive engine {expected}, found {version}")
    args.logs.mkdir(parents=True, exist_ok=True)
    report = {"engine": version, "engine_sha256": sha256(engine), "patch_sha256": {patch.name: sha256(patch) for patch in PATCHES},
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
        selected = args.case or [*RUNTIME_CASES, *EDITOR_CASES]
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
        environment = dict(os.environ, HOME=str(scratch / "home"), **{
            PASSIVE: "1", "GODOT_KOTLIN_TEST_OPENER": str(scratch / "external-opens.log"),
        })
        for name in ("GODOT_KOTLIN_MANUAL_LOADER", "GODOT_KOTLIN_EDITOR_PROBE", "GODOT_KOTLIN_PROBE",
                     "GODOT_KOTLIN_PREVIEW_WAIT_FILE"):
            environment.pop(name, None)
        Path(environment["HOME"]).mkdir()
        for name in selected:
            case_project = gizmo_project if name == "gizmo" else preview if name.startswith("preview") else project
            entry = run_case(watcher, engine, case_project,
                             name, environment, args.logs / f"{name}.log")
            report["cases"][name] = entry
            print(f"{name}: {'passed' if entry['passed'] else 'failed'} ({entry['exit']})", flush=True)
    report["passed"] = all(entry["passed"] for entry in report["cases"].values())
    (args.logs / "results.json").write_text(json.dumps(report, indent=2) + "\n")
    return int(not report["passed"])


if __name__ == "__main__":
    raise SystemExit(main())
