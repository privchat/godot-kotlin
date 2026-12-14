"""Run the real export router with and without a requested GPU on stock headless Godot."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import tempfile

from macos_launchservices import dev, run, stage_tree_probe
from macos_video_reference import BAD_OUTPUT, stage_rate_map_fixture
from media_products import CALLBACK_FRAMES, RENDER_FRAMES, TOOLTIP_PANELS, scene_name
from verify_interactions import require


def check(logs):
    logs.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory(prefix="render-router-") as tmp:
        scratch = Path(tmp)
        project = scratch / "project"
        subprocess.run(["cp", "-cR", dev.PROJECT, project], check=True)
        stage_rate_map_fixture(scratch, (project,), logs)
        for case in (*RENDER_FRAMES, *CALLBACK_FRAMES, *TOOLTIP_PANELS):
            scene = scene_name(case)
            stage_tree_probe(project, case, scene, media=True)
            for group, flags in (("staged", []), ("reject", ["--require-rendering-device"])):
                name = case + "-" + group
                home = scratch / name
                home.mkdir()
                command = [dev.ENGINE, "--headless", "--path", project, "res://scene/simulator_acceptance.tscn",
                           "--fixed-fps", "60", "--quit-after", "300", "--", "--probe=" + scene, *flags]
                code, output = run(command, logs / (name + ".log"), timeout=45,
                                   env=dict(os.environ, HOME=str(home), CFFIXED_USER_HOME=str(home), GODOT_KOTLIN_PROBE=""))
                expected = int(bool(flags))
                error = "ERROR: The requested graphics backend is unavailable"
                if expected and case == "animation-blank":
                    require(output.count(error) == 1, name)
                    output = output.replace(error, "")
                require(code == expected and not BAD_OUTPUT.search(output)
                        and f"PROBE_REQUEST channel=argv scene={scene}" in output
                        and f"PROBE_CLEANUP scene={scene} failures={expected}" in output, name)
                raw = (dev.project_user_dir(home) / "probe-result.json").read_bytes()
                (logs / (name + ".json")).write_bytes(raw)
                require(json.loads(raw) == dict(scene=scene, failures=expected, platform="macOS", arm64=True,
                                                callables_balanced=True, cleanup=dict.fromkeys(dev.CLEANUP_CELLS, 0)), name)
                print(name, "exit", code, "clean")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--logs", type=Path, required=True)
    check(parser.parse_args().logs)
