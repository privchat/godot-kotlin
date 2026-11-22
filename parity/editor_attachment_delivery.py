#!/usr/bin/env python3
"""Exercise the actual attachment receipt processes without building the native editor bridge."""
import hashlib
import json
import os
from pathlib import Path
import runpy
import subprocess
import tempfile
import zipfile

HOST = Path(__file__).resolve().parents[1] / "binding/compiler-tools/editor-completion/host.py"


def archive(path, source):
    with zipfile.ZipFile(path, "w") as package:
        package.writestr(zipfile.ZipInfo("Source.kt"), source)


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    host = runpy.run_path(str(HOST))
    with tempfile.TemporaryDirectory(prefix="godot-kotlin-attachment-delivery-") as workspace:
        root = Path(workspace).resolve()
        project = root / "project"
        project.mkdir()
        source = root / "buffer.kt"
        source.write_text("package test\nfun caller() = target()\n")
        build = root / "build"
        discovered = build / "compiler-tools/gradle-dependencies"
        discovered.mkdir(parents=True)
        library = root / "attached.klib"
        library.write_bytes(b"fixture verifies pin identities without compiling")
        original_archive = root / "original.zip"
        archive(original_archive, "fun target() = 2\n")
        sources = root / "attached.zip"
        sources.write_bytes(original_archive.read_bytes())
        manifest = root / "attachments.json"
        manifest.write_text(json.dumps({"version": 1, "libraries": [{
            "id": "demo", "klib": str(library), "klib_sha256": sha256(library),
            "sources": str(sources), "sources_sha256": sha256(sources),
        }]}))
        answer = root / "answer"
        receipt = root / "verified"
        stamps = root / "attachment-stamps"
        final = root / "verified-attachments"
        roots = host["gradle_root_model"](project)
        index = [(item, "res://") for item in host["source_roots"](project, "", roots)]
        scope = host["verified_source_census"](project, index, roots, source)
        _, inputs = host["load_attachments"](str(manifest), None, build, {}, [])
        answer.write_text(f"LOOKUP false false\nROOTS\t{scope}\nATTACHMENTS\t{inputs}\n")
        digest = sha256(answer)
        env = dict(os.environ, GODOT_KOTLIN_COMPLETION_BUILD_DIR=str(build),
                   GODOT_KOTLIN_COMPLETION_LIBRARY_ATTACHMENTS=str(manifest))

        def stage():
            subprocess.run([HOST, "--verify-inputs", source, answer, project, receipt, digest, "--attachment-stamps"],
                           check=True, env=env, timeout=5)
            assert receipt.read_text() == digest and stamps.is_file()

        def verify(expected):
            final.unlink(missing_ok=True)
            subprocess.run([HOST, "--verify-inputs", source, stamps, project, final, digest, "--attachment-identities-only"],
                           check=True, env=env, timeout=5)
            assert final.is_file() == expected
            if expected:
                assert final.read_text() == digest

        stage()
        verify(True)

        replacement = root / "replacement.zip"
        archive(replacement, "\nfun target() = 2")
        previous = sources.stat()
        assert replacement.stat().st_size == previous.st_size
        os.utime(replacement, ns=(previous.st_atime_ns, previous.st_mtime_ns))
        replacement_bytes = replacement.read_bytes()
        replacement.replace(sources)
        assert sha256(sources) != sha256(original_archive) and receipt.read_text() == digest
        verify(False)

        sources.write_bytes(original_archive.read_bytes())
        stage()
        previous = sources.stat()
        sources.write_bytes(replacement_bytes)
        os.utime(sources, ns=(previous.st_atime_ns, previous.st_mtime_ns))
        assert sources.stat().st_ino == previous.st_ino
        verify(False)

        sources.write_bytes(original_archive.read_bytes())
        stage()
        (discovered / "attachments.json").write_text('{"version":1,"libraries":[]}')
        verify(False)

        (discovered / "attachments.json").unlink()
        stage()
        source.unlink()
        verify(False)

    print("EDITOR_ATTACHMENT_DELIVERY stable=true equal_size_zip_replaced=true inplace_zip_rewritten=true new_manifest=true cancelled=true")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
