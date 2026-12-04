"""Exercise the actual Visual Shader editor's default selection with wide Kotlin returns."""

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import dev
from parity import csharp_reference as reference


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="new output directory")
    output = parser.parse_args().output.resolve()
    output.mkdir(parents=True)
    env = dict(os.environ, LANG="en_US.UTF-8")
    with tempfile.TemporaryDirectory(prefix="godot-visual-shader-default-") as scratch:
        directory = Path(scratch)
        project = directory / "project"
        project.mkdir()
        settings = project / "project.godot"
        settings.write_text(
            'config_version=5\n[application]\nconfig/name="Visual Shader Default Width"\n'
            f'config/use_custom_user_dir=true\nconfig/custom_user_dir_name="{directory / "user"}"\n'
            '[rendering]\nrenderer/rendering_method="gl_compatibility"\n'
            '[debug]\nfile_logging/enable_file_logging=false\n')
        reference.stage_kotlin_extension(project, "kotlin_visual_shader_default_width.kt", dev)
        command = [str(dev.ENGINE), "--headless", "--path", str(project)]
        warm, warm_log, _ = reference.run(
            [*command, "--import", "--quit-after", "120"], output / "warmup.log", env=env, timeout=90)
        addon = project / "addons/width_probe"
        addon.mkdir()
        shutil.copy2(Path(__file__).with_name("probe.gd"), addon / "probe.gd")
        (addon / "plugin.cfg").write_text('[plugin]\nname="Visual Shader Default Width Probe"\nscript="probe.gd"\n')
        with settings.open("a") as document:
            document.write('\n[editor_plugins]\nenabled=PackedStringArray("res://addons/width_probe/plugin.cfg")\n')
        if warm or dev.engine_diagnostic_lines(warm_log):
            code, log = 1, warm_log
        else:
            code, log, _ = reference.run(
                [*command, "--editor", "--single-window", "--max-fps", "60", "--quit-after", "1800"],
                output / "engine.log", env=env, timeout=70)
        trace = reference.prefixed(log, "VISUAL_SHADER_DEFAULT_WIDTH")
        cleanup = reference.kotlin_instance_cleanup(log)
        result = {
            "engine_version": subprocess.check_output([str(dev.ENGINE), "--headless", "--version"], text=True).strip(),
            "engine_sha256": reference.sha256(dev.ENGINE),
            "library_sha256": reference.sha256(dev.DEPLOYED),
            "deployed_matches_build": reference.sha256(dev.DEPLOYED) == reference.sha256(dev.BUILT),
            "warmup_exit": warm,
            "exit": code,
            "trace": trace,
            "diagnostics": dev.engine_diagnostic_lines(log),
            "cleanup": cleanup,
        }
        result["passed"] = (
            warm == 0 and code == 0 and not result["diagnostics"] and result["deployed_matches_build"]
            and trace == [
                "VISUAL_SHADER_DEFAULT_WIDTH headless=true observations="
                "[[0,true,true],[1,true,true],[0,true,true],[0,true,true],[1,true,true]]",
                "VISUAL_SHADER_DEFAULT_WIDTH_RESULT failures=0",
            ]
            and int(cleanup.get("instance_create") or "0") >= 5
            and cleanup.get("instance_create") == cleanup.get("instance_free")
            and all(cleanup.get(field) == "0" for field in
                    ("instances_alive", "pending_release", "owned_live", "script_refs_held"))
        )
    (output / "result.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
