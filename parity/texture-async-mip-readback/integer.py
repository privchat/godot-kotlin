"""Headless two-language integer texture transfers on the patched 4.8 device builds."""
import os
from pathlib import Path
import shutil
import sys
import tempfile

from run import CSHARP, KOTLIN, DOTNET, run, sha256, stage
from mip_contract import verify_staged


def expected(original=False):
    async_ok = str(not original).lower()
    for bits in (8, 16, 32):
        for channels in ("R", "RG", "RGBA"):
            for sign in ("UINT", "SINT"):
                name = "".join(f"{c}{bits}" for c in channels) + "_" + sign
                for suffix, count in (("array", 119 + 24 + 4 + 2 + 1), ("volume", 255 + 16 + 4 + 2 + 1)):
                    yield (f"FORMAT_MIPS {name}_{suffix} bytes={count * len(channels) * bits // 8} "
                           f"sync=true async={async_ok} updated_sync=true updated_async={async_ok} snapshots=true "
                           "uint_refused=true rid_freed=true device_closed=true")


def verify(text, backend, lang, *, original=False):
    rows = [line for line in text.splitlines() if line.startswith("FORMAT_MIPS ")]
    if (rows != list(expected(original))
            or text.splitlines().count(f"FORMAT_RESULT passed=true expected_bug={str(original).lower()}") != 1
            or text.count(f"HEADLESS_LOCAL_{backend.upper()} device= Apple ") != 1
            or any(token in text for token in ("ERROR:", "leaked", "falling back to"))
            or not text.rstrip().endswith("[exit 0]")):
        raise ValueError((backend, lang, len(rows)))
    if lang == "kotlin":
        verify_staged(text, rows)


def main(build, app, out):
    out.mkdir(parents=True)
    resources = app / "Contents/Resources/GodotSharp"
    icd, = (build / "volume-vk/molten-vk").glob("*/etc/vulkan/icd.d/MoltenVK_icd.json")
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        projects = stage(root, resources)
        env = dict(os.environ, DOTNET_ROOT=str(DOTNET.parent), DOTNET_CLI_HOME=tmp,
                   NUGET_PACKAGES=str(root / "packages"), DOTNET_CLI_TELEMETRY_OPTOUT="1")
        if run([DOTNET, "build"], out / "build.log", cwd=projects["csharp"], env=env)[0]:
            raise RuntimeError("Managed build")
        fixture = Path(__file__).with_suffix(".gd").read_text()
        engines = {"original": build / "before-mono", "metal": build / "after-mono",
                   "vulkan": build / "volume-vk/engine/bin/godot.macos.editor.arm64.mono"}
        library = projects["kotlin"] / "addons/godot-kotlin/bin/debug/libgodot_kotlin_binding.dylib"
        (out / "inputs.txt").write_text("".join(f"{sha256(p)}  {p.name}\n" for p in
            [*engines.values(), library, icd, projects["csharp"] / ".godot/mono/temp/bin/Debug/CSharpReference.dll"]))
        for tag, engine in engines.items():
            original = tag == "original"
            backend = "metal" if original else tag
            binary = root / f"{tag}.app/Contents/MacOS/Godot"
            binary.parent.mkdir(parents=True)
            (binary.parents[1] / "Resources").mkdir()
            (binary.parents[1] / "Resources/GodotSharp").symlink_to(resources)
            shutil.copy2(engine, binary)
            local = dict(env, GODOT_KOTLIN_HEADLESS_METAL=str(int(backend == "metal")),
                         GODOT_KOTLIN_HEADLESS_VULKAN=str(int(backend == "vulkan")))
            if backend == "vulkan":
                local.update(VK_DRIVER_FILES=str(icd), DYLD_LIBRARY_PATH="/opt/homebrew/lib")
            for lang, project in projects.items():
                (project / "probe.gd").write_text(fixture.replace(KOTLIN, CSHARP) if lang == "csharp" else fixture)
                for mode in ("safe", "separate"):
                    log = out / f"{tag}-{lang}-{mode}.log"
                    run([binary, "--headless", "--path", project, "--render-thread", mode, "--quit-after", "300",
                         "--script", "res://probe.gd", *(["--", "--expect-incorrect-mips"] if original else [])],
                        log, env=local, timeout=180)
                    verify(log.read_text(), backend, lang, original=original)
                    print(log.name, "passed", len(list(expected())))


if __name__ == "__main__":
    main(*(Path(arg).resolve() for arg in sys.argv[1:]))
