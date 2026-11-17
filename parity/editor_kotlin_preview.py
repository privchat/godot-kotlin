#!/usr/bin/env python3
"""Run the Kotlin CPU preview against isolated headless macOS editors."""
import argparse
import json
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
TEXTURE_MARKER = "KOTLIN_PREVIEW_TEXTURE size=8x4 callbacks=1 cached=true main=true"
RESULT_MARKER = "KOTLIN_PREVIEW_RESULT failed=false display=headless"
WORKER_MARKERS = (
    TEXTURE_MARKER,
    "KOTLIN_PREVIEW_UNREGISTER pending=cancelled later=none",
    "KOTLIN_PREVIEW_RELOAD pending=cancelled re_registered=true new_calls=1",
    "KOTLIN_PREVIEW_STOP pending=cancelled",
    RESULT_MARKER,
)
MARKERS = {
    "worker": WORKER_MARKERS,
    "idle": (TEXTURE_MARKER, "KOTLIN_PREVIEW_IDLE worker_dispatches=0 queued_after_unregister=none", RESULT_MARKER),
    "official": ("KOTLIN_PREVIEW_OFFICIAL registered=false display=headless",),
}


def run(source_engine, source_project, mode):
    official = mode == "official"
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
            shutil.copy2(source_project / relative, target)
        library = project / BINDING
        library.parent.mkdir(parents=True, exist_ok=True)
        for name in ("version-a.dylib", "version-b.dylib"):
            shutil.copy2(source_project / BINDING, library.with_name(name))
        first = library.with_name("version-a.dylib")
        second = library.with_name("version-b.dylib")
        stat = first.stat()
        os.utime(second, ns=(stat.st_atime_ns, stat.st_mtime_ns + 2_000_000_000))
        library.symlink_to(first.name)
        user_data = Path.home() / "Library/Application Support/Godot/app_userdata" / scratch.name
        if user_data.exists():
            raise RuntimeError(f"Probe user-data directory already exists: {user_data}")
        env = dict(os.environ, GODOT_PREVIEW_WORKER_PROBE="0", GODOT_KOTLIN_PREVIEW_PROBE="0")
        env.pop("GODOT_KOTLIN_MANUAL_LOADER", None)
        command = [engine, "--headless", "--editor", "--path", project, "--log-file", scratch / "run.log"]
        try:
            warm = subprocess.run(
                [*command, "--quit-after", "120"], env=env,
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=65,
            )
            if warm.returncode != 0 or FAILURE.search(warm.stdout):
                print(warm.stdout, end="")
                print(f"KOTLIN_PREVIEW_PREPARE exit={warm.returncode} mode={mode}")
                return False
            env.update(GODOT_PREVIEW_WORKER_PROBE={"worker": "1", "idle": "2", "official": "0"}[mode],
                       GODOT_KOTLIN_PREVIEW_PROBE="1",
                       GODOT_KOTLIN_PREVIEW_OFFICIAL=str(int(official)))
            result = subprocess.run(
                command, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=65,
            )
        except subprocess.TimeoutExpired as error:
            print((error.stdout or b"").decode(errors="replace"), end="")
            print("KOTLIN_PREVIEW_PROCESS timeout")
            return False
        finally:
            if user_data.exists():
                shutil.rmtree(user_data)

    print(result.stdout, end="")
    print(f"KOTLIN_PREVIEW_PROCESS exit={result.returncode} mode={mode}")
    if (result.returncode != 0 or json.loads((ROOT / "tools.lock.json").read_text())["engine_commit"][:9] not in result.stdout or FAILURE.search(result.stdout)
            or any(result.stdout.count(marker) != 1 for marker in MARKERS[mode])):
        return False
    counters = re.findall(r"script counters: (.*)", result.stdout)
    if len(counters) != (2 if mode == "worker" else 1):
        return False
    zero = ("instances_alive", "owned_live", "owned_gone", "pending_release", "script_refs_held",
            "boundary", "dispatch_error")
    for row in counters:
        ledger = {key: int(value) for key, value in re.findall(r"(\w+)=(\d+)", row)}
        if (any(ledger.get(key) != 0 for key in zero)
                or ledger["instance_create"] != ledger["instance_free"]
                or ledger["instance_create"] < 1
                or ledger["owned_open"] != ledger["owned_released"] + ledger["owned_dropped_on_free"]
                or (not official and ledger["owned_open"] < 2)):
            return False
    return mode != "worker" or "hot reload: restored 1 script instance(s)" in result.stdout


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--godot", type=Path, required=True, help="patched macOS editor executable")
    parser.add_argument("--official-app", type=Path, help="optional pinned official Godot.app control")
    parser.add_argument("--test-project", type=Path, default=ROOT / "test-project",
                        help="project containing the compiled debug binding and deployed script")
    args = parser.parse_args()
    passed = run(args.godot, args.test_project, "worker")
    passed = run(args.godot, args.test_project, "idle") and passed
    if args.official_app:
        passed = run(args.official_app, args.test_project, "official") and passed
    return int(not passed)


if __name__ == "__main__":
    raise SystemExit(main())
