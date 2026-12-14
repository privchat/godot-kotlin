#!/usr/bin/env python3
"""Compare real Metal storage-buffer compute dispatch and readback in Kotlin and .NET."""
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
from macos_passive import FIXTURES, OBSERVATION, PASSIVE, sha256
from macos_video_reference import BAD_OUTPUT, version

HERE = Path(__file__).resolve().parent
KOTLIN = "kotlin_compute_readback.kt"
CSHARP = "ComputeReadbackReference.cs"
MARKERS = [
    "COMPUTE_READBACK groups=1 bytes=128 result=complete",
    "COMPUTE_READBACK groups=64 bytes=8192 result=complete",
    "COMPUTE_PAYLOAD empty=true other_packed_rejected=true unpacked_rejected=true bytes=true",
    "COMPUTE_IDLE cycles=4 released=true active_live=true",
    "COMPUTE_LIFETIME released=true owner_closed=true repeat_refused=true shared_live=true",
]
KOTLIN_OWNERSHIP = [
    "LOCAL_DEVICE_OWNERSHIP wrong_thread=true worker_owned=true owner_live=true scope_released=true shared_live=true",
    "LOCAL_DEVICE_EXTERNAL freed=true",
]
HEADLESS = "LOCAL_DEVICE_NO_RENDERER unavailable=true close_refused=true"
LEAKED_RID = re.compile(r"\bRIDs? of type .* (?:was|were) leaked\.", re.I)


