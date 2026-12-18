"""Compare scheduled playback, pause and clearing with C# on offscreen Metal."""
import hashlib
import os
from pathlib import Path
import shutil

from PIL import Image

from macos_video_reference import DOTNET, LOCK, SCENE, run, sha256, stage_csharp, version

CLIP = Path(__file__).with_name("theora") / "phases.ogv"
PHASES = ("pause1", "pause2", "pause3", "resume", "finish", "hold", "empty")


def verify_video(out, output, method, thread, managed=False, *, native=False, file_clip=False, presentation=False, holds=False):
    required = ["VIDEO_STREAM_VIRTUALS_UPDATES updates=2 zero_delta=true finished=1",
                "VIDEO_STREAM_VIRTUALS_SCHEDULED plays=1 updates=3 first_zero=true later_positive=true finished=1",
                "VIDEO_STREAM_VIRTUALS_RESULT failures=0"]
    behavior = [s for s in output.splitlines() if s.startswith("VIDEO_STREAM_VIRTUALS_")]
    if len(behavior) != 4 or behavior[1] not in (["VIDEO_STREAM_VIRTUALS_RELEASE immediate=true"] +
            (["VIDEO_STREAM_VIRTUALS_RELEASE immediate=false"] if managed else [])) or behavior[:1] + behavior[2:] != required:
        raise ValueError(behavior)
    if ((not native and ("HEADLESS_LOCAL_METAL device=" not in output or "OFFSCREEN_CANVAS method= " + method not in output))
            or [s for s in output.splitlines() if s.startswith("CANVAS_RENDER_MAIN=")] !=
               ["CANVAS_RENDER_MAIN=" + str(thread == "safe").lower()]):
        raise ValueError("renderer mismatch")
    trace, frames = [], {}
    for phase, updates in zip(PHASES, (1, 1, 1, 2, 3, 3, 3), strict=True):
        trace.append(f"VIDEO_TIMELINE {phase} updates={updates} finished={int(updates == 3)} pixels=true attached=true")
    if trace != [s for s in output.splitlines() if s.startswith("VIDEO_TIMELINE ")]:
        raise ValueError("timeline mismatch")
    red, green, blue, white, clear = (bytes.fromhex(s) for s in ("ff0000ff", "00ff00ff", "0000ffff", "ffffffff", "00000000"))
    expected = {"frame0": (red * 4 + green * 4) * 8, "frame1": (blue * 4 + white * 4) * 8, "cleared": clear * 64}
    for name in PHASES:
        expected[name] = red * 91 if name.startswith("pause") else clear * 91 if name == "empty" else (blue * 6 + green * 7) * 7
    if len([s for s in output.splitlines() if s.startswith("VIDEO_GPU_FRAME ")]) != len(expected):
        raise ValueError("unexpected frame count")
    for name, data in expected.items():
        path = out / (name + ".png")
        with Image.open(path) as image:
            if image.size != ((13, 7) if name in PHASES else (8, 8)) or image.convert("RGBA").tobytes() != data:
                raise ValueError(str(path))
        frames[name] = sha256(path)
        digest = hashlib.sha256(data).hexdigest()
        if output.splitlines().count(f"VIDEO_GPU_FRAME step={name} matches=true sha256={digest}") != 1:
            raise ValueError("frame marker " + name)
    if file_clip:
        trace.extend(check_clip(out, output, frames))
    if presentation:
        trace.extend(check_presentation(out, output, frames, native, holds=holds))
    return dict(trace=trace, frames=frames, passed=True, release=behavior[1])


def check_presentation(out, output, frames, native, *, holds=False):
    steps = ("present0", "present1", "present2", "present_clear")
    if holds:
        steps = [name + suffix for name in steps[:3] for suffix in ("", "_hold0", "_hold1", "_hold2")] + [steps[-1]]
    expected = [f"VIDEO_PRESENT step={step} root={str(native).lower()}" for step in steps]
    if [s for s in output.splitlines() if s.startswith("VIDEO_PRESENT ")] != expected:
        raise ValueError("presentation target or sequence")
    for index, step in enumerate(steps):
        i = index // 4 if holds else index
        frame = Image.new("RGBA", (960, 540), "red")
        if i < 3:
            frame.paste("black", (320, 190, 640, 350))
            frame.paste("white", ((320, 190, 480, 350), (480, 190, 640, 350), (320, 190, 640, 270))[i])
        frame.paste("lime", (400, 330, 560, 370))
        path = out / (step + ".png")
        with Image.open(path) as shot:
            if shot.size != frame.size or shot.convert("RGBA").tobytes() != frame.tobytes():
                raise ValueError("presentation pixels " + step)
        frames[step] = sha256(path)
    return expected


