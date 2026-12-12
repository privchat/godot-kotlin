#!/usr/bin/env python3
"""Compare the Movie File save dialog before and after refreshing writer filters."""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from csharp_reference import LOCK, run
from macos_passive import FIXTURES, PASSIVE, sha256
from macos_video_reference import version

HERE = Path(__file__).resolve().parent
FORMATS = ["*.avi", "*.ogv", "*.png"]
EXTRA = ["*.avi", "*.kcap", "*.ogv", "*.png"]
ROWS = re.compile(r"^MOVIE_FILTERS (initial|registered|released) (\[.*\]) visible=true$", re.M)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--before", required=True, type=Path)
    parser.add_argument("--after", required=True, type=Path)
    parser.add_argument("--logs", required=True, type=Path)
    args = parser.parse_args()
    logs = args.logs.resolve()
    logs.mkdir(parents=True, exist_ok=False)
    results = {}
    with tempfile.TemporaryDirectory(prefix="godot-movie-filters-") as directory:
        scratch = Path(directory)
        watcher = scratch / "watch"
        subprocess.run(["xcrun", "swiftc", "-module-cache-path", scratch / "swift-cache",
                        FIXTURES / "watch.swift", "-o", watcher], check=True)
        for name, binary, expected_exit, expected_registered in (
            ("before", args.before.resolve(), 1, FORMATS),
            ("after", args.after.resolve(), 0, EXTRA),
        ):
            release = LOCK["godot_release"].replace("-", ".")
            version(binary, f"{release}.kotlin_passive.{LOCK['engine_commit'][:9]}")
            if PASSIVE.encode() not in binary.read_bytes():
                raise SystemExit(f"{binary} lacks the passive window patch")
            project = scratch / name
            plugin = project / "addons/filter_probe"
            plugin.mkdir(parents=True)
            shutil.copy2(HERE / "probe.gd", plugin)
            (plugin / "plugin.cfg").write_text('[plugin]\nname="Movie filter probe"\ndescription="Project Settings file filter regression"\n'
                                      'author="Godot Kotlin"\nversion="1"\nscript="probe.gd"\n')
            (project / "project.godot").write_text(
                'config_version=5\n[application]\nconfig/name="Movie writer filters"\n'
                '[editor_plugins]\nenabled=PackedStringArray("res://addons/filter_probe/plugin.cfg")\n')
            home = scratch / (name + "-home")
            home.mkdir()
            output = logs / name
            output.mkdir()
            env = dict(os.environ, HOME=str(home), MOVIE_FILTER_PROBE_OUTPUT=str(output),
                       GODOT_KOTLIN_PASSIVE_WINDOW="1", GODOT_KOTLIN_PASSIVE_POINTER="1")
            command = [watcher, "35", binary, "--path", project, "--editor", "--disable-crash-handler",
                       "--rendering-method", "mobile", "--rendering-driver", "metal", "--audio-driver", "Dummy"]
            code, trace, _ = run(command, output / "editor.log", env=env, timeout=45)
            filters = dict((phase, json.loads(values)) for phase, values in ROWS.findall(trace))
            expected = dict(initial=FORMATS, registered=expected_registered, released=FORMATS)
            window = ("PASSIVE_OBSERVED activated=false front_unchanged=true pointer_unchanged=true "
                      f"timeout=false child_exit={expected_exit}")
            screenshot_hashes = {image.stem: sha256(image) for image in output.glob("*.png")}
            result_marker = f"MOVIE_FILTER_RESULT passed={str(not expected_exit).lower()} writer_released=true"
            same_frame = screenshot_hashes.get("initial") == screenshot_hashes.get("released")
            new_frame = screenshot_hashes.get("initial") != screenshot_hashes.get("registered")
            passed = (code == expected_exit and filters == expected and result_marker in trace
                      and trace.count("MOVIE_FILTERS ") == 3 and window in trace
                      and "Metal " in trace and "ERROR:" not in trace and "WARNING:" not in trace
                      and set(screenshot_hashes) == set(expected) and same_frame
                      and new_frame == (expected_exit == 0))
            results[name] = {"passed": passed, "exit": code, "filters": filters, "window": window if window in trace else None,
                             "screenshots": screenshot_hashes, "binary_sha256": sha256(binary)}
            print(f"{name}: {'passed' if passed else 'failed'} ({code})", flush=True)
    passed = all(result["passed"] for result in results.values())
    report = {"passed": passed, "engine_commit": LOCK["engine_commit"], "runs": results}
    (logs / "result.json").write_text(json.dumps(report, indent=2) + "\n")
    return int(not passed)


if __name__ == "__main__":
    raise SystemExit(main())
