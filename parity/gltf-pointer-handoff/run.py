"""Run native GLB animation pointer ownership against the locked standard and .NET editors."""

import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import dev
from parity import csharp_reference as reference


def compare(engine, project, env, languages):
    scripts = {"csharp": "GltfAnimationPointerReference.cs", "kotlin": "kotlin_gltf_pointer_ownership.kt"}
    expected = [
        f"GLTF_POINTER_HANDOFF_ROUND round={round_} artifact=true imported=true refused=true mappings=2 released=true registered=true"
        for round_ in range(2)
    ] + ["GLTF_POINTER_HANDOFF_END unregistered=true", "GLTF_POINTER_HANDOFF_RESULT failures=0"]
    results = {}
    for language in languages:
        fixture = scripts[language]
        workspace = project
        if language == "kotlin":
            workspace = reference.WORK / "kotlin"
            workspace.mkdir()
            (workspace / "project.godot").write_text("config_version=5\n")
            reference.stage_kotlin_extension(workspace, fixture, dev)
        binary = engine if language == "csharp" else dev.ENGINE
        warmup = reference.LOGS / f"{language}-warmup.log"
        code, output, seconds = reference.run(
            [str(binary), "--headless", "--disable-crash-handler", "--path", str(workspace), "--import", "--quit-after", "120"],
            warmup, env=env, timeout=60)
        trial = results[language] = {"warmup_exit": code, "warmup_seconds": seconds, "warmup_log": warmup.name,
                                      "warmup_diagnostics": dev.engine_diagnostic_lines(output)}
        if code or trial["warmup_diagnostics"]:
            trial["passed"] = False
            continue
        shutil.copy2(ROOT / "parity/gltf-animation-pointer/probe.gd", workspace / "gltf_animation_pointer_base.gd")
        probe = workspace / "gltf_pointer_handoff.gd"
        probe.write_text((ROOT / "parity/gltf-pointer-handoff/probe.gd").read_text().replace("@SCRIPT@", f"res://scripts/{fixture}"))
        log = reference.LOGS / f"{language}.log"
        code, output, seconds = reference.run(
            [str(binary), "--headless", "--disable-crash-handler", "--path", str(workspace), "--script", str(probe)],
            log, env=env, timeout=60)
        trace = reference.prefixed(output, "GLTF_POINTER_HANDOFF_")
        warnings = dev.gltf_animation_pointer_warnings(output)
        diagnostics = dev.engine_diagnostic_lines(output)
        artifacts = [{"name": file.name, "size": file.stat().st_size, "sha256": reference.sha256(file)}
                     for file in sorted(workspace.glob("pointer_*.glb"))]
        trial.update(exit=code, seconds=seconds, trace=trace, warnings=warnings, diagnostics=diagnostics,
                     artifacts=artifacts, log=log.name)
        trial["passed"] = (code == 0 and trace == expected and not diagnostics and len(artifacts) == 2
                           and dev.valid_gltf_animation_pointer_warnings(warnings)
                           and not re.search(r"Leaked instance|leaked at exit", output))
        if language == "kotlin":
            trial["cleanup"] = reference.kotlin_instance_cleanup(output)
            trial["passed"] = trial["passed"] and trial["cleanup"] == dict(
                reference.EXPECTED_KOTLIN_CLEANUP, instance_create="5", instance_free="5")
    results["passed"] = all(results[language]["passed"] for language in languages)
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="new output directory")
    parser.add_argument("--mono-archive", type=Path, default=reference.ZIP)
    parser.add_argument("--language", choices=("both", "csharp", "kotlin"), default="both")
    args = parser.parse_args()
    languages = ("csharp", "kotlin") if args.language == "both" else (args.language,)
    output = args.output.resolve()
    output.mkdir(parents=True)
    reference.WORK = output / "work"
    reference.WORK.mkdir()
    reference.LOGS = output / "logs"
    reference.LOGS.mkdir()
    env = reference.dotnet_env()
    env["DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE"] = "true"
    report = {"tools_lock_sha256": reference.sha256(ROOT / "tools.lock.json"), "passed": False}
    engine = None
    project = None
    if "csharp" in languages:
        archive = args.mono_archive.resolve()
        report["archive"] = reference.provenance(archive)
        engine, report["engine"] = reference.unpack(archive, report["archive"])
        project = reference.WORK / "reference"
        (project / "scripts").mkdir(parents=True)
        for name in ("GltfAnimationPointerReference.cs", "BuildProfileLifetime.cs"):
            shutil.copy2(reference.SOURCE / "scripts" / name, project / "scripts")
        for name in ("project.godot", "CSharpReference.csproj"):
            shutil.copy2(reference.SOURCE / name, project)
        packages = engine.parent.parent / "Resources/GodotSharp/Tools/nupkgs"
        (project / "nuget.config").write_text('<configuration><packageSources><clear/>'
            f'<add key="GodotSharp" value="{packages}" /></packageSources></configuration>\n')
        code, _, seconds = reference.run(
            [reference.DOTNET, "build", str(project / "CSharpReference.csproj"), "-c", "Debug"],
            reference.LOGS / "dotnet-build.log", cwd=project, env=env, timeout=120)
        report["dotnet_build"] = {"exit": code, "seconds": seconds, "log": "dotnet-build.log"}
        if code:
            (output / "result.json").write_text(json.dumps(report, indent=2) + "\n")
            return code
        report["dotnet"] = subprocess.check_output([reference.DOTNET, "--version"], text=True).strip()
    kotlin_provenance = True
    if "kotlin" in languages:
        report["kotlin_engine"] = subprocess.check_output([str(dev.ENGINE), "--headless", "--version"], text=True).strip()
        report["kotlin_engine_sha256"] = reference.sha256(dev.ENGINE)
        report["kotlin_library_sha256"] = reference.sha256(dev.DEPLOYED)
        report["kotlin_built_deploy_match"] = report["kotlin_library_sha256"] == reference.sha256(dev.BUILT)
        codesign, _, _ = reference.run(
            ["codesign", "--verify", "--deep", "--strict", "--verbose=2", str(dev.ENGINE.parents[2])],
            reference.LOGS / "official-engine-codesign.log")
        report["kotlin_engine_codesign_exit"] = codesign
        kotlin_provenance = report["kotlin_built_deploy_match"] and codesign == 0
    report["cases"] = compare(engine, project, env, languages)
    report["passed"] = report["cases"]["passed"] and kotlin_provenance
    (output / "result.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
