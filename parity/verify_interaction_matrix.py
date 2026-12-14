"""Replay four Kotlin/C# interaction workflows and both exported macOS variants."""
import hashlib
from io import BytesIO
import json
from pathlib import Path
import sys
from zipfile import ZipFile

from PIL import Image

from verify_interactions import require

CASES = {
    "touch": ("touch-resize", "touch_resize_probe", "RESIZE_UI", "down cross cancel reuse finish"),
    "slots": ("slot-roundtrip", "slot_roundtrip_probe", "SLOT_UI", "live text moved binary cleared"),
    "callback": ("method-callback", "method_callback_probe", "METHOD_UI", "single pair other none once"),
    "rebind": ("script-rebind", "rebind_probe", "BORROW_UI", "derived repeat wrong rebound freed"),
}
DEVICES = {"mobile": "Forward Mobile", "forward_plus": "Forward+", "gl_compatibility": "Compatibility"}
QUIET = "PASSIVE_OBSERVED activated=false front_unchanged=true pointer_unchanged=true timeout=false child_exit=0"
SLOTS = ("-A-BA-", "-A-BA-", "B-A-B-", "B-A-B-", "---")
TOUCH = (
    (4, (304, 142), "lime", (56, 42), "blue", "1:2:down", "1:7:down"),
    (3, (342, 162), "lime", (42, 33), "blue", "2:2:drag", "2:7:drag"),
    (3, (342, 162), "lime", (42, 33), "red", "2:2:drag", "3:7:cancel"),
    (3, (342, 162), "yellow", (42, 33), "red", "4:2:up", "3:7:cancel"),
    (2, (356, 174), "yellow", (36, 28), "red", "6:7:up", "3:7:cancel"),
    (1, (160, 196), "yellow", (233, 36), "red", "8:2:drag", "5:7:drag"),
    (1, (160, 196), "lime", (233, 36), "blue", "11:7:up", "8:2:up"),
)


def expected(case, marker, steps, headless):
    if case == "touch":
        values = [f"a={a} b={b}" for *_, a, b in TOUCH[:len(steps)]]
    elif case == "callback":
        values = [f"hits={hits}" for hits in ((10, 0), (20, 10), (20, 20), (20, 20), (30, 20))]
    elif case == "slots":
        values = []
        for slots in SLOTS:
            sizes = "+".join({"A": "16", "B": "24", "-": "-"}[slot] for slot in slots)
            values.append(f"looks={sizes} squad={'+'.join(slots)} identity=true")
    else:
        values = [f"answer={answer} hits={hits}" for answer, hits in (
            ("target attacks for 15", 1), ("target attacks for 15", 2), ("missing", -1),
            ("target attacks for 24", 1), ("missing", -2))]
    lines = [f"{marker} step={s} {v}" for s, v in zip(steps, values, strict=True)]
    if case == "rebind":
        lines.append("BORROW_UI_API signals=5" if headless else "BORROW_UI_INPUT clicks=5 outside=0 pixels=true")
    return lines + [marker + "_RESULT passed=true released=true"]


def pixels(case, idx, image):
    # Default clear 0.3 lies halfway between two byte values. Require the exact
    # measured value for each renderer, including opaque alpha on Compatibility.
    background = (76, 76, 76) if image.mode == "RGBA" else (77, 77, 77)
    if image.mode == "RGBA":
        require(image.getextrema()[3] == (255, 255), "unexpected alpha")
    rgb = image.convert("RGB")
    if case in ("callback", "rebind"):
        colors = ("lime", "yellow", "blue", "black", "red") if case == "callback" else ("lime", "yellow", "red", "blue", "black")
        require(rgb.crop((200, 32, 360, 160)).tobytes() == Image.new("RGB", (160, 128), colors[idx]).tobytes(), case)
    elif case == "touch":
        scale, a, first, b, second, *_ = TOUCH[idx]
        ideal = Image.new("RGB", image.size, background)
        for (x, y), color in ((a, first), (b, second)):
            w, h = (12, 14) if idx >= 5 else (14, 12)
            ideal.paste(color, (x, y, x + w * scale, y + h * scale))
        require(rgb.tobytes() == ideal.tobytes(), "touch geometry")
    else:
        remaining = rgb.copy()
        for y, slots in enumerate(SLOTS[:idx + 1]):
            for x, value in enumerate(slots):
                box = (12 + x * 76, 8 + y * 50, 80 + x * 76, 48 + y * 50)
                tile = rgb.crop(box)
                if value == "-":
                    require(tile.getcolors() == [(68 * 40, (0, 0, 0))], "empty slot")
                else:
                    paper, ink = ((0, 0, 255), (0, 255, 0)) if value == "A" else ((255, 255, 0), (255, 0, 0))
                    require(tile.getpixel((0, 0)) == paper and any(color == ink for _, color in tile.getcolors(68 * 40)), "slot style")
                remaining.paste(background, box)
            if y in (1, 3):
                require(rgb.crop((0, 8 + y * 50, 480, 48 + y * 50)).tobytes() ==
                        rgb.crop((0, 8 + (y - 1) * 50, 480, 48 + (y - 1) * 50)).tobytes(), "reloaded slots")
        require(remaining.getcolors() == [(rgb.width * rgb.height, background)], "slot background")


