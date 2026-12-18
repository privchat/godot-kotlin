"""Run mapped and unmodified touch paths in stock arm64 application exports."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import tempfile
from zipfile import ZipFile

from macos_launchservices import (ROOT, VARIANTS, configure_presets, dev, run, sha256,
                                  shutdown_stats, stage_touch_mapping, stage_tree_probe, stage_unbuffered_output, verify_product)

SCENES = {"subviewport-touch": "touch_pair_probe", "touch-resize": "touch_resize_probe"}


def exercise(app, logs, variant, scene, mode, folder, scratch):
    key = f"{variant}-{folder}-{mode}"
    home = scratch / key
    home.mkdir()
    args = ["--mapped"] if mode == "mapped" else (["--expect-stale"] if folder == "subviewport-touch" else [])
    code, output = run([dev.product_executable(app), "--headless", "--disable-crash-handler", "--quit-after",
                        "600", "--", "--probe=" + scene, *args], logs / (key + ".log"), cwd=home,
                       env=dict(os.environ, HOME=str(home), CFFIXED_USER_HOME=str(home), GODOT_KOTLIN_PROBE=""))
    verdict = dev.project_user_dir(home) / "probe-result.json"
    if code or not verdict.exists() or "ERROR:" in output or "leaked" in output:
        raise RuntimeError(key)
    cleanup = json.loads(verdict.read_text())
    expected = dict(scene=scene, failures=0, platform="macOS", arm64=True, callables_balanced=True,
                    cleanup=dict.fromkeys(dev.CLEANUP_CELLS, 0))
    with ZipFile(ROOT / "logs/development/stable-4.8-touch-mapped/runs.zip") as z:
        reference = json.loads(z.read(f"{folder}-{mode}-2/official.json"))["official_headless"]["csharp"]
    trace = [line for line in output.splitlines() if line.startswith(("TOUCH_PAIR", "RESIZE_UI"))]
    if (not reference["passed"] or trace != reference["trace"] or cleanup != expected
            or f"PROBE_REQUEST channel=argv scene={scene}" not in output):
        raise RuntimeError(key + " trace or cleanup mismatch")
    print(key, "passed", flush=True)
    return dict(exit=code, cleanup=cleanup, trace=trace, log_sha256=sha256(logs / (key + ".log")))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--logs", type=Path, required=True)
    logs = parser.parse_args().logs.resolve()
    logs.mkdir(parents=True)
    template = dev.TEMPLATE_DIR / "macos.zip"
    archive, stock = dev.verify_macos_export_template(template)
    helper = ROOT / "examples/touch/stretch_touch.gd"
    report = dict(tpz=archive, template=stock, helper=sha256(helper), products={})
    with tempfile.TemporaryDirectory() as tmp, ZipFile(template) as package:
        scratch = Path(tmp)
        project = scratch / "project"
        subprocess.run(["cp", "-cR", dev.PROJECT, project], check=True)
        configure_presets(project, template, f"io.godotkotlin.touch.p{os.getpid()}")
        stage_unbuffered_output(project)
        if stage_touch_mapping(project) != report["helper"]:
            raise RuntimeError("mapping changed during staging")
        for folder, scene in SCENES.items():
            stage_tree_probe(project, folder, scene)
        home = scratch / "export-home"
        home.mkdir()
        for variant, preset in VARIANTS.items():
            app = scratch / variant / "Touch.app"
            app.parent.mkdir()
            engine = package.extract(f"macos_template.app/Contents/MacOS/godot_macos_{variant}.arm64", scratch)
            code, export = run([dev.ENGINE, "--headless", "--verbose", "--disable-crash-handler", "--path", project,
                                f"--export-{variant}", preset, app], logs / f"{variant}-export.log", timeout=240,
                               env=dict(os.environ, HOME=str(home), CFFIXED_USER_HOME=str(home)))
            if code or dev.export_log_errors(export) or not shutdown_stats(export)["passed"]:
                raise RuntimeError(variant + " export")
            product = verify_product(variant, app, Path(engine), logs, export, len(list((project / "scripts").glob("*.kt"))))
            if not product["passed"]:
                raise RuntimeError(product)
            if export.count("Storing File: res://stretch_touch.gd.remap") != 1:
                raise RuntimeError("missing or duplicate mapping script")
            product["export_exit"] = code
            report["products"][variant] = product
        if len({p["library_uuid"] for p in report["products"].values()}) != 2:
            raise RuntimeError("identical binding UUIDs")
        project.rename(scratch / "detached-project")
        for variant, product in report["products"].items():
            app = scratch / variant / "Touch.app"
            product["runs"] = {
                folder + "-" + mode: exercise(app, logs, variant, scene, mode, folder, scratch)
                for folder, scene in SCENES.items() for mode in ("stock", "mapped")
            }
    (logs / "report.json").write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    main()
