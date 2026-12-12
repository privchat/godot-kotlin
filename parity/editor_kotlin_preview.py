#!/usr/bin/env python3
"""Verify the optional Kotlin preview in isolated headless or passive Metal editors."""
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
METADATA_SCRIPT = Path("scripts/kotlin_preview_metadata_generator.kt")
FAILURE = re.compile(r"ERROR:|Leaked instance|leaked at exit|ObjectDB instances leaked|KOTLIN_PREVIEW_FAILURE")

# The locked beta3 engine retains these preview sources and editor-node contexts
# from beta2. Both revisions use the same patch bytes rather than duplicate diffs.
BETA2_PATCH_DIR = ROOT / "patches/godot-4.8-beta2"
PREVIEW_PATCHES = (
    BETA2_PATCH_DIR / "editor-resource-preview-thread-safety.patch",
    BETA2_PATCH_DIR / "editor-resource-preview-kotlin-main-thread.patch",
    BETA2_PATCH_DIR / "editor-resource-preview-headless-probe.patch",
    BETA2_PATCH_DIR / "editor-resource-preview-kotlin-probe.patch",
    ROOT / "patches/godot-4.8-beta3/editor-resource-preview-small-callbacks.patch",
    ROOT / "patches/godot-4.8-beta3/editor-resource-preview-kotlin-metadata.patch",
    ROOT / "patches/godot-4.8-beta3/editor-resource-preview-kotlin-metadata-probe.patch",
    ROOT / "patches/godot-4.8-beta3/editor-resource-preview-kotlin-default-small.patch",
    ROOT / "patches/godot-4.8-beta3/editor-resource-preview-kotlin-auto-image.patch",
)
PREVIEW_SOURCES = (
    "editor/inspector/editor_resource_preview.cpp",
    "editor/inspector/editor_resource_preview.h",
    "editor/editor_node.cpp",
)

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
SMALL_MARKER = ("KOTLIN_PREVIEW_SMALL default=true direct=true automatic=true refused=true fallback=true "
                "unavailable_image=true recovery=true")
RESULT_MARKER = "KOTLIN_PREVIEW_RESULT failed=false display=headless"
METADATA_MARKER = ("KOTLIN_PREVIEW_METADATA resource=true path=true cached=true invalid_refused=true "
                   "declined=true wrong_texture=true")
WORKER_MARKERS = (
    TEXTURE_MARKER,
    SMALL_MARKER,
    METADATA_MARKER,
    "KOTLIN_PREVIEW_UNREGISTER pending=cancelled later=none",
    "KOTLIN_PREVIEW_RELOAD pending=cancelled re_registered=true new_calls=1",
    "KOTLIN_PREVIEW_STOP pending=cancelled",
    RESULT_MARKER,
)
MARKERS = {
    "worker": WORKER_MARKERS,
    "idle": (TEXTURE_MARKER, SMALL_MARKER, METADATA_MARKER, "KOTLIN_PREVIEW_IDLE worker_dispatches=0 queued_after_unregister=none", RESULT_MARKER),
    "official": ("KOTLIN_PREVIEW_OFFICIAL registered=false display=headless",),
}


def locked_engine_commit():
    return json.loads((ROOT / "tools.lock.json").read_text())["engine_commit"]


def check_source(source_engine):
    revision = subprocess.check_output(["git", "-C", source_engine, "rev-parse", "HEAD"], text=True).strip()
    locked = locked_engine_commit()
    if revision != locked:
        print(f"KOTLIN_PREVIEW_SOURCE_REFUSED expected={locked} actual={revision}")
        return False
    # Read committed blobs so no patch changes the engine checkout or depends
    # on its unstaged edits. Apply each checked patch before checking its successor.
    with tempfile.TemporaryDirectory(prefix="godot-kotlin-preview-source-") as temp:
        scratch = Path(temp)
        for name in PREVIEW_SOURCES:
            source = scratch / name
            source.parent.mkdir(parents=True, exist_ok=True)
            source.write_bytes(subprocess.check_output(["git", "-C", source_engine, "show", f"{revision}:{name}"]))
        for patch in PREVIEW_PATCHES:
            args = ["git", "apply", "--whitespace=error-all", patch]
            if subprocess.run([*args, "--check"], cwd=scratch).returncode != 0:
                return False
            if subprocess.run(args, cwd=scratch).returncode != 0:
                return False
            print(f"KOTLIN_PREVIEW_SOURCE_PATCH name={patch.name} applied=true")
    print(f"KOTLIN_PREVIEW_SOURCE_RESULT engine={revision} patches={len(PREVIEW_PATCHES)}")
    return True


