#!/usr/bin/env python3
"""Contrast asynchronous mip readback before and after the 4.8-stable engine fix."""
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
KOTLIN = "kotlin_texture_mip_readback.kt"
CSHARP = "TextureMipReadbackReference.cs"
ARCHIVED_CASES = ("square", "wide", "tall", "thin", "volume", "multi_region", "bc3")
CASES = ARCHIVED_CASES + ("pixel", "row", "odd_square", "tiled", "bc3_column", "bc3_square")
CORRECT_BEFORE_FIX = {"square", "pixel", "odd_square", "tiled", "bc3_square"}
MIP_ROW = re.compile(r"^TEXTURE_MIPS (\w+) bytes=(\d+) sync=true async=(true|false) updated_sync=true "
                     r"updated_async=(true|false) snapshots=true uint_refused=true rid_freed=true "
                     r"device_closed=true$")
RID_LEAK = re.compile(r"\bRIDs? of type .* (?:was|were) leaked\.", re.I)


def stage(scratch, resources):
    projects = {}
    probe = (HERE / "probe.gd").read_text()
    for language, fixture in (("kotlin", KOTLIN), ("csharp", CSHARP)):
        project = projects[language] = scratch / language
        (project / "scripts").mkdir(parents=True)
        shutil.copy2(HERE / "mips.gd", project)
        shutil.copy2(SOURCE / "project.godot", project)
        (project / "probe.gd").write_text(probe.replace(KOTLIN, fixture))
    kotlin = projects["kotlin"]
    shutil.copy2(ROOT / "test-project/scripts" / KOTLIN, kotlin / "scripts")
    (kotlin / "addons").mkdir()
    subprocess.run(["cp", "-cR", ROOT / "test-project/addons/godot-kotlin", kotlin / "addons/godot-kotlin"], check=True)
    (kotlin / ".godot").mkdir()
    (kotlin / ".godot/extension_list.cfg").write_text("res://addons/godot-kotlin/godot_kotlin.gdextension\n")
    managed = projects["csharp"]
    shutil.copy2(SOURCE / "scripts" / CSHARP, managed / "scripts")
    shutil.copy2(SOURCE / "CSharpReference.csproj", managed)
    packages = resources / "Tools/nupkgs"
    (managed / "NuGet.Config").write_text('<configuration><packageSources><clear />'
                                        f'<add key="GodotSharp" value="{packages.as_uri()}" />'
                                        '</packageSources></configuration>\n')
    return projects


def valid_rows(traces, original, *, archived=False):
    matches = [MIP_ROW.fullmatch(trace) for trace in traces]
    if not all(matches) or tuple(match[1] for match in matches) != (ARCHIVED_CASES if archived else CASES):
        return False
    for match in matches:
        expected = str(not original or match[1] in CORRECT_BEFORE_FIX).lower()
        if (match[3], match[4]) != (expected, expected):
            return False
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for engine in ("before", "before-mono", "after", "after-mono", "official-mono-app", "logs"):
        parser.add_argument("--" + engine, type=Path, required=True)
    parser.add_argument("--render-thread", choices=("safe", "separate"), default="safe",
                        help="Use this thread mode on the candidate engine")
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
            raise SystemExit(f"{binary} lacks passive windows")
    app = args.official_mono_app.resolve()
    code, _, _ = run(["codesign", "--verify", "--deep", "--strict", app], logs / "sdk-signature.log")
    if code != 0:
        raise SystemExit("Official .NET SDK app signature check failed")
    runs = {}
    with tempfile.TemporaryDirectory(prefix="godot-texture-mips-") as directory:
        scratch = Path(directory)
        resources = app / "Contents/Resources/GodotSharp"
        projects = stage(scratch, resources)
        home = scratch / "home"
        home.mkdir()
        env = dict(os.environ, HOME=str(home), DOTNET_CLI_HOME=str(home), DOTNET_ROOT=str(DOTNET.parent),
                   DOTNET_CLI_TELEMETRY_OPTOUT="1", DOTNET_NOLOGO="1",
                   NUGET_PACKAGES=str(scratch / "packages"), **{PASSIVE: "1"})
        code, _, _ = run([DOTNET, "build"], logs / "managed-build.log",
                         cwd=projects["csharp"], env=env, timeout=120)
        if code != 0:
            raise SystemExit("C# texture fixture failed to build")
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
            for method, renderer in (("mobile", "Forward Mobile"), ("forward_plus", "Forward+")):
                name = f"{kind}-{method}"
                # The expanded 350548-byte round takes ~55 s in an arm64 Debug build.
                command = [watcher, "90", binary, "--path", projects[language], "--disable-crash-handler",
                           "--rendering-method", method, "--rendering-driver", "metal", "--audio-driver", "Dummy",
                           "--resolution", "160x90", "--script", "res://probe.gd"]
                if original:
                    command.extend(("--", "--expect-incorrect-mips"))
                if not original:
                    command[command.index("--script"):command.index("--script")] = ["--render-thread", args.render_thread]
                for attempt in range(3):
                    code, output, _ = run(command, logs / f"{name}.log", env=env, timeout=105)
                    window = OBSERVATION.search(output)
                    traces = prefixed(output, "TEXTURE_MIPS ")
                    expected = f"TEXTURE_MIPS_RESULT passed=true expected_bug={str(original).lower()}"
                    valid = bool(code == 0 and window
                                  and f" - {renderer} - Using Device" in output
                                  and prefixed(output, "TEXTURE_MIPS_RESULT ") == [expected]
                                  and valid_rows(traces, original)
                                  and not BAD_OUTPUT.search(output) and not RID_LEAK.search(output))
                    passed = valid and window.groups() == ("true", "true")
                    if passed or not valid or attempt == 2:
                        break
                    (logs / f"{name}.log").rename(logs / f"{name}-desktop-change-{attempt}.log")
                runs[name] = {"passed": passed, "exit": code, "trace": traces, "window": window[0] if window else None}
                print(f"{name}: {'passed' if passed else 'failed'} ({code})", flush=True)
        library = projects["kotlin"] / "addons/godot-kotlin/bin/debug/libgodot_kotlin_binding.dylib"
        binding_hash = sha256(library)
    matched = all(runs[f"{build}-kotlin-{method}"]["trace"] == runs[f"{build}-csharp-{method}"]["trace"]
                  for build in ("before", "after") for method in ("mobile", "forward_plus"))
    passed = matched and all(result["passed"] for result in runs.values())
    report = {"passed": passed, "render_thread": args.render_thread, "same_traces": matched, "engine_commit": LOCK["engine_commit"],
              "binaries": {name: sha256(binary) for name, binary in binaries.items()},
              "kotlin_dylib_sha256": binding_hash, "runs": runs}
    (logs / "result.json").write_text(json.dumps(report, indent=2) + "\n")
    return int(not passed)


if __name__ == "__main__":
    raise SystemExit(main())
