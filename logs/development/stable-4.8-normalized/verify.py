from pathlib import Path
from zipfile import ZipFile
import sys

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parents[2] / "parity/texture-async-mip-readback"))
from integer import verify

with ZipFile(here / "logs.zip") as archive:
    for folder in ("norm1", "norm-int1"):
        for engine in ("original", "metal", "vulkan"):
            for lang in ("kotlin", "csharp"):
                for mode in ("safe", "separate"):
                    log = archive.read(f"{folder}/{engine}-{lang}-{mode}.log").decode()
                    banner = "4.8.stable.mono.kotlin_offscreen" if engine == "vulkan" else "6b1d9928d"
                    if engine == "vulkan" and b"317a0a9fe5ea730fbe9158c24eabc2bea439f8f812e7d159e516553a053d713f  godot.macos.editor.arm64.mono" not in archive.read(f"{folder}/inputs.txt"):
                        raise ValueError("wrong Vulkan binary")
                    if banner not in log:
                        raise ValueError("wrong source baseline")
                    verify(log, "vulkan" if engine == "vulkan" else "metal", lang,
                           original=engine == "original", normalized=folder == "norm1")
            print(folder, engine, "matched")
