"""Replay stock headless controls and the Metal compositor export matrix offline."""
import hashlib
from io import BytesIO
import json
from pathlib import Path
import sys
from zipfile import Path as ZipPath, ZipFile

from PIL import Image

from macos_video_reference import BAD_OUTPUT, COMPOSITOR_FRAMES
from media_products import THREADS, scene_name
from verify_interactions import OBSERVED, require
from verify_media_matrix import clean, verify_apps, verify_pair

CASE = "compositor-callback"


def sample(case, step, data, digest):
    # Independent full-frame oracle for the 960x540 unlit box and opaque clear.
    expected = Image.new("RGB", (960, 540), "red")
    if step in ("clean", "disabled", "detached"):
        expected.paste((0, 0, 255), (0, 0, 960, 540))
        expected.paste((0, 255, 0), (410, 200, 550, 340))
    image = Image.open(BytesIO(data))
    require(image.size == expected.size and image.mode == expected.mode
            and image.tobytes() == expected.tobytes()
            and hashlib.sha256(image.tobytes()).hexdigest() == digest, (case, step))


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
                    and f"COMPOSITOR_RESULT passed={str(not code).lower()}" in raw
                    and f"PROBE_CLEANUP scene={scene} failures={code}" in raw
                    and json.loads(archive.read(name + ".json")) == dict(clean(scene), failures=code), group)
        for method in ("mobile", "forward_plus"):
            for thread in THREADS:
                key = method + "-" + thread
                folder = base / "refs" / key / CASE
                ref = verify_pair(folder, method, thread, CASE, commit,
                                  steps=COMPOSITOR_FRAMES, check_pixels=sample)
                require(ref["kotlin_dylib_sha256"] == products["debug"]["deployed_sha256"]
                        and all(ref["binary_sha256"][k] == v for k, v in inputs["editors"].items()), key)
                verify_apps(apps, products, ref)
                for variant in products:
                    name = f"{variant}-{CASE}-{key}"
                    launcher = (apps / (name + "-launcher.log")).read_text().splitlines()[0].split()
                    measured = products[variant]["media"][CASE][key]
                    require(measured["passed"] and set(measured["images"]) == set(COMPOSITOR_FRAMES), name)
                    for step, hashes in measured["images"].items():
                        sample(CASE, step, (apps / name / (step + ".png")).read_bytes(), hashes["rgba"])
                    require("--require-rendering-device" in launcher
                            and ("--separate" in launcher) == (thread == "separate"), name)
    print("Verified headless controls, 4 Metal pairs, 8 packaged compositor runs and 96 frames")


if __name__ == "__main__":
    verify(Path(sys.argv[1]))
