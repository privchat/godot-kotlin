from pathlib import Path
import json
from runpy import run_path
import shutil
import subprocess
import sys

sys.path.insert(0, str(Path.cwd().resolve()))
from parity import csharp_reference as ref
probe = run_path(str(Path("parity/custom-export-errors/run.py").resolve()))
out = Path(sys.argv[1]).resolve()
out.mkdir(parents=True, exist_ok=True)
archive = Path(sys.argv[2]).resolve()
ref.WORK = out / "csharp-work"
ref.WORK.mkdir()
provenance = ref.provenance(archive)
binary, engine = ref.unpack(archive, provenance)
project = ref.WORK / "project"
project.mkdir()
scripts = project / "scripts"
scripts.mkdir()
for name in ("PortableDataExportReference.cs","BuildProfileLifetime.cs"):
    shutil.copy2(ref.SOURCE / "scripts" / name, scripts)
shutil.copy2(ref.SOURCE / "CSharpReference.csproj", project)
config = probe["portable"].PROJECT_CONFIG + '\n[dotnet]\nproject/assembly_name="CSharpReference"\n'
(project / "project.godot").write_text(config)
(project / "payload.tscn").write_text(probe["portable"].SCENE)
(project / "payload.gd").write_text(probe["portable"].PAYLOAD_SCRIPT)
nupkgs = binary.parent.parent / "Resources/GodotSharp/Tools/nupkgs"
(project / "nuget.config").write_text('<configuration><packageSources><clear/>' +
    f'<add key="GodotSharp" value="{nupkgs}" />' + '</packageSources></configuration>\n')
env = ref.dotnet_env()
steps = {}
for name,args in (
    ("build",[ref.DOTNET,"build",project/"CSharpReference.csproj","-c","Debug"]),
    ("import",[binary,"--headless","--editor","--path",project,"--import","--quit-after","150"]),
):
    code, output, elapsed = ref.run([str(arg) for arg in args],out/f"{name}.log",cwd=project,env=env,timeout=120)
    steps[name]={"exit":code,"seconds":elapsed}
    if code != 0:
        print(output)
        raise SystemExit(code)
result=probe["check"](binary,project,out/"probe",csharp_env=env)
(out/"csharp.json").write_text(json.dumps({"provenance":provenance,"engine":engine,"dotnet_sdk":
    subprocess.check_output([ref.DOTNET,"--version"],text=True).strip(),"steps":steps,"result":result},indent=2)+"\n")
print(result)
raise SystemExit(not result["passed"])
