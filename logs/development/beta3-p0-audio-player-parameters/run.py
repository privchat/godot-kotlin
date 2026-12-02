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
env = ref.dotnet_env()
report = {"side": lang}
project = out / "project"
(project / "scripts").mkdir(parents=True)
if lang == "csharp":
    archive = Path("/Users/brian/projects/MMORPG/godot-kotlin/tools/godot-mono/Godot_v4.8-beta3_mono_macos.arm64.zip")
    report["archive"] = ref.provenance(archive)
    engine, report["engine"] = ref.unpack(archive, report["archive"])
    scripts = ("AudioPlayerParametersStream.cs", "AudioPlayerParametersPlayback.cs")
    for name in (*scripts, "BuildProfileLifetime.cs", "AudioPlayerParametersLifetime.cs"):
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
else:
    engine = dev.ENGINE
    report["engine"] = subprocess.check_output([str(engine), "--version"], text=True).strip()
    scripts = ("kotlin_audio_parameters.kt", "kotlin_probe_audio_playback.kt")
    (project / "project.godot").write_text("config_version=5\n")
    (project / "scripts").rmdir()
    ref.stage_kotlin_extension(project, scripts[0], dev)
    (project / ".godot").mkdir(exist_ok=True)
    (project / ".godot/extension_list.cfg").write_text("res://addons/godot-kotlin/godot_kotlin.gdextension\n")
    shutil.copy2(dev.PROJECT / "scripts" / scripts[1], project / "scripts")
source = Path("parity/audio-player-parameters/probe.gd").read_text()
driver = project / "probe.gd"
driver.write_text(source.replace("@STREAM@", "res://scripts/" + scripts[0]).replace("@PLAYBACK@", "res://scripts/" + scripts[1]))
code, output, elapsed = ref.run([str(engine), "--headless", "--audio-driver", "Dummy", "--disable-crash-handler",
    "--path", str(project), "--script", str(driver), "--max-fps", "60"], out / "engine.log", env=env, timeout=35)
report.update(exit=code, trace=ref.prefixed(output, "AUDIO_TUNING"), diagnostics=dev.engine_diagnostic_lines(output), seconds=elapsed)
if lang == "kotlin":
    report["cleanup"] = ref.kotlin_instance_cleanup(output)
(out / "result.json").write_text(json.dumps(report, indent=2) + "\n")
print(json.dumps(report))
sys.exit(code or int(bool(report["diagnostics"])))
