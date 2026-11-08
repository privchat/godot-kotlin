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
import zipfile
from collections import defaultdict, deque
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
ANSWER = re.compile(r"^GODOT_K2_RECEIVER ([^\s]+) (true|false) (true|false)$", re.MULTILINE)
MEMBER = re.compile(r"^GODOT_K2_MEMBER ([14]) ([^\s]+) (-|buffer\.kt|overlay-[0-7]\.kt|indexed-[0-9]{1,3}\.kt) ([0-9]+)$", re.MULTILINE)
LOOKUP = re.compile(r"[0-9]{1,6}:[0-9]{1,6}")
PACKAGE = re.compile(r"(?m)^\s*package\s+([\w.]+)")
IMPORT = re.compile(r"(?m)^\s*import\s+([\w.]+\*?)")
HIDDEN_TEXT = re.compile(r"""(?s)/\*.*?\*/|//[^\r\n]*|"{3}.*?"{3}|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'""")
IDENTIFIER = re.compile(r"[^\W\d]\w*")
DECLARATION = re.compile(r"\b(?:class|interface|object|typealias|val|var)\s+([^\W\d]\w*)|"
                         r"\bfun\s+[^(){}=;\n]*?\b([^\W\d]\w*)\s*\(")
GRADLE_ROOTS = ".godot/kotlin-source-roots.txt"
KOTLIN_VERSION = re.compile(r'kotlin\("multiplatform"\) version "([^"]+)"')

BINARY_CANDIDATE = re.compile(r"^GODOT_K2_BINARY_CANDIDATE ([0-9a-f]{64})$", re.MULTILINE)
BINARY = re.compile(r"^GODOT_K2_BINARY ([A-Za-z0-9_-]+) ([^\s]+) ([0-9]+) ([0-9]+) ([0-9]+)$", re.MULTILINE)
STDLIB_ARCHIVES = {"2.4.21": (
    "10b80809a548bc0e8def867889c10428ff5cb03779b18d0d79593873d38d3efa",
    "3c378d554692ececce8c489d6bdca154a2758e7f355b760c16d9abc20aa93bd4",
)}
STDLIB_IR_FILES = (
    "manifest", "ir/files.knf", "ir/fileEntries.knf", "ir/irDeclarations.knd", "ir/signatures.knt", "ir/strings.knt",
)
STDLIB_PATHS = {
    "libraries/stdlib/common/src/": "commonMain/",
    "libraries/stdlib/src/kotlin/": "commonMain/kotlin/",
    "libraries/stdlib/native-wasm/src/": "nativeWasmMain/",
    "libraries/stdlib/unsigned/src/": "commonMain/",
    "kotlin-native/runtime/src/main/kotlin/": "nativeMain/",
}


def stdlib_source(compiler, pin, record):
    encoded_path, name, start, end, line = record
    ir_path = base64.urlsafe_b64decode(encoded_path + "=" * (-len(encoded_path) % 4)).decode("utf-8")
    paths = [prefix + ir_path.removeprefix(origin) for origin, prefix in STDLIB_PATHS.items()
             if ir_path.startswith(origin)]
    if len(paths) != 1:
        return ""
    entry = paths[0]
    if (not IDENTIFIER.fullmatch(name) or not entry.endswith(".kt")
            or any(not part or part.startswith(".") for part in entry.split("/"))):
        return ""
    root = compiler.resolve().parents[1]
    archive = root / "sources/kotlin-stdlib-native-sources.zip"
    source_digest, ir_digest = STDLIB_ARCHIVES[pin]
    try:
        ir = hashlib.sha256()
        for ir_file in STDLIB_IR_FILES:
            with (root / "klib/common/stdlib/default" / ir_file).open("rb") as stream:
                data = stream.read(2 * 1024 * 1024 + 1)
                if len(data) > 2 * 1024 * 1024:
                    return ""
                ir.update(hashlib.sha256(data).digest())
        if ir.hexdigest() != ir_digest:
            return ""
        with archive.open("rb") as stream:
            if stream.seek(0, os.SEEK_END) > 4 * 1024 * 1024:
                return ""
            stream.seek(0)
            if hashlib.sha256(stream.read()).hexdigest() != source_digest:
                return ""
            stream.seek(0)
            with zipfile.ZipFile(stream) as sources:
                member = sources.getinfo(entry)
                if member.file_size > 256_000:
                    return ""
                content = sources.read(member)
    except (KeyError, OSError, zipfile.BadZipFile):
        return ""
    # KLIB offsets are UTF-16 code units. Validate both the file line and the declaration
    # span against the pinned archive, then send only the read-only source snapshot.
    start, end, line = int(start), int(end), int(line)
    source = content.decode("utf-8").encode("utf-16-le")
    if not 0 <= start < end <= len(source) // 2:
        return ""
    before = source[:start * 2].decode("utf-16-le")
    declaration = source[start * 2:end * 2].decode("utf-16-le")
    if before.count("\n") + 1 != line or not re.match(
            r"fun\s+[^=;{\n]*\b" + re.escape(name) + r"\s*\(", declaration):
        return ""
    return f"LIB\tstdlib/{entry}\t{line}\t{base64.b64encode(content).decode('ascii')}"


