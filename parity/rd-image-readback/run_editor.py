#!/usr/bin/env python3
"""Qualify dynamic RD texture readback inside a passive Godot editor."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from csharp_reference import LOCK, run
from macos_passive import FIXTURES, require_dedicated_desktop, require_passive_observation, PASSIVE, sha256
from macos_video_reference import BAD_OUTPUT, version


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("before", "after", "logs"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    require_dedicated_desktop()
    logs = args.logs.resolve()
    logs.mkdir(parents=True)
    results = {}
    version_name = LOCK["godot_release"].replace("-", ".") + ".kotlin_passive." + LOCK["engine_commit"][:9]
    with tempfile.TemporaryDirectory(prefix="godot-rd-image-editor-") as directory:
        scratch = Path(directory)
        watch = scratch / "watch"
        subprocess.run(["xcrun", "swiftc", "-module-cache-path", scratch / "swift-cache",
                        FIXTURES / "watch.swift", "-o", watch], check=True)
        env = dict(os.environ, GODOT_KOTLIN_PASSIVE_WINDOW="1")
        for build, binary in (("before", args.before.resolve()), ("after", args.after.resolve())):
            version(binary, version_name)
            if PASSIVE.encode() not in binary.read_bytes():
                raise SystemExit(f"{binary} lacks the passive window patch")
            for method, renderer in (("mobile", "Forward Mobile"), ("forward_plus", "Forward+")):
                for mode in ("safe", "separate"):
                    name = f"{build}-{method}-{mode}"
                    project = scratch / name
                    plugin = project / "addons/readback"
                    plugin.mkdir(parents=True)
                    shutil.copy2(Path(__file__).with_name("editor_probe.gd"), plugin)
                    (project / "project.godot").write_text(
                        'config_version=5\n[editor_plugins]\nenabled=PackedStringArray("res://addons/readback/plugin.cfg")\n')
                    (plugin / "plugin.cfg").write_text(
                        '[plugin]\nname="RD editor readback"\ndescription="Probe"\nauthor="Fixture"\nversion="1"\nscript="editor_probe.gd"\n')
                    command = [watch, "45", binary, "--editor", "--path", project, "--disable-crash-handler",
                               "--rendering-method", method, "--rendering-driver", "metal",
                               "--render-thread", mode, "--audio-driver", "Dummy"]
                    if build == "before":
                        command.extend(("--", "--expect-editor-cache"))
                    code, output, _ = run(command, logs / f"{name}.log", timeout=55, env=env)
                    trace = [line for line in output.splitlines() if line.startswith("RD_IMAGE_EDITOR ")]
                    marker = f"RD_IMAGE_EDITOR editor=true old_red=true latest_green={str(build == 'after').lower()} "
                    marker += "regular_updated=true detached=true passed=true"
                    observation = require_passive_observation(output, name, code)
                    passed = bool(code == 0 and trace == [marker] and not BAD_OUTPUT.search(output)
                                  and f" - {renderer} - Using Device" in output and observation
                                  and observation.groups() == ("true", "true"))
                    results[name] = {"passed": passed, "exit": code, "trace": trace,
                                     "window": observation[0] if observation else None, "engine_sha256": sha256(binary)}
                    print(f"{name}: {'passed' if passed else 'failed'} ({code})", flush=True)
    passed = all(result["passed"] for result in results.values())
    (logs / "result.json").write_text(json.dumps({"passed": passed, "runs": results}, indent=2) + "\n")
    return int(not passed)


if __name__ == "__main__":
    raise SystemExit(main())
