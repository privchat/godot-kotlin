#!/usr/bin/env python3
"""Compare the real Metal Movie Maker path with native and managed script writers."""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from csharp_reference import DOTNET, LOCK, ROOT, SOURCE, prefixed, run
from macos_passive import FIXTURES, require_dedicated_desktop, require_passive_observation, PASSIVE, sha256
from macos_video_reference import version

DRIVER = Path(__file__).resolve().parent
CAPTURE = ("SCRIPT_CAPTURE_BEGIN ", "SCRIPT_CAPTURE_FRAME ", "SCRIPT_CAPTURE_END ")
FRAME = re.compile(r"SCRIPT_CAPTURE_FRAME index=(\d+) width=160 height=90 samples=3200 color=(red|green) saved=true")
REFUSED = "Can't find movie writer for file type, aborting:"


def stage(folder, packages, managed):
    folder.mkdir()
    for name in ("game.gd", "game.tscn", "project.godot"):
        shutil.copy2(DRIVER / name, folder)
    scripts = folder / "scripts"
    scripts.mkdir()
    read_script = (DRIVER / "register.gd").read_text()
    if managed:
        shutil.copy2(SOURCE / "scripts/MovieCaptureReference.cs", scripts)
        shutil.copy2(SOURCE / "CSharpReference.csproj", folder)
        read_script = read_script.replace("kotlin_movie_capture.kt", "MovieCaptureReference.cs")
        (folder / "NuGet.Config").write_text(
            '<configuration><packageSources><clear />'
            f'<add key="GodotSharp" value="{packages.as_uri()}" /></packageSources></configuration>\n')
    else:
        shutil.copy2(ROOT / "test-project/scripts/kotlin_movie_capture.kt", scripts)
        (folder / "addons").mkdir()
        subprocess.run(["cp", "-cR", ROOT / "test-project/addons/godot-kotlin", folder / "addons/godot-kotlin"],
                       check=True)
        (folder / ".godot").mkdir()
        (folder / ".godot/extension_list.cfg").write_text("res://addons/godot-kotlin/godot_kotlin.gdextension\n")
    (folder / "register.gd").write_text(read_script)


