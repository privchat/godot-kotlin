"""Run the canvas and Inspector object-menu workflow against the locked standard and .NET editors."""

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
    name = "editor-object-menus"
    scripts = {"csharp": "EditorObjectMenusReference.cs", "kotlin": "kotlin_editor_object_menus.kt"}
    expected = [
        "CSHARP_EDITOR_OBJECT_MENUS_SHARED hit=true position=true stale_canvas=true empty=true edited=true "
        "history=true rebound=true readonly=true cleanup=true",
        "CSHARP_EDITOR_OBJECT_MENUS_RESULT failures=0",
    ]

    def prepare(workspace):
        for filename in ("sample.tscn", "field.gd"):
            shutil.copy2(ROOT / "parity/editor-object-menus" / filename, workspace)

    probe = (ROOT / "parity/editor-object-menus/probe.gd").read_text()
    result = reference.run_editor_asset_workflow(engine, project, env, dev, name, scripts, prepare,
        editor_flags=("--disable-crash-handler",), languages=languages, probe_source=probe)
    for language in languages:
        trial = result.get(language)
        if not trial or "trace" not in trial:
            return result
        trial["passed"] = trial["exit"] == 0 and trial["trace"] == expected and not trial["diagnostics"]
        if language == "kotlin":
            log = (reference.LOGS / trial["log"]).read_text()
            handout = dict(re.findall(r"\b(conn_handouts|conn_handout_drops|conn_handout_live)=(\d+)", log))
            trial["menu_handouts"] = handout
            expected_cleanup = dict(reference.EXPECTED_KOTLIN_CLEANUP, instance_create="2", instance_free="2")
            trial["passed"] = (trial["passed"] and trial["cleanup"] == expected_cleanup
                and handout == {"conn_handouts": "2", "conn_handout_drops": "2", "conn_handout_live": "0"})
    result["passed"] = all(result[language]["passed"] for language in languages)
    return result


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
        for name in ("EditorObjectMenusReference.cs", "BuildProfileLifetime.cs"):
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
