"""Compare packed Kotlin output with the archived C# offscreen editor."""
import json
import shlex
from pathlib import Path
import sys
from zipfile import ZipFile

root = Path(__file__).resolve().parents[2]
here = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(root / "parity/texture-async-mip-readback"))
from export_metal import (verify_integer, check_readback_threads, check, compute_rows, language_snapshots, exit_rows, pending_rows,
                          loaded_images, packaged_texture_rows)
sys.path.insert(0, str(root / "parity/clip-hover"))
from window_pair import check_embedded, check_routes, check_source_exit, expected, ROUTE_GROUPS, READY_GROUPS, MIRROR_GROUPS, OVERLAY_GROUPS, ready_order
from virtual_rows import check_drag_rows
from mask import expected_snapshots
from receiver_pixels import check_receiver

if not __debug__:
    raise RuntimeError("Assertions required")
packs = set()
stacked = sys.argv[2:] == ["--restored", "--mirror", "--window-mirror", "--stacked"]
window_mirror = stacked or sys.argv[2:] == ["--restored", "--mirror", "--window-mirror"]
drops = list(expected(False, layout=True, transitions=stacked, roundtrip=True, mirror=window_mirror))
order = [row.split()[1] + ".png" for row in drops if row.split()[1] not in ("hide_window", "move_window")]
assert len(order) == (19 if stacked else 17 if window_mirror else 14)
mirror = window_mirror or sys.argv[2:] == ["--restored", "--mirror"]
restored = mirror or sys.argv[2:] == ["--restored"]
if sys.argv[2:] and not restored:
    raise SystemExit("Expected --restored")
groups = OVERLAY_GROUPS if stacked else MIRROR_GROUPS if window_mirror else READY_GROUPS if restored else ROUTE_GROUPS
if restored:
    order = ready_order(order)
refs_path = here / "reference.zip" if restored else here.parent / "stable-4.8-route-pixels/logs.zip"

def format_receipt(text, backend, mode, family, variant=None, entry=None):
    args = shlex.split(text.splitlines()[0].removeprefix("$ "))
    flags = args[args.index("--") + 1:]
    normalized = family == "normalized"
    expected_flags = ["--" + family] if not variant else ["--integer"] + ["--normalized"] * normalized
    if (flags != expected_flags or args.count("--render-thread") != 1
            or args[args.index("--render-thread") + 1] != mode or "--headless" not in args):
        raise ValueError("Incorrect GPU probe invocation")
    if variant:
        loaded_images(text, entry)
        if [r for r in text.splitlines() if r.startswith("PACKAGED ")] != ["PACKAGED mode=" + variant]:
            raise ValueError("Wrong package mode")
    elif "res://integer.gd" not in args or ".mono." not in text or "PACKAGED mode=" in text:
        raise ValueError("Missing managed reference")
    check_readback_threads(text, mode, 1)
    verify_integer(text, backend, "kotlin" if variant else "csharp", normalized=normalized)
    return [r for r in text.splitlines() if r.startswith("FORMAT_MIPS ")]


