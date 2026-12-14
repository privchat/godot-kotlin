"""Replay global XR rendering and local queue ownership from raw artifacts."""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import sys
from zipfile import Path as ZipPath, ZipFile

from PIL import Image

from metal_stages import measure
from macos_video_reference import XR_RATE_MAP_FRAMES, xr_dual, xr_threads, xr_msaa
from verify_interactions import require
from verify_media_matrix import verify_pair, verify_apps
from verify_render_panels import sample
from verify_xr_threads import check_pair_images, check_stream


def check_draw(folder, output, mode, reference):
    require(xr_threads(output, mode), str(folder))
    check_pair_images(folder)
    check_stream(folder)
    require(reference and xr_dual(output, folder) == reference, str(folder))
    require(output.index("XR_DUAL_IMPORT") < output.index("XR_DUAL_RETIRED") <
            output.index("XR_DUAL_DRAW density=0") < output.index("XR_DUAL_DRAW density=1") <
            output.index("XR_VRS_LIVE remaining=0"), str(folder))
    for index, (width, edge) in enumerate(((320, 224), (256, 194))):
        # Independent fingerprint for the archived M3 Max, not a portable tile size.
        image = Image.open(BytesIO((folder / f"local-{index}.png").read_bytes()))
        row = bytes.fromhex("ff0000ff" * edge + "00ff00ff" * (width - edge))
        require(image.mode == "RGBA" and image.size == (width, 180) and image.tobytes() == row * 180,
                (str(folder), index))


def check_msaa(folder, output, expected, frames):
    require(expected and xr_msaa(output, folder) == expected, str(folder))
    for name, hashes in expected.items():
        image = Image.open(BytesIO((folder / (name + ".png")).read_bytes()))
        require(image.mode == "RGBA" and image.size == (320, 180)
                and sha256(image.tobytes()).hexdigest() == hashes["rgba"], name)
        if name.endswith("-off"):
            # Exact edge coverage on the archived M3 Max, independent of the VRS callback.
            colors = {color: n for n, color in image.getcolors(320 * 180)}
            for solid in ((0, 0, 0, 255), (255, 0, 0, 255), (0, 255, 0, 255)):
                require(colors.pop(solid, 0) > 0, name)
            edges = {
                "1": {},
                "2": {(188, 0, 0, 255): 395, (0, 188, 0, 255): 395},
                "4": {(188, 0, 0, 255): 394, (0, 188, 0, 255): 394,
                      (137, 0, 0, 255): 3, (0, 137, 0, 255): 1},
            }
            require(colors == edges[name.split("-")[1]], name)
    require(expected["msaa-1-off"] == frames["disabled"] and expected["msaa-1-half"] == frames["half-rate"],
            "failed to restore original attachments")


def check(directory):
    msaa = directory.name == "stable-4.8-xr-msaa"
    stages = msaa or directory.name == "stable-4.8-xr-stages"
    intervals = {}
    case = "xr-vrs-metal"
    inputs = json.loads((directory / "inputs.json").read_text())
    with ZipFile(directory / "windows.zip") as z:
        require(z.testzip() is None, "corrupt archive")
        base = ZipPath(z)
        apps = base / "apps"
        report = json.loads((apps / "result.json").read_text())
        products = report["products"]
        require(report["passed"] and report["pck_matches"] and report["distinct_uuids"]
                and report["engine_sha256"] == inputs["templates"] and set(products) == {"debug", "release"}, "builds")
        images = None
        for mode in ("safe", "separate"):
            key = "mobile-" + mode
            folder = base / "refs" / key / case
            ref = verify_pair(folder, "mobile", mode, case, "6b1d9928d", steps=XR_RATE_MAP_FRAMES, check_pixels=sample)
            require(ref["kotlin_dylib_sha256"] == inputs["debug"], key)
            expected = ref["runs"]["kotlin"]["dual_maps"]
            frames = ref["runs"]["csharp"]["images"]
            aa = ref["runs"]["csharp"]["msaa"] if msaa else None
            require(images is None or images == (frames, expected, aa), "cross-thread mismatch")
            images = (frames, expected, aa)
            for lang, digest in inputs["editors"].items():
                require(ref["binary_sha256"][lang] == digest, lang)
                raw = (folder / (lang + ".log")).read_text()
                check_draw(folder / lang, raw, mode, expected)
                if msaa:
                    require(aa == ref["runs"][lang]["msaa"], lang)
                    check_msaa(folder / lang, raw, aa, frames)
                if stages:
                    intervals[key + "-" + lang] = measure(raw)
            verify_apps(apps, products, ref)
            for variant, product in products.items():
                require(product["passed"] and product["fixture_matches"] and product["signature_exit"] == 0
                        and product["built_sha256"] == product["deployed_sha256"] == inputs[variant], variant)
                prefix = variant + "-" + case + "-" + key
                raw = (apps / (prefix + "-app.log")).read_text()
                engine = (apps / (prefix + "-engine.log")).read_text()
                markers = {"XR_VRS_FRAME ": 49, "XR_DUAL_": 6}
                if msaa:
                    markers.update({"XR_MSAA_FRAME ": 15, "XR_MSAA ": 3})
                    require(product["media"][case][key]["msaa"] == aa, prefix)
                    check_msaa(apps / prefix, raw, aa, frames)
                for marker, count in markers.items():
                    lines = [s for s in raw.splitlines() if s.startswith(marker)]
                    require(len(lines) == count and lines == [s for s in engine.splitlines() if s.startswith(marker)], prefix)
                check_draw(apps / prefix, raw, mode, expected)
                if stages:
                    intervals[key + "-" + variant] = measure(raw)
                for name in XR_RATE_MAP_FRAMES:
                    sample(case, name, (apps / prefix / (name + ".png")).read_bytes(), frames[name]["rgba"])
        if stages:
            require(len(intervals) == 8, "incomplete stage captures")
            count = sum(t > 0 for samples in intervals.values() for t in samples)
            print(json.dumps(intervals, indent=2))
            print(f"Verified {count}/64 overlaps, 16 serial controls, 160 pixel witnesses, {528 if msaa else 408} images and 4 headless controls.")
            return
        for draft in ("physical", "uv"):
            for lang in ("csharp", "kotlin"):
                raw = (base / draft / ("mobile-safe/" + case + "/" + lang + ".log")).read_text()
                require("XR_VRS_FAILURE local density pixels" in raw and raw.strip().endswith("[exit 1]"), draft)
    print("Verified 8 Metal windows, 392 global frames, 16 local maps, 4 headless controls and 4 rejected draws.")


if __name__ == "__main__":
    check(Path(sys.argv[1]))
