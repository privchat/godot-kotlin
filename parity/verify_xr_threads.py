"""Audit the two Metal XR modes and official product regression for the same bindings."""
import hashlib
import json
from io import BytesIO
from PIL import Image, ImageChops
from pathlib import Path
import re
import sys
from zipfile import Path as ZipPath, ZipFile

from macos_video_reference import XR_ORIGINAL_FRAMES, XR_PUBLICATION_FRAMES, XR_RATE_MAP_FRAMES, XR_PAIR_FRAMES, XR_SINGLE_FRAMES, XR_PEERS, xr_threads
from media_products import scene_name
from verify_interactions import OBSERVED, require
from verify_media_matrix import clean, verify_apps, verify_pair
from verify_render_panels import sample
from check_worker_debug import verify_ir


def check_pair_images(folder):
    # Compare the full second render target to an independent single-view
    # baseline with the shader's red and blue channels exchanged.
    for index, step in enumerate(XR_PEERS):
        reference = "half-rate" if index in (1, 5, 7) else "disabled"
        source = Image.open(BytesIO((folder / (reference + ".png")).read_bytes()))
        peer = Image.open(BytesIO((folder / (step + ".png")).read_bytes()))
        red, green, blue, alpha = source.split()
        require(peer.size == source.size and peer.mode == "RGBA"
                and peer.tobytes() == Image.merge("RGBA", (blue, green, red, alpha)).tobytes(),
                (str(folder), step))


def check_stream(folder):
    # Both non-transparent viewports expose RGB as opaque. Raw device reads
    # must preserve zero alpha on the cleared background and 255 on stripes.
    for i in range(12):
        ref = "half-rate" if i % 2 else "disabled"
        source = Image.open(BytesIO((folder / (ref + ".png")).read_bytes()))
        r, g, b, _ = source.split()
        alpha = ImageChops.lighter(r, g)
        for lane, channels in (("stream", (r, g, b, alpha)), ("aux", (b, g, r, alpha))):
            name = f"{lane}-{i}.png"
            actual = Image.open(BytesIO((folder / name).read_bytes()))
            require(actual.mode == "RGBA" and actual.size == source.size
                    and actual.tobytes() == Image.merge("RGBA", channels).tobytes(), (str(folder), name))


