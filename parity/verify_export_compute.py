#!/usr/bin/env python3
"""Compare Metal application callbacks with both language drivers, including teardown."""
import argparse
import json
from pathlib import Path
import re

from verify_interactions import digest, require
from macos_launchservices import check_bundle_receipt, bundle_output
from macos_passive import passive_observation
from mip_contract import check_window_engines, check_window_pairs, check_all_cube_faces, check_readback_threads, full_mip_rows, verify_transfers

ROOT = Path(__file__).resolve().parents[1]
COMMIT = json.loads((ROOT / "tools.lock.json").read_text())["engine_commit"]
WARNING = "Never signaled fence."
# Original 13 plus two pairs of draw targets, extended formats and tail reuse.
EXPECTED_INSTANCES = 13 + 4 + 1 + 1


def texture_trace(text, report, mode, original, kotlin, *, product=False):
    check_all_cube_faces(text)
    threads = check_readback_threads(text, mode, 2)
    verify_transfers(text, not original)
    rows = full_mip_rows(text, original, kotlin, integers=True, normalized=True)
    require(len(rows) == 106 and report["mip_threads"] == threads, "texture dispatch")
    require(report["mip_rows" if product else "trace"] == rows, "texture rows")
    return rows


def read_report(path):
    data = json.loads((path / "result.json").read_text())
    require(data["passed"], path)
    return data


def window(path, mode):
    output = path.read_text()
    require(passive_observation(output) and output.rstrip().endswith("[exit 0]"), path)
    if mode:
        require(f"--render-thread {mode}" in output.splitlines()[0], path)
    return output


def check_device(output, idle_warning=False):
    require(output.count(WARNING) == int(idle_warning), "empty frame fence")
    require(not re.search(r"ERROR:|timeout waiting for fence|leaked at exit|RIDs? of type .* leaked", output, re.I),
            "device diagnostics")


