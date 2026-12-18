"""Headless regression for the stock and protected clip hover paths."""
from itertools import product
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from passive_tooltip_matrix import stage, DOTNET, ROOT, SOURCE, sha256
from run import ROWS
from virtual_rows import check_drag_rows
from window_pair import check_embedded, check_source_exit


def main(build, app, logs, *, virtual_only=False, window_only=False, source_exit=False):
    window_only = window_only or source_exit
    logs.mkdir(parents=True, exist_ok=True)
    resources = app / "Contents/Resources/GodotSharp"
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        projects = stage(root, resources, Path(__file__).with_name("probe.gd"),
                         "kotlin_control_tooltip.kt", "ControlTooltipReference.cs", "Clipped hover")
        probe = "window_drag.gd" if window_only else "virtual_drag.gd"
        driver = Path(__file__).with_name(probe).read_text()
        for lang, project in projects.items():
            fixture = "control_virtuals.kt" if lang == "kotlin" else "ControlVirtuals.cs"
            base = ROOT / "test-project" if lang == "kotlin" else SOURCE
            shutil.copy2(base / "scripts" / fixture, project / "scripts")
            (project / probe).write_text(driver.replace("control_virtuals.kt", fixture))
        shutil.copy2(SOURCE / "scripts/KFormat.cs", projects["csharp"] / "scripts")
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
                cases = ("virtual",) if virtual_only or window_only else ("virtual", "moving", "fixed", "drag")
                for mode, case in product(("safe", "separate"), cases):
                    stationary = case == "fixed"
                    name = f"{lang}-{variant}-{mode}" + ("" if case == "moving" else "-" + case)
                    env["CLIP_DRAG"] = str(int(case == "drag"))
                    env["CLIP_FIXED"] = str(int(stationary))
                    script = probe if case == "virtual" else "probe.gd"
                    extra = ["--", "--expect-stale"] if window_only and variant == "stock" else []
                    if window_only and not source_exit:
                        extra = [*(extra or ["--"]), "--mirror"]
                    if case == "virtual" and not window_only:
                        extra = ["--", "--mirror"]
                    if source_exit:
                        extra = ["--", "--source-exit"]
                    p = subprocess.run([engine, "--headless", "--render-thread", mode,
                                        "--path", project, "--script", f"res://{script}", *extra], env=env,
                                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=120, text=True)
                    (logs / (name + ".log")).write_text(p.stdout + f"engine={sha256(engine)} exit={p.returncode}\n")
                    if case == "virtual":
                        if p.returncode or "ERROR:" in p.stdout or "leaked" in p.stdout:
                            raise ValueError(name)
                        if source_exit:
                            check_source_exit(p.stdout, stock=variant == "stock", kotlin=lang == "kotlin")
                        elif window_only:
                            check_embedded(p.stdout, stock=variant == "stock", kotlin=lang == "kotlin", mirror=True)
                        else:
                            check_drag_rows(p.stdout, variant == "stock", lang == "kotlin", layout=True, mirror=True)
                        print(name, "reproduced" if variant == "stock" else "passed")
                        continue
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
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--source-exit", action="store_true")
    selection.add_argument("--window-only", action="store_true")
    selection.add_argument("--virtual-only", action="store_true")
    parser.add_argument("paths", nargs=3, type=Path)
    args = parser.parse_args()
    main(*(path.resolve() for path in args.paths), virtual_only=args.virtual_only, window_only=args.window_only, source_exit=args.source_exit)
