"""Offscreen GPU control for the receiving-window screenshot contract."""
from pathlib import Path
import os
import shutil
import subprocess
import sys
import tempfile

from window_pair import expected, FRAME_GROUPS
from passive_tooltip_matrix import stage, DOTNET, ROOT, SOURCE, sha256, frame_matches

HERE = Path(__file__).resolve().parent


def verify(logs, backend):
    baseline = None
    for lang in ("kotlin", "csharp"):
        for mode in ("safe", "separate"):
            folder = logs / f"{lang}-{mode}"
            text = (folder / "engine.log").read_text()
            assert text.rstrip().endswith("exit=0") and "ERROR:" not in text and "leaked" not in text
            assert f"HEADLESS_LOCAL_{backend.upper()} device= Apple " in text
            rows = [line for line in text.splitlines() if line.startswith("WINDOW_DROP")]
            assert rows == [*expected(True, layout=True), "WINDOW_DROP_RESULT passed=true released=true"]
            damaged = [line for line in text.splitlines() if line.startswith("MASK_CHECK ")]
            assert damaged == [f"MASK_CHECK {row.split()[1]} damaged_refused=true" for row in rows[:-1]]
            assert text.count("LANGUAGE_SNAPSHOT index=") == 16
            frames = {p.name: sha256(p) for p in folder.glob("*.png")}
            assert frame_matches(frames, set(FRAME_GROUPS), FRAME_GROUPS)
            if baseline is None:
                baseline = frames
            assert frames == baseline
    print(backend, "32 frames, 32 damaged controls, 64 language snapshots verified")
    return baseline


def run(engine, managed, app, logs, icd=None):
    logs.mkdir(parents=True)
    resources = app / "Contents/Resources/GodotSharp"
    backend = "vulkan" if icd else "metal"
    with tempfile.TemporaryDirectory() as scratch:
        root = Path(scratch)
        projects = stage(root, resources, HERE / "window_drag.gd", "control_virtuals.kt", "ControlVirtuals.cs", "Drag")
        for lang, project in projects.items():
            kt = lang == "kotlin"
            fixture = "kotlin_compute_readback.kt" if kt else "ComputeReadbackReference.cs"
            base = ROOT / "test-project" if kt else SOURCE
            shutil.copy2(base / "scripts" / fixture, project / "scripts")
            shutil.copy2(HERE.parent / "compute-readback/dual_draw.gd", project)
            (project / "mask.gd").write_text((HERE / "mask.gd").read_text().replace("kotlin_compute_readback.kt", fixture))
        shutil.copy2(SOURCE / "scripts/KFormat.cs", projects["csharp"] / "scripts")
        mono = root / "editor.app/Contents/MacOS/Godot"
        mono.parent.mkdir(parents=True)
        (mono.parents[1] / "Resources").mkdir()
        (mono.parents[1] / "Resources/GodotSharp").symlink_to(resources)
        shutil.copy2(managed, mono)
        env = dict(os.environ, DOTNET_ROOT=str(DOTNET.parent), DOTNET_CLI_HOME=scratch,
                   NUGET_PACKAGES=str(root / "packages"), DOTNET_CLI_TELEMETRY_OPTOUT="1", DOTNET_GENERATE_ASPNET_CERTIFICATE="false",
                   GODOT_KOTLIN_HEADLESS_METAL=str(int(not icd)), GODOT_KOTLIN_HEADLESS_VULKAN=str(int(bool(icd))))
        if icd:
            env["VK_DRIVER_FILES"] = str(icd)
        with (logs / "dotnet.log").open("w") as out:
            subprocess.run([DOTNET, "build"], cwd=projects["csharp"], env=env, stdout=out, check=True, timeout=120)
        for lang, project in projects.items():
            binary = engine if lang == "kotlin" and engine != managed else mono
            for mode in ("safe", "separate"):
                folder = logs / f"{lang}-{mode}"
                folder.mkdir()
                env["WINDOW_DROP_LOGS"] = str(folder)
                p = subprocess.run([binary, "--headless", "--render-thread", mode, "--path", project,
                                    "--quit-after", "300", "--script", "res://probe.gd", "--", "--expect-stale", "--gpu-mask"],
                                   env=env, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=120)
                (folder / "engine.log").write_text(p.stdout + f"engine={sha256(binary)} exit={p.returncode}\n")
                p.check_returncode()
                if "MASK_CHECK " not in p.stdout:
                    raise ValueError(folder)
    verify(logs, backend)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    run(*(Path(x).resolve() for x in sys.argv[1:]))
