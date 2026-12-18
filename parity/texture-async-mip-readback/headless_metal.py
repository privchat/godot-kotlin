"""Replay local GPU transfers without creating a macOS window or a swapchain."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

from run import DOTNET, sha256, stage, valid_rows


from mip_contract import check_all_cube_faces, check_readback_threads, verify_staged, full_mip_rows, verify_transfers


def verify(text, enabled, separate=False, original=False, backend="metal", *, archived=True):
    lines = text.splitlines()
    markers = [s for s in lines if s.startswith("HEADLESS_LOCAL_")]
    notice = "WARNING: The separate rendering thread feature is experimental. Feel free to try it since it will eventually become a stable feature."
    if separate and lines.count(notice) == 1:
        text = text.replace(notice, "", 1)
    if any(s in text for s in ("ERROR:", "WARNING:", "SCRIPT ERROR", "leaked", "falling back to")):
        raise ValueError("diagnostics in engine log")
    if [s for s in lines if s.startswith("OFFSCREEN")] != [f"OFFSCREEN display=headless rd={str(enabled).lower()}"]:
        raise ValueError("unexpected display or rendering device")
    rows = [s for s in lines if s.startswith("TEXTURE_MIPS ")]
    if not enabled:
        gpu_prefixes = ("PAIR ", "REUSE ", "FORMAT_", "STAGED_MIPS", "TEXTURE_MIPS",
                        "MIP_THREAD", "MIP_CALLBACK", "CUBE_READBACK", "BC_CUBE")
        if markers or any(s.startswith(gpu_prefixes) for s in lines):
            raise ValueError("unexpected GPU work in control")
        return []
    if len(markers) != 1 or not markers[0].startswith(f"HEADLESS_LOCAL_{backend.upper()} device= Apple "):
        raise ValueError(f"missing {backend} hardware")
    verdict = "TEXTURE_MIPS_RESULT passed=true expected_bug=" + str(original).lower()
    if not valid_rows(rows, original, archived=archived) or [s for s in lines if s.startswith("TEXTURE_MIPS_RESULT")] != [verdict]:
        raise ValueError("texture data or cleanup mismatch")
    sizes = [row.split()[2] for row in rows]
    lengths = [340, 224, 224, 64, 584, 9308, 144]
    if not archived:
        lengths.extend([4, 128, 4980, 350548, 144, 368])
    if sizes != [f"bytes={n}" for n in lengths]:
        raise ValueError("wrong payload sizes")
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("editor", "mono", "official", "official-mono-app", "logs"):
        parser.add_argument("--" + key, type=Path, required=True)
    parser.add_argument("--expect-incorrect-mips", action="store_true",
                        help="Negative control using an engine without texture-async-mip-extent.patch")
    parser.add_argument("--vulkan-icd", type=Path, help="Use a local Vulkan ICD instead of the Metal driver")
    args = parser.parse_args()
    backend = "vulkan" if args.vulkan_icd else "metal"
    logs = args.logs.resolve()
    logs.mkdir(parents=True, exist_ok=False)
    resources = args.official_mono_app.resolve() / "Contents/Resources/GodotSharp"
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        projects = stage(root, resources)
        mono = root / "Local.app/Contents/MacOS/Godot"
        mono.parent.mkdir(parents=True)
        (mono.parents[1] / "Resources").mkdir()
        (mono.parents[1] / "Resources/GodotSharp").symlink_to(resources)
        shutil.copy2(args.mono, mono)
        home = root / "home"
        home.mkdir()
        env = dict(os.environ, HOME=str(home), DOTNET_CLI_HOME=str(home), DOTNET_ROOT=str(DOTNET.parent),
                   DOTNET_CLI_TELEMETRY_OPTOUT="1", DOTNET_NOLOGO="1", NUGET_PACKAGES=str(root / "packages"))
        with (logs / "managed.log").open("w") as output:
            subprocess.run([DOTNET, "build"], cwd=projects["csharp"], env=env, stdout=output,
                           stderr=subprocess.STDOUT, timeout=120, check=True)
        for project in projects.values():
            probe = project / "probe.gd"
            probe.write_text(probe.read_text().replace("var passed :=", """var rd := RenderingServer.get_rendering_device()
	print("OFFSCREEN display=", DisplayServer.get_name(), " rd=", rd != null)
	if rd == null:
		quit(0)
		return
	var passed :="""))
        inputs = [projects["kotlin"] / "addons/godot-kotlin/bin/debug/libgodot_kotlin_binding.dylib",
                  projects["csharp"] / ".godot/mono/temp/bin/Debug/CSharpReference.dll"]
        for project in projects.values():
            inputs.extend([project / "probe.gd", project / "mips.gd", project / "tail_pair.gd", *project.glob("scripts/*.*")])
        (logs / "inputs.json").write_text(json.dumps({str(f.relative_to(root)): sha256(f) for f in inputs},
                                                   indent=2, sort_keys=True) + "\n")
        results = {}
        reference = None
        kotlin_editor = mono if args.editor.samefile(args.mono) else args.editor
        for language, editor in (("kotlin", kotlin_editor), ("csharp", mono)):
            for mode in ("official", "disabled", "safe", "separate"):
                key = language + "-" + mode
                engine = editor
                if mode == "official":
                    engine = args.official if language == "kotlin" else args.official_mono_app / "Contents/MacOS/Godot"
                enabled = mode in ("safe", "separate")
                command = [engine, "--headless", "--path", projects[language], "--script", "res://probe.gd"]
                if enabled:
                    command += ["--render-thread", mode]
                    if args.expect_incorrect_mips:
                        command += ["--", "--expect-incorrect-mips"]
                for driver in ("metal", "vulkan"):
                    env["GODOT_KOTLIN_HEADLESS_" + driver.upper()] = str(int(driver == backend and mode != "disabled"))
                if args.vulkan_icd:
                    env["VK_DRIVER_FILES"] = str(args.vulkan_icd.resolve(strict=True))
                    env["DYLD_PRINT_LIBRARIES"] = "1"
                p = subprocess.run(command, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                   timeout=90, text=True)
                if args.vulkan_icd:
                    p.stdout = "".join(line for line in p.stdout.splitlines(True)
                                       if not line.startswith("dyld[") or "MoltenVK" in line or "libvulkan" in line)
                (logs / (key + ".log")).write_text(p.stdout)
                results[key] = dict(exit=p.returncode, sha256=sha256(engine), args=list(map(str, command)))
                (logs / "runs.json").write_text(json.dumps(results, indent=2) + "\n")
                p.check_returncode()
                rows = verify(p.stdout, enabled, mode == "separate", args.expect_incorrect_mips, backend, archived=False)
                if enabled:
                    check_all_cube_faces(p.stdout)
                    check_readback_threads(p.stdout, mode, 2)
                    verify_transfers(p.stdout, not args.expect_incorrect_mips)
                    rows = full_mip_rows(p.stdout, args.expect_incorrect_mips, language == "kotlin", integers=True, normalized=True)
                    if reference is None:
                        reference = rows
                    if rows != reference:
                        raise ValueError("different transfer results in " + key)
                print(key, len(rows), flush=True)


if __name__ == "__main__":
    main()
