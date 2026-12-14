"""Verify native popup ownership on the same 4.8-stable base before and after the patch."""
import hashlib
from io import BytesIO
import json
from pathlib import Path
from zipfile import Path as ZipPath, ZipFile

from PIL import Image

from macos_video_reference import HOVER_FRAMES, WORD_FRAMES
from media_products import BACKENDS, THREADS
from verify_interactions import OBSERVED, require
from verify_media_matrix import verify_apps, verify_pair


def sample(case, step, data, digest):
    image = Image.open(BytesIO(data))
    require(image.width > 40 and image.height > 10 and image.mode in ("RGB", "RGBA")
            and image.convert("RGB").getcolors(16) is None
            and hashlib.sha256(image.tobytes()).hexdigest() == digest, (case, step))


def check_frames(folder, images, case, steps):
    require(set(images) == set(steps), str(folder))
    for step, hashes in images.items():
        sample(case, step, (folder / (step + ".png")).read_bytes(), hashes["rgba"])


def verify(directory, *, word=False):
    case = "word-hover" if word else "control-hover"
    steps = WORD_FRAMES if word else HOVER_FRAMES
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
        if word:
            for archive_dir, failures, status in (("before", 2, 1), ("headless", 0, 0)):
                scroll = (base / archive_dir / "horizontal.log").read_text()
                require("--headless" in scroll and "horizontal.gd" in scroll
                        and scroll.count("HORIZONTAL_HINT ") == 6
                        and scroll.count("ok=false") == failures
                        and f"HORIZONTAL_RESULT failures={failures}" in scroll
                        and scroll.strip().endswith(f"[exit {status}]"), archive_dir)
        for language in ("csharp", "kotlin"):
            fixed = (base / "headless" / (language + ".log")).read_text()
            raw = (base / "before" / (language + ".log")).read_text()
            require("--headless" in fixed and "--expect-stale" not in fixed
                    and fixed.strip().endswith("[exit 0]") and raw.strip().endswith("[exit 1]"), language)
            if word:
                first = (base / "first" / "mobile-separate" / case / (language + ".log")).read_text()
                require("--headless" in raw and "--expect-stale" not in raw
                        and "WORD_HOVER_EDIT updated=false stale=true" in raw
                        and "WORD_HOVER_RESULT failures=8" in raw
                        and "WORD_HOVER_FAILURE rebound expected Skill Frostbolt hint got Spell Frostbolt hint" in first
                        and "WORD_HOVER_RESULT failures=1" in first
                        and OBSERVED.replace("child_exit=0", "child_exit=1") in first
                        and first.strip().endswith("[exit 1]")
                        and "WORD_HOVER_EDIT updated=true stale=false" in fixed
                        and "WORD_HOVER_RESULT failures=0" in fixed, language)
            else:
                require("CONTROL_HOVER_PARENT updated=true stale=false" in fixed
                        and "CONTROL_HOVER_TITLE cleared=true stale=false" in fixed
                        and "CONTROL_HOVER_RESULT failures=0" in fixed
                        and "CONTROL_HOVER_PARENT updated=false stale=true" in raw
                        and "CONTROL_HOVER_TITLE cleared=false stale=true" in raw
                        and "CONTROL_HOVER_RESULT failures=11" in raw
                        and OBSERVED.replace("child_exit=0", "child_exit=1") in raw, language)
        for method in BACKENDS:
            for thread in THREADS:
                key = method + "-" + thread
                folder = base / "refs" / key / case
                ref = verify_pair(folder, method, thread, case, commit,
                                  steps=steps, check_pixels=sample)
                require(ref["kotlin_dylib_sha256"] == products["debug"]["deployed_sha256"]
                        and all(ref["binary_sha256"][k] == v for k, v in inputs["editors"].items()), key)
                for language in ("csharp", "kotlin"):
                    official = "official_kotlin" if language == "kotlin" else "official"
                    require("--expect-stale" in (folder / (official + ".log")).read_text()
                            and "--expect-stale" not in (folder / (language + ".log")).read_text(), key)
                    check_frames(folder / language, ref["runs"][language]["images"], case, steps)
                verify_apps(apps, products, ref)
                for variant in products:
                    name = f"{variant}-{case}-{key}"
                    launcher = (apps / (name + "-launcher.log")).read_text().splitlines()[0].split()
                    flag = "--require-opengl" if method == "gl_compatibility" else "--require-rendering-device"
                    require(flag in launcher and "960x540" in launcher, name)
                    check_frames(apps / name, products[variant]["media"][case][key]["images"], case, steps)
    print("Verified 6 language pairs, 12 packaged tooltip runs and 120 frames")


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--word-hover", action="store_true")
    args = parser.parse_args()
    verify(args.directory, word=args.word_hover)
