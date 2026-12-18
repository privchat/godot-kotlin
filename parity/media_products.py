"""Carry the same offscreen media panels through LaunchServices and the exported scene router."""
import json
import shutil

from metal_stages import measure
from macos_passive import passive_observation, sha256
from macos_video_reference import (BAD_OUTPUT, WORD_FRAMES, HOVER_FRAMES, TOOLTIP_FRAMES, COMPOSITOR_FRAMES, SCENE, SHADER_DEFAULT_PIXELS, VOLUME_FRAMES,
                                   ANIMATION_BLANK_PIXELS, SURFACE_MATERIAL_FRAMES, TEXTURE_FRAMES,
                                   XR_RATE_MAP_FRAMES, XR_MSAA_FRAMES, xr_msaa, PATH_MAP_FRAMES, VIDEO_FRAMES, SHADER_FRAMES, STYLEBOX_FRAMES, outcome, xr_threads, xr_dual)

FRAMES = {
    "video": VIDEO_FRAMES,
    "shader-default-texture": tuple(SHADER_DEFAULT_PIXELS),
    "volume-texture": VOLUME_FRAMES,
    "path-sprite-texture": PATH_MAP_FRAMES,
    "path-material-overrides": PATH_MAP_FRAMES,
    "stylebox": STYLEBOX_FRAMES,
    "visual-shader": SHADER_FRAMES,
}
RENDER_FRAMES = {
    "xr-vrs-metal": XR_RATE_MAP_FRAMES,
    "render-texture": TEXTURE_FRAMES,
    "surface-material": SURFACE_MATERIAL_FRAMES,
    "animation-blank": tuple(ANIMATION_BLANK_PIXELS),
}
CALLBACK_FRAMES = {"compositor-callback": tuple(COMPOSITOR_FRAMES)}
TOOLTIP_PANELS = {"tooltip": TOOLTIP_FRAMES}
HOVER_PANELS = {"control-hover": HOVER_FRAMES}
WORD_PANELS = {"word-hover": WORD_FRAMES}
ALL_FRAMES = {**WORD_PANELS, **HOVER_PANELS, **TOOLTIP_PANELS, **FRAMES, **RENDER_FRAMES, **CALLBACK_FRAMES}
BACKENDS = {"gl_compatibility": "Compatibility", "mobile": "Forward Mobile", "forward_plus": "Forward+"}
THREADS = ("safe", "separate")


def scene_name(case):
    return SCENE if case == "video" else case.replace("-", "_") + "_probe"


def supported(case, method, thread):
    # Only Forward Mobile consumes a native Metal rasterization rate map.
    # The original four-panel manifest covers safe only. The XR suite requires both.
    if case == "xr-vrs-metal":
        return method == "mobile" and thread == "safe"
    if case in {"render-texture", "compositor-callback"}:
        return method != "gl_compatibility"
    return True


def references(directory, *, cases=FRAMES, xr_threads_only=False):
    import dev
    result = {}
    library = sha256(dev.DEPLOYED)
    engine = sha256(dev.ENGINE)
    for method in BACKENDS:
        for thread in THREADS:
            key = method + "-" + thread
            for case, steps in cases.items():
                if xr_threads_only:
                    if case != "xr-vrs-metal" or method != "mobile":
                        continue
                elif not supported(case, method, thread):
                    continue
                folder = directory / key / case
                ref = json.loads((folder / "result.json").read_text())
                runs = ref["runs"]
                images = runs["csharp"]["images"]
                if not (ref["passed"] and ref["case"] == case and ref["renderer"] == method
                        and ref["render_thread"] == thread and ref["kotlin_dylib_sha256"] == library
                        and ref["binary_sha256"]["official_kotlin"] == engine
                        and all(runs[k]["passed"] for k in ("csharp", "kotlin", "official", "official_kotlin"))
                        and set(images) == set(steps) and images == runs["kotlin"]["images"]
                        and all(sha256(folder / lang / (step + ".png")) == images[step]["png"]
                                for lang in ("csharp", "kotlin") for step in steps)):
                    raise ValueError(f"Missing or stale media reference: {folder}")
                if case == "xr-vrs-metal" and not all(
                        xr_threads((folder / (lang + ".log")).read_text(), thread)
                        and measure((folder / (lang + ".log")).read_text())
                        and runs[lang].get("msaa")
                        and xr_msaa((folder / (lang + ".log")).read_text(), folder / lang) == runs[lang]["msaa"]
                        and runs[lang].get("dual_maps")
                        and xr_dual((folder / (lang + ".log")).read_text(), folder / lang) == runs[lang]["dual_maps"]
                        for lang in ("kotlin", "csharp")):
                    raise ValueError(f"Missing XR callback thread evidence: {folder}")
                result.setdefault(case, {})[key] = ref
    return result


def observe(case, reference, variant, method, home, logs, code, observed, output, diagnostics):
    import dev
    shots = logs / variant
    shots.mkdir()
    extra = ("local-0", "local-1", *XR_MSAA_FRAMES) if case == "xr-vrs-metal" else ()
    for step in (*ALL_FRAMES[case], *extra):
        image = home / (step + ".png")
        if image.is_file():
            shutil.copy2(image, shots)
    gl = method == "gl_compatibility"
    device = "opengl_device" if gl else "metal_device"
    result = outcome(code, output + "\n" + diagnostics + "\n" + observed, gpu=True,
                     kotlin=True, case=case, shot_dir=shots, device_key=device,
                     device_prefix="OpenGL API " if gl else "Metal ")
    scene = scene_name(case)
    file = dev.project_user_dir(home) / "probe-result.json"
    verdict = None
    if file.is_file():
        shutil.copy2(file, logs / f"{variant}-probe-result.json")
        verdict = json.loads(file.read_text())
    clean = {"scene": scene, "failures": 0, "platform": "macOS", "arm64": True,
             "callables_balanced": True, "cleanup": dict.fromkeys(dev.CLEANUP_CELLS, 0)}
    runs = reference["runs"]
    matches = (verdict == clean and f"PROBE_REQUEST channel=argv scene={scene}" in output
               and f"PROBE_CLEANUP scene={scene} failures=0" in output
               and "PASSIVE_LAUNCHSERVICES registered=true window=true" in observed
               and result["behavior"] == runs["kotlin"]["behavior"]
               and all(result[field] == runs["csharp"][field] for field in ("frame", "images", device)))
    if case == "xr-vrs-metal":
        try:
            measure(output)
        except ValueError as error:
            print(variant, error)
            matches = False
        result["dual_maps"] = xr_dual(output, shots)
        result["msaa"] = xr_msaa(output, shots)
        matches &= bool(result["msaa"] and result["msaa"] == runs["kotlin"]["msaa"] == runs["csharp"]["msaa"])
        matches &= bool(xr_threads(output, reference["render_thread"]) and result["dual_maps"]
                        and result["dual_maps"] == runs["kotlin"]["dual_maps"] == runs["csharp"]["dual_maps"])
    observation = passive_observation(observed)
    changed = bool(matches and not code and not BAD_OUTPUT.search(output + diagnostics)
                   and observation and observation.groups() != ("true", "true"))
    return {**result, "passed": result["passed"] and matches, "desktop_changed_only": changed}
