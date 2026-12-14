"""Reconstruct shortcut routing from archived button signals and framebuffer pixels."""
import hashlib
from io import BytesIO
import json
from pathlib import Path
import sys
from zipfile import ZipFile

from PIL import Image

PARITY = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(PARITY), str(PARITY / "shortcut-tooltip")]
from verify_interactions import OBSERVED, require
from verify_routing import METHODS, FRAMES, KEYS, END, check_window, read_trace

STEPS = ("child", "self", "outside", "removed", "restricted", "rebound", "global")
CAPTURES = ("child", "self", "outside", "removed", "rebound")
LANGS = ("kotlin", "csharp")


def check_context(log, stale):
    # Accumulate independent expected signal counts, including no delivery on scope change.
    hits = [0, 0, 0]
    expected, counts = [], {}
    actions = (0, 1, 2, 1 if stale else 2, 2 if stale else None, 2, 2)
    for step, slot in zip(STEPS, actions, strict=True):
        if slot is not None:
            hits[slot] += 1
        counts[step] = tuple(hits)
        expected.append(f"CONTEXT_UI step={step} hits={tuple(hits)}")
    expected.append("CONTEXT_UI_RESULT passed=true released=true")
    require([s for s in log.splitlines() if s.startswith("CONTEXT_UI")] == expected
            and "ERROR:" not in log, log[:200])
    return counts


def frames(z, prefix, names):
    return {f: hashlib.sha256(z.read(prefix + f)).hexdigest() for f in names}


def check_bars(z, prefix, counts):
    for step in CAPTURES:
        image = Image.open(BytesIO(z.read(prefix + step + ".png"))).convert("RGB")
        require(image.size == (480, 260), prefix)
        bg = image.getpixel((479, 259))
        for index, n in enumerate(counts[step]):
            color = tuple(255 if i == index else 0 for i in range(3))
            row = [image.getpixel((132 + x, 36 + index * 74)) for x in range(161)]
            require(row == [color] * (40 * n) + [bg] * (161 - 40 * n), (prefix, step, index))


