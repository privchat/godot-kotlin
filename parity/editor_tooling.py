#!/usr/bin/env python3
"""Exercise Kotlin completion and, optionally, the patched remote Errors tree headlessly."""

import argparse
import os
import shutil
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mixed-errors-engine", type=Path, help="editor built with the mixed Errors and native highlighter patches")
    args = parser.parse_args()
    probes = [
        ("kcompletion", ROOT / "tools/Godot.app/Contents/MacOS/Godot", "KOTLIN_COMPLETION_RESULT"),
    ]
    if args.mixed_errors_engine:
        engine = args.mixed_errors_engine.resolve()
        probes.extend([
            ("kmixederrors", engine, "KOTLIN_MIXED_ERRORS_RESULT"),
            ("knativehighlight", engine, "KOTLIN_NATIVE_HIGHLIGHT_RESULT"),
        ])
    for mode, source_engine, marker in probes:
        with tempfile.TemporaryDirectory(prefix="godot-kotlin-editor-tooling-") as directory:
            scratch = Path(directory)
            if mode == "kcompletion":
                app = scratch / "Godot.app"
                subprocess.run(["cp", "-cR", source_engine.parents[2], app], check=True)
                engine = app / "Contents/MacOS/Godot"
            else:
                engine = scratch / "Godot"
                shutil.copy2(source_engine, engine)
            (scratch / "_sc_").touch()
            project = scratch / "project"
            subprocess.run(["cp", "-cR", ROOT / "test-project", project], check=True)
            settings = project / "project.godot"
            if mode == "kmixederrors":
                with settings.open("a") as config:
                    config.write('\n[editor]\nrun/main_run_args="--headless"\n')
            if mode == "knativehighlight":
                (project / "native_highlight_probe.gd").write_text("extends Node # orange\n")
            result = subprocess.run(
                [engine, "--headless", "--editor", "--path", project, "--quit-after", "6000"],
                capture_output=True, text=True, timeout=120,
                env=dict(os.environ, GODOT_KOTLIN_EDITOR_PROBE=mode),
            )
        output = result.stdout + result.stderr
        log = ROOT / "logs/development" / f"{mode}.log"
        log.write_text(output + f"\n[exit {result.returncode}]\n")
        if result.returncode or f"{marker} failures=0" not in result.stdout:
            raise RuntimeError(f"{mode} failed; see {log}")
        if mode == "kcompletion":
            unexpected = [
                line for line in output.splitlines()
                if "ERROR:" in line or "Leaked instance" in line or "leaked at exit" in line
                or ("[godot-kotlin] save " in line and not line.endswith(" result=0"))
            ]
            if unexpected:
                raise RuntimeError(f"{mode} reported errors after navigation: {unexpected[0]}; see {log}")
        print(f"{mode}: {marker} failures=0")


if __name__ == "__main__":
    main()
