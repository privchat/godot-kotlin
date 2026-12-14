"""Audit the two Metal XR modes and official product regression for the same bindings."""
import hashlib
import json
from pathlib import Path
import re
import sys
from zipfile import Path as ZipPath, ZipFile

from macos_video_reference import XR_RATE_MAP_FRAMES, xr_threads
from verify_interactions import OBSERVED, require
from verify_media_matrix import clean, verify_apps, verify_pair
from verify_render_panels import sample


def check_archive(directory):
    root = Path(__file__).resolve().parents[1]
    lock = json.loads((root / "tools.lock.json").read_text())
    case = "xr-vrs-metal"
    inputs = json.loads((directory.parent / "stable-4.8-shortcut-context/inputs.json").read_text())
    with ZipFile(directory / "windows.zip") as windows, ZipFile(directory / "products.zip") as official:
        base = ZipPath(windows)
        apps = base / "apps"
        report = json.loads((apps / "result.json").read_text())
        require(report["passed"] and report["pck_matches"] and report["distinct_uuids"]
                and report["engine_sha256"] == inputs["templates"], "template identity")
        products = report["products"]
        require(set(products) == {"debug", "release"}, "builds")
        signature = None
        for thread in ("safe", "separate"):
            name = "mobile-" + thread
            folder = base / "refs" / name / case
            ref = verify_pair(folder, "mobile", thread, case, lock["engine_commit"][:9],
                              steps=XR_RATE_MAP_FRAMES, check_pixels=sample)
            require(ref["kotlin_dylib_sha256"] == products["debug"]["deployed_sha256"], thread)
            for lang, digest in inputs["editors"].items():
                require(ref["binary_sha256"][lang] == digest and xr_threads((folder / (lang + ".log")).read_text(), thread), lang)
            verify_apps(apps, products, ref)
            for variant in products:
                prefix = f"{variant}-{case}-{name}"
                output = (apps / (prefix + "-app.log")).read_text()
                if "PROBE_CLEANUP scene=" not in output:
                    output = (apps / (prefix + "-engine.log")).read_text()
                require(xr_threads(output, thread), prefix)
            images = ref["runs"]["csharp"]["images"]
            if signature is not None:
                require(images == signature, "cross-thread images")
            signature = images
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
        for tag in ("macos", "macos-release"):
            refused = official.read(tag + "-export-without-library.log").decode()
            require("libNOT_BUILT_kotlin_binding.dylib" in refused and "Can't open" in refused, tag)
            for tail in ("-codesign.log", "-export.log"):
                require(official.read(tag + tail).strip().endswith(b"DEVELOPMENT_EXIT_CODE=0"), tag + tail)
        for path in ("binding/src/scripts/kotlin", "test-project/scripts"):
            digest = hashlib.sha256((root / path / "kotlin_xr_rate_map.kt").read_bytes()).hexdigest()
            for suffix in ("", "-release"):
                require(json.loads(official.read(f"deployment{suffix}.json"))["scripts"]["kotlin_xr_rate_map.kt"] == digest, path)
    print("Verified 2 render modes, 48 XR captures, both exports, 130 packaged probes and 9 JVM refusals")


if __name__ == "__main__":
    check_archive(Path(sys.argv[1]))