def infer(sources, output, env, overlay_count):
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

    env.pop("GODOT_KOTLIN_COMPLETION_STDLIB", None)
    if env.get("GODOT_KOTLIN_COMPLETION_LOOKUP") and pin in STDLIB_ARCHIVES:
        env["GODOT_KOTLIN_COMPLETION_STDLIB"] = str(compiler.resolve().parents[1] / "klib/common/stdlib")

    # The first pass sees the whole selected project index. On a binary lookup, unrelated
    # source errors may prevent IR generation. Retry against the deployed libraries and
    # editor buffers only, and accept the IR coordinates if FIR selects the same signature.
    deadline = time.monotonic() + 15

    def compile_sources(inputs):
        process = subprocess.Popen([compiler, "-produce", "library", "-module-name", "godot_editor_probe",
                                    "-library", klib, "-library", interop, "-friend-modules", klib,
                                    f"-Xplugin={plugin}", *inputs, "-o", output], env=env,
                                   stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True,
                                   start_new_session=True)
        while True:
            try:
                stdout, _ = process.communicate(timeout=0.2)
                return process.returncode, stdout
            except subprocess.TimeoutExpired:
                if time.monotonic() >= deadline or not source.is_file():
                    try:
                        os.killpg(process.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    process.communicate()
                    return -1, ""

    exit_code, stdout = compile_sources(sources)
    members = sorted(set(MEMBER.findall(stdout)))
    if env.get("GODOT_KOTLIN_COMPLETION_LOOKUP"):
        if exit_code not in (0, 1) or len(members) != 1:
            return ""
        result = "LOOKUP false false\n" + " ".join(members[0])
        binary = set(BINARY.findall(stdout))
        candidate = set(BINARY_CANDIDATE.findall(stdout))
        if (not binary and exit_code == 1 and members[0][2] == "-" and len(candidate) == 1
                and len(sources) > overlay_count and time.monotonic() < deadline and source.is_file()):
            retry_exit, retry = compile_sources(sources[:overlay_count])
            if retry_exit == 0 and set(BINARY_CANDIDATE.findall(retry)) == candidate:
                exit_code = retry_exit
                binary = set(BINARY.findall(retry))
        if exit_code == 0 and members[0][2] == "-" and len(candidate) == 1 and len(binary) == 1:
            attached = stdlib_source(compiler, pin, binary.pop())
            if attached:
                result += "\n" + attached
        return result
    types = set(ANSWER.findall(stdout))
    if exit_code not in (0, 1) or len(types) != 1:
        return ""
    class_name, nullable, source_class = types.pop()
    if len(members) > 4096:
        return ""
    return "\n".join([f"{class_name} {nullable} {source_class}", *(" ".join(member) for member in members)])


def gradle_roots(project):
    manifest = project / GRADLE_ROOTS
    try:
        if manifest.resolve() != manifest:
            return []
        fd = os.open(manifest, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, "rb") as stream:
            if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
                return []
            data = stream.read(16_385)
        if len(data) > 16_384:
            return []
        header, *roots = data.decode("utf-8").splitlines()
        return roots[:32] if header == "godot-kotlin-source-roots-v1" else []
    except (OSError, ValueError, UnicodeError):
        return []


def source_roots(project, configured):
    # Treat the Gradle manifest as an untrusted list and apply the same containment rules as launch roots.
    roots = []
    parts = configured.split(os.pathsep) if configured else []
    for entry in ["scripts", *parts[:16], *gradle_roots(project)]:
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


@dataclass
class SourceHeader:
    package: str
    imports: set[str]
    names: set[str]
    references: set[str]


def source_header(content):
    header = HIDDEN_TEXT.sub(" ", content[:16_384].decode("utf-8", errors="replace"))
    package = PACKAGE.search(header)
    imports = set(IMPORT.findall(header))
    names = {left or right for left, right in DECLARATION.findall(header)}
    return SourceHeader(package.group(1) if package else "", imports, names, set(IDENTIFIER.findall(header)))


@dataclass
class IndexedSource:
    path: Path
    resource: str
    header: SourceHeader
    metadata: os.stat_result
    digest: str | None


def prioritize_sources(indexed, overlays, prefix):
    packages = defaultdict(list)
    declarations = defaultdict(list)
    for index, source in enumerate(indexed):
        packages[source.header.package].append(index)
        for name in source.header.names:
            declarations[source.header.package, name].append(index)

    priorities = {}
    queue = deque((header, 0) for header in overlays)
    known_packages = set()
    for header in overlays:
        known_packages.add(header.package)
        known_packages.update(name.rpartition(".")[0] for name in header.imports)
    if prefix:
        for package in sorted(known_packages):
            for index in packages[package]:
                if any(name.startswith(prefix) for name in indexed[index].header.names):
                    priorities[index] = 0
                    queue.append((indexed[index].header, 1))

    while queue and len(priorities) < 256:
        header, distance = queue.popleft()
        if distance >= 8:
            continue
        imports = {name.rpartition(".")[0] for name in header.imports if name.endswith(".*")}
        candidates = set()
        for name in sorted(header.references):
            for package in (header.package, *sorted(imports)):
                candidates.update(declarations.get((package, name), ()))
        for imported in header.imports:
            package, _, name = imported.rpartition(".")
            if name != "*":
                candidates.update(declarations.get((package, name), ()))
            known_packages.add(package)
        known_packages.add(header.package)
        for index in sorted(candidates):
            if index not in priorities:
                priorities[index] = distance
                queue.append((indexed[index].header, distance + 1))

    # Preserve all files in small projects and fill unused capacity from relevant packages
    # when lexical discovery cannot see a declaration.
    preferred = range(len(indexed)) if len(indexed) <= 256 else (
        index for index, source in enumerate(indexed)
        if index in priorities or source.header.package in known_packages or source.digest is not None
    )
    return [indexed[index] for index in sorted(preferred, key=lambda index: priorities.get(index, 9))]


def project_sources(project, paths, scratch, overlays, configured="", prefix=""):
    excluded = set(paths)
    headers = [source_header(overlay.read_bytes()) for overlay in overlays]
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
                        header = source_header(stream.read(16_384))
                        if resource in excluded:
                            stream.seek(0)
                            digest = hashlib.sha256(stream.read(2 * 1024 * 1024 + 1)).hexdigest()
                        else:
                            digest = None
                    indexed.append(IndexedSource(candidate, resource, header, metadata, digest))
                except OSError:
                    continue
        covered_roots.add(root)

    selected = {}
    seen_content = {source.digest for source in indexed if source.digest is not None}
    remaining = 2 * 1024 * 1024
    for source in prioritize_sources(indexed, headers, prefix):
        candidate, resource, metadata, digest = source.path, source.resource, source.metadata, source.digest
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
                prefix = ""
                if paths and paths[0].startswith("--prefix="):
                    prefix = paths.pop(0).removeprefix("--prefix=")
                    if len(prefix) > 256 or not IDENTIFIER.fullmatch(prefix):
                        raise ValueError("invalid Kotlin completion prefix")
                if paths and paths[0].startswith("--lookup="):
                    lookup = paths.pop(0).removeprefix("--lookup=")
                    if not LOOKUP.fullmatch(lookup):
                        raise ValueError("invalid Kotlin lookup offset")
                    env["GODOT_KOTLIN_COMPLETION_LOOKUP"] = lookup
                try:
                    indexed = project_sources(project, paths, scratch, sources, configured, prefix) if project is not None else {}
                except OSError:
                    indexed = {}
                result = infer([*sources, *indexed], scratch / "probe", env, len(sources))
                if result:
                    referenced = {fields[2] for row in result.splitlines()[1:]
                                  if len(fields := row.split(" ")) == 4}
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
