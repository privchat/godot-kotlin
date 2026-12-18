#!/usr/bin/env python3
"""Run matching Kotlin and C# GUI probes in passive Metal windows."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

from csharp_reference import DOTNET, LOCK, ROOT, SOURCE, run
from macos_passive import FIXTURES, require_dedicated_desktop, require_passive_observation, PASSIVE, sha256
from macos_video_reference import BAD_OUTPUT, version

def stage(scratch, resources, probe_file, kotlin_fixture, csharp_fixture, control):
    probe = probe_file.read_text()
    projects = {}
    for name, fixture in (("kotlin", kotlin_fixture), ("csharp", csharp_fixture)):
        project = projects[name] = scratch / name
        (project / "scripts").mkdir(parents=True)
        (project / "probe.gd").write_text(probe.replace(kotlin_fixture, fixture))
        (project / "project.godot").write_text(
            f'config_version=5\n[application]\nconfig/name="{control} native tooltip fixture"\n'
            '[display]\nwindow/size/viewport_width=480\nwindow/size/viewport_height=260\n'
            '[gui]\ntimers/tooltip_delay_sec=0.05\n[dotnet]\nproject/assembly_name="CSharpReference"\n')
    kotlin, managed = projects["kotlin"], projects["csharp"]
    shutil.copy2(ROOT / "test-project/scripts" / kotlin_fixture, kotlin / "scripts")
    (kotlin / "addons").mkdir()
    subprocess.run(["cp", "-cR", ROOT / "test-project/addons/godot-kotlin", kotlin / "addons/godot-kotlin"], check=True)
    (kotlin / ".godot").mkdir()
    (kotlin / ".godot/extension_list.cfg").write_text("res://addons/godot-kotlin/godot_kotlin.gdextension\n")
    shutil.copy2(SOURCE / "scripts" / csharp_fixture, managed / "scripts")
    shutil.copy2(SOURCE / "CSharpReference.csproj", managed)
    packages = resources / "Tools/nupkgs"
    (managed / "NuGet.Config").write_text('<configuration><packageSources><clear />'
                                        f'<add key="GodotSharp" value="{packages.as_uri()}" />'
                                        '</packageSources></configuration>\n')
    return projects


def frame_matches(images, frames, groups=None):
    """Require identical hashes within each visual state and distinct hashes across states."""
    if set(images) != frames:
        return False
    if groups is None:
        return len(set(images.values())) == len(images)
    if set(groups) != frames:
        return False
    by_state = {}
    for name, digest in images.items():
        if by_state.setdefault(groups[name], digest) != digest:
            return False
    return len(set(by_state.values())) == len(by_state)


def qualify(probe_file, *, control, kotlin_fixture, csharp_fixture, marker, before, after, screenshots,
            before_screenshots=frozenset({"initial.png"}), before_diagnostics=(), official_traces=None, helpers=(),
            script_pairs=(), managed_helpers=(), compare_threads=False, official_stale=False, frame_groups=None,
            official_only=False, official_check=None, native_check=None, official_args=(), mapped_touch=False):
    if mapped_touch:
        if marker not in ("TOUCH_PAIR", "RESIZE_UI") or not compare_threads:
            raise ValueError("Touch mapping requires the two-thread touch matrix")
        mapping = ROOT / "examples/touch/stretch_touch.gd"
        helpers = (*helpers, mapping)
        official_args = (*official_args, "--mapped")
    parser = argparse.ArgumentParser(description=f"Compare {control} before and after in passive Metal windows")
    if official_only and official_traces is None:
        raise ValueError("Headless control requires official traces")
    options = ("engine", "mono") if compare_threads else ("before", "before-mono", "after", "after-mono")
    if official_only:
        options = ()
    for name in (*options, "official-mono-app", "logs"):
        parser.add_argument("--" + name, type=Path, required=True)
    if compare_threads:
        parser.add_argument("--compatibility", action="store_true", help="Also compare OpenGL on both render threads")
    args = parser.parse_args()
    if not official_only:
        require_dedicated_desktop()
    renderers = {"mobile": "Forward Mobile", "forward_plus": "Forward+"}
    if compare_threads and args.compatibility:
        renderers["gl_compatibility"] = "Compatibility"
    logs = args.logs.resolve()
    logs.mkdir(parents=True, exist_ok=False)
    profiles = ("safe", "separate") if compare_threads else ("before", "after")
    binaries = {}
    for profile in (() if official_only else profiles):
        binaries[profile + "-kotlin"] = (args.engine if compare_threads else getattr(args, profile)).resolve()
        binaries[profile + "-csharp"] = (args.mono if compare_threads else getattr(args, profile + "_mono")).resolve()
    release = LOCK["godot_release"].replace("-", ".")
    for name, binary in binaries.items():
        suffix = "mono.kotlin_passive" if name.endswith("csharp") else "kotlin_passive"
        version(binary, f"{release}.{suffix}.{LOCK['engine_commit'][:9]}")
        binary_data = binary.read_bytes()
        if PASSIVE.encode() not in binary_data or b"GODOT_KOTLIN_PASSIVE_POINTER" not in binary_data:
            raise SystemExit(f"{binary} lacks passive native input")
    app = args.official_mono_app.resolve()
    code, _, _ = run(["codesign", "--verify", "--deep", "--strict", app], logs / "sdk-signature.log")
    if code != 0:
        raise SystemExit("Official .NET SDK app signature check failed")
    runs = {}
    with tempfile.TemporaryDirectory(prefix=f"godot-{control.lower()}-tooltip-") as directory:
        scratch = Path(directory)
        resources = app / "Contents/Resources/GodotSharp"
        projects = stage(scratch, resources, probe_file, kotlin_fixture, csharp_fixture, control)
        for kt, cs in script_pairs:
            shutil.copy2(ROOT / "test-project/scripts" / kt, projects["kotlin"] / "scripts")
            shutil.copy2(SOURCE / "scripts" / cs, projects["csharp"] / "scripts")
            driver = projects["csharp"] / "probe.gd"
            driver.write_text(driver.read_text().replace(kt, cs))
        for cs in managed_helpers:
            shutil.copy2(SOURCE / "scripts" / cs, projects["csharp"] / "scripts")
        for helper in helpers:
            for project in projects.values():
                shutil.copy2(helper, project / helper.name)
        home = scratch / "home"
        home.mkdir()
        env = dict(os.environ, HOME=str(home), DOTNET_CLI_HOME=str(home), DOTNET_ROOT=str(DOTNET.parent),
                   DOTNET_CLI_TELEMETRY_OPTOUT="1", DOTNET_NOLOGO="1",
                   DOTNET_GENERATE_ASPNET_CERTIFICATE="false",
                   NUGET_PACKAGES=str(scratch / "packages"), GODOT_KOTLIN_PASSIVE_WINDOW="1",
                   GODOT_KOTLIN_PASSIVE_POINTER="1")
        code, _, _ = run([DOTNET, "build"], logs / "managed-build.log", cwd=projects["csharp"], env=env, timeout=120)
        if code != 0:
            raise SystemExit(f"C# {control} fixture failed to build")
        official = {}
        if official_traces is not None:
            ordinary = ROOT / "tools/Godot.app"
            code, _, _ = run(["codesign", "--verify", "--deep", "--strict", ordinary], logs / "ordinary-signature.log")
            if code:
                raise SystemExit("Official ordinary app signature check failed")
            for language, package in (("kotlin", ordinary), ("csharp", app)):
                engine = package / "Contents/MacOS/Godot"
                suffix = "mono.official" if language == "csharp" else "official"
                version(engine, f"{release}.{suffix}.{LOCK['engine_commit'][:9]}")
                command = [engine, "--headless", "--path", projects[language], "--script", "res://probe.gd",
                           *([] if compare_threads and not official_stale else ["--", "--expect-stale"])]
                if official_args:
                    if "--" not in command:
                        command.append("--")
                    command.extend(official_args)
                code, output, _ = run(command, logs / f"official-{language}.log", env=env, timeout=40)
                traces = [row for row in output.splitlines() if row.startswith((marker + " ", marker + "_"))]
                errors = [line for line in output.splitlines() if BAD_OUTPUT.search(line)]
                ok = code == 0 and not errors and traces == [*official_traces, f"{marker}_RESULT passed=true released=true"]
                if ok and official_check:
                    official_check(output, stock=True, kotlin=language == "kotlin")
                official[language] = {"passed": ok, "exit": code, "sha256": sha256(engine),
                                      "trace": traces, "diagnostics": errors}
                print(f"official-{language}: {'passed' if ok else 'failed'} ({code})", flush=True)
            if official_only or (official_check and not all(item["passed"] for item in official.values())):
                passed = all(item["passed"] for item in official.values())
                (logs / "official.json").write_text(json.dumps({
                    "official_headless": official, "native_run": False,
                    "engine_commit": LOCK["engine_commit"],
                }, indent=2) + "\n")
                return int(not passed)
        if compare_threads:
            env["GODOT_KOTLIN_WAIT_QUIET"] = "1"
        watcher = scratch / "watch"
        subprocess.run(["xcrun", "swiftc", "-module-cache-path", scratch / "swift-cache",
                        FIXTURES / "watch.swift", "-o", watcher], check=True)

        for kind, binary in binaries.items():
            build, language = kind.split("-")
            original = build == "before"
            if language == "csharp":
                mono = scratch / f"{build}.app/Contents"
                (mono / "MacOS").mkdir(parents=True)
                (mono / "Resources").mkdir()
                (mono / "Resources/GodotSharp").symlink_to(resources, target_is_directory=True)
                shutil.copy2(binary, mono / "MacOS/Godot")
                binary = mono / "MacOS/Godot"
            for method, renderer in renderers.items():
                gl = method == "gl_compatibility"
                driver = "opengl3" if gl else "metal"
                device = "OpenGL API " if gl else "Metal "
                name = f"{kind}-{method}"
                output_folder = logs / name
                output_folder.mkdir()
                command = [watcher, "30", binary, "--path", projects[language], "--disable-crash-handler",
                           "--rendering-method", method, "--rendering-driver", driver, "--audio-driver", "Dummy",
                           "--script", "res://probe.gd"]
                if compare_threads:
                    command.extend(("--render-thread", build))
                if mapped_touch:
                    command.extend(("--", "--mapped"))
                if original:
                    command.extend(("--", "--expect-stale"))
                code, output, _ = run(command, output_folder / "engine.log",
                                      env={**env, f"{marker}_LOGS": str(output_folder)}, timeout=70 if compare_threads else 40)
                window = require_passive_observation(output, name, code)
                traces = [row for row in output.splitlines() if row.startswith((marker + " ", marker + "_"))]
                expected = before if original else after
                frames = before_screenshots if original else screenshots
                errors = [line for line in output.splitlines() if BAD_OUTPUT.search(line)]
                expected_errors = list(before_diagnostics) if original else []
                images = {image.name: sha256(image) for image in output_folder.glob("*.png") if image.stat().st_size > 256}
                valid = bool(code == 0 and window
                              and any(line.startswith(device) and f" - {renderer} - Using Device" in line for line in output.splitlines())
                              and errors == expected_errors
                              and traces == [*expected, f"{marker}_RESULT passed=true released=true"]
                              and frame_matches(images, frames, None if original else frame_groups))
                if valid and marker in ("TOUCH_PAIR", "RESIZE_UI"):
                    from PIL import Image
                    from touch_pixels import check
                    for file in frames:
                        with Image.open(output_folder / file) as image:
                            check(image, marker, Path(file).stem, mapped_touch, gl)
                if valid and native_check:
                    native_check(output, output_folder, kotlin=language == "kotlin")
                passed = valid and window.groups() == ("true", "true")
                runs[name] = {"passed": passed, "exit": code, "trace": traces,
                              "window": window[0] if window else None, "screenshots": images, "diagnostics": errors}
                print(f"{name}: {'passed' if passed else 'failed'} ({code})", flush=True)
        binding = projects["kotlin"] / "addons/godot-kotlin/bin/debug/libgodot_kotlin_binding.dylib"
        binding_hash = sha256(binding)

    matched = all(runs[f"{build}-kotlin-{method}"]["screenshots"] == runs[f"{build}-csharp-{method}"]["screenshots"]
                  for build in profiles for method in renderers)
    passed = matched and all(result["passed"] for result in (*runs.values(), *official.values()))
    report = {"passed": passed, "same_language_frames": matched, "engine_commit": LOCK["engine_commit"],
              "binaries": {name: sha256(binary) for name, binary in binaries.items()},
              "kotlin_dylib_sha256": binding_hash, "runs": runs}
    if mapped_touch:
        report["touch_mapping_sha256"] = sha256(mapping)
    if compare_threads and args.compatibility:
        report["compatibility"] = True
    if official:
        report["official_headless"] = official
    (logs / "result.json").write_text(json.dumps(report, indent=2) + "\n")
    if mapped_touch and passed:
        from zipfile import ZipFile, ZIP_DEFLATED
        with ZipFile(logs / "evidence.zip", "x", compression=ZIP_DEFLATED) as archive:
            for path in [logs / "result.json", *logs.glob("*/*.png"), *logs.glob("*/*.log"), *logs.glob("*.log")]:
                archive.write(path, path.relative_to(logs))
    return int(not passed)
