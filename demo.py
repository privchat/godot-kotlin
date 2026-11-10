#!/usr/bin/env python3
"""Build, play and export Kotlin Dodge (examples/kotlin-dodge), the godot-kotlin sample game (P5-3).

The sample is its own Godot project: its Kotlin sources (examples/kotlin-dodge/kotlin) are compiled into its own
library by the same binding build, pointed at it with `-Pgodot.project/-Pgodot.scripts/-Pgodot.buildDir`, and the
addon it uses is the one in test-project (plugin, export plugin, build panel, `.gdextension`), copied in.

  python3 demo.py build    — compile and deploy the sample's library and sources
  python3 demo.py play     — build, then play it headless from title to game over (autoplay/autoplay.gd)
  python3 demo.py export   — build, export the macOS product, and play it inside the product
  python3 demo.py check    — all of the above
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import time

import dev

DEMO = dev.ROOT / "examples/kotlin-dodge"
SOURCES = DEMO / "kotlin"
COPIES = DEMO / "scripts"
BUILD_DIR = dev.BINDING / "build-dodge"
BUILT = BUILD_DIR / "bin/macosArm64/debugShared/libgodot_kotlin_binding.dylib"
DEPLOYED = DEMO / "addons/godot-kotlin/bin/debug/libgodot_kotlin_binding.dylib"
PRODUCT = BUILD_DIR / "macos/KotlinDodge.app"
ADDON_FILES = ("plugin.cfg", "godot_kotlin.gdextension", "kotlin_editor_plugin.gd", "kotlin_export_plugin.gd",
               "kotlin_build_panel.gd", "kotlin_exact_int64_inspector.gd")


def sync_addon():
    target = DEMO / "addons/godot-kotlin"
    target.mkdir(parents=True, exist_ok=True)
    for name in ADDON_FILES:
        shutil.copyfile(dev.PROJECT / "addons/godot-kotlin" / name, target / name)


def build():
    sync_addon()
    dev.execute([str(dev.BINDING / "gradlew"), "-p", str(dev.BINDING), "--console=plain",
                 "-Pgodot.project=../examples/kotlin-dodge", "-Pgodot.scripts=../examples/kotlin-dodge/kotlin",
                 "-Pgodot.buildDir=build-dodge", "deployDebugMacos"], "demo-build", env=dev.java_env(), timeout=1800)
    if dev.digest(BUILT) != dev.digest(DEPLOYED):
        raise RuntimeError("demo: the deployed library is not the one just built")
    originals = {p.name: dev.digest(p) for p in SOURCES.glob("*.kt")}
    copies = {p.name: dev.digest(p) for p in COPIES.glob("*.kt")}
    if originals != copies:
        raise RuntimeError(f"demo: deployed sources differ from the build inputs ({sorted(set(originals) ^ set(copies))})")
    output = dev.import_project(DEMO, "demo-import")
    if re.search(r"(?:SCRIPT )?ERROR:", output):
        raise RuntimeError("demo: the import printed an engine error; see logs/development/demo-import.log")
    print(f"demo build: {len(originals)} Kotlin files, library {dev.digest(DEPLOYED)[:16]}")


def judge(name, output):
    for marker in ("DEMO_RESULT failures=0", "DEMO_HITS 3", "DEMO_OVER Score "):
        if marker not in output:
            raise RuntimeError(f"{name}: missing {marker!r}; see logs/development/{name}.log")
    if re.search(r"DEMO_FAIL|(?:SCRIPT )?ERROR:|Leaked instance|leaked at exit", output):
        raise RuntimeError(f"{name}: a failed check, an engine error or a leak; see logs/development/{name}.log")


def play():
    env = os.environ.copy()
    env["GODOT_KOTLIN_DEMO_AUTOPLAY"] = "1"
    output = dev.execute([str(dev.ENGINE), "--headless", "--path", str(DEMO), "--quit-after", "20000"],
                         "demo-play", env=env, timeout=300)
    judge("demo-play", output)
    print("demo play:", " / ".join(line for line in output.splitlines() if line.startswith(("DEMO_GAME", "DEMO_OVER"))))


def export(*, headless=False):
    if PRODUCT.exists():
        shutil.rmtree(PRODUCT)  # exclusively this pipeline's output
    PRODUCT.parent.mkdir(parents=True, exist_ok=True)
    output = dev.execute([str(dev.ENGINE), "--headless", "--verbose", "--path", str(DEMO), "--export-debug", "macOS Debug",
                          str(PRODUCT)], "demo-export", timeout=600)
    if re.search(r"(?:SCRIPT )?ERROR:", output):
        raise RuntimeError("demo: the export printed an engine error; see logs/development/demo-export.log")
    packed = sorted(re.findall(r"Storing File: (res://\S+\.kt(?:\.remap)?)\b", output))
    if packed:
        raise RuntimeError(f"demo: the product packs Kotlin sources {packed}")
    deployed = len(list(COPIES.glob("*.kt")))
    skipped = re.search(r"GODOT_KOTLIN_EXPORT skipped_kt_sources=(\d+)", output)
    if not skipped or int(skipped.group(1)) != deployed:
        raise RuntimeError(f"demo: the export plugin skipped {skipped.group(1) if skipped else 'nothing'} of {deployed} .kt")
    shipped = PRODUCT / "Contents/Frameworks/libgodot_kotlin_binding.dylib"
    # The exporter re-signs what it copies into Frameworks, so the bytes differ by design; the Mach-O UUID is the
    # link's identity (the same check `dev.py export-macos` makes).
    if dev.macho_uuid(shipped) != dev.macho_uuid(DEPLOYED):
        raise RuntimeError("demo: the product's library is not the deployed one")
    env = os.environ.copy()
    env["GODOT_KOTLIN_DEMO_AUTOPLAY"] = "1"
    binary = PRODUCT / "Contents/MacOS/Kotlin Dodge"
    if not binary.exists():
        binary = next((PRODUCT / "Contents/MacOS").iterdir())
    result = dev.execute([str(binary), "--headless", "--quit-after", "20000"], "demo-product", env=env, timeout=300)
    judge("demo-product", result)
    summary = {"product": str(PRODUCT), "library_uuid": dev.macho_uuid(shipped), "packed_kotlin_sources": packed,
               "pck_bytes": (PRODUCT / "Contents/Resources/Kotlin Dodge.pck").stat().st_size
               if (PRODUCT / "Contents/Resources/Kotlin Dodge.pck").exists() else None,
               "result": [line for line in result.splitlines() if line.startswith("DEMO_")]}
    if headless:
        summary["window_probe"] = "skipped (headless)"
        (dev.LOGS / "demo-product.json").write_text(json.dumps(summary, indent=2) + "\n")
        print("demo product:", " / ".join(summary["result"]))
        print("demo window: skipped (headless)")
        return
    # P5-37 (matrix 7.1/7.9) — the same product opened with a real window: what a player sees when they double-click
    # the app. The first drawn frame is timed from engine start, and the window's own rendered image is checked.
    window_env = os.environ.copy()
    window_env["GODOT_KOTLIN_DEMO_WINDOW"] = str(dev.LOGS)
    shot = dev.LOGS / "demo-window-title.png"
    shot.unlink(missing_ok=True)
    started = time.monotonic()
    windowed = dev.execute([str(binary), "--quit-after", "3000"], "demo-window", env=window_env, timeout=120)
    window_seconds = round(time.monotonic() - started, 2)
    first = re.search(r"DEMO_WINDOW first_frame_ms=(\d+) headless=false", windowed)
    if "DEMO_WINDOW_RESULT failures=0" not in windowed or not first or not shot.exists() or shot.stat().st_size < 3000:
        raise RuntimeError("demo: the windowed product did not show the title; see logs/development/demo-window.log")
    summary["window_first_frame_ms"] = int(first.group(1))
    summary["window_run_seconds"] = window_seconds
    (dev.LOGS / "demo-product.json").write_text(json.dumps(summary, indent=2) + "\n")
    print("demo product:", " / ".join(summary["result"]))
    print(f"demo window: first frame {first.group(1)} ms after engine start, title captured ({shot.stat().st_size} B), "
          f"whole windowed run {window_seconds}s")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=("build", "play", "export", "check"))
    parser.add_argument("--headless", action="store_true", help="omit the exported product's window probe")
    args = parser.parse_args()
    try:
        build()
        if args.command in ("play", "check"):
            play()
        if args.command in ("export", "check"):
            export(headless=args.headless)
    except (RuntimeError, OSError, subprocess.CalledProcessError) as failure:
        print("FAILED:", failure)
        raise SystemExit(1)
