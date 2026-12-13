#!/usr/bin/env python3
"""Reconstruct expected full RGB frames for the editor and exported viewport probes (Pillow)."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from macos_video_reference import VIEWPORT_TRACE, outcome
from verify_interactions import require

STEPS = {
    "red": (32, 24, "red"), "frozen": (32, 24, "red"), "green": (32, 24, "#00ff00"),
    "resized": (48, 36, "blue"), "retained": (48, 36, "blue"), "cleared": None,
    "recovered": (48, 36, "yellow"), "detached": None,
}


def expected_pixels(spec):
    canvas = Image.new("RGB", (960, 540))
    if spec:
        width, height, color = spec
        canvas.paste(color, (10, 10, 10 + width, 10 + height))
        canvas.paste(color, (100, 10, 164, 58))
    return canvas.tobytes()


def inspect(log, shots, row, expected, managed=False):
    observed = outcome(0, log, gpu=True, kotlin=not managed, case="viewport-target",
                       shot_dir=shots, device_key="metal_device", device_prefix="Metal ")
    require(row["metal_device"] == observed["metal_device"] and observed["window_observation"] == row["window_observation"], str(shots))
    require(row["passed"] and row["exit"] == 0 and observed["passed"], str(shots))
    require(observed["images"] == row["images"] and observed["frame"] == row["frame"], str(shots))
    require(set(observed["images"]) == set(expected), "incomplete frames")
    for name, pixels in expected.items():
        with Image.open(shots / (name + ".png")) as image:
            require(image.size == (960, 540) and image.mode == "RGB" and image.tobytes() == pixels,
                    f"Unexpected pixels in {shots}/{name}")
        require(hashlib.sha256(pixels).hexdigest() == observed["images"][name]["rgba"], name)
    return observed["images"]


def verify(base):
    apps = base / "apps"
    bundles = json.loads((apps / "result.json").read_text())
    require(bundles["passed"] and bundles["distinct_uuids"] and bundles["pck_matches"], "macOS export")
    expected = {name: expected_pixels(spec) for name, spec in STEPS.items()}
    lock = json.loads((Path(__file__).resolve().parents[2] / "tools.lock.json").read_text())
    rows = {}
    for backend in ("mobile", "forward_plus"):
        for mode in ("safe", "separate"):
            key = f"{backend}-{mode}"
            ref = base / ("ref-" + key)
            report = json.loads((ref / "result.json").read_text())
            require(report["passed"] and report["renderer"] == backend and report["render_thread"] == mode, key)
            device = report["runs"]["csharp"]["metal_device"]
            renderer = "Forward+" if backend == "forward_plus" else "Forward Mobile"
            require(any(renderer + " - Using Device" in line for line in device), key)
            require(report["runs"]["kotlin"]["metal_device"] == device, key)
            for lang in ("official", "official_kotlin"):
                raw = (ref / f"{lang}.log").read_text()
                require(".official." + lock["engine_commit"][:9] in raw and "[exit 0]" in raw
                        and all(line in raw.splitlines() for line in VIEWPORT_TRACE), lang)
            images = {}
            for lang in ("csharp", "kotlin"):
                raw = (ref / f"{lang}.log").read_text()
                require("[exit 0]" in raw and f"--render-thread {mode}" in raw and f"--rendering-method {backend}" in raw, key)
                images[lang] = inspect(raw, ref / lang, report["runs"][lang], expected, lang == "csharp")
            for variant in ("debug", "release"):
                name = f"{variant}-viewport-{key}"
                product = bundles["products"][variant]
                require(product["artifact_matches"] and product["signature_exit"] == product["export_exit"] == 0, variant)
                launcher = (apps / f"{name}-launcher.log").read_text()
                require("PASSIVE_LAUNCHSERVICES registered=true window=true" in launcher and "[exit 0]" in launcher
                        and f"--render-thread {mode}" in launcher and f"--rendering-method {backend}" in launcher, key)
                raw = (apps / f"{name}-app.log").read_text()
                require("PROBE_REQUEST channel=argv scene=viewport_probe" in raw, name)
                raw += "\n" + (apps / f"{name}-app-stderr.log").read_text() + "\n" + launcher
                require(product["viewport"][key]["metal_device"] == device, name)
                images[variant] = inspect(raw, apps / name, product["viewport"][key], expected)
            require(all(image == images["csharp"] for image in images.values()), key)
            rows[key] = {lang: len(frames) for lang, frames in images.items()}
    return {"passed": True, "frames": rows, "checked_pixels": sum(sum(row.values()) for row in rows.values()) * 960 * 540}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    print(json.dumps(verify(parser.parse_args().directory), indent=2))