def verify(folder):
    commit = json.loads((PARITY.parent / "tools.lock.json").read_text())["engine_commit"]
    inputs = json.loads((folder / "inputs.json").read_text())
    with ZipFile(folder / "build.zip") as build:
        require(hashlib.sha256(build.read("combined.patch")).hexdigest() == inputs["patch"], "patch")
    with ZipFile(folder / "first-tooltip.zip") as first:
        original = json.loads(first.read("result.json"))
        rejected = [r for r in original["runs"].values() if not r["passed"]]
        require(not original["passed"] and len(rejected) == 3 and all(
            r["exit"] == 0 and r["trace"][-1] == END and "activated=false" in r["window"]
            and "unchanged=false" in r["window"] for r in rejected), "first tooltip run")
    with (ZipFile(folder / "comparison.zip") as before, ZipFile(folder / "pair.zip") as pair,
          ZipFile(folder / "tooltip.zip") as tooltip, ZipFile(folder / "apps.zip") as apps):
        products = json.loads(apps.read("result.json"))
        require(products["passed"] and products["distinct_uuids"] and products["pck_matches"]
                and products["engine_sha256"] == inputs["templates"], "exports")
        for variant, product in products["products"].items():
            require(product["artifact_matches"] and product["signature_exit"] == product["export_exit"] == 0
                    and product["launch"]["clicked"] and product["launch"]["dragged"]
                    and OBSERVED in apps.read(variant + "-launcher.log").decode(), variant)
        for z, modes in ((before, ("before", "after")), (pair, ("safe", "separate")),
                         (tooltip, ("safe", "separate"))):
            r = json.loads(z.read("result.json"))
            require(r["passed"] and r["same_language_frames"] and r["engine_commit"] == commit
                    and r["kotlin_dylib_sha256"] == products["products"]["debug"]["deployed_sha256"], z.filename)
            for lang in LANGS:
                official = z.read(f"official-{lang}.log").decode()
                require(".official." + commit[:9] in official and "--headless" in official
                        and official.strip().endswith("[exit 0]"), lang)
                if z is not tooltip:
                    check_context(official, True)
                else:
                    require(read_trace(official) == ["KEY_TOOLTIP_API raw=true hidden=true cleared=true", KEYS, END], lang)
            for path in z.namelist():
                if not path.endswith("/engine.log") or "-desktop-change-" not in path:
                    continue
                name = path.split("-desktop-change-")[0]
                output = z.read(path).decode()
                require("activated=false" in output and "unchanged=false" in output
                        and "timeout=false child_exit=0" in output and output.strip().endswith("[exit 0]")
                        and [s for s in output.splitlines() if s.startswith(("CONTEXT_UI", "KEY_TOOLTIP"))]
                        == r["runs"][name]["trace"] and frames(z, path[:-10], r["runs"][name]["screenshots"])
                        == r["runs"][name]["screenshots"], path)
            for mode in modes:
                for method, renderer in METHODS.items():
                    if z is before and method == "gl_compatibility":
                        continue
                    names = FRAMES if z is tooltip else [s + ".png" for s in CAPTURES]
                    ref = f"{mode}-csharp-{method}/"
                    hashes = frames(z, ref, names)
                    require(len(set(hashes.values())) == len(names), ref)
                    for lang in LANGS:
                        name = f"{mode}-{lang}-{method}"
                        log = z.read(name + "/engine.log").decode()
                        require(r["runs"][name]["passed"] and OBSERVED in log and log.strip().endswith("[exit 0]")
                                and f" - {renderer} - Using Device" in log
                                and hashes == frames(z, name + "/", names) == r["runs"][name]["screenshots"], name)
                        if mode != "before":
                            require(r["binaries"][mode + "-" + lang] == inputs["editors"][lang], name)
                        if z is tooltip:
                            check_window(log, log, method, mode)
                        else:
                            if z is pair:
                                require("--render-thread " + mode in log, name)
                            check_bars(z, name + "/", check_context(log, mode == "before"))
                    if z is before:
                        continue
                    case = "context" if z is pair else "shortcut"
                    scene = "shortcut_context_probe" if z is pair else "shortcut_probe"
                    key = method + "-" + mode
                    for variant in ("debug", "release"):
                        prefix = f"{variant}-{case}-{key}-"
                        launch = apps.read(prefix + "launcher.log").decode()
                        log = apps.read(prefix + "app.log").decode()
                        v = json.loads(apps.read(prefix + "probe-result.json"))
                        run = products["products"][variant][case][key]
                        require(OBSERVED in launch and "PASSIVE_LAUNCHSERVICES registered=true window=true" in launch
                                and launch.strip().endswith("[exit 0]") and "--render-thread " + mode in launch
                                and f" - {renderer} - Using Device" in log and v["scene"] == scene
                                and v["failures"] == 0 and v["callables_balanced"] and len(v["cleanup"]) == 7
                                and not any(v["cleanup"].values()) and run["passed"]
                                and frames(apps, prefix, names) == run["frames"], prefix)
                        if z is tooltip:
                            check_window(log, launch, method, mode)
                            require(hashes == run["frames"], prefix)
                        else:
                            check_context(log, False)
                            for file in names:
                                src = Image.open(BytesIO(z.read(ref + file)))
                                target = Image.open(BytesIO(apps.read(prefix + file)))
                                canvas = Image.new(src.mode, (960, 540), src.getpixel((479, 259)))
                                canvas.paste(src)
                                require(target.size == canvas.size and target.mode == canvas.mode
                                        and target.tobytes() == canvas.tobytes(), prefix + file)
    print("Verified stock reproduction, 32 reference windows, 26 app windows, 160 context and 96 popup frames")


if __name__ == "__main__":
    verify(Path(sys.argv[1]))
