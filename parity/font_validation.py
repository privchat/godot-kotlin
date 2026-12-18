#!/usr/bin/env python3
"""Run the official editor's dynamic-font importer against Kotlin and C#."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

from csharp_reference import DOTNET, LOCK, ROOT, SOURCE, run, sha256
from macos_passive import FIXTURES, require_dedicated_desktop, require_passive_observation, PASSIVE

FONT = "thirdparty/fonts/Inter_Regular.woff2"
PROBE = ROOT / "parity/font-validation/probe.gd"
SAMPLE = "probe-font.woff2"
EXPECTED = [
    f"FONT_VALIDATION_CASE step={step} valid={valid} payload=true callback=true primary_restored=true rid_released=true"
    for step, valid in (("accept", "true"), ("reject", "false"), ("recover", "true"))
] + ["FONT_VALIDATION_RESULT failures=0"]
REJECTION = f"ERROR: Error importing 'res://{SAMPLE}'."


def prepare(project, font, language, official):
    addon = project / "addons/font_validation"
    addon.mkdir(parents=True)
    (project / "scripts").mkdir()
    (project / SAMPLE).write_bytes(font)
    (project / "project.godot").write_text(
        'config_version=5\n[application]\nconfig/name="Font Validation Parity"\n'
        '[editor_plugins]\nenabled=PackedStringArray("res://addons/font_validation/plugin.cfg")\n'
        '[dotnet]\nproject/assembly_name="CSharpReference"\n'
    )
    (addon / "plugin.cfg").write_text('[plugin]\nname="Font validation parity"\nscript="probe.gd"\n')
    driver = PROBE.read_text()
    if language == "csharp":
        name = "FontValidationReference.cs"
        shutil.copy2(SOURCE / "scripts" / name, project / "scripts")
        shutil.copy2(SOURCE / "CSharpReference.csproj", project)
        packages = official / "Contents/Resources/GodotSharp/Tools/nupkgs"
        (project / "NuGet.Config").write_text(
            '<configuration><packageSources><clear />'
            f'<add key="GodotSharp" value="{packages.as_uri()}" />'
            '</packageSources></configuration>\n'
        )
        driver = driver.replace("kotlin_font_validation.kt", name)
    else:
        deployed = ROOT / "test-project"
        subprocess.run(["cp", "-cR", deployed / "addons/godot-kotlin", project / "addons/godot-kotlin"], check=True)
        shutil.copy2(deployed / "scripts/kotlin_font_validation.kt", project / "scripts")
    (addon / "probe.gd").write_text(driver)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine-source", type=Path, required=True)
    parser.add_argument("--official-mono-app", type=Path, required=True)
    parser.add_argument("--logs", type=Path, required=True)
    parser.add_argument("--language", choices=("kotlin", "csharp"), action="append")
    parser.add_argument("--metal-engine", type=Path, help="passive ordinary Godot executable")
    parser.add_argument("--metal-mono-engine", type=Path, help="passive .NET Godot executable")
    args = parser.parse_args()
    if args.metal_engine:
        require_dedicated_desktop()
    if bool(args.metal_engine) != bool(args.metal_mono_engine):
        parser.error("Supply both passive Metal executables")
    logs = args.logs.resolve()
    logs.mkdir(parents=True, exist_ok=True)
    revision = subprocess.check_output(["git", "-C", args.engine_source, "rev-parse", "HEAD"], text=True).strip()
    if revision != LOCK["engine_commit"]:
        raise SystemExit(f"Expected font source at {LOCK['engine_commit']}, got {revision}")
    font = subprocess.check_output(["git", "-C", args.engine_source, "show", f"{revision}:{FONT}"])
    originals = {"kotlin": ROOT / "tools/Godot.app", "csharp": args.official_mono_app.resolve(strict=True)}
    metal = args.metal_engine is not None
    metal_engines = {"kotlin": args.metal_engine, "csharp": args.metal_mono_engine}
    release = LOCK["godot_release"].replace("-", ".")
    results = {}
    for language in args.language or originals:
        with tempfile.TemporaryDirectory(prefix=f"godot-font-validation-{language}-") as name:
            scratch = Path(name)
            (scratch / "_sc_").touch()
            official = originals[language]
            app = scratch / "Godot.app"
            subprocess.run(["cp", "-cR", official, app], check=True)
            engine = app / "Contents/MacOS/Godot"
            if metal:
                source_engine = metal_engines[language].resolve(strict=True)
                if PASSIVE.encode() not in source_engine.read_bytes():
                    raise SystemExit(f"{source_engine} lacks passive window support")
                engine.unlink()
                shutil.copy2(source_engine, engine)
            version = subprocess.check_output([engine, "--headless", "--version"], text=True).strip()
            variant = ".mono" if language == "csharp" else ""
            flavor = "kotlin_passive" if metal else "official"
            if version != f"{release}{variant}.{flavor}.{revision[:9]}":
                raise SystemExit(f"Unexpected engine version {version!r}")
            project = scratch / "project"
            prepare(project, font, language, official)
            env = dict(os.environ, DOTNET_CLI_HOME=str(scratch / "dotnet"), DOTNET_ROOT=str(DOTNET.parent),
                       DOTNET_CLI_TELEMETRY_OPTOUT="1", DOTNET_NOLOGO="1", NUGET_PACKAGES=str(scratch / "packages"))
            env.pop("GODOT_KOTLIN_MANUAL_LOADER", None)
            if language == "csharp":
                built, _, _ = run([DOTNET, "build"], logs / "csharp-build.log", cwd=project, env=env, timeout=120)
                if built:
                    raise SystemExit("The C# font provider failed to build")
            common = ["--editor", "--path", project, "--quit-after", "1800", "--disable-crash-handler"]
            if metal:
                watcher = scratch / "watch"
                subprocess.run(["xcrun", "swiftc", "-module-cache-path", scratch / "swift-cache",
                                FIXTURES / "watch.swift", "-o", watcher], check=True)
                env[PASSIVE] = "1"
                command = [watcher, "40", engine, *common, "--single-window", "--audio-driver", "Dummy",
                           "--rendering-method", "mobile", "--rendering-driver", "metal", "--max-fps", "60",
                           "--", "--require-rendering-device"]
            else:
                command = [engine, "--headless", *common]
            code, output, _ = run(command, logs / f"{language}.log", env=env, timeout=50)
            trace = [line for line in output.splitlines() if line.startswith(("FONT_VALIDATION_CASE ", "FONT_VALIDATION_RESULT "))]
            frame = [line for line in output.splitlines() if line.startswith("FONT_VALIDATION_METAL ")]
            observed = require_passive_observation(output, language, code) if metal else None
            errors = [line for line in output.splitlines() if re.search(r"ERROR:|leaked at exit|Leaked instance", line)]
            passed = code == 0 and trace == EXPECTED and errors == [REJECTION]
            if metal:
                passed = bool(passed and len(frame) == 1 and observed and re.search(r"^Metal ", output, re.M))
            results[language] = {"passed": passed, "exit": code, "version": version,
                                 "binary_sha256": sha256(engine), "trace": trace, "diagnostics": errors,
                                 "frame": frame, "window_observation": observed[0] if observed else None}
            print(f"{language}: {'passed' if passed else 'failed'} ({code})")
    same_frame = results["kotlin"]["frame"] == results["csharp"]["frame"] if metal and len(results) == 2 else None
    passed = all(row["passed"] for row in results.values()) and same_frame is not False
    report = {"passed": passed, "font_source": FONT, "engine_commit": revision,
              "font_sha256": hashlib.sha256(font).hexdigest(), "metal_frame_matches": same_frame, "runs": results}
    (logs / "result.json").write_text(json.dumps(report, indent=2) + "\n")
    return int(not passed)


if __name__ == "__main__":
    raise SystemExit(main())
