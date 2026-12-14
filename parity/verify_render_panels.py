"""Offline audit of packaged GPU panels and the two original lifetime failures."""
import hashlib
from io import BytesIO
import json
from pathlib import Path
import sys
from zipfile import Path as ZipPath, ZipFile

from PIL import Image

from macos_video_reference import ANIMATION_BLANK_PIXELS, XR_ORIGINAL_FRAMES
from media_products import BACKENDS, RENDER_FRAMES, THREADS, scene_name, supported
from verify_interactions import OBSERVED, require
from verify_media_matrix import clean, verify_apps, verify_pair


def sample(case, step, data, digest):
    image = Image.open(BytesIO(data))
    name = (case, step)
    require(image.mode == "RGBA" and hashlib.sha256(image.tobytes()).hexdigest() == digest, name)
    pixel = image.getpixel
    if case == "animation-blank":
        ideal = Image.new("RGBA", (24, 16))
        ideal.paste(tuple(bytes.fromhex(ANIMATION_BLANK_PIXELS[step])), (4, 4, 20, 12))
        require(image.size == ideal.size and image.tobytes() == ideal.tobytes(), name)
    elif case == "surface-material":
        require(image.size == (480, 240) and pixel((0, 0)) == (0, 0, 0, 255), name)
        top = [pixel((x, 77))[:3] for x in (96, 240, 384)]
        bottom = [pixel((x, 163))[:3] for x in (96, 240, 384)]
        slots = {"initial": "DDD", "assigned": "GRB", "after-boundary": "GRB",
                 "fallback": "RRB", "previous-import": "DDB", "cleared": "DDD"}
        for key, color in zip(slots[step], top, strict=True):
            if key == "D":
                require(len(set(color)) == 1 and 0 < color[0] < 255, name)
            else:
                require(color == {"R": (255, 0, 0), "G": (0, 255, 0), "B": (0, 0, 255)}[key], name)
        require(bottom == (top if step == "initial" else [(255, 255, 0)] * 3), name)
    elif case == "render-texture":
        require(image.size == (150, 64), name)
        for y in range(30, 35):
            for dx in range(-2, 3):
                for x, key in zip((25, 75, 125), {"assigned": "RRM", "replaced": "BBM", "cleared": "WGM"}[step], strict=True):
                    r, g, b = pixel((x + dx, y))[:3]
                    require({"R": r > max(g, b) + 51, "B": b > max(r, g) + 51, "G": g > max(r, b) + 51,
                             "M": min(r, b) > g + 51, "W": min(r, g, b) > 216}[key], name)
    elif case == "xr-vrs-metal":
        alpha = 0 if step.startswith(("stream-", "aux-")) else 255
        require(image.size == (320, 180) and pixel((0, 0)) == (0, 0, 0, alpha), name)
        row = {pixel((x, 90))[:3] for x in range(320)}
        stripe = (0, 0, 255) if step.startswith(("peer-", "aux-")) else (255, 0, 0)
        require({stripe, (0, 255, 0)} <= row, name)
    else:
        raise ValueError(case)


def verify(directory):
    archived_frames = {**RENDER_FRAMES, "xr-vrs-metal": XR_ORIGINAL_FRAMES}
    lock = json.loads((Path(__file__).resolve().parents[1] / "tools.lock.json").read_text())
    inputs = json.loads((directory.parent / "stable-4.8-shortcut-context/inputs.json").read_text())
    with ZipFile(directory / "pairs.zip") as pairs, ZipFile(directory / "apps.zip") as apps, \
            ZipFile(directory / "router.zip") as router:
        report = json.loads(apps.read("result.json"))
        products = report["products"]
        require(report["engine_sha256"] == inputs["templates"], "template binaries")
        require(products["debug"]["pck_sha256"] == products["release"]["pck_sha256"]
                and products["debug"]["library_uuid"] != products["release"]["library_uuid"], "app variants")
        require(report["passed"] and report["pck_matches"] and report["distinct_uuids"]
                and set(products) == {"debug", "release"}, "both exports")
        for variant, product in products.items():
            require(product["library_uuid"] == inputs["products"][variant]["library_uuid"]
                    and product["deployed_sha256"] == inputs["products"][variant]["deployed_sha256"], variant)
            mouse = apps.read(variant + "-app.log").decode()
            require("MOUSE_RESULT failures=0" in mouse and "MOUSE_CLICK " in mouse and "MOUSE_DRAG " in mouse, variant)
            require(product["passed"] and product["artifact_matches"] and product["fixture_matches"]
                    and product["signature_exit"] == product["export_exit"] == 0 and product["skipped_kt_sources"] > 0
                    and product["built_sha256"] == product["deployed_sha256"]
                    and OBSERVED in apps.read(variant + "-launcher.log").decode()
                    and json.loads(apps.read(variant + "-probe-result.json")) == clean("mouse_probe"), variant)
        for case in ("render-texture", "surface-material"):
            raw = router.read("routed/" + case + "-staged.log").decode()
            require("instances_alive=1" in raw and "script_refs_held=1" in raw and raw.strip().endswith("[exit 1]"), case)
        count = frames = 0
        for case, steps in archived_frames.items():
            scene = scene_name(case)
            for name, code in (("staged", 0), ("reject", 1)):
                base = f"headless/{case}-{name}"
                raw = router.read(base + ".log").decode()
                require("res://scene/simulator_acceptance.tscn" in raw and "--fixed-fps 60" in raw
                        and ("--require-rendering-device" in raw) == bool(code)
                        and f"PROBE_CLEANUP scene={scene} failures={code}" in raw
                        and raw.strip().endswith(f"[exit {code}]") and "leaked" not in raw
                        and json.loads(router.read(base + ".json")) == dict(clean(scene), failures=code), base)
            for method in BACKENDS:
                for thread in THREADS:
                    if not supported(case, method, thread):
                        continue
                    folder = ZipPath(pairs) / (method + "-" + thread) / case
                    ref = verify_pair(folder, method, thread, case, lock["engine_commit"][:9],
                                      steps=steps, check_pixels=sample)
                    require(ref["kotlin_dylib_sha256"] == products["debug"]["deployed_sha256"], case)
                    require(all(ref["binary_sha256"][lang] == sha for lang, sha in inputs["editors"].items()), case)
                    verify_apps(ZipPath(apps), products, ref, legacy_xr=case == "xr-vrs-metal")
                    frames += 4 * len(steps)
                    count += 1
        require((count, frames) == (17, 480), (count, frames))
        print("Verified 8 router runs, 34 official controls, 34 paired windows, 36 app windows, 480 GPU frames")


if __name__ == "__main__":
    verify(Path(sys.argv[1]))