def verify(directory):
    builds = json.loads((directory / "builds.json").read_text())
    candidate = builds["candidate"]
    require(digest(directory / "combined.patch") == candidate["combined.patch"], "candidate patch")
    before = read_report(directory / "idle-before")
    require(before["engine_commit"] == COMMIT, "control")
    proof = {}
    packs = set()
    engines = None
    for mode in ("safe", "separate"):
        compute = read_report(directory / f"compute-{mode}")
        mips = read_report(directory / f"mips-{mode}")
        engines = check_window_engines(mips["binaries"], engines)
        check_window_pairs(mips["runs"])
        require(mips["same_traces"] is True, mode)
        folder = directory / f"apps-{mode}"
        apps = read_report(folder)
        require(compute["engine_commit"] == mips["engine_commit"] == COMMIT, mode)
        require(compute["render_thread"] == mips["render_thread"] == mode, mode)
        require(before["kotlin_dylib_sha256"] == compute["kotlin_dylib_sha256"] == mips["kotlin_dylib_sha256"], mode)
        require(apps["pck_matches"] and apps["distinct_uuids"] and apps["same_graph_frames"]
                and apps["same_input_frames"] and apps["same_texture_frames"] and apps["same_menu_frames"], mode)
        for variant in ("debug", "release"):
            product = apps["products"][variant]
            packs.add(product["pck_sha256"])
            require(product["metadata"]["passed"] and product["skipped_kt_sources"] > 0 and product["pck_bytes"] > 0, variant)
            require(apps["engine_sha256"][variant] == candidate[variant], variant)
        for lang in ("kotlin", "csharp"):
            key = "ordinary" if lang == "kotlin" else "mono"
            require(before["binaries"][lang] == builds["control"][key] and
                    compute["binaries"][lang] == candidate[key], key)
            require(compute["binaries"][lang] == mips["binaries"]["after-" + lang] != before["binaries"][lang], lang)
            log = (directory / f"compute-{mode}/headless-{lang}.log").read_text()
            require("4.8.stable." in log and ".official." in log and "--headless" in log
                    and "LOCAL_DEVICE_NO_RENDERER unavailable=true close_refused=true" in log and "[exit 0]" in log, lang)
        for backend, suffix, slot in (("mobile", "", "launch"), ("forward_plus", "-forward-plus", "forward_plus")):
            traces = {}
            for lang in ("kotlin", "csharp"):
                key = f"{backend}-{lang}"
                control = window(directory / f"idle-before/{key}.log", "safe")
                check_device(control, True)
                current = window(directory / f"compute-{mode}/{key}.log", mode)
                check_device(current)
                trace = compute["runs"][key]["trace"]
                require(trace == before["runs"][key]["trace"] and len(trace) == 5
                        and "COMPUTE_IDLE cycles=4 released=true active_live=true" in trace, key)
                for output in (control, current):
                    require([line for line in output.splitlines() if line.startswith("COMPUTE_")
                             and not line.startswith("COMPUTE_DEVICE ")] == trace, key)
                for kind in ("before", "after"):
                    name = f"{kind}-{lang}-{backend}"
                    output = window(directory / f"mips-{mode}/{name}.log", mode)
                    check_device(output)
                    rows = texture_trace(output, mips["runs"][name], mode, kind == "before", lang == "kotlin")
                traces[lang] = trace + rows
            require(traces["kotlin"] == traces["csharp"], backend)
            for variant in ("debug", "release"):
                product = apps["products"][variant]
                require(product["artifact_matches"] and product["export_exit"] == product["signature_exit"] == 0, variant)
                launch = product[slot]
                name = variant + suffix
                launcher = window(folder / f"{name}-launcher.log", mode)
                require(f"--rendering-method {backend} --rendering-driver metal" in launcher, name)
                check_bundle_receipt(launcher, name)
                require(launch["passed"], name)
                output, diagnostics = bundle_output(folder / f"{name}-app.log", folder / f"{name}-app-stderr.log",
                                                     folder / f"{name}-engine.log", "MOUSE_RESULT")
                check_device(output + diagnostics)
                rows = texture_trace(output, launch, mode, False, True, product=True)
                require("TEXTURE_MIPS_RESULT passed=true expected_bug=false" in output and
                        "MOUSE_RESULT failures=0" in output and "PROBE_CLEANUP scene=mouse_probe failures=0" in output, name)
                require([line for line in output.splitlines() if line.startswith("COMPUTE_")
                         and not line.startswith("COMPUTE_DEVICE ")] + rows == traces["csharp"], name)
                require([line for line in output.splitlines() if line.startswith("LOCAL_DEVICE_")] ==
                        compute["runs"][backend + "-kotlin"]["ownership"], name)
                counters, = [line for line in output.splitlines() if "script counters:" in line]
                ledger = dict(re.findall(r"\b(\w+)=(\d+)", counters))
                require(ledger["instance_create"] == ledger["instance_free"] == str(EXPECTED_INSTANCES) and
                        all(ledger[k] == "0" for k in ("instances_alive", "owned_live", "pending_release",
                                                       "script_refs_held", "instance_create_fail")), name)
                frames = dict(launch["texture_frames"], menu=launch["menu_frame_sha256"],
                              frame=launch["frame_png_sha256"], input=launch["input_frame_sha256"])
                frames.update({Path(k).stem: v for k, v in launch["graph_frames"].items()})
                require(len(frames) == 7 and all(digest(folder / f"{name}-{k}.png") == v for k, v in frames.items()), name)
                proof[f"{mode}-{name}"] = dict(instances_released=EXPECTED_INSTANCES, traces=traces["csharp"], frames=frames)
    require(len(packs) == 1 and len({tuple(sorted(p["frames"].items())) for p in proof.values()}) == 1,
            "pack or frame divergence between thread modes")
    return dict(passed=True, engine_commit=COMMIT, pck_sha256=packs.pop(), applications=proof)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    print(json.dumps(verify(parser.parse_args().directory), indent=2))
