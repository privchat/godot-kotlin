#!/usr/bin/env python3
"""Exercise Kotlin completion and, optionally, the patched remote Errors tree headlessly."""

import argparse
import hashlib
import json
import os
import re
import shutil
from pathlib import Path
import subprocess
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]


def attached_library(scratch, env):
    pin = re.search(r'kotlin\("multiplatform"\) version "([^"]+)"',
                    (ROOT / "binding/build.gradle.kts").read_text()).group(1)
    konan = Path(env.get("KONAN_DATA_DIR", Path.home() / ".konan"))
    compiler = Path(env.get("GODOT_KOTLIN_COMPLETION_KONANC",
                            konan / f"kotlin-native-prebuilt-macos-aarch64-{pin}/bin/konanc"))
    java = Path("/opt/homebrew/opt/openjdk@17/libexec/openjdk.jdk/Contents/Home")
    compiler_env = dict(env)
    if "JAVA_HOME" not in compiler_env and java.is_dir():
        compiler_env["JAVA_HOME"] = str(java)

    source_root = scratch / "external"
    declaration = source_root / "p5233/External.kt"
    declaration.parent.mkdir(parents=True)
    declaration.write_text("""package p5233.external

fun String.p5233Format(value: Int): String = "int:" + value
fun String.p5233Format(value: String): String = "text:" + value
""")
    library = scratch / "external.klib"
    subprocess.run([compiler, "-produce", "library", "-module-name", "p5233_external",
                    f"-Xklib-relative-path-base={source_root.resolve()}", declaration.resolve(), "-o", library],
                   check=True, env=compiler_env, timeout=30)
    sources = scratch / "external-sources.zip"
    with zipfile.ZipFile(sources, "w") as archive:
        archive.write(declaration, "attached/p5233/External.kt")
    pair = {
        "id": "external",
        "klib": str(library),
        "klib_sha256": hashlib.sha256(library.read_bytes()).hexdigest(),
        "sources": str(sources),
        "sources_sha256": hashlib.sha256(sources.read_bytes()).hexdigest(),
        "archive_prefix": "attached",
    }
    manifest = scratch / "attachments.json"
    manifest.write_text(json.dumps({"version": 1, "libraries": [pair]}))

    # Test the same executable host with a wrong binary digest, wrong archive digest,
    # and a correctly hashed but coordinate-mismatched archive.
    mismatched = scratch / "misaligned-sources.zip"
    with zipfile.ZipFile(mismatched, "w") as archive:
        archive.writestr("attached/p5233/External.kt", "\n" + declaration.read_text())
    buffer = scratch / "buffer.kt"
    content = 'import p5233.external.p5233Format\nfun inspect() = "sample".p5233Format(7)\n'
    buffer.write_text(content)
    start = content.rindex("p5233Format")
    output = scratch / "answer"
    empty_project = scratch / "empty-project"
    empty_project.mkdir()
    invalid = scratch / "invalid-attachments.json"
    for override in (
        {"klib_sha256": "0" * 64},
        {"sources_sha256": "0" * 64},
        {"sources": str(mismatched), "sources_sha256": hashlib.sha256(mismatched.read_bytes()).hexdigest()},
    ):
        invalid.write_text(json.dumps({"version": 1, "libraries": [pair | override]}))
        subprocess.run([env["GODOT_KOTLIN_COMPLETION_HOST"], buffer, output, empty_project,
                        f"--lookup={start}:{start + len('p5233Format')}", "res://scripts/debug_store.kt"],
                       check=True, env=dict(env, GODOT_KOTLIN_COMPLETION_LIBRARY_ATTACHMENTS=str(invalid)),
                       timeout=20)
        answer = output.read_text()
        if "LIB\t" in answer or ("sources" in override) != ("1 p5233Format - 0" in answer):
            raise RuntimeError("third-party source attachment accepted invalid provenance or coordinates")
    print("KOTLIN_COMPILER_ATTACHMENT_REFUSALS binary_digest=true source_digest=true coordinates=true")
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mixed-errors-engine", type=Path, help="editor built with the mixed Errors and native highlighter patches")
    parser.add_argument("--compiler", action="store_true", help="also exercise real K2 analysis of an unsaved buffer")
    args = parser.parse_args()
    probes = [
        ("kcompletion", ROOT / "tools/Godot.app/Contents/MacOS/Godot", "KOTLIN_COMPLETION_RESULT"),
    ]
    if args.compiler:
        probes.append(("kcompilercompletion", ROOT / "tools/Godot.app/Contents/MacOS/Godot",
                       "KOTLIN_COMPILER_COMPLETION_RESULT"))
    if args.mixed_errors_engine:
        engine = args.mixed_errors_engine.resolve()
        probes.extend([
            ("kmixederrors", engine, "KOTLIN_MIXED_ERRORS_RESULT"),
            ("knativehighlight", engine, "KOTLIN_NATIVE_HIGHLIGHT_RESULT"),
        ])
    for mode, source_engine, marker in probes:
        with tempfile.TemporaryDirectory(prefix="godot-kotlin-editor-tooling-") as directory:
            scratch = Path(directory)
            if mode in ("kcompletion", "kcompilercompletion"):
                app = scratch / "Godot.app"
                subprocess.run(["cp", "-cR", source_engine.parents[2], app], check=True)
                engine = app / "Contents/MacOS/Godot"
            else:
                engine = scratch / "Godot"
                shutil.copy2(source_engine, engine)
            (scratch / "_sc_").touch()
            project = scratch / "project"
            subprocess.run(["cp", "-cR", ROOT / "test-project", project], check=True)
            settings = project / "project.godot"
            if mode == "kmixederrors":
                with settings.open("a") as config:
                    config.write('\n[editor]\nrun/main_run_args="--headless"\n')
            if mode == "knativehighlight":
                (project / "native_highlight_probe.gd").write_text("extends Node # orange\n")
            env = dict(os.environ, GODOT_KOTLIN_EDITOR_PROBE=mode)
            if mode == "kcompilercompletion":
                env["GODOT_KOTLIN_COMPLETION_HOST"] = str(ROOT / "binding/compiler-tools/editor-completion/host.py")
                env["GODOT_KOTLIN_COMPLETION_LIBRARY_ATTACHMENTS"] = str(attached_library(scratch, env))
                sources = project / "p5230-kotlin-sources"
                sources.mkdir()
                (sources / "ProjectExtensions.kt").write_text("""package test.project
fun <T : CharSequence> List<T>.p5230IndexedGeneric() = size
fun <T : Number> List<T>.p5230IndexedWrongBound() = size
val List<String>.p5230IndexedProperty: Int get() = size
""")
                discovered = project / "gradle-custom/native-kotlin"
                discovered.mkdir(parents=True)
                cache = project / ".godot"
                cache.mkdir(exist_ok=True)
                (cache / "kotlin-source-roots.txt").write_text(
                    "godot-kotlin-source-roots-v1\ngradle-custom/native-kotlin\n../outside-sources\n")
                library = discovered / "zz-library"
                library.mkdir()
                (library / "Library.kt").write_text("""package p5231.library
fun List<String>.p5231LibraryLabel() = label()
""")
                (library / "Dependencies.kt").write_text("""package p5231.library
fun label() = intermediateLabel()
""")
                (library / "Intermediate.kt").write_text("""package p5231.library
import p5231.dependency.libraryLabel
fun intermediateLabel() = libraryLabel()
""")
                (library / "Transitive.kt").write_text("""package p5231.dependency
fun libraryLabel() = "library source"
""")
                noise = discovered / "aa-unrelated"
                noise.mkdir()
                for index in range(320):
                    (noise / f"File{index}.kt").write_text(f"package p5231.library\nclass Unrelated{index} {{ fun label() = 0 }}\n")
                shutil.copy2(project / "scripts/chain_middle.kt", sources / "DeploymentMirror.kt")
                outside = scratch / "outside-sources"
                outside.mkdir()
                escaped = outside / "Escaped.kt"
                escaped.write_text("package test.project\nfun List<String>.p5230IndexedEscape() = size\n")
                (sources / "Escaped.kt").symlink_to(escaped)
                ignored = sources / "ignored"
                ignored.mkdir()
                (ignored / ".gdignore").touch()
                (ignored / "Hidden.kt").write_text("package test.project\nfun List<String>.p5230IndexedHidden() = size\n")
                env["GODOT_KOTLIN_COMPLETION_SOURCE_ROOTS"] = os.pathsep.join(
                    ("p5230-kotlin-sources", "../outside-sources", str(outside)))
            elif mode == "kcompletion":
                env.pop("GODOT_KOTLIN_COMPLETION_HOST", None)
            # K2 indexes project sources in another process. A headless frame count is not
            # a wall-clock deadline for the compiler and can expire while it is still running.
            watchdog = [] if mode == "kcompilercompletion" else ["--quit-after", "6000"]
            result = subprocess.run(
                [engine, "--headless", "--editor", "--path", project, *watchdog],
                capture_output=True, text=True, timeout=165 if mode == "kcompilercompletion" else 120,
                env=env,
            )
        output = result.stdout + result.stderr
        log = ROOT / "logs/development" / f"{mode}.log"
        log.write_text(output + f"\n[exit {result.returncode}]\n")
        if result.returncode or f"{marker} failures=0" not in result.stdout:
            raise RuntimeError(f"{mode} failed; see {log}")
        if mode in ("kcompletion", "kcompilercompletion"):
            unexpected = [
                line for line in output.splitlines()
                if "ERROR:" in line or "Leaked instance" in line or "leaked at exit" in line
                or ("[godot-kotlin] save " in line and not line.endswith(" result=0"))
            ]
            if unexpected:
                raise RuntimeError(f"{mode} reported errors after navigation: {unexpected[0]}; see {log}")
        print(f"{mode}: {marker} failures=0")


if __name__ == "__main__":
    main()
