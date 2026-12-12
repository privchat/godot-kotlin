#!/usr/bin/env python3
"""Compare the stable TextServer extension parser before and after virtual dispatch."""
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
from macos_passive import sha256
from macos_video_reference import version

FIXTURE = "kotlin_structured_text_server.kt"
REFERENCE = "StructuredTextServerReference.cs"
CASE = "structured-text"
BOUNDARY = {
    False: "authored=false public_binding=false accepted_empty=false fallback=true bypassed=true released=true",
    True: "authored=true public_binding=true accepted_empty=true fallback=true bypassed=false released=true",
}


def verdict(code, output, patched, kotlin):
    trace = prefixed(output, "STRUCTURED_TEXT_DISPATCH ")
    invalid = prefixed(output, "STRUCTURED_TEXT_KOTLIN ")
    complete = prefixed(output, "STRUCTURED_TEXT_RESULT ")
    expected_invalid = ["STRUCTURED_TEXT_KOTLIN invalid_rejected=true"] if patched and kotlin else []
    diagnostics = re.findall(r"^.*(?:ERROR:|Leaked instance|leaked at exit).*$", output, re.I | re.M)
    passed = (code == 0 and trace == ["STRUCTURED_TEXT_DISPATCH " + BOUNDARY[patched]] and invalid == expected_invalid
              and complete == ["STRUCTURED_TEXT_RESULT failures=0"] and not diagnostics)
    return {"passed": passed, "exit": code, "dispatch": trace, "invalid": invalid, "diagnostics": diagnostics}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kotlin-engine", type=Path, required=True)
    parser.add_argument("--mono-engine", type=Path, required=True)
    parser.add_argument("--official-mono-app", type=Path, required=True)
    parser.add_argument("--logs", type=Path, required=True)
    args = parser.parse_args()
    output = args.logs.resolve()
    output.mkdir(parents=True, exist_ok=False)
    official_app = args.official_mono_app.resolve(strict=True)
    official_kotlin = ROOT / "tools/Godot.app/Contents/MacOS/Godot"
    engines = {"official_csharp": official_app / "Contents/MacOS/Godot", "official_kotlin": official_kotlin,
               "patched_csharp": args.mono_engine.resolve(strict=True), "patched_kotlin": args.kotlin_engine.resolve(strict=True)}
    stem = LOCK["godot_release"].replace("-", ".")
    commit = LOCK["engine_commit"][:9]
    variants = {"official_csharp": "mono.official", "official_kotlin": "official",
                "patched_csharp": "mono.kotlin_passive", "patched_kotlin": "kotlin_passive"}
    versions = {name: version(binary, f"{stem}.{variants[name]}.{commit}") for name, binary in engines.items()}
    for key in ("official_csharp", "official_kotlin"):
        code, _, _ = run(["codesign", "--verify", "--deep", "--strict", engines[key].parents[2]],
                         output / f"{key}-signature.log")
        if code:
            raise SystemExit(f"{key}: failed signature verification")
    with tempfile.TemporaryDirectory(prefix="godot-structured-text-") as directory:
        workspace = Path(directory)
        resources = official_app / "Contents/Resources/GodotSharp"
        project = workspace / "csharp"
        (project / "scripts").mkdir(parents=True)
        shutil.copy2(SOURCE / "scripts" / REFERENCE, project / "scripts")
        for name in ("CSharpReference.csproj", "project.godot"):
            shutil.copy2(SOURCE / name, project)
        package_uri = (resources / "Tools/nupkgs").as_uri()
        (project / "NuGet.Config").write_text(
            '<configuration><packageSources><clear />'
            f'<add key="GodotSharp" value="{package_uri}" /></packageSources></configuration>\n')
        fixture = Path(__file__).with_name("extension.gd")
        (project / f"{CASE}-probe.gd").write_text(fixture.read_text().replace(FIXTURE, REFERENCE))
        kotlin = workspace / "kotlin"
        subprocess.run(["cp", "-cR", ROOT / "test-project", kotlin], check=True)
        shutil.copy2(fixture, kotlin / f"{CASE}-probe.gd")
        home = workspace / "home"
        home.mkdir()
        env = dict(os.environ, HOME=str(home), DOTNET_CLI_HOME=str(home), DOTNET_ROOT=str(DOTNET.parent),
                   DOTNET_CLI_TELEMETRY_OPTOUT="1", DOTNET_NOLOGO="1", NUGET_PACKAGES=str(workspace / "packages"))
        code, _, _ = run([DOTNET, "build"], output / "managed-build.log", cwd=project, env=env, timeout=120)
        if code:
            raise SystemExit("The structured-text C# fixture failed to build")
        app = workspace / "Passive.app/Contents"
        (app / "MacOS").mkdir(parents=True)
        (app / "Resources").mkdir()
        (app / "Resources/GodotSharp").symlink_to(resources, target_is_directory=True)
        mono = app / "MacOS/Godot"
        shutil.copy2(engines["patched_csharp"], mono)
        trials = {}
        for name, binary in engines.items():
            patched = name.startswith("patched_")
            native = name.endswith("_kotlin")
            path = kotlin if native else project
            command = [mono if name == "patched_csharp" else binary, "--headless", "--disable-crash-handler",
                       "--path", path, "--script", f"res://{CASE}-probe.gd", "--quit-after", "1200"]
            if patched:
                command.extend(("--", "--expect-dispatch"))
            code, log, _ = run(command, output / f"{name}.log", env=env, timeout=45)
            trials[name] = verdict(code, log, patched, native)
    report = {"passed": all(trial["passed"] for trial in trials.values()), "versions": versions,
              "engine_sha256": {name: sha256(binary) for name, binary in engines.items()}, "trials": trials}
    (output / "result.json").write_text(json.dumps(report, indent=2) + "\n")
    for name, trial in trials.items():
        print(f"{name}: {'passed' if trial['passed'] else 'failed'} ({trial['exit']})")
    return int(not report["passed"])


if __name__ == "__main__":
    raise SystemExit(main())
