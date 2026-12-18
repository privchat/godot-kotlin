"""Read the archived language pair and compare native packaged input and frames."""
from io import BytesIO
import hashlib
import json
import re
import shutil
from zipfile import ZipFile

from PIL import Image

import dev
from macos_passive import passive_observation, ROOT, sha256

CASES = {
    "touch_pair_probe": ("TOUCH_PAIR", ("exact", "both", "right", "bottom", "unit"), 6),
    "shortcut_context_probe": ("CONTEXT_UI", ("child", "self", "outside", "removed", "rebound"), 8),
    "slot_roundtrip_probe": ("SLOT_UI", ("live", "text", "moved", "binary", "cleared"), 6),
    "touch_resize_probe": ("RESIZE_UI", ("down", "cross", "cancel", "reuse", "finish", "rotate", "retarget"), 8),
    "rebind_probe": ("BORROW_UI", ("derived", "repeat", "wrong", "rebound", "freed"), 7),
    "method_callback_probe": ("METHOD_UI", ("single", "pair", "other", "none", "once"), 6),
}


def references(directory, scene="rebind_probe"):
    marker, steps, count = CASES[scene]
    report = json.loads((directory / "result.json").read_text())
    mapped = "touch_mapping_sha256" in report
    if scene == "touch_pair_probe" and not mapped:
        raise ValueError("Touch pair requires mapped input evidence")
    if mapped and (scene not in ("touch_pair_probe", "touch_resize_probe") or
                   report["touch_mapping_sha256"] != sha256(ROOT / "examples/touch/stretch_touch.gd")):
        raise ValueError("Unexpected or stale touch mapping")
    commit = json.loads((ROOT / "tools.lock.json").read_text())["engine_commit"]
    if not (report["passed"] and report["same_language_frames"] and report["engine_commit"] == commit
            and report["kotlin_dylib_sha256"] == sha256(dev.DEPLOYED)):
        raise ValueError("Rebuild the paired window evidence for the current Debug deployment first")
    result = {}
    renderers = ["mobile", "forward_plus"]
    if report.get("compatibility"):
        renderers.append("gl_compatibility")
    with ZipFile(directory / "evidence.zip") as archive:
        if json.loads(archive.read("result.json")) != report:
            raise ValueError("The paired report and archive differ")
        for backend in renderers:
            for thread in ("safe", "separate"):
                key = backend + "-" + thread
                a, b = [f"{thread}-{lang}-{backend}" for lang in ("kotlin", "csharp")]
                kt, cs = (report["runs"][name] for name in (a, b))
                if not (kt["passed"] and cs["passed"] and kt["screenshots"] == cs["screenshots"]
                        and kt["trace"] == cs["trace"] and len(cs["trace"]) == count
                        and cs["trace"][-1] == marker + "_RESULT passed=true released=true"):
                    raise ValueError(f"Missing language agreement for {key}")
                if mapped:
                    for name in (a, b):
                        log = archive.read(name + "/engine.log").decode()
                        if not log.rstrip().endswith("[exit 0]") or not log.splitlines()[0].endswith(" -- --mapped") or [
                                line for line in log.splitlines() if line.startswith(marker)] != cs["trace"]:
                            raise ValueError(f"Missing mapped execution: {name}")
                    if scene == "touch_pair_probe" and cs["trace"][:-1] != [
                            f"TOUCH_PAIR {step} drawn=true edge=true start=true drag=true finish=true" for step in steps]:
                        raise ValueError("Incomplete touch hit coverage")
                mode = "RGBA" if backend == "gl_compatibility" else "RGB"
                frames = {}
                for step in steps:
                    file = step + ".png"
                    data = archive.read(b + "/" + file)
                    if hashlib.sha256(data).hexdigest() != cs["screenshots"][file]:
                        raise ValueError(f"Invalid reference {b}/{file}")
                    image = Image.open(BytesIO(data))
                    if mapped and hashlib.sha256(archive.read(a + "/" + file)).hexdigest() != kt["screenshots"][file]:
                        raise ValueError(f"Invalid Kotlin reference {a}/{file}")
                    if image.mode != mode:
                        raise ValueError(f"Unexpected {backend} format: {image.mode}")
                    if image.size != (480, 260):
                        raise ValueError("Unexpected reference canvas")
                    if marker in ("TOUCH_PAIR", "RESIZE_UI"):
                        from touch_pixels import check
                        check(image, marker, step, mapped, backend == "gl_compatibility")
                    # The exported project is larger, with the same 1:1 top-left layout.
                    canvas = Image.new(mode, (960, 540), image.getpixel((479, 259)))
                    canvas.paste(image)
                    frames[file] = canvas.tobytes()
                result[key] = (scene, marker, cs["trace"], frames) + (("--mapped",) if mapped else ())
    return result


def observe(reference, variant, method, home, logs, code, observed, output, diagnostics):
    scene, marker, trace, expected = reference[:4]
    actual = [line for line in output.splitlines() if line.startswith(marker)]
    gl = method == "gl_compatibility"
    mode = "RGBA" if gl else "RGB"
    frames, errors = {}, {}
    for file, pixels in expected.items():
        image_path = home / file
        if image_path.is_file():
            shutil.copy2(image_path, logs / f"{variant}-{file}")
            image = Image.open(image_path)
            frames[file] = sha256(image_path)
            if image.mode != mode or image.size != (960, 540) or image.tobytes() != pixels:
                errors[file] = list(image.size)
    observation = passive_observation(observed)
    renderer = {"mobile": "Forward Mobile", "forward_plus": "Forward+", "gl_compatibility": "Compatibility"}[method]
    device = "OpenGL API " if gl else "Metal "
    rendered = any(line.startswith(device) and f" - {renderer} - Using Device" in line for line in output.splitlines())
    path = dev.project_user_dir(home) / "probe-result.json"
    verdict = json.loads(path.read_text()) if path.is_file() else None
    if path.is_file():
        shutil.copy2(path, logs / f"{variant}-probe-result.json")
    clean = {"scene": scene, "failures": 0, "platform": "macOS", "arm64": True,
             "callables_balanced": True, "cleanup": dict.fromkeys(dev.CLEANUP_CELLS, 0)}
    valid = bool(code == 0 and observation and f"PROBE_REQUEST channel=argv scene={scene}" in output
                 and "PASSIVE_LAUNCHSERVICES registered=true window=true" in observed
                 and f"PROBE_CLEANUP scene={scene} failures=0" in output and verdict == clean
                 and rendered and actual == trace
                 and not errors and frames.keys() == expected.keys() and len(set(frames.values())) == len(CASES[scene][1])
                 and not re.search(r"ERROR:|leaked at exit|Leaked instance", output + diagnostics, re.I))
    changed = valid and observation.groups() != ("true", "true")
    return {"passed": valid and not changed, "desktop_changed_only": changed, "launcher_exit": code,
            "window": observation[0] if observation else None, "frames": frames, "trace": actual,
            "frame_mismatches": errors, "verdict": verdict}