format_count = 0
with ZipFile(here / "logs.zip") as z, ZipFile(refs_path) as refs:
    def read(name):
        return z.read(name).decode()

    for backend in ("metal", "vulkan"):
        folder = backend
        def log(key):
            return read(f"{folder}/{key}.log")
        report = json.loads(read(f"{folder}/products.json"))
        assert report["debug"]["library_uuid"] != report["release"]["library_uuid"]
        for variant in ("debug", "release"):
            entry = report[variant]
            manifest = "macos-export.json" if variant == "debug" else "macos-release-export.json"
            official = json.loads((here / manifest).read_text())
            assert entry["deployed_sha256"] == entry["built_sha256"] == official["deployed_dylib_sha256"]
            assert entry["library_uuid"] == official["product_dylib_uuid"]
            assert entry["passed"] and entry["artifact_matches"] and entry["signature_exit"] == 0
            assert entry["skipped_kt_sources"] == 429
            packs.add(entry["pck_sha256"])
            disabled = log(variant + "-disabled")
            loaded_images(disabled, entry)
            assert not check(disabled, variant, "disabled", backend)
            assert not any(s.startswith(("PAIR ", "REUSE ", "FORMAT_", "STAGED_MIPS ")) for s in disabled.splitlines())
            for mode in ("safe", "separate"):
                if stacked:
                    for family in ("integer", "normalized"):
                        control = format_receipt(log(f"{family}-cs-{mode}"), backend, mode, family)
                        actual = format_receipt(log(f"{variant}-{family}-{mode}"), backend, mode, family, variant, entry)
                        assert actual == control
                        format_count += len(actual)
                cs, ref = log("cs-" + mode), log("textures-cs-" + mode)
                assert all("[exit 0]" in t and "ERROR:" not in t and "leaked" not in t for t in (cs, ref))
                pending_rows(log("pending-cs-" + mode), backend=backend)
                text, pending = log(f"{variant}-{mode}"), log(f"{variant}-pending-{mode}")
                loaded_images(text, entry)
                loaded_images(pending, entry)
                pending_rows(pending, variant, backend)
                rows = check(text, variant, mode, backend, archived=False)
                assert len(rows) == 13
                clip = log(f"{variant}-clip-{mode}")
                loaded_images(clip, entry)
                assert all("[exit 0]" in t and "ERROR:" not in t and "leaked" not in t for t in (clip, text, pending))
                assert "OFFSCREEN display=headless rd=true" in clip and "PACKAGED mode=" + variant in clip
                check_drag_rows(clip, stock=False, kotlin=True, layout=True, mirror=mirror)
                source = log(f"{variant}-source-exit-{mode}")
                loaded_images(source, entry)
                assert "OFFSCREEN display=headless rd=true" in source and "PACKAGED mode=" + variant in source
                assert f"HEADLESS_LOCAL_{backend.upper()} device= Apple M3 Max" in source
                assert source.rstrip().endswith("[exit 0]") and "ERROR:" not in source and "leaked" not in source
                check_source_exit(source, stock=False, kotlin=True)
                window = log(f"{variant}-window-{mode}")
                loaded_images(window, entry)
                assert window.rstrip().endswith("[exit 0]") and "ERROR:" not in window and "leaked" not in window
                assert "OFFSCREEN display=headless rd=true" in window and "PACKAGED mode=" + variant in window
                assert f"HEADLESS_LOCAL_{backend.upper()} device= Apple M3 Max" in window
                check_embedded(window, stock=False, kotlin=True, mirror=window_mirror)
                paired = packaged_texture_rows(text, backend, kotlin=True)
                assert len(paired) == 55 and paired == packaged_texture_rows(ref, backend, kotlin=False)
                assert compute_rows(text, True, backend) == compute_rows(cs, False, backend)
                assert language_snapshots(text) == language_snapshots(cs)
                assert exit_rows(text) == exit_rows(cs)
                if backend == "vulkan":
                    assert "/libMoltenVK.dylib" in text and "/libvulkan." in text
                key = f"{variant}-pixels-{mode}"
                pixels = log(key)
                loaded_images(pixels, entry)
                assert pixels.rstrip().endswith("[exit 0]") and "ERROR:" not in pixels and "leaked" not in pixels
                assert f"PACKAGED mode={variant}" in pixels
                assert f"HEADLESS_LOCAL_{backend.upper()} device= Apple M3 Max" in pixels
                assert {f"instance_create={32 + 6 * window_mirror + 10 * stacked + len(order)}", f"instance_free={32 + 6 * window_mirror + 10 * stacked + len(order)}", "instances_alive=0"} <= set(pixels.split())
                refdir = f"{backend}/csharp-{mode}/"
                reference = refs.read(refdir + "engine.log").decode()
                check_routes(reference, kotlin=False, native=False, stock=True, restored=restored, mirror=window_mirror, stacked=stacked)
                check_routes(pixels, kotlin=True, native=False, restored=restored, mirror=window_mirror, stacked=stacked)
                def rows(data, prefix):
                    return [s for s in data.splitlines() if s.startswith(prefix)]
                assert rows(pixels, "WINDOW_DROP") == drops + ["WINDOW_DROP_RESULT passed=true released=true"]
                assert rows(pixels, "LANGUAGE_SNAPSHOT ") == expected_snapshots(groups, order)
                assert len(rows(pixels, "ROUTE_FRAME ")) == len(order) - (13 if stacked else 11 if window_mirror else 8)
                assert len(rows(pixels, "MASK_CHECK ")) == len(order)
                for prefix in ("ROUTE_FRAME ", "OVERLAY_FRAME ", "MASK_CHECK ", "LANGUAGE_SNAPSHOT "):
                    assert rows(pixels, prefix) == rows(reference, prefix)
                for image in order:
                    capture = z.read(f"{backend}/{key}/{image}")
                    check_receiver(capture, groups[image], f"{backend}/{key}/{image}")
                    assert capture == refs.read(refdir + image)
if stacked:
    print(f"{format_count} integer and normalized mip comparisons")
assert len(packs) == 1
print("PASS", packs.pop(), f"{8*len(order)} PNGs, {16*len(order)} snapshots, 8 x 55 texture checks")
