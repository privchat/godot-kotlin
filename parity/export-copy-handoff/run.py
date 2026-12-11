"""Compare stock PCK export copy handoff in the locked Standard and .NET editors."""

import argparse
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import dev
from parity import csharp_reference as reference

STOCK = ROOT / "parity/export-customization"
spec = importlib.util.spec_from_file_location("stock_export", STOCK / "run.py")
stock = importlib.util.module_from_spec(spec)
spec.loader.exec_module(stock)

ACCEPTED = '''[gd_scene load_steps=2 format=3]

[sub_resource type="Resource" id="Resource_nested"]
resource_name = "AuthorNested"

[node name="AuthorRoot" type="Node"]
metadata/payload = SubResource("Resource_nested")
metadata/state = "AuthorScene"

[node name="AuthorChild" type="Node" parent="."]
'''
DECLINED = '''[gd_scene format=3]

[node name="KeepRoot" type="Node"]

[node name="KeepChild" type="Node" parent="."]
'''


def prepare(project, engine, logs, env, managed):
    project.mkdir()
    config = stock.project_config(managed).replace("payload.tscn", "accepted.tscn")
    (project / "project.godot").write_text(config)
    (project / "export_presets.cfg").write_text(stock.PRESET)
    payload = project / "customization"
    payload.mkdir()
    for name, resource in (("direct", "AuthorDirect"), ("declined", "AuthorDeclined")):
        (payload / f"{name}.tres").write_text(stock.RESOURCE.replace("AuthorResource", resource))
    (payload / "accepted.tscn").write_text(ACCEPTED)
    (payload / "declined.tscn").write_text(DECLINED)
    addon = project / "addons/customization"
    addon.mkdir(parents=True)
    (addon / "plugin.cfg").write_text('[plugin]\nname="Export copy handoff"\nscript="plugin.gd"\n')
    build = None
    if managed:
        scripts = project / "scripts"
        scripts.mkdir()
        for name in ("ExportCopyHandoffReference.cs", "ExportCopyHandoffFactory.cs", "BuildProfileLifetime.cs"):
            shutil.copy2(reference.SOURCE / "scripts" / name, scripts)
        shutil.copy2(reference.SOURCE / "CSharpReference.csproj", project)
        packages = engine.parent.parent / "Resources/GodotSharp/Tools/nupkgs"
        (project / "nuget.config").write_text('<configuration><packageSources><clear/>'
            f'<add key="OfficialGodot" value="{packages}" /></packageSources></configuration>\n')
        code, _, seconds = reference.run([reference.DOTNET, "build", "CSharpReference.csproj", "-c", "Debug"],
            logs / "dotnet-build.log", cwd=project, env=env, timeout=120)
        stock.require(code == 0, "managed fixture compile")
        dll = project / ".godot/mono/temp/bin/Debug/CSharpReference.dll"
        build = {"exit": code, "seconds": seconds, "sha256": stock.digest(dll)}
        name = "ExportCopyHandoffFactory.cs"
    else:
        name = "kotlin_export_copy_handoff.kt"
        reference.stage_kotlin_extension(project, name, dev)
    (addon / "plugin.gd").write_text((HERE / "host.gd").read_text().replace("@SCRIPT@", f"res://scripts/{name}"))
    return config, build


