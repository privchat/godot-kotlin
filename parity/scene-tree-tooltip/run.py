#!/usr/bin/env python3
"""Compare native Scene dock tooltip refresh before and after the scene tree patch."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from csharp_reference import LOCK, prefixed, run
from macos_passive import FIXTURES, require_dedicated_desktop, require_passive_observation, PASSIVE, sha256
from macos_video_reference import BAD_OUTPUT, version

HERE = Path(__file__).resolve().parent
MARKER = "SCENE_TOOLTIP shown=true native=true captured=true row_updated=true"
BEFORE = [
    f"{MARKER} refreshed=false old_gone=false stationary=true",
    "SCENE_TOOLTIP_LEGACY_BATCH target_applied=true sibling_applied=false",
]
AFTER = [
    f"{MARKER} refreshed=true old_gone=true stationary=true",
    "SCENE_TOOLTIP_BATCH both_rows=true latest=true intermediate_gone=true captured=true stationary=true",
    "SCENE_TOOLTIP_DELETE removed=true no_deleted_tip=true remaining=true stationary=true",
    "SCENE_TOOLTIP_SWITCH new_scene=true no_old_tab_tip=true native=true captured=true passed=true",
]


def stage(project):
    plugin = project / "addons/scene_tooltip"
    plugin.mkdir(parents=True)
    shutil.copy2(HERE / "probe.gd", plugin)
    (plugin / "plugin.cfg").write_text(
        '[plugin]\nname="Scene tooltip probe"\ndescription="Scene dock tooltip live update"\n'
        'author="Godot Kotlin"\nversion="1"\nscript="probe.gd"\n')
    (project / "project.godot").write_text(
        'config_version=5\n[application]\nconfig/name="Scene tooltip fixture"\n'
        '[editor_plugins]\nenabled=PackedStringArray("res://addons/scene_tooltip/plugin.cfg")\n'
        '[gui]\ntimers/tooltip_delay_sec=0.05\n')
    (project / "hover.tscn").write_text(
        '[gd_scene format=3]\n\n[node name="TooltipRoot" type="Node"]\n\n'
        '[node name="HoverTarget" type="Node" parent="."]\neditor_description = "Initial scene description"\n\n'
        '[node name="OtherTarget" type="Node" parent="."]\neditor_description = "Other initial description"\n')
    (project / "next.tscn").write_text('[gd_scene format=3]\n\n[node name="NextScene" type="Node"]\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for argument in ("before", "after", "logs"):
        parser.add_argument(f"--{argument}", type=Path, required=True)
    args = parser.parse_args()
    require_dedicated_desktop()
    logs = args.logs.resolve()
    logs.mkdir(parents=True, exist_ok=False)
    results = {}
    with tempfile.TemporaryDirectory(prefix="godot-scene-tooltip-") as directory:
        scratch = Path(directory)
        watcher = scratch / "watch"
        subprocess.run(["xcrun", "swiftc", "-module-cache-path", scratch / "swift-cache",
                        FIXTURES / "watch.swift", "-o", watcher], check=True)
        for name, binary, expected, frames in (
            ("before", args.before.resolve(), BEFORE, {"before.png"}),
            ("after", args.after.resolve(), AFTER, {"before.png", "after.png", "batched.png"}),
        ):
            release = LOCK["godot_release"].replace("-", ".")
            version(binary, f"{release}.kotlin_passive.{LOCK['engine_commit'][:9]}")
            engine_data = binary.read_bytes()
            if PASSIVE.encode() not in engine_data or b"GODOT_KOTLIN_PASSIVE_POINTER" not in engine_data:
                raise SystemExit(f"{binary} lacks passive native input")
            del engine_data
            home = scratch / f"home-{name}"
            home.mkdir()
            project = scratch / name
            stage(project)
            output_folder = logs / name
            output_folder.mkdir()
            env = dict(os.environ, HOME=str(home), SCENE_TOOLTIP_LOGS=str(output_folder),
                       GODOT_KOTLIN_PASSIVE_WINDOW="1", GODOT_KOTLIN_PASSIVE_POINTER="1")
            command = [watcher, "40", binary, "--path", project, "--editor", "--disable-crash-handler",
                       "--rendering-method", "mobile", "--rendering-driver", "metal", "--audio-driver", "Dummy"]
            if name == "before":
                command.extend(("--", "--expect-stale"))
            code, output, _ = run(command, output_folder / "editor.log", env=env, timeout=55)
            window = require_passive_observation(output, name, code)
            markers = [row for row in output.splitlines() if row.startswith(
                ("SCENE_TOOLTIP ", "SCENE_TOOLTIP_LEGACY_BATCH ", "SCENE_TOOLTIP_BATCH ",
                 "SCENE_TOOLTIP_DELETE ", "SCENE_TOOLTIP_SWITCH "))]
            images = {image.name: sha256(image) for image in output_folder.glob("*.png") if image.stat().st_size > 256}
            passed = bool(code == 0 and window and window.groups() == ("true", "true")
                          and "Metal " in output and not BAD_OUTPUT.search(output) and markers == expected
                          and set(images) == frames and len(set(images.values())) == len(images))
            results[name] = {"passed": passed, "exit": code, "trace": markers,
                             "window": window[0] if window else None, "screenshots": images,
                             "binary_sha256": sha256(binary)}
            print(f"{name}: {'passed' if passed else 'failed'} ({code})", flush=True)
    passed = all(case["passed"] for case in results.values())
    result = {"passed": passed, "engine_commit": LOCK["engine_commit"], "runs": results}
    (logs / "result.json").write_text(json.dumps(result, indent=2) + "\n")
    return int(not passed)


if __name__ == "__main__":
    raise SystemExit(main())
