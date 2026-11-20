#!/usr/bin/env python3
"""Run the shared data-only export customization workflow with official beta3 .NET."""

import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

import run as shared

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "parity"))
import csharp_reference as reference


def build_reference(source, engine, logs, env):
    source.mkdir()
    scripts = source / "scripts"
    scripts.mkdir()
    for name in ("ExportCustomizationReference.cs", "ExportCustomizationFactory.cs", "BuildProfileLifetime.cs"):
        shutil.copy2(reference.SOURCE / "scripts" / name, scripts / name)
    shutil.copy2(reference.SOURCE / "CSharpReference.csproj", source / "CSharpReference.csproj")
    (source / "project.godot").write_text(shared.project_config(True))
    nupkgs = engine.parent.parent / "Resources/GodotSharp/Tools/nupkgs"
    (source / "nuget.config").write_text(
        '<?xml version="1.0" encoding="utf-8"?>\n<configuration>\n'
        '<packageSources><clear />\n'
        f'<add key="OfficialGodot" value="{nupkgs}" />\n'
        '</packageSources></configuration>\n')
    # No solution is generated. This project has C# editor tools, while its exported payload is data-only.
    code, _, seconds = reference.run(
        [str(reference.DOTNET), "build", str(source / "CSharpReference.csproj"), "-c", "Debug"],
        logs / "build.log", cwd=source, env=env,
    )
    shared.require(code == 0, "C# build failed; see build.log")
    shared.require(not list(source.glob("*.sln")) and not list(source.glob("*.slnx")),
                   "data-only fixture unexpectedly acquired a solution")
    assembly = source / ".godot/mono/temp/bin/Debug/CSharpReference.dll"
    shared.require(assembly.is_file(), "C# assembly missing after build")
    return {"exit": code, "seconds": seconds, "assembly_sha256": shared.digest(assembly)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mono-archive", type=Path, default=reference.ZIP)
    parser.add_argument("--runtime-engine", type=Path,
                        default=ROOT / "tools/Godot.app/Contents/MacOS/Godot")
    parser.add_argument("--logs", type=Path,
                        default=ROOT / "logs/development/export-customization-csharp")
    args = parser.parse_args()
    logs = args.logs.resolve()
    logs.mkdir(parents=True, exist_ok=True)
    # Reuse the existing official archive digest, code-signature and SDK environment checks.
    reference.LOGS = logs
    with tempfile.TemporaryDirectory(prefix="godot-export-customization-csharp-") as directory:
        work = Path(directory).resolve()
        reference.WORK = work / "official"
        reference.WORK.mkdir()
        provenance = reference.provenance(args.mono_archive.resolve())
        engine, editor = reference.unpack(args.mono_archive.resolve(), provenance)
        env = reference.dotnet_env()
        sdk = subprocess.check_output([str(reference.DOTNET), "--version"], env=env, text=True).strip()
        source = work / "source"
        build = build_reference(source, engine, logs, env)
        acceptance = work / "acceptance"
        acceptance.mkdir()
        report = shared.verify(
            engine, source, logs, acceptance, managed=True,
            extra_env=env, runtime_engine=args.runtime_engine.resolve(),
        )
        report.update({"provenance": provenance, "editor": editor, "build": build, "dotnet_sdk": sdk,
                       "scope": "C# editor-only customization of a data-only PCK; no managed runtime publishing."})
    (logs / "evidence.json").write_text(json.dumps(report, indent=2) + "\n")
    print("EXPORT_CUSTOMIZATION_CSHARP_RESULT source=true cache=true hash=true disabled=true lifecycle=true")


if __name__ == "__main__":
    main()