def verify(engine, runtime_engine, output, logs, env, managed):
    project = output / "project"
    config, build = prepare(project, engine, logs, env, managed)
    authored = {path.name: stock.digest(path) for path in sorted((project / "customization").iterdir())}
    events = output / "callbacks.log"
    events.touch()
    env = dict(env, GODOT_KOTLIN_PIPELINE_LOG=str(events))
    for key in ("GODOT_KOTLIN_MANUAL_LOADER", "GODOT_KOTLIN_EDITOR_PROBE"):
        env.pop(key, None)
    stock.run(engine, project, ["--editor", "--quit-after", "120"], logs / "warmup.log", env)
    rows = {}
    activated = 'enabled=PackedStringArray("res://addons/customization/plugin.cfg")'
    for label in ("first", "cached", "disabled"):
        if label == "disabled":
            (project / "project.godot").write_text(config.replace(activated, "enabled=PackedStringArray()"))
        events.write_text("")
        pack = output / f"{label}.pck"
        native = stock.run(engine, project, ["--export-pack", "CPU Pack", str(pack)], logs / f"{label}-export.log", env)
        callbacks = events.read_text().splitlines()
        active = label != "disabled"
        if active:
            stock.require("EXPORT_COPY_REGISTERED" in native, "stock did not register callback")
            count = 3 if label == "first" else 0
            scenes = 2 if label == "first" else 0
            immediate = "managed" if managed else "true"
            stock.require(f"handoff:resources={count} declined=true immediate={immediate}" in callbacks, callbacks)
            stock.require(f"handoff:scenes={scenes} retired=true" in callbacks, callbacks)
        else:
            stock.require(not callbacks and "EXPORT_COPY_REGISTERED" not in native, "disabled export still called plugin")
        ledger = stock.shutdown(native) if active and not managed else {}
        if ledger:
            stock.require(ledger["owned_open"] == ledger["owned_released"] >= count, ledger)
        played = stock.run(runtime_engine, output, ["--main-pack", str(pack), "--script", str(HERE / "read.gd")],
            logs / f"{label}-pack.log", dict(env, GODOT_EXPORT_COPY_EXPECT="active" if active else "off"))
        stock.require("EXPORT_COPY_PACK resources=true nested=true scene=true declined=true" in played, played)
        rows[label] = {"pack_sha256": stock.digest(pack), "callbacks": callbacks, "shutdown": ledger, "passed": True}
    stock.require(rows["first"]["pack_sha256"] == rows["cached"]["pack_sha256"], "cache changed accepted output")
    stock.require(authored == {path.name: stock.digest(path) for path in sorted((project / "customization").iterdir())},
        "authored source bytes changed")
    addon = project / "addons/driver"
    addon.mkdir()
    shutil.copy2(STOCK / "lifecycle.gd", addon / "plugin.gd")
    if not managed:
        shutil.copy2(STOCK / "kotlin_ledger.gd", addon)
    (addon / "plugin.cfg").write_text('[plugin]\nname="Handoff lifecycle"\nscript="plugin.gd"\n')
    (project / "project.godot").write_text(config.replace(activated,
        'enabled=PackedStringArray("res://addons/driver/plugin.cfg")'))
    lifecycle = stock.run(engine, project, ["--editor", "--quit-after", "3600"], logs / "lifecycle.log", env)
    stock.require("EXPORT_CUSTOMIZATION_LIFECYCLE rounds=2 instances=true released=true" in lifecycle, lifecycle)
    return {"passed": True, "authored": authored, "exports": rows, "lifecycle_rounds": 2, "dotnet_build": build}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--mono-archive", type=Path, default=reference.ZIP)
    parser.add_argument("--language", choices=("both", "csharp", "kotlin"), default="both")
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True)
    reference.WORK = output / "work"
    reference.WORK.mkdir()
    reference.LOGS = output / "logs"
    reference.LOGS.mkdir()
    env = reference.dotnet_env()
    env["DOTNET_CLI_WORKLOAD_UPDATE_NOTIFY_DISABLE"] = "true"
    report = {"passed": False, "tools_lock_sha256": reference.sha256(ROOT / "tools.lock.json"), "cases": {}}
    runtime = dev.ENGINE
    try:
        sign, _, _ = reference.run(["codesign", "--verify", "--deep", "--strict", "--verbose=2", str(runtime.parents[2])],
            reference.LOGS / "official-standard-signature.log")
        stock.require(sign == 0, "Standard engine signature")
        version = subprocess.check_output([runtime, "--headless", "--version"], text=True).strip()
        stock.require(version == "4.8.stable.official.6b1d9928d", version)
        report["standard"] = {"version": version, "codesign_exit": sign, "sha256": stock.digest(runtime)}
        languages = ("csharp", "kotlin") if args.language == "both" else (args.language,)
        for language in languages:
            work = reference.WORK / language
            work.mkdir()
            logs = reference.LOGS / language
            logs.mkdir()
            if language == "csharp":
                archive = args.mono_archive.resolve()
                report["archive"] = reference.provenance(archive)
                engine, report["dotnet_engine"] = reference.unpack(archive, report["archive"])
            else:
                engine = runtime
                report["kotlin_binding_sha256"] = stock.digest(dev.DEPLOYED)
                stock.require(report["kotlin_binding_sha256"] == stock.digest(dev.BUILT), "Kotlin deployment differs")
            report["cases"][language] = verify(engine, runtime, work, logs, env, managed=language == "csharp")
        report["cases"]["passed"] = all(case["passed"] for case in report["cases"].values())
        report["passed"] = report["cases"]["passed"]
    except (RuntimeError, OSError, subprocess.SubprocessError) as error:
        report["failure"] = str(error)
    (output / "result.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
