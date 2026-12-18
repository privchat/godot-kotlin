"""Check launch receipts in exported templates without invoking LaunchServices."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import macos_launchservices as launch


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binaries", type=Path)
    parser.add_argument("logs", type=Path)
    args = parser.parse_args()
    logs = args.logs.resolve()
    logs.mkdir(parents=True, exist_ok=False)
    engines = {v: (args.binaries / f"godot.macos.template_{v}.arm64").resolve(strict=True)
               for v in launch.VARIANTS}
    launch.require_passive_templates(engines)
    results = {}
    with tempfile.TemporaryDirectory() as directory:
        scratch = Path(directory).resolve()
        template = scratch / "passive.zip"
        launch.make_template(template, engines)
        project = scratch / "project"
        subprocess.run(["cp", "-cR", launch.dev.PROJECT, project], check=True)
        launch.stage_launch_receipt(project)
        launch.configure_presets(project, template, f"io.godotkotlin.pidprobe.p{os.getpid()}")
        expected = len(list((project / "scripts").glob("*.kt")))
        for variant, preset in launch.VARIANTS.items():
            home = scratch / variant
            home.mkdir()
            app = home / "Probe.app"
            env = dict(os.environ, HOME=str(home), CFFIXED_USER_HOME=str(home))
            code, output = launch.run([launch.dev.ENGINE, "--headless", "--verbose", "--disable-crash-handler",
                                       "--path", project, f"--export-{variant}", preset, app],
                                      logs / f"{variant}-export.log", env=env, timeout=240)
            if code or not launch.shutdown_stats(output)["passed"] or launch.dev.export_log_errors(output):
                raise RuntimeError(f"{variant}: export failed")
            row = launch.verify_product(variant, app, engines[variant], logs, output, expected)
            if not row["passed"]:
                raise RuntimeError(row)
            receipt = home / ("godot-window-" + str(uuid4()))
            env.update(GODOT_KOTLIN_LAUNCH_RECEIPT=str(receipt), GODOT_KOTLIN_ACCEPTANCE_EXIT="1")
            with (logs / f"{variant}-child.log").open("w") as stream:
                with subprocess.Popen([launch.dev.product_executable(app), "--headless", "--audio-driver", "Dummy"],
                                      stdout=stream, stderr=subprocess.STDOUT, env=env) as child:
                    try:
                        rc = child.wait(timeout=60)
                    except subprocess.TimeoutExpired:
                        child.kill()
                        raise
            text = (logs / f"{variant}-child.log").read_text()
            pid = receipt.read_text()
            row.update(export_exit=code, child_exit=rc, child_pid=child.pid, reported_pid=pid.strip())
            results[variant] = row
            (logs / "results.json").write_text(json.dumps(results, indent=2) + "\n")
            if (rc or pid != f"{child.pid}\n" or text.splitlines().count("SIMULATOR_RESULT failures=0") != 1
                    or "ERROR:" in text or "leaked at exit" in text):
                raise RuntimeError(row)
            print(variant, "receipt matched", child.pid, "headless exit", rc)


if __name__ == "__main__":
    main()
