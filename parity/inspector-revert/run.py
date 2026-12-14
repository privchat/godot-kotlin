"""Exercise native EditorProperty edits and UndoRedo in clean, temporary Godot projects."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parent))
from passive_tooltip_matrix import stage
from csharp_reference import DOTNET, ROOT, SOURCE, run
from macos_passive import FIXTURES, OBSERVATION, PASSIVE, sha256
from macos_video_reference import version

query = """var binding: KotlinScript = target.get_script()
	var expected := {"lives": "-2147483648:2147483647", "speed": "-2147483648:2147483647", "stance": "0:2", "count": "", "unknown": "", "position": ""}
	for key in expected:
		_check(binding.kotlin_integer_constraint(key) == expected[key], key + " typed")
		_check(binding.call("kotlin_integer_constraint", key) == expected[key], key + " dynamic")
	var loadout: KotlinScript = load("res://scripts/loadout.kt")
	var narrow := {"flags": "-128:127", "tier": "-32768:32767", "mask": "0:4294967295", "big": "0:9223372036854775807"}
	for key in narrow:
		var bounds := loadout.kotlin_integer_constraint(key)
		print("DOMAIN ", key, " ", bounds)
		_check(bounds == narrow[key], key + " width")"""

parser = argparse.ArgumentParser()
parser.add_argument("--official-mono-app", type=Path, required=True)
parser.add_argument("--tool-fixture", type=Path, help="Output directory from build_tool.py")
parser.add_argument("--inheritance", action="store_true")
parser.add_argument("--baseline", type=Path, help="Run against the previous Inspector plugin")
parser.add_argument("--engine", type=Path)
parser.add_argument("--mono", type=Path)
parser.add_argument("--logs", type=Path, required=True)
parser.add_argument("--nested", action="store_true", help="exercise cross-instance paths with a --nodes fixture")
parser.add_argument("--picker", action="store_true", help="use native scene tree dialogs for nested assignments")
parser.add_argument("--unique", action="store_true", help="exercise native resource duplication and clearing")
parser.add_argument("--selective", action="store_true", help="deselect an external gradient in the recursive dialog")
parser.add_argument("--resource-drop", action="store_true", help="drag resources onto a native Texture2D picker")
parser.add_argument("--file-drop", action="store_true", help="drag from the native FileSystem dock to the Inspector")
args = parser.parse_args()
if args.file_drop and (not args.unique or args.selective or args.resource_drop):
    parser.error("--file-drop requires --unique without --selective or --resource-drop")
if args.resource_drop and (not args.unique or args.selective):
    parser.error("--resource-drop requires --unique without --selective")
if args.selective and not args.unique:
    parser.error("--selective requires --unique")
if args.unique and (args.nested or not (args.engine and args.mono)):
    parser.error("--unique requires both passive editors and excludes --nested")
if args.picker and not (args.nested and args.engine and args.mono):
    parser.error("--picker requires --nested and both passive editors")
if args.tool_fixture:
    args.inheritance = True
if args.inheritance:
    if args.baseline:
        parser.error("inheritance requires the current plugin")
    import inherited
logs = args.logs.resolve()
logs.mkdir(parents=True)
app = args.official_mono_app.resolve()
results = {"scalar_revert_schema": 2}
with tempfile.TemporaryDirectory(prefix="inspector-scalar-") as td:
    scratch = Path(td)
    projects = stage(scratch, app / "Contents/Resources/GodotSharp", here / "probe.gd",
                     "export_scalar_store.kt", "ExportScalarStore.cs", "InspectorScalars")
    shutil.copy2(SOURCE / "scripts/KFormat.cs", projects["csharp"] / "scripts")
    shutil.copy2(ROOT / "test-project/scripts/loadout.kt", projects["kotlin"] / "scripts")
    custom = "none"
    if args.tool_fixture:
        custom = inherited.enable_tools(projects, args.tool_fixture.resolve(), logs)
    if args.nested:
        if custom != "nodes":
            parser.error("--nested requires a --nodes tool fixture")
        custom = "nested"
    if args.unique:
        if custom not in ("refs", "nodes"):
            parser.error("--unique requires a references fixture")
        custom = "file_drop" if args.file_drop else "selective" if args.selective else "unique"
    home = scratch / "home"
    home.mkdir()
    env = dict(os.environ, HOME=str(home), CFFIXED_USER_HOME=str(home), DOTNET_CLI_HOME=str(home),
               DOTNET_ROOT=str(DOTNET.parent), DOTNET_CLI_TELEMETRY_OPTOUT="1", LANG="en_US.UTF-8",
               DOTNET_GENERATE_ASPNET_CERTIFICATE="false", NUGET_PACKAGES=str(scratch / "packages"))
    if run([DOTNET, "build"], logs / "build.log", cwd=projects["csharp"], env=env, timeout=90)[0]:
        raise SystemExit("C# fixture failed")
    for lang in ("csharp", "kotlin"):
        kt = lang == "kotlin"
        project = projects[lang]
        (project / "probe.gd").unlink()
        plugin = project / "addons/scalars"
        plugin.mkdir(parents=True)
        (plugin / "plugin.cfg").write_text('[plugin]\nname="Scalar check"\nscript="probe.gd"\n')
        driver = (here / "probe.gd").read_text().replace("@KOTLIN@", str(kt and not args.baseline).lower()).replace("@QUERY@", query if kt and not args.baseline and not args.tool_fixture else "pass")
        (plugin / "probe.gd").write_text(driver)
        file = "export_scalar_store.kt" if kt else "ExportScalarStore.cs"
        (project / "scalars.tscn").write_text(
            f'[gd_scene load_steps=2 format=3]\n[ext_resource type="Script" path="res://scripts/{file}" id="1"]\n'
            '[node name="Holder" type="Node2D"]\nscript = ExtResource("1")\n[node name="Child" type="Node2D" parent="."]\n')
        if args.inheritance:
            (plugin / "plugin.cfg").write_text('[plugin]\nname="Inheritance check"\nscript="inherited.gd"\n')
        plugins = ['"res://addons/scalars/plugin.cfg"']
        if kt and args.baseline:
            shutil.copy2(args.baseline, project / "addons/godot-kotlin/kotlin_exact_int64_inspector.gd")
        if kt:
            plugins.insert(0, '"res://addons/godot-kotlin/plugin.cfg"')
        with (project / "project.godot").open("a") as f:
            f.write('\n[editor_plugins]\nenabled=PackedStringArray(' + ','.join(plugins) + ')\n')
        package = ROOT / "tools/Godot.app" if kt else app
        engine = package / "Contents/MacOS/Godot"
        version(engine, "4.8.stable." + ("" if kt else "mono.") + "official.6b1d9928d")
        if run(["codesign", "--verify", "--deep", "--strict", package], logs / (lang + "-signature.log"))[0]:
            raise SystemExit("signature check failed")
        passive = args.engine if kt else args.mono
        for window in ([False, True] if passive else [False]):
            name = lang + "-window" if window else lang
            cmd = [engine, "--headless"]
            if window:
                binary = passive.resolve()
                data = binary.read_bytes()
                if PASSIVE.encode() not in data or b"GODOT_KOTLIN_PASSIVE_POINTER" not in data:
                    raise SystemExit("passive engine required")
                del data
                version(binary, "4.8.stable." + ("" if kt else "mono.") + "kotlin_passive.6b1d9928d")
                if not kt:
                    contents = scratch / "Godot_mono.app/Contents"
                    (contents / "MacOS").mkdir(parents=True)
                    (contents / "Resources").mkdir()
                    (contents / "Resources/GodotSharp").symlink_to(app / "Contents/Resources/GodotSharp", target_is_directory=True)
                    binary = shutil.copy2(binary, contents / "MacOS/Godot")
                watcher = scratch / "watch"
                subprocess.run(["xcrun", "swiftc", "-module-cache-path", scratch / "swift-cache",
                                FIXTURES / "watch.swift", "-o", watcher], check=True)
                cmd = [watcher, "60", binary, "--rendering-driver", "metal", "--rendering-method", "mobile",
                       "--audio-driver", "Dummy"]
            child_env = dict(env)
            if window:
                child_env.update(GODOT_KOTLIN_PASSIVE_WINDOW="1", GODOT_KOTLIN_PASSIVE_POINTER="1",
                                 GODOT_KOTLIN_WAIT_QUIET="1", SCALAR_OUTPUT=str(logs))
            frames = {"math": "2400", "scalars": "1800"}.get(custom, "900")
            expected = {"file_drop": 6, "selective": 9, "unique": 11, "nested": 6, "composite": 18, "flags": 8, "nodes": 15, "refs": 10, "math": 64, "scalars": 36}.get(custom, 28 if args.inheritance else 36 if window else 20)
            if args.resource_drop:
                expected = 8
            if window and (args.picker or args.unique):
                child_env["SCALAR_NATIVE_PICKER"] = "1"
            else:
                cmd.append("--single-window")
            cmd.extend(["--path", project, "--editor", "--quit-after", frames, "--max-fps", "60"])
            for attempt in range(3):
                if args.inheritance:
                    inherited.prepare(project, bool(args.tool_fixture), custom)
                    if args.resource_drop:
                        shutil.copyfile(here / "resource_drop.gd", plugin / "resource_drop.gd")
                        cfg = plugin / "plugin.cfg"
                        cfg.write_text(cfg.read_text().replace('script="unique.gd"', 'script="resource_drop.gd"'))
                    if args.picker:
                        with (project / "derived.tscn").open("a") as scene:
                            scene.write('\n[editable path="Unit"]\n')
                current = logs / (name + ".log")
                code, output, _ = run(cmd, current, env=child_env, timeout=260 if window and child_env.get("GODOT_KOTLIN_LONG_QUIET") == "1" else 100)
                trace = [s for s in output.splitlines() if s.startswith("SCALAR ")]
                passed = code == 0 and "SCALAR_RESULT failures=0" in output and len(trace) == expected and "ERROR:" not in output
                if not window or not passed:
                    break
                observation = OBSERVATION.search(output)
                passed = bool(observation and "Metal " in output)
                if not passed or observation.groups() == ("true", "true"):
                    break
                passed = False
                if attempt < 2:
                    current.rename(logs / f"{name}-desktop-change-{attempt}.log")
                    time.sleep(2 ** attempt)
            results[name] = dict(passed=passed, exit=code, trace=trace, engine=sha256(binary if window else engine))
            print(name, passed, code, len(trace), flush=True)
            if not passed:
                break
            if args.inheritance:
                inherited.reload_saved(project, logs, name, engine, env, custom)
            elif window:
                reverted = project / "reverted.tscn"
                shutil.copy2(reverted, logs / (name + "-reverted.tscn"))
                if any(line.startswith(("lives = ", "speed = ", "count = ", "stance = ")) for line in reverted.read_text().splitlines()):
                    raise SystemExit("Revert retained a serialized override")
            else:
                for scene in ("invalid.tscn", "corrected.tscn"):
                    shutil.copy2(project / scene, logs / (name + "-" + scene))
                shutil.copy2(here / "reload.gd", project / "reload.gd")
                cmd = [engine, "--headless", "--path", project, "--script", "res://reload.gd", "--quit-after", "240"]
                code, output, _ = run(cmd, logs / (name + "-reload.log"), env=env, timeout=30)
                trace = [s for s in output.splitlines() if s.startswith("SCALAR_RELOAD ")]
                passed = code == 0 and "SCALAR_RELOAD_RESULT passed=true" in output and len(trace) == 8 and "ERROR:" not in output
                results[name + "-reload"] = dict(passed=passed, exit=code, trace=trace)
                print(name + "-reload", passed, code, len(trace), flush=True)
    results["binding"] = sha256(projects["kotlin"] / "addons/godot-kotlin/bin/debug/libgodot_kotlin_binding.dylib")
    (logs / "result.json").write_text(json.dumps(results, indent=2) + "\n")
    sys.exit(int(not all(v["passed"] for v in results.values() if isinstance(v, dict))))
