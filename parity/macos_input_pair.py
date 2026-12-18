#!/usr/bin/env python3
"""Run the package input driver with matching Kotlin and C# GUI callbacks."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

from mouse_frame import valid_mouse_frame
from macos_launchservices import MENU_TRACE, require_passive_templates, run, stage_input_probe
from macos_passive import FIXTURES, require_dedicated_desktop, require_passive_observation, PASSIVE, ROOT, sha256
from passive_tooltip_matrix import DOTNET, LOCK, SOURCE, stage, version


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("engine", "mono", "official-mono-app", "logs"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--menu-actions", action="store_true")
    args = parser.parse_args()
    require_dedicated_desktop()
    frames_required = {"mouse_probe_frame.png", "export_input.png"}
    if args.menu_actions:
        frames_required.add("export_menu.png")
    logs = args.logs.resolve()
    logs.mkdir(parents=True, exist_ok=False)
    require_passive_templates({"editor": args.engine})
    version(args.mono, LOCK["godot_release"].replace("-", ".") + ".mono.kotlin_passive." + LOCK["engine_commit"][:9])
    mono = args.mono.read_bytes()
    if PASSIVE.encode() not in mono or b"GODOT_KOTLIN_PASSIVE_POINTER" not in mono:
        raise ValueError("Missing passive Mono driver")
    app = args.official_mono_app.resolve()
    if run(["codesign", "--verify", "--deep", "--strict", app], logs / "signature.log")[0]:
        raise ValueError("Invalid Mono SDK application")
    results = {}
    with tempfile.TemporaryDirectory(prefix="input-pair-") as directory:
        scratch = Path(directory).resolve()
        resources = app / "Contents/Resources/GodotSharp"
        source = ROOT / "test-project/scene/mouse_probe.gd"
        projects = stage(scratch, resources, source, "control_virtuals.kt", "ControlVirtuals.cs", "Input")
        home = scratch / "home"
        home.mkdir()
        env = dict(os.environ, HOME=str(home), DOTNET_ROOT=str(DOTNET.parent), DOTNET_CLI_HOME=str(home),
                   DOTNET_CLI_TELEMETRY_OPTOUT="1", DOTNET_GENERATE_ASPNET_CERTIFICATE="false",
                   NUGET_PACKAGES=str(scratch / "packages"), GODOT_KOTLIN_PASSIVE_WINDOW="1",
                   GODOT_KOTLIN_PASSIVE_POINTER="1")
        watcher = scratch / "watch"
        subprocess.run(["xcrun", "swiftc", "-module-cache-path", scratch / "swift-cache",
                        FIXTURES / "watch.swift", "-o", watcher], check=True)
        bundle = scratch / "managed.app/Contents"
        (bundle / "Resources").mkdir(parents=True)
        (bundle / "MacOS").mkdir()
        (bundle / "Resources/GodotSharp").symlink_to(resources, target_is_directory=True)
        shutil.copy2(args.mono, bundle / "MacOS/Godot")
        for language, project in projects.items():
            managed = language == "csharp"
            scenes = project / "scene"
            scenes.mkdir()
            driver = scenes / "mouse_probe.gd"
            (project / "probe.gd").rename(driver)
            stage_input_probe(project, menu=args.menu_actions)
            # The exported Kotlin-only cleanup ledger is checked by macos_launchservices.
            finish = 'preload("res://scene/probe_result.gd").finish(get_tree(), "mouse_probe", failures)'
            if driver.read_text().count(finish) != 1:
                raise ValueError("Unexpected mouse probe cleanup")
            driver.write_text(driver.read_text().replace(finish, 'get_tree().quit(0 if failures == 0 else 1)'))
            (scenes / "mouse.tscn").write_text('[gd_scene format=3]\n[ext_resource type="Script" '
                'path="res://scene/mouse_probe.gd" id="1"]\n[node name="Input" type="Node"]\nscript = ExtResource("1")\n')
            if args.menu_actions:
                menu = scenes / "export_menu.gd"
                kt, cs = "kotlin_tab_menu_tooltip.kt", "TabMenuTooltipReference.cs"
                if managed:
                    menu.write_text(menu.read_text().replace(kt, cs))
                    shutil.copy2(SOURCE / "scripts" / cs, project / "scripts")
                else:
                    shutil.copy2(ROOT / "test-project/scripts" / kt, project / "scripts")
            export = scenes / "export_input.gd"
            for kt, cs in (("kotlin_touch_surface.kt", "TouchSurfaceReference.cs"),
                           ("kotlin_keyboard_focus_routes.kt", "KeyboardFocusRoutesReference.cs")):
                if managed:
                    export.write_text(export.read_text().replace(kt, cs))
                    shutil.copy2(SOURCE / "scripts" / cs, project / "scripts")
                else:
                    shutil.copy2(ROOT / "test-project/scripts" / kt, project / "scripts")
            if managed:
                shutil.copy2(SOURCE / "scripts/KFormat.cs", project / "scripts")
                if run([DOTNET, "build", project / "CSharpReference.csproj"], logs / "build.log", env=env)[0]:
                    raise ValueError("C# build failed")
            for method, backend in (("mobile", "Forward Mobile"), ("forward_plus", "Forward+")):
                name = language + "-" + method
                out = logs / name
                out.mkdir()
                engine = bundle / "MacOS/Godot" if managed else args.engine
                code, output = run([watcher, "25", engine, "--path", project, "--audio-driver", "Dummy",
                                    "--rendering-method", method, "--rendering-driver", "metal",
                                    "--resolution", "960x540", "--disable-crash-handler", "res://scene/mouse.tscn"],
                                   out / "engine.log", env={**env, "HOME": str(out), "CFFIXED_USER_HOME": str(out)})
                window = require_passive_observation(output, method, code)
                rows = [line for line in output.splitlines() if line.startswith(("MOUSE_", "EXPORT_INPUT ", "EXPORT_MENU "))]
                captures = list(out.rglob("mouse_probe_frame.png"))
                frame_ok = len(captures) == 1 and valid_mouse_frame(captures[0], output)
                frames = {f.name: sha256(f) for f in out.rglob("*.png") if f.name in
                          frames_required and f.stat().st_size > 1000}
                ok = bool(frame_ok and not code and window and window.groups() == ("true", "true") and frames.keys() == frames_required
                          and (not args.menu_actions or rows.count(MENU_TRACE) == 1)
                          and f" - {backend} - Using Device" in output and "ERROR:" not in output
                          and "leaked at exit" not in output and "MOUSE_RESULT failures=0" in rows
                          and any(row.startswith("MOUSE_DRAG source=drag=1 ") and
                                  row.endswith("dropped=payload@20,30->50,40") for row in rows)
                          and "EXPORT_INPUT keyboard=true drawn=true down=true drag=true finish=true" in rows)
                results[name] = dict(passed=ok, exit=code, frames=frames, rows=rows)
                print(name, ok, flush=True)
    matched = all(results["kotlin-" + method]["frames"] == results["csharp-" + method]["frames"]
                  for method in ("mobile", "forward_plus"))
    passed = matched and all(row["passed"] for row in results.values())
    (logs / "result.json").write_text(json.dumps(dict(passed=passed, matched=matched, runs=results), indent=2) + "\n")
    return int(not passed)


if __name__ == "__main__":
    raise SystemExit(main())
