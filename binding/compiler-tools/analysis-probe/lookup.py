#!/usr/bin/env python3
"""Run one standalone source lookup inside the compiler host's bounded child group."""

import os
from pathlib import Path
import subprocess
import sys

from run import PROBE, verified_classpath


def main():
    source, scratch, dependencies, jdk, konan, build = map(Path, sys.argv[1:7])
    start, end = sys.argv[7:9]
    snapshot = scratch / "dependencies"
    snapshot.mkdir()
    classpath = verified_classpath(dependencies, snapshot)
    subprocess.run([jdk / "bin/javac", "--release", "17", "-cp", os.pathsep.join(classpath),
                    "-d", scratch, PROBE / "NativeAnalysisSession.java", PROBE / "NativeSourceLookup.java"],
                   check=True)
    java = jdk / "bin/java"
    os.execv(java, [java, "-Djava.awt.headless=true", "-cp", os.pathsep.join([*classpath, str(scratch)]),
                    "NativeSourceLookup", source, konan, build, start, end, *sys.argv[9:]])


if __name__ == "__main__":
    main()
