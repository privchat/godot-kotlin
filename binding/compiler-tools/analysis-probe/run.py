#!/usr/bin/env python3
"""Run the optional Native Analysis API compatibility probe with supplied jars."""

import argparse
import hashlib
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from time import monotonic


PROBE = Path(__file__).resolve().parent


def verified_classpath(dependencies, snapshot=None):
    classpath = []
    for entry in (PROBE / "dependencies.sha256").read_text().splitlines():
        expected, filename = entry.split()
        jar = dependencies.resolve() / filename
        with jar.open("rb") as dependency:
            if snapshot is None:
                actual = hashlib.file_digest(dependency, "sha256").hexdigest()
            else:
                # Verify the bytes the isolated Java process will open.
                copy = snapshot / filename
                digest = hashlib.sha256()
                with copy.open("xb") as target:
                    for chunk in iter(lambda: dependency.read(1024 * 1024), b""):
                        digest.update(chunk)
                        target.write(chunk)
                        if target.tell() > 64 * 1024 * 1024:
                            raise ValueError(f"oversized Analysis API dependency {filename}")
                actual = digest.hexdigest()
                jar = copy
        if actual != expected:
            raise ValueError(f"SHA-256 mismatch for {filename}")
        classpath.append(str(jar))
    return classpath


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dependencies", type=Path, required=True)
    parser.add_argument("--jdk", type=Path, required=True)
    parser.add_argument("--konan-home", type=Path, required=True)
    parser.add_argument("--binding-build", type=Path, required=True)
    args = parser.parse_args()

    classpath = verified_classpath(args.dependencies)
    print(f"KOTLIN_ANALYSIS_DEPENDENCIES verified={len(classpath)}", flush=True)

    java = args.jdk.resolve() / "bin/java"
    javac = args.jdk.resolve() / "bin/javac"
    subprocess.run([java, "-version"], check=True, timeout=15)
    with TemporaryDirectory(prefix="godot-kotlin-analysis-") as directory:
        work = Path(directory)
        classes = work / "classes"
        classes.mkdir()
        subprocess.run([javac, "--release", "17", "-cp", os.pathsep.join(classpath), "-d", classes,
                        PROBE / "NativeAnalysisSession.java", PROBE / "NativeAnalysisProbe.java"], check=True, timeout=45)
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
