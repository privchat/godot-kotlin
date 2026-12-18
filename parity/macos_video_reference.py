#!/usr/bin/env python3
"""Compare Kotlin and .NET rendering in passive Godot macOS windows."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

from csharp_reference import DOTNET, DRIVERS, LOCK, ROOT, SCRIPTS, SOURCE, prefixed, run, unexpected_trace_difference
from metal_stages import measure
from macos_passive import passive_observation, FIXTURES, require_dedicated_desktop, require_passive_observation, PASSIVE, sha256

SCENE = "video_stream_virtuals_probe"
VIDEO_FRAMES = ("frame0", "frame1", "cleared")
COMPATIBLE = {"word-hover", "control-hover", "tooltip", "animation-blank", "surface-material", "viewport-target", "video", "volume-texture",
              "shader-default-texture", "path-sprite-texture", "path-material-overrides", "stylebox", "visual-shader"}
PIXELS = [
    "VIDEO_GPU_READBACK frame=0 matches=true rgba=ff0000ff,00ff00ff",
    "VIDEO_GPU_READBACK frame=1 matches=true rgba=0000ffff,ffffffff",
]
BEHAVIOR_PREFIX = "VIDEO_STREAM_VIRTUALS_"
BAD_OUTPUT = re.compile(r"ERROR:|leaked at exit|Leaked instance|ObjectDB instances (?:were )?leaked", re.I)
SCRIPT_CASES = {
    "xr-vrs-metal": ("xr-vrs-metal", "kotlin_xr_rate_map.kt", "XrRateMapReference.cs"),
    "word-hover": ("word-hover", "kotlin_control_tooltip.kt", "ControlTooltipReference.cs"),
    "control-hover": ("control-hover", "kotlin_control_tooltip.kt", "ControlTooltipReference.cs"),
    "tooltip": ("game-control-tooltip", "kotlin_control_tooltip.kt", "ControlTooltipReference.cs"),
    "stylebox": ("stylebox-draw-rect", "kotlin_style_box.kt", "StyleBoxDrawRectReference.cs"),
    "visual-shader": ("visual-shader-code", "kotlin_visual_shader_code.kt", "VisualShaderCodeReference.cs"),
    "render-texture": ("render-texture-clear", "kotlin_render_texture_clear.kt", "RenderTextureClearReference.cs"),
    "surface-material": ("surface-material-slots", "kotlin_surface_material_slots.kt", "SurfaceMaterialSlotsReference.cs"),
    "volume-texture": ("texture-volume-handoff", "kotlin_volume_slice_handoff.kt", "VolumeSliceHandoffReference.cs"),
    "shader-default-texture": ("shader-default-texture-clear", "kotlin_shader_default_texture_render.kt", "ShaderDefaultTextureRenderReference.cs"),
    "path-sprite-texture": ("path-keyed-sprite-textures", "kotlin_path_keyed_sprite_textures.kt", "PathKeyedSpriteTexturesReference.cs"),
    "path-material-overrides": ("path-keyed-material-overrides", "kotlin_path_keyed_material_overrides.kt", "PathKeyedMaterialOverridesReference.cs"),
    "animation-blank": ("sprite-blank-frames", "kotlin_sprite_blank_frames.kt", "SpriteBlankFramesReference.cs"),
    "viewport-target": ("viewport-render-target", "kotlin_viewport_render_target.kt", "ViewportRenderTargetReference.cs"),
    "compositor-callback": ("compositor-callback", "kotlin_compositor_callback.kt", "CompositorCallbackReference.cs"),
}
COMPOSITOR_FRAMES = {
    step: ("ff0000ff", "ff0000ff") if applied else ("00ff00ff", "0000ffff")
    for step, applied in (("clean", False), ("active", True), ("resolved", True), ("disabled", False),
                          ("enabled", True), ("detached", False))
}
COMPOSITOR_TRACE = ["COMPOSITOR_SHARED configured=true skipped=true thread_ok=true callback_ok=true released=true",
                    "COMPOSITOR_RESULT passed=true"]
BASE_VIEWPORT_PIXELS = {
    "red": ("ff0000ff", "32x24", "ff0000ff"),
    "frozen": ("ff0000ff", "32x24", "ff0000ff"),
    "green": ("00ff00ff", "32x24", "00ff00ff"),
    "resized": ("0000ffff", "48x36", "0000ffff"),
    "retained": ("0000ffff", "48x36", "0000ffff"),
    "cleared": ("00000000", "48x36", "000000ff"),
    "recovered": ("ffff00ff", "48x36", "ffff00ff"),
    "detached": ("ffff00ff", "48x36", "000000ff"),
}
VIEWPORT_PIXELS = {
    **BASE_VIEWPORT_PIXELS,
    "split": ("ffff00ff", "48x36", "ffff00ff", "00ffffff"),
    "independent": ("ff0000ff", "48x36", "ff0000ff", "00ffffff"),
    "switched": ("00ffffff", "40x28", "00ffffff"),
    "retired": ("00ffffff", "40x28", "00ffffff"),
    "hud_only": ("ff00ffff", "40x28", "000000ff", "ff00ffff"),
    "all_off": ("ff00ffff", "40x28", "000000ff"),
}
VIEWPORT_SWITCH = "VIEWPORT_SWITCH independent=true released=true"
VIEWPORT_TRACE = [
    "VIEWPORT_SHARED config=true bound=true stable=true detached=true released=true",
    "VIEWPORT_RESULT passed=true",
]
STYLEBOX_TRACE = ["STYLEBOX_DRAW_RECT dispatched=true positive=true replaced=true restored=true released=true"]
STYLEBOX_FRAMES = ("original", "replaced", "restored", "released")
STYLEBOX_COUNTERS = ("instance_create", "instance_free", "instances_alive", "owned_live", "pending_release")
SHADER_TRACE = ["VISUAL_SHADER_CODE_SHARED ports=true generated=true removed=true released=true",
                "VISUAL_SHADER_CODE_RESULT failures=0"]
SHADER_FRAMES = ("generated", "edited", "removed")
TEXTURE_TRACE = ["RENDER_TEXTURE_CLEAR assigned=true replaced=true cleared=true sibling=true volume=true signaled=true saved=true released=true",
                 "RENDER_TEXTURE_CLEAR_RESULT failures=0"]
TEXTURE_FRAMES = ("assigned", "replaced", "cleared")
XR_ORIGINAL_FRAMES = ("disabled", "wrong-format", "full-rate", "half-rate", "empty", "no-primary")
XR_PUBLICATION_FRAMES = XR_ORIGINAL_FRAMES[:4] + ("after-publication", "recovered") + XR_ORIGINAL_FRAMES[4:]
XR_SWAPS = tuple(f"swap-{index}" for index in range(8))
XR_SINGLE_FRAMES = XR_PUBLICATION_FRAMES[:-2] + XR_SWAPS + XR_PUBLICATION_FRAMES[-2:]
XR_PEERS = tuple(f"peer-{index}" for index in range(8))
XR_PAIR_FRAMES = XR_SINGLE_FRAMES + XR_PEERS + ("survivor",)
XR_STREAM = tuple(f"{lane}-{i}" for i in range(12) for lane in ("stream", "aux"))
XR_RATE_MAP_FRAMES = XR_PAIR_FRAMES + XR_STREAM
XR_MSAA_FRAMES = tuple(f"msaa-{n}-{stage}" for n in (2, 4, 1)
                       for stage in ("off", "full", "half", "empty", "restored"))
XR_PUBLICATION = "XR_VRS_PUBLICATION paired=1 declined_calls=0 queried=true fallback=true"
SURFACE_MATERIAL_FRAMES = ("initial", "assigned", "after-boundary", "fallback", "previous-import", "cleared")
VOLUME_FRAMES = ("uploaded", "declined", "recovered", "cleared")
VOLUME_TRACE = [
    f"TEXTURE_VOLUME_HANDOFF_ROUND round={round_} requested={0 if round_ == 1 else 2} "
    "typed=true artifact=true caller_live=true released=true texture_active=true"
    for round_ in range(3)
] + ["TEXTURE_VOLUME_HANDOFF_END disposed=true", "TEXTURE_VOLUME_HANDOFF_RESULT failures=0"]
SHADER_DEFAULT_TRACE = ["SHADER_DEFAULT_SHARED initial=true assigned=true isolated=true rebound=true reverse=true released=true",
                        "SHADER_DEFAULT_RESULT failures=0"]
SHADER_DEFAULT_PIXELS = {
    "initial": ("ffffffff", "ffffffff"),
    "assigned": ("ff0000ff", "00ff00ff"),
    "cleared_first": ("ffffffff", "00ff00ff"),
    "rebound": ("0000ffff", "00ff00ff"),
    "cleared_second": ("0000ffff", "ffffffff"),
    "released": ("00000000", "00000000"),
}
PATH_MAP_CASES = {
    "path-sprite-texture": ("PATH_KEYED_SPRITE_TEXTURES", "PATH_KEYED_SPRITE_GPU"),
    "path-material-overrides": ("PATH_KEYED_MATERIAL_OVERRIDES", "PATH_KEYED_MATERIAL_GPU"),
}
PATH_MAP_FRAMES = ("initial", "assigned", "declined", "replaced", "cleared")
ANIMATION_BLANK_PIXELS = {
    "sprite_live_before": "0000ffff", "sprite_live_cleared": "00000000",
    "sprite_first": "ff0000ff", "sprite_inserted": "00000000",
    "sprite_cleared": "00000000", "sprite_recovered": "00ff00ff",
    "texture_initial": "00000000", "texture_before": "0000ffff", "texture_cleared": "00000000",
    "texture_neighbor": "0000ffff", "texture_recovered": "00ff00ff",
}
ANIMATION_BLANK_TRACE = [
    "ANIMATION_BLANK_SPRITE inserted=true live=true released=true played=true",
    "ANIMATION_BLANK_TEXTURE isolated=true installed=true released=true",
    "ANIMATION_BLANK_RESULT failures=0",
]
WORD_FRAMES = ("spell", "edited", "scrolled", "rebound", "reset")
HOVER_FRAMES = ("inventory", "parent", "child", "fallback", "title")
TOOLTIP_FRAMES = ("tooltip", "translated", "untranslated", "source", "restored")
TOOLTIP_ENUM = "TOOLTIP_TRANSLATION_ENUM observed=[1, 2, 2, 1, 2] preserved=true"
TOOLTIP_TRACE = [
    "GAME_CONTROL_TOOLTIP_TRANSLATION displayed=true local_point=true stock_only=true disposed=true",
    "GAME_CONTROL_TOOLTIP_WORKFLOW authored=true fallback=true refused=true cancelled=true callbacks=true released=true",
    "GAME_CONTROL_TOOLTIP_RESULT failures=0",
]


def version(engine, expected):
    observed = subprocess.check_output([engine, "--headless", "--version"], text=True).strip()
    if observed != expected:
        raise SystemExit(f"Expected {expected} from {engine}, got {observed!r}")
    return observed


def driver_path(case):
    directory = SCRIPT_CASES[case][0]
    filename = "render.gd" if case in {"shader-default-texture", "animation-blank"} else "probe.gd"
    return ROOT / "parity" / directory / filename


def stage_csharp(project, packages, case):
    for folder in ("scripts", "scene"):
        (project / folder).mkdir(parents=True)
    for name in ("CSharpReference.csproj", "project.godot"):
        shutil.copy2(SOURCE / name, project)
    (project / "NuGet.Config").write_text(
        '<configuration><packageSources><clear />'
        f'<add key="GodotSharp" value="{packages.as_uri()}" />'
        '</packageSources></configuration>\n'
    )
    if case in SCRIPT_CASES:
        _, kotlin, reference = SCRIPT_CASES[case]
        shutil.copy2(SOURCE / "scripts" / reference, project / "scripts")
        if case in {"stylebox", "visual-shader", "compositor-callback", *PATH_MAP_CASES}:
            shutil.copy2(SOURCE / "scripts" / "BuildProfileLifetime.cs", project / "scripts")
        source = driver_path(case).read_text()
        (project / f"{case}-probe.gd").write_text(source.replace(kotlin, reference))
        if case in {"word-hover", "control-hover", "tooltip"}:
            set_tooltip_delay(project)
        return
    source = (DRIVERS / f"{SCENE}.gd").read_text()
    for name in ("kotlin_probe_video_stream", "kotlin_probe_video_playback"):
        csharp = SCRIPTS[name] + ".cs"
        shutil.copy2(SOURCE / "scripts" / csharp, project / "scripts")
        kotlin = f"res://scripts/{name}.kt"
        if source.count(kotlin) != 1:
            raise RuntimeError(f"Expected one shared driver reference to {kotlin}")
        source = source.replace(kotlin, f"res://scripts/{csharp}")
    (project / "scene" / f"{SCENE}.gd").write_text(source)
    shutil.copy2(DRIVERS / f"{SCENE}.tscn", project / "scene")
    result = (DRIVERS / "probe_result.gd").read_text()
    if "KotlinScript.new()" not in result:
        raise RuntimeError("The shared result driver's language-specific cleanup moved")
    (project / "scene/probe_result.gd").write_text(result.replace(
        "KotlinScript.new()", 'ClassDB.instantiate("KotlinScript")'))


def stage_rate_map_fixture(scratch, projects, logs):
    fixture = ROOT / "parity/xr-vrs-metal"
    library = scratch / "libxr_rate_map_fixture.dylib"
    code, _, _ = run(
        ["xcrun", "clang", "-fobjc-arc", "-dynamiclib", "-arch", "arm64", "-Wall", "-Wextra",
         "-Werror", "-Wno-cast-function-type-mismatch", "-I", ROOT / "binding/src/nativeInterop/cinterop",
         "-framework", "Foundation", "-framework", "Metal", fixture / "rate_map.m", "-o", library],
        logs / "metal-fixture-build.log", timeout=90,
    )
    if code:
        raise SystemExit("The Metal rate-map fixture failed to build")
    for project in projects:
        shutil.copy2(library, project)
        shutil.copy2(fixture / "device.gdextension", project)
        (project / ".godot").mkdir(exist_ok=True)
        with (project / ".godot/extension_list.cfg").open("a") as registry:
            registry.write("\nres://device.gdextension\n")
    return sha256(library)


def set_tooltip_delay(project):
    with (project / "project.godot").open("a") as config:
        config.write("\n[gui]\ntimers/tooltip_delay_sec=0.02\n")


def exact_frames(output, directory, prefix, frames):
    traces = prefixed(output, prefix + " ")
    images = {}
    for step, fields in frames.items():
        pattern = rf"{prefix} step={step} {re.escape(fields)} sha256=([a-f0-9]{{64}})"
        image = directory / f"{step}.png"
        matches = [match[1] for trace in traces if (match := re.fullmatch(pattern, trace))]
        if len(matches) == 1 and image.is_file():
            images[step] = {"rgba": matches[0], "png": sha256(image)}
    return traces, images


def xr_msaa(output, directory):
    traces, images = exact_frames(output, directory, "XR_MSAA_FRAME", dict.fromkeys(XR_MSAA_FRAMES, "captured=true"))
    if (len(traces) != len(XR_MSAA_FRAMES) or len(images) != len(traces)
            or prefixed(output, "XR_MSAA ") != [f"XR_MSAA samples={n} passed=true" for n in (2, 4, 1)]):
        return {}
    for n in (2, 4, 1):
        if any(images[f"msaa-{n}-{step}"] != images[f"msaa-{n}-off"] for step in ("full", "empty", "restored")):
            return {}
    return images if len({row["rgba"] for row in images.values()}) == 6 else {}


def script_ownership(output):
    counters = ("instance_create", "instance_free", "instances_alive", "owned_live", "pending_release")
    ledger = prefixed(output, "[godot-kotlin] script counters: ")
    values = dict(re.findall(r"\b(\w+)=(\d+)\b", ledger[0])) if len(ledger) == 1 else {}
    return {key: values.get(key) for key in counters}


def xr_rotations(output):
    rows = prefixed(output, "XR_VRS_SWAP ")
    allocation = re.findall(r"^XR_VRS_THREADS main=\d+ allocate=(\d+) ", output, re.M)
    if len(rows) != len(XR_SWAPS) or len(allocation) != 1:
        return False
    previous = None
    retired = set()
    for index, row in enumerate(rows):
        match = re.fullmatch(rf"XR_VRS_SWAP index={index} density={index % 2} retired={index + 1} "
                             rf"active=(\d+) old=(\d+) thread={allocation[0]} passed=true", row)
        if not match:
            return False
        active, old = map(int, match.groups())
        if not old or old in retired or (previous is not None and previous != old):
            return False
        retired.add(old)
        if not active or active in retired:
            return False
        previous = active
    return True


def xr_pair(output):
    return (prefixed(output, "XR_VRS_PAIR ") == [
                f"XR_VRS_PAIR index={i} peer=" + ("false calls=2" if i == 3 else "true calls=4")
                for i in range(8)]
            and prefixed(output, "XR_VRS_IDLE ") == [f"XR_VRS_IDLE index={i} extra=0" for i in range(8)]
            and prefixed(output, "XR_VRS_SURVIVOR ") == ["XR_VRS_SURVIVOR released=true passed=true"])


def xr_queue(output):
    rows = prefixed(output, "XR_VRS_QUEUE ")
    swaps = re.findall(r"^XR_VRS_SWAP index=7 .*?active=(\d+) old=\d+ thread=(\d+) passed=true$", output, re.M)
    if len(rows) != 12 or len(swaps) != 1:
        return False
    previous, owner = swaps[0]
    retired = set(re.findall(r"^XR_VRS_SWAP .*?old=(\d+)", output, re.M))
    for i, row in enumerate(rows):
        match = re.fullmatch(rf"XR_VRS_QUEUE index={i} active=(\d+) old={previous} live=(\d+) thread={owner}", row)
        if not match or int(match[2]) < 2:
            return False
        retired.add(previous)
        previous = match[1]
        if previous == "0" or previous in retired:
            return False
    return (prefixed(output, "XR_VRS_ASYNC ") == ["XR_VRS_ASYNC images=24 passed=true"]
            and prefixed(output, "XR_VRS_LIVE ") == ["XR_VRS_LIVE remaining=0"])


def xr_dual(output, shots):
    """Reconstruct RGBA from Metal sample geometry, without assuming a tile granularity."""
    rows = prefixed(output, "XR_DUAL_")
    if len(rows) != 6 or rows[:2] != [
            "XR_DUAL_IMPORT same_device=true distinct_queue=true retained=2",
            "XR_DUAL_RETIRED released=true live=2"]:
        return None
    images = {}
    for density in (0, 1):
        match = re.fullmatch(rf"XR_DUAL_GEOMETRY density={density} width=(\d+) boundary=(\d+)", rows[2 + density * 2])
        if not match:
            return None
        width, boundary = map(int, match.groups())
        if density == 0 and (width, boundary) != (320, 224):
            return None
        if density == 1 and not (160 < boundary < 224 and boundary < width < 320):
            return None
        row = "ff0000ff" * boundary + "00ff00ff" * (width - boundary)
        digest = hashlib.sha256((row * 180).encode()).hexdigest()
        image = shots / f"local-{density}.png"
        if (not image.is_file() or rows[3 + density * 2] !=
                f"XR_DUAL_DRAW density={density} bytes={width * 180 * 4} hash={digest}"):
            return None
        images[image.name] = sha256(image)
    return images


def xr_threads(output, thread, *, require_readers=True, require_cancel=True, require_pair=True, require_queue=True):
    if require_queue and not xr_queue(output):
        return False
    if require_pair and not xr_pair(output):
        return False
    if require_cancel and (prefixed(output, "XR_VRS_CANCEL ") != [
            f"XR_VRS_CANCEL phase={phase} before=1 after=0 passed=true" for phase in ("rejected", "published")]
            or prefixed(output, "XR_VRS_WORKER_CANCEL ") != ["XR_VRS_WORKER_CANCEL completed=true"]):
        return False
    if require_readers and prefixed(output, "XR_VRS_READERS ") != ["XR_VRS_READERS isolated=true handoffs=1"]:
        return False
    rows = re.findall(r"^XR_VRS_THREADS main=(\d+) allocate=(\d+) checks=6 release=(\d+) "
                      r"separate=(true|false) passed=true$", output, re.M)
    if len(rows) != 1:
        return False
    main, allocated, released, separate = rows[0]
    return (int(main) > 0 and int(allocated) > 0 and allocated == released
            and (main != allocated) == (thread == "separate") == (separate == "true"))


def outcome(exit_code, output, *, gpu, kotlin, case, shot_dir, device_key, device_prefix, legacy_viewport=False, legacy_xr=False, publication_only=False, timeline=False):
    observation = passive_observation(output)
    device = prefixed(output, device_prefix)
    result = {"exit": exit_code, device_key: device,
              "window_observation": observation[0] if observation else None}
    passive = observation is not None and observation.groups() == ("true", "true")
    clean = exit_code == 0 and not BAD_OUTPUT.search(output) and (not gpu or (passive and device))
    if case == "word-hover":
        behavior = prefixed(output, "WORD_HOVER_RESULT ")
        state = prefixed(output, "WORD_HOVER_EDIT ")
        expected = ["WORD_HOVER_EDIT updated=true stale=false" if gpu else "WORD_HOVER_EDIT updated=false stale=true"]
        frames, images = exact_frames(output, shot_dir, "WORD_HOVER_FRAME", dict.fromkeys(WORD_FRAMES, "captured=true"))
        visible = len(frames) == len(images) == len({v["rgba"] for v in images.values()}) == len(WORD_FRAMES)
        passed = clean and behavior == ["WORD_HOVER_RESULT failures=0"] and state == expected and (visible if gpu else not frames)
        return {**result, "passed": passed, "behavior": behavior, "state": state, "frame": frames, "images": images}
    if case == "control-hover":
        behavior = prefixed(output, "CONTROL_HOVER_RESULT ")
        state = prefixed(output, "CONTROL_HOVER_PARENT ") + prefixed(output, "CONTROL_HOVER_TITLE ")
        expected = ["CONTROL_HOVER_PARENT updated=true stale=false", "CONTROL_HOVER_TITLE cleared=true stale=false"] if gpu else [
            "CONTROL_HOVER_PARENT updated=false stale=true", "CONTROL_HOVER_TITLE cleared=false stale=true"]
        frames, images = exact_frames(output, shot_dir, "CONTROL_HOVER_FRAME", dict.fromkeys(HOVER_FRAMES, "captured=true"))
        visible = len(frames) == len(images) == len({v["rgba"] for v in images.values()}) == len(HOVER_FRAMES)
        passed = clean and behavior == ["CONTROL_HOVER_RESULT failures=0"] and state == expected and (visible if gpu else not frames)
        return {**result, "passed": passed, "behavior": behavior, "state": state, "frame": frames, "images": images}
    if case == "tooltip":
        behavior = prefixed(output, "GAME_CONTROL_TOOLTIP_")
        frame = prefixed(output, "GAME_TOOLTIP_GPU_FRAME ")
        localized = prefixed(output, "GAME_TOOLTIP_GPU_LOCALIZED ")
        language = prefixed(output, "GAME_TOOLTIP_LANGUAGE ")
        enum_trace = prefixed(output, "TOOLTIP_TRANSLATION_ENUM ")
        frames = {tag: shot_dir / f"{tag}.png" for tag in TOOLTIP_FRAMES}
        rendered = (len(frame) == 1 and re.fullmatch(
            r"GAME_TOOLTIP_GPU_FRAME changed=true restored=true size=\(\d+, \d+\) sha256=[a-f0-9]{64}",
            frame[0]) and len(localized) == 1 and re.fullmatch(
            r"GAME_TOOLTIP_GPU_LOCALIZED translated=[a-f0-9]{64} untranslated=[a-f0-9]{64}", localized[0])
            and len(language) == 1 and re.fullmatch(
                r"GAME_TOOLTIP_LANGUAGE source=[a-f0-9]{64} restored=[a-f0-9]{64}", language[0])
            and all(path.is_file() for path in frames.values()))
        images = {}
        if rendered:
            hashes = re.findall(r"=([a-f0-9]{64})", " ".join(frame + localized + language))
            images = {tag: {"png": sha256(frames[tag]), "rgba": digest}
                      for tag, digest in zip(TOOLTIP_FRAMES, hashes, strict=True)}
            rendered = (images["translated"] == images["restored"]
                        and images["translated"]["rgba"] != images["source"]["rgba"])
        passed = bool(clean and behavior == TOOLTIP_TRACE and (not gpu or rendered)
                      and enum_trace == ([TOOLTIP_ENUM] if kotlin else []))
        return {**result, "passed": passed, "behavior": behavior, "frame": frame,
                "localized": localized, "enum_trace": enum_trace, "images": images,
                "frame_png_sha256": {tag: sha256(path) for tag, path in frames.items()} if rendered else None}
    if case == "stylebox":
        behavior = prefixed(output, "STYLEBOX_DRAW_RECT ")
        fields = {step: f"matches=true counts=[{count}, {count}]"
                  for step, count in zip(STYLEBOX_FRAMES, (16, 8, 16, 0))}
        frames, digests = exact_frames(output, shot_dir, "STYLEBOX_DRAW_RECT_METAL", fields)
        rendered = (len(frames) == len(digests) == len(STYLEBOX_FRAMES)
                    and digests["original"] == digests["restored"]
                    and len({row["rgba"] for row in digests.values()}) == 3)
        ledger = prefixed(output, "[godot-kotlin] script counters: ")
        counters = dict(re.findall(r"\b(\w+)=(\d+)\b", ledger[0])) if len(ledger) == 1 else {}
        lifetime = [counters.get(key) for key in STYLEBOX_COUNTERS] == ["2", "2", "0", "0", "0"]
        passed = bool(clean and behavior == STYLEBOX_TRACE and (rendered if gpu else not frames)
                      and (not kotlin or lifetime))
        return {**result, "passed": passed, "behavior": behavior, "frame": frames, "images": digests,
                "kotlin_ledger": {key: counters.get(key) for key in STYLEBOX_COUNTERS} if kotlin else None}
    if case == "visual-shader":
        behavior = prefixed(output, "VISUAL_SHADER_CODE_SHARED ") + prefixed(output, "VISUAL_SHADER_CODE_RESULT ")
        fields = {step: f"alpha={alpha} matches=true" for step, alpha in zip(SHADER_FRAMES, (96, 64, 255))}
        frames, digests = exact_frames(output, shot_dir, "VISUAL_SHADER_CODE_GPU", fields)
        rendered = (len(frames) == len(digests) == len(SHADER_FRAMES)
                    and len({row["rgba"] for row in digests.values()}) == len(SHADER_FRAMES))
        passed = bool(clean and behavior == SHADER_TRACE and (rendered if gpu else not frames))
        return {**result, "passed": passed, "behavior": behavior, "frame": frames, "images": digests}
    if case == "render-texture":
        behavior = prefixed(output, "RENDER_TEXTURE_CLEAR ") + prefixed(output, "RENDER_TEXTURE_CLEAR_RESULT ")
        native = prefixed(output, "RENDER_TEXTURE_CLEAR_NATIVE ")
        fields = {step: f"material={material} decal={decal} emission=magenta matches=true" for step, material, decal in
                  (("assigned", "red", "red"), ("replaced", "blue", "blue"), ("cleared", "white", "green"))}
        frames, digests = exact_frames(output, shot_dir, "RENDER_TEXTURE_CLEAR_GPU", fields)
        rendered = (len(frames) == len(digests) == len(TEXTURE_FRAMES)
                    and len({row["rgba"] for row in digests.values()}) == len(TEXTURE_FRAMES))
        refused = native == (["RENDER_TEXTURE_CLEAR_NATIVE refused=true intact=true"] if kotlin else [])
        passed = bool(clean and behavior == TEXTURE_TRACE and refused and (rendered if gpu else not frames))
        return {**result, "passed": passed, "behavior": behavior, "native": native, "frame": frames, "images": digests}
    if case == "xr-vrs-metal":
        behavior = prefixed(output, "XR_VRS_RESULT ")
        paired = bool(prefixed(output, "XR_VRS_PAIR "))
        streamed = bool(prefixed(output, "XR_VRS_QUEUE "))
        steps = XR_PAIR_FRAMES if paired else XR_SINGLE_FRAMES
        if streamed:
            steps = XR_RATE_MAP_FRAMES
        steps = XR_ORIGINAL_FRAMES if legacy_xr else (XR_PUBLICATION_FRAMES if publication_only else steps)
        frames, images = exact_frames(output, shot_dir, "XR_VRS_FRAME", dict.fromkeys(steps, "captured=true"))
        rendered = (len(frames) == len(images) == len(steps)
                    and (legacy_xr or prefixed(output, "XR_VRS_PUBLICATION ") == [XR_PUBLICATION])
                    and (legacy_xr or publication_only or xr_rotations(output))
                    and all(images[step] == images["half-rate" if step in ("recovered", *XR_SWAPS[1::2]) else "disabled"]
                            for step in steps if step != "half-rate" and step not in XR_PEERS and step not in XR_STREAM)
                    and (not streamed or (xr_queue(output)
                         and all(images[f"{lane}-{i}"] == images[f"{lane}-{i % 2}"]
                                 for lane in ("stream", "aux") for i in range(12))))
                    and (not paired or (xr_pair(output)
                         and len({images[key]["rgba"] for key in ("disabled", "half-rate", "peer-0", "peer-1")}) == 4
                         and all(images[key] == images["peer-1" if i in (1, 5, 7) else "peer-0"]
                                 for i, key in enumerate(XR_PEERS))))
                    and images["half-rate"] != images["disabled"]
                    and prefixed(output, "XR_VRS_RENDER ") == ["XR_VRS_RENDER actual_map=true"])
        unchanged_desktop = observation is not None and observation.groups() == ("true", "true")
        headless = not frames and prefixed(output, "XR_VRS_HEADLESS ") == ["XR_VRS_HEADLESS no_dispatch=true"]
        bound_warnings = output.count("Deleted a texture while it was bound.")
        passed = bool(clean and behavior == ["XR_VRS_RESULT failures=0"] and bound_warnings == 0
                      and (rendered and unchanged_desktop if gpu else headless))
        return {**result, "passed": passed, "behavior": behavior, "frame": frames, "images": images,
                "bound_attachment_warnings": bound_warnings}
    if case == "surface-material":
        behavior = prefixed(output, "SURFACE_MATERIAL_SLOTS ") + prefixed(output, "SURFACE_MATERIAL_SLOTS_RESULT ")
        native = prefixed(output, "SURFACE_MATERIAL_SLOTS_NATIVE ")
        expected = ["SURFACE_MATERIAL_SLOTS set=true fallback=true cleared=true rebuilt=true "
                    "preserved=true signaled=true saved=true released=true", "SURFACE_MATERIAL_SLOTS_RESULT failures=0"]
        frames, images = exact_frames(output, shot_dir, "SURFACE_MATERIAL_GPU",
                                      dict.fromkeys(SURFACE_MATERIAL_FRAMES, "matches=true"))
        rendered = (len(frames) == len(images) == len(SURFACE_MATERIAL_FRAMES)
                    and images["assigned"] == images["after-boundary"]
                    and len({image["rgba"] for image in images.values()}) == len(SURFACE_MATERIAL_FRAMES) - 1)
        no_wrap = native == (["SURFACE_MATERIAL_SLOTS_NATIVE refused=true intact=true"] if kotlin else [])
        unchanged_desktop = observation is not None and observation.groups() == ("true", "true")
        passed = bool(clean and behavior == expected and no_wrap
                      and (rendered and unchanged_desktop if gpu else not frames))
        return {**result, "passed": passed, "behavior": behavior, "native": native, "frame": frames, "images": images}
    if case == "volume-texture":
        behavior = prefixed(output, "TEXTURE_VOLUME_HANDOFF_")
        fields = {step: f"left={left} right={right} matches=true" for step, left, right in
                  (("uploaded", "ff0000ff", "00ff00ff"), ("declined", "ff0000ff", "00ff00ff"),
                   ("recovered", "00ff00ff", "ff0000ff"), ("cleared", "00000000", "00000000"))}
        frames, images = exact_frames(output, shot_dir, "TEXTURE_VOLUME_GPU", fields)
        lifetime = prefixed(output, "TEXTURE_VOLUME_GPU_LIFETIME ") + prefixed(output, "TEXTURE_VOLUME_GPU_RELEASED ")
        expected_lifetime = [
            f"TEXTURE_VOLUME_GPU_LIFETIME step={step} retained=true previous_ok=true"
            for step in VOLUME_FRAMES[:-1]
        ] + ["TEXTURE_VOLUME_GPU_RELEASED source=true uploaded=true"]
        rendered = (len(frames) == len(images) == len(VOLUME_FRAMES) and images["uploaded"] == images["declined"]
                    and len({row["rgba"] for row in images.values()}) == 3 and lifetime == expected_lifetime)
        passed = bool(clean and behavior == VOLUME_TRACE and (rendered if gpu else not frames and not lifetime))
        return {**result, "passed": passed, "behavior": behavior, "frame": frames, "lifetime": lifetime, "images": images}
    if case == "shader-default-texture":
        behavior = prefixed(output, "SHADER_DEFAULT_SHARED ") + prefixed(output, "SHADER_DEFAULT_RESULT ")
        fields = {step: f"left={left} right={right} matches=true"
                  for step, (left, right) in SHADER_DEFAULT_PIXELS.items()}
        frames, images = exact_frames(output, shot_dir, "SHADER_DEFAULT_GPU", fields)
        rendered = len(frames) == len(images) == len({row["rgba"] for row in images.values()}) == len(fields)
        passed = bool(clean and behavior == SHADER_DEFAULT_TRACE and (rendered if gpu else not frames))
        return {**result, "passed": passed, "behavior": behavior, "frame": frames, "images": images}
    if case in PATH_MAP_CASES:
        prefix, frame_prefix = PATH_MAP_CASES[case]
        behavior = prefixed(output, f"{prefix}_SHARED ") + prefixed(output, f"{prefix}_RESULT ")
        expected = [f"{prefix}_SHARED defaults=true methods=true detached=true retained=true "
                    "applied=true refused=true released=true text=true binary=true cleared=true cleanup=true",
                    f"{prefix}_RESULT failures=0"]
        strict = prefixed(output, f"{prefix}_KOTLIN ")
        frames, images = exact_frames(output, shot_dir, frame_prefix, dict.fromkeys(PATH_MAP_FRAMES, "matches=true"))
        rendered = (len(frames) == len(images) == len(PATH_MAP_FRAMES)
                    and images["assigned"] == images["declined"] and images["initial"] == images["cleared"]
                    and len({row["rgba"] for row in images.values()}) == 3)
        atomic = strict == ([f"{prefix}_KOTLIN malformed_atomic=true"] if kotlin else [])
        passed = bool(clean and behavior == expected and atomic and (rendered if gpu else not frames))
        return {**result, "passed": passed, "behavior": behavior, "strict": strict, "frame": frames, "images": images}
    if case == "animation-blank":
        behavior = prefixed(output, "ANIMATION_BLANK_SPRITE ") + prefixed(output, "ANIMATION_BLANK_TEXTURE ") \
            + prefixed(output, "ANIMATION_BLANK_RESULT ")
        fields = {step: f"center={color} matches=true" for step, color in ANIMATION_BLANK_PIXELS.items()}
        frames, images = exact_frames(output, shot_dir, "ANIMATION_BLANK_GPU", fields)
        rendered = len(frames) == len(images) == len(fields)
        passed = bool(clean and behavior == ANIMATION_BLANK_TRACE and (rendered if gpu else not frames))
        return {**result, "passed": passed, "behavior": behavior, "frame": frames, "images": images}
    if case == "viewport-target":
        behavior = prefixed(output, "VIEWPORT_SHARED ") + prefixed(output, "VIEWPORT_RESULT ")
        specs = BASE_VIEWPORT_PIXELS if legacy_viewport else VIEWPORT_PIXELS
        fields = {step: f"target={target} size={size} left={left} right={right[0] if right else left} matches=true"
                  for step, (target, size, left, *right) in specs.items()}
        frames, images = exact_frames(output, shot_dir, "VIEWPORT_GPU", fields)
        rendered = (len(frames) == len(images) == len(fields)
                    and images["red"] == images["frozen"]
                    and images["resized"] == images["retained"]
                    and images["cleared"] == images["detached"]
                    and (legacy_viewport or (images["switched"] == images["retired"]
                                             and images["all_off"] == images["detached"]))
                    and len({row["rgba"] for row in images.values()}) == (5 if legacy_viewport else 9))
        ownership = script_ownership(output) if kotlin else None
        lifetime = not kotlin or list(ownership.values()) == ["1", "1", "0", "0", "0"]
        switched = prefixed(output, "VIEWPORT_SWITCH ") == ([] if legacy_viewport else [VIEWPORT_SWITCH])
        passed = bool(clean and switched and behavior == VIEWPORT_TRACE and lifetime and (rendered if gpu else not frames))
        return {**result, "passed": passed, "behavior": behavior, "frame": frames, "images": images,
                "kotlin_ledger": ownership}
    if case == "compositor-callback":
        behavior = prefixed(output, "COMPOSITOR_SHARED ") + prefixed(output, "COMPOSITOR_RESULT ")
        fields = {step: f"center={center} corner={corner} matches=true"
                  for step, (center, corner) in COMPOSITOR_FRAMES.items()}
        frames, images = exact_frames(output, shot_dir, "COMPOSITOR_GPU", fields)
        rendered = (len(frames) == len(images) == len(fields)
                    and images["clean"] == images["disabled"] == images["detached"]
                    and images["active"] == images["resolved"] == images["enabled"]
                    and images["active"] != images["clean"])
        ownership = script_ownership(output) if kotlin else None
        lifetime = not kotlin or list(ownership.values()) == ["1", "1", "0", "0", "0"]
        passed = bool(clean and behavior == COMPOSITOR_TRACE and lifetime and (rendered if gpu else not frames))
        return {**result, "passed": passed, "behavior": behavior, "frame": frames, "images": images,
                "kotlin_ledger": ownership}
    behavior = prefixed(output, BEHAVIOR_PREFIX)
    pixels = prefixed(output, "VIDEO_GPU_READBACK ")
    blank = prefixed(output, "VIDEO_GPU_CLEAR ")
    frames, images = exact_frames(output, shot_dir, "VIDEO_GPU_FRAME", dict.fromkeys(VIDEO_FRAMES, "matches=true"))
    if timeline:
        from video_canvas import PHASES
        frames, images = exact_frames(output, shot_dir, "VIDEO_GPU_FRAME", dict.fromkeys((*VIDEO_FRAMES, *PHASES), "matches=true"))
        rendered = len(frames) == len(images) == len(VIDEO_FRAMES) + len(PHASES)
    else:
        rendered = len(frames) == len(images) == len({row["rgba"] for row in images.values()}) == len(VIDEO_FRAMES)
    passed = (clean and behavior.count("VIDEO_STREAM_VIRTUALS_RESULT failures=0") == 1
              and (rendered and pixels == PIXELS and blank == ["VIDEO_GPU_CLEAR blank=true"] if gpu else not frames and not pixels and not blank)
              and (not kotlin or f"PROBE_CLEANUP scene={SCENE} failures=0" in output))
    return {**result, "passed": bool(passed), "behavior": behavior, "pixels": pixels, "blank": blank, "frame": frames, "images": images}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", type=Path, required=True, help="passive ordinary Godot executable")
    parser.add_argument("--mono-engine", type=Path, required=True, help="passive .NET Godot executable")
    parser.add_argument("--official-mono-app", type=Path, required=True)
    parser.add_argument("--logs", type=Path, required=True)
    parser.add_argument("--case", choices=("video", *SCRIPT_CASES), default="video")
    parser.add_argument("--renderer", choices=("mobile", "forward_plus", "gl_compatibility"), default="mobile")
    parser.add_argument("--render-thread", choices=("safe", "separate"), default="safe")
    parser.add_argument("--video-timeline", action="store_true")
    parser.add_argument("--video-file", action="store_true", help="Include the timeline and decoded Theora frames")
    args = parser.parse_args()
    args.video_timeline |= args.video_file
    if args.video_timeline and (args.case != "video" or args.renderer == "gl_compatibility"):
        parser.error("--video-timeline requires the Metal video case")
    require_dedicated_desktop()
    if args.case == "xr-vrs-metal" and args.renderer != "mobile":
        parser.error("The XR Metal rate-map route uses Forward Mobile")
    opengl = args.renderer == "gl_compatibility"
    if opengl and args.case not in COMPATIBLE:
        parser.error(f"OpenGL is not supported for {args.case}")
    driver, device_key, device_prefix = ("opengl3", "opengl_device", "OpenGL API ") if opengl else (
        "metal", "metal_device", "Metal ")
    logs = args.logs.resolve()
    logs.mkdir(parents=True, exist_ok=True)
    kotlin_engine = args.engine.resolve(strict=True)
    mono_engine = args.mono_engine.resolve(strict=True)
    official_app = args.official_mono_app.resolve(strict=True)
    official = official_app / "Contents/MacOS/Godot"
    official_kotlin = ROOT / "tools/Godot.app/Contents/MacOS/Godot"
    release = LOCK["godot_release"].replace("-", ".")
    commit = LOCK["engine_commit"][:9]
    versions = {
        "kotlin": version(kotlin_engine, f"{release}.kotlin_passive.{commit}"),
        "csharp": version(mono_engine, f"{release}.mono.kotlin_passive.{commit}"),
        "official": version(official, f"{release}.mono.official.{commit}"),
    }
    versions["official_kotlin"] = version(official_kotlin, f"{release}.official.{commit}")
    for engine in (kotlin_engine, mono_engine):
        image = engine.read_bytes()
        if PASSIVE.encode() not in image or (
                args.case in {"word-hover", "control-hover", "tooltip", "viewport-target", "compositor-callback"} and b"GODOT_KOTLIN_PASSIVE_POINTER" not in image):
            parser.error(f"{engine} lacks the required passive window/input support")
    signature, _, _ = run(["codesign", "--verify", "--deep", "--strict", official_app], logs / "official-signature.log")
    if signature != 0:
        raise SystemExit("The official Godot .NET bundle failed signature verification")
    image_cases = {"word-hover", "control-hover", "tooltip", "video", "xr-vrs-metal", "stylebox", "visual-shader", "render-texture", "surface-material", "volume-texture", "shader-default-texture",
                   "animation-blank", "viewport-target", "compositor-callback", *PATH_MAP_CASES}
    if args.case in image_cases:
        signature, _, _ = run(["codesign", "--verify", "--deep", "--strict", official_kotlin.parents[2]],
                              logs / "official-kotlin-signature.log")
        if signature != 0:
            raise SystemExit("The official ordinary Godot bundle failed signature verification")
    with tempfile.TemporaryDirectory(prefix="godot-metal-reference-") as path:
        scratch = Path(path)
        watcher = scratch / "watch"
        subprocess.run(["xcrun", "swiftc", "-module-cache-path", scratch / "swift-cache",
                        FIXTURES / "watch.swift", "-o", watcher], check=True)
        home = scratch / "home"
        home.mkdir()
        env = dict(os.environ, HOME=str(home), DOTNET_CLI_HOME=str(home), DOTNET_ROOT=str(DOTNET.parent),
                   DOTNET_CLI_TELEMETRY_OPTOUT="1", DOTNET_NOLOGO="1",
                   DOTNET_GENERATE_ASPNET_CERTIFICATE="false",
                   NUGET_PACKAGES=str(scratch / "packages"), **{PASSIVE: "1"})
        env.pop("GODOT_KOTLIN_PROBE", None)
        env.pop("GODOT_KOTLIN_MANUAL_LOADER", None)
        kotlin = scratch / "kotlin"
        subprocess.run(["cp", "-cR", ROOT / "test-project", kotlin], check=True)
        binding_sha = sha256(kotlin / "addons/godot-kotlin/bin/debug/libgodot_kotlin_binding.dylib")
        if args.case in SCRIPT_CASES:
            shutil.copy2(driver_path(args.case), kotlin / f"{args.case}-probe.gd")
            if args.case in {"word-hover", "control-hover", "tooltip"}:
                set_tooltip_delay(kotlin)
        csharp = scratch / "csharp"
        resources = official_app / "Contents/Resources/GodotSharp"
        stage_csharp(csharp, resources / "Tools/nupkgs", args.case)
        if args.video_file:
            from video_canvas import CLIP
            clip_sha = sha256(CLIP)
            for project in (kotlin, csharp):
                if sha256(Path(shutil.copy2(CLIP, project))) != clip_sha:
                    raise ValueError("Theora fixture changed while staging")
        metal_fixture_sha = stage_rate_map_fixture(scratch, (kotlin, csharp), logs) if args.case == "xr-vrs-metal" else None
        exit_code, _, _ = run([DOTNET, "build"], logs / "managed-build.log", cwd=csharp, env=env, timeout=120)
        if exit_code:
            raise SystemExit(f"The {args.case} reference failed to build")
        passive_app = scratch / "Passive.app" / "Contents"
        (passive_app / "MacOS").mkdir(parents=True)
        (passive_app / "Resources").mkdir()
        (passive_app / "Resources/GodotSharp").symlink_to(resources, target_is_directory=True)
        passive_mono = passive_app / "MacOS/Godot"
        shutil.copy2(mono_engine, passive_mono)
        test_args = ([f"res://scene/{SCENE}.tscn"] if args.case == "video"
                     else ["--script", f"res://{args.case}-probe.gd"])
        common = ["--disable-crash-handler", "--audio-driver", "Dummy", "--quit-after", "2400", *test_args]
        if args.case == "animation-blank" or args.video_file:
            common.extend(("--fixed-fps", "60"))
        commands = {
            "official": [official, "--headless", "--path", csharp, *common],
            "csharp": [watcher, "50", passive_mono, "--path", csharp],
            "kotlin": [watcher, "50", kotlin_engine, "--path", kotlin],
        }
        commands["official_kotlin"] = [official_kotlin, "--headless", "--path", kotlin, *common]
        resolution = "320x180" if args.case == "tooltip" else "960x540"
        gpu = ["--rendering-method", args.renderer, "--rendering-driver", driver, "--max-fps", "60",
               "--resolution", resolution, "--render-thread", args.render_thread,
               *common, "--", "--require-opengl" if opengl else "--require-rendering-device"]
        if args.case in {"control-hover", "word-hover"}:
            for command in (commands["official"], commands["official_kotlin"]):
                command.extend(("--", "--expect-stale"))
        if args.case == "visual-shader":
            gpu.append("--shared")
            for command in (commands["official"], commands["official_kotlin"]):
                command.extend(("--", "--shared"))
        if args.video_timeline:
            gpu.append("--video-timeline")
            if args.video_file:
                commands["official"].extend(("--", "--video-file"))
                gpu.append("--video-file")
        commands["csharp"].extend(gpu)
        commands["kotlin"].extend(gpu)
        if args.case in PATH_MAP_CASES:
            commands["official"].extend(("--", "--shared"))
            commands["csharp"].append("--shared")
        if args.case in {"xr-vrs-metal", "compositor-callback"} and args.render_thread == "separate":
            commands["csharp"].append("--separate")
            commands["kotlin"].append("--separate")
        if args.case == "video":
            commands["kotlin"].append(f"--probe={SCENE}")
            commands["official_kotlin"].extend(("--", f"--probe={SCENE}"))
            if args.video_file:
                commands["official_kotlin"].append("--video-file")
        results = {}
        for name, command in commands.items():
            rendered = name in {"csharp", "kotlin"}
            shot_dir = logs / name
            shot_dir.mkdir(exist_ok=not args.video_timeline)
            trial_env = dict(env, GODOT_KOTLIN_PASSIVE_POINTER=str(int(
                             args.case in {"word-hover", "control-hover", "tooltip", "viewport-target", "compositor-callback"} and rendered)),
                             GODOT_KOTLIN_SHOT_DIR=str(shot_dir))
            for tag in (*VIDEO_FRAMES, *WORD_FRAMES, *HOVER_FRAMES, *TOOLTIP_FRAMES, *STYLEBOX_FRAMES, *SHADER_FRAMES, *TEXTURE_FRAMES, *VOLUME_FRAMES,
                        *SHADER_DEFAULT_PIXELS, *PATH_MAP_FRAMES, *ANIMATION_BLANK_PIXELS, *SURFACE_MATERIAL_FRAMES,
                        *XR_RATE_MAP_FRAMES, *XR_MSAA_FRAMES, *VIEWPORT_PIXELS, *COMPOSITOR_FRAMES):
                (shot_dir / f"{tag}.png").unlink(missing_ok=True)
            log = logs / f"{name}.log"
            extended = rendered and trial_env.get("GODOT_KOTLIN_LONG_QUIET") == "1"
            code, output, _ = run(command, log, env=trial_env, timeout=250 if extended else 100)
            if rendered:
                require_passive_observation(output, name, code)
            results[name] = outcome(code, output, gpu=rendered, kotlin=name in {"kotlin", "official_kotlin"},
                                    case=args.case, shot_dir=shot_dir, device_key=device_key, device_prefix=device_prefix,
                                    timeline=args.video_timeline and rendered)
            if args.video_file:
                from video_canvas import clip_events
                results[name]["clip_events"] = clip_events(output)
            if rendered and args.video_timeline:
                from video_canvas import verify_video
                results[name]["timeline"] = verify_video(shot_dir, output, args.renderer, args.render_thread,
                                                         managed=name == "csharp", native=True, file_clip=args.video_file,
                                                         presentation=args.video_file, holds=args.video_file)
    if args.case == "xr-vrs-metal":
        for language in ("kotlin", "csharp"):
            text = (logs / (language + ".log")).read_text()
            try:
                measure(text)
            except ValueError as error:
                print(language, error)
                results[language]["passed"] = False
            images = xr_dual(text, logs / language)
            results[language]["dual_maps"] = images
            results[language]["msaa"] = xr_msaa(text, logs / language)
            results[language]["passed"] &= bool(results[language]["msaa"])
            results[language]["passed"] &= bool(images and xr_threads(text, args.render_thread))
        results["kotlin"]["passed"] &= results["kotlin"]["msaa"] == results["csharp"]["msaa"]
        results["kotlin"]["passed"] &= results["kotlin"]["dual_maps"] == results["csharp"]["dual_maps"]
    difference = unexpected_trace_difference(SCENE if args.case == "video" else args.case,
                                             results["csharp"]["behavior"], results["kotlin"]["behavior"])
    official_behavior_matches = results["official"]["behavior"] == results["csharp"]["behavior"]
    renderer_label = {"mobile": "Forward Mobile", "forward_plus": "Forward+", "gl_compatibility": "Compatibility"}[args.renderer]
    device_matches = results["csharp"][device_key] == results["kotlin"][device_key]
    device_matches = device_matches and any(renderer_label in row for row in results["kotlin"][device_key])
    frame_matches = args.case != "tooltip" or all(
        results["csharp"][key] == results["kotlin"][key] for key in ("frame", "localized", "frame_png_sha256"))
    if args.case in image_cases:
        official_behavior_matches &= results["official_kotlin"]["behavior"] == results["kotlin"]["behavior"]
        frame_matches = results["csharp"]["images"] == results["kotlin"]["images"]
    if args.video_timeline:
        frame_matches &= all(results["csharp"]["timeline"][k] == results["kotlin"]["timeline"][k]
                             for k in ("frames", "trace"))
    if args.video_file:
        official_behavior_matches &= all(r["clip_events"] == results["official"]["clip_events"] for r in results.values())
    passed = (all(result["passed"] for result in results.values()) and difference is None
              and official_behavior_matches and device_matches and frame_matches)
    binaries = {"official": official, "csharp": mono_engine, "kotlin": kotlin_engine}
    if "official_kotlin" in results:
        binaries["official_kotlin"] = official_kotlin
    report = {"passed": passed, "kotlin_dylib_sha256": binding_sha, "case": args.case, "renderer": args.renderer, "render_thread": args.render_thread, "versions": versions,
        "binary_sha256": {key: sha256(path) for key, path in binaries.items()},
        "runs": results, "unexpected_behavior_difference": difference,
        "official_behavior_matches": official_behavior_matches, f"{device_key}_matches": device_matches,
        "tooltip_frame_matches": frame_matches if args.case == "tooltip" else None,
              "video_frame_matches": frame_matches if args.case == "video" else None,
              "stylebox_frame_matches": frame_matches if args.case == "stylebox" else None,
              "visual_shader_frame_matches": frame_matches if args.case == "visual-shader" else None,
              "render_texture_frame_matches": frame_matches if args.case == "render-texture" else None,
              "volume_texture_frame_matches": frame_matches if args.case == "volume-texture" else None,
              "shader_default_texture_frame_matches": frame_matches if args.case == "shader-default-texture" else None,
              "path_sprite_texture_frame_matches": frame_matches if args.case == "path-sprite-texture" else None,
              "path_material_overrides_frame_matches": frame_matches if args.case == "path-material-overrides" else None,
              "surface_material_frame_matches": frame_matches if args.case == "surface-material" else None,
              "animation_blank_frame_matches": frame_matches if args.case == "animation-blank" else None,
              "viewport_target_frame_matches": frame_matches if args.case == "viewport-target" else None,
              "compositor_callback_frame_matches": frame_matches if args.case == "compositor-callback" else None}
    if args.video_file:
        report["clip_sha256"] = clip_sha
    if args.case == "xr-vrs-metal":
        report["xr_rate_map_frame_matches"] = frame_matches
        report["metal_fixture_sha256"] = metal_fixture_sha
    (logs / "result.json").write_text(json.dumps(report, indent=2) + "\n")
    for name, result in results.items():
        print(f"{name}: {'passed' if result['passed'] else 'failed'} ({result['exit']})")
    return int(not passed)


if __name__ == "__main__":
    raise SystemExit(main())