def stage_projects(scratch, official_mono_app):
    resources = official_mono_app / "Contents/Resources/GodotSharp"
    managed = scratch / "managed"
    kotlin = scratch / "kotlin"
    for project in (managed, kotlin):
        (project / "scripts").mkdir(parents=True)
        shutil.copy2(HERE / "compute.gd", project)
        shutil.copy2(HERE / "dual_draw.gd", project)
        shutil.copy2(SOURCE / "project.godot", project)
    probe = (HERE / "probe.gd").read_text()
    (managed / "probe.gd").write_text(probe.replace(KOTLIN, CSHARP))
    (kotlin / "probe.gd").write_text(probe)
    shutil.copy2(SOURCE / "scripts" / CSHARP, managed / "scripts")
    shutil.copy2(ROOT / "test-project/scripts" / KOTLIN, kotlin / "scripts")
    shutil.copy2(SOURCE / "CSharpReference.csproj", managed)
    packages = resources / "Tools/nupkgs"
    (managed / "NuGet.Config").write_text('<configuration><packageSources><clear />'
                                        f'<add key="GodotSharp" value="{packages.as_uri()}" />'
                                        '</packageSources></configuration>\n')
    (kotlin / "addons").mkdir()
    subprocess.run(["cp", "-cR", ROOT / "test-project/addons/godot-kotlin", kotlin / "addons/godot-kotlin"],
                   check=True)
    (kotlin / ".godot").mkdir()
    (kotlin / ".godot/extension_list.cfg").write_text("res://addons/godot-kotlin/godot_kotlin.gdextension\n")
    return {"kotlin": kotlin, "csharp": managed}, resources


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", type=Path, required=True)
    parser.add_argument("--mono-engine", type=Path, required=True)
    parser.add_argument("--official-mono-app", type=Path, required=True)
    parser.add_argument("--logs", type=Path, required=True)
    parser.add_argument("--render-thread", choices=("safe", "separate"), default="safe",
                        help="Use this thread mode on the candidate engine")
    parser.add_argument("--expect-empty-fence-warning", action="store_true",
                        help="Require the known upstream warning on an unpatched control")
    parser.add_argument("--dual-draw", action="store_true")
    args = parser.parse_args()
    logs = args.logs.resolve()
    logs.mkdir(parents=True, exist_ok=False)
    binaries = {"kotlin": args.engine.resolve(), "csharp": args.mono_engine.resolve()}
    versions = {}
    release = LOCK["godot_release"].replace("-", ".")
    for language, binary in binaries.items():
        suffix = "mono.kotlin_passive" if language == "csharp" else "kotlin_passive"
        versions[language] = version(binary, f"{release}.{suffix}.{LOCK['engine_commit'][:9]}")
        if PASSIVE.encode() not in binary.read_bytes():
            raise SystemExit(f"{binary} lacks the passive window patch")
    app = args.official_mono_app.resolve()
    code, _, _ = run(["codesign", "--verify", "--deep", "--strict", app], logs / "official-sdk-signature.log")
    if code != 0:
        raise SystemExit("Official .NET SDK app signature check failed")
    official_engines = {
        "kotlin": ROOT / "tools/Godot.app/Contents/MacOS/Godot",
        "csharp": app / "Contents/MacOS/Godot",
    }
    for language, binary in official_engines.items():
        suffix = "mono.official" if language == "csharp" else "official"
        versions[f"headless-{language}"] = version(binary, f"{release}.{suffix}.{LOCK['engine_commit'][:9]}")
    with tempfile.TemporaryDirectory(prefix="godot-compute-readback-") as directory:
        scratch = Path(directory)
        projects, resources = stage_projects(scratch, app)
        mono = scratch / "Godot.app/Contents"
        (mono / "MacOS").mkdir(parents=True)
        (mono / "Resources").mkdir()
        (mono / "Resources/GodotSharp").symlink_to(resources, target_is_directory=True)
        shutil.copy2(binaries["csharp"], mono / "MacOS/Godot")
        watcher = scratch / "watch"
        subprocess.run(["xcrun", "swiftc", "-module-cache-path", scratch / "swift-cache",
                        FIXTURES / "watch.swift", "-o", watcher], check=True)
        home = scratch / "home"
        home.mkdir()
        env = dict(os.environ, HOME=str(home), DOTNET_CLI_HOME=str(home), DOTNET_ROOT=str(DOTNET.parent),
                   DOTNET_CLI_TELEMETRY_OPTOUT="1", DOTNET_NOLOGO="1",
                   NUGET_PACKAGES=str(scratch / "packages"), **{PASSIVE: "1"})
        code, _, _ = run([DOTNET, "build"], logs / "managed-build.log", cwd=projects["csharp"], env=env, timeout=120)
        if code != 0:
            raise SystemExit("C# compute fixture failed to build")
        runs = {}
        for language, project in projects.items():
            command = [official_engines[language], "--headless", "--path", project, "--disable-crash-handler",
                       "--script", "res://probe.gd", "--", "--check-device-unavailable"]
            name = f"headless-{language}"
            code, output, _ = run(command, logs / f"{name}.log", env=env, timeout=45)
            markers = prefixed(output, "LOCAL_DEVICE_")
            passed = code == 0 and markers == [HEADLESS] and BAD_OUTPUT.search(output) is None
            runs[name] = {"passed": passed, "exit": code, "trace": markers}
            print(f"{name}: {'passed' if passed else 'failed'} ({code})", flush=True)
        for method in ("mobile", "forward_plus"):
            for language, project in projects.items():
                engine = mono / "MacOS/Godot" if language == "csharp" else binaries[language]
                command = [watcher, "45", engine, "--path", project, "--disable-crash-handler",
                           "--rendering-method", method, "--rendering-driver", "metal", "--audio-driver", "Dummy",
                           "--resolution", "160x90", "--script", "res://probe.gd"]
                name = f"{method}-{language}"
                command[command.index("--script"):command.index("--script")] = ["--render-thread", args.render_thread]
                if args.dual_draw:
                    command.extend(["--", "--dual-draw"])
                for attempt in range(3):
                    code, output, _ = run(command, logs / f"{name}.log", env=env, timeout=60)
                    observation = OBSERVATION.search(output)
                    device = prefixed(output, "COMPUTE_DEVICE ")
                    markers = [line for line in prefixed(output, "COMPUTE_") if not line.startswith("COMPUTE_DEVICE ")]
                    ownership = prefixed(output, "LOCAL_DEVICE_")
                    expected_ownership = KOTLIN_OWNERSHIP if language == "kotlin" else []
                    renderer = "Forward Mobile" if method == "mobile" else "Forward+"
                    warnings = output.count("Never signaled fence.")
                    valid = bool(code == 0 and observation and warnings == int(args.expect_empty_fence_warning)
                                  and f"Metal 4.0 - {renderer}" in output and len(device) == 1
                                  and device[0] != "COMPUTE_DEVICE unavailable"
                                  and markers == MARKERS and ownership == expected_ownership
                                  and BAD_OUTPUT.search(output) is None and LEAKED_RID.search(output) is None)
                    if args.dual_draw:
                        valid = valid and prefixed(output, "DUAL_DRAW ") == [
                            f"DUAL_DRAW first={i} distinct=true retired=true peer_pending=true pixels=true adopted=true closed=true shared=true"
                            for i in (0, 1)]
                    passed = valid and observation.groups() == ("true", "true")
                    if passed or not valid or attempt == 2:
                        break
                    (logs / f"{name}.log").rename(logs / f"{name}-desktop-change-{attempt}.log")
                runs[name] = {"passed": passed, "exit": code, "device": device, "trace": markers,
                              "ownership": ownership, "empty_fence_warnings": warnings,
                              "window": observation[0] if observation else None}
                print(f"{name}: {'passed' if passed else 'failed'} ({code})", flush=True)
        kotlin_dylib = next((projects["kotlin"] / "addons/godot-kotlin/bin/debug").glob("*.dylib"))
        binding_hash = sha256(kotlin_dylib)
    passed = all(result["passed"] for result in runs.values())
    report = {"passed": passed, "render_thread": args.render_thread, "engine_commit": LOCK["engine_commit"], "versions": versions,
              "binaries": {language: sha256(binary) for language, binary in binaries.items()},
              "kotlin_dylib_sha256": binding_hash, "runs": runs}
    (logs / "result.json").write_text(json.dumps(report, indent=2) + "\n")
    return int(not passed)


if __name__ == "__main__":
    raise SystemExit(main())
