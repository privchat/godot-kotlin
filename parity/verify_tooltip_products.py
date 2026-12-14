"""Replay official controls and verify the same hover point across language changes."""
import hashlib
from io import BytesIO
import json
import re
from pathlib import Path
import sys
from zipfile import Path as ZipPath, ZipFile

from PIL import Image, ImageChops

from macos_video_reference import BAD_OUTPUT, TOOLTIP_FRAMES
from media_products import BACKENDS, THREADS, scene_name
from verify_interactions import OBSERVED, require
from verify_media_matrix import clean, verify_apps, verify_pair

CASE = "tooltip"


def sample(case, step, data, digest):
    image = Image.open(BytesIO(data))
    require(image.size == (320, 180) and image.mode in ("RGB", "RGBA")
            and hashlib.sha256(image.tobytes()).hexdigest() == digest, (case, step))


def check_anchors(raw):
    points = re.findall(r"^GAME_TOOLTIP_POSITION expected=\([^)]+\) actual=\(([^,]+),([^)]+)\)$", raw, re.M)
    inside = (10, 10)
    require(len(points) == 4 and all(abs(float(x) - u) < 0.001 and abs(float(y) - v) < 0.001
                                     for (x, y), (u, v) in zip(points, [inside, (70, 20), inside, inside])), points)


def check_frames(folder, images, method):
    require(set(images) == set(TOOLTIP_FRAMES), str(folder))
    frames = {}
    for step, hashes in images.items():
        data = (folder / (step + ".png")).read_bytes()
        sample(CASE, step, data, hashes["rgba"])
        frames[step] = Image.open(BytesIO(data)).convert("RGB")
    # Compare visible channels, including on OpenGL where alpha is unchanged.
    delta = ImageChops.difference(frames["translated"], frames["source"])
    left = 12 if method == "gl_compatibility" else 11
    require(delta.getbbox() == (left, 10, 70, 19)
            and frames["translated"].tobytes() == frames["restored"].tobytes()
            and len({image.tobytes() for image in frames.values()}) == 4, str(folder))


def verify(directory):
    root = Path(__file__).resolve().parents[1]
    commit = json.loads((root / "tools.lock.json").read_text())["engine_commit"][:9]
    inputs = json.loads((directory.parent / "stable-4.8-shortcut-context/inputs.json").read_text())
    with ZipFile(directory / "windows.zip") as archive:
        base = ZipPath(archive)
        apps = base / "apps"
        report = json.loads((apps / "result.json").read_text())
        require(report["passed"] and report["pck_matches"] and report["distinct_uuids"]
                and report["engine_sha256"] == inputs["templates"], "export")
        products = report["products"]
        require(set(products) == {"debug", "release"}, "variants")
        for variant, product in products.items():
            require(product["passed"] and product["artifact_matches"]
                    and product["export_exit"] == product["signature_exit"] == 0
                    and product["built_sha256"] == product["deployed_sha256"]
                    and product["skipped_kt_sources"] > 0
                    and OBSERVED in (apps / (variant + "-launcher.log")).read_text(), variant)
        scene = scene_name(CASE)
        for group, code in (("staged", 0), ("reject", 1)):
            name = "router/" + CASE + "-" + group
            raw = archive.read(name + ".log").decode()
            require("--headless" in raw and ("--require-rendering-device" in raw) == bool(code)
                    and not BAD_OUTPUT.search(raw) and raw.strip().endswith(f"[exit {code}]")
                    and f"GAME_CONTROL_TOOLTIP_RESULT failures={code}" in raw
                    and f"PROBE_CLEANUP scene={scene} failures={code}" in raw
                    and json.loads(archive.read(name + ".json")) == dict(clean(scene), failures=code), group)
        for method in BACKENDS:
            for thread in THREADS:
                key = method + "-" + thread
                folder = base / "refs" / key / CASE
                ref = verify_pair(folder, method, thread, CASE, commit,
                                  steps=TOOLTIP_FRAMES, check_pixels=sample)
                require(ref["kotlin_dylib_sha256"] == products["debug"]["deployed_sha256"]
                        and all(ref["binary_sha256"][k] == v for k, v in inputs["editors"].items()), key)
                for language in ("csharp", "kotlin"):
                    check_anchors((folder / (language + ".log")).read_text())
                    check_frames(folder / language, ref["runs"][language]["images"], method)
                verify_apps(apps, products, ref)
                for variant in products:
                    name = f"{variant}-{CASE}-{key}"
                    launcher = (apps / (name + "-launcher.log")).read_text().splitlines()[0].split()
                    flag = "--require-opengl" if method == "gl_compatibility" else "--require-rendering-device"
                    require(flag in launcher and "320x180" in launcher, name)
                    check_anchors((apps / (name + "-engine.log")).read_text())
                    check_frames(apps / name, products[variant]["media"][CASE][key]["images"], method)
    print("Verified 6 language pairs, 12 packaged tooltip runs and 120 frames")


if __name__ == "__main__":
    verify(Path(sys.argv[1]))
