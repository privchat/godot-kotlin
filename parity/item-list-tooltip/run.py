#!/usr/bin/env python3
"""Compare native gameplay ItemList tooltips before and after refreshing visible content."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from csharp_reference import DOTNET, LOCK, ROOT, SOURCE, run
from macos_passive import FIXTURES, OBSERVATION, PASSIVE, sha256
from macos_video_reference import BAD_OUTPUT, version

HERE = Path(__file__).resolve().parent
KOTLIN = "kotlin_item_list_tooltip.kt"
CSHARP = "ItemListTooltipReference.cs"
MARKER = "ITEM_TOOLTIP initial=true native=true captured=true unrelated=true raw_updated=true"
BEFORE = [f"{MARKER} updated=false stationary=true", "ITEM_TOOLTIP_BASELINE stale=true"]
AFTER = [
    f"{MARKER} updated=true stationary=true",
    "ITEM_TOOLTIP_MUTATIONS fallback=true renamed=true moved=true removed=true hidden=true "
    "enable_stayed_hidden=true stationary=true captured=true",
    "ITEM_TOOLTIP_REFLOW reopened=true scrolled=true captured=true cleared=true stationary=true",
]
FINISH = "ITEM_TOOLTIP_RESULT passed=true released=true"


def stage(scratch, resources):
    probe = (HERE / "probe.gd").read_text()
    projects = {}
    for name, fixture in (("kotlin", KOTLIN), ("csharp", CSHARP)):
        project = projects[name] = scratch / name
        (project / "scripts").mkdir(parents=True)
        (project / "probe.gd").write_text(probe.replace(KOTLIN, fixture))
        (project / "project.godot").write_text(
            'config_version=5\n[application]\nconfig/name="ItemList native tooltip fixture"\n'
            '[display]\nwindow/size/viewport_width=480\nwindow/size/viewport_height=260\n'
            '[gui]\ntimers/tooltip_delay_sec=0.05\n[dotnet]\nproject/assembly_name="CSharpReference"\n')
    kotlin, managed = projects["kotlin"], projects["csharp"]
    shutil.copy2(ROOT / "test-project/scripts" / KOTLIN, kotlin / "scripts")
    (kotlin / "addons").mkdir()
    subprocess.run(["cp", "-cR", ROOT / "test-project/addons/godot-kotlin", kotlin / "addons/godot-kotlin"], check=True)
    (kotlin / ".godot").mkdir()
    (kotlin / ".godot/extension_list.cfg").write_text("res://addons/godot-kotlin/godot_kotlin.gdextension\n")
    shutil.copy2(SOURCE / "scripts" / CSHARP, managed / "scripts")
    shutil.copy2(SOURCE / "CSharpReference.csproj", managed)
    packages = resources / "Tools/nupkgs"
    (managed / "NuGet.Config").write_text('<configuration><packageSources><clear />'
                                        f'<add key="GodotSharp" value="{packages.as_uri()}" />'
                                        '</packageSources></configuration>\n')
    return projects


def main():
    parser = argparse.ArgumentParser(description=__doc__)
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
        binary_data = binary.read_bytes()
        if PASSIVE.encode() not in binary_data or b"GODOT_KOTLIN_PASSIVE_POINTER" not in binary_data:
            raise SystemExit(f"{binary} lacks passive native input")
    app = args.official_mono_app.resolve()
    code, _, _ = run(["codesign", "--verify", "--deep", "--strict", app], logs / "sdk-signature.log")
    if code != 0:
        raise SystemExit("Official .NET SDK app signature check failed")
    runs = {}
    with tempfile.TemporaryDirectory(prefix="godot-itemlist-tooltip-") as directory:
        scratch = Path(directory)
        resources = app / "Contents/Resources/GodotSharp"
        projects = stage(scratch, resources)
        home = scratch / "home"
        home.mkdir()
        env = dict(os.environ, HOME=str(home), DOTNET_CLI_HOME=str(home), DOTNET_ROOT=str(DOTNET.parent),
                   DOTNET_CLI_TELEMETRY_OPTOUT="1", DOTNET_NOLOGO="1",
                   NUGET_PACKAGES=str(scratch / "packages"), GODOT_KOTLIN_PASSIVE_WINDOW="1",
                   GODOT_KOTLIN_PASSIVE_POINTER="1")
        code, _, _ = run([DOTNET, "build"], logs / "managed-build.log", cwd=projects["csharp"], env=env, timeout=120)
        if code != 0:
            raise SystemExit("C# ItemList fixture failed to build")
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
                output_folder = logs / name
                output_folder.mkdir()
                command = [watcher, "30", binary, "--path", projects[language], "--disable-crash-handler",
                           "--rendering-method", method, "--rendering-driver", "metal", "--audio-driver", "Dummy",
                           "--script", "res://probe.gd"]
                if original:
                    command.extend(("--", "--expect-stale"))
                code, output, _ = run(command, output_folder / "engine.log",
                                      env=dict(env, ITEM_TOOLTIP_LOGS=str(output_folder)), timeout=40)
                window = OBSERVATION.search(output)
                traces = [row for row in output.splitlines() if row.startswith(("ITEM_TOOLTIP ", "ITEM_TOOLTIP_"))]
                expected = BEFORE if original else AFTER
                frames = {"initial.png"} if original else {"initial.png", "updated.png", "scrolled.png"}
                images = {image.name: sha256(image) for image in output_folder.glob("*.png") if image.stat().st_size > 256}
                passed = bool(code == 0 and window and window.groups() == ("true", "true")
                              and f" - {renderer} - Using Device" in output and not BAD_OUTPUT.search(output)
                              and traces == [*expected, FINISH] and set(images) == frames
                              and len(set(images.values())) == len(images))
                runs[name] = {"passed": passed, "exit": code, "trace": traces,
                              "window": window[0] if window else None, "screenshots": images}
                print(f"{name}: {'passed' if passed else 'failed'} ({code})", flush=True)
        binding = projects["kotlin"] / "addons/godot-kotlin/bin/debug/libgodot_kotlin_binding.dylib"
        binding_hash = sha256(binding)

    matched = all(runs[f"{build}-kotlin-{method}"]["screenshots"] == runs[f"{build}-csharp-{method}"]["screenshots"]
                  for build in ("before", "after") for method in ("mobile", "forward_plus"))
    passed = matched and all(result["passed"] for result in runs.values())
    report = {"passed": passed, "same_language_frames": matched, "engine_commit": LOCK["engine_commit"],
              "binaries": {name: sha256(binary) for name, binary in binaries.items()},
              "kotlin_dylib_sha256": binding_hash, "runs": runs}
    (logs / "result.json").write_text(json.dumps(report, indent=2) + "\n")
    return int(not passed)


if __name__ == "__main__":
    raise SystemExit(main())
