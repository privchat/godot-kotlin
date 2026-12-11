#!/usr/bin/env python3
"""Compare an in-process WebRTC mesh lifecycle on the locked native and .NET engines."""

import argparse
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
from xml.sax.saxutils import quoteattr

ROOT = Path(__file__).resolve().parent.parent
EXPECTED = "WEBRTC_MESH_RESULT created_channels=3 peers=2 reconnect=true failures=0"


def run(command, project, env, *, timeout=120):
    result = subprocess.run(command, cwd=project, env=env, text=True, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, timeout=timeout)
    print(result.stdout, end="", flush=True)
    if result.returncode:
        raise RuntimeError(f"{Path(command[0]).name} exited {result.returncode}")
    return result.stdout


def verify(output, version):
    assert version in output and EXPECTED in output
    assert "SCRIPT ERROR:" not in output and "ObjectDB instances leaked" not in output
    errors = re.findall(r"^ERROR:.*$", output, flags=re.MULTILINE)
    assert len(errors) == 1 and "CH_UNRELIABLE" in errors[0], errors


def run_csharp(app, dotnet):
    engine = app / "Contents/MacOS/Godot"
    packages = app / "Contents/Resources/GodotSharp/Tools/nupkgs"
    with tempfile.TemporaryDirectory(prefix="godot-webrtc-mesh-csharp-") as temporary:
        project = Path(temporary).resolve()
        (project / "scripts").mkdir()
        (project / "scene").mkdir()
        for fixture in sorted((ROOT / "parity/webrtc-mesh").glob("*.cs")):
            shutil.copy2(fixture, project / "scripts")
        for filename in ("webrtc_mesh_probe.gd", "webrtc_mesh_probe.tscn"):
            shutil.copy2(ROOT / "test-project/scene" / filename, project / "scene")
        (project / "project.godot").write_text(
            '[application]\nconfig/name="WebRTC Mesh Probe"\n'
            '[dotnet]\nproject/assembly_name="MeshProbe"\n'
            '[rendering]\nrenderer/rendering_method="gl_compatibility"\n')
        (project / "MeshProbe.csproj").write_text(
            '<Project Sdk="Godot.NET.Sdk/4.8.0-beta.3">\n'
            '<PropertyGroup><TargetFramework>net10.0</TargetFramework>'
            '<EnableDynamicLoading>true</EnableDynamicLoading></PropertyGroup>\n</Project>\n')
        (project / "NuGet.Config").write_text(
            f'<configuration><packageSources><clear/><add key="Godot" value={quoteattr(str(packages))}/>'
            '</packageSources></configuration>\n')
        home = project / "home"
        home.mkdir()
        env = dict(os.environ, HOME=str(home), DOTNET_ROOT=str(dotnet.parent), DOTNET_CLI_HOME=str(home),
                   DOTNET_CLI_TELEMETRY_OPTOUT="1", DOTNET_NOLOGO="1", NUGET_PACKAGES=str(home / "packages"),
                   GODOT_KOTLIN_MESH_CSHARP="1")
        run([str(dotnet), "build", "--no-incremental"], project, env)
        output = run([str(engine), "--headless", "--path", str(project), "res://scene/webrtc_mesh_probe.tscn"], project, env)
        verify(output, "4.8.stable.mono.official.6b1d9928d")


def run_kotlin(app):
    engine = app / "Contents/MacOS/Godot"
    fixture = ROOT / "test-project"
    with tempfile.TemporaryDirectory(prefix="godot-webrtc-mesh-kotlin-") as temporary:
        project = Path(temporary).resolve()
        for directory in ("scripts", "scene", ".godot", "home"):
            (project / directory).mkdir()
        for filename in ("kotlin_webrtc_channel_widths.kt", "kotlin_webrtc_mesh_connection.kt", "kotlin_webrtc_mesh_owner.kt"):
            shutil.copy2(fixture / "scripts" / filename, project / "scripts")
        for filename in ("webrtc_mesh_probe.gd", "webrtc_mesh_probe.tscn"):
            shutil.copy2(fixture / "scene" / filename, project / "scene")
        shutil.copytree(fixture / "addons/godot-kotlin", project / "addons/godot-kotlin")
        (project / ".godot/extension_list.cfg").write_text("res://addons/godot-kotlin/godot_kotlin.gdextension\n")
        (project / "project.godot").write_text(
            '[application]\nconfig/name="WebRTC Mesh Probe"\n'
            '[rendering]\nrenderer/rendering_method="gl_compatibility"\n')
        env = dict(os.environ, HOME=str(project / "home"))
        env.pop("GODOT_KOTLIN_MESH_CSHARP", None)
        output = run([str(engine), "--headless", "--path", str(project), "--quit-after", "600",
                      "res://scene/webrtc_mesh_probe.tscn"], project, env)
        verify(output, "4.8.stable.official.6b1d9928d")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    inputs = parser.add_mutually_exclusive_group(required=True)
    inputs.add_argument("--godot-app", type=Path)
    inputs.add_argument("--dotnet-app", type=Path)
    parser.add_argument("--dotnet", type=Path, default=Path("/usr/local/share/dotnet/dotnet"))
    args = parser.parse_args()
    if args.dotnet_app:
        run_csharp(args.dotnet_app.resolve(), args.dotnet.resolve())
    else:
        run_kotlin(args.godot_app.resolve())
    print("webrtc-mesh: passed")


if __name__ == "__main__":
    main()
