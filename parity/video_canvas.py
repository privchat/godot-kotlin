"""Compare scheduled playback, pause and clearing with C# on offscreen Metal."""
import hashlib
import os
import shutil

from PIL import Image

from macos_video_reference import DOTNET, LOCK, SCENE, run, sha256, stage_csharp, version

PHASES = ("pause1", "pause2", "pause3", "resume", "finish", "hold", "empty")


def verify_video(out, output, method, thread, managed=False, *, native=False):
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
    return dict(trace=trace, frames=frames, passed=True, release=behavior[1])


def references(scratch, logs, app, binaries):
    if run(["codesign", "--verify", "--deep", "--strict", app], logs / "sdk-signature.log")[0]:
        raise ValueError("SDK signature")
    version(app / "Contents/MacOS/Godot", LOCK["godot_release"].replace("-", ".") + ".mono.official." + LOCK["engine_commit"][:9])
    sdk = app / "Contents/Resources/GodotSharp"
    project = scratch / "video-csharp"
    stage_csharp(project, sdk / "Tools/nupkgs", "video")
    mono = scratch / "Local.app/Contents/MacOS/Godot"
    mono.parent.mkdir(parents=True)
    (mono.parents[1] / "Resources").mkdir()
    (mono.parents[1] / "Resources/GodotSharp").symlink_to(sdk)
    shutil.copy2(binaries / "godot.macos.editor.arm64.mono", mono)
    home = scratch / "managed-home"
    home.mkdir()
    env = dict(os.environ, HOME=str(home), CFFIXED_USER_HOME=str(home), DOTNET_ROOT=str(DOTNET.parent),
               DOTNET_CLI_HOME=str(home), DOTNET_CLI_TELEMETRY_OPTOUT="1", DOTNET_NOLOGO="1",
               NUGET_PACKAGES=str(scratch / "packages"), DOTNET_GENERATE_ASPNET_CERTIFICATE="false",
               GODOT_KOTLIN_HEADLESS_METAL="1", GODOT_KOTLIN_OFFSCREEN_CANVAS="1")
    if run([DOTNET, "build"], logs / "video-build.log", cwd=project, env=env)[0]:
        raise RuntimeError("managed build")
    rows = {}
    for method in ("mobile", "forward_plus"):
        for thread in ("safe", "separate"):
            key = method + "-" + thread
            out = logs / ("csharp-" + key)
            out.mkdir()
            code, output, _ = run([mono, "--headless", "--path", project, "--rendering-method", method,
                                   "--render-thread", thread, "--quit-after", "600", f"res://scene/{SCENE}.tscn",
                                   "--", "--require-rendering-device", "--video-timeline"], out / "engine.log",
                                  env=dict(env, GODOT_KOTLIN_SHOT_DIR=str(out)), timeout=90)
            if code or "ERROR:" in output or "leaked" in output:
                raise RuntimeError(key)
            rows[key] = dict(verify_video(out, output, method, thread, True), exit=code, binary=sha256(mono))
    return rows
