"""Run the native Inspector Resource clipboard workflow against the locked standard and .NET editors."""

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import dev
from parity import csharp_reference as reference


def compare(engine, project, env, languages):
    name = "inspector-clipboard-resource"
    scripts = {
        "csharp": "InspectorClipboardResourceReference.cs",
        "kotlin": "kotlin_inspector_clipboard_resource.kt",
    }
    expected = ["CSHARP_INSPECTOR_CLIPBOARD_RESOURCE clipboard=true exact=true retained=true scalar=true "
                "nil=true node=true ref=true explicit=true pasted=true "
                "held_on_exit=true owner_release=true"]
    probe = (ROOT / "parity/inspector-clipboard-resource/probe.gd").read_text()
    result = reference.run_editor_asset_workflow(
        engine, project, env, dev, name, scripts, lambda workspace: None,
        editor_flags=("--disable-crash-handler",), languages=languages, probe_source=probe,
    )
    result["passed"] = all(
        result.get(lang, {}).get("exit") == 0 and result[lang]["trace"] == expected
        and not result[lang]["diagnostics"] for lang in languages
    )
    composite = "INSPECTOR_CLIPBOARD_COMPOSITE typed=true detached=true explicit=true owner_exit=true legacy=true"
    for lang in languages:
        item = result.get(lang, {})
        if "log" in item:
            item["composite"] = reference.prefixed(
                (reference.LOGS / item["log"]).read_text(), "INSPECTOR_CLIPBOARD_COMPOSITE ")
            item["replay"] = reference.prefixed(
                (reference.LOGS / item["log"]).read_text(), "INSPECTOR_CLIPBOARD_REPLAY ")
        replay = "INSPECTOR_CLIPBOARD_REPLAY exact=true retained=true preserved=true cleared=true"
        result["passed"] = result["passed"] and item.get("composite") == [composite] and item.get("replay") == [replay]
    if "kotlin" in languages and "exit" in result.get("kotlin", {}):
        item = result["kotlin"]
        lines = (reference.LOGS / item["log"]).read_text().splitlines()
        item["legacy_refused"] = "INSPECTOR_CLIPBOARD_LEGACY resource_refused=true" in lines
        item["replay_guard"] = "INSPECTOR_CLIPBOARD_REPLAY_GUARD legacy=true released=true" in lines
        result["passed"] = (result["passed"] and item["legacy_refused"] and item["replay_guard"]
                            and item["cleanup"] == reference.EXPECTED_KOTLIN_CLEANUP)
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
        for name in ("InspectorClipboardResourceReference.cs", "BuildProfileLifetime.cs"):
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
