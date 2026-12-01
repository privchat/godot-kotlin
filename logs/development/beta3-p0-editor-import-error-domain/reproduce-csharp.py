from pathlib import Path
from runpy import run_path
import json
import shutil
import subprocess
import sys

sys.path.insert(0,str(Path.cwd().resolve()))
from parity import csharp_reference as ref

out=Path(sys.argv[1]).resolve()
out.mkdir(parents=True,exist_ok=True)
archive=Path(sys.argv[2]).resolve()
ref.WORK=out/"csharp-work"
ref.WORK.mkdir()
archive_provenance=ref.provenance(archive)
binary,engine=ref.unpack(archive,archive_provenance)
project=ref.WORK/"project"
(project/"scripts").mkdir(parents=True)
shutil.copy2(ref.SOURCE/"scripts/TextImporter.cs",project/"scripts/TextImporter.cs")
shutil.copy2(ref.SOURCE/"CSharpReference.csproj",project)
shutil.copy2(ref.SOURCE/"project.godot",project)
nupkgs=binary.parent.parent/"Resources/GodotSharp/Tools/nupkgs"
(project/"nuget.config").write_text(
    '<configuration><packageSources><clear/>' +
    f'<add key="GodotSharp" value="{nupkgs}" />' + '</packageSources></configuration>\n')
env=ref.dotnet_env()
steps={}
for name,args in (("build",[ref.DOTNET,"build",project/"CSharpReference.csproj","-c","Debug"]),
                  ("warmup",[binary,"--headless","--path",project,"--import","--quit-after","120"])):
    code,output,elapsed=ref.run([str(value) for value in args],out/f"{name}.log",cwd=project,env=env,timeout=120)
    steps[name]={"exit":code,"seconds":elapsed}
    if code:
        print(output)
        raise SystemExit(code)
checks=run_path(str(Path("parity/editor-import-error-domain/run.py").resolve()))
result=checks["check"](binary,project,out/"probe",fixture="TextImporter.cs",env=env)
(out/"csharp.json").write_text(json.dumps({"engine":engine,"provenance":archive_provenance,
    "dotnet_sdk":subprocess.check_output([ref.DOTNET,"--version"],text=True).strip(),"steps":steps,
    "assembly_sha256":ref.sha256(project/".godot/mono/temp/bin/Debug/CSharpReference.dll"),"result":result},indent=2)+"\n")
print(json.dumps(result))
raise SystemExit(not result["passed"])