def trace(log, marker, lines):
    require([s for s in log.splitlines() if s.startswith(marker)] == lines, marker)
    require("ERROR:" not in log and "leaked at exit" not in log, marker)


def verify(folder, *, rotation_only=False):
    lock = json.loads((Path(__file__).resolve().parents[1] / "tools.lock.json").read_text())
    counts = {}
    with ZipFile(folder / "apps.zip") as apps:
        report = json.loads(apps.read("result.json"))
        require(report["passed"] and report["pck_matches"] and report["distinct_uuids"], "products")
        products = report["products"]
        require(set(products) == {"debug", "release"}, "variants")
        debug, release = products["debug"], products["release"]
        require(debug["pck_sha256"] == release["pck_sha256"] and debug["pck_bytes"] == release["pck_bytes"] > 0
                and debug["library_uuid"] != release["library_uuid"], "product identity")
        for variant, p in products.items():
            require(p["passed"] and p["artifact_matches"] and p["signature_exit"] == p["export_exit"] == 0
                    and p["built_sha256"] == p["deployed_sha256"] and p["skipped_kt_sources"] > 0, variant)
            require(QUIET in apps.read(variant + "-launcher.log").decode(), variant)
        for case, (name, scene, marker, stages) in CASES.items():
            if rotation_only:
                if case != "touch":
                    continue
                name = "pair"
            steps = stages.split()
            # Only the original frozen five-stage archive predates rotation.
            legacy = "43987e278a3238235d93379237d1f8c81021e262181c37c379238b9f189a29bb"
            if case == "touch" and (rotation_only or hashlib.sha256((folder / (name + ".zip")).read_bytes()).hexdigest() != legacy):
                steps.extend(("rotate", "retarget"))
            with ZipFile(folder / (name + ".zip")) as pair:
                ref = json.loads(pair.read("result.json"))
                require(ref["compatibility"] and ref["passed"] and ref["same_language_frames"]
                        and ref["engine_commit"] == lock["engine_commit"]
                        and ref["kotlin_dylib_sha256"] == products["debug"]["deployed_sha256"], name)
                for lang in ("kotlin", "csharp"):
                    log = pair.read(f"official-{lang}.log").decode()
                    require("--headless" in log and ".official." + lock["engine_commit"][:9] in log
                            and log.rstrip().endswith("[exit 0]"), name)
                    trace(log, marker, expected(case, marker, steps, True))
                for backend, renderer in DEVICES.items():
                    gl = backend == "gl_compatibility"
                    driver = "opengl3" if gl else "metal"
                    for thread in ("safe", "separate"):
                        key = backend + "-" + thread
                        targets = {}
                        for lang in ("csharp", "kotlin", "debug", "release"):
                            app = lang in ("debug", "release")
                            z = apps if app else pair
                            if app:
                                prefix = f"{lang}-{case}-{key}-"
                                row = products[lang][case][key]
                                command = z.read(prefix + "launcher.log").decode()
                                log = z.read(prefix + "app.log").decode()
                                verdict = json.loads(z.read(prefix + "probe-result.json"))
                                require("PASSIVE_LAUNCHSERVICES registered=true window=true" in command
                                        and f"PROBE_REQUEST channel=argv scene={scene}" in log
                                        and f"PROBE_CLEANUP scene={scene} failures=0" in log
                                        and verdict == row["verdict"] and verdict["scene"] == scene
                                        and verdict["callables_balanced"] and verdict["failures"] == 0
                                        and len(verdict["cleanup"]) == 7 and not any(verdict["cleanup"].values()), prefix)
                                hashes = row["frames"]
                            else:
                                prefix = f"{thread}-{lang}-{backend}/"
                                row = ref["runs"][prefix[:-1]]
                                log = command = z.read(prefix + "engine.log").decode()
                                hashes = row["screenshots"]
                            require(row["passed"] and QUIET in command and "[exit 0]" in command
                                    and f"--render-thread {thread}" in command and f"--rendering-driver {driver}" in command
                                    and f"--rendering-method {backend}" in command
                                    and any(s.startswith("OpenGL API " if gl else "Metal ") and
                                            f" - {renderer} - Using Device" in s for s in log.splitlines()), prefix)
                            trace(log, marker, expected(case, marker, steps, False))
                            for i, step in enumerate(steps):
                                f = step + ".png"
                                raw = z.read(prefix + f)
                                require(hashlib.sha256(raw).hexdigest() == hashes[f], prefix + f)
                                im = Image.open(BytesIO(raw))
                                require(im.size == ((960, 540) if app else (480, 260)) and im.mode == ("RGBA" if gl else "RGB"), prefix + f)
                                pixels(case, i, im)
                                if lang == "csharp":
                                    full = Image.new(im.mode, (960, 540), im.getpixel((479, 259)))
                                    full.paste(im)
                                    targets[f] = (im.tobytes(), full.tobytes())
                                else:
                                    require(im.tobytes() == targets[f][int(app)], prefix + f)
                            counts[case] = counts.get(case, 0) + len(steps)
    return counts


if __name__ == "__main__":
    print(json.dumps(verify(Path(sys.argv[1])), indent=2))
