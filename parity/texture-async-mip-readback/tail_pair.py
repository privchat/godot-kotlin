"""Compare two same-sized GPU transfers in local Metal builds with and without the mip fix."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from run import stage, KOTLIN, CSHARP, DOTNET, sha256


def verify(text, fixed, backend="metal"):
    rows = [line for line in text.splitlines() if line.startswith("PAIR ")]
    expected = [f"PAIR {i} correct={str(fixed or i % 2 == 0).lower()} prior={str(not fixed or i % 2 == 0).lower()} closed=true"
                for i in range(8)]
    if rows != expected or text.count(f"HEADLESS_LOCAL_{backend.upper()} device= Apple ") != 1 or any(
            token in text for token in ("ERROR:", "leaked", "falling back to")):
        raise ValueError("unexpected Metal result or engine diagnostic")


def verify_reuse(text, fixed):
    rows = [line for line in text.splitlines() if line.startswith("REUSE ")]
    if rows != [f"REUSE callbacks=12 correct={12 if fixed else 6} closed=true"]:
        raise ValueError(f"Unexpected device reuse result: {rows}")
    return rows[0]


from mip_contract import verify_formats


def main(build, app, logs):
    logs.mkdir(parents=True, exist_ok=True)
    resources = app / "Contents/Resources/GodotSharp"
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        projects = stage(root, resources)
        env = dict(os.environ, GODOT_KOTLIN_HEADLESS_METAL="1", DOTNET_ROOT=str(DOTNET.parent),
                   DOTNET_CLI_HOME=str(root), NUGET_PACKAGES=str(root / "packages"),
                   DOTNET_CLI_TELEMETRY_OPTOUT="1")
        with (logs / "dotnet.log").open("w") as output:
            subprocess.run([DOTNET, "build"], cwd=projects["csharp"], env=env, stdout=output,
                           stderr=subprocess.STDOUT, timeout=120, check=True)
        for lang, project in projects.items():
            script = Path(__file__).with_suffix(".gd").read_text()
            (project / "probe.gd").write_text(script.replace(KOTLIN, CSHARP) if lang == "csharp" else script)
            for variant in ("before", "after"):
                engine = build / variant
                if lang == "csharp":
                    engine = root / (variant + ".app/Contents/MacOS/Godot")
                    engine.parent.mkdir(parents=True)
                    (engine.parents[1] / "Resources").mkdir()
                    (engine.parents[1] / "Resources/GodotSharp").symlink_to(resources)
                    shutil.copy2(build / (variant + "-mono"), engine)
                for mode in ("safe", "separate"):
                    name = f"{lang}-{variant}-{mode}"
                    p = subprocess.run([engine, "--headless", "--quit-after", "120", "--render-thread", mode, "--path", project,
                                        "--script", "res://probe.gd", "--", *(["--expect-incorrect-mips"] if variant == "before" else [])],
                                       env=env, stdout=subprocess.PIPE,
                                       stderr=subprocess.STDOUT, timeout=720, text=True)
                    (logs / (name + ".log")).write_text(p.stdout + f"engine={sha256(engine)} exit={p.returncode}\n")
                    p.check_returncode()
                    verify(p.stdout, variant == "after")
                    verify_reuse(p.stdout, variant == "after")
                    formats = verify_formats(p.stdout, variant == "after", volumes=True, depth=True, bc=True)
                    if lang == "kotlin":
                        from headless_metal import verify_staged
                        verify_staged(p.stdout, formats)
                    print(name, "passed")


if __name__ == "__main__":
    main(*(Path(s).resolve() for s in sys.argv[1:]))
