"""Exercise signed gizmo priorities through the locked headless 3D editor."""

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import dev
from parity import csharp_reference as reference


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="new output directory")
    output = parser.parse_args().output.resolve()
    output.mkdir(parents=True)
    reference.WORK = output / "work"
    reference.WORK.mkdir()
    reference.LOGS = output / "logs"
    reference.LOGS.mkdir()

    def prepare(workspace):
        (workspace / "gizmo_priority.tscn").write_text(
            '[gd_scene format=3]\n\n[node name="PriorityScene" type="Node3D"]\n')

    result = reference.run_editor_asset_workflow(
        None, None, dict(os.environ), dev, "editor-gizmo-priority", {"kotlin": "kotlin_gizmo_factory_plugin.kt"}, prepare,
        extra_kotlin_scripts=("kotlin_gizmo_factory_gizmo.kt",),
        editor_flags=("--disable-crash-handler",), languages=("kotlin",),
        probe_source=(Path(__file__).parent / "probe.gd").read_text())
    trial = result["kotlin"]
    if "log" in trial:
        log = (reference.LOGS / trial["log"]).read_text()
        trial["trace"] = reference.prefixed(log, "EDITOR_GIZMO_PRIORITY")
    cleanup = trial.get("cleanup", {})
    result["engine_version"] = subprocess.check_output([str(dev.ENGINE), "--headless", "--version"], text=True).strip()
    result["engine_sha256"] = reference.sha256(dev.ENGINE)
    result["library_sha256"] = reference.sha256(dev.DEPLOYED)
    result["built_deploy_match"] = result["library_sha256"] == reference.sha256(dev.BUILT)
    result["tools_lock_sha256"] = reference.sha256(ROOT / "tools.lock.json")
    result["passed"] = (
        trial.get("warmup_exit") == 0 and trial.get("exit") == 0 and not trial.get("diagnostics")
        and trial.get("trace") == [
            "EDITOR_GIZMO_PRIORITY order=Maximum|High|Lower overflow|Upper overflow|Low|Minimum cleanup=true",
            "EDITOR_GIZMO_PRIORITY_RESULT failures=0",
        ]
        and int(cleanup.get("instance_create") or "0") >= 12
        and cleanup.get("instance_create") == cleanup.get("instance_free")
        and all(cleanup.get(field) == "0" for field in
                ("instances_alive", "pending_release", "owned_live", "script_refs_held"))
        and result["built_deploy_match"])
    (output / "result.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
