#!/usr/bin/env python3
"""Run the pinned Native K2 frontend for one unsaved editor request."""

import base64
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
LOOKUP = re.compile(r"[0-9]{1,6}:[0-9]{1,6}")
PACKAGE = re.compile(r"(?m)^\s*package\s+([\w.]+)")
IMPORT = re.compile(r"(?m)^\s*import\s+([\w.]+\*?)")
LEADING_COMMENT = re.compile(r"(?s)/\*.*?\*/|//[^\r\n]*")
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
    members = sorted(set(MEMBER.findall(stdout)))
    if env.get("GODOT_KOTLIN_COMPLETION_LOOKUP"):
        if process.returncode not in (0, 1) or len(members) != 1:
            return ""
        return "LOOKUP false false\n" + " ".join(members[0])
    types = set(ANSWER.findall(stdout))
    if process.returncode not in (0, 1) or len(types) != 1:
        return ""
    class_name, nullable, source_class = types.pop()
    if len(members) > 4096:
        return ""
    return "\n".join([f"{class_name} {nullable} {source_class}", *(" ".join(member) for member in members)])


def source_roots(project, configured):
    # Supplemental roots are chosen by the launching user, never by project contents.
    roots = []
    parts = configured.split(os.pathsep) if configured else []
    for entry in ["scripts", *parts[:16]]:
        path = Path(entry)
        if not entry or path.is_absolute() or ".." in path.parts:
            continue
        root = project / path
        if (root.resolve() != root or not root.is_dir()
                or any(part.startswith(".") for part in path.parts)):
            continue
        if any((ancestor / ".gdignore").exists() for ancestor in [root, *root.parents]
               if ancestor.is_relative_to(project)):
            continue
        if not any(root.is_relative_to(previous) for previous in roots):
            roots.append(root)
    return roots


def source_header(content):
    header = LEADING_COMMENT.sub("", content[:16_384].decode("utf-8", errors="replace"))
    package = PACKAGE.search(header)
    imports = {item.rsplit(".", 1)[0] if "." in item else "" for item in IMPORT.findall(header)}
    return package.group(1) if package else "", imports


def project_sources(project, paths, scratch, overlays, configured=""):
    excluded = set(paths)
    active_package, imports = source_header(overlays[0].read_bytes())
    for overlay in overlays[1:]:
        package, dependencies = source_header(overlay.read_bytes())
        imports.update(dependencies)
        imports.add(package)
    indexed = []
    seen_paths = set()
    entries = 0
    deadline = time.monotonic() + 4
    covered_roots = set()
    for root in source_roots(project, configured):
        if entries > 32_768 or time.monotonic() >= deadline:
            break
        for directory, folders, files, directory_fd in os.fwalk(root, follow_symlinks=False):
            entries += len(folders) + len(files)
            if entries > 32_768 or time.monotonic() >= deadline or not overlays[0].is_file():
                break
            base = Path(directory)
            folders[:] = sorted(folder for folder in folders if not folder.startswith(".")
                                and base / folder not in covered_roots
                                and not (base / folder / ".gdignore").exists())
            if len(base.relative_to(root).parts) >= 16:
                folders.clear()
            for name in sorted(files):
                if time.monotonic() >= deadline:
                    break
                candidate = base / name
                resource = "res://" + candidate.relative_to(project).as_posix()
                if (not name.endswith(".kt") or name.startswith(".") or resource in seen_paths
                        or any(ord(char) < 32 or ord(char) == 127 for char in resource)):
                    continue
                seen_paths.add(resource)
                try:
                    metadata = os.stat(name, dir_fd=directory_fd, follow_symlinks=False)
                    if not stat.S_ISREG(metadata.st_mode) or metadata.st_size > 2 * 1024 * 1024:
                        continue
                    fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory_fd)
                    with os.fdopen(fd, "rb") as stream:
                        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
                            continue
                        package, dependencies = source_header(stream.read(16_384))
                        if resource in excluded:
                            stream.seek(0)
                            digest = hashlib.sha256(stream.read(2 * 1024 * 1024 + 1)).hexdigest()
                        else:
                            digest = None
                    indexed.append((candidate, resource, package, dependencies, metadata, digest))
                except OSError:
                    continue
        covered_roots.add(root)

    # Small projects still see the entire index. For large trees, resolve imports
    # transitively so relevant sources get the bounded compiler budget first.
    tiers = {package: 1 for package in imports}
    tiers[active_package] = 0
    for distance in range(3):
        for _, _, package, dependencies, _, _ in indexed:
            if tiers.get(package) == distance:
                for dependency in dependencies:
                    tiers.setdefault(dependency, distance + 1)
    if len(indexed) > 256:
        indexed = [entry for entry in indexed if entry[2] in tiers or entry[5] is not None]
    indexed.sort(key=lambda entry: tiers.get(entry[2], 4))

    selected = {}
    seen_content = {entry[5] for entry in indexed if entry[5] is not None}
    remaining = 2 * 1024 * 1024
    for candidate, resource, _, _, metadata, digest in indexed:
        if len(selected) == 256:
            break
        if digest is not None or metadata.st_size > remaining:
            continue
        try:
            fd = os.open(candidate, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
            with os.fdopen(fd, "rb") as stream:
                actual = os.fstat(stream.fileno())
                if not stat.S_ISREG(actual.st_mode) or not os.path.samestat(metadata, actual):
                    continue
                content = stream.read(remaining + 1)
        except OSError:
            continue
        if len(content) > remaining:
            continue
        digest = hashlib.sha256(content).hexdigest()
        if digest in seen_content:
            continue
        seen_content.add(digest)
        remaining -= len(content)
        target = scratch / f"indexed-{len(selected)}.kt"
        target.write_bytes(content)
        selected[target] = (resource, digest)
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
                configured = os.environ.get("GODOT_KOTLIN_COMPLETION_SOURCE_ROOTS", "")
                paths = sys.argv[4:]
                env = os.environ.copy()
                env.pop("GODOT_KOTLIN_COMPLETION_LOOKUP", None)
                if paths and paths[0].startswith("--lookup="):
                    lookup = paths.pop(0).removeprefix("--lookup=")
                    if not LOOKUP.fullmatch(lookup):
                        raise ValueError("invalid Kotlin lookup offset")
                    env["GODOT_KOTLIN_COMPLETION_LOOKUP"] = lookup
                try:
                    indexed = project_sources(project, paths, scratch, sources, configured) if project is not None else {}
                except OSError:
                    indexed = {}
                result = infer([*sources, *indexed], scratch / "probe", env)
                if result:
                    referenced = {row.split(" ")[2] for row in result.splitlines()[1:]}
                    mappings = [f"FILE\t{path.name}\t{digest}\t{resource}"
                                for path, (resource, digest) in indexed.items() if path.name in referenced]
                    if env.get("GODOT_KOTLIN_COMPLETION_LOOKUP"):
                        for path in indexed:
                            if path.name not in referenced or path.stat().st_size > 256_000:
                                continue
                            encoded = base64.b64encode(path.read_bytes()).decode("ascii")
                            mappings.append(f"SOURCE\t{path.name}\t{encoded}")
                    result = "\n".join([result, *mappings])
    except (OSError, AttributeError, UnicodeError, ValueError):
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
