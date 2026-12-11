#!/usr/bin/env python3
"""Run the FileSystem dock contract probe on the locked editor.

By default, run the GDScript modern menu control headlessly. --window also
checks the tooltip through the editor window and temporarily positions the
pointer over the fixture. --kotlin adds the Kotlin tooltip addon to that run.
"""
import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENGINE = ROOT / "tools/Godot.app/Contents/MacOS/Godot"
FIXTURE = Path(__file__).with_name("editor-filesystem")


def kotlin_ledger_balanced(output):
    match = re.search(r"^\[godot-kotlin\] script counters: (.+)$", output, re.MULTILINE)
    if match is None:
        return False
    counters = {key: int(value) for key, value in re.findall(r"\b([a-z_]+)=(\d+)\b", match[1])}
    balanced = (counters.get("instance_create", 0) >= 4
                and counters.get("instance_create") == counters.get("instance_free")
                and counters.get("owned_open", 0) >= 4
                and counters.get("owned_open") == counters.get("owned_released")
                and all(counters.get(key) == 0 for key in ("instances_alive", "owned_live", "pending_release")))
    if balanced:
        print(f"FILESYSTEM_KOTLIN_LEDGER created={counters['instance_create']} freed={counters['instance_free']}"
              f" owned_open={counters['owned_open']} owned_released={counters['owned_released']}")
    return balanced


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--window", action="store_true")
    parser.add_argument("--kotlin", action="store_true")
    args = parser.parse_args()
    if args.kotlin and not args.window:
        parser.error("--kotlin requires --window")
    version = subprocess.check_output([ENGINE, "--version"], text=True).strip()
    if version != "4.8.stable.official.6b1d9928d":
        raise RuntimeError(f"wrong editor version: {version}")
    if args.kotlin:
        subprocess.run([sys.executable, ROOT / "dev.py", "build"], cwd=ROOT, check=True)
    with tempfile.TemporaryDirectory(prefix="godot-kotlin-filesystem-") as temporary:
        project = Path(temporary) / "project"
        env = dict(os.environ, GODOT_KOTLIN_TOOLTIP="1" if args.kotlin else "0",
                   GODOT_KOTLIN_PIPELINE_LOG=str(Path(temporary) / "callbacks.log"))
        env.pop("GODOT_KOTLIN_EDITOR_PROBE", None)
        if args.kotlin:
            subprocess.run(["cp", "-cR", ROOT / "test-project", project], check=True)
            shutil.copytree(FIXTURE / "addons", project / "addons", dirs_exist_ok=True)
            shutil.copy2(FIXTURE / "sample.svg", project)
            settings = project / "project.godot"
            text = settings.read_text()
            text, changed = re.subn(r'(?m)^enabled=PackedStringArray\((.*)\)$',
                                    r'enabled=PackedStringArray(\1, "res://addons/filesystem_parity/plugin.cfg")', text)
            if changed != 1:
                raise RuntimeError("expected one editor plugin list")
            settings.write_text(text.replace('config/name="godot-kotlin-phase1"', 'config/name="FileSystem Kotlin parity probe"'))
            addon = project / "addons/kotlin_tooltip_parity"
            addon.mkdir()
            (addon / "plugin.cfg").write_text(
                '[plugin]\nname="Kotlin tooltip parity"\ndescription="Kotlin tooltip callback probe"\n'
                'author="godot-kotlin"\nversion="1.0"\nscript="../../scripts/kotlin_tooltip_host.kt"\n'
            )
        else:
            shutil.copytree(FIXTURE, project)
        display = ["--single-window"] if args.window else ["--headless"]
        result = subprocess.run([ENGINE, "--editor", *display, "--path", project], env=env, text=True,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=120)
    print(result.stdout, end="")
    print(f"[exit {result.returncode}]")
    output = result.stdout
    valid = ("FILESYSTEM_PARITY_RESULT failures=0" in output
             and output.count("FILESYSTEM_MENU round=") == 2
             and (not args.window or output.count("FILESYSTEM_TOOLTIP round=") == 2)
             and (not args.kotlin or (output.count("FILESYSTEM_KOTLIN_TOOLTIP round=") == 2
                                      and kotlin_ledger_balanced(output))))
    if result.returncode or not valid or re.search(r"(?:SCRIPT )?ERROR:|were leaked|Leaked instance", output):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