def inspect(output, exit_code, target, purpose):
    observation = require_passive_observation(output, purpose, exit_code)
    trace = [row for row in output.splitlines() if row.startswith(CAPTURE)]
    diagnostics = re.findall(r"^.*(?:ERROR:|Leaked instance|leaked at exit).*$", output, re.I | re.M)
    accepted_errors = [row for row in diagnostics if REFUSED not in row]
    clean = (exit_code == 0 and observation is not None and observation.groups() == ("true", "true")
             and bool(prefixed(output, "Metal ")) and not accepted_errors)
    images = sorted(target.parent.glob(f"{target.name}.*.png"))
    raw_frames = prefixed(output, "SCRIPT_CAPTURE_FRAME ")
    frames = [match for row in raw_frames if (match := FRAME.fullmatch(row))]
    registration = prefixed(output, "SCRIPT_CAPTURE_REGISTER ")
    release = prefixed(output, "SCRIPT_CAPTURE_RELEASED ")
    discarded = "SCRIPT_CAPTURE_DISCARDED true" in output
    begin = "SCRIPT_CAPTURE_BEGIN width=160 height=90 fps=30"
    end = "SCRIPT_CAPTURE_END frames=4 audible=true valid=true written=true"
    handles = prefixed(output, "SCRIPT_CAPTURE_HANDLES ")
    summary = None
    if purpose == "record":
        summary = target.read_text() if target.is_file() else None
        counters = [int(match[1]) for match in frames]
        colors = [match[2] for match in frames]
        passed = (clean and not diagnostics and len(frames) == len(raw_frames) == len(images) == 4
                  and counters == list(range(4)) and colors == ["red", "green", "red", "green"]
                  and registration == ["SCRIPT_CAPTURE_REGISTER path_available=true"]
                  and release == ["SCRIPT_CAPTURE_RELEASED true"] and not discarded
                  and handles == ["SCRIPT_CAPTURE_HANDLES matched=true"]
                  and prefixed(output, "SCRIPT_CAPTURE_BEGIN ") == [begin]
                  and prefixed(output, "SCRIPT_CAPTURE_END ") == [end]
                  and output.index(registration[0]) < output.index(handles[0]) < output.index(begin)
                  and output.index(end) < output.index(release[0])
                  and summary == "frames=4 audible=true valid=true")
    elif purpose == "discard-active":
        passed = (clean and not diagnostics and not target.exists() and not release
                  and registration == ["SCRIPT_CAPTURE_REGISTER path_available=true"]
                  and len(raw_frames) == len(frames) == len(images) == 2
                  and trace[0] == begin and not prefixed(output, "SCRIPT_CAPTURE_END ")
                  and "SCRIPT_CAPTURE_ACTIVE_DISCARDED true" in output)
    elif purpose == "builtin":
        binary = target.read_bytes() if target.is_file() else b""
        passed = (clean and not diagnostics and not trace and release == ["SCRIPT_CAPTURE_RELEASED true"]
                  and len(binary) > 1024 and binary[:4] == b"RIFF" and binary[8:12] == b"AVI ")
    else:
        registered_path = "true" if purpose == "discard" else "false"
        passed = (clean and len(diagnostics) == 1 and REFUSED in diagnostics[0] and not target.exists()
                  and not images and not trace and registration == [f"SCRIPT_CAPTURE_REGISTER path_available={registered_path}"]
                  and (discarded and not release and output.index(diagnostics[0]) > output.index("SCRIPT_CAPTURE_DISCARDED true")
                       if purpose == "discard" else release == ["SCRIPT_CAPTURE_RELEASED true"]
                       and output.index(diagnostics[0]) < output.index(registration[0])))
    return {"passed": bool(passed), "exit": exit_code, "purpose": purpose, "trace": trace,
            "diagnostics": diagnostics, "summary": summary, "artifact_sha256": sha256(target) if target.is_file() else None,
            "frames": {image.name: sha256(image) for image in images},
            "window": observation[0] if observation else None}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stock-engine", required=True, type=Path)
    parser.add_argument("--stock-mono", required=True, type=Path)
    parser.add_argument("--engine", required=True, type=Path)
    parser.add_argument("--mono-engine", required=True, type=Path)
    parser.add_argument("--official-mono-app", required=True, type=Path)
    parser.add_argument("--logs", required=True, type=Path)
    args = parser.parse_args()
    require_dedicated_desktop()
    logs = args.logs.resolve()
    logs.mkdir(parents=True, exist_ok=False)
    binaries = {"stock_kotlin": args.stock_engine.resolve(), "stock_csharp": args.stock_mono.resolve(),
                "fixed_kotlin": args.engine.resolve(), "fixed_csharp": args.mono_engine.resolve()}
    release = LOCK["godot_release"].replace("-", ".")
    commit = LOCK["engine_commit"][:9]
    for name, binary in binaries.items():
        suffix = "mono.kotlin_passive" if name.endswith("csharp") else "kotlin_passive"
        version(binary, f"{release}.{suffix}.{commit}")
        if PASSIVE.encode() not in binary.read_bytes():
            raise SystemExit("All four engines must support passive windows")
    app = args.official_mono_app.resolve()
    code, _, _ = run(["codesign", "--verify", "--deep", "--strict", app], logs / "official-sdk-signature.log")
    if code:
        raise SystemExit("Official .NET SDK app signature check failed")
    with tempfile.TemporaryDirectory(prefix="godot-script-capture-") as directory:
        scratch = Path(directory)
        resources = app / "Contents/Resources/GodotSharp"
        watcher = scratch / "watch"
        subprocess.run(["xcrun", "swiftc", "-module-cache-path", scratch / "swift-cache",
                        FIXTURES / "watch.swift", "-o", watcher], check=True)
        home = scratch / "home"
        home.mkdir()
        env = dict(os.environ, HOME=str(home), DOTNET_CLI_HOME=str(home), DOTNET_ROOT=str(DOTNET.parent),
                   DOTNET_CLI_TELEMETRY_OPTOUT="1", DOTNET_NOLOGO="1",
                   NUGET_PACKAGES=str(scratch / "packages"), **{PASSIVE: "1"})
        projects = {language: scratch / language for language in ("kotlin", "csharp")}
        for language, project in projects.items():
            stage(project, resources / "Tools/nupkgs", language == "csharp")
        code, _, _ = run([DOTNET, "build"], logs / "managed-build.log", cwd=projects["csharp"], env=env, timeout=120)
        if code:
            raise SystemExit("The C# capture fixture failed to build")
        results = {}
        cases = {"stock_kotlin": ("stock_kotlin", "stock"), "stock_csharp": ("stock_csharp", "stock"),
                 "fixed_kotlin": ("fixed_kotlin", "record"), "fixed_csharp": ("fixed_csharp", "record"),
                 "discarded_kotlin": ("fixed_kotlin", "discard"), "discarded_csharp": ("fixed_csharp", "discard"),
                 "active_discard_kotlin": ("fixed_kotlin", "discard-active"),
                 "active_discard_csharp": ("fixed_csharp", "discard-active"), "builtin_avi": ("fixed_kotlin", "builtin")}
        for name, (build, purpose) in cases.items():
            language = build.split("_")[1]
            binary = binaries[build]
            if language == "csharp":
                mono = scratch / (build + ".app") / "Contents"
                if not mono.exists():
                    (mono / "MacOS").mkdir(parents=True)
                    (mono / "Resources").mkdir()
                    (mono / "Resources/GodotSharp").symlink_to(resources, target_is_directory=True)
                    shutil.copy2(binary, mono / "MacOS/Godot")
                binary = mono / "MacOS/Godot"
            folder = logs / name
            folder.mkdir()
            target = folder / ("render.avi" if purpose == "builtin" else "render.kcap")
            command = [watcher, "45", binary, "--path", projects[language], "--disable-crash-handler",
                       "--rendering-method", "mobile", "--rendering-driver", "metal", "--audio-driver", "Dummy",
                       "--resolution", "160x90", "--fixed-fps", "30", "--quit-after", "4", "--write-movie", target]
            if purpose == "discard":
                command.extend(("--", "--discard-writer"))
            elif purpose == "discard-active":
                command.extend(("--", "--discard-active"))
            code, output, _ = run(command, folder / "engine.log", env=env, timeout=60)
            results[name] = inspect(output, code, target, purpose)
            print(f"{name}: {'passed' if results[name]['passed'] else 'failed'} ({code})", flush=True)
    kotlin = results["fixed_kotlin"]
    managed = results["fixed_csharp"]
    same_output = bool(kotlin["frames"] and kotlin["frames"] == managed["frames"] and kotlin["trace"] == managed["trace"]
                       and kotlin["artifact_sha256"] is not None and kotlin["artifact_sha256"] == managed["artifact_sha256"])
    passed = same_output and all(result["passed"] for result in results.values())
    report = {"passed": passed, "same_capture": same_output, "engine_commit": LOCK["engine_commit"],
              "binary_sha256": {name: sha256(path) for name, path in binaries.items()}, "runs": results}
    (logs / "result.json").write_text(json.dumps(report, indent=2) + "\n")
    return int(not passed)


if __name__ == "__main__":
    raise SystemExit(main())
