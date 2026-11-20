#!/usr/bin/env python3
"""Run the shared native StyleBox callback probe in an already built project."""

import argparse
import subprocess
import tempfile
from pathlib import Path

MARKER = ("STYLEBOX_DRAW_RECT dispatched=true positive=true "
          "replaced=true restored=true released=true")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", type=Path, required=True)
    parser.add_argument("--project", type=Path, required=True)
    parser.add_argument("--csharp", action="store_true")
    parser.add_argument("--log", type=Path, required=True)
    args = parser.parse_args()
    source = Path(__file__).with_name("probe.gd").read_text()
    if args.csharp:
        source = source.replace("res://scripts/kotlin_style_box.kt",
                                "res://scripts/StyleBoxDrawRectReference.cs")
    with tempfile.TemporaryDirectory(prefix="godot-stylebox-draw-rect-") as directory:
        probe = Path(directory) / "probe.gd"
        probe.write_text(source)
        result = subprocess.run(
            [str(args.engine.resolve()), "--headless", "--path",
             str(args.project.resolve()), "--script", str(probe)],
            text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=90,
        )
    args.log.parent.mkdir(parents=True, exist_ok=True)
    args.log.write_text(result.stdout + f"\nPROCESS_EXIT={result.returncode}\n")
    assert result.returncode == 0 and MARKER in result.stdout, args.log
    assert not any(token in result.stdout for token in
                   ("SCRIPT ERROR:", "ERROR:", "Leaked instance", "leaked at exit")), args.log
    print(MARKER)


if __name__ == "__main__":
    main()
