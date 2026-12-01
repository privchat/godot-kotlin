#!/usr/bin/env python3
"""Examine public export-platform Error results with the official editor in headless mode."""
import argparse
import json
from pathlib import Path
import shutil
import sys
import tempfile

PROBE = Path(__file__).resolve().with_name("probe.gd")
sys.path.insert(0, str(PROBE.parents[1]))
import custom_export_platform as portable

SHARED = "CUSTOM_EXPORT_ERRORS_SHARED ready=true valid=true recovered=true preserved=true"


def check(engine, project, out, *, csharp_env=None):
    driver = project / "addons/driver"
    driver.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(PROBE, driver / "probe.gd")
    (driver / "plugin.cfg").write_text('[plugin]\nname="Export Error Probe"\nscript="probe.gd"\n')
    config = project / "project.godot"
    original = config.read_text()
    section = '\n[editor_plugins]\nenabled=PackedStringArray("res://addons/driver/plugin.cfg")\n'
    if "[editor_plugins]" not in original:
        config.write_text(original + section)
    options = ["--", "--csharp"] if csharp_env is not None else []
    out.mkdir(parents=True, exist_ok=True)
    base = project.parent / "actual-base.pck"
    base.unlink(missing_ok=True)
    env = {**(csharp_env or {}), "GODOT_KOTLIN_EXPORT_ERROR_BASE": str(base)}
    try:
        result, events = portable.run(engine, project, ["--editor", "--path", str(project), "--quit-after", "900", *options],
                                      out / "editor.log", extra_env=env)
    finally:
        config.write_text(original)
    markers = [line for line in result.stdout.splitlines() if line.startswith("CUSTOM_EXPORT_ERRORS_")]
    packed = False
    if base.is_file():
        with base.open("rb") as data:
            packed = data.read(4) == b"GDPC"
    kinds = ["custom_platform:initialize", "custom_platform:cleanup"]
    observed = [event for event in events if event in kinds]
    lifecycle = (observed == kinds if csharp_env is None else
                 all(marker in result.stdout for marker in ("CSHARP_DATA_EXPORT initialized", "CSHARP_DATA_EXPORT cleaned")))
    ownership = None if csharp_env is not None else portable.check_ownership(result.stdout, 1)
    passed = (result.returncode == 0 and SHARED in markers and packed and lifecycle
              and "CUSTOM_EXPORT_ERRORS_RESULT failures=0" in markers and portable.FAILURE.search(result.stdout) is None)
    data = {"passed": passed, "exit": result.returncode, "markers": markers, "actual_base_pck": packed,
            "base_sha256": portable.digest(base) if packed else None, "base_bytes": base.stat().st_size if packed else 0,
            "initialized_and_cleaned": lifecycle, "ownership": ownership, "csharp": csharp_env is not None}
    (out / "result.json").write_text(json.dumps(data, indent=2) + "\n")
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    arguments = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="godot-kotlin-export-errors-") as directory:
        project = Path(directory).resolve() / "project"
        portable.make_project(project, "kotlin_pack", plugin=False)
        (project / "export_presets.cfg").unlink()
        portable.warm_editor(portable.GODOT_APP / portable.EDITOR_BINARY, arguments.out.resolve().parent,
                             project, "export-errors")
        result = check(portable.GODOT_APP / portable.EDITOR_BINARY, project, arguments.out.resolve())
    print("CUSTOM_EXPORT_ERROR_DRIVER", json.dumps(result))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