def check_archive(directory):
    root = Path(__file__).resolve().parents[1]
    lock = json.loads((root / "tools.lock.json").read_text())
    case = "xr-vrs-metal"
    streamed = directory.name == "stable-4.8-xr-queue"
    pair = streamed or directory.name == "stable-4.8-xr-viewports"
    cancel = pair or directory.name == "stable-4.8-xr-cancel"
    readers = cancel or directory.name == "stable-4.8-xr-readers"
    legacy = directory.name == "stable-4.8-xr-thread"
    publication = directory.name in ("stable-4.8-xr-publication", "stable-4.8-worker-debug")
    steps = XR_PAIR_FRAMES if pair else XR_SINGLE_FRAMES
    if streamed:
        steps = XR_RATE_MAP_FRAMES
    steps = XR_ORIGINAL_FRAMES if legacy else (XR_PUBLICATION_FRAMES if publication else steps)
    # Retirement and dual-view runs change only the injected driver. Verify the retained official
    # product archive against the actual deployed libraries and script hashes.
    official_dir = directory.parent / "stable-4.8-worker-debug" if directory.name == "stable-4.8-xr-retirement" else directory
    if pair:
        official_dir = directory.parent / "stable-4.8-xr-cancel"
    inputs = json.loads((directory.parent / "stable-4.8-shortcut-context/inputs.json").read_text())
    thread_checks = dict(require_readers=readers, require_cancel=cancel, require_pair=pair, require_queue=streamed)
    with ZipFile(directory / "windows.zip") as windows, ZipFile(official_dir / "products.zip") as official:
        base = ZipPath(windows)
        apps = base / "apps"
        report = json.loads((apps / "result.json").read_text())
        require(report["passed"] and report["pck_matches"] and report["distinct_uuids"]
                and report["engine_sha256"] == inputs["templates"], "template identity")
        products = report["products"]
        require(set(products) == {"debug", "release"}, "builds")
        if streamed:
            source = windows.read("fixture/probe.gd").decode()
            window = source[source.index("func stream_step("):source.index("func rotate_maps(")]
            require("RenderingServer.force_sync(" not in window and ".get_image(" not in window
                    and "rd.texture_get_data_async(" in window and "frame_pre_draw" in window
                    and "retire_map(rd)" in window, "synchronous stream")
        if pair:
            require(report["flush_stdout_on_print"] is True, "staged log setting")
            if not streamed:
                for mode in ("safe", "separate"):
                    name = f"apps-buffered/release-xr-vrs-metal-mobile-{mode}"
                    broken = windows.read(name + "-app.log").decode()
                    intact = windows.read(name + "-engine.log").decode()
                    require("XR_VRS_FRAME[godot-kotlin]" in broken
                            and "XR_VRS_FRAME step=peer-7 " not in broken
                            and "XR_VRS_FRAME step=peer-7 " in intact
                            and broken.count("XR_VRS_FRAME step=") == 24
                            and intact.count("XR_VRS_FRAME step=") == 25, mode)
            for variant in products:
                for suffix in ("", "-xr-vrs-metal-mobile-safe", "-xr-vrs-metal-mobile-separate"):
                    launcher = (apps / (variant + suffix + "-launcher.log")).read_text()
                    require("PASSIVE_WAIT quiet_seconds=5 limit=180" in launcher and OBSERVED in launcher, suffix)
        signature = None
        for thread in ("safe", "separate"):
            name = "mobile-" + thread
            folder = base / "refs" / name / case
            ref = verify_pair(folder, "mobile", thread, case, lock["engine_commit"][:9],
                              steps=steps, check_pixels=sample)
            require(ref["kotlin_dylib_sha256"] == products["debug"]["deployed_sha256"], thread)
            for lang, digest in inputs["editors"].items():
                if pair:
                    check_pair_images(folder / lang)
                if streamed:
                    check_stream(folder / lang)
                raw = (folder / (lang + ".log")).read_text()
                require(ref["binary_sha256"][lang] == digest and xr_threads(raw, thread, **thread_checks), lang)
            verify_apps(apps, products, ref, legacy_xr=legacy, publication_only=publication)
            for variant in products:
                prefix = f"{variant}-{case}-{name}"
                if pair:
                    check_pair_images(apps / prefix)
                if streamed:
                    check_stream(apps / prefix)
                output = (apps / (prefix + "-app.log")).read_text()
                if pair:
                    engine = (apps / (prefix + "-engine.log")).read_text()
                    expected = [row for row in engine.splitlines() if row.startswith("XR_VRS_FRAME ")]
                    require(len(expected) == len(steps)
                            and expected == [row for row in output.splitlines() if row.startswith("XR_VRS_FRAME ")],
                            prefix + " stdout mismatch")
                if "PROBE_CLEANUP scene=" not in output:
                    output = (apps / (prefix + "-engine.log")).read_text()
                require(xr_threads(output, thread, **thread_checks), prefix)
                if not legacy and not publication:
                    for step in steps:
                        data = windows.read(f"apps/{prefix}/{step}.png")
                        sample(case, step, data, ref["runs"]["csharp"]["images"][step]["rgba"])
            images = ref["runs"]["csharp"]["images"]
            if signature is not None:
                require(images == signature, "cross-thread images")
            signature = images
        if not legacy:
            # Re-reading the current offer gives the same settled images but
            # hands the device a RID from an incompatible publication.
            mutant = json.loads(windows.read("negative/result.json"))
            log = windows.read("negative/csharp.log").decode()
            require(not mutant["passed"] and mutant["render_thread"] == "separate"
                    and mutant["binary_sha256"] == ref["binary_sha256"]
                    and mutant["kotlin_dylib_sha256"] == ref["kotlin_dylib_sha256"]
                    and mutant["runs"]["csharp"]["exit"] == 1
                    and "XR_VRS_FAILURE torn rate map publication" in log
                    and "XR_VRS_PUBLICATION paired=0 declined_calls=1 queried=true fallback=true" in log
                    and log.strip().endswith("[exit 1]"), "missing regression control")
            if readers:
                require("XR_VRS_FAILURE shared reader slot" in log
                        and "XR_VRS_READERS isolated=false handoffs=0" in log
                        and mutant["runs"]["kotlin"]["passed"] and OBSERVED in windows.read("negative/kotlin.log").decode(),
                        "shared-slot control")
            for step, hashes in signature.items():
                data = windows.read(f"negative/csharp/{step}.png")
                require(hashlib.sha256(data).hexdigest() == hashes["png"], step)
            if cancel:
                require(log.count("XR_VRS_FAILURE foreign reader cancelled") == 2, "reader affinity")
                abandoned = json.loads(windows.read("abandoned/result.json"))
                raw = windows.read("abandoned/csharp.log").decode()
                require(not abandoned["passed"] and abandoned["render_thread"] == "separate"
                        and abandoned["binary_sha256"] == ref["binary_sha256"]
                        and abandoned["kotlin_dylib_sha256"] == ref["kotlin_dylib_sha256"]
                        and abandoned["runs"]["kotlin"]["passed"]
                        and abandoned["runs"]["csharp"]["exit"] == 1
                        and OBSERVED.replace("child_exit=0", "child_exit=1") in raw
                        and "XR_VRS_READERS isolated=true handoffs=1" in raw
                        and "XR_VRS_FAILURE worker exited with query" in raw
                        and "XR_VRS_WORKER_CANCEL completed=false" in raw
                        and "XR_VRS_CANCEL phase=published before=2 after=1 passed=false" in raw
                        and "XR_VRS_FAILURE reader retained after detach" in raw
                        and raw.strip().endswith("[exit 1]"), "unwithdrawn worker query")
                for step, hashes in signature.items():
                    data = windows.read(f"abandoned/csharp/{step}.png")
                    require(hashlib.sha256(data).hexdigest() == hashes["png"], step)
            if streamed:
                retained = json.loads(windows.read("retained/result.json"))
                require(not retained["passed"] and retained["render_thread"] == "separate"
                        and retained["binary_sha256"] == ref["binary_sha256"]
                        and b"if (created == 11) retained = held_map;" in windows.read("retained.patch")
                        and retained["kotlin_dylib_sha256"] == ref["kotlin_dylib_sha256"], "retained inputs")
                for lang in ("csharp", "kotlin"):
                    raw = windows.read(f"retained/{lang}.log").decode()
                    require(retained["runs"][lang]["exit"] == 1 and raw.strip().endswith("[exit 1]")
                            and OBSERVED.replace("child_exit=0", "child_exit=1") in raw
                            and "XR_VRS_LIVE remaining=1" in raw
                            and "XR_VRS_ASYNC images=24 passed=true" in raw
                            and raw.count("XR_VRS_FAILURE ") == 1
                            and "XR_VRS_FAILURE native maps retained" in raw, lang)
                    for step, hashes in signature.items():
                        data = windows.read(f"retained/{lang}/{step}.png")
                        require(hashlib.sha256(data).hexdigest() == hashes["png"], step)
            if pair:
                shifted = json.loads(windows.read("shifted/result.json"))
                require(not shifted["passed"] and shifted["render_thread"] == "separate"
                        and shifted["binary_sha256"] == ref["binary_sha256"]
                        and shifted["kotlin_dylib_sha256"] == ref["kotlin_dylib_sha256"], "shifted inputs")
                for lang in ("csharp", "kotlin"):
                    raw = windows.read(f"shifted/{lang}.log").decode()
                    require(not shifted["runs"][lang]["passed"] and shifted["runs"][lang]["exit"] == 0
                            and "XR_VRS_PAIR index=3 peer=true calls=4" in raw
                            and "XR_VRS_PAIR index=5 peer=false calls=2" in raw
                            and OBSERVED in raw and "XR_VRS_RESULT failures=0" in raw, lang)
                    changed = {step for step, hashes in signature.items()
                               if hashlib.sha256(windows.read(f"shifted/{lang}/{step}.png")).hexdigest() != hashes["png"]}
                    require(changed == {"peer-3", "peer-5"}, changed)
            if not publication:
                late = json.loads(windows.read("late/result.json"))
                require(not late["passed"] and late["render_thread"] == "separate"
                        and late["binary_sha256"] == ref["binary_sha256"]
                        and late["kotlin_dylib_sha256"] == ref["kotlin_dylib_sha256"], "late release inputs")
                for lang in ("csharp", "kotlin"):
                    log = windows.read(f"late/{lang}.log").decode()
                    require(late["runs"][lang]["exit"] == 1 and log.strip().endswith("[exit 1]")
                            and log.count("XR_VRS_FAILURE stale RID revived") == 1
                            and "XR_VRS_RESULT failures=1" in log, lang)
                    for step, hashes in signature.items():
                        data = windows.read(f"late/{lang}/{step}.png")
                        require(hashlib.sha256(data).hexdigest() == hashes["png"], step)
            for variant in ("build", "build-release"):
                require(official.read(variant + ".log").rstrip().endswith(b"DEVELOPMENT_EXIT_CODE=0"), variant)
            routes = (case, "render-texture", "surface-material", "animation-blank",
                      "compositor-callback", "tooltip") if cancel else (case,)
            for route in routes:
                scene = scene_name(route)
                for status, rc in (("staged", 0), ("reject", 1)):
                    path = f"router/{route}-{status}"
                    raw = windows.read(path + ".log").decode()
                    require(raw.strip().endswith(f"[exit {rc}]")
                            and json.loads(windows.read(path + ".json")) ==
                            dict(clean(scene), failures=rc), path)
                    if cancel:
                        require("--headless" in raw and ("--require-rendering-device" in raw) == bool(rc)
                                and f"PROBE_REQUEST channel=argv scene={scene}" in raw
                                and f"PROBE_CLEANUP scene={scene} failures={rc}" in raw, path)
        if readers:
            for case, arg in (("implicit", "it"), ("named", "input"), ("trailing", "input")):
                verify_ir(official.read(f"worker-debug/{case}.ir").decode(), arg)
                require(official.read(f"worker-debug/{case}.log").strip().endswith(b"EXIT=0"), case)
            refusal = official.read("worker-debug/captured.log")
            require(b"Worker.execute must take an unbound" in refusal and b": outer" in refusal
                    and b"godotFrameToken" not in refusal and refusal.strip().endswith(b"EXIT=1"), "captured")
        native = json.loads(official.read("native-only.json"))
        require(set(native["linked"]) == set(products) and len(native) == 11, "native-only")
        for key in native.keys() - {"linked"}:
            expected = 0 if key == "clean" else 1
            raw = official.read(f"native-only-{key}.log").decode()
            require(raw.strip().endswith(f"EXIT={expected}") and native[key] in raw, key)
        require(official.read("native-only-restored.log").strip().endswith(b"EXIT=0"), "restore")
        exports = []
        for variant, product in products.items():
            tag = "macos" if variant == "debug" else "macos-release"
            ex = json.loads(official.read(f"{tag}-export.json"))
            exports.append(ex)
            require(product["passed"] and product["fixture_matches"] and product["artifact_matches"]
                    and product["export_exit"] == product["signature_exit"] == 0 and product["skipped_kt_sources"] > 0
                    and product["built_sha256"] == product["deployed_sha256"] == ex["deployed_dylib_sha256"]
                    and product["library_uuid"] == ex["product_dylib_uuid"]
                    and OBSERVED in (apps / (variant + "-launcher.log")).read_text(), variant)
            require(not ex["packed_script_sources"] and len(ex["scenes"]) == len(set(ex["scenes"])) == 65
                    and ex["results"] == [clean(scene) for scene in ex["scenes"]], tag)
            for scene in ex["scenes"]:
                raw = official.read(f"{tag}-product-{scene}.log").decode()
                require(raw.rstrip().endswith("DEVELOPMENT_EXIT_CODE=0")
                        and f"PROBE_CLEANUP scene={scene} failures=0" in re.sub(r"\[godot-kotlin\][^\n]*\n", "", raw), scene)
        require(exports[0]["pck_sha256"] == exports[1]["pck_sha256"]
                and exports[0]["project_state"] == exports[1]["project_state"], "official project")
        if cancel:
            require(exports[1]["cross_variant_checks"] ==
                    "both variants exported from the current build and the current project", "stale comparison")
        for tag in ("macos", "macos-release"):
            refused = official.read(tag + "-export-without-library.log").decode()
            require("libNOT_BUILT_kotlin_binding.dylib" in refused and "Can't open" in refused, tag)
            for tail in ("-codesign.log", "-export.log"):
                require(official.read(tag + tail).strip().endswith(b"DEVELOPMENT_EXIT_CODE=0"), tag + tail)
        for path in ("binding/src/scripts/kotlin", "test-project/scripts"):
            # Historical scripts at 0fa6bab30 and 407243910 predate the multiline worker regression.
            digest = {
                "stable-4.8-xr-readers": "ffcc9c1e99410061d51bbb1e8d7b4022dfdf9323e2a042ced01f685d753bd571",
                "stable-4.8-worker-debug": "19876b852f4c4483f47f1018a1472df72cdc98f64b5db12b17ca25db6a4356b1",
                "stable-4.8-xr-retirement": "19876b852f4c4483f47f1018a1472df72cdc98f64b5db12b17ca25db6a4356b1",
                "stable-4.8-xr-thread": "ee14cdec4dae1fbfb6f74287ab442e4c9c9a234189d5677fc23d305b1334ddb0",
                "stable-4.8-xr-publication": "b31cae58766a7291d783ff894b15eb5ce2844c5ddbd8e006c35e66b69cb3d4b4",
            }.get(directory.name) or hashlib.sha256((root / path / "kotlin_xr_rate_map.kt").read_bytes()).hexdigest()
            for suffix in ("", "-release"):
                require(json.loads(official.read(f"deployment{suffix}.json"))["scripts"]["kotlin_xr_rate_map.kt"] == digest, path)
    print(f"Verified 2 render modes, {8 * len(steps)} XR captures, both exports, 130 packaged probes and 9 JVM refusals")


if __name__ == "__main__":
    check_archive(Path(sys.argv[1]))
