#!/usr/bin/env python3
"""Compare Kotlin and .NET video pixels in passive Godot macOS windows."""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

from csharp_reference import DOTNET, DRIVERS, LOCK, ROOT, SCRIPTS, SOURCE, prefixed, run, unexpected_trace_difference
from macos_passive import FIXTURES, OBSERVATION, PASSIVE, sha256

SCENE = "video_stream_virtuals_probe"
PIXELS = [
    "VIDEO_GPU_READBACK frame=0 matches=true rgba=ff0000ff,00ff00ff",
    "VIDEO_GPU_READBACK frame=1 matches=true rgba=0000ffff,ffffffff",
]
BEHAVIOR_PREFIX = "VIDEO_STREAM_VIRTUALS_"
BAD_OUTPUT = re.compile(r"ERROR:|leaked at exit|Leaked instance|ObjectDB instances (?:were )?leaked", re.I)


def version(engine, expected):
    observed = subprocess.check_output([engine, "--headless", "--version"], text=True).strip()
    if observed != expected:
        raise SystemExit(f"Expected {expected} from {engine}, got {observed!r}")
    return observed


def stage_csharp(project, packages):
    for folder in ("scripts", "scene"):
        (project / folder).mkdir(parents=True)
    for name in ("CSharpReference.csproj", "project.godot"):
        shutil.copy2(SOURCE / name, project)
    (project / "NuGet.Config").write_text(
        '<configuration><packageSources><clear />'
        f'<add key="GodotSharp" value="{packages.as_uri()}" />'
        '</packageSources></configuration>\n'
    )
    source = (DRIVERS / f"{SCENE}.gd").read_text()
    for name in ("kotlin_probe_video_stream", "kotlin_probe_video_playback"):
        csharp = SCRIPTS[name] + ".cs"
        shutil.copy2(SOURCE / "scripts" / csharp, project / "scripts")
        kotlin = f"res://scripts/{name}.kt"
        if source.count(kotlin) != 1:
            raise RuntimeError(f"Expected one shared driver reference to {kotlin}")
        source = source.replace(kotlin, f"res://scripts/{csharp}")
    (project / "scene" / f"{SCENE}.gd").write_text(source)
    shutil.copy2(DRIVERS / f"{SCENE}.tscn", project / "scene")
    result = (DRIVERS / "probe_result.gd").read_text()
    if "KotlinScript.new()" not in result:
        raise RuntimeError("The shared result driver's language-specific cleanup moved")
    (project / "scene/probe_result.gd").write_text(result.replace(
        "KotlinScript.new()", 'ClassDB.instantiate("KotlinScript")'))


