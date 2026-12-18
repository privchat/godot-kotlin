"""Headless regression for the stock and protected clip hover paths."""
from itertools import product
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from passive_tooltip_matrix import stage, DOTNET, ROOT, sha256
from run import ROWS


def main(build, app, logs):
    logs.mkdir(parents=True, exist_ok=True)
    resources = app / "Contents/Resources/GodotSharp"
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        projects = stage(root, resources, Path(__file__).with_name("probe.gd"),
                         "kotlin_control_tooltip.kt", "ControlTooltipReference.cs", "Clipped hover")
        env = dict(os.environ, DOTNET_ROOT=str(DOTNET.parent), DOTNET_CLI_HOME=str(root),
                   NUGET_PACKAGES=str(root / "packages"), DOTNET_CLI_TELEMETRY_OPTOUT="1")
        with (logs / "dotnet.log").open("w") as output:
            subprocess.run([DOTNET, "build"], cwd=projects["csharp"], env=env, stdout=output,
                           stderr=subprocess.STDOUT, timeout=120, check=True)
        mono = root / "patched.app/Contents/MacOS/Godot"
        mono.parent.mkdir(parents=True)
        (mono.parents[1] / "Resources").mkdir()
        (mono.parents[1] / "Resources/GodotSharp").symlink_to(resources)
        shutil.copy2(build / "godot.macos.editor.arm64.mono", mono)
        for lang, project in projects.items():
            stock = app if lang == "csharp" else ROOT / "tools/Godot.app"
            patched = mono if lang == "csharp" else build / "godot.macos.editor.arm64"
            for variant, engine in (("stock", stock / "Contents/MacOS/Godot"), ("patched", patched)):
                for mode, case in product(("safe", "separate"), ("moving", "fixed", "drag")):
                    stationary = case == "fixed"
                    name = f"{lang}-{variant}-{mode}" + ("" if case == "moving" else "-" + case)
                    env["CLIP_DRAG"] = str(int(case == "drag"))
                    env["CLIP_FIXED"] = str(int(stationary))
                    p = subprocess.run([engine, "--headless", "--render-thread", mode,
                                        "--path", project, "--script", "res://probe.gd"], env=env,
                                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=120, text=True)
                    (logs / (name + ".log")).write_text(p.stdout + f"engine={sha256(engine)} exit={p.returncode}\n")
                    baseline = case != "moving" and variant == "stock"
                    flag = "false" if baseline else "true"
                    fixed = f"CLIP_FIXED acquired=true freed={flag} exited={flag} restored=true left=true"
                    if p.returncode != int(baseline) or p.stdout.splitlines().count(fixed) != int(stationary):
                        raise ValueError(name, p.stdout[-1300:])
                    drag = [line for line in p.stdout.splitlines() if line.startswith("CLIP_DRAG")]
                    expected = [f"CLIP_DRAG {step} ready=true delivered={int(baseline or step == 'restored')} settled=true"
                                for step in ("same_frame", "delayed", "replacement", "restored")]
                    if drag != (expected if case == "drag" else []):
                        raise ValueError(name, drag)
                    rows = [line for line in p.stdout.splitlines() if line.startswith("CLIP_UI")]
                    if rows != ROWS + [f"CLIP_UI_RESULT passed={flag} released=true"] or "ERROR:" in p.stdout or "leaked" in p.stdout:
                        raise ValueError(name)
                    print(name, "reproduced" if baseline else "passed")


if __name__ == "__main__":
    main(*(Path(s).resolve() for s in sys.argv[1:]))
