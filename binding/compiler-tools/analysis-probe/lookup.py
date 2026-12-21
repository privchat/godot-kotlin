#!/usr/bin/env python3
"""Run one standalone source lookup inside the compiler host's bounded child group."""

import hashlib
import io
import os
from pathlib import Path
import subprocess
import sys
import zipfile

from run import PROBE, verified_classpath


LOOKUP_SOURCES = ("NativeAnalysisSession.java", "NativeSourceLookup.java")
HELPER_PATH_ENV = "GODOT_KOTLIN_COMPLETION_ANALYSIS_HELPER"
HELPER_HASH_ENV = "GODOT_KOTLIN_COMPLETION_ANALYSIS_HELPER_SHA256"
SOURCE_WITNESS = "META-INF/godot-kotlin-analysis-source.sha256"
MAX_HELPER_BYTES = 4 * 1024 * 1024


def source_fingerprint(source_dir):
    digest = hashlib.sha256()
    for name in (*LOOKUP_SOURCES, "dependencies.sha256"):
        digest.update(name.encode("ascii") + b"\0")
        digest.update((source_dir / name).read_bytes())
        digest.update(b"\0")
    return digest.hexdigest()


def compile_lookup(jdk, classpath, source_dir, classes):
    subprocess.run([jdk / "bin/javac", "--release", "17", "-cp", os.pathsep.join(classpath),
                    "-d", classes, *(source_dir / name for name in LOOKUP_SOURCES)], check=True)


def prepare_helper(dependencies, jdk, work):
    sources = work / "source"
    sources.mkdir()
    for name in (*LOOKUP_SOURCES, "dependencies.sha256"):
        (sources / name).write_bytes((PROBE / name).read_bytes())
    snapshot = work / "dependencies"
    snapshot.mkdir()
    classpath = verified_classpath(dependencies, snapshot)
    if (sources / "dependencies.sha256").read_bytes() != (PROBE / "dependencies.sha256").read_bytes():
        raise ValueError("Analysis API dependency pin changed during preparation")
    classes = work / "classes"
    classes.mkdir()
    compile_lookup(jdk, classpath, sources, classes)
    helper = work / "analysis-helper.jar"
    with zipfile.ZipFile(helper, "x", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(SOURCE_WITNESS, source_fingerprint(sources))
        for compiled in sorted(classes.glob("*.class")):
            archive.write(compiled, compiled.name)
    print(hashlib.sha256(helper.read_bytes()).hexdigest(), flush=True)


def snapshot_helper(scratch):
    # The launcher supplies the digest independently of the path. Load only the
    # checked bytes from this request's private copy, alongside checked dependency jars.
    with Path(os.environ[HELPER_PATH_ENV]).open("rb") as artifact:
        data = artifact.read(MAX_HELPER_BYTES + 1)
    if len(data) > MAX_HELPER_BYTES or hashlib.sha256(data).hexdigest() != os.environ.get(HELPER_HASH_ENV):
        raise ValueError("Analysis API helper did not match the launcher digest")
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        witness = archive.getinfo(SOURCE_WITNESS)
        if witness.file_size != 64 or archive.read(witness).decode("ascii") != source_fingerprint(PROBE):
            raise ValueError("Analysis API helper did not match the current sources")
    target = scratch / "analysis-helper.jar"
    with target.open("xb") as artifact:
        artifact.write(data)
    return target


def main():
    if len(sys.argv) == 5 and sys.argv[1] == "--prepare-helper":
        prepare_helper(*map(Path, sys.argv[2:]))
        return
    source, scratch, dependencies, jdk, konan, build = map(Path, sys.argv[1:7])
    start, end = sys.argv[7:9]
    snapshot = scratch / "dependencies"
    snapshot.mkdir()
    classpath = verified_classpath(dependencies, snapshot)
    if HELPER_PATH_ENV in os.environ:
        classes = snapshot_helper(scratch)
    else:
        classes = scratch
        compile_lookup(jdk, classpath, PROBE, classes)
    java = jdk / "bin/java"
    # This JVM serves one lookup. Avoid optimizing hot paths after the answer is ready.
    os.execv(java, [java, "-XX:TieredStopAtLevel=1", "-Djava.awt.headless=true", "-cp", os.pathsep.join([*classpath, str(classes)]),
                    "NativeSourceLookup", source, konan, build, start, end, *sys.argv[9:]])


if __name__ == "__main__":
    main()
