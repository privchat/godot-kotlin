#!/usr/bin/env python3
"""Run the optional Native Analysis API compatibility probe with supplied jars."""

import argparse
import hashlib
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from time import monotonic


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dependencies", type=Path, required=True)
    parser.add_argument("--jdk", type=Path, required=True)
    parser.add_argument("--konan-home", type=Path, required=True)
    parser.add_argument("--binding-build", type=Path, required=True)
    args = parser.parse_args()

    probe = Path(__file__).resolve().parent
    classpath = []
    for entry in (probe / "dependencies.sha256").read_text().splitlines():
        expected, filename = entry.split()
        jar = args.dependencies.resolve() / filename
        with jar.open("rb") as dependency:
            actual = hashlib.file_digest(dependency, "sha256").hexdigest()
        if actual != expected:
            raise ValueError(f"SHA-256 mismatch for {filename}")
        classpath.append(str(jar))
    print(f"KOTLIN_ANALYSIS_DEPENDENCIES verified={len(classpath)}", flush=True)

    java = args.jdk.resolve() / "bin/java"
    javac = args.jdk.resolve() / "bin/javac"
    subprocess.run([java, "-version"], check=True, timeout=15)
    with TemporaryDirectory(prefix="godot-kotlin-analysis-") as directory:
        work = Path(directory)
        classes = work / "classes"
        classes.mkdir()
        subprocess.run([javac, "--release", "17", "-cp", os.pathsep.join(classpath), "-d", classes,
                        probe / "NativeAnalysisProbe.java"], check=True, timeout=45)
        classpath.append(str(classes))
        for mode in ("binding", "without-binding"):
            lane = work / mode
            lane.mkdir()
            start = monotonic()
            result = subprocess.run([java, "-Djava.awt.headless=true", "-cp", os.pathsep.join(classpath),
                                     "NativeAnalysisProbe", lane, args.konan_home.resolve(),
                                     args.binding_build.resolve(), mode], capture_output=True, text=True, timeout=45)
            print(result.stdout, end="", flush=True)
            if result.stderr:
                raise RuntimeError(result.stderr.strip())
            result.check_returncode()
            print(f"KOTLIN_ANALYSIS_PROCESS mode={mode} exit=0 elapsed_ms={(monotonic() - start) * 1000:.1f}", flush=True)


if __name__ == "__main__":
    main()