def outcome(exit_code, output, *, gpu, kotlin):
    behavior = prefixed(output, BEHAVIOR_PREFIX)
    pixels = prefixed(output, "VIDEO_GPU_READBACK ")
    blank = prefixed(output, "VIDEO_GPU_CLEAR ")
    observation = OBSERVATION.search(output)
    passed = (exit_code == 0 and not BAD_OUTPUT.search(output)
              and behavior.count("VIDEO_STREAM_VIRTUALS_RESULT failures=0") == 1
              and (not gpu or (pixels == PIXELS and blank == ["VIDEO_GPU_CLEAR blank=true"]
                               and observation and re.search(r"^Metal ", output, re.M)))
              and (not kotlin or f"PROBE_CLEANUP scene={SCENE} failures=0" in output))
    return {"exit": exit_code, "passed": bool(passed), "behavior": behavior, "pixels": pixels,
            "blank": blank,
            "metal_device": prefixed(output, "Metal "),
            "window_observation": observation[0] if observation else None}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", type=Path, required=True, help="passive ordinary Godot executable")
    parser.add_argument("--mono-engine", type=Path, required=True, help="passive .NET Godot executable")
    parser.add_argument("--official-mono-app", type=Path, required=True)
    parser.add_argument("--logs", type=Path, required=True)
    args = parser.parse_args()
    logs = args.logs.resolve()
    logs.mkdir(parents=True, exist_ok=True)
    kotlin_engine = args.engine.resolve(strict=True)
    mono_engine = args.mono_engine.resolve(strict=True)
    official_app = args.official_mono_app.resolve(strict=True)
    official = official_app / "Contents/MacOS/Godot"
    release = LOCK["godot_release"].replace("-", ".")
    commit = LOCK["engine_commit"][:9]
    versions = {
        "kotlin": version(kotlin_engine, f"{release}.kotlin_passive.{commit}"),
        "csharp": version(mono_engine, f"{release}.mono.kotlin_passive.{commit}"),
        "official": version(official, f"{release}.mono.official.{commit}"),
    }
    for engine in (kotlin_engine, mono_engine):
        if PASSIVE.encode() not in engine.read_bytes():
            parser.error(f"{engine} lacks passive window support")
    signature, _, _ = run(["codesign", "--verify", "--deep", "--strict", official_app], logs / "official-signature.log")
    if signature != 0:
        raise SystemExit("The official Godot .NET bundle failed signature verification")
    with tempfile.TemporaryDirectory(prefix="godot-metal-video-") as path:
        scratch = Path(path)
        watcher = scratch / "watch"
        subprocess.run(["xcrun", "swiftc", "-module-cache-path", scratch / "swift-cache",
                        FIXTURES / "watch.swift", "-o", watcher], check=True)
        home = scratch / "home"
        home.mkdir()
        env = dict(os.environ, HOME=str(home), DOTNET_CLI_HOME=str(home), DOTNET_ROOT=str(DOTNET.parent),
                   DOTNET_CLI_TELEMETRY_OPTOUT="1", DOTNET_NOLOGO="1",
                   NUGET_PACKAGES=str(scratch / "packages"), **{PASSIVE: "1"})
        env.pop("GODOT_KOTLIN_PROBE", None)
        env.pop("GODOT_KOTLIN_MANUAL_LOADER", None)
        kotlin = scratch / "kotlin"
        subprocess.run(["cp", "-cR", ROOT / "test-project", kotlin], check=True)
        csharp = scratch / "csharp"
        resources = official_app / "Contents/Resources/GodotSharp"
        stage_csharp(csharp, resources / "Tools/nupkgs")
        exit_code, _, _ = run([DOTNET, "build"], logs / "managed-build.log", cwd=csharp, env=env, timeout=120)
        if exit_code:
            raise SystemExit("The video reference failed to build")
        passive_app = scratch / "Passive.app" / "Contents"
        (passive_app / "MacOS").mkdir(parents=True)
        (passive_app / "Resources").mkdir()
        (passive_app / "Resources/GodotSharp").symlink_to(resources, target_is_directory=True)
        passive_mono = passive_app / "MacOS/Godot"
        shutil.copy2(mono_engine, passive_mono)
        scene = f"res://scene/{SCENE}.tscn"
        common = ["--disable-crash-handler", "--audio-driver", "Dummy", "--quit-after", "2400", scene]
        commands = {
            "official": [official, "--headless", "--path", csharp, *common],
            "csharp": [watcher, "50", passive_mono, "--path", csharp],
            "kotlin": [watcher, "50", kotlin_engine, "--path", kotlin],
        }
        gpu = ["--rendering-method", "mobile", "--rendering-driver", "metal", "--max-fps", "60",
               "--resolution", "960x540", *common, "--", "--require-rendering-device"]
        commands["csharp"].extend(gpu)
        commands["kotlin"].extend([*gpu, f"--probe={SCENE}"])
        results = {}
        for name, command in commands.items():
            code, output, _ = run(command, logs / f"{name}.log", env=env, timeout=65)
            results[name] = outcome(code, output, gpu=name != "official", kotlin=name == "kotlin")
    difference = unexpected_trace_difference(SCENE, results["csharp"]["behavior"], results["kotlin"]["behavior"])
    official_behavior_matches = results["official"]["behavior"] == results["csharp"]["behavior"]
    device_matches = results["csharp"]["metal_device"] == results["kotlin"]["metal_device"]
    passed = (all(result["passed"] for result in results.values()) and difference is None
              and official_behavior_matches and device_matches)
    report = {"passed": passed, "versions": versions, "binary_sha256": {
        key: sha256(path) for key, path in (("official", official), ("csharp", mono_engine), ("kotlin", kotlin_engine))
    }, "runs": results, "unexpected_behavior_difference": difference,
        "official_behavior_matches": official_behavior_matches, "metal_device_matches": device_matches}
    (logs / "result.json").write_text(json.dumps(report, indent=2) + "\n")
    for name, result in results.items():
        print(f"{name}: {'passed' if result['passed'] else 'failed'} ({result['exit']})")
    return int(not passed)


if __name__ == "__main__":
    raise SystemExit(main())
