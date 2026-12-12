"""Run native CPU 3D texture slice ownership against the locked standard and .NET editors."""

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
    scripts = {"csharp": "VolumeSliceHandoffReference.cs", "kotlin": "kotlin_volume_slice_handoff.kt"}
    expected = [
        f"TEXTURE_VOLUME_HANDOFF_ROUND round={round_} requested={0 if round_ == 1 else 2} "
        "typed=true artifact=true caller_live=true released=true texture_active=true"
        for round_ in range(3)
    ] + ["TEXTURE_VOLUME_HANDOFF_END disposed=true", "TEXTURE_VOLUME_HANDOFF_RESULT failures=0"]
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
        probe = workspace / "volume_slice_handoff.gd"
        probe.write_text((ROOT / "parity/texture-volume-handoff/probe.gd").read_text().replace(scripts["kotlin"], fixture))
        log = reference.LOGS / f"{language}.log"
        code, output, seconds = reference.run(
            [str(binary), "--headless", "--disable-crash-handler", "--path", str(workspace), "--script", str(probe)],
            log, env=env, timeout=60)
        trace = reference.prefixed(output, "TEXTURE_VOLUME_HANDOFF_")
        diagnostics = dev.engine_diagnostic_lines(output)
        artifacts = [{"name": file.name, "size": file.stat().st_size, "sha256": reference.sha256(file)}
                     for file in sorted(workspace.glob("volume_*.png"))]
        trial.update(exit=code, seconds=seconds, trace=trace, diagnostics=diagnostics,
                     artifacts=artifacts, log=log.name)
        trial["passed"] = (code == 0 and trace == expected and not diagnostics and len(artifacts) == 4
                           and not re.search(r"Leaked instance|leaked at exit", output))
        if language == "kotlin":
            trial["cleanup"] = reference.kotlin_instance_cleanup(output)
            trial["passed"] = trial["passed"] and trial["cleanup"] == dict(
                reference.EXPECTED_KOTLIN_CLEANUP, instance_create="1", instance_free="1")
    if "kotlin" in results and "csharp" in results:
        kotlin_artifacts = results["kotlin"].get("artifacts")
        csharp_artifacts = results["csharp"].get("artifacts")
        results["artifacts_match"] = kotlin_artifacts is not None and kotlin_artifacts == csharp_artifacts
    results["passed"] = all(results[language]["passed"] for language in languages) and results.get("artifacts_match", True)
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
        for name in ("VolumeSliceHandoffReference.cs", "BuildProfileLifetime.cs"):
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
