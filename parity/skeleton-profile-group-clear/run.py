"""Verify SkeletonProfile indexed texture clearing through official headless Godot."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
FIXTURE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import dev
from parity import csharp_reference as reference

SCRIPTS = {
    "native": "native_texture.gd",
    "csharp": "SkeletonProfileGroupClear.cs",
    "kotlin": "kotlin_skeleton_profile_group_clear.kt",
}
FIELDS = ("initial", "installed", "retained", "replaced", "rejected", "cleared", "released", "serialized",
          "repeat", "rebound", "propagated", "readonly", "disposed")
WITNESS = "SKELETON_PROFILE_GROUP_CLEAR " + " ".join(f"{name}=true" for name in FIELDS)


def prepare(language):
    project = reference.WORK / language
    (project / "scripts").mkdir(parents=True)
    name = SCRIPTS[language]
    if language == "csharp":
        for name_in_root in ("CSharpReference.csproj", "project.godot"):
            shutil.copy2(reference.SOURCE / name_in_root, project)
        shutil.copy2(reference.SOURCE / "scripts" / name, project / "scripts" / name)
    else:
        (project / "project.godot").write_text(
            'config_version=5\n[application]\nconfig/name="Skeleton profile texture clearing"\n'
            '[debug]\nfile_logging/enable_file_logging=false\n')
        if language == "kotlin":
            reference.stage_kotlin_extension(project, name, dev)
        else:
            shutil.copy2(FIXTURE / name, project / "scripts" / name)
    return project


def run_probe(language, engine, project, env):
    base = [str(engine), "--headless", "--disable-crash-handler", "--path", str(project)]
    warm_log = reference.LOGS / f"{language}-warmup.log"
    code, output, seconds = reference.run(
        base + ["--log-file", str(reference.LOGS / f"{language}-warmup-engine.log"),
                "--import", "--quit-after", "120"],
        warm_log, env=env, timeout=120)
    warm_diagnostics = dev.engine_diagnostic_lines(output)
    report = {"warmup_exit": code, "warmup_seconds": seconds, "warmup_log": warm_log.name,
              "warmup_diagnostics": warm_diagnostics, "passed": False}
    if code or warm_diagnostics:
        return report
    shutil.copy2(FIXTURE / "probe.gd", project)
    log = reference.LOGS / f"{language}-runtime.log"
    code, output, seconds = reference.run(
        base + ["--log-file", str(reference.LOGS / f"{language}-runtime-engine.log"),
                "--script", "res://probe.gd"],
        log, env=dict(env, GODOT_SKELETON_PROFILE_CLEAR_LANGUAGE=language), timeout=35)
    diagnostics = dev.engine_diagnostic_lines(output)
    trace = reference.prefixed(output, "SKELETON_PROFILE_GROUP_CLEAR ")
    expected_diagnostic = len(diagnostics) == 1 and 'Index p_group_idx = 2 is out of bounds (groups.size() = 2).' in diagnostics[0]
    report.update({"exit": code, "seconds": seconds, "diagnostics": diagnostics, "trace": trace, "log": log.name,
                   "passed": code == 0 and expected_diagnostic and trace == [WITNESS]})
    if language == "kotlin":
        report["cleanup"] = reference.kotlin_instance_cleanup(output)
        report["passed"] &= report["cleanup"] == reference.EXPECTED_KOTLIN_CLEANUP
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="new output directory")
    parser.add_argument("--language", choices=("all", *SCRIPTS), default="all")
    parser.add_argument("--mono-archive", type=Path, default=reference.ZIP)
    args = parser.parse_args()
    out = args.output.resolve()
    out.mkdir(parents=True)
    reference.WORK = out / "work"
    reference.WORK.mkdir()
    reference.LOGS = out / "logs"
    reference.LOGS.mkdir()
    languages = tuple(SCRIPTS) if args.language == "all" else (args.language,)
    env = reference.dotnet_env()
    env["DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE"] = "true"
    report = {"source_commit": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
              "tools_lock_sha256": reference.sha256(ROOT / "tools.lock.json"), "passed": True}
    if "native" in languages or "kotlin" in languages:
        report["standard_editor"] = {
            "version": subprocess.check_output([str(dev.ENGINE), "--headless", "--version"], text=True).strip(),
            "sha256": reference.sha256(dev.ENGINE),
            "signature_exit": reference.run(
                ["codesign", "--verify", "--deep", "--strict", str(dev.ENGINE.parents[2])],
                reference.LOGS / "standard-codesign.log")[0],
        }
        lock = json.loads((ROOT / "tools.lock.json").read_text())
        expected = lock["godot_release"].replace("-", ".") + ".official." + lock["engine_commit"][:9]
        report["passed"] &= report["standard_editor"]["version"] == expected and report["standard_editor"]["signature_exit"] == 0
    for language in languages:
        project = prepare(language)
        engine = dev.ENGINE
        if language == "csharp":
            archive = args.mono_archive.resolve()
            report["archive"] = reference.provenance(archive)
            engine, report["mono_editor"] = reference.unpack(archive, report["archive"])
            packages = engine.parent.parent / "Resources/GodotSharp/Tools/nupkgs"
            (project / "nuget.config").write_text('<configuration><packageSources><clear/>'
                f'<add key="GodotSharp" value="{packages}"/></packageSources></configuration>\n')
            code, _, elapsed = reference.run(
                [reference.DOTNET, "build", str(project / "CSharpReference.csproj"), "-c", "Debug"],
                reference.LOGS / "dotnet-build.log", cwd=project, env=env, timeout=120)
            report["dotnet_build"] = {"exit": code, "seconds": elapsed, "log": "dotnet-build.log"}
            report["passed"] &= code == 0
            if code:
                continue
        if language == "kotlin":
            report["native_library_sha256"] = reference.sha256(dev.DEPLOYED)
            report["passed"] &= report["native_library_sha256"] == reference.sha256(dev.BUILT)
        report[language] = run_probe(language, engine, project, env)
        report["passed"] &= report[language]["passed"]
    (out / "result.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
