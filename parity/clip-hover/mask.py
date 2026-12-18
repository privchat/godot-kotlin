"""Offscreen GPU control for the receiving-window screenshot contract."""
from pathlib import Path
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile

from receiver_pixels import check_folder
from window_pair import expected, FRAME_GROUPS, ROUTE_GROUPS, READY_GROUPS, MIRROR_GROUPS, OVERLAY_GROUPS, ready_order, check_routes
from passive_tooltip_matrix import stage, DOTNET, ROOT, SOURCE, sha256, frame_matches

HERE = Path(__file__).resolve().parent


def expected_snapshots(groups, order):
    # Reconstruct the whole RGBA buffer independently of the Godot node transforms.
    bounds = {"base": (20, 20, 120, 120), "clipped": (20, 20, 50, 120),
              "shifted": (30, 40, 130, 140), "outside": (100, 20, 160, 120),
              "mirror_out": (0, 20, 20, 120), "third": (15, 25, 115, 125)}
    bounds["stacked"] = bounds["base"]
    digests = {}
    for name, (left, top, right, bottom) in bounds.items():
        data = "".join("ffff00ff" if name == "stacked" and x >= 60 and 30 <= y < 130 else
                       "00ff00ff" if left <= x < right and top <= y < bottom else "ff0000ff"
                       for y in range(160) for x in range(160))
        digests[name] = hashlib.sha256(data.encode("ascii")).hexdigest()
    return [f"LANGUAGE_SNAPSHOT index={index} width=160 hex_sha256={digests[groups[filename]]}"
            for filename in order for index in range(2)]


def verify(logs, backend, *, routes=False, restored=False, mirror=False, stacked=False):
    groups = ROUTE_GROUPS if routes else FRAME_GROUPS
    order = [row.split()[1] + ".png" for row in expected(True, layout=True, roundtrip=routes, mirror=mirror)]
    if restored:
        assert routes
        groups = MIRROR_GROUPS if mirror else READY_GROUPS
        if stacked:
            groups = OVERLAY_GROUPS
            order = [row.split()[1] + ".png" for row in expected(True, layout=True, transitions=True, roundtrip=True, mirror=True)
                     if row.split()[1] + ".png" in groups]
        order = ready_order(order)
    snapshots = expected_snapshots(groups, order)
    baseline = None
    for lang in ("kotlin", "csharp"):
        for mode in ("safe", "separate"):
            folder = logs / f"{lang}-{mode}"
            text = (folder / "engine.log").read_text()
            assert text.rstrip().endswith("exit=0") and "ERROR:" not in text and "leaked" not in text
            assert f"HEADLESS_LOCAL_{backend.upper()} device= Apple " in text
            rows = [line for line in text.splitlines() if line.startswith("WINDOW_DROP")]
            assert rows == [*expected(True, layout=True, transitions=stacked, roundtrip=routes, mirror=mirror), "WINDOW_DROP_RESULT passed=true released=true"]
            damaged = [line for line in text.splitlines() if line.startswith("MASK_CHECK ")]
            assert damaged == [f"MASK_CHECK {Path(name).stem} damaged_refused=true" for name in order]
            assert [line for line in text.splitlines() if line.startswith("LANGUAGE_SNAPSHOT ")] == snapshots
            if restored:
                check_routes(text, kotlin=lang == "kotlin", native=False, stock=True, restored=True, mirror=mirror, stacked=stacked)
            elif routes:
                points = [
                    ("resize_restore", (90, 60), (70, 40)), ("move_restore", (90, 60), (70, 40)),
                    ("third", (80, 55), (65, 30)), ("roundtrip", (75, 80), (55, 60)),
                    ("late_third", (80, 55), (65, 30)), ("late_return", (75, 80), (55, 60)),
                ]
                assert [line for line in text.splitlines() if line.startswith("ROUTE_FRAME ")] == [
                    f"ROUTE_FRAME {name} point={point} local={local} matched=true" for name, point, local in points]
                if lang == "kotlin":
                    assert {"instance_create=46", "instance_free=46", "instances_alive=0"} <= set(text.split())
            check_folder(folder, groups)
            frames = {p.name: sha256(p) for p in folder.glob("*.png")}
            assert frame_matches(frames, set(groups), groups)
            if baseline is None:
                baseline = frames
            assert frames == baseline
    print(backend, 4 * len(groups), "frames with damaged controls and two snapshots each")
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
                                    "--quit-after", "300", "--script", "res://probe.gd", "--", "--expect-stale", "--gpu-mask", "--mirror"],
                                   env=env, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=120)
                (folder / "engine.log").write_text(p.stdout + f"engine={sha256(binary)} exit={p.returncode}\n")
                p.check_returncode()
                if "MASK_CHECK " not in p.stdout:
                    raise ValueError(folder)
    verify(logs, backend, routes=True, restored=True, mirror=True, stacked=True)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions required")
    run(*(Path(x).resolve() for x in sys.argv[1:]))
