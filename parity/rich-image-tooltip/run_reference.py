#!/usr/bin/env python3
"""Compare public rich-text image tooltip APIs in the pinned official headless editors."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from csharp_reference import DOTNET, LOCK, run
from macos_passive import sha256
from macos_video_reference import BAD_OUTPUT, version
from passive_tooltip_matrix import stage


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("official-app", "official-mono-app", "logs"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    logs = args.logs.resolve()
    logs.mkdir(parents=True)
    apps = {"kotlin": args.official_app.resolve(), "csharp": args.official_mono_app.resolve()}
    expected = "RICH_IMAGE_REFERENCE initial=true isolated=true updated=true fallback=true cleared=true released=true"
    release = LOCK["godot_release"].replace("-", ".")
    runs = {}
    with tempfile.TemporaryDirectory(prefix="godot-rich-headless-") as directory:
        scratch = Path(directory)
        projects = stage(scratch, apps["csharp"] / "Contents/Resources/GodotSharp", Path(__file__).with_name("probe.gd"),
                         "kotlin_rich_image_tooltip.kt", "RichImageTooltipReference.cs", "RichTextLabel")
        user_home = scratch / "home"
        user_home.mkdir()
        env = dict(os.environ, HOME=str(user_home), DOTNET_ROOT=str(DOTNET.parent), DOTNET_CLI_HOME=str(scratch / "dotnet"),
                   DOTNET_CLI_TELEMETRY_OPTOUT="1", NUGET_PACKAGES=str(scratch / "packages"))
        code, _, _ = run([DOTNET, "build"], logs / "managed-build.log", cwd=projects["csharp"], env=env, timeout=120)
        if code:
            raise SystemExit("Failed to build C# tooltip fixture")
        for language, app in apps.items():
            code, _, _ = run(["codesign", "--verify", "--deep", "--strict", app], logs / f"{language}-signature.log")
            if code:
                raise SystemExit(f"Official {language} engine signature check failed")
            binary = app / "Contents/MacOS/Godot"
            flavor = "mono.official" if language == "csharp" else "official"
            version_name = f"{release}.{flavor}.{LOCK['engine_commit'][:9]}"
            version(binary, version_name)
            command = [binary, "--headless", "--path", projects[language], "--disable-crash-handler",
                       "--script", "res://probe.gd"]
            code, output, _ = run(command, logs / f"{language}.log", env=env, timeout=30)
            traces = [line for line in output.splitlines() if line.startswith("RICH_IMAGE_REFERENCE ")]
            runs[language] = {"passed": code == 0 and traces == [expected] and not BAD_OUTPUT.search(output),
                              "exit": code, "trace": traces, "version": version_name, "binary_sha256": sha256(binary)}
        binding = projects["kotlin"] / "addons/godot-kotlin/bin/debug/libgodot_kotlin_binding.dylib"
        report = {"passed": all(item["passed"] for item in runs.values()), "runs": runs,
                  "kotlin_dylib_sha256": sha256(binding),
                  "dotnet_sdk": subprocess.check_output([DOTNET, "--version"], text=True).strip()}
    (logs / "result.json").write_text(json.dumps(report, indent=2) + "\n")
    return int(not report["passed"])


if __name__ == "__main__":
    raise SystemExit(main())
