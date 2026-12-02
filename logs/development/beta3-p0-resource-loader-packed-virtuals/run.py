import json
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))
import dev
from parity import csharp_reference as ref

out = Path(sys.argv[1]).resolve()
out.mkdir()
lang = sys.argv[2]
ref.WORK = out / "work"
ref.WORK.mkdir()
ref.LOGS = out / "logs"
ref.LOGS.mkdir()
env = ref.dotnet_env()
report = {}
engine = None
project = None
if lang in ("csharp", "both"):
    archive = Path("/Users/brian/projects/MMORPG/godot-kotlin/tools/godot-mono/Godot_v4.8-beta3_mono_macos.arm64.zip")
    report["archive"] = ref.provenance(archive)
    engine, report["engine"] = ref.unpack(archive, report["archive"])
    project = ref.WORK / "reference"
    (project / "scripts").mkdir(parents=True)
    for name in ("LoaderPackingReference.cs", "BuildProfileLifetime.cs", "BuildProfileResourceLoader.cs", "BuildProfileImporter.cs", "TextImporter.cs"):
        shutil.copy2(ref.SOURCE / "scripts" / name, project / "scripts")
    for name in ("project.godot", "CSharpReference.csproj"):
        shutil.copy2(ref.SOURCE / name, project)
    packages = engine.parent.parent / "Resources/GodotSharp/Tools/nupkgs"
    (project / "nuget.config").write_text('<configuration><packageSources><clear/>'
        f'<add key="GodotSharp" value="{packages}" /></packageSources></configuration>\n')
    code, _, elapsed = ref.run([ref.DOTNET, "build", str(project / "CSharpReference.csproj"), "-c", "Debug"],
        out / "dotnet-build.log", cwd=project, env=env, timeout=120)
    report["dotnet_build"] = {"exit": code, "seconds": elapsed}
    if code:
        sys.exit(code)
    report["dotnet"] = subprocess.check_output([ref.DOTNET, "--version"], text=True).strip()
if lang in ("kotlin", "both"):
    report["kotlin_engine"] = subprocess.check_output([str(dev.ENGINE), "--version"], text=True).strip()
    report["engine_sha256"] = ref.sha256(dev.ENGINE)
report["tools_lock_sha256"] = ref.sha256(Path("tools.lock.json"))
scripts = {"csharp": "LoaderPackingReference.cs", "kotlin": "kotlin_resource_loader.kt"}
if lang == "both":
    report["cases"] = ref.compare_loader_packing(engine, project, env, dev)
    report["build_profile"] = ref.compare_editor_build_profile(engine, project, env, dev)
    report["passed"] = report["cases"]["passed"] and report["build_profile"]["passed"]
else:
    report.update(ref.run_editor_asset_workflow(engine, project, env, dev, "loader-packing", scripts,
        lambda workspace: None, languages=(lang,), editor_flags=("--disable-crash-handler",)))
    row = report[lang]
    report["passed"] = row.get("exit") == 0 and not row.get("diagnostics")
(out / "result.json").write_text(json.dumps(report, indent=2) + "\n")
print(json.dumps(report))
sys.exit(0 if report["passed"] else 1)
