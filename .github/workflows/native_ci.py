"""Build both variants and check the actual GDExtension entry in each binary."""
import argparse
import ctypes
import hashlib
import os
from pathlib import Path
import subprocess
import sys

BINDING = Path(__file__).resolve().parents[2] / "binding"
TARGETS = {
    "linuxX64": ("Shared", "libgodot_kotlin_binding.so"),
    "mingwX64": ("Shared", "godot_kotlin_binding.dll"),
    "androidNativeArm64": ("Shared", "libgodot_kotlin_binding.so"),
    "iosArm64": ("Static", "libgodot_kotlin_binding.a"),
}


def verify(target, binary):
    if target == "iosArm64":
        subprocess.run(["xcrun", "lipo", str(binary), "-verify_arch", "arm64"], check=True)
        symbols = subprocess.check_output(["xcrun", "nm", "-gU", str(binary)], text=True)
        if not any(line.split()[-2:] == ["T", "_game_library_init"] for line in symbols.splitlines()):
            raise RuntimeError(f"Missing iOS entry in {binary}")
    elif target == "androidNativeArm64" and sys.platform == "darwin":
        # Apple's LLVM tools understand Android ELF even though macOS cannot load it.
        header = subprocess.check_output(["xcrun", "objdump", "-f", str(binary)], text=True)
        symbols = subprocess.check_output(["xcrun", "objdump", "-T", str(binary)], text=True)
        if "elf64-littleaarch64" not in header or not any(
            len(row) == 6 and row[1:4] == ["g", "DF", ".text"] and row[-1] == "game_library_init"
            for row in map(str.split, symbols.splitlines())
        ):
            raise RuntimeError(f"Invalid Android architecture or entry in {binary}")
    elif target == "androidNativeArm64":
        header = subprocess.check_output(["readelf", "-h", str(binary)], text=True)
        symbols = subprocess.check_output(["readelf", "--dyn-syms", "--wide", str(binary)], text=True)
        if "AArch64" not in header or not any(
            len(row) >= 8 and row[3:6] == ["FUNC", "GLOBAL", "DEFAULT"] and row[6] != "UND"
            and row[7] == "game_library_init" for row in map(str.split, symbols.splitlines())
        ):
            raise RuntimeError(f"Invalid Android architecture or entry in {binary}")
    else:
        # Resolve the exported symbol with the host loader, including all DLL/SO dependencies.
        library = ctypes.CDLL(str(binary))
        getattr(library, "game_library_init")
    with binary.open("rb") as stream:
        print(binary, hashlib.file_digest(stream, "sha256").hexdigest(), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", choices=TARGETS)
    parser.add_argument("--variant", choices=("debug", "release", "both"), default="both")
    args = parser.parse_args()
    target = args.target
    kind, filename = TARGETS[target]
    suffix = target[0].upper() + target[1:]
    wrapper = "gradlew.bat" if os.name == "nt" else "gradlew"
    variants = ("debug", "release") if args.variant == "both" else (args.variant,)
    subprocess.run([str(BINDING / wrapper), "--max-workers=2", "--console=plain", "verifyNativeOnly",
                    *(f"link{variant.title()}{kind}{suffix}" for variant in variants)], cwd=BINDING, check=True)
    for variant in variants:
        verify(target, BINDING / "build/bin" / target / (variant + kind) / filename)


if __name__ == "__main__":
    main()
