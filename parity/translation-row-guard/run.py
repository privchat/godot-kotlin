"""Verify malformed translation overrides through Godot's real Generate POT workflow."""

import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import dev
from parity import csharp_reference as reference

EXPECTED = [
    [1, True, False, False, False, True, True],
    [1, True, True, False, False, True, True],
    [1, True, False, False, True, True, True],
    [1, True, False, False, False, True, True],
    [1, True, False, False, False, True, True],
    [0, False, False, False, False, True, True],
    [1, True, True, False, False, True, True],
]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="new output directory")
    output = parser.parse_args().output.resolve()
    output.mkdir(parents=True)
    artifacts = output / "pot"
    artifacts.mkdir()
    with tempfile.TemporaryDirectory(prefix="godot-translation-row-guard-") as scratch:
        directory = Path(scratch)
        project = directory / "project"
        project.mkdir()
        i18n = project / "i18n"
        i18n.mkdir()
        shutil.copy2(Path(__file__).with_name("source.gd"), i18n / "source.gd")
        settings = project / "project.godot"
        settings.write_text(
            'config_version=5\n[application]\nconfig/name="Translation Row Guard"\n'
            f'config/use_custom_user_dir=true\nconfig/custom_user_dir_name="{directory / "user"}"\n'
            '[debug]\nfile_logging/enable_file_logging=false\n')
        reference.stage_kotlin_extension(project, "kotlin_translation_row_guard.kt", dev)
        command = [str(dev.ENGINE), "--headless", "--path", str(project)]
        env = dict(os.environ, LANG="en_US.UTF-8")
        warmup, warm_output, _ = reference.run(
            [*command, "--import", "--quit-after", "120"], output / "warmup.log", env=env, timeout=90)
        if warmup or dev.engine_diagnostic_lines(warm_output):
            code, engine_output = 1, warm_output
        else:
            addon = project / "addons/translation_guard"
            addon.mkdir()
            shutil.copy2(Path(__file__).with_name("probe.gd"), addon / "probe.gd")
            (addon / "plugin.cfg").write_text('[plugin]\nname="Translation Row Guard"\nscript="probe.gd"\n')
            with settings.open("a") as document:
                document.write('\n[editor_plugins]\nenabled=PackedStringArray("res://addons/translation_guard/plugin.cfg")\n')
            code, engine_output, _ = reference.run(
                [*command, "--editor", "--single-window", "--max-fps", "60", "--quit-after", "1800"],
                output / "engine.log", env=env, timeout=70)
        for pot in i18n.glob("*.pot"):
            shutil.copy2(pot, artifacts / pot.name)
    trace = reference.prefixed(engine_output, "TRANSLATION_ROWS ")
    result_trace = reference.prefixed(engine_output, "TRANSLATION_ROWS_RESULT ")
    cleanup = reference.kotlin_instance_cleanup(engine_output)
    ledger = next(iter(reference.prefixed(engine_output, "[godot-kotlin] script counters: ")), "")
    refused = re.search(r"\bcontainer_fail=(\d+)", ledger)
    refusals = int(refused.group(1)) if refused else None
    expected_marker = "TRANSLATION_ROWS headless=true observations=" + json.dumps(EXPECTED, separators=(",", ":"))
    expected_names = {"off.pot", "valid.pot", "context-empty.pot", "empty-row.pot", "empty-id.pot", "recovered.pot"}
    artifact_hashes = {pot.name: reference.sha256(pot) for pot in sorted(artifacts.glob("*.pot"))}
    diagnostics = [line for line in dev.export_log_errors(engine_output)
                   if not line.startswith("WARNING: No translatable strings found.")]
    result = {
        "engine_version": subprocess.check_output([str(dev.ENGINE), "--headless", "--version"], text=True).strip(),
        "engine_sha256": reference.sha256(dev.ENGINE),
        "library_sha256": reference.sha256(dev.DEPLOYED),
        "deployed_matches_build": reference.sha256(dev.DEPLOYED) == reference.sha256(dev.BUILT),
        "warmup_exit": warmup, "exit": code, "trace": trace, "result_trace": result_trace,
        "artifact_sha256": artifact_hashes, "cleanup": cleanup, "diagnostics": diagnostics,
        "container_refusals": refusals,
    }
    result["passed"] = (
        warmup == code == 0 and not diagnostics and result["deployed_matches_build"]
        and trace == [expected_marker] and result_trace == ["TRANSLATION_ROWS_RESULT failures=0"]
        and refusals == 2 and set(artifact_hashes) == expected_names
        and artifact_hashes["off.pot"] == artifact_hashes["empty-row.pot"] == artifact_hashes["empty-id.pot"]
        and artifact_hashes["valid.pot"] == artifact_hashes["recovered.pot"]
        and cleanup.get("instance_create") == cleanup.get("instance_free") == "6"
        and all(cleanup.get(field) == "0" for field in
                ("instances_alive", "pending_release", "owned_live", "script_refs_held")))
    (output / "result.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
