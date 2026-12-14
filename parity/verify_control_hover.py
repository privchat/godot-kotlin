"""Verify native popup ownership on the same 4.8-stable base before and after the patch."""
import hashlib
from io import BytesIO
import json
from pathlib import Path
import sys
from zipfile import Path as ZipPath, ZipFile

from PIL import Image

from macos_video_reference import HOVER_FRAMES
from media_products import BACKENDS, THREADS
from verify_interactions import OBSERVED, require
from verify_media_matrix import verify_apps, verify_pair

CASE = "control-hover"


def sample(case, step, data, digest):
    image = Image.open(BytesIO(data))
    require(image.width > 40 and image.height > 10 and image.mode in ("RGB", "RGBA")
            and image.convert("RGB").getcolors(16) is None
            and hashlib.sha256(image.tobytes()).hexdigest() == digest, (case, step))


def check_frames(folder, images):
    require(set(images) == set(HOVER_FRAMES), str(folder))
    for step, hashes in images.items():
        sample(CASE, step, (folder / (step + ".png")).read_bytes(), hashes["rgba"])


def verify(directory):
    root = Path(__file__).resolve().parents[1]
    commit = json.loads((root / "tools.lock.json").read_text())["engine_commit"][:9]
    inputs = json.loads((directory / "inputs.json").read_text())
    with ZipFile(directory / "build.zip") as build:
        digest = hashlib.sha256(build.read("combined.patch")).hexdigest()
        require(inputs["patch"] == digest and inputs["source_diffs"] == dict.fromkeys(
            ("engine", "src-debug", "src-release"), digest), "profile mismatch")
        for target in ("ordinary", "mono", "debug", "release"):
            require(b"scons: done building targets." in build.read(target + ".log"), target)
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
        for language in ("csharp", "kotlin"):
            fixed = (base / "headless" / (language + ".log")).read_text()
            require("--headless" in fixed and "--expect-stale" not in fixed
                    and "CONTROL_HOVER_PARENT updated=true stale=false" in fixed
                    and "CONTROL_HOVER_TITLE cleared=true stale=false" in fixed
                    and "CONTROL_HOVER_RESULT failures=0" in fixed
                    and fixed.strip().endswith("[exit 0]"), language)
            raw = (base / "before" / (language + ".log")).read_text()
            require("CONTROL_HOVER_PARENT updated=false stale=true" in raw
                    and "CONTROL_HOVER_TITLE cleared=false stale=true" in raw
                    and "CONTROL_HOVER_RESULT failures=11" in raw
                    and OBSERVED.replace("child_exit=0", "child_exit=1") in raw
                    and raw.strip().endswith("[exit 1]"), language)
        for method in BACKENDS:
            for thread in THREADS:
                key = method + "-" + thread
                folder = base / "refs" / key / CASE
                ref = verify_pair(folder, method, thread, CASE, commit,
                                  steps=HOVER_FRAMES, check_pixels=sample)
                require(ref["kotlin_dylib_sha256"] == products["debug"]["deployed_sha256"]
                        and all(ref["binary_sha256"][k] == v for k, v in inputs["editors"].items()), key)
                for language in ("csharp", "kotlin"):
                    official = "official_kotlin" if language == "kotlin" else "official"
                    require("--expect-stale" in (folder / (official + ".log")).read_text()
                            and "--expect-stale" not in (folder / (language + ".log")).read_text(), key)
                    check_frames(folder / language, ref["runs"][language]["images"])
                verify_apps(apps, products, ref)
                for variant in products:
                    name = f"{variant}-{CASE}-{key}"
                    launcher = (apps / (name + "-launcher.log")).read_text().splitlines()[0].split()
                    flag = "--require-opengl" if method == "gl_compatibility" else "--require-rendering-device"
                    require(flag in launcher and "960x540" in launcher, name)
                    check_frames(apps / name, products[variant]["media"][CASE][key]["images"])
    print("Verified 6 language pairs, 12 packaged tooltip runs and 120 frames")


if __name__ == "__main__":
    verify(Path(sys.argv[1]))
