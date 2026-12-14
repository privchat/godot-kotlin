"""Offline replay of the stable macOS media matrix, including decoded GPU bytes."""
import hashlib
from io import BytesIO
import json
from pathlib import Path
import re
import sys
from zipfile import Path as ZipPath, ZipFile

from PIL import Image

from csharp_reference import unexpected_trace_difference
from macos_video_reference import XR_ORIGINAL_FRAMES, XR_PUBLICATION_FRAMES, SCENE, SHADER_DEFAULT_PIXELS, outcome, xr_dual, xr_msaa
from media_products import BACKENDS, FRAMES, THREADS, scene_name
from verify_interactions import OBSERVED, require

RED_GREEN = ("ff0000ff", "00ff00ff")
EMPTY = ("00000000",) * 2
HALVES = {
    "video": {"frame0": RED_GREEN, "frame1": ("0000ffff", "ffffffff"), "cleared": EMPTY},
    "volume-texture": {"uploaded": RED_GREEN, "declined": RED_GREEN,
                       "recovered": RED_GREEN[::-1], "cleared": EMPTY},
    "shader-default-texture": SHADER_DEFAULT_PIXELS,
}
CLEAN = dict.fromkeys(("instances_alive", "script_refs_held", "pending_release", "owned_live",
                       "conn_live", "conn_handout_live", "cb_held_live"), 0)


