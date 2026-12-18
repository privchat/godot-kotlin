"""Official 4.8 Inspector property menu with a non-tool script in both languages."""
import json
import os
import re
from pathlib import Path
import shutil
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from passive_tooltip_matrix import stage
from csharp_reference import SOURCE, ROOT, WORK, DOTNET, run, sha256


def main(out, inherited):
    out.mkdir(parents=True)
    app = WORK / "editor/Godot_mono.app"
    with tempfile.TemporaryDirectory() as tmp:
        scratch = Path(tmp)
        projects = stage(scratch, app / "Contents/Resources/GodotSharp", HERE / "accessors.gd",
                         "accessor_meta_store.kt", "AccessorMetaStore.cs", "Accessor")
        for name in ("ExportScalarStore.cs", "KFormat.cs"):
            shutil.copy2(SOURCE / "scripts" / name, projects["csharp"] / "scripts")
        shutil.copy2(ROOT / "test-project/scripts/export_scalar_store.kt", projects["kotlin"] / "scripts")
        home = scratch / "home"
        home.mkdir()
        env = dict(os.environ, ACC_INHERITED=str(int(inherited)), HOME=str(home), CFFIXED_USER_HOME=str(home), DOTNET_CLI_HOME=str(home),
                   DOTNET_ROOT=str(DOTNET.parent), DOTNET_CLI_TELEMETRY_OPTOUT="1", LANG="en_US.UTF-8",
                   DOTNET_GENERATE_ASPNET_CERTIFICATE="false", NUGET_PACKAGES=str(scratch / "packages"))
        if run([DOTNET, "build"], out / "build.log", cwd=projects["csharp"], env=env, timeout=90)[0]:
            raise SystemExit("C# fixture failed")
        for lang, project in projects.items():
            kt = lang == "kotlin"
            engine = (ROOT / "tools/Godot.app" if kt else app) / "Contents/MacOS/Godot"
            if run(["codesign", "--verify", "--deep", "--strict", engine.parents[2]],
                   out / f"{lang}-signature.log")[0]:
                raise SystemExit(f"{lang} signature failed")
            library = (project / "addons/godot-kotlin/bin/debug/libgodot_kotlin_binding.dylib" if kt else
                       project / ".godot/mono/temp/bin/Debug/CSharpReference.dll")
            (out / f"{lang}-inputs.json").write_text(json.dumps(
                {"engine": sha256(engine), "library": sha256(library)}, indent=2))
            plugin = project / "addons/accessors"
            plugin.mkdir(parents=True)
            (plugin / "plugin.cfg").write_text('[plugin]\nname="Accessors"\nscript="probe.gd"\n')
            (project / "probe.gd").rename(plugin / "probe.gd")
            scripts = ["accessor_meta_store.kt", "export_scalar_store.kt"] if kt else ["AccessorMetaStore.cs", "ExportScalarStore.cs"]
            (project / "level.tscn").write_text(f'''[gd_scene format=3]
[ext_resource type="Script" path="res://scripts/{scripts[0]}" id="1"]
[ext_resource type="Script" path="res://scripts/{scripts[1]}" id="2"]
[node name="Hero" type="Node2D"]
script = ExtResource("1")
hp = 67
title = "CAPTAIN"
[node name="Stats" type="Node2D" parent="."]
script = ExtResource("2")
lives = 27
count = 4294967296
ratio = 2.5
pace = 4.25
armed = false
speed = 41
stance = 2
label = "edited"
tag = &"changed"
''')
            if inherited:
                level = project / "level.tscn"
                base = level.read_text()
                for key, value in {"hp": 49, "title": '"PARENT"', "lives": 9, "count": 8589934592,
                                   "ratio": 0.25, "pace": 2.25, "armed": "true", "speed": 52, "stance": 0,
                                   "label": '"base"', "tag": '&"base"'}.items():
                    base = re.sub("^" + key + " = .*", f"{key} = {value}", base, flags=re.M)
                (project / "parent.tscn").write_text(base)
                original = level.read_text().splitlines()
                overrides = [line for line in original if not line.startswith(("[", "script ="))]
                level.write_text('[gd_scene format=3]\n[ext_resource type="PackedScene" path="res://parent.tscn" id="1"]\n'
                                 '[node name="Hero" instance=ExtResource("1")]\n' + "\n".join(overrides[:2]) +
                                 '\n[node name="Stats" parent="." index="0"]\n' + "\n".join(overrides[2:]) + "\n")
                shutil.copy2(project / "parent.tscn", out / f"{lang}-parent.tscn")
            plugins = ['"res://addons/accessors/plugin.cfg"']
            if kt:
                plugins.insert(0, '"res://addons/godot-kotlin/plugin.cfg"')
            with (project / "project.godot").open("a") as f:
                f.write('\n[editor_plugins]\nenabled=PackedStringArray(' + ','.join(plugins) + ')\n')
            cmd = [engine, "--headless", "--single-window", "--path", project, "--editor", "--quit-after", "600", "--max-fps", "60"]
            code, text, _ = run(cmd, out / (lang + ".log"), env=env, timeout=90)
            print(out.name, lang, code, text.count(" ok=true"))

            if (project / "reverted.tscn").exists():
                for name in ("level", "reverted"):
                    shutil.copy2(project / (name + ".tscn"), out / f"{lang}-{name}.tscn")
                run([engine, "--headless", "--path", project, "--script", HERE / "accessors_reload.gd",
                     "--quit-after", "100"], out / f"{lang}-reload.log", env=env, timeout=60)


if __name__ == "__main__":
    output = Path(sys.argv[1]).resolve()
    for case in ("plain", "inherited"):
        main(output / case, case == "inherited")
    from verify_accessors import verify
    verify(output)
