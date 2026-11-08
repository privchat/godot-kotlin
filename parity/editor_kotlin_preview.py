#!/usr/bin/env python3
"""Run the Kotlin CPU preview against isolated headless macOS editors."""
import argparse
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = Path(__file__).with_name("editor-kotlin-preview") / "probe.gd"
EXTENSION = Path("addons/godot-kotlin/godot_kotlin.gdextension")
BINDING = Path("addons/godot-kotlin/bin/debug/libgodot_kotlin_binding.dylib")
SCRIPT = Path("scripts/kotlin_preview_generator.kt")
FAILURE = re.compile(r"ERROR:|Leaked instance|leaked at exit|ObjectDB instances leaked|KOTLIN_PREVIEW_FAILURE")

PROJECT = """config_version=5
[application]
config/name="{name}"
[editor_plugins]
enabled=PackedStringArray("res://addons/preview_probe/plugin.cfg")
"""
PLUGIN = """[plugin]
name="Kotlin preview probe"
script="probe.gd"
"""
WORKER_MARKERS = (
    "KOTLIN_PREVIEW_TEXTURE size=8x4 callbacks=1 cached=true main=true",
    "KOTLIN_PREVIEW_UNREGISTER pending=cancelled later=none",
    "KOTLIN_PREVIEW_RELOAD pending=cancelled re_registered=true new_calls=1",
    "KOTLIN_PREVIEW_STOP pending=cancelled",
    "KOTLIN_PREVIEW_RESULT failed=false display=headless",
)


def run(source_engine, official=False):
    with tempfile.TemporaryDirectory(prefix="godot-kotlin-preview-") as temp:
        scratch = Path(temp)
        if source_engine.is_dir():
            app = scratch / "Godot.app"
            shutil.copytree(source_engine, app, symlinks=True)
            engine = app / "Contents/MacOS/Godot"
        else:
            engine = scratch / "Godot"
            shutil.copy2(source_engine, engine)
        (scratch / "_sc_").touch()
        project = scratch / "project"
        addon = project / "addons/preview_probe"
        addon.mkdir(parents=True)
        (project / "project.godot").write_text(PROJECT.format(name=scratch.name))
        (addon / "plugin.cfg").write_text(PLUGIN)
        shutil.copy2(FIXTURE, addon / "probe.gd")
        for relative in (EXTENSION, SCRIPT):
            target = project / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / "test-project" / relative, target)
        library = project / BINDING
        library.parent.mkdir(parents=True, exist_ok=True)
        for name in ("version-a.dylib", "version-b.dylib"):
            shutil.copy2(ROOT / "test-project" / BINDING, library.with_name(name))
        library.symlink_to("version-a.dylib")
        user_data = Path.home() / "Library/Application Support/Godot/app_userdata" / scratch.name
        if user_data.exists():
            raise RuntimeError(f"Probe user-data directory already exists: {user_data}")
        env = dict(os.environ, GODOT_PREVIEW_WORKER_PROBE="1", GODOT_KOTLIN_PREVIEW_OFFICIAL=str(int(official)))
        env.pop("GODOT_KOTLIN_MANUAL_LOADER", None)
        try:
            result = subprocess.run(
                [engine, "--headless", "--editor", "--path", project, "--log-file", scratch / "run.log"],
                env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=65,
            )
        except subprocess.TimeoutExpired as error:
            print((error.stdout or b"").decode(errors="replace"), end="")
            print("KOTLIN_PREVIEW_PROCESS timeout")
            return False
        finally:
            if user_data.exists():
                shutil.rmtree(user_data)

    print(result.stdout, end="")
    print(f"KOTLIN_PREVIEW_PROCESS exit={result.returncode} official={official}")
    markers = ("KOTLIN_PREVIEW_OFFICIAL registered=false display=headless",) if official else WORKER_MARKERS
    if (result.returncode != 0 or "cafc17a19" not in result.stdout or FAILURE.search(result.stdout)
            or any(result.stdout.count(marker) != 1 for marker in markers)):
        return False
    counters = re.findall(r"script counters: (.*)", result.stdout)
    if not counters:
        return False
    last = {key: int(value) for key, value in re.findall(r"(\w+)=(\d+)", counters[-1])}
    zero = ("instances_alive", "owned_live", "owned_gone", "pending_release", "script_refs_held")
    return (all(last.get(key) == 0 for key in zero)
            and last["instance_create"] == last["instance_free"] >= 1
            and last["owned_open"] == last["owned_released"] + last["owned_dropped_on_free"]
            and (official or (last["owned_open"] >= 2 and "hot reload: restored 1 script instance(s)" in result.stdout)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--godot", type=Path, required=True, help="patched macOS editor executable")
    parser.add_argument("--official-app", type=Path, help="optional pinned official Godot.app control")
    args = parser.parse_args()
    passed = run(args.godot)
    if args.official_app:
        passed = run(args.official_app, official=True) and passed
    return int(not passed)


if __name__ == "__main__":
    raise SystemExit(main())
