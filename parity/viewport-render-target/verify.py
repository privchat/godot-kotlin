#!/usr/bin/env python3
"""Reconstruct expected full RGB frames for the editor and exported viewport probes (Pillow)."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from macos_video_reference import VIEWPORT_TRACE, VIEWPORT_SWITCH, outcome
from verify_interactions import require

STEPS = {
    "red": (32, 24, "red"), "frozen": (32, 24, "red"), "green": (32, 24, "#00ff00"),
    "resized": (48, 36, "blue"), "retained": (48, 36, "blue"), "cleared": None,
    "recovered": (48, 36, "yellow"), "detached": None,
}


SWITCH_STEPS = {
    "split": (48, 36, "yellow", "cyan"), "independent": (48, 36, "red", "cyan"),
    "switched": (40, 28, "cyan"), "retired": (40, 28, "cyan"),
    "hud_only": (0, 0, None, "magenta"), "all_off": None,
}


def expected_pixels(spec, mode="RGB"):
    canvas = Image.new(mode, (960, 540), "black")
    if spec:
        width, height, color, *hud = spec
        if color:
            canvas.paste(color, (10, 10, 10 + width, 10 + height))
        canvas.paste(hud[0] if hud else color, (100, 10, 164, 58))
    return canvas.tobytes()


def inspect(log, shots, row, expected, managed=False, gl=False):
    device_key = "opengl_device" if gl else "metal_device"
    observed = outcome(0, log, gpu=True, kotlin=not managed, case="viewport-target",
                       shot_dir=shots, device_key=device_key, device_prefix="OpenGL API " if gl else "Metal ",
                       legacy_viewport="split" not in expected)
    require(row[device_key] == observed[device_key] and observed["window_observation"] == row["window_observation"], str(shots))
    require(row["passed"] and row["exit"] == 0 and observed["passed"], str(shots))
    require(observed["images"] == row["images"] and observed["frame"] == row["frame"], str(shots))
    require(set(observed["images"]) == set(expected), "incomplete frames")
    for name, pixels in expected.items():
        with Image.open(shots / (name + ".png")) as image:
            require(image.size == (960, 540) and image.mode == ("RGBA" if gl else "RGB") and image.tobytes() == pixels,
                    f"Unexpected pixels in {shots}/{name}")
        require(hashlib.sha256(pixels).hexdigest() == observed["images"][name]["rgba"], name)
    return observed["images"]


def check_input(apps, bundles):
    from macos_launchservices import MENU_TRACE

    require(bundles["same_input_frames"] and bundles["same_menu_frames"], "input parity")
    modes = {"launch": "", "forward_plus": "-forward-plus",
             "gl_compatibility-safe": "-gl_compatibility-safe", "gl_compatibility-separate": "-gl_compatibility-separate"}
    for key, suffix in modes.items():
        gl = key.startswith("gl_")
        renderer = "gl_compatibility" if gl else "mobile" if key == "launch" else "forward_plus"
        driver = "opengl3" if gl else "metal"
        hashes = []
        for variant in ("debug", "release"):
            name = variant + suffix
            product = bundles["products"][variant]
            require(product["built_sha256"] == product["deployed_sha256"] and product["passed"], name)
            row = product[key]
            launch = (apps / f"{name}-launcher.log").read_text()
            log = (apps / f"{name}-app.log").read_text()
            require(row["passed"] and row["launcher_exit"] == 0 and row["clicked"] and row["dragged"]
                    and row["launchservices_window"] and "PASSIVE_LAUNCHSERVICES registered=true window=true" in launch
                    and "PASSIVE_OBSERVED activated=false front_unchanged=true pointer_unchanged=true timeout=false child_exit=0"
                    in launch and "[exit 0]" in launch, name)
            require(f"--rendering-method {renderer} --rendering-driver {driver}" in launch, name)
            if gl:
                require("--render-thread " + key.split("-")[1] in launch and "Compatibility - Using Device" in log, name)
            require(row["opengl" if gl else "metal"] in log.splitlines(), name)
            verdict = json.loads((apps / f"{name}-probe-result.json").read_text())
            require(verdict == row["verdict"] and verdict["callables_balanced"] and verdict["failures"] == 0
                    and verdict["cleanup"] and not any(verdict["cleanup"].values()), name)
            for marker in ("EXPORT_INPUT keyboard=true drawn=true down=true drag=true finish=true", MENU_TRACE,
                           "MOUSE_RESULT failures=0", "PROBE_CLEANUP scene=mouse_probe failures=0"):
                require(log.splitlines().count(marker) == 1, f"{name} {marker}")
            require("clicks=1 last=20.0,20.0=true" in log and "dropped=payload@20,30->50,40" in log
                    and "focused=false" in log, name)
            for stage in ("input", "menu"):
                frame = apps / f"{name}-{stage}.png"
                require(hashlib.sha256(frame.read_bytes()).hexdigest() == row[f"{stage}_frame_sha256"], str(frame))
                with Image.open(frame) as image:
                    require(image.size == (960, 540) and image.mode == ("RGBA" if gl else "RGB"), str(frame))
                    require(len(image.getcolors(2) or []) == 0, str(frame))
            hashes.append((row["input_frame_sha256"], row["menu_frame_sha256"]))
        require(hashes[0] == hashes[1], key)


def verify(base, require_compatibility=False):
    apps = base / "apps"
    manifest = (apps / "result.json").read_bytes()
    # Only the original archived application manifest may omit the six switch frames.
    legacy = hashlib.sha256(manifest).hexdigest() == "9f87764053d899d22ec122ebb5706e268ed2682c8240d7ee55400127f3210e69"
    bundles = json.loads(manifest)
    require(bundles["passed"] and bundles["distinct_uuids"] and bundles["pck_matches"], "macOS export")
    for variant in ("debug", "release"):
        product = bundles["products"][variant]
        launch = product["launch"]
        verdict = launch["verdict"]
        require(launch["passed"] and launch["clicked"] and launch["dragged"] and launch["launchservices_window"]
                and launch["launcher_exit"] == 0 and verdict["callables_balanced"]
                and verdict["failures"] == 0 and not any(verdict["cleanup"].values()), variant)
        launcher = (apps / f"{variant}-launcher.log").read_text()
        require("PASSIVE_OBSERVED activated=false front_unchanged=true pointer_unchanged=true timeout=false child_exit=0"
                in launcher and "[exit 0]" in launcher, variant)
        log = (apps / f"{variant}-app.log").read_text()
        require("MOUSE_RESULT failures=0" in log and "clicks=1 last=20.0,20.0=true" in log
                and "dropped=payload@20,30->50,40" in log and "focused=false" in log, variant)
    require(bundles["products"]["debug"]["library_uuid"] != bundles["products"]["release"]["library_uuid"]
            and bundles["products"]["debug"]["pck_sha256"] == bundles["products"]["release"]["pck_sha256"],
            "expected distinct binaries with identical PCKs")
    compatibility = bundles.get("viewport_compatibility", False)
    require(not require_compatibility or compatibility, "missing OpenGL applications")
    if compatibility:
        check_input(apps, bundles)
    steps = STEPS if legacy else {**STEPS, **SWITCH_STEPS}
    lock = json.loads((Path(__file__).resolve().parents[2] / "tools.lock.json").read_text())
    rows = {}
    backends = ["mobile", "forward_plus"]
    if not legacy:
        backends.append("gl_compatibility")
    for backend in backends:
        gl = backend == "gl_compatibility"
        expected = {name: expected_pixels(spec, "RGBA" if gl else "RGB") for name, spec in steps.items()}
        device_key = "opengl_device" if gl else "metal_device"
        for mode in (("safe",) if gl and not compatibility else ("safe", "separate")):
            key = f"{backend}-{mode}"
            ref = base / ("ref-" + key)
            report = json.loads((ref / "result.json").read_text())
            require(report["passed"] and report["renderer"] == backend and report["render_thread"] == mode, key)
            device = report["runs"]["csharp"][device_key]
            renderer = {"gl_compatibility": "Compatibility", "forward_plus": "Forward+", "mobile": "Forward Mobile"}[backend]
            require(any(renderer in line and "Using Device" in line for line in device), key)
            require(report["runs"]["kotlin"][device_key] == device, key)
            for lang in ("official", "official_kotlin"):
                raw = (ref / f"{lang}.log").read_text()
                control = report["runs"][lang]
                require(control["passed"] and control["exit"] == 0 and not control["images"], lang)
                require(".official." + lock["engine_commit"][:9] in raw and "[exit 0]" in raw
                        and all(line in raw.splitlines() for line in VIEWPORT_TRACE)
                        and (legacy or VIEWPORT_SWITCH in raw.splitlines()), lang)
            images = {}
            for lang in ("csharp", "kotlin"):
                raw = (ref / f"{lang}.log").read_text()
                require("[exit 0]" in raw and f"--render-thread {mode}" in raw and f"--rendering-method {backend}" in raw, key)
                images[lang] = inspect(raw, ref / lang, report["runs"][lang], expected, lang == "csharp", gl)
            for variant in (() if gl and not compatibility else ("debug", "release")):
                name = f"{variant}-viewport-{key}"
                product = bundles["products"][variant]
                require(product["artifact_matches"] and product["signature_exit"] == product["export_exit"] == 0, variant)
                launcher = (apps / f"{name}-launcher.log").read_text()
                require("PASSIVE_LAUNCHSERVICES registered=true window=true" in launcher and "[exit 0]" in launcher
                        and f"--render-thread {mode}" in launcher and f"--rendering-method {backend}" in launcher, key)
                driver = "opengl3" if gl else "metal"
                require(f"--rendering-driver {driver}" in launcher, name)
                raw = (apps / f"{name}-app.log").read_text()
                require("PROBE_REQUEST channel=argv scene=viewport_probe" in raw, name)
                raw += "\n" + (apps / f"{name}-app-stderr.log").read_text() + "\n" + launcher
                require(product["viewport"][key][device_key] == device, name)
                images[variant] = inspect(raw, apps / name, product["viewport"][key], expected, gl=gl)
            require(all(image == images["csharp"] for image in images.values()), key)
            rows[key] = {lang: len(frames) for lang, frames in images.items()}
    return {"passed": True, "frames": rows, "checked_pixels": sum(sum(row.values()) for row in rows.values()) * 960 * 540}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--require-compatibility", action="store_true", help="Require OpenGL application and input captures")
    args = parser.parse_args()
    print(json.dumps(verify(args.directory, args.require_compatibility), indent=2))
