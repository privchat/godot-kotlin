#!/usr/bin/env python3
"""Run matching Kotlin and C# RenderingDevice probes in passive Metal windows."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

from csharp_reference import DOTNET, LOCK, run
from macos_passive import FIXTURES, OBSERVATION, PASSIVE, sha256
from macos_video_reference import BAD_OUTPUT, version
from passive_tooltip_matrix import stage


def qualify(probe, description, marker, log_env, frames, expected_trace, diagnostics_match, image_check, before_option, *,
            shared_scripts=(), kotlin_fixture="kotlin_rd_texture_bridge.kt", csharp_fixture="RdTextureBridgeReference.cs"):
    parser = argparse.ArgumentParser(description=description)
    for name in ("before", "before-mono", "after", "after-mono", "official-mono-app", "logs"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    logs = args.logs.resolve()
    logs.mkdir(parents=True, exist_ok=False)
    binaries = {"before-kotlin": args.before.resolve(), "before-csharp": args.before_mono.resolve(),
                "after-kotlin": args.after.resolve(), "after-csharp": args.after_mono.resolve()}
    release = LOCK["godot_release"].replace("-", ".")
    for name, binary in binaries.items():
        suffix = "mono.kotlin_passive" if name.endswith("csharp") else "kotlin_passive"
        version(binary, f"{release}.{suffix}.{LOCK['engine_commit'][:9]}")
        if PASSIVE.encode() not in binary.read_bytes():
            raise SystemExit(f"{binary} lacks the passive window patch")
    app = args.official_mono_app.resolve()
    code, _, _ = run(["codesign", "--verify", "--deep", "--strict", app], logs / "sdk-signature.log")
    if code:
        raise SystemExit("Official .NET SDK app signature check failed")

    runs = {}
    with tempfile.TemporaryDirectory(prefix="godot-rd-texture-bridge-") as directory:
        scratch = Path(directory)
        resources = app / "Contents/Resources/GodotSharp"
        projects = stage(scratch, resources, probe, kotlin_fixture, csharp_fixture, "RenderingDevice textures")
        for script in shared_scripts:
            for project in projects.values():
                shutil.copy2(probe.with_name(script), project / script)
        home = scratch / "home"
        home.mkdir()
        env = dict(os.environ, HOME=str(home), DOTNET_CLI_HOME=str(home), DOTNET_ROOT=str(DOTNET.parent),
                   DOTNET_CLI_TELEMETRY_OPTOUT="1", DOTNET_NOLOGO="1",
                   NUGET_PACKAGES=str(scratch / "packages"), GODOT_KOTLIN_PASSIVE_WINDOW="1")
        code, _, _ = run([DOTNET, "build"], logs / "managed-build.log", cwd=projects["csharp"], env=env, timeout=120)
        if code:
            raise SystemExit("C# RenderingDevice texture fixture failed to build")
        watcher = scratch / "watch"
        subprocess.run(["xcrun", "swiftc", "-module-cache-path", scratch / "swift-cache",
                        FIXTURES / "watch.swift", "-o", watcher], check=True)
        for kind, binary in binaries.items():
            build, language = kind.split("-")
            fixed = build == "after"
            if language == "csharp":
                mono = scratch / f"{build}.app/Contents"
                (mono / "MacOS").mkdir(parents=True)
                (mono / "Resources").mkdir()
                (mono / "Resources/GodotSharp").symlink_to(resources, target_is_directory=True)
                shutil.copy2(binary, mono / "MacOS/Godot")
                binary = mono / "MacOS/Godot"
            for method, renderer in (("mobile", "Forward Mobile"), ("forward_plus", "Forward+")):
                for mode in ("safe", "separate"):
                    name = f"{kind}-{method}-{mode}"
                    output_folder = logs / name
                    output_folder.mkdir()
                    command = [watcher, "50", binary, "--path", projects[language], "--disable-crash-handler",
                               "--rendering-method", method, "--rendering-driver", "metal", "--audio-driver", "Dummy",
                               "--render-thread", mode, "--script", "res://probe.gd", "--"]
                    separate = mode == "separate"
                    if separate:
                        command.append("--separate")
                    if not fixed:
                        command.append(before_option)
                    changes = []
                    for attempt in range(3):
                        code, output, _ = run(command, output_folder / "engine.log", timeout=60,
                                              env={**env, log_env: str(output_folder)})
                        observation = OBSERVATION.search(output)
                        markers = [line for line in output.splitlines() if line.startswith(marker)]
                        errors = [line for line in output.splitlines() if BAD_OUTPUT.search(line)]
                        images = {file.name: sha256(file) for file in output_folder.glob("*.png") if file.stat().st_size > 64}
                        valid = bool(code == 0 and observation
                                      and f" - {renderer} - Using Device" in output
                                      and markers == expected_trace(fixed, separate)
                                      and diagnostics_match(fixed, separate, errors)
                                      and set(images) == frames and image_check(fixed, images))
                        passed = valid and observation.groups() == ("true", "true")
                        if passed or not valid or attempt == 2:
                            break
                        # Retry only external desktop changes after all probe assertions passed.
                        archive = logs / f"{name}-desktop-change-{attempt}"
                        output_folder.rename(archive)
                        changes.append(archive.name)
                        output_folder.mkdir()
                    runs[name] = {"passed": passed, "exit": code, "trace": markers, "errors": errors,
                                  "window": observation[0] if observation else None, "frames": images}
                    if changes:
                        runs[name]["desktop_changes"] = changes
                    print(f"{name}: {'passed' if passed else 'failed'} ({code})", flush=True)
        binding = projects["kotlin"] / "addons/godot-kotlin/bin/debug/libgodot_kotlin_binding.dylib"
        binding_hash = sha256(binding)

    matched = all(runs[f"{build}-kotlin-{method}-{mode}"]["frames"] == runs[f"{build}-csharp-{method}-{mode}"]["frames"]
                  for build in ("before", "after") for method in ("mobile", "forward_plus")
                  for mode in ("safe", "separate"))
    passed = matched and all(result["passed"] for result in runs.values())
    report = {"passed": passed, "same_language_frames": matched, "engine_commit": LOCK["engine_commit"],
              "binaries": {name: sha256(binary) for name, binary in binaries.items()},
              "kotlin_dylib_sha256": binding_hash, "runs": runs}
    (logs / "result.json").write_text(json.dumps(report, indent=2) + "\n")
    return int(not passed)