def pixels(case, step, data, digest):
    image = Image.open(BytesIO(data))
    require(hashlib.sha256(image.tobytes()).hexdigest() == digest, (case, step, "decoded"))
    if case == "stylebox":
        count = dict(original=16, replaced=8, restored=16, released=0)[step]
        colors = dict((color, n) for n, color in image.convert("RGB").getcolors(256 * 192))
        require(image.size == (256, 192) and colors.get((255, 0, 255), 0) == count
                and colors.get((0, 255, 255), 0) == count, (case, step))
        return
    size = (8, 8) if case == "video" else (64, 16 if case == "path-sprite-texture" else 32)
    require(image.mode == "RGBA" and image.size == size, (case, step))
    ideal = Image.new("RGBA", size)
    if case in HALVES:
        for i, color in enumerate(HALVES[case][step]):
            x = i * size[0] // 2
            ideal.paste(tuple(bytes.fromhex(color)), (x, 0, x + size[0] // 2, size[1]))
    elif case == "visual-shader":
        ideal.paste((dict(generated=96, edited=64, removed=255)[step],) * 4, (16, 8, 48, 24))
    else:
        sprite = case == "path-sprite-texture"
        colors = EMPTY if sprite else RED_GREEN
        if step in ("assigned", "declined"):
            colors = ("ffffffff",) * 2
        if step == "replaced":
            colors = ("804020ff", colors[1])
        for i, color in enumerate(colors):
            x = i * 32
            rgb = tuple(bytes.fromhex(color))
            if sprite:
                for j in range(32):
                    shade = tuple(round(c * (31 - j) / 31) for c in rgb[:3])
                    ideal.paste((*shade, rgb[3]), (x + j, 0, x + j + 1, 16))
            else:
                ideal.paste(rgb, (x + 4, 4, x + 28, 28))
        require(image.getchannel("A").tobytes() == ideal.getchannel("A").tobytes() and
                max(abs(a - b) for a, b in zip(image.tobytes(), ideal.tobytes())) < 255 * 0.035, (case, step))
        return
    require(image.tobytes() == ideal.tobytes(), (case, step))


def verify_pair(folder, method, thread, case, commit, *, steps=None, check_pixels=pixels):
    ref = json.loads((folder / "result.json").read_text())
    require(ref["passed"] and (ref["renderer"], ref["render_thread"], ref["case"]) ==
            (method, thread, case), str(folder))
    runs = ref["runs"]
    for name in ("official", "official-kotlin"):
        require((folder / (name + "-signature.log")).read_text().strip().endswith("[exit 0]"), name)
    for name in ("official", "official_kotlin", "csharp", "kotlin"):
        raw = (folder / (name + ".log")).read_text()
        version = ref["versions"][name]
        require(version.endswith("." + commit) and version in raw and raw.strip().endswith("[exit 0]"), str(folder))
        gpu = not name.startswith("official")
        if gpu:
            require(OBSERVED in raw and "--rendering-driver " + ("opengl3" if method == "gl_compatibility" else "metal") in raw
                    and "--render-thread " + thread in raw and
                    "--rendering-method " + method in raw and BACKENDS[method] in raw, str(folder))
        else:
            require("--headless" in raw and ".official." in version, str(folder))
        result = replay(raw, folder / name, method, case, name.endswith("kotlin"), gpu, legacy_xr=steps == XR_ORIGINAL_FRAMES,
                        publication_only=steps == XR_PUBLICATION_FRAMES)
        if gpu and case == "xr-vrs-metal" and "dual_maps" in runs[name]:
            result["dual_maps"] = xr_dual(raw, folder / name)
            require(result["dual_maps"], (name, "dual queue"))
            if "msaa" in runs[name]:
                result["msaa"] = xr_msaa(raw, folder / name)
                require(result["msaa"], (name, "MSAA"))
        require(result == runs[name] and result["passed"], (str(folder), name))
    for lang, official in (("kotlin", "official_kotlin"), ("csharp", "official")):
        require(runs[lang]["behavior"] == runs[official]["behavior"], (lang, case))
    require(unexpected_trace_difference(SCENE if case == "video" else case,
                                        runs["csharp"]["behavior"], runs["kotlin"]["behavior"]) is None, case)
    device = "opengl_device" if method == "gl_compatibility" else "metal_device"
    require(runs["kotlin"][device] == runs["csharp"][device] and
            runs["kotlin"]["images"] == runs["csharp"]["images"], str(folder))
    for step in steps if steps is not None else FRAMES[case]:
        check_pixels(case, step, (folder / "csharp" / (step + ".png")).read_bytes(), runs["csharp"]["images"][step]["rgba"])
    return ref


def replay(raw, folder, method, case, kotlin, gpu=True, *, legacy_xr=False, publication_only=False):
    gl = method == "gl_compatibility"
    if case == "volume-texture" and gpu:
        require(re.findall(r"VOLUME_UPLOAD_SYNC round=(\d+) pending_before=\d+ released_after=true", raw)
                == ["0", "2"], str(folder))
    return outcome(0, raw, gpu=gpu, kotlin=kotlin, case=case, shot_dir=folder, legacy_xr=legacy_xr,
                   publication_only=publication_only,
                   device_key="opengl_device" if gl else "metal_device",
                   device_prefix="OpenGL API " if gl else "Metal ")


def clean(scene):
    return dict(arm64=True, callables_balanced=True, cleanup=CLEAN, failures=0, platform="macOS", scene=scene)


def verify_apps(apps, products, ref, *, legacy_xr=False, publication_only=False):
    method, thread, case = (ref[k] for k in ("renderer", "render_thread", "case"))
    key = method + "-" + thread
    scene = scene_name(case)
    device = "opengl_device" if method == "gl_compatibility" else "metal_device"
    for variant, product in products.items():
        name = f"{variant}-{case}-{key}"
        launcher = (apps / (name + "-launcher.log")).read_text()
        require(OBSERVED in launcher and "PASSIVE_LAUNCHSERVICES registered=true window=true" in launcher
                and "--render-thread " + thread in launcher and "--rendering-method " + method in launcher
                and launcher.strip().endswith("[exit 0]"), name)
        output = (apps / (name + "-app.log")).read_text()
        if "PROBE_CLEANUP scene=" not in output:
            output = (apps / (name + "-engine.log")).read_text()
        require(f"PROBE_REQUEST channel=argv scene={scene}" in output
                and f"PROBE_CLEANUP scene={scene} failures=0" in output
                and json.loads((apps / (name + "-probe-result.json")).read_text()) == clean(scene), name)
        raw = output + "\n" + (apps / (name + "-app-stderr.log")).read_text() + "\n" + launcher
        measured = replay(raw, apps / name, method, case, True, legacy_xr=legacy_xr, publication_only=publication_only)
        recorded = product["media"][case][key]
        require(measured["passed"] and all(recorded[k] == v for k, v in measured.items())
                and measured["behavior"] == ref["runs"]["kotlin"]["behavior"]
                and all(measured[k] == ref["runs"]["csharp"][k] for k in ("frame", "images", device)), name)


def verify(directory):
    root = Path(__file__).resolve().parents[1]
    commit = json.loads((root / "tools.lock.json").read_text())["engine_commit"][:9]
    with ZipFile(directory / "pairs.zip") as pairs, ZipFile(directory / "apps.zip") as apps, \
            ZipFile(directory / "headless.zip") as headless:
        report = json.loads(apps.read("result.json"))
        require(report["passed"] and report["pck_matches"] and report["distinct_uuids"], "exports")
        products = report["products"]
        require(set(products) == {"debug", "release"}, "both variants")
        require(products["debug"]["pck_sha256"] == products["release"]["pck_sha256"]
                and products["debug"]["library_uuid"] != products["release"]["library_uuid"], "app identities")
        pcks, uuids = set(), set()
        for variant, product in products.items():
            require(product["passed"] and product["artifact_matches"] and product["skipped_kt_sources"] > 0
                    and product["signature_exit"] == product["export_exit"] == 0
                    and product["built_sha256"] == product["deployed_sha256"]
                    and OBSERVED in apps.read(variant + "-launcher.log").decode(), variant)
            mouse = apps.read(variant + "-app.log").decode()
            require("MOUSE_RESULT failures=0" in mouse and "MOUSE_CLICK " in mouse and "MOUSE_DRAG " in mouse
                    and json.loads(apps.read(variant + "-probe-result.json")) == clean("mouse_probe"), variant)
            tag = "macos" if variant == "debug" else "macos-release"
            export = json.loads(headless.read(f"headless/{tag}-export.json"))
            for scene in export["scenes"]:
                raw = headless.read(f"headless/{tag}-product-{scene}.log").decode()
                # Native shutdown diagnostics can interleave the last GDScript write.
                script = re.sub(r"\[godot-kotlin\][^\n]*\n", "", raw)
                require(f"PROBE_CLEANUP scene={scene} failures=0" in script
                        and raw.rstrip().endswith("DEVELOPMENT_EXIT_CODE=0"), (tag, scene))
            require(len(export["scenes"]) == len(set(export["scenes"])) == 65 and export["results"] == [clean(s) for s in export["scenes"]]
                    and export["deployed_dylib_sha256"] == product["deployed_sha256"], tag)
            require(export["product_dylib_uuid"] == product["library_uuid"]
                    and export["packed_script_sources"] == [], tag)
            pcks.add(export["pck_sha256"])
            uuids.add(export["product_dylib_uuid"])
        require(len(pcks) == 1 and len(uuids) == 2, "official PCK and library identities")
        for case in FRAMES:
            for group, code in (("staged", 0), ("reject-rd", 1), ("reject-gl", 1)):
                log = headless.read(f"{group}/{case}.log").decode()
                flag = {"reject-gl": "--require-opengl", "reject-rd": "--require-rendering-device"}.get(group, "--headless")
                require(flag in log.splitlines()[0] and log.strip().endswith(f"[exit {code}]") and "SCRIPT ERROR:" not in log and
                        f"PROBE_CLEANUP scene={scene_name(case)} failures={code}" in log, (group, case))
            for method in BACKENDS:
                for thread in THREADS:
                    ref = verify_pair(ZipPath(pairs) / (method + "-" + thread) / case, method, thread, case, commit)
                    require(ref["kotlin_dylib_sha256"] == products["debug"]["deployed_sha256"], case)
                    verify_apps(ZipPath(apps), products, ref)
            print(case, "passed", len(FRAMES[case]) * 24, "images")
    print("Official exports 65 + 65, staged 7, refused 14, paired controls 84, windows 170, images 720")


if __name__ == "__main__":
    verify(Path(sys.argv[1]))