def run(source_engine, source_project, mode):
    official = mode == "official"
    metal = mode == "metal"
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
        for relative in (EXTENSION, SCRIPT, METADATA_SCRIPT):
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
        env.pop("GODOT_KOTLIN_PREVIEW_METAL", None)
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
            env.update(GODOT_PREVIEW_WORKER_PROBE={"worker": "1", "metal": "1", "idle": "2", "official": "0"}[mode],
                       GODOT_KOTLIN_PREVIEW_PROBE="1",
                       GODOT_KOTLIN_PREVIEW_OFFICIAL=str(int(official)))
            if metal:
                watcher = scratch / "watch"
                subprocess.run(["xcrun", "swiftc", "-module-cache-path", scratch / "swift-cache",
                                ROOT / "parity/macos-passive/watch.swift", "-o", watcher], check=True)
                env.update(GODOT_KOTLIN_PASSIVE_WINDOW="1", GODOT_KOTLIN_PREVIEW_METAL="1")
                command = [watcher, "50", engine, "--editor", "--single-window", "--path", project,
                           "--disable-crash-handler", "--audio-driver", "Dummy",
                           "--rendering-method", "mobile", "--rendering-driver", "metal", "--max-fps", "60"]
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
    commit = locked_engine_commit()[:9]
    release = json.loads((ROOT / "tools.lock.json").read_text())["godot_release"]
    engine_marker = f"Godot Engine v{release.replace('-', '.')}.official.{commit}" if official else commit
    markers = MARKERS[mode] if not metal else (
        *(marker.replace("display=headless", "display=macOS") for marker in WORKER_MARKERS),
        "KOTLIN_PREVIEW_METAL pixels_match=true",
    )
    if (result.returncode != 0 or engine_marker not in result.stdout or FAILURE.search(result.stdout)
            or any(result.stdout.count(marker) != 1 for marker in markers)):
        return False
    if metal and (not re.search(r"^Metal .*", result.stdout, re.M) or not re.search(
            r"^PASSIVE_OBSERVED activated=false front_unchanged=(?:true|false) pointer_unchanged=(?:true|false) "
            r"timeout=false child_exit=0$", result.stdout, re.M)):
        return False
    counters = re.findall(r"script counters: (.*)", result.stdout)
    if len(counters) != (2 if mode in {"worker", "metal"} else 1):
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
    return mode not in {"worker", "metal"} or "hot reload: restored 1 script instance(s)" in result.stdout


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--godot", type=Path, help="patched macOS editor executable")
    mode.add_argument("--official-only", type=Path, metavar="APP", help="run only the pinned official editor control")
    mode.add_argument("--check-source", type=Path, help="check patches against the locked Godot checkout without building")
    parser.add_argument("--official-app", type=Path, help="optional pinned official Godot.app control")
    parser.add_argument("--metal", action="store_true", help="run the worker probe in a passive Metal window")
    parser.add_argument("--test-project", type=Path, default=ROOT / "test-project",
                        help="project containing the compiled debug binding and deployed script")
    args = parser.parse_args()
    if args.metal and args.godot is None:
        parser.error("--metal requires --godot")
    if args.check_source:
        return int(not check_source(args.check_source))
    if args.official_only:
        return int(not run(args.official_only, args.test_project, "official"))
    if args.metal:
        image = args.godot.read_bytes()
        if any(switch not in image for switch in (b"GODOT_KOTLIN_PASSIVE_WINDOW", b"GODOT_KOTLIN_PREVIEW_METAL")):
            parser.error("--metal requires the compiled passive window and resource preview probe patches")
    passed = run(args.godot, args.test_project, "metal" if args.metal else "worker")
    if not args.metal:
        passed = run(args.godot, args.test_project, "idle") and passed
    if args.official_app:
        passed = run(args.official_app, args.test_project, "official") and passed
    return int(not passed)


if __name__ == "__main__":
    raise SystemExit(main())
