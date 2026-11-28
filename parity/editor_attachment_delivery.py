#!/usr/bin/env python3
"""Exercise the actual attachment receipt processes without building the native editor bridge."""
import hashlib
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
from unittest.mock import patch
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

        def verify(expected, selected_project=project):
            final.unlink(missing_ok=True)
            subprocess.run([HOST, "--verify-inputs", source, stamps, selected_project, final, digest,
                            "--attachment-identities-only"], check=True, env=env, timeout=5)
            assert final.is_file() == expected, selected_project
            if expected:
                assert final.read_text() == digest

        stage()
        verify(True)
        other_project = root / "other-project"
        other_project.mkdir()
        verify(False, other_project)
        verify(False, Path("project"))

        stable_witness = stamps.read_bytes()
        document = json.loads(stable_witness)
        stamps.write_bytes(json.dumps(document, indent=2).replace("\n", "\r\n").encode())
        verify(True)
        stamps.write_bytes(b'{"answer":"duplicate",' + stable_witness[1:])
        verify(False)
        document["paths"]["/refused\r\npath"] = None
        stamps.write_text(json.dumps(document))
        verify(False)

        stamps.write_bytes(stable_witness)
        partial = stamps.with_suffix(".partial")
        stamps.replace(partial)
        verify(False)
        partial.replace(stamps)

        verify_stamps = host["verify_delivery_stamps"]
        real_identity = host["attachment_path_identity"]
        input_text = source.read_bytes()
        checked_paths = []

        def cancel_after_first_path(filename):
            checked_paths.append(filename)
            identity = real_identity(filename)
            source.unlink(missing_ok=True)
            return identity

        final.unlink(missing_ok=True)
        args = [str(HOST), "--verify-inputs", str(source), str(stamps), str(project), str(final), digest,
                "--attachment-identities-only"]
        with patch.object(sys, "argv", args), patch.dict(verify_stamps.__globals__,
                                                         attachment_path_identity=cancel_after_first_path):
            verify_stamps()
        assert len(checked_paths) == 1 and not final.exists(), checked_paths
        source.write_bytes(input_text)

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
        source.write_bytes(input_text)

        source_stamp = root / "source-stamp"

        def source_phase():
            receipt.unlink(missing_ok=True)
            subprocess.run([HOST, "--verify-inputs", source, answer, project, receipt, digest, "--source-stamp"],
                           check=True, env=env, timeout=5)
            assert receipt.read_text() == digest and source_stamp.is_file()

        def source_verify(expected, scope_project=project):
            final.unlink(missing_ok=True)
            subprocess.run([HOST, "--verify-inputs", source, source_stamp, scope_project, final, digest,
                            "--source-scope-only"], check=True, env=env, timeout=5)
            assert final.is_file() == expected

        scripts = project / "scripts"
        scripts.mkdir()
        selected = scripts / "Selected.kt"
        selected.write_text("fun target(value: Any) = 2")
        selected_digest = sha256(selected)
        index = [(item, "res://") for item in host["source_roots"](project, "", roots)]
        scope = host["verified_source_census"](project, index, roots, source)
        answer.write_text(f"LOOKUP false false\nROOTS\t{scope}\nATTACHMENTS\t{inputs}\n")
        digest = sha256(answer)
        source_phase()
        source_verify(True)
        alias = root / "project-alias"
        alias.symlink_to(project, target_is_directory=True)
        source_verify(True, alias)
        added = scripts / "Competing.kt"
        added.write_text("fun target(value: Int) = 3")
        source_verify(False)
        assert sha256(selected) == selected_digest
        added.unlink()
        source_verify(True)

        # A coordinate into project source can depend on linked libraries for its overload.
        # Change only the attachment model after the content verification already succeeded.
        original_manifest = manifest.read_bytes()
        manifest.write_text('{"version":1,"libraries":[]}')
        source_verify(False)
        manifest.write_bytes(original_manifest)
        source_phase()
        source_verify(True)
        previous = sources.stat()
        sources.write_bytes(replacement_bytes)
        os.utime(sources, ns=(previous.st_atime_ns, previous.st_mtime_ns))
        assert sources.stat().st_size == previous.st_size and sources.stat().st_ino == previous.st_ino
        source_verify(False)
        sources.write_bytes(original_archive.read_bytes())
        source_phase()
        source_verify(True)

        before = selected.stat()
        selected.write_text("fun target(value: Any) = 3")
        os.utime(selected, ns=(before.st_atime_ns, before.st_mtime_ns))
        assert selected.stat().st_ino == before.st_ino and selected.stat().st_size == before.st_size
        source_verify(False)

        source.unlink()
        source_verify(False)

    print("EDITOR_ATTACHMENT_DELIVERY stable=true equal_size_zip_replaced=true inplace_zip_rewritten=true "
          "new_manifest=true wrong_project_refused=true crlf_accepted=true malformed_witness_refused=true "
          "half_write_refused=true cancelled=true no_extra_metadata_after_cancel=true "
          "source_stable=true source_alias=true source_added_refused=true source_equal_size_rewrite_refused=true source_cancelled=true "
          "source_attachment_manifest_refused=true source_attachment_equal_size_rewrite_refused=true")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
