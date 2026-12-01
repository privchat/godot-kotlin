import json
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path.cwd().resolve()))
from parity import csharp_reference as ref

run = Path(sys.argv[1]).resolve()
out = run / "csharp"
out.mkdir()
archive = Path(sys.argv[2]).resolve()
ref.WORK = out / "work"
ref.WORK.mkdir()
provenance = ref.provenance(archive)
engine, version = ref.unpack(archive, provenance)
project = ref.WORK / "project"
(project / "scripts").mkdir(parents=True)
for name in ("LoaderErrorDomainReference.cs", "LoaderErrorFallbackReference.cs"):
    shutil.copy2(run / name, project / "scripts")
for name in ("project.godot", "CSharpReference.csproj"):
    shutil.copy2(ref.SOURCE / name, project)
nupkgs = engine.parent.parent / "Resources/GodotSharp/Tools/nupkgs"
(project / "nuget.config").write_text('<configuration><packageSources><clear/>'
    f'<add key="GodotSharp" value="{nupkgs}" /></packageSources></configuration>\n')
driver = Path("parity/resource-loader-error-domain/probe.gd").read_text()
driver = driver.replace("kotlin_loader_error_domain.kt", "LoaderErrorDomainReference.cs")
driver = driver.replace("kotlin_loader_error_fallback.kt", "LoaderErrorFallbackReference.cs")
driver = driver.replace('for mode: String in MODES:', 'for mode: String in ["success", "legal"]:')
driver = driver.replace("\tloader = null", '\tloader.call("dispose_reference")\n\treplacement.call("dispose_reference")\n\tloader = null')
(project / "probe.gd").write_text(driver)
env = ref.dotnet_env()
report = {"engine": version, "archive": provenance, "dotnet": subprocess.check_output([ref.DOTNET, "--version"], text=True).strip()}
for name, command in (
    ("build", [ref.DOTNET, "build", project / "CSharpReference.csproj", "-c", "Debug"]),
    ("import", [engine, "--headless", "--path", project, "--import", "--quit-after", "120"]),
    ("probe", [engine, "--headless", "--path", project, "--script", project / "probe.gd"]),
):
    code, output, seconds = ref.run(list(map(str, command)), out / f"{name}.log", cwd=project, env=env, timeout=120)
    report[name] = {"exit": code, "seconds": seconds}
    if code:
        print(output)
        raise SystemExit(code)
    if name == "probe":
        report[name]["markers"] = [line for line in output.splitlines() if line.startswith("RESOURCE_LOADER_ERROR_")]
report["assembly_sha256"] = ref.sha256(project / ".godot/mono/temp/bin/Debug/CSharpReference.dll")
(out / "result.json").write_text(json.dumps(report, indent=2) + "\n")
print(json.dumps(report))
