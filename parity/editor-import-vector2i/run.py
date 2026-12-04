"""Run the EditorImportPlugin Vector2i options against the locked standard and .NET editors."""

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
    name = "editor-import-vector2i"
    scripts = {"csharp": "EditorImportVectorReference.cs", "kotlin": "kotlin_editor_import_vector.kt"}
    expected = [
        "CSHARP_EDITOR_IMPORT_VECTOR2I_EXTENSIONS packed=true",
        "CSHARP_EDITOR_IMPORT_VECTOR2I default=true first=true vector=true inspector=true refused=true recovered=true cleanup=true",
        "CSHARP_EDITOR_IMPORT_VECTOR2I_RESULT failures=0",
    ]

    def prepare(workspace):
        (workspace / "tiles.r190crop").write_text("fixture\n")
        (workspace / "park.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg" width="2" height="2"/>')
        if (workspace / "scripts/kotlin_scene_vector_refusal.kt").exists():
            (workspace / "scene.r190scene").write_text("fixture\n")

    probe = (ROOT / "parity/editor-import-vector2i/probe.gd").read_text()
    scene = ROOT / "test-project/scripts/kotlin_scene_vector_refusal.kt"
    extra = (scene.name,) if scene.is_file() else ()
    result = reference.run_editor_asset_workflow(engine, project, env, dev, name, scripts, prepare,
        editor_flags=("--disable-crash-handler",), languages=languages, probe_source=probe, extra_kotlin_scripts=extra)
    reference.record_editor_artifacts(result, name, "artifact-*.png")
    for language in languages:
        trial = result.get(language)
        if not trial or "trace" not in trial:
            return result
        raw = (reference.LOGS / trial["log"]).read_text()
        expected_error = "ERROR: Error importing 'res://tiles.r190crop'."
        before, begin, tail = raw.partition("VECTOR2I_EXPECTED_INVALID_BEGIN")
        interval, end, after = tail.partition("VECTOR2I_EXPECTED_INVALID_END")
        trial["expected_refusal"] = bool(begin and end) and interval.count(expected_error) == 2
        trial["diagnostics"] = dev.export_log_errors(before + after)
        trial["expected_refusal_diagnostics"] = dev.export_log_errors(interval)
        trial["passed"] = (trial["exit"] == 0 and trial["trace"] == expected and trial["expected_refusal"]
            and trial["expected_refusal_diagnostics"] == [expected_error, expected_error]
            and not trial["diagnostics"] and len(trial["artifacts"]) == 3)
        if language == "kotlin":
            trial["metadata"] = reference.prefixed(raw, "KOTLIN_EDITOR_IMPORT_VECTOR2I_METADATA")
            trial["math_refusal"] = reference.prefixed(raw, "KOTLIN_EDITOR_IMPORT_MATH_REFUSAL")
            trial["scene_refusal"] = reference.prefixed(raw, "KOTLIN_SCENE_VECTOR2I_REFUSAL")
            trial["scene_extensions"] = reference.prefixed(raw, "KOTLIN_SCENE_VECTOR2I_EXTENSIONS")
            wanted = dict(reference.EXPECTED_KOTLIN_CLEANUP)
            if extra:
                wanted.update(instance_create="2", instance_free="2")
                trial["passed"] = (trial["passed"]
                    and trial["scene_refusal"] == ["KOTLIN_SCENE_VECTOR2I_REFUSAL atomic=true cleanup=true"]
                    and trial["scene_extensions"] == ["KOTLIN_SCENE_VECTOR2I_EXTENSIONS packed=true typed=true"])
            trial["passed"] = (trial["passed"] and trial["cleanup"] == wanted
                and trial["metadata"] == ["KOTLIN_EDITOR_IMPORT_VECTOR2I_METADATA typed=true"]
                and trial["math_refusal"] == ["KOTLIN_EDITOR_IMPORT_MATH_REFUSAL before_dispatch=true schema_atomic=true"])
    result["passed"] = all(result[language]["passed"] for language in languages)
    if result["passed"] and len(languages) == 2:
        result["artifacts_match"] = result["csharp"]["artifacts"] == result["kotlin"]["artifacts"]
        result["passed"] = result["artifacts_match"]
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
        for name in ("EditorImportVectorReference.cs", "BuildProfileLifetime.cs"):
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
