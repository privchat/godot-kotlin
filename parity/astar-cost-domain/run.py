"""Check AStar callback costs through official beta3 headless route queries."""

import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
FIXTURE = ROOT / "parity/astar-cost-domain"
sys.path.insert(0, str(ROOT))
import dev
from parity import csharp_reference as reference

SCRIPTS = {
    "native": ("astar_cost_2d.gd", "astar_cost_3d.gd", "astar_cost_grid2d.gd"),
    "csharp": ("AStarCost2D.cs", "AStarCost3D.cs", "AStarCostGrid2D.cs"),
    "kotlin": ("kotlin_astar_cost_2d.kt", "kotlin_astar_cost_3d.kt", "kotlin_astar_cost_grid2d.kt"),
}
KINDS = ("2d", "3d", "grid2d")
OVERFLOW_CASES = ("wide_edge", "wide_estimate", "wide_negative")
RESULT = ["ASTAR_COST_RESULT failures=0"]


def expected_trace(language):
    overflow_route = "direct" if language == "kotlin" else "alternate"
    return [
        f"ASTAR_COST kind={kind} stock=direct weighted=alternate posinf=alternate negative=alternate "
        f"nan={'direct' if kind == 'grid2d' else 'alternate'} "
        + " ".join(f"{case}={overflow_route}" for case in OVERFLOW_CASES)
        + " inf_estimate=alternate finite_max=alternate recovered=alternate detached=true"
        for kind in KINDS
    ]


def prepare_project(lang, source):
    workspace = reference.WORK / lang
    (workspace / "scripts").mkdir(parents=True)
    if lang == "csharp":
        for name in ("CSharpReference.csproj", "project.godot"):
            shutil.copy2(source / name, workspace)
    else:
        (workspace / "project.godot").write_text(
            'config_version=5\n[application]\nconfig/name="AStar cost callback probe"\n'
            '[debug]\nfile_logging/enable_file_logging=false\n')
    for script in SCRIPTS[lang]:
        if lang == "kotlin" and script == SCRIPTS[lang][0]:
            reference.stage_kotlin_extension(workspace, script, dev)
        else:
            directory = source / "scripts" if lang == "csharp" else source
            shutil.copy2(directory / script, workspace / "scripts" / script)
    return workspace


def run_script(lang, engine, workspace, env):
    base = [str(engine), "--headless", "--disable-crash-handler", "--path", str(workspace)]
    warm_log = reference.LOGS / f"{lang}-warmup.log"
    warm_exit, warm_output, warm_seconds = reference.run(
        base + ["--log-file", str(reference.LOGS / f"{lang}-warmup-engine.log"),
                "--import", "--quit-after", "120"],
        warm_log, env=env, timeout=120)
    warm_diagnostics = dev.engine_diagnostic_lines(warm_output)
    result = {"passed": False, "warmup_exit": warm_exit, "warmup_seconds": warm_seconds,
              "warmup_log": warm_log.name, "warmup_diagnostics": warm_diagnostics}
    if warm_exit or warm_diagnostics:
        return result
    shutil.copy2(FIXTURE / "probe.gd", workspace / "probe.gd")
    log = reference.LOGS / f"{lang}-runtime.log"
    code, stdout, elapsed = reference.run(
        base + ["--log-file", str(reference.LOGS / f"{lang}-runtime-engine.log"), "--script", "res://probe.gd"],
        log, env=dict(env, GODOT_ASTAR_COST_LANGUAGE=lang), timeout=35)
    trace = reference.prefixed(stdout, "ASTAR_COST ")
    diagnostics = dev.engine_diagnostic_lines(stdout)
    markers = reference.prefixed(stdout, "ASTAR_COST_RESULT ")
    result.update({"exit": code, "seconds": elapsed, "trace": trace, "diagnostics": diagnostics,
                   "result": markers, "log": log.name,
                   "passed": code == 0 and trace == expected_trace(lang) and not diagnostics and markers == RESULT})
    if lang == "kotlin":
        cleanup = reference.kotlin_instance_cleanup(stdout)
        expected = dict(reference.EXPECTED_KOTLIN_CLEANUP, instance_create="3", instance_free="3")
        result["cleanup"] = cleanup
        result["passed"] &= cleanup == expected
    return result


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
        version = lock["godot_release"].replace("-", ".") + ".official." + lock["engine_commit"][:9]
        report["passed"] &= report["standard_editor"]["version"] == version and report["standard_editor"]["signature_exit"] == 0
    for lang in languages:
        if lang == "csharp":
            archive = args.mono_archive.resolve()
            report["archive"] = reference.provenance(archive)
            editor, report["mono_editor"] = reference.unpack(archive, report["archive"])
            workspace = prepare_project(lang, reference.SOURCE)
            packages = editor.parent.parent / "Resources/GodotSharp/Tools/nupkgs"
            (workspace / "nuget.config").write_text('<configuration><packageSources><clear/>'
                f'<add key="GodotSharp" value="{packages}"/></packageSources></configuration>\n')
            code, _, elapsed = reference.run(
                [reference.DOTNET, "build", str(workspace / "CSharpReference.csproj"), "-c", "Debug"],
                reference.LOGS / "dotnet-build.log", cwd=workspace, env=env, timeout=120)
            report["dotnet_build"] = {"exit": code, "seconds": elapsed, "log": "dotnet-build.log"}
            report["passed"] &= code == 0
            if code:
                continue
        else:
            editor = dev.ENGINE
            workspace = prepare_project(lang, dev.PROJECT / "scripts" if lang == "kotlin" else FIXTURE)
            if lang == "kotlin":
                report["native_library_sha256"] = reference.sha256(dev.DEPLOYED)
                report["passed"] &= report["native_library_sha256"] == reference.sha256(dev.BUILT)
        report[lang] = run_script(lang, editor, workspace, env)
        report["passed"] &= report[lang]["passed"]
    (out / "result.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
