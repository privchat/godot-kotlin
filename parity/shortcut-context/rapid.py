"""Headless fallback dispatch for official and patched Godot editors."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from passive_tooltip_matrix import stage, DOTNET, ROOT, sha256
from verify_rapid import verify


def main(build, app, logs):
    logs.mkdir(parents=True, exist_ok=True)
    resources = app / "Contents/Resources/GodotSharp"
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        projects = stage(root, resources, Path(__file__).with_suffix(".gd"),
                         "kotlin_shortcut_tooltip.kt", "ShortcutTooltipReference.cs", "RapidShortcut")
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
                for mode in ("safe", "separate"):
                    name = f"{lang}-{variant}-{mode}"
                    p = subprocess.run([engine, "--headless", "--quit-after", "120", "--render-thread", mode,
                                        "--path", project, "--script", "res://probe.gd"], env=env,
                                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=120, text=True)
                    (logs / (name + ".log")).write_text(p.stdout + f"engine={sha256(engine)} exit={p.returncode}\n")
                    p.check_returncode()
    verify(logs)


if __name__ == "__main__":
    main(*(Path(s).resolve() for s in sys.argv[1:]))
