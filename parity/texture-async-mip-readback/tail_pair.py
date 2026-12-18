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


def verify_formats(text, fixed=True, *, volumes=False, depth=False, bc=False):
    lengths = {"R8_UNORM": 87, "R8G8_UNORM": 174, "R8G8B8A8_SRGB": 348,
               "R16_SFLOAT": 174, "R16G16_SFLOAT": 348, "R16G16B16A16_SFLOAT": 696,
               "R32_SFLOAT": 348, "R32G32_SFLOAT": 696, "R32G32B32A32_SFLOAT": 1392,
               "BC3_SRGB_BLOCK": 144}
    if volumes:
        # Per-level texel counts for 13x7x5, 6x3x2, 3x1x1 and 1x1x1.
        lengths.update({"volume_" + name: 495 * (size // 87)
                        for name, size in lengths.items() if name.endswith("_SFLOAT")})
    if depth:
        lengths.update(depth_line=(17 + 8 + 4 + 2 + 1) * 4,
                       depth_odd=(3 * 5 * 33 + 1 * 2 * 16 + 8 + 4 + 2 + 1) * 8,
                       depth_cube=(512 + 64 + 8 + 1) * 4)
    if bc:
        # 4 + 2 + 1 + 1 + 1 blocks, independently rounded at every level.
        for family in ("BC1_RGB", "BC1_RGBA", "BC2", "BC4", "BC5", "BC6H", "BC7"):
            variants = ("UNORM", "SRGB")
            if family in ("BC4", "BC5"):
                variants = ("UNORM", "SNORM")
            elif family == "BC6H":
                variants = ("UFLOAT", "SFLOAT")
            for variant in variants:
                lengths[f"{family}_{variant}_BLOCK"] = 72 if family.startswith(("BC1", "BC4")) else 144
    flag = str(fixed).lower()
    expected = [f"FORMAT_MIPS {name} bytes={n} sync=true async={flag} updated_sync=true "
                f"updated_async={flag} snapshots=true uint_refused=true rid_freed=true device_closed=true"
                for name, n in lengths.items()]
    if depth and not fixed:
        # The cube never shifts width or height to zero, including the last level.
        cube = list(lengths).index("depth_cube")
        expected[cube] = expected[cube].replace("async=false", "async=true")
    expected.append(f"FORMAT_RESULT passed=true expected_bug={str(not fixed).lower()}")
    if [s for s in text.splitlines() if s.startswith("FORMAT_")] != expected:
        raise ValueError("Extended texture readback mismatch")
    return expected[:-1]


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
