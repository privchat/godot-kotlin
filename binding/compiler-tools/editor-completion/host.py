#!/usr/bin/env python3
"""Run the pinned Native K2 frontend for one unsaved editor request."""

import hashlib
import os
import re
import signal
import stat
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
ANSWER = re.compile(r"^GODOT_K2_RECEIVER ([^\s]+) (true|false) (true|false)$", re.MULTILINE)
MEMBER = re.compile(r"^GODOT_K2_MEMBER ([14]) ([^\s]+) (-|buffer\.kt|overlay-[0-7]\.kt|indexed-[0-9]{1,3}\.kt) ([0-9]+)$", re.MULTILINE)
KOTLIN_VERSION = re.compile(r'kotlin\("multiplatform"\) version "([^"]+)"')


def infer(sources, output, env):
    source = sources[0]
    build = Path(env.get("GODOT_KOTLIN_COMPLETION_BUILD_DIR", ROOT / "binding/build")).resolve()
    pin = KOTLIN_VERSION.search((ROOT / "binding/build.gradle.kts").read_text()).group(1)
    konan = Path(env.get("KONAN_DATA_DIR", Path.home() / ".konan"))
    compiler = Path(env.get("GODOT_KOTLIN_COMPLETION_KONANC",
                            konan / f"kotlin-native-prebuilt-macos-aarch64-{pin}/bin/konanc"))
    java = Path("/opt/homebrew/opt/openjdk@17/libexec/openjdk.jdk/Contents/Home")
    if "JAVA_HOME" not in env and java.is_dir():
        env["JAVA_HOME"] = str(java)

    native = build / "classes/kotlin/macosArm64/main"
    klib = native / "klib/godot-kotlin-binding"
    interop = native / "cinterop/godot-kotlin-binding-cinterop-godot"
    plugin = build / "compiler-tools/godot-editor-completion.jar"
    if not all(item.exists() for item in (compiler, klib, interop, plugin)):
        return ""

    # K2 reports the intentionally unresolved selector after the checker visits it. Exit 1 is expected.
    # The compiler only sees the temporary source and the already compiled project libraries.
    process = subprocess.Popen([compiler, "-produce", "library", "-module-name", "godot_editor_probe",
                                "-library", klib, "-library", interop, "-friend-modules", klib,
                                f"-Xplugin={plugin}", *sources, "-o", output], env=env,
                               stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True,
                               start_new_session=True)
    deadline = time.monotonic() + 15
    while True:
        try:
            stdout, _ = process.communicate(timeout=0.2)
            break
        except subprocess.TimeoutExpired:
            if time.monotonic() >= deadline or not source.is_file():
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                process.communicate()
                return ""
    types = set(ANSWER.findall(stdout))
    if process.returncode not in (0, 1) or len(types) != 1:
        return ""
    class_name, nullable, source_class = types.pop()
    members = sorted(set(MEMBER.findall(stdout)))
    if len(members) > 4096:
        return ""
    return "\n".join([f"{class_name} {nullable} {source_class}", *(" ".join(member) for member in members)])


def project_sources(project, paths, scratch):
    # Only scan the deployed script tree. It is the project namespace understood by Godot's Kotlin loader.
    root = project / "scripts"
    if not root.is_dir() or root.is_symlink() or (root / ".gdignore").exists():
        return {}
    excluded = set(paths)
    selected = {}
    remaining = 2 * 1024 * 1024
    entries = 0
    for directory, folders, files in os.walk(root):
        entries += len(folders) + len(files)
        if entries > 8192:
            return {}
        base = Path(directory)
        folders[:] = sorted(folder for folder in folders if not folder.startswith(".")
                            and not (base / folder).is_symlink() and not (base / folder / ".gdignore").exists())
        if len(base.relative_to(root).parts) >= 16 and folders:
            return {}
        for name in sorted(files):
            candidate = base / name
            resource = "res://" + candidate.relative_to(project).as_posix()
            if (not name.endswith(".kt") or name.startswith(".") or resource in excluded
                    or any(ord(char) < 32 or ord(char) == 127 for char in resource)
                    or candidate.is_symlink() or not candidate.is_file()):
                continue
            if len(selected) >= 256:
                return {}
            # Use the snapshot for the compiler and hash so an external rewrite cannot change its meaning.
            if not candidate.resolve().is_relative_to(root):
                continue
            fd = os.open(candidate, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
            with os.fdopen(fd, "rb") as stream:
                if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
                    continue
                content = stream.read(remaining + 1)
            if len(content) > remaining:
                return {}
            remaining -= len(content)
            indexed = scratch / f"indexed-{len(selected)}.kt"
            indexed.write_bytes(content)
            selected[indexed] = (resource, hashlib.sha256(content).hexdigest())
    return selected


def main():
    source, response = map(Path, sys.argv[1:3])
    project = Path(sys.argv[3]).resolve() if len(sys.argv) > 3 else None
    result = ""
    try:
        sources = [source, *sorted(source.parent.glob("overlay-*.kt"))]
        if len(sources) <= 9 and sum(item.stat().st_size for item in sources) <= 1024 * 1024:
            with tempfile.TemporaryDirectory(prefix="godot-kotlin-completion-") as temp:
                scratch = Path(temp)
                try:
                    indexed = project_sources(project, sys.argv[4:], scratch) if project is not None else {}
                except OSError:
                    indexed = {}
                result = infer([*sources, *indexed], scratch / "probe", os.environ.copy())
                if result:
                    referenced = {row.split(" ")[2] for row in result.splitlines()[1:]}
                    mappings = [f"FILE\t{path.name}\t{digest}\t{resource}"
                                for path, (resource, digest) in indexed.items() if path.name in referenced]
                    result = "\n".join([result, *mappings])
    except (OSError, AttributeError, UnicodeError):
        pass
    partial = response.with_suffix(".partial")
    try:
        if source.is_file():
            partial.write_text(result, encoding="utf-8")
            partial.replace(response)
    except FileNotFoundError:
        pass
    finally:
        if not source.is_file():
            # Shutdown may have raced with the atomic response. Remove any files the helper made.
            partial.unlink(missing_ok=True)
            response.unlink(missing_ok=True)
            try:
                response.parent.rmdir()
            except OSError:
                pass


if __name__ == "__main__":
    main()
