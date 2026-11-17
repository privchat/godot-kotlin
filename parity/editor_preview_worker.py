#!/usr/bin/env python3
"""Run the editor preview worker in an isolated, headless CPU test engine."""

import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parent
FIXTURE = ROOT / "editor-preview-worker" / "probe.gd"

PROJECT = """config_version=5
[application]
config/name="{name}"
[editor_plugins]
enabled=PackedStringArray("res://addons/preview_worker/plugin.cfg")
"""

PLUGIN = """[plugin]
name="Preview worker probe"
script="probe.gd"
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--godot", type=Path, required=True, help="patched macOS editor executable")
    parser.add_argument("--expect-unsafe", action="store_true", help="expect the original cache-lock failure")
    args = parser.parse_args()

    with tempfile.TemporaryDirectory(prefix="godot-preview-worker-") as temp:
        scratch = Path(temp)
        engine = scratch / "Godot"
        shutil.copy2(args.godot, engine)
        (scratch / "_sc_").touch()
        project = scratch / "project"
        addon = project / "addons/preview_worker"
        addon.mkdir(parents=True)
        (project / "project.godot").write_text(PROJECT.format(name=scratch.name))
        (addon / "plugin.cfg").write_text(PLUGIN)
        shutil.copy2(FIXTURE, addon / "probe.gd")
        user_data = Path.home() / "Library/Application Support/Godot/app_userdata" / scratch.name
        if user_data.exists():
            raise RuntimeError(f"Preview probe user-data directory already exists: {user_data}")
        try:
            result = subprocess.run(
                [engine, "--headless", "--editor", "--path", project, "--log-file", scratch / "run.log"],
                env=dict(os.environ, GODOT_PREVIEW_WORKER_PROBE="1"),
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=45,
            )
        except subprocess.TimeoutExpired as error:
            print((error.stdout or b"").decode(errors="replace"), end="")
            print("PREVIEW_WORKER_PROCESS timeout")
            return 1
        finally:
            if user_data.exists():
                shutil.rmtree(user_data)

    print(result.stdout, end="")
    print(f"PREVIEW_WORKER_PROCESS exit={result.returncode}")
    if args.expect_unsafe:
        return int(result.returncode != 1 or "PREVIEW_WORKER_HOT_BLOCKED key=ID:" not in result.stdout)
    markers = [
        "PREVIEW_WORKER_COLD removed_released=true replacements=32 calls=1 off_main=true",
        "PREVIEW_WORKER_HOT calls=2 main=true unlocked=true",
        "PREVIEW_WORKER_SNAPSHOT removed_candidate_calls=0",
        "PREVIEW_WORKER_RESULT failed=false display=headless",
        "PREVIEW_WORKER_ABORT_REMOVED",
    ]
    return int(result.returncode != 0 or json.loads((ROOT.parent / "tools.lock.json").read_text())["engine_commit"][:9] not in result.stdout
               or any(result.stdout.count(marker) != 1 for marker in markers)
               or re.search(r"ERROR:|were leaked|leaked at exit|PREVIEW_WORKER_FAILURE", result.stdout) is not None)


if __name__ == "__main__":
    raise SystemExit(main())
