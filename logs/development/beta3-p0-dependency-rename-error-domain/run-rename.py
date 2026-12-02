import json
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))
import dev
from parity import csharp_reference as ref

out = Path(sys.argv[1]).resolve()
out.mkdir(exist_ok=True)
lang = sys.argv[2]
ref.WORK = out / "work"
ref.WORK.mkdir(exist_ok=True)
env = ref.dotnet_env()
report = {}
if lang == "csharp":
    archive = Path(sys.argv[3])
    report["archive"] = ref.provenance(archive)
    engine, report["engine"] = ref.unpack(archive, report["archive"])
    project = ref.WORK / "reference"
    (project / "scripts").mkdir(parents=True)
    for name in ("DependencyRenameLoader.cs", "BuildProfileLifetime.cs"):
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
    modes = ("success", "legal")
    script = "DependencyRenameLoader.cs"
else:
    engine = dev.ENGINE
    report["engine"] = subprocess.check_output([engine, "--version"], text=True).strip()
    modes = ("success", "legal", "wrap-zero", "negative-wrap-zero")
    script = "kotlin_resource_loader.kt"
report["tools_lock_sha256"] = ref.sha256(Path("tools.lock.json"))
report["cases"] = {}
for mode in modes:
    workspace = ref.WORK / mode
    if lang == "csharp":
        shutil.copytree(project, workspace)
    else:
        workspace.mkdir()
        (workspace / "project.godot").write_text('config_version=5\n[application]\nconfig/name="Rename error domain"\n'
            '[rendering]\nrenderer/rendering_method="gl_compatibility"\n')
        ref.stage_kotlin_extension(workspace, script, dev)
    commands = {}
    args = [str(engine), "--headless", "--disable-crash-handler", "--path", str(workspace), "--language", "en"]
    code, _, elapsed = ref.run(args + ["--import", "--quit-after", "120"], out / f"{mode}-warmup.log", env=env, timeout=120)
    commands["warmup"] = {"exit": code, "seconds": elapsed}
    report["cases"][mode] = commands
    if code:
        continue
    addon = workspace / "addons/rename_probe"
    addon.mkdir(parents=True)
    driver = Path("parity/csharp-dependencyrename/probe.gd").read_text()
    if lang == "csharp":
        # Exercise the same engine callback and dispose managed wrapper before checking ownership.
        driver = driver.replace("loader = null", "loader = null")  # The ordinary test collects wrappers.
    (addon / "probe.gd").write_text(driver.replace("@SCRIPT@", f"res://scripts/{script}"))
    (addon / "plugin.cfg").write_text('[plugin]\nname="Dependency rename"\nscript="probe.gd"\n')
    with (workspace / "project.godot").open("a") as settings:
        settings.write('\n[editor_plugins]\nenabled=PackedStringArray("res://addons/rename_probe/plugin.cfg")\n')
    run_env = dict(env, GODOT_DEPENDENCY_RENAME_RESULT="" if mode == "success" else mode)
    code, output, elapsed = ref.run(args + ["--editor", "--max-fps", "60", "--quit-after", "900"],
        out / f"{mode}.log", env=run_env, timeout=45)
    commands["probe"] = {"exit": code, "seconds": elapsed,
        "trace": [line for line in output.splitlines() if line.startswith("CSHARP_DEPENDENCYRENAME")]}
    owner = workspace / "dependency_owner.kres"
    if owner.is_file():
        commands["owner"] = owner.read_text()
    print(mode, commands, flush=True)
(out / "result.json").write_text(json.dumps(report, indent=2) + "\n")
sys.exit(0 if all(row["warmup"]["exit"] == 0 and row["probe"]["exit"] == 0 for row in report["cases"].values()) else 1)
