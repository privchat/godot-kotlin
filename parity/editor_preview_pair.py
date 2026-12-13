#!/usr/bin/env python3
"""Compare edited resource previews in passive Metal editors and official headless controls."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

from csharp_reference import DOTNET, LOCK, ROOT, run
from editor_kotlin_preview import BINDING, PLUGIN
from macos_passive import FIXTURES, OBSERVATION, PASSIVE, sha256
from macos_video_reference import BAD_OUTPUT, version
from passive_tooltip_matrix import stage

PROBE = Path(__file__).with_name("editor-preview-pair") / "probe.gd"
MODES = ("direct", "automatic", "refused", "fallback")
FRAMES = {"gradient.png", "path-restored.png", "path-added.png", "replaced.png", "added.png", "undo-small.png"} | {m + ".png" for m in MODES} | {m + "-small.png" for m in MODES if m != "refused"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ("ordinary", "mono", "official_mono_app", "logs"):
        parser.add_argument(option, type=Path)
    args = parser.parse_args()
    logs = args.logs.resolve()
    logs.mkdir(parents=True, exist_ok=False)
    apps = {"kotlin": ROOT / "tools/Godot.app", "csharp": args.official_mono_app.resolve()}
    binaries = {"kotlin": args.ordinary.resolve(), "csharp": args.mono.resolve()}
    digest = {}
    for language, app in apps.items():
        if run(["codesign", "--verify", "--deep", "--strict", app], logs / (language + "-signature.log"))[0]:
            raise SystemExit("Invalid official signature")
        base = LOCK["godot_release"].replace("-", ".") + (".mono" if language == "csharp" else "")
        for kind, path in (("official", app / "Contents/MacOS/Godot"), ("kotlin_passive", binaries[language])):
            version(path, f"{base}.{kind}.{LOCK['engine_commit'][:9]}")
            digest[language + "-" + kind] = sha256(path)
        data = binaries[language].read_bytes()
        if not all(marker in data for marker in (PASSIVE.encode(), b"GODOT_KOTLIN_PASSIVE_POINTER")):
            raise SystemExit("Missing passive guards")
        del data
    results = {}
    with tempfile.TemporaryDirectory(prefix="preview-pair-") as directory:
        scratch = Path(directory).resolve()
        resources = apps["csharp"] / "Contents/Resources/GodotSharp"
        projects = stage(scratch, resources, PROBE, "kotlin_preview_generator.kt", "PreviewPixelsReference.cs", "Preview")
        shutil.copy2(ROOT / "test-project/scripts/kotlin_preview_metadata_generator.kt", projects["kotlin"] / "scripts")
        digest["binding"] = sha256(projects["kotlin"] / BINDING)
        bundle = scratch / "managed.app/Contents"
        (bundle / "MacOS").mkdir(parents=True)
        (bundle / "Resources").mkdir()
        (bundle / "Resources/GodotSharp").symlink_to(resources, target_is_directory=True)
        binaries["csharp"] = Path(shutil.copy2(binaries["csharp"], bundle / "MacOS/Godot"))
        home = scratch / "home"
        home.mkdir()
        env = dict(os.environ, HOME=str(home), CFFIXED_USER_HOME=str(home), DOTNET_CLI_HOME=str(home),
                   DOTNET_ROOT=str(DOTNET.parent), PATH=str(DOTNET.parent) + os.pathsep + os.environ["PATH"],
                   DOTNET_CLI_TELEMETRY_OPTOUT="1", DOTNET_NOLOGO="1", DOTNET_GENERATE_ASPNET_CERTIFICATE="false",
                   NUGET_PACKAGES=str(scratch / "packages"), GODOT_KOTLIN_PASSIVE_WINDOW="1",
                   GODOT_KOTLIN_PASSIVE_POINTER="1")
        env.pop("PAIR_LOGS", None)
        if run([DOTNET, "build"], logs / "build.log", cwd=projects["csharp"], env=env, timeout=120)[0]:
            raise SystemExit("C# build failed")
        watcher = scratch / "watch"
        subprocess.run(["xcrun", "swiftc", "-module-cache-path", scratch / "swift-cache",
                        FIXTURES / "watch.swift", "-o", watcher], check=True)
        for lang, project in projects.items():
            fixtures = project / "fixtures"
            fixtures.mkdir()
            (fixtures / ".gdignore").touch()
            (fixtures / "gradient.tres").write_text('[gd_resource type="Gradient" format=3]\n\n[resource]\n')
            for filename in ("saved.tres", "missing.tres"):
                (fixtures / filename).write_text('[gd_resource type="Resource" format=3]\n\n[resource]\n')
            folder = project / "addons/preview_probe"
            folder.mkdir(parents=True)
            (project / "probe.gd").rename(folder / "probe.gd")
            (folder / "plugin.cfg").write_text(PLUGIN)
            with (project / "project.godot").open("a") as stream:
                stream.write('[editor_plugins]\nenabled=PackedStringArray("res://addons/preview_probe/plugin.cfg")\n')
            command = [apps[lang] / "Contents/MacOS/Godot", "--headless", "--editor", "--path", project]
            code, output, _ = run([*command, "--quit-after", "120"], logs / f"{lang}-warm.log", env=env, timeout=65)
            if code or BAD_OUTPUT.search(output):
                raise SystemExit(f"{lang} preparation failed")
            for method, renderer in (("official", None), ("mobile", "Forward Mobile"), ("forward_plus", "Forward+")):
                name = lang + "-" + method
                folder = logs / name
                folder.mkdir()
                argv = [*command, "--quit-after", "900", "--max-fps", "60"] if not renderer else [
                    watcher, "55", binaries[lang], "--editor", "--single-window", "--path", project,
                    "--disable-crash-handler", "--audio-driver", "Dummy", "--rendering-method", method,
                    "--rendering-driver", "metal", "--max-fps", "60"]
                # A desktop change is inconclusive. Keep every attempt and never
                # retry activation, a child failure, missing output or a timeout.
                attempts = []
                for attempt in range(3):
                    code, output, _ = run(argv, folder / "engine.log", env={**env, "PAIR_LOGS": str(folder)}, timeout=65)
                    window = OBSERVATION.search(output)
                    if (not renderer or code or not window or window.groups() == ("true", "true")
                            or BAD_OUTPUT.search(output) or attempt == 2
                            or "PAIR_RESULT passed=true registered=true deliveries=61 released=true" not in output):
                        break
                    archive = logs / f"{name}-desktop-change-{attempt}"
                    folder.rename(archive)
                    attempts.append(archive.name)
                    folder.mkdir()
                trace = [line for line in output.splitlines() if line.startswith("PAIR_")]
                images = {p.name: sha256(p) for p in folder.glob("*.png")}
                registered = "true" if renderer or lang == "csharp" else "false"
                end = f"PAIR_RESULT passed=true registered={registered} deliveries={61 if renderer else 0} released=true"
                ok = bool(not code and not BAD_OUTPUT.search(output) and trace and trace[-1] == end)
                if lang == "kotlin":
                    counters = next((line for line in output.splitlines() if "script counters:" in line), "")
                    ok = ok and all(field in counters for field in (
                        "instances_alive=0", "pending_release=0", "owned_live=0", "script_refs_held=0"))
                if renderer:
                    ok = bool(ok and window and window.groups() == ("true", "true")
                              and f" - {renderer} - Using Device" in output and set(images) == FRAMES
                              and len(trace) == 10 and trace[-2] == "PAIR_GRADIENT delivered=32"
                              and trace[-4] == ("PAIR_INDEX prior=true" if method == "forward_plus" or attempts
                                                 else "PAIR_INDEX prior=false")
                              and trace[-3] == "PAIR_DISK generated=true cleared=true fresh=true calls=3"
                              and [row.split()[1] for row in trace[:-6]] == list(MODES)
                              and trace[-6:-4] == [f"PAIR_CYCLE {tag} cleared=true fresh=true cached=true"
                                                   for tag in ("replaced", "added")])
                results[name] = dict(passed=ok, desktop_changes=attempts, exit=code, trace=trace, images=images, window=window[0] if window else None)
                print(name, ok, flush=True)
    def comparable(row):
        # Desktop retries can turn a cold start into a warm one in only one language.
        return row["images"], [line for line in row["trace"] if not line.startswith("PAIR_INDEX ")]

    matched = all(comparable(results["kotlin-" + method]) == comparable(results["csharp-" + method])
                  for method in ("mobile", "forward_plus"))
    passed = matched and all(row["passed"] for row in results.values())
    (logs / "result.json").write_text(json.dumps(dict(passed=passed, matched=matched, sha256=digest,
                                                    results=results), indent=2) + "\n")
    return int(not passed)


if __name__ == "__main__":
    raise SystemExit(main())
