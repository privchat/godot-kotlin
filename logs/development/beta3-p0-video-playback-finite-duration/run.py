from pathlib import Path
import json
import os
import shutil
import subprocess
import sys

sys.path.insert(0, str(Path.cwd()))
import dev
from parity import csharp_reference as ref

root = Path(sys.argv[1]).resolve()
root.mkdir()
kind = sys.argv[2]
ref.WORK = root / "work"
ref.WORK.mkdir()
ref.LOGS = root / "logs"
ref.LOGS.mkdir()
env = ref.dotnet_env()
info = {"headless": True, "tools_lock_sha256": ref.sha256(Path("tools.lock.json"))}
if kind in ("csharp", "both"):
    source = Path("/Users/brian/projects/MMORPG/godot-kotlin/tools/godot-mono/Godot_v4.8-beta3_mono_macos.arm64.zip")
    archive = info["mono_archive"] = ref.provenance(source)
    engine, info["mono_engine"] = ref.unpack(source, archive)
    project = ref.WORK / "reference"
    (project / "scripts").mkdir(parents=True)
    for file in ("KotlinProbeAudioPlayback.cs", "KotlinProbeVideoPlayback.cs", "KotlinProbeVideoStream.cs", "BuildProfileLifetime.cs"):
        shutil.copy2(ref.SOURCE / "scripts" / file, project / "scripts")
    for file in ("project.godot", "CSharpReference.csproj"):
        shutil.copy2(ref.SOURCE / file, project)
    packages = engine.parent.parent / "Resources/GodotSharp/Tools/nupkgs"
    (project / "nuget.config").write_text('<configuration><packageSources><clear/>'
        f'<add key="GodotSharp" value="{packages}" /></packageSources></configuration>\n')
    code, _, seconds = ref.run([ref.DOTNET, "build", str(project / "CSharpReference.csproj"), "-c", "Debug"],
        root / "dotnet.log", cwd=project, env=env, timeout=120)
    info["dotnet"] = {"build_exit": code, "seconds": seconds,
                      "version": subprocess.check_output([ref.DOTNET, "--version"], text=True).strip()}
    if code:
        sys.exit(code)
    code, _, seconds = ref.run([str(engine), "--headless", "--disable-crash-handler", "--path",
                                str(project), "--import", "--quit-after", "120"],
                               root / "import.log", env=env, timeout=60)
    info["import"] = {"exit": code, "seconds": seconds}
    if code:
        sys.exit(code)
    probe = project / "probe.gd"
    driver = Path("parity/media-playback-position/probe.gd").read_text()
    for stem, class_name in ref.SCRIPTS.items():
        driver = driver.replace(f"res://scripts/{stem}.kt", f"res://scripts/{class_name}.cs")
    probe.write_text(driver)
if kind == "both":
    info["cases"] = ref.compare_reference_script(
        "media-playback-position", "MEDIA_POSITION_SHARED ", [
            "MEDIA_POSITION_SHARED route=true ordinary=true recovered=true duration=true detached=true released=true",
        ], engine, project, env, dev)
    info["passed"] = info["cases"]["passed"]
else:
    options = []
    if kind == "csharp":
        options = ["--", "--csharp"]
    else:
        baseline = os.environ.get("GODOT_R116_BASELINE")
        engine, project = dev.ENGINE, dev.PROJECT
        if baseline:
            checkout = Path(baseline).resolve()
            engine = checkout / "tools/Godot.app/Contents/MacOS/Godot"
            project = checkout / "test-project"
        probe = Path("parity/media-playback-position/probe.gd").resolve()
        info["engine"] = subprocess.check_output([str(engine), "--version"], text=True).strip()
        info["engine_sha256"] = ref.sha256(engine)
    args = [str(engine), "--headless", "--disable-crash-handler", "--path", str(project),
            "--quit-after", "600", "--script", str(probe), *options]
    code, output, elapsed = ref.run(args, ref.LOGS / "probe.log", env=env, timeout=45)
    info["case"] = {"exit": code, "seconds": elapsed, "markers": ref.prefixed(output, "MEDIA_POSITION_"),
                    "diagnostics": dev.engine_diagnostic_lines(output)}
    info["passed"] = code == 0 and not info["case"]["diagnostics"]
(root / "result.json").write_text(json.dumps(info, indent=2) + "\n")
print(json.dumps(info))
sys.exit(0 if info["passed"] else 1)