def check_clip(out, output, frames):
    rows = [line for line in output.splitlines() if line.startswith("VIDEO_FILE ")]
    if len(rows) != 4 or rows[-1] != "VIDEO_FILE finished=1 phases=3":
        raise ValueError(rows)
    for index in range(3):
        if not rows[index].startswith(f"VIDEO_FILE phase={index} position=") or not rows[index].endswith(" held=3"):
            raise ValueError(rows[index])
        position = float(rows[index].split(" position=", 1)[1].removesuffix(" held=3"))
        if not index + 0.35 <= position < index + 0.8:
            raise ValueError("decoded phase timestamp outside capture interval")
        if frames is None:
            continue
        path = out / f"clip{index}.png"
        with Image.open(path) as image:
            if image.size != (32, 16):
                raise ValueError("decoded size")
            pixels = image.convert("RGBA").load()
            for y in range(16):
                for x in range(32):
                    white = (x < 16, x >= 16, y < 8)[index]
                    r, g, b, a = pixels[x, y]
                    if a != 255 or (min(r, g, b) < 215 if white else max(r, g, b) > 40):
                        raise ValueError((path, x, y, pixels[x, y]))
        frames[path.stem] = sha256(path)
    if frames is None:
        events = [line for line in output.splitlines() if line.startswith("VIDEO_TEXTURE ")]
        last = 0
        if len(events) != 3:
            raise ValueError(events)
        for phase, event in enumerate(events):
            count = int(event.removeprefix(f"VIDEO_TEXTURE phase={phase} updates="))
            if count <= last:
                raise ValueError(events)
            last = count
        rows.extend(events)
    return rows


def clip_events(output):
    """Require each update before the corresponding pause, and finish last."""
    rows = check_clip(None, output, None)
    ordered = [item for i in range(3) for item in (rows[4 + i], rows[i])] + [rows[3]]
    if ordered != [s for s in output.splitlines() if s.startswith(("VIDEO_TEXTURE ", "VIDEO_FILE "))]:
        raise ValueError("unexpected Theora event order")
    return ordered


def references(scratch, logs, app, binaries):
    if run(["codesign", "--verify", "--deep", "--strict", app], logs / "sdk-signature.log")[0]:
        raise ValueError("SDK signature")
    version(app / "Contents/MacOS/Godot", LOCK["godot_release"].replace("-", ".") + ".mono.official." + LOCK["engine_commit"][:9])
    sdk = app / "Contents/Resources/GodotSharp"
    project = scratch / "video-csharp"
    stage_csharp(project, sdk / "Tools/nupkgs", "video")
    shutil.copy2(CLIP, project)
    home = scratch / "managed-home"
    home.mkdir()
    env = dict(os.environ, HOME=str(home), CFFIXED_USER_HOME=str(home), DOTNET_ROOT=str(DOTNET.parent),
               DOTNET_CLI_HOME=str(home), DOTNET_CLI_TELEMETRY_OPTOUT="1", DOTNET_NOLOGO="1",
               NUGET_PACKAGES=str(scratch / "packages"), DOTNET_GENERATE_ASPNET_CERTIFICATE="false")
    if run([DOTNET, "build"], logs / "video-build.log", cwd=project, env=env)[0]:
        raise RuntimeError("managed build")
    out = logs / "csharp-stock"
    out.mkdir()
    code, output, _ = run([app / "Contents/MacOS/Godot", "--headless", "--fixed-fps", "60", "--path", project,
                           "--quit-after", "600", f"res://scene/{SCENE}.tscn", "--", "--video-file"], out / "engine.log",
                          env=dict(env, GODOT_KOTLIN_SHOT_DIR=str(out)), timeout=90)
    if code or "ERROR:" in output or "leaked" in output or "VIDEO_STREAM_VIRTUALS_RESULT failures=0" not in output:
        raise RuntimeError("stock C# video")
    frames = {}
    trace = check_clip(out, output, None)
    rows = {"stock": dict(trace=trace, frames=frames, passed=True, exit=code, binary=sha256(app / "Contents/MacOS/Godot"))}
    rows["stock"]["events"] = clip_events(output)
    if binaries is None:
        return rows
    env.update(GODOT_KOTLIN_HEADLESS_METAL="1", GODOT_KOTLIN_OFFSCREEN_CANVAS="1")
    mono = scratch / "Local.app/Contents/MacOS/Godot"
    mono.parent.mkdir(parents=True)
    (mono.parents[1] / "Resources").mkdir()
    (mono.parents[1] / "Resources/GodotSharp").symlink_to(sdk)
    shutil.copy2(binaries / "godot.macos.editor.arm64.mono", mono)
    for method in ("mobile", "forward_plus"):
        for thread in ("safe", "separate"):
            key = method + "-" + thread
            out = logs / ("csharp-" + key)
            out.mkdir()
            code, output, _ = run([mono, "--headless", "--fixed-fps", "60", "--path", project, "--rendering-method", method,
                                   "--render-thread", thread, "--quit-after", "600", f"res://scene/{SCENE}.tscn",
                                   "--", "--require-rendering-device", "--video-timeline", "--video-file"], out / "engine.log",
                                  env=dict(env, GODOT_KOTLIN_SHOT_DIR=str(out)), timeout=90)
            if code or "ERROR:" in output or "leaked" in output:
                raise RuntimeError(key)
            if clip_events(output) != rows["stock"]["events"]:
                raise ValueError(key + " differs from official C# Theora playback")
            rows[key] = dict(verify_video(out, output, method, thread, True, file_clip=True, presentation=True, holds=True), exit=code, binary=sha256(mono))
    return rows
