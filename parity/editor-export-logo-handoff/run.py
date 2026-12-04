"""Verify a custom Kotlin export platform's logo in Godot's headless Project Export menu."""

import argparse
import json
import os
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import dev
from parity import csharp_reference as reference

EXPECTED = [
    "EXPORT_LOGO_SCOPE unreturned_and_canceled_freed=true",
    "EXPORT_PLATFORM_LOGO first=true second=true replaced=true rejected=true recovered=true "
    "removed=true released=true cleanup=true",
    "EXPORT_PLATFORM_LOGO_RESULT failures=0",
]


def verify(output):
    reference.LOGS = output
    env = dict(os.environ, LANG="en_US.UTF-8")
    env.pop("GODOT_KOTLIN_PROBE", None)
    with tempfile.TemporaryDirectory(prefix="godot-export-logo-handoff-") as workspace:
        reference.WORK = Path(workspace)
        runs = reference.run_editor_asset_workflow(
            None, None, env, dev, "export-logo-handoff", {"kotlin": "kotlin_export_logo_handoff.kt"},
            lambda workspace: None, languages=("kotlin",), probe_source=Path(__file__).with_name("probe.gd").read_text(),
            editor_flags=("--single-window", "--disable-crash-handler"),
        )
    run = runs["kotlin"]
    trace = []
    if "log" in run:
        engine_output = (output / run["log"]).read_text()
        trace = [line for line in engine_output.splitlines() if line.startswith(("EXPORT_LOGO_SCOPE ", "EXPORT_PLATFORM_LOGO"))]
        run["diagnostics"] = dev.engine_diagnostic_lines(engine_output)
    run.update(
        trace=trace,
        passed=run.get("exit") == 0 and trace == EXPECTED and not run.get("diagnostics")
        and run.get("cleanup") == reference.EXPECTED_KOTLIN_CLEANUP,
        engine_sha256=reference.sha256(dev.ENGINE),
        native_sha256=reference.sha256(dev.DEPLOYED),
    )
    return run


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    output = parser.parse_args().out.resolve()
    output.mkdir(parents=True, exist_ok=True)
    report = verify(output)
    encoded = json.dumps(report, indent=2) + "\n"
    (output / "result.json").write_text(encoded)
    print("EXPORT_PLATFORM_LOGO_DRIVER " + json.dumps(report))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
