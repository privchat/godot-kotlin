#!/usr/bin/env python3
"""Run the pinned Native K2 frontend for one unsaved editor request."""

import base64
import errno
import hashlib
import io
import json
import os
import re
import signal
import stat
import subprocess
import sys
import tempfile
import time
import unicodedata
import zipfile
import zlib
from collections import defaultdict, deque
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, replace
from pathlib import Path
from typing import NamedTuple

ROOT = Path(__file__).resolve().parents[3]
ANSWER = re.compile(r"^GODOT_K2_RECEIVER ([^\s]+) (true|false) (true|false)$", re.MULTILINE)
SOURCE_WRITE = re.compile(r"^GODOT_K2_SOURCE_WRITE (buffer\.kt|overlay-[0-7]\.kt|indexed-[0-9]{1,3}\.kt) (\d{1,6})$", re.MULTILINE)
STANDARD_LAZY = re.compile(r"^GODOT_K2_STANDARD_LAZY (\d{1,6}) (\d{1,6})$", re.MULTILINE)
MEMBER = re.compile(r"^GODOT_K2_MEMBER ([0145]) ([^\s]+) (-|buffer\.kt|overlay-[0-7]\.kt|indexed-[0-9]{1,3}\.kt) ([0-9]+)$", re.MULTILINE)
CONTEXT_DEFERRED = re.compile(r"^GODOT_K2_CONTEXT_DEFERRED ([^\s]+)$", re.MULTILINE)
PACKAGE_RECEIVER = re.compile(r"^GODOT_K2_PACKAGE_RECEIVER ([^\s]+)$", re.MULTILINE)
CONTEXT_CONFIRMED = re.compile(r"^GODOT_K2_CONTEXT_CONFIRMED ([^\s]+)$", re.MULTILINE)
PACKAGE_SOURCE_CONFIRMED = re.compile(r"^GODOT_K2_PACKAGE_SOURCE_CONFIRMED ([^\s]+)$", re.MULTILINE)
ARGUMENT_LABEL_CONFIRMED = re.compile(r"^GODOT_K2_ARGUMENT_LABEL ([^\s]+)$", re.MULTILINE)
RECEIVER_MARKER = "__godot_kotlin_editor_receiver_42"
RECEIVER_ARGUMENT_MARKER = "/*__godot_kotlin_editor_args_42__*/"
CONTEXT_COMPLETION_CANDIDATES = 4
LOOKUP = re.compile(r"[0-9]{1,6}:[0-9]{1,6}")
CALLABLE_REFERENCE_MARKER = "__godot_kotlin_editor_reference_42"
BARE_EXPRESSION_MARKER = "__godot_kotlin_editor_value_42"
TEMPLATE_MEMBER_MARKER = "__godot_kotlin_editor_template_member_42"
ANNOTATION_MARKER = "__godot_kotlin_editor_annotation_42"
QUOTED_ARGUMENT_MARKER = "__godot_kotlin_editor_quoted_label_42"
# These separators split words in both stock CodeEdit confirmation modes.
QUOTED_ARGUMENT_SEPARATOR = r"""[\t !"'#%&*+,\-.=?@^|~]+"""
# CodeEdit splits words on ASCII symbols. Collect Unicode scalars here and validate their categories
# and the complete argument with the compiler before returning a candidate.
QUOTED_ARGUMENT_WORD_PART = r"[\w\x80-\U0010ffff]"
# Hosted cold starts include JVM and classpath verification. Keep the full FIR reserve.
HOSTED_ANALYSIS = os.environ.get("GODOT_KOTLIN_COMPLETION_ANALYSIS_HOSTED") == "true"
STANDARD_HOST_SECONDS = 40 if os.environ.get("GODOT_KOTLIN_COMPLETION_SLOW_HOST") == "authored" else (18 if HOSTED_ANALYSIS else 15)
ANALYSIS_LOOKUP_SECONDS = 12.0 if HOSTED_ANALYSIS else 6.0
ANALYSIS_FIR_RESERVE_SECONDS = 8.0
# Leave part of the editor's 40-second expanded request for the delivery receipts.
LARGE_INDEX_HOST_SECONDS = {"1": 70, "overlay": 110}.get(os.environ.get("GODOT_KOTLIN_COMPLETION_SLOW_HOST"), 35)
BARE_EXPRESSION_CANDIDATES = 4
TEMPLATE_MEMBER_CANDIDATES = 8
ARGUMENT_LABEL_CANDIDATES = 4
CALLABLE_REFERENCE_CANDIDATES = 4
ANNOTATION_CANDIDATES = 4
CALLABLE_REFERENCE_ARCHIVE_MAX_FILES = 64
CALLABLE_REFERENCE_ARCHIVE_MAX_BYTES = 512 * 1024
# Match script compilation in binding/build.gradle.kts for every Native compiler
# request. Indexed interop scripts can rely on these module-wide opt-ins.
PROJECT_NATIVE_OPT_INS = (
    "-opt-in=kotlinx.cinterop.ExperimentalForeignApi",
    "-opt-in=kotlinx.cinterop.UnsafeNumber",
    "-opt-in=kotlin.experimental.ExperimentalNativeApi",
)
LOOKUP_PACKAGE = re.compile(r"(?<![\w.`])([^\W\d]\w*(?:\.[^\W\d]\w*)*)\.\s*\Z")
LOOKUP_CALL_RECEIVER = re.compile(r"\)(?:[ \t]*\??\.[ \t]*[^\W\d]\w*){0,3}[ \t]*(?:\?\.|\.)[ \t]*\Z")
LOOKUP_TYPED_RECEIVER = re.compile(r"(?<![\w.`@])([^\W\d]\w*)[ \t]*(?:\?\.|\.)[ \t]*\Z")
LOOKUP_INSTANCE_RECEIVER = re.compile(
    r"(?<![\w.`@])(?:this(?:@[^\W\d]\w*)?(?:[ \t]*(?:\?\.|\.)[ \t]*[^\W\d]\w*){0,3}[ \t]*(?:\?\.|\.)"
    r"|super(?:[ \t]*<[ \t]*[^\W\d]\w*[ \t]*>)?[ \t]*\.)[ \t]*\Z")
LOOKUP_CHAIN_RECEIVER = re.compile(
    r"(?<![\w.`@])([^\W\d]\w*)(?:[ \t]*(?:\?\.|\.)[ \t]*[^\W\d]\w*){1,3}[ \t]*(?:\?\.|\.)[ \t]*\Z")
PACKAGE = re.compile(r"(?m)^\s*package\s+([\w.]+)")
IMPORT = re.compile(r"(?m)^\s*import\s+([\w.]+\*?)")
HIDDEN_TEXT = re.compile(r"""(?s)/\*.*?(?:\*/|\Z)|//[^\r\n]*|"{3}.*?(?:"{3}|\Z)|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'""")
IDENTIFIER = re.compile(r"[^\W\d]\w*")
# Route at most four explicitly written, simple named types. The PSI worker
# checks the syntax and the resolved type mapping against the full source slice.
LOOKUP_SIMPLE_TYPE = rf"{IDENTIFIER.pattern}(?:\.{IDENTIFIER.pattern})*\??"
LOOKUP_EXPLICIT_TYPES = re.compile(
    rf"[ \t]*<[ \t]*{LOOKUP_SIMPLE_TYPE}(?:[ \t]*,[ \t]*{LOOKUP_SIMPLE_TYPE}){{0,3}}"
    rf"[ \t]*>[ \t]*(?=\()"
)
# These escaped names cannot denote an identifier written without backticks.
# Keep the whole token, including backticks, distinct from bare declarations.
INDEX_QUOTED_NAME = r"`[^\W\d]\w*(?:[ -][^\W\d]\w*)+`"
INDEX_IDENTIFIER = re.compile(r"(?:" + INDEX_QUOTED_NAME + "|" + IDENTIFIER.pattern + ")")
INDEX_QUALIFIED_REFERENCE = re.compile(
    r"(?<![\w.`])" + INDEX_IDENTIFIER.pattern + r"(?:\s*\.\s*" + INDEX_IDENTIFIER.pattern + r")+"
)
INDEX_QUOTED_DIRECTIVE = re.compile(
    r"(?m)(?:^|;)[ \t]*(?:package|import)\b(?:[^`\r\n]*|\s+(?:"
    + IDENTIFIER.pattern + r"\s*\.\s*)*(?:" + IDENTIFIER.pattern + r"\s+as\s+)?)`"
)
QUALIFIED_SEPARATOR = re.compile(r"\s*\.\s*")
PACKAGE_OR_IMPORT = re.compile(r"(?m)^[ \t]*(?:package|import)[ \t]+[\w.]+\*?")
# The `fun` branch only delimits a declaration head so classifier scanning is unchanged; its captured name
# is never trusted, because the prefix stops at the first `(`. `function_name` confirms each one instead.
DECLARATION = re.compile(INDEX_QUOTED_NAME + r"|\b(?:class|interface|object|typealias)\s+("
                         + INDEX_IDENTIFIER.pattern + r")|\b(val|var)\b|"
                         r"\bfun\s+[^(){}=;]*?\b([^\W\d]\w*)\s*\(|([{}])")
# A `fun interface` declares a classifier, not a callable, so it is not a function this reader owes a name.
FUN_KEYWORD = re.compile(r"\bfun\b(?!\s+interface\b)")
# Single-word hard keywords from the pinned Kotlin lexer.
KOTLIN_HARD_KEYWORDS = frozenset(
    "as break class continue do else false for fun if in interface is null object package return "
    "super this throw true try typealias typeof val var when while".split()
)
CLASS_MODIFIERS = re.compile(
    r"(?:(?:public|internal|protected|private|final|open|abstract|sealed|data|value|inner|enum|annotation|expect|actual|external)\s+)*"
)
CLASS_ANNOTATION = re.compile(r"@[^\W\d]\w*(?:\.[^\W\d]\w*)*")
BLOCK_COMMENT_DELIMITER = re.compile(r"/\*|\*/")
SOURCE_HEADER_BYTES = 16_384
CONSTRUCTOR_ARCHIVE_MAX_FILES = 64
CONSTRUCTOR_ARCHIVE_MAX_BYTES = 512 * 1024
LARGE_MIRROR_VERIFY_BYTES = 16 * 1024 * 1024
# What a jump proof may read of the files the compiler budget excluded, to enumerate their declarations.
# It never reaches the compiler: the selected snapshot keeps its own file and byte limits.
JUMP_PROOF_READ_BYTES = 16 * 1024 * 1024
GRADLE_ROOTS = ".godot/kotlin-source-roots.txt"
KOTLIN_VERSION = re.compile(r'kotlin\("multiplatform"\) version "([^"]+)"')

BINARY_CANDIDATE = re.compile(r"^GODOT_K2_BINARY_CANDIDATE ([0-9a-f]{64})$", re.MULTILINE)
ATTACHMENT_ID = re.compile(r"[a-z][a-z0-9_-]{0,31}")
ATTACHMENT_BINARY_BYTES = 64 * 1024 * 1024
ATTACHMENT_ARCHIVE_BYTES = 16 * 1024 * 1024
ATTACHMENT_ARCHIVE_FILE_BYTES = 8 * 1024 * 1024
ATTACHMENT_STAMP_PATHS = 35
DELIVERY_STAMP_BYTES = 512 * 1024
SHA256 = re.compile(r"[0-9a-f]{64}")
BINARY = re.compile(r"^GODOT_K2_BINARY ([a-z][a-z0-9_-]{0,31}) ([A-Za-z0-9_-]+) ([^\s]+) ([0-9]+) ([0-9]+) ([0-9]+)(?: ([0-9]+|write|(?:setter|compound):[0-9]+))?(?: types:([A-Za-z0-9_.?,;<>*+-]{1,4096}))?$", re.MULTILINE)
BINARY_ENCODED_NAME = re.compile(r"[A-Za-z0-9_-]{1,512}")
BINARY_NAME_SEPARATORS = " +-!^="
BINARY_NAME_WORDS = re.compile(r"[^\W\d]\w*(?:[" + re.escape(BINARY_NAME_SEPARATORS) + r"]\w+)*!?")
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


@dataclass
class Attachment:
    klib: Path
    sources: bytes | None
    ir_prefix: str
    archive_prefix: str
    discovered: bool


@dataclass
class AttachmentReadBudget:
    remaining: int
    limited: bool = False


def attachment_identity(metadata):
    return [metadata.st_dev, metadata.st_ino, metadata.st_mode,
            metadata.st_size, metadata.st_mtime_ns, metadata.st_ctime_ns]


def attachment_path_identity(filename):
    try:
        return attachment_identity(os.lstat(filename))
    except FileNotFoundError:
        return None


def record_attachment_identity(identities, filename, value):
    if filename in identities:
        if identities[filename] != value:
            raise ValueError("inconsistent attachment identity")
        return
    if len(identities) >= ATTACHMENT_STAMP_PATHS:
        raise ValueError("oversized attachment identity set")
    identities[filename] = value


def pinned_file(filename, limit, digest=None, *, budget=None, identities=None):
    if not isinstance(filename, str) or not Path(filename).is_absolute():
        return None
    if any(ord(char) < 32 or ord(char) == 127 for char in filename):
        return None
    try:
        fd = os.open(filename, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, "rb", buffering=0) as stream:
            metadata = os.fstat(stream.fileno())
            if identities is not None:
                record_attachment_identity(identities, filename, attachment_identity(metadata))
            if not stat.S_ISREG(metadata.st_mode) or metadata.st_size > limit:
                return None
            size = metadata.st_size
            if budget is not None and size > budget.remaining:
                budget.limited = True
                return None
            content = stream.read(size)
            if budget is not None:
                # Charge data that was read even when the file changed or its digest does not match.
                budget.remaining -= len(content)
            if len(content) != size or not mirror_snapshot_matches(metadata, os.fstat(stream.fileno())):
                return None
    except OSError as error:
        if identities is not None:
            if error.errno == errno.ENOENT:
                record_attachment_identity(identities, filename, None)
            elif error.errno == errno.ELOOP:
                # A known symlink is already refused by the pin. Keep its identity as a refusal witness.
                symlink = attachment_path_identity(filename)
                if symlink is None or not stat.S_ISLNK(symlink[2]):
                    raise ValueError("attachment symlink state changed") from error
                record_attachment_identity(identities, filename, symlink)
            else:
                raise
        return None
    if digest is not None and hashlib.sha256(content).hexdigest() != digest:
        return None
    return content


def safe_relative(path):
    return bool(path and all(part and not part.startswith(".") and "\\" not in part for part in path.split("/"))
                and all(32 <= ord(char) != 127 for char in path))


def read_attachment_manifest(path, identities=None):
    raw = pinned_file(path, 16_384, identities=identities)
    if raw is None:
        return {}
    try:
        manifest = json.loads(raw)
    except (ValueError, UnicodeError, RecursionError):
        return {}
    if (not isinstance(manifest, dict) or manifest.get("version") != 1
            or not isinstance(manifest.get("libraries"), list) or len(manifest["libraries"]) > 8):
        return {}
    return manifest


def gradle_attachment_manifest(build, project, roots, identities=None):
    discovered_root = build / "compiler-tools/gradle-dependencies"
    if identities is not None:
        record_attachment_identity(identities, str(discovered_root), attachment_path_identity(discovered_root))
    if project is None or discovered_root.resolve() != discovered_root:
        return {}
    manifest = read_attachment_manifest(str(discovered_root / "attachments.json"), identities)
    if manifest.get("project") != str(project):
        return {}
    if "roots_sha256" in manifest or "compilation" in manifest:
        if not roots.digest or not roots.compilation or manifest.get("roots_sha256") != roots.digest or (
                manifest.get("compilation") != roots.compilation):
            return {"complete": False}
    return manifest


def default_collection_scope_complete(project, roots, configured, build, discovered):
    """Establish that no unmodeled binary sources can shadow a default collection name."""
    if configured or not roots.complete:
        return False
    if discovered:
        return bool(roots.digest and roots.compilation
                    and discovered.get("roots_sha256") == roots.digest
                    and discovered.get("compilation") == roots.compilation
                    and discovered.get("complete") is True and discovered.get("libraries") == [])
    if roots.digest or roots.compilation or roots.paths:
        return False
    # An absent model only describes standalone scripts if no project declaration
    # or unpublished attachment directory is present.
    for path in (project / "settings.gradle.kts", project / "settings.gradle",
                 project / "build.gradle.kts", project / "build.gradle",
                 build / "compiler-tools/gradle-dependencies"):
        try:
            path.lstat()
        except FileNotFoundError:
            continue
        except OSError:
            return False
        return False
    return True


def load_attachments(configured, scratch, build, discovered, coverage, identities=None):
    explicit = read_attachment_manifest(configured, identities)
    discovered_root = build / "compiler-tools/gradle-dependencies"
    published = discovered.get("libraries", [])
    if discovered.get("complete", True) is not True:
        coverage.append(False)

    attachments = {}
    binary_budget = AttachmentReadBudget(ATTACHMENT_BINARY_BYTES)
    archive_budget = AttachmentReadBudget(ATTACHMENT_ARCHIVE_BYTES)
    binaries = {}
    entries = [(item, False) for item in explicit.get("libraries", [])] + [(item, True) for item in published]
    for item, from_gradle in entries:
        if not isinstance(item, dict):
            continue
        identifier = item.get("id")
        binary_hash = item.get("klib_sha256")
        source_hash = item.get("sources_sha256")
        klib = item.get("klib")
        sources = item.get("sources")
        ir_prefix = item.get("ir_prefix", "")
        archive_prefix = item.get("archive_prefix", "")
        if (not isinstance(identifier, str) or not ATTACHMENT_ID.fullmatch(identifier)
                or identifier == "stdlib"
                or not isinstance(binary_hash, str) or not SHA256.fullmatch(binary_hash)
                or not isinstance(klib, str) or not klib.endswith(".klib")
                or not isinstance(ir_prefix, str)
                or (ir_prefix and not safe_relative(ir_prefix.removeprefix("/")))
                or not isinstance(archive_prefix, str)
                or (archive_prefix and not safe_relative(archive_prefix))):
            continue
        if from_gradle:
            if klib != f"dep-{binary_hash}.klib":
                continue
            klib = str(discovered_root / klib)
            if sources is not None and sources not in (f"dep-{source_hash}.jar", f"dep-{source_hash}.zip"):
                continue
            if sources is not None:
                sources = str(discovered_root / sources)
        archive = None
        if sources is not None:
            if (not isinstance(sources, str) or not sources.endswith((".zip", ".jar"))
                    or not isinstance(source_hash, str) or not SHA256.fullmatch(source_hash)):
                continue
        elif not from_gradle:
            continue
        pairing = (source_hash, ir_prefix, archive_prefix) if sources is not None else None
        if binary_hash in binaries:
            primary, previous = binaries[binary_hash]
            if previous is not None and pairing is not None and previous != pairing:
                # Keep the KLIB for type analysis, but no manifest order can decide which
                # of two different declared source pairings supplies navigation coordinates.
                attachments[primary] = replace(attachments[primary], sources=None)
            continue
        if len(attachments) >= 8 or identifier in attachments:
            continue
        if sources is not None:
            archive = pinned_file(sources, ATTACHMENT_ARCHIVE_FILE_BYTES, source_hash, budget=archive_budget,
                                  identities=identities)
            if archive is None:
                continue
        binary = pinned_file(klib, ATTACHMENT_BINARY_BYTES, binary_hash, budget=binary_budget, identities=identities)
        if binary is None:
            continue
        # The exact checked bytes, never the original mutable path, go to the compiler.
        target = Path(klib)
        if scratch is not None:
            target = scratch / f"attached-{identifier}.klib"
            target.write_bytes(binary)
        attachments[identifier] = Attachment(target, archive, ir_prefix, archive_prefix, from_gradle)
        binaries[binary_hash] = (identifier, pairing)
    limited = binary_budget.limited or archive_budget.limited
    if limited or any(not isinstance(item, dict) or not isinstance(item.get("klib_sha256"), str)
                      or item["klib_sha256"] not in binaries for item in published):
        coverage.append(False)
    # The modeled declarations and the actual pins selected from them both affect FIR.
    # Include rejected-to-accepted transitions even if neither manifest was rewritten.
    receipt = model_digest({"explicit": explicit, "discovered": discovered, "selected": binaries, "limited": limited})
    return attachments, receipt


def stdlib_archive(compiler, pin):
    root = compiler.resolve().parents[1]
    source_digest, ir_digest = STDLIB_ARCHIVES[pin]
    ir = hashlib.sha256()
    for name in STDLIB_IR_FILES:
        data = pinned_file(str(root / "klib/common/stdlib/default" / name), 2 * 1024 * 1024)
        if data is None:
            return None
        ir.update(hashlib.sha256(data).digest())
    if ir.hexdigest() != ir_digest:
        return None
    return pinned_file(str(root / "sources/kotlin-stdlib-native-sources.zip"), 4 * 1024 * 1024, source_digest)


def constructor_owner_header(owner):
    # The input is already masked and bounded. Consume only ordinary annotation
    # prefixes, then let the caller verify the exact class token and name.
    annotations = 0
    while True:
        owner = owner[CLASS_MODIFIERS.match(owner).end():]
        annotation = CLASS_ANNOTATION.match(owner)
        if annotation is None:
            return owner
        annotations += 1
        if annotations > 8:
            return ""
        tail = owner[annotation.end():]
        arguments = tail.lstrip()
        if arguments.startswith("("):
            closing = []
            previous = ""
            for offset, token in enumerate(arguments):
                if token in "([":
                    # A parenthesized value after a named argument's equals
                    # sign is grouping. Kotlin permits commas in arrays and calls.
                    closing.append((")" if token == "(" else "]", token == "(" and previous == "="))
                    if len(closing) > 8:
                        return ""
                elif token in ")]":
                    if token != closing.pop()[0]:
                        return ""
                    if not closing:
                        break
                elif token in "{};\"'`":
                    return ""
                elif token == "," and closing[-1][1]:
                    return ""
                if not token.isspace():
                    previous = token
            else:
                return ""
            tail = arguments[offset + 1:]
        if not tail or not tail[0].isspace():
            return ""
        owner = tail.lstrip()


def visible_setter(source, offset):
    cursor = 0
    while hidden := HIDDEN_TEXT.search(source, cursor):
        if hidden.start() > offset:
            break
        if hidden.end() > offset:
            return False
        cursor = hidden.end()
        if hidden.group().startswith("/*"):
            # Kotlin block comments can nest. The first closing delimiter does
            # not establish that a later setter token is outside the comment.
            depth = 1
            for delimiter in BLOCK_COMMENT_DELIMITER.finditer(source, hidden.start() + 2, offset):
                depth += 1 if delimiter.group() == "/*" else -1
                if depth == 0:
                    cursor = delimiter.end()
                    break
            if depth:
                return False
    setter = HIDDEN_TEXT.sub(" ", source[offset:offset + SOURCE_HEADER_BYTES])
    return bool(re.match(r"set\s*\(", setter))


def encoded_source_name_allowed(name):
    if len(name) > 128:
        return False
    # Validate the unmarked spelling without changing the exact token used for
    # the source comparison. Marks need a preceding word character.
    base = []
    for character in name:
        if unicodedata.category(character).startswith("M"):
            if not base or base[-1] in BINARY_NAME_SEPARATORS:
                return False
        else:
            base.append(character)
    unmarked = "".join(base)
    return (unmarked != name or any(character in BINARY_NAME_SEPARATORS for character in name)) and BINARY_NAME_WORDS.fullmatch(unmarked) is not None


def source_identifier_pattern(name):
    escaped = re.escape(name)
    quoted = r"`" + escaped + r"`"
    return quoted if not IDENTIFIER.fullmatch(name) or name in KOTLIN_HARD_KEYWORDS else r"(?:\b" + escaped + r"\b|" + quoted + r")"


ANCHOR_TYPE_NAME = r"[^\W\d]\w*(?:\s*\.\s*[^\W\d]\w*)*"
ANCHOR_PARAMETER = re.compile(
    r"(?:(?:val|var)\s+)?[^\W\d]\w*\s*:\s*",
)
ANCHOR_PACKAGE = re.compile(
    r"(?m)^[ \t]*package[ \t]+(" + ANCHOR_TYPE_NAME + r")[ \t]*;?[ \t]*\r?$"
)
ANCHOR_TYPE_IMPORT = re.compile(
    r"(?m)^[ \t]*import[ \t]+(" + ANCHOR_TYPE_NAME + r")(?:[ \t]+as[ \t]+([^\W\d]\w*))?[ \t]*;?[ \t]*\r?$"
)
CALLABLE_IMPORT_SEGMENT = r"[^\W\d]\w*|`[^`\r\n]+`"
CALLABLE_REFERENCE_IMPORT = re.compile(
    r"(?m)^[ \t]*import[ \t]+(?:(?:" + CALLABLE_IMPORT_SEGMENT
    + r")[ \t]*\.[ \t]*)*(" + CALLABLE_IMPORT_SEGMENT
    + r")(?:[ \t]+as[ \t]+([^\W\d]\w*))?[ \t]*;?[ \t]*\r?$"
)
ANCHOR_ALIAS_NAME = re.compile(
    r"(?m)^[ \t]*(?:(public|internal|private)\s+)?typealias\s+([^\W\d]\w*)"
)
ANCHOR_ALIAS_TARGET = re.compile(r"[ \t]*=[ \t]*(" + ANCHOR_TYPE_NAME + r")[ \t]*(\?)?[ \t]*;?[ \t]*$")
ANCHOR_ALIAS_EXPRESSION = re.compile(r"[ \t]*=[ \t]*([^;]+?)[ \t]*;?[ \t]*$")
ANCHOR_PARAMETERIZED_ALIAS = re.compile(
    r"[ \t]*<([ \t]*[^<>;]+?)>[ \t]*=[ \t]*([^;]+?)[ \t]*;?[ \t]*$"
)
ANCHOR_CLASSIFIER = re.compile(r"\b(?:class|interface|object)\s+([^\W\d]\w*)")
ANCHOR_RESTRICTED_CLASSIFIER = re.compile(
    r"\b(?:private|protected)\s+(?:(?:final|open|abstract|sealed|data|value|enum|annotation|expect|actual)\s+)*"
    r"(?:class|interface|object)\s+([^\W\d]\w*)"
)
ANNOTATION_CANDIDATE_DECLARATION = re.compile(r"\b(?:annotation\s+class|typealias)\s+([^\W\d]\w*)")
STRING_TEMPLATE_EXPRESSION = re.compile(r"\$[{]")
ANCHOR_HIDDEN = re.compile(HIDDEN_TEXT.pattern + r"|`[^`\r\n]*`")
ANCHOR_FUNCTION_PARAMETER = re.compile(r"[^\W\d]\w*\s*:\s*")
BUILTIN_ANCHOR_TYPES = frozenset(
    "Boolean Byte Char Short Int Long UByte UShort UInt ULong Float Double String Any Unit Nothing".split()
)


DEFAULT_ANCHOR_TYPES = {name: "kotlin." + name for name in BUILTIN_ANCHOR_TYPES | {"Array"}}
DEFAULT_ANCHOR_TYPES.update({
    name: "kotlin.collections." + name for name in (
        "Collection", "Iterable", "List", "Map", "MutableCollection", "MutableIterable",
        "MutableList", "MutableMap", "MutableSet", "Set")
})


def anchor_parameter_types(text, start, resolve_name, depth):
    stop = skip_whitespace(text, start + 1)
    parameters = []
    grouped_type = True
    while text[stop:stop + 1] != ")":
        if len(parameters) >= 16:
            return None
        label = ANCHOR_FUNCTION_PARAMETER.match(text, stop)
        if label is not None:
            grouped_type = False
            stop = label.end()
        parsed = anchor_type(text, stop, resolve_name, depth + 1)
        if parsed is None:
            return None
        parameter, stop = parsed
        parameters.append(parameter)
        stop = skip_whitespace(text, stop)
        delimiter = text[stop:stop + 1]
        if delimiter == ")":
            break
        if delimiter != ",":
            return None
        grouped_type = False
        stop = skip_whitespace(text, stop + 1)
    return parameters, skip_whitespace(text, stop + 1), grouped_type


def function_anchor_type(text, start, resolve_name, depth, suspend, contexts, receiver):
    parsed = anchor_parameter_types(text, start, resolve_name, depth)
    if parsed is None:
        return None
    parameters, stop, grouped_type = parsed
    if not text.startswith("->", stop):
        if receiver or not grouped_type or len(parameters) != 1:
            return None
        name = parameters[0]
        if text[stop:stop + 1] == "?":
            name = name.removesuffix("?") + "?" if name else None
            stop = skip_whitespace(text, stop + 1)
        if text[stop:stop + 1] == ".":
            params = skip_whitespace(text, stop + 1)
            if text[params:params + 1] == "(":
                return function_anchor_type(text, params, resolve_name, depth + 1, suspend, contexts, [name])
        return None if suspend or contexts else (name, stop)
    parsed = anchor_type(text, skip_whitespace(text, stop + 2), resolve_name, depth + 1)
    if parsed is None:
        return None
    result, stop = parsed
    arguments = [*contexts, *receiver, *parameters, result]
    if len(arguments) > 17 or any(argument is None for argument in arguments):
        return None, stop
    kind = "kotlin.coroutines.SuspendFunction" if suspend else "kotlin.Function"
    if receiver:
        kind = "extension." + kind
    if contexts:
        kind = f"context{len(contexts)}." + kind
    return f"{kind}{len(arguments) - 1}<" + ",".join(arguments) + ">", stop


def anchor_type(text, start, resolve_name, depth=0):
    if depth > 8:
        return None
    contexts = []
    context = re.match(r"context\s*\(", text[start:])
    if context:
        parsed = anchor_parameter_types(text, start + context.end() - 1, resolve_name, depth)
        if parsed is None or not parsed[0]:
            return None
        contexts, start, _ = parsed
    suspend_modifier = re.match(r"suspend\s+", text[start:])
    if suspend_modifier:
        start += suspend_modifier.end()
    suspend = suspend_modifier is not None
    if text[start:start + 1] == "(":
        return function_anchor_type(text, start, resolve_name, depth, suspend, contexts, [])
    match = re.match(ANCHOR_TYPE_NAME, text[start:])
    if match is None:
        return None
    raw_name = QUALIFIED_SEPARATOR.sub(".", match[0])
    stop = skip_whitespace(text, start + match.end())
    arguments = []
    if text[stop:stop + 1] == "<":
        parsed = anchor_type_arguments(text, stop, resolve_name, depth)
        if parsed is None:
            return None
        arguments, stop = parsed
    name = resolve_name(raw_name, arguments)
    if text[stop:stop + 1] == "?":
        name = name.removesuffix("?") + "?" if name else None
        stop = skip_whitespace(text, stop + 1)
    if text[stop:stop + 1] == ".":
        params = skip_whitespace(text, stop + 1)
        if text[params:params + 1] == "(":
            return function_anchor_type(text, params, resolve_name, depth, suspend, contexts, [name])
    if suspend or contexts:
        return None
    return name, stop


def apply_anchor_arguments(name, arguments):
    if name is None or any(argument is None for argument in arguments):
        return None
    return name + "<" + ",".join(arguments) + ">" if arguments else name


def anchor_type_arguments(text, stop, resolve_name, depth):
    arguments = []
    while len(arguments) < 16:
        stop = skip_whitespace(text, stop + 1)
        if text[stop:stop + 1] == "*":
            arguments.append("*")
            stop += 1
        else:
            variance = re.match(r"(in|out)\s+", text[stop:])
            prefix = ""
            if variance:
                prefix = "-" if variance[1] == "in" else "+"
                stop += variance.end()
            parsed = anchor_type(text, stop, resolve_name, depth + 1)
            if parsed is None:
                return None
            argument, stop = parsed
            arguments.append(prefix + argument if argument is not None else None)
        stop = skip_whitespace(text, stop)
        delimiter = text[stop:stop + 1]
        if delimiter == ">":
            stop = skip_whitespace(text, stop + 1)
            break
        if delimiter != ",":
            return None
    else:
        return None
    return arguments, stop


def default_anchor_name(name, arguments):
    qualified = name if "." in name else DEFAULT_ANCHOR_TYPES.get(name)
    return apply_anchor_arguments(qualified, arguments)


def generic_default_call_end(text, angle):
    previous = angle - 1
    while previous >= 0 and text[previous].isspace():
        previous -= 1
    if previous < 0 or not (text[previous].isalnum() or text[previous] in "_`"):
        return angle
    parsed = anchor_type_arguments(text, angle, default_anchor_name, 0)
    if parsed is None:
        return angle
    _, stop = parsed
    # Only protect commas in a parsed type argument list followed by a call.
    # Comparisons and other uses of the angle operators stay in the expression.
    return stop if text[stop:stop + 1] == "(" else angle


def anchor_source_text(source, *, keep_quoted_identifiers=False):
    """Mask comments and literals while keeping Kotlin line boundaries and brace positions."""
    parts = []
    cursor = 0
    while hidden := ANCHOR_HIDDEN.search(source, cursor):
        start, end = hidden.span()
        if hidden.group().startswith("/*"):
            depth = 1
            for delimiter in BLOCK_COMMENT_DELIMITER.finditer(source, start + 2):
                depth += 1 if delimiter.group() == "/*" else -1
                if depth == 0:
                    end = delimiter.end()
                    break
            else:
                end = len(source)
        parts.append(source[cursor:start])
        if keep_quoted_identifiers and hidden.group().startswith("`"):
            parts.append(source[start:end])
        else:
            parts.append(re.sub(r"[^\r\n]", " ", source[start:end]))
        cursor = end
    parts.append(source[cursor:])
    return "".join(parts)


def anchor_declarations(source, package, include_private=True):
    aliases = defaultdict(list)
    closed_expressions = {}
    parameterized = {}
    classifiers = defaultdict(int)
    top_level = defaultdict(int)
    declarations = [(match, True) for match in ANCHOR_ALIAS_NAME.finditer(source)]
    declarations.extend((match, False) for match in ANCHOR_CLASSIFIER.finditer(source))
    braces = iter(re.finditer(r"[{}]", source))
    brace = next(braces, None)
    depth = 0
    for declaration, alias in sorted(declarations, key=lambda item: item[0].start()):
        while brace is not None and brace.start() < declaration.start():
            depth += 1 if brace.group() == "{" else -1
            brace = next(braces, None)
        name = declaration[2] if alias else declaration[1]
        if not alias:
            classifiers[name] += 1
            if not depth:
                top_level[f"{package}.{name}"] += 1
            continue
        start = declaration.end()
        stop = source.find("\n", start)
        tail = source[start:stop if stop != -1 else len(source)].rstrip("\r")
        target = ANCHOR_ALIAS_TARGET.fullmatch(tail)
        visible = include_private or declaration[1] != "private"
        destination = (QUALIFIED_SEPARATOR.sub(".", target[1]) + (target[2] or "")
                       if not depth and target and visible else None)
        aliases[name].append(destination)
        if destination is None and not depth and visible:
            expression = ANCHOR_ALIAS_EXPRESSION.fullmatch(tail)
            if expression is not None and len(expression[1]) <= 4096:
                closed_expressions[name] = expression[1]
            generic = ANCHOR_PARAMETERIZED_ALIAS.fullmatch(tail)
            if generic is not None and len(generic[2]) <= 4096:
                parameters = [token.strip() for token in generic[1].split(",")]
                if (1 <= len(parameters) <= 4 and len(set(parameters)) == len(parameters)
                        and all(IDENTIFIER.fullmatch(token) for token in parameters)):
                    parameterized[name] = (parameters, generic[2])
    return aliases, classifiers, top_level, closed_expressions, parameterized


def package_root_may_be_shadowed(source, qualified, names):
    root = qualified.partition(".")[0]
    imports = ANCHOR_TYPE_IMPORT.findall(source)
    # A wildcard or unreadable import could put a classifier on the package root.
    return (root in names or len(re.findall(r"\bimport\b", source)) != len(imports)
            or any((alias or path.rsplit(".", 1)[-1]) == root for path, alias in imports))


def scoped_anchor_names(source, package, aliases, classifiers, top_level):
    names = {name for name, count in classifiers.items() if count > top_level.get(f"{package}.{name}", 0)}
    names.update(name for name, targets in aliases.items() if None in targets)
    names.update(ANCHOR_RESTRICTED_CLASSIFIER.findall(source))
    return names


def bare_alias_target(target, package, source, scoped_names):
    if target in scoped_names:
        return None
    imports = ANCHOR_TYPE_IMPORT.findall(source)
    if len(re.findall(r"\bimport\b", source)) != len(imports):
        return None
    explicit = set()
    for path, alias in imports:
        qualified = QUALIFIED_SEPARATOR.sub(".", path)
        if (alias or qualified.rsplit(".", 1)[-1]) == target:
            explicit.add(qualified)
    if explicit:
        return next(iter(explicit)) if len(explicit) == 1 else None
    # Probe the same package before a default import. An attached class or
    # typealias named String, List, etc. can replace Kotlin's default binding.
    return f"{package}.{target}"


class SiblingAnchors(NamedTuple):
    declarations: dict
    unproven_packages: set
    scoped_names: set
    complete: bool


def sibling_anchor_declarations(archive, entry, archive_prefix):
    """Collect qualified declarations in the same bounded, verified source attachment."""
    declarations = defaultdict(list)
    unproven_packages = set()
    scoped_names = set()
    bare_links = []
    complete = True
    with zipfile.ZipFile(io.BytesIO(archive)) as sources:
        prefix = archive_prefix + "/" if archive_prefix else ""
        candidates = [member for member in sources.infolist() if member.filename.startswith(prefix)
                      and member.filename != entry and member.filename.endswith(".kt")]
        if (len(candidates) > CONSTRUCTOR_ARCHIVE_MAX_FILES
                or sum(member.file_size for member in candidates) > CONSTRUCTOR_ARCHIVE_MAX_BYTES):
            return SiblingAnchors({}, set(), set(), False)
        if len({member.filename for member in candidates}) != len(candidates):
            raise zipfile.BadZipFile("duplicate Kotlin source in constructor attachment")
        for member in candidates:
            if not safe_relative(member.filename):
                return SiblingAnchors({}, set(), set(), False)
            source = sources.read(member).decode("utf-8")
            masked = anchor_source_text(source)
            packages = [QUALIFIED_SEPARATOR.sub(".", path) for path in ANCHOR_PACKAGE.findall(masked)]
            if len(packages) != 1:
                complete = False
                scoped_names.update(ANCHOR_CLASSIFIER.findall(masked))
                scoped_names.update(match[2] for match in ANCHOR_ALIAS_NAME.finditer(masked))
                continue
            package = packages[0]
            if (STRING_TEMPLATE_EXPRESSION.search(source)
                    or len(re.findall(r"\btypealias\b", masked)) != len(ANCHOR_ALIAS_NAME.findall(masked))):
                unproven_packages.add(package)
                continue
            aliases, classifiers, top_level, _, _ = anchor_declarations(masked, package, include_private=False)
            names = aliases.keys() | classifiers.keys()
            file_scoped_names = scoped_anchor_names(masked, package, aliases, classifiers, top_level)
            scoped_names.update(file_scoped_names)
            for full_name, count in top_level.items():
                declarations[full_name].append(True if count == 1 else None)
            for name, targets in aliases.items():
                qualified = f"{package}.{name}"
                target = targets[0] if len(targets) == 1 and name not in classifiers else None
                if target and "." not in target:
                    bare = target.removesuffix("?")
                    normalized = bare_alias_target(bare, package, masked, file_scoped_names)
                    if normalized is not None:
                        suffix = "?" if target.endswith("?") else ""
                        bare_links.append((qualified, bare, normalized + suffix))
                    target = None
                elif target and package_root_may_be_shadowed(masked, target, names):
                    target = None
                declarations[qualified].append(target)

    # An unqualified link is safe only after every file in the bounded attachment
    # has been visited. Another file can add the only target or introduce a conflict.
    complete = complete and not unproven_packages
    if complete:
        for alias, name, target in bare_links:
            if (name not in scoped_names and len(declarations[alias]) == 1
                    and len(declarations.get(target.removesuffix("?"), ())) == 1):
                declarations[alias][0] = target
    return SiblingAnchors(declarations, unproven_packages, scoped_names, complete)


def resolve_sibling_anchor(target, package, local, siblings, unproven_packages):
    seen = set()
    nullable = False
    for _ in range(8):
        if target.endswith("?"):
            nullable = True
            target = target[:-1]
        if target in seen or package in unproven_packages:
            return None
        root = target.partition(".")[0]
        shadow = f"{package}.{root}"
        if target in local or shadow in local or shadow in siblings:
            return None
        prefix = target.rpartition(".")[0]
        package = prefix
        while prefix:
            if prefix in local or prefix in siblings or prefix.rpartition(".")[0] in unproven_packages:
                return None
            prefix = prefix.rpartition(".")[0]
        if package in unproven_packages:
            return None
        seen.add(target)
        choices = siblings.get(target, [])
        if len(choices) != 1 or choices[0] is None:
            return None
        next_target = choices[0]
        if next_target is True:
            return target + ("?" if nullable else "")
        target = next_target
    return None


class UnprovenAnchorAlias(Exception):
    """A source declaration names an alias without a verifiable type witness."""


def constructor_anchor_imports(source, type_names, read_siblings, require_alias_proof):
    imports = defaultdict(set)
    # File-local names may be shadowed anywhere in the source. Only make a proof
    # when the entire file fits the scanner and a top-level alias is unambiguous.
    # This scanner does not interpret Kotlin code inside string templates.
    check_aliases = len(source) <= 8 * SOURCE_HEADER_BYTES and not STRING_TEMPLATE_EXPRESSION.search(source)
    source = anchor_source_text(source) if check_aliases else HIDDEN_TEXT.sub(" ", source)
    explicit_imports = ANCHOR_TYPE_IMPORT.findall(source)
    for path, alias in explicit_imports:
        path = QUALIFIED_SEPARATOR.sub(".", path)
        imports[alias or path.rsplit(".", 1)[-1]].add(path)
    if not check_aliases:
        return imports, None

    packages = ANCHOR_PACKAGE.findall(source)
    if len(packages) != 1:
        return imports, None
    package = QUALIFIED_SEPARATOR.sub(".", packages[0])
    aliases, classifiers, top_level, closed_expressions, parameterized = anchor_declarations(source, package)
    local = set(top_level) | {f"{package}.{name}" for name in aliases}
    names = aliases.keys() | classifiers.keys()
    sibling_model = None

    def attachment_declarations():
        nonlocal sibling_model
        if sibling_model is None:
            sibling_model = read_siblings()
        return sibling_model

    def attachment_target(target):
        if "." not in target or package_root_may_be_shadowed(source, target, names):
            return None
        siblings = attachment_declarations()
        return resolve_sibling_anchor(target, package, local, siblings.declarations, siblings.unproven_packages)

    # FIR expands imported aliases. Compare the same terminal class when the relevant
    # alias is uniquely proven by this attachment; keep unresolved import identities.
    for name, paths in list(imports.items()):
        if name not in type_names or name in names or len(paths) != 1:
            continue
        target = attachment_target(next(iter(paths)))
        if target is not None:
            imports[name] = {target}
    for path in sorted(type_names):
        target = attachment_target(path)
        if target is not None and target != path:
            imports[path].add(target)

    # A bare name may bind a top-level typealias declared in another file of this package.
    # Include simple names inside generic arguments, projections and function types.
    bare_types = {name for name in type_names if "." not in name}
    bare_types = bare_types - names - imports.keys() - DEFAULT_ANCHOR_TYPES.keys()
    if bare_types and len(re.findall(r"\bimport\b", source)) == len(explicit_imports):
        siblings = attachment_declarations()
        if siblings.complete:
            for name in sorted(bare_types - siblings.scoped_names):
                qualified = f"{package}.{name}"
                entries = siblings.declarations.get(qualified, ())
                if len(entries) == 1 and isinstance(entries[0], str):
                    target = attachment_target(qualified)
                    if target is not None:
                        imports[name].add(target)

    available_aliases = {
        name for name, definitions in aliases.items()
        if len(definitions) == 1 and name not in imports and name not in classifiers
    }
    unambiguous = {name: aliases[name][0] for name in available_aliases if aliases[name][0]}
    for name in aliases:
        # Unsupported or shadowed aliases are unknown, including aliases whose
        # spelling would otherwise match a Kotlin default import.
        imports[name].clear()
        imports[f"{package}.{name}"].clear()
    file_scoped_names = scoped_anchor_names(source, package, aliases, classifiers, top_level)
    for name, target in unambiguous.items():
        visited = {name}
        nullable = target.endswith("?")
        target = target.removesuffix("?")
        while "." not in target and target in unambiguous and target not in visited and len(visited) <= 8:
            visited.add(target)
            target = unambiguous[target]
            nullable = nullable or target.endswith("?")
            target = target.removesuffix("?")
        if "." not in target and target not in visited and target not in aliases:
            normalized = bare_alias_target(target, package, source, file_scoped_names)
            if normalized is not None:
                siblings = attachment_declarations()
                if (siblings.complete and target not in siblings.scoped_names
                        and top_level.get(normalized, 0) + len(siblings.declarations.get(normalized, ())) == 1):
                    target = normalized
        if top_level.get(target) != 1:
            target = attachment_target(target)
        if target is not None:
            if nullable:
                target = target.removesuffix("?") + "?"
            imports[name].add(target)
            imports[f"{package}.{name}"].add(target)

    simple_aliases = {name: frozenset(imports[name]) for name in unambiguous}

    def closed_alias_name(name, arguments, visiting, remaining):
        siblings = attachment_declarations()
        if not siblings.complete:
            return None
        if "." in name:
            if package_root_may_be_shadowed(source, name, names):
                return None
            path = name
            default = name if name in DEFAULT_ANCHOR_TYPES.values() else None
        else:
            if name in siblings.scoped_names:
                return None
            # A unique top-level alias can be a dependency of another closed type.
            # Still reject wildcard or unreadable imports that could change the binding.
            scoped = file_scoped_names - {name} if name in available_aliases else file_scoped_names
            path = bare_alias_target(name, package, source, scoped)
            if path is None:
                return None
            default = (DEFAULT_ANCHOR_TYPES.get(name) if path == f"{package}.{name}"
                       else path if path in DEFAULT_ANCHOR_TYPES.values() else None)
        candidates = siblings.declarations.get(path, ())
        if path in local:
            if candidates:
                return None
            if top_level.get(path) == 1:
                return apply_anchor_arguments(path, arguments)
            return expand_local_alias(path.rsplit(".", 1)[-1], arguments, visiting, remaining)
        value = attachment_target(path) if candidates else default
        return apply_anchor_arguments(value, arguments)

    def expand_local_alias(name, arguments, visiting, remaining):
        if name not in available_aliases or name in visiting or len(visiting) == 8 or remaining[0] == 0:
            return None
        remaining[0] -= 1
        visiting = visiting | {name}
        generic = parameterized.get(name)
        bindings = {}
        if generic is not None:
            parameters, expression = generic
            if len(arguments) != len(parameters) or any(
                    argument is None or argument.startswith(("*", "+", "-")) for argument in arguments):
                return None
            bindings = dict(zip(parameters, arguments))
        elif arguments:
            return None
        else:
            simple = simple_aliases.get(name, ())
            if len(simple) == 1:
                return next(iter(simple))
            expression = closed_expressions.get(name)
        if expression is not None:
            def resolve(target, nested):
                if target in bindings:
                    return bindings[target] if not nested else None
                return closed_alias_name(target, nested, visiting, remaining)

            parsed = anchor_type(expression, 0, resolve)
            return parsed[0] if parsed is not None and parsed[1] == len(expression) else None
        target = unambiguous.get(name)
        if target is None:
            return None
        resolved = closed_alias_name(target.removesuffix("?"), [], visiting, remaining)
        if resolved is not None and target.endswith("?"):
            resolved = resolved.removesuffix("?") + "?"
        return resolved

    for name in sorted(available_aliases):
        qualified = f"{package}.{name}"
        if name not in type_names and qualified not in type_names:
            continue
        terminal = expand_local_alias(name, [], set(), [64])
        if terminal is not None:
            imports[name].add(terminal)
            imports[qualified].add(terminal)

    generic_spellings = parameterized.keys() | {f"{package}.{name}" for name in parameterized}
    if require_alias_proof:
        alias_names = aliases.keys() | {f"{package}.{name}" for name in aliases}
        if any(len(imports[name]) != 1 for name in type_names & (alias_names - generic_spellings)):
            # An unchanged coordinate cannot prove a formal parameter type when
            # its known alias chain is unsupported, ambiguous or out of budget.
            raise UnprovenAnchorAlias

    if not type_names & generic_spellings:
        return imports, None

    def resolve_parameterized(name, arguments):
        result = closed_alias_name(name, arguments, set(), [64])
        if result is None and name in generic_spellings and require_alias_proof:
            raise UnprovenAnchorAlias
        return result

    return imports, resolve_parameterized


def constructor_anchor_types(declaration, source, read_siblings, *, require_alias_proof=False):
    start = re.match(r"(?:constructor\s*)?\(", declaration)
    if start is None:
        return None
    stop = parentheses_end(declaration, start.end() - 1)
    if stop is None:
        return None
    params = declaration[start.end():stop - 1]
    indexes = [0]
    depth = []
    in_default = False
    skip_until = 0
    for index, ch in enumerate(params):
        if index < skip_until:
            continue
        if ch == "<" and in_default and not depth:
            skip_until = generic_default_call_end(params, index)
        elif ch in "([{" or ch == "<" and not in_default:
            depth.append(ch)
        elif ch in ")]}" or ch == ">" and depth and depth[-1] == "<" and params[index - 1] != "-":
            if not depth or "([{<".index(depth.pop()) != ")]}>".index(ch):
                return None
        elif ch == "=" and not depth:
            in_default = True
        elif ch == "," and not depth:
            indexes.append(index + 1)
            in_default = False
    if depth:
        return None

    parameters = []
    type_names = set()

    def collect_name(name, arguments):
        type_names.add(name)
        return default_anchor_name(name, arguments)

    for left, right in zip(indexes, [i - 1 for i in indexes[1:]] + [len(params)]):
        parameter = params[left:right].strip()
        if not parameter and right == len(params):
            break
        match = ANCHOR_PARAMETER.match(parameter)
        if match is None:
            return None
        parsed = anchor_type(parameter, match.end(), collect_name)
        if parsed is None:
            return None
        after = parameter[parsed[1]:].lstrip()
        if after and not after.startswith("="):
            return None
        parameters.append((parameter, match.end()))

    imports, resolve_parameterized = constructor_anchor_imports(source, type_names, read_siblings, require_alias_proof)

    def resolve_name(name, arguments):
        if resolve_parameterized is not None:
            return resolve_parameterized(name, arguments)
        if name not in imports:
            return default_anchor_name(name, arguments)
        choices = imports[name]
        value = next(iter(choices)) if len(choices) == 1 else None
        return apply_anchor_arguments(value, arguments)

    return [anchor_type(parameter, start, resolve_name)[0] for parameter, start in parameters]


def binary_source(compiler, pin, record, attachments, property_read=False):
    identifier, encoded_path, name, start, end, line, qualifier, parameter_types = record
    if name.startswith("~"):
        encoded = name[1:]
        if not BINARY_ENCODED_NAME.fullmatch(encoded):
            return ""
        try:
            name_bytes = base64.urlsafe_b64decode(encoded + "=" * (-len(encoded) % 4))
            name = name_bytes.decode("utf-8")
        except ValueError:
            return ""
        if (not encoded_source_name_allowed(name)
                or base64.urlsafe_b64encode(name_bytes).decode("ascii").rstrip("=") != encoded):
            return ""
    elif not IDENTIFIER.fullmatch(name):
        return ""
    ir_path = base64.urlsafe_b64decode(encoded_path + "=" * (-len(encoded_path) % 4)).decode("utf-8")
    if identifier == "stdlib":
        paths = [prefix + ir_path.removeprefix(origin) for origin, prefix in STDLIB_PATHS.items()
                 if ir_path.startswith(origin)]
        if len(paths) != 1:
            return ""
        entry, title = paths[0], "stdlib"
        archive = stdlib_archive(compiler, pin)
    else:
        attachment = attachments.get(identifier)
        if attachment is None:
            return ""
        prefix = attachment.ir_prefix
        if prefix and not ir_path.startswith(prefix + "/"):
            return ""
        entry = ir_path.removeprefix(prefix + "/") if prefix else ir_path
        if attachment.discovered:
            entry = entry.removeprefix("/")
        if not safe_relative(entry):
            return ""
        if attachment.archive_prefix:
            entry = attachment.archive_prefix + "/" + entry
        archive, title = attachment.sources, "library/" + identifier
    if archive is None or not entry.endswith(".kt") or not safe_relative(entry):
        return ""
    try:
        with zipfile.ZipFile(io.BytesIO(archive)) as sources:
            members = [member for member in sources.infolist() if member.filename == entry]
            if not members and identifier != "stdlib" and attachment.discovered:
                # Maven source archives often omit a producer path prefix or add a source-set folder.
                # A unique multi-component suffix still has to pass the exact IR coordinate check below.
                path = entry.split("/")
                best = 1
                for member in sources.infolist():
                    if not safe_relative(member.filename) or not member.filename.endswith(".kt"):
                        continue
                    parts = member.filename.split("/")
                    matches = 0
                    for producer, published in zip(reversed(path), reversed(parts)):
                        if producer != published:
                            break
                        matches += 1
                    if matches > best:
                        best, members = matches, [member]
                    elif matches == best and matches > 1:
                        members.append(member)
            if len(members) != 1 or members[0].file_size > 256_000:
                return ""
            entry = members[0].filename
            content = sources.read(members[0])
            source_text = content.decode("utf-8")
    except (OSError, RuntimeError, EOFError, UnicodeError, zipfile.BadZipFile, zlib.error):
        return ""
    # KLIB offsets are UTF-16 code units. Validate both the file line and the declaration
    # span against the verified archive, then send only the read-only source snapshot.
    start, end, line = int(start), int(end), int(line)
    source = source_text.encode("utf-16-le")
    if not 0 <= start < end <= len(source) // 2:
        return ""
    before = source[:start * 2].decode("utf-16-le")
    # The callable header can cross lines. Mask comments and literals before matching
    # its name, and bound the lexical check independently of the body size.
    declaration_text = source[start * 2:end * 2].decode("utf-16-le")
    declaration = HIDDEN_TEXT.sub(" ", declaration_text[:SOURCE_HEADER_BYTES])
    explicit_setter = qualifier.startswith(("setter:", "compound:"))
    keyword = ("var" if qualifier == "write" or explicit_setter else "(?:val|var)") if property_read else "fun"
    # Consume quoted receiver/type names as complete tokens, so a name-like
    # substring inside a different escaped token cannot become an anchor.
    header = keyword + r"\s+(?:[^`=;{]|`[^`\r\n]*`)*?"
    identifier_pattern = source_identifier_pattern(name)
    suffix = r"(?=\s*(?::|=|\b(?:by|get|set)\b|$))" if property_read else r"\s*\("
    if before.count("\n") + 1 != line:
        return ""
    parameter_declaration = None
    if qualifier and qualifier != "write" and not explicit_setter:
        owner_start = int(qualifier)
        if not 0 <= owner_start < start:
            return ""
        owner = HIDDEN_TEXT.sub(" ", source[owner_start * 2:start * 2].decode("utf-16-le")[:16_384])
        owner = constructor_owner_header(owner)
        owner_match = re.match(r"class\s+" + identifier_pattern, owner)
        if owner_match is None:
            return ""
        if not re.match(r"constructor\s*\(", declaration) and (
                not declaration.startswith("(") or start - owner_start > 16_384
                or re.search(r"[{=;]", owner[owner_match.end():])):
            return ""
        parameter_declaration = declaration
    else:
        header_match = re.match(header + identifier_pattern + suffix, declaration)
        if header_match is None:
            return ""
        if not property_read:
            parameter_declaration = declaration[header_match.end() - 1:]
    if parameter_types and parameter_declaration is not None:
        def read_siblings():
            prefix = attachment.archive_prefix if identifier != "stdlib" else ""
            return sibling_anchor_declarations(archive, entry, prefix)

        try:
            anchor_types = constructor_anchor_types(parameter_declaration, source_text, read_siblings,
                                                    require_alias_proof=identifier != "stdlib")
        except (UnprovenAnchorAlias, OSError, RuntimeError, EOFError, UnicodeError, zipfile.BadZipFile, zlib.error):
            return ""
        expected_types = [] if parameter_types == "0" else parameter_types.split(";")
        if anchor_types is not None and (
                len(anchor_types) != len(expected_types) or any(
                    actual is not None and actual != expected
                    for actual, expected in zip(anchor_types, expected_types))):
            return ""
    if explicit_setter:
        setter_start = int(qualifier.partition(":")[2])
        if not start < setter_start < end:
            return ""
        # Mask the whole property before testing the setter offset. Slicing at
        # the offset first loses an earlier comment or literal opening token.
        setter_offset = len(source[start * 2:setter_start * 2].decode("utf-16-le"))
        if not visible_setter(declaration_text, setter_offset):
            return ""
        line = source[:setter_start * 2].decode("utf-16-le").count("\n") + 1
    return f"LIB\t{title}/{entry}\t{line}\t{base64.b64encode(content).decode('ascii')}"


def run_cancellable(command, env, source, deadline, *, diagnostics=None):
    stderr = subprocess.PIPE if diagnostics is not None else subprocess.DEVNULL
    process = subprocess.Popen(command, env=env, stdout=subprocess.PIPE, stderr=stderr, text=True,
                               start_new_session=True)
    while True:
        try:
            stdout, errors = process.communicate(timeout=0.2)
            if diagnostics is not None:
                diagnostics.append(errors)
            return process.returncode, stdout
        except subprocess.TimeoutExpired:
            if time.monotonic() >= deadline or not source.is_file():
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                process.communicate()
                return -1, ""


def analysis_source_qualifier(qualifier, candidates, *, receiver_source=None):
    # These spellings only route the query. K2 must prove the selected qualifier and dispatch.
    spellings = [qualifier]
    if receiver_source is not None:
        active = anchor_source_text(receiver_source)
        visible, dot, suffix = qualifier.partition(".")
        package = PACKAGE.search(active)
        if package:
            spellings.append(package[1] + "." + qualifier)
        for imported, alias in ANCHOR_TYPE_IMPORT.findall(active):
            canonical = re.sub(r"\s+", "", imported)
            if (alias or canonical.rsplit(".", 1)[-1]) == visible:
                spellings.append(canonical + dot + suffix)
    for path in candidates:
        header = source_header(path.read_bytes())
        prefix = header.package + "." if header.package else ""
        for spelling in spellings:
            if spelling == header.package:
                return True
            owner = spelling.removeprefix(prefix).partition(".")[0]
            if spelling.startswith(prefix) and owner in header.names:
                return True
    return False


def analysis_lookup(sources, scratch, compiler, build, env, deadline, cross_file_scope):
    source = sources[0]
    configured = env.get("GODOT_KOTLIN_COMPLETION_ANALYSIS_API_DIR", "")
    offsets = env.get("GODOT_KOTLIN_COMPLETION_LOOKUP", "")
    if not Path(configured).is_absolute() or not LOOKUP.fullmatch(offsets):
        return ""
    # The editor supplies UTF-16 offsets. Decode at both boundaries so a
    # malformed range cannot reach the PSI worker.
    start, end = map(int, offsets.split(":"))
    try:
        encoded = source.read_bytes().decode("utf-8").encode("utf-16-le")
        if not 0 <= start < end <= len(encoded) // 2:
            return ""
        symbol = encoded[start * 2:end * 2].decode("utf-16-le")
        before = encoded[:start * 2].decode("utf-16-le")
        after = encoded[end * 2:].decode("utf-16-le")
    except (OSError, UnicodeError):
        return ""
    explicit_types = LOOKUP_EXPLICIT_TYPES.match(after[:256])
    call_suffix = after[explicit_types.end():] if explicit_types else after
    call = re.match(r'\s*\(\s*(?:\)|(?:[^\W\d]\w*\s*=\s*)?(?:["\'0-9]|[+-]\s*[0-9]|(?:\*\s*)?[^\W\d]\w*(?=\s*[,)]|\s*\(|\s*<\s*String\s*>\s*\()))', call_suffix)
    qualified = before.rstrip().endswith(".")
    package = LOOKUP_PACKAGE.search(before) if qualified else None
    callable_reference = before.rstrip().endswith("::")
    # A parenthesized first argument can be resolved by the same PSI worker.
    # This launch filter does not grant a destination for unsupported expressions.
    parenthesized_argument = re.match(r"\s*\(\s*(?:[^\W\d]\w*\s*=\s*)?\(", call_suffix)
    qualified_argument = re.match(r"\s*\(\s*(?:[^\W\d]\w*\s*=\s*)?[^\W\d]\w*"
                                  r"(?:\s*\??\.\s*[^\W\d]\w*){1,3}(?=\s*[(,)])", call_suffix)
    indexed_argument = re.match(r"\s*\(\s*(?:[^\W\d]\w*\s*=\s*)?[^\W\d]\w*"
                                r"(?:\s*\??\.\s*[^\W\d]\w*){0,3}(?=\s*\[)", call_suffix[:256])
    typed_argument = re.match(r"\s*\(\s*(?:[^\W\d]\w*\s*=\s*)?(?:(?:try|when)\s*\{|[^\W\d]\w*"
                              r"(?:\s*\??\.\s*[^\W\d]\w*){0,3}\s*(?:as\b|!!|\?:))", call_suffix[:256])
    possible_call = (call is not None or parenthesized_argument is not None or qualified_argument is not None
                     or indexed_argument is not None or typed_argument is not None or after.lstrip().startswith("{"))
    short_template = before.endswith("$")
    escaped_call = bool(re.fullmatch(INDEX_QUOTED_NAME, symbol) and possible_call and not qualified
                        and not callable_reference)
    # The delimiters only route a possible named argument. K2 still verifies its PSI and mapping.
    named_argument = before.rstrip().endswith(("(", ",")) and re.match(r"\s*=(?!=)", after) is not None
    # This is only a launch filter. PSI resolution still proves the unique read and receiver.
    property_candidate = not possible_call and not callable_reference and not after.lstrip().startswith("(")
    receiver = LOOKUP_TYPED_RECEIVER.search(before) if qualified else None
    chain = LOOKUP_CHAIN_RECEIVER.search(before) if qualified and (property_candidate or possible_call) else None
    typed_receiver = chain or receiver
    possible_member = typed_receiver is not None and re.search(
        rf"(?<!\w){re.escape(typed_receiver[1])}\s*:[ \t]*[^\W\d]\w*", anchor_source_text(before)) is not None
    imported_property = property_candidate and not qualified and IDENTIFIER.fullmatch(symbol) and any(
        (alias or imported) == symbol for imported, alias in CALLABLE_REFERENCE_IMPORT.findall(
            anchor_source_text(before + symbol + after, keep_quoted_identifiers=True)))
    instance_receiver = qualified and LOOKUP_INSTANCE_RECEIVER.search(before) is not None
    call_receiver = qualified and LOOKUP_CALL_RECEIVER.search(before[-256:]) is not None
    implicit_property = False
    if property_candidate and not (qualified or short_template or imported_property) and IDENTIFIER.fullmatch(symbol):
        masked = preserved_mask(before)
        scopes = enclosing_scopes(masked, before, len(before), "")
        # The header is only a routing hint. The worker proves the receiver and its source owner.
        implicit_property = bool(EXTENSION_FUNCTION_SCOPE.search(masked.rsplit("\n", 1)[-1])) or (
            scopes is not None and any(header and (CLASS_SCOPE.search(header) or EXTENSION_FUNCTION_SCOPE.search(header))
                                       for header, _ in scopes[0]))
    possible_property = short_template or imported_property or implicit_property or (
        property_candidate and (possible_member or package is not None or instance_receiver or call_receiver))
    if (not (IDENTIFIER.fullmatch(symbol) or escaped_call) or not (callable_reference or possible_call or possible_property or named_argument)
            or qualified and not (package or possible_member or instance_receiver or call_receiver)):
        return ""
    # A local function and its overloads are entirely within this buffer. A
    # member may inherit overloads, even when its selected declaration is here.
    requires_full_scope = (qualified or callable_reference or short_template or imported_property
                           or implicit_property or escaped_call or named_argument or explicit_types is not None)
    if requires_full_scope and not cross_file_scope:
        return ""
    trace = env.get("GODOT_KOTLIN_COMPLETION_ANALYSIS_API_TRACE") == "1"
    result = ""
    status = "unavailable"
    reason = "setup-error"
    started = time.monotonic()
    allowance = 0.0
    try:
        work = scratch / "analysis"
        work.mkdir()
        runner = ROOT / "binding/compiler-tools/analysis-probe/lookup.py"
        candidates = {source.name: source}
        complete_candidates = (cross_file_scope and len(sources) <= 64
                               and all(re.fullmatch(r"(?:overlay-[0-7]|indexed-[0-9]{1,3})\.kt", path.name)
                                       for path in sources[1:])
                               and sum(path.stat().st_size for path in sources) <= 384 * 1024)
        if complete_candidates:
            candidates.update({path.name: path for path in sources[1:]})
        if requires_full_scope and not complete_candidates:
            return ""
        if package and not (possible_member or instance_receiver or call_receiver):
            receiver_source = before + symbol + after if property_candidate or possible_call else None
            if not analysis_source_qualifier(package[1], candidates.values(), receiver_source=receiver_source):
                return ""
        # Snapshot verification, javac and the lookup JVM all share this allowance.
        # Reserve time for Native FIR without extending the existing host deadline.
        launch = time.monotonic()
        budget = min(launch + ANALYSIS_LOOKUP_SECONDS, deadline - ANALYSIS_FIR_RESERVE_SECONDS)
        allowance = max(0.0, budget - launch)
        if allowance > 0:
            worker_env = dict(env, GODOT_KOTLIN_ANALYSIS_COMPLETE_SCOPE="1" if complete_candidates else "0")
            code, answer = run_cancellable([sys.executable, "-B", runner, source, work, configured, env["JAVA_HOME"],
                                            compiler.resolve().parents[1], build, str(start), str(end),
                                            *(path for path in candidates.values() if path != source)],
                                           worker_env, source, budget)
            if not source.is_file():
                reason = "snapshot-removed"
            elif code == -1 or time.monotonic() >= budget:
                reason = "worker-deadline"
            elif code != 0:
                reason = f"worker-exit-{code}"
            else:
                kind = "0" if named_argument else "4" if possible_property and not callable_reference else "[14]"
                match = re.fullmatch(rf"LOOKUP false false\n{kind} ([^\s]+) ([^\s]+) ([1-9][0-9]{{0,5}})", answer)
                reason = "worker-replied"
                status = "declined"
                expected_name = ("~" + base64.urlsafe_b64encode(symbol[1:-1].encode("utf-8")).decode("ascii")
                                 if escaped_call else symbol)
                if match and match[1] == expected_name and match[2] in candidates:
                    target = candidates[match[2]]
                    lines = (before.count("\n") + after.count("\n") + 1 if target == source
                             else target.read_bytes().count(b"\n") + 1)
                    if int(match[3]) <= lines:
                        result = answer
                        status = "selected" if target == source else "selected " + match[2].split("-", 1)[0]
        else:
            reason = "reserved-for-fir"
    except (OSError, KeyError, UnicodeError):
        pass
    if trace:
        print(f"KOTLIN_ANALYSIS_CODEEDIT {status}", file=sys.stderr, flush=True)
        elapsed = (time.monotonic() - started) * 1000
        print(f"KOTLIN_ANALYSIS_TIMING reason={reason} elapsed_ms={elapsed:.0f} allowance_ms={allowance*1000:.0f}",
              file=sys.stderr, flush=True)
    return result


def compiler_build_directory(env):
    return Path(env.get("GODOT_KOTLIN_COMPLETION_BUILD_DIR", ROOT / "binding/build")).resolve()


def model_digest(model):
    return hashlib.sha256(json.dumps(model, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def reference_completion_candidates(sources, prefix):
    names = set()
    for source in sources:
        content = source.read_text(encoding="utf-8")
        text = anchor_source_text(content)
        names.update(event[1] for event in declaration_scan(text)
                     if len(event) > 1 and event[1] and event[1].startswith(prefix) and event[1] != prefix)
        imports = anchor_source_text(content, keep_quoted_identifiers=True) if "`" in content else text
        for imported, alias in CALLABLE_REFERENCE_IMPORT.findall(imports):
            name = alias or imported
            if name.startswith(prefix) and name != prefix:
                names.add(name)
        if len(names) > CALLABLE_REFERENCE_CANDIDATES:
            return None
    return sorted(names)


def attachment_reference_candidates(attachments, prefix):
    # Archive text only supplies spellings. The actual reference must still compile
    # in the original project scope against the deployed Native libraries.
    token = re.compile(r"(?<!\w)" + re.escape(prefix) + r"\w+")
    names = set()
    remaining_files = CALLABLE_REFERENCE_ARCHIVE_MAX_FILES
    remaining_bytes = CALLABLE_REFERENCE_ARCHIVE_MAX_BYTES
    try:
        for attachment in attachments.values():
            if attachment.sources is None:
                continue
            with zipfile.ZipFile(io.BytesIO(attachment.sources)) as archive:
                root = attachment.archive_prefix + "/" if attachment.archive_prefix else ""
                members = [item for item in archive.infolist()
                           if item.filename.startswith(root) and item.filename.endswith(".kt")]
                remaining_files -= len(members)
                remaining_bytes -= sum(item.file_size for item in members)
                if remaining_files < 0 or remaining_bytes < 0:
                    return []
                if (len({item.filename for item in members}) != len(members)
                        or any(not safe_relative(item.filename) for item in members)):
                    return []
                for item in members:
                    masked = anchor_source_text(archive.read(item).decode("utf-8"))
                    names.update(match.group() for match in token.finditer(masked))
                    if len(names) > CALLABLE_REFERENCE_CANDIDATES:
                        return []
    except (OSError, RuntimeError, EOFError, UnicodeError, zipfile.BadZipFile, zlib.error):
        return []
    return sorted(names)


def reference_completions(source_text, sources, output, env, prefix, complete_scope, coverage,
                          attachments, compile_sources):
    empty = "- false false"
    if not complete_scope or coverage or not prefix or source_text.count(CALLABLE_REFERENCE_MARKER) != 1:
        return empty
    before, _, after = source_text.partition(CALLABLE_REFERENCE_MARKER)
    if not anchor_source_text(before).rstrip().endswith("::"):
        return empty
    names = reference_completion_candidates(sources, prefix)
    if names is None:
        return empty
    if not names:
        names = attachment_reference_candidates(attachments, prefix)
    return verified_completion_rows(before, after, names, sources, output, env, compile_sources,
                                    kinds=("1", "4"))


SOURCE_PACKAGE_STAR_IMPORT = re.compile(r"(?m)^[ \t]*import[ \t]+(" + ANCHOR_TYPE_NAME + r")[ \t]*\.[ \t]*\*[ \t]*;?[ \t]*\r?$")
BARE_PACKAGE_TOKENS = re.compile(r"::\s*class\b|\b(?:val|var|fun|class|object|typealias)\b|[(){}\[\]]")


def source_package(masked_source):
    package = ANCHOR_PACKAGE.search(masked_source)
    return QUALIFIED_SEPARATOR.sub(".", package[1]) if package else ""


def visible_source_packages(imports):
    packages = {source_package(imports)}
    packages.update(QUALIFIED_SEPARATOR.sub(".", imported) for imported in SOURCE_PACKAGE_STAR_IMPORT.findall(imports))
    return packages


def bare_package_candidates(packages, sources, prefix, allow_calls, existing, *, declarations=()):
    names = set(existing)
    candidates = {}
    prefix_bytes = prefix.encode("utf-8")
    for source in sources:
        content = source.read_bytes()
        if prefix_bytes not in content:
            continue
        text = anchor_source_text(content.decode("utf-8"))
        if source_package(text) not in packages:
            continue
        # A constructor parameter or member must not consume a top-level candidate slot.
        depth = 0
        for match in BARE_PACKAGE_TOKENS.finditer(text):
            token = match[0]
            if token in ("(", "{", "["):
                depth += 1
            elif token in (")", "}", "]"):
                depth = max(0, depth - 1)
            elif depth == 0 and not token.startswith("::"):
                if declarations and token not in declarations:
                    continue
                if token in ("fun", "class", "typealias") and not allow_calls:
                    continue
                if token == "fun":
                    name, _ = function_name(text, match.end())
                elif token in ("val", "var"):
                    name, _ = callable_declaration_name(text, match.end())
                    if name and not IDENTIFIER.fullmatch(name):
                        name = None
                else:
                    spelling = IDENTIFIER.match(text, skip_whitespace(text, match.end()))
                    name = spelling[0] if spelling and spelling[0] not in KOTLIN_HARD_KEYWORDS else None
                if name and name != prefix and name.startswith(prefix):
                    names.add(name)
                    if len(names) > BARE_EXPRESSION_CANDIDATES:
                        return None
                    candidates.setdefault(name, set()).add(source.name)
    return candidates


def quoted_argument_word_allowed(word):
    def symbol(char):
        category = unicodedata.category(char)
        return not char.isascii() and (category[0] in "PS" or category == "Zs")

    return (bool(word) and (word[0] == "_" or word[0].isalnum() or symbol(word[0]))
            and all(character == "_" or character.isalnum() or symbol(character)
                    or unicodedata.category(character).startswith("M") for character in word[1:]))


def quoted_argument_label_allowed(name):
    words = re.split(QUOTED_ARGUMENT_SEPARATOR, name)
    return any(words) and all(quoted_argument_word_allowed(word) for word in words if word)


def argument_label_completions(before, after, sources, output, env, prefix, compile_sources, *, quoted_context=None):
    if quoted_context is None:
        current = prefix
        parameter = re.compile(r"(?<!\w)(" + re.escape(prefix) + r"\w+)\s*:(?![:=])")
    else:
        earlier_words, tail, following_words = quoted_context
        current = earlier_words + prefix + tail
        parameter = re.compile(rf"(`{re.escape(current)}[^`\r\n]*`)\s*:(?![:=])")
    candidates = {}
    prefix_bytes = current.encode("utf-8")
    for source in sources:
        content = source.read_bytes()
        if prefix_bytes not in content:
            continue
        # A name from the text must still map to the selected compiler parameter.
        text = anchor_source_text(content.decode("utf-8"), keep_quoted_identifiers=quoted_context is not None)
        for match in parameter.finditer(text):
            authored = match[1]
            if quoted_context is None:
                candidates[authored] = authored
            else:
                semantic = authored[1:-1]
                if (semantic == current + following_words or not semantic.endswith(following_words)
                        or not quoted_argument_label_allowed(semantic)):
                    continue
                word_end = len(semantic) - len(following_words)
                insertion = semantic[len(earlier_words):word_end]
                # Godot replaces one word and merges only a matching right-hand suffix.
                # The words after that edit must already match the proved label.
                # A quote can belong to the already authored label, never to the replacement text.
                if ('"' in insertion or "'" in insertion or not insertion
                        or re.fullmatch(QUOTED_ARGUMENT_SEPARATOR, insertion[-1])
                        or (following_words and not quoted_argument_word_allowed(insertion))):
                    continue
                candidates[authored] = insertion
            if len(candidates) > ARGUMENT_LABEL_CANDIDATES:
                return "- false false"
    result = verified_completion_rows(before, after, sorted(candidates), sources, output, env, compile_sources,
                                      kinds=("0",), proof=("GODOT_KOTLIN_COMPLETION_ARGUMENT_LABEL_PROOF",
                                                          ARGUMENT_LABEL_CONFIRMED), quoted_labels=quoted_context is not None)
    header, *rows = result.splitlines()
    inserts = [row.split(" ")[1] for row in rows]
    if quoted_context is not None:
        insertion_by_wire = {completion_wire_name(name[1:-1]): insertion for name, insertion in candidates.items()}
        inserts = ["~" + base64.urlsafe_b64encode(insertion_by_wire[wire].encode("utf-8")).decode("ascii")
                   for wire in inserts]
    return "\n".join([header, *(f"4 {name} - 0" for name in inserts)])


def quoted_argument_completions(source_text, sources, output, env, prefix, complete_scope, coverage, compile_sources):
    if not complete_scope or coverage or not prefix or source_text.count(QUOTED_ARGUMENT_MARKER) != 1:
        return "- false false"
    before, _, after = source_text.partition(QUOTED_ARGUMENT_MARKER)
    preceding, opening, earlier = before.rpartition("`")
    right, closing, following = after.partition("`")
    if (not opening or not closing or not anchor_source_text(preceding).rstrip().endswith(("(", ","))
            or (earlier and not re.fullmatch(QUOTED_ARGUMENT_SEPARATOR, earlier[-1]))
            or not quoted_argument_label_allowed(earlier + prefix + right)
            or not re.match(r"\s*=(?!=)", anchor_source_text(following))):
        return "- false false"
    tail = re.match(rf"{QUOTED_ARGUMENT_WORD_PART}*", right)[0]
    return argument_label_completions(preceding, following, sources, output, env, prefix, compile_sources,
                                      quoted_context=(earlier, tail, right[len(tail):]))


def template_member_completions(source_text, sources, output, env, prefix, complete_scope, coverage, compile_sources):
    if not complete_scope or coverage or not IDENTIFIER.fullmatch(prefix) or source_text.count(TEMPLATE_MEMBER_MARKER) != 1:
        return "- false false"
    before, _, after = source_text.partition(TEMPLATE_MEMBER_MARKER)
    call, _ = authored_call_arguments(after)
    kinds = ("1",) if call else ("4",)
    declaration = (r"\bfun\s+[^(){}=;]*?\b(" + re.escape(prefix) + r"\w+)\s*\(" if call
                   else r"(?<!\w)(?:val|var)\s+(" + re.escape(prefix) + r"\w+)")
    candidate = re.compile(declaration)
    names = set()
    selector = re.search(r"([A-Za-z_][A-Za-z_0-9]*)\s*(\??\.)\s*\Z", before)
    for source in sources:
        masked = anchor_source_text(source.read_text(encoding="utf-8"))
        # A plain top-level declaration cannot be selected through a value.
        # Do not spend the verification budget on it. Keep constructor
        # properties, nested members and explicit extension receivers.
        package = source_package(masked)
        # Preserve package-qualified calls and uncertain receiver syntax.
        value_only = selector and (selector[2] == "?." or (
            package and package.split(".")[-1] != selector[1]))
        braces = parens = cursor = 0
        for match in candidate.finditer(masked):
            segment = masked[cursor:match.start()]
            braces += segment.count("{") - segment.count("}")
            parens += segment.count("(") - segment.count(")")
            cursor = match.start()
            if value_only and not braces and not parens and "." not in masked[cursor:match.start(1)]:
                continue
            names.add(match.group(1))
            if len(names) > TEMPLATE_MEMBER_CANDIDATES:
                return "- false false"

    # Discover binary names from the expression's resolved receiver. The marker
    # pass only supplies spellings. Each spelling still needs a clean compile
    # at the original selector, with its original arguments and expected type.
    if source_text.count(RECEIVER_MARKER) == 0:
        work = output.parent / "template-receiver"
        work.mkdir()
        buffer = work / "buffer.kt"
        arguments = "" if call else f"({RECEIVER_ARGUMENT_MARKER})"
        buffer.write_text(before + RECEIVER_MARKER + arguments + after, encoding="utf-8")
        receiver_env = dict(env, GODOT_KOTLIN_COMPLETION_SCOPED_RECEIVER_MENU_PREFIX=prefix)
        diagnostics = []
        code, stdout = compile_sources([buffer, *sources[1:]], work / "answer", receiver_env,
                                       diagnostics=diagnostics)
        if code in (0, 1) and len(set(ANSWER.findall(stdout))) == 1:
            names.update(name for kind, name, _, _ in MEMBER.findall(stdout) if kind in kinds
                         and name != prefix and name.startswith(prefix) and IDENTIFIER.fullmatch(name))
    if len(names) > TEMPLATE_MEMBER_CANDIDATES:
        return "- false false"
    return verified_completion_rows(before, after, sorted(names), sources, output, env, compile_sources, kinds=kinds)


def bare_expression_completions(source_text, sources, output, env, prefix, complete_scope, coverage, compile_sources,
                                attached_source=None):
    if not complete_scope or coverage or not prefix or source_text.count(BARE_EXPRESSION_MARKER) != 1:
        return "- false false"
    before, _, after = source_text.partition(BARE_EXPRESSION_MARKER)
    if anchor_source_text(before).rstrip().endswith(("(", ",")) and re.match(r"\s*=(?!=)", anchor_source_text(after)):
        return argument_label_completions(before, after, sources, output, env, prefix, compile_sources)
    imports = anchor_source_text(source_text, keep_quoted_identifiers=True)
    imported_names = {alias or imported for imported, alias in CALLABLE_REFERENCE_IMPORT.findall(imports)}
    # Start with active spellings and explicit imports, then add indexed declarations
    # in the active package and wildcard packages. The original buffer still has to compile.
    token = re.compile(r"(?<!\w)" + re.escape(prefix) + r"\w+")
    visible_text = anchor_source_text(before) + " " + anchor_source_text(after)
    names = {name for name in imported_names if name != prefix and name.startswith(prefix) and IDENTIFIER.fullmatch(name)}
    if len(names) > BARE_EXPRESSION_CANDIDATES:
        return "- false false"
    for match in token.finditer(visible_text):
        names.add(match.group())
        if len(names) > BARE_EXPRESSION_CANDIDATES:
            return "- false false"
    # Callable and constructor spellings require an existing argument list.
    # The original type arguments and values remain part of the compiler proof.
    allow_calls, _ = authored_call_arguments(after)
    kinds = ("1", "4", "5") if allow_calls else ("4", "5")
    indexed = bare_package_candidates(visible_source_packages(imports), sources[1:], prefix, allow_calls, names)
    if indexed is None:
        return "- false false"
    probe_env = dict(env, GODOT_KOTLIN_COMPLETION_SINGLETON_VALUE="1")
    if allow_calls:
        probe_env["GODOT_KOTLIN_COMPLETION_CONSTRUCTOR_ALIAS"] = "1"
    return verified_completion_rows(before, after, sorted(names | indexed.keys()), sources, output, probe_env,
                                    compile_sources, kinds=kinds, imported_names=imported_names, indexed_names=indexed,
                                    attached_source=attached_source)


def authored_call_arguments(suffix):
    """Whether source already contains a call, and whether it carries a trailing lambda."""
    arguments = anchor_source_text(suffix).lstrip()
    if arguments.startswith("<"):
        type_end = angle_brackets_end(arguments, 0)
        if type_end is None:
            return False, False
        arguments = arguments[type_end:].lstrip()
    if arguments.startswith("{"):
        return True, True
    if not arguments.startswith("("):
        return False, False
    end = parentheses_end(arguments, 0)
    return True, end is not None and arguments[end:].lstrip().startswith("{")


def qualified_package_completions(source_text, sources, output, env, prefix, package, complete_scope, coverage,
                                  compile_sources):
    if (not complete_scope or coverage or not IDENTIFIER.fullmatch(prefix)
            or source_text.count(RECEIVER_MARKER) != 1):
        return ""
    before, _, after = source_text.partition(RECEIVER_MARKER)
    synthetic_arguments = f"({RECEIVER_ARGUMENT_MARKER})"
    if after.startswith(synthetic_arguments):
        after = after.removeprefix(synthetic_arguments)
        call = False
    elif after.startswith(RECEIVER_ARGUMENT_MARKER):
        after = after.removeprefix(RECEIVER_ARGUMENT_MARKER)
        call, _ = authored_call_arguments(after)
        if not call:
            return ""
    elif re.match(r"\s*\(\s*[^)\s]", after):
        # Older editor requests explicitly prove a call only when arguments are present.
        call = True
    else:
        return ""
    declarations = ("fun",) if call else ("val", "var")
    indexed = bare_package_candidates({package}, sources, prefix, call, (), declarations=declarations)
    if not indexed:
        return ""
    probe_env = dict(env, GODOT_KOTLIN_COMPLETION_PACKAGE_SOURCE_NAME=package)
    result = verified_completion_rows(before, after, sorted(indexed), sources, output, probe_env, compile_sources,
                                      kinds=("1",) if call else ("4", "5"), imported_names=(), indexed_names=indexed,
                                      proof=("GODOT_KOTLIN_COMPLETION_PACKAGE_SOURCE_PROOF", PACKAGE_SOURCE_CONFIRMED))
    return result if "\n" in result else ""


ANNOTATION_PACKAGE_QUALIFIER = re.compile(
    r"(?<![\w`])@(?:(?:file|field|property|get|set|receiver|param|setparam|delegate):\s*)?("
    + ANCHOR_TYPE_NAME + r")\s*\.\s*\Z"
)
ANNOTATION_PACKAGE_TOKENS = re.compile(ANNOTATION_CANDIDATE_DECLARATION.pattern + r"|([{}])")


def indexed_annotation_candidates(sources, packages, prefix, names):
    candidates = {}
    prefix_bytes = prefix.encode("utf-8")
    for source in sources:
        content = source.read_bytes()
        if prefix_bytes not in content:
            continue
        text = anchor_source_text(content.decode("utf-8"))
        if source_package(text) not in packages:
            continue
        # A package qualifier does not expose annotations declared inside another class.
        depth = 0
        for match in ANNOTATION_PACKAGE_TOKENS.finditer(text):
            if match[2] == "{":
                depth += 1
            elif match[2] == "}":
                depth = max(0, depth - 1)
            elif depth == 0 and match[1] != prefix and match[1].startswith(prefix):
                names.add(match[1])
                if len(names) > ANNOTATION_CANDIDATES:
                    return None
                candidates.setdefault(match[1], set()).add(source.name)
    return candidates


def annotation_completions(source_text, sources, output, env, prefix, complete_scope, coverage, compile_sources):
    if not complete_scope or coverage or not prefix or source_text.count(ANNOTATION_MARKER) != 1:
        return "- false false"
    before, _, after = source_text.partition(ANNOTATION_MARKER)
    imports = anchor_source_text(source_text, keep_quoted_identifiers=True)
    qualifier = ANNOTATION_PACKAGE_QUALIFIER.search(anchor_source_text(before))
    if qualifier:
        packages = {QUALIFIED_SEPARATOR.sub(".", qualifier[1])}
        imported, names = set(), set()
        indexed_sources = sources
    else:
        packages = visible_source_packages(imports)
        imported = {alias or name for name, alias in CALLABLE_REFERENCE_IMPORT.findall(imports)}
        declared = set(ANNOTATION_CANDIDATE_DECLARATION.findall(anchor_source_text(source_text)))
        names = {name for name in imported | declared
                 if name != prefix and name.startswith(prefix) and IDENTIFIER.fullmatch(name)}
        indexed_sources = sources[1:]
    if len(names) > ANNOTATION_CANDIDATES:
        return "- false false"
    indexed = indexed_annotation_candidates(indexed_sources, packages, prefix, names)
    if indexed is None:
        return "- false false"
    # A class lookup alone also succeeds on non-annotation types or an inapplicable
    # use-site target. Require the unchanged annotation use to compile successfully.
    result = verified_completion_rows(before, after, sorted(names), sources, output, env, compile_sources,
                                      kinds=("0",), imported_names=imported, indexed_names=indexed)
    header, *rows = result.splitlines()
    # A menu carries candidate names. Source coordinates are supplied only by lookup.
    return "\n".join([header, *(" ".join([*row.split(" ")[:2], "-", "0"]) for row in rows)])


def completion_wire_name(name):
    if IDENTIFIER.fullmatch(name):
        return name
    return "~" + base64.urlsafe_b64encode(name.encode("utf-8")).decode("ascii")


def verified_completion_rows(before, after, names, sources, output, env, compile_sources, *, kinds,
                             imported_names=None, indexed_names=None, attached_source=None, proof=None, quoted_labels=False):
    empty = "- false false"
    if not names:
        return empty
    offset = len(before.encode("utf-16-le")) // 2

    def probe(item):
        index, name = item
        work = output.parent / f"completion-probe-{index}"
        work.mkdir()
        buffer = work / "buffer.kt"
        buffer.write_text(before + name + after, encoding="utf-8")
        stop = offset + len(name.encode("utf-16-le")) // 2
        probe_env = dict(env, GODOT_KOTLIN_COMPLETION_LOOKUP=f"{offset}:{stop}")
        if proof is not None:
            probe_env[proof[0]] = "1"
        code, stdout = compile_sources([buffer, *sources[1:]], work / "answer", probe_env)
        if code not in (0, 1):
            return None
        # A named symbol may still have an incompatible expected type, including when it was
        # resolved before FIR reported an assignment diagnostic. Require actual compilation.
        wire_name = completion_wire_name(name[1:-1]) if quoted_labels else name
        if code != 0 or (proof is not None and set(proof[1].findall(stdout)) != {wire_name}):
            return ""
        candidates = {row for row in MEMBER.findall(stdout) if row[0] in kinds and row[1] == wire_name}
        matches = {row for row in candidates if imported_names is None or row[2] == "buffer.kt"
                   or (name in imported_names and row[2] != "-")
                   or (indexed_names is not None and row[2] in indexed_names.get(name, ()))}
        if len(matches) == 1:
            return " ".join(matches.pop())
        if not matches and attached_source is not None and name in imported_names and len(candidates) == 1:
            row = candidates.pop()
            if row[0] in ("1", "4") and row[2:] == ("-", "0") and attached_source(stdout, row[0] == "4"):
                # A menu carries names, with no coordinates. Delivery rechecks
                # the captured attachment and source receipts.
                return " ".join(row)
        return ""

    with ThreadPoolExecutor(max_workers=2) as workers:
        rows = list(workers.map(probe, enumerate(names)))
    if any(row is None for row in rows):
        return empty
    return "\n".join([empty, *(row for row in rows if row)])


FIR_CALL_SPAN = re.compile(r"^GODOT_K2_CALL_SPAN (-?[0-9]+) (-?[0-9]+)$", re.MULTILINE)
FIR_SOURCE_ERROR = re.compile(r"^(/[^\n]+):([1-9][0-9]*):([1-9][0-9]*): error:", re.MULTILINE)


def errors_allow_fir_call(source, lookup, output, diagnostics):
    spans = set(FIR_CALL_SPAN.findall(output))
    if not spans:
        return True
    if len(spans) != 1:
        return False
    start, end = map(int, spans.pop())
    lookup_start, lookup_end = map(int, lookup.split(":"))
    # Offsets and diagnostic columns are UTF-16 in the pinned Kotlin/Native compiler.
    lines = source.read_bytes().decode("utf-8").split("\n")
    lengths = [len(line.encode("utf-16-le")) // 2 for line in lines]
    offsets = [0]
    for length in lengths[:-1]:
        offsets.append(offsets[-1] + length + 1)
    if not 0 <= start <= lookup_start < lookup_end <= end <= offsets[-1] + lengths[-1]:
        return False
    errors = FIR_SOURCE_ERROR.findall(diagnostics)
    if not errors:
        return False
    active = source.resolve()
    for file, line, column in errors:
        if Path(file).resolve() != active:
            continue
        row, column = int(line) - 1, int(column) - 1
        if row >= len(offsets) or column > lengths[row]:
            return False
        if start <= offsets[row] + column < end:
            return False
    return True


def callable_reference_lookup(source, lookup):
    text = source.read_bytes().decode("utf-8")
    start = int(lookup.partition(":")[0])
    offset = len(text.encode("utf-16-le")[:start * 2].decode("utf-16-le"))
    return preserved_mask(text)[:offset].rstrip().endswith("::")


def buffered_metadata_candidate(source, lookup):
    text = source.read_text(encoding="utf-8")
    start, end = map(int, lookup.split(":"))
    units = text.encode("utf-16-le")
    name = units[start * 2:end * 2].decode("utf-16-le", errors="surrogatepass")
    if not IDENTIFIER.fullmatch(name):
        return False
    offset = len(units[:start * 2].decode("utf-16-le", errors="surrogatepass"))
    masked = preserved_mask(text)
    reference = masked[:offset].rstrip().endswith("::")
    if not reference:
        suffix = units[end * 2:].decode("utf-16-le", errors="surrogatepass")
        if not authored_call_arguments(suffix)[1]:
            return False
    # This only selects a cheaper first pass. A local lambda call still needs
    # one unambiguous, diagnostic-free FIR declaration in the active buffer.
    return any((event[0] == "fun" or (reference and event[0] == "name")) and event[1] == name
               for event in declaration_scan(masked))


def completion_tools(env):
    pin = KOTLIN_VERSION.search((ROOT / "binding/build.gradle.kts").read_text()).group(1)
    konan = Path(env.get("KONAN_DATA_DIR", Path.home() / ".konan"))
    compiler = Path(env.get("GODOT_KOTLIN_COMPLETION_KONANC",
                            konan / f"kotlin-native-prebuilt-macos-aarch64-{pin}/bin/konanc"))
    java = Path("/opt/homebrew/opt/openjdk@17/libexec/openjdk.jdk/Contents/Home")
    if "JAVA_HOME" not in env and java.is_dir():
        env["JAVA_HOME"] = str(java)

    return pin, compiler, Path(env.get("JAVA_HOME", java)) / "bin/java"


def exact_receiver_menu_diagnostic(source, span, diagnostics):
    before, marker, _ = source.read_text(encoding="utf-8").partition(RECEIVER_MARKER)
    if not marker or len(before.encode("utf-16-le")) // 2 != int(span.partition(":")[0]):
        return False
    row = before.count("\n") + 1
    column = len(before.rsplit("\n", 1)[-1].encode("utf-16-le")) // 2 + 1
    message = f"{source.resolve()}:{row}:{column}: error:"
    errors = [line for line in diagnostics.splitlines()
              if FIR_SOURCE_ERROR.match(line) or line.startswith(("error:", "e:", "exception:"))]
    # The pinned compiler appends the resolved receiver type to this error.
    unresolved = re.escape(f"{message} unresolved reference '{RECEIVER_MARKER}' on receiver of type '")
    return len(errors) == 1 and re.fullmatch(unresolved + r"[^\r\n]+'\.", errors[0]) is not None


def infer(sources, output, env, overlay_count, complete_scope, coverage, attachments, prefix="", *,
          standalone_scope=False, budget_proven_jump=False, request_deadline=None, verified_lookup=None, scoped_effect_lookup=False,
          scoped_owner_type_lookup=False, scoped_interface_delegate_lookup=False, expected_lazy_calls=(),
          source_write_binding=None, scoped_receiver_menu=None, authored_receiver_menu=False, callback_body_menu=False):
    source = sources[0]
    build = compiler_build_directory(env)
    pin, compiler, _ = completion_tools(env)

    native = build / "classes/kotlin/macosArm64/main"
    klib = native / "klib/godot-kotlin-binding"
    interop = native / "cinterop/godot-kotlin-binding-cinterop-godot"
    plugin = build / "compiler-tools/godot-editor-completion.jar"
    if not all(item.exists() for item in (compiler, klib, interop, plugin)):
        return ""

    if env.get("GODOT_KOTLIN_COMPLETION_LOOKUP") and coverage:
        return ""
    env.pop("GODOT_KOTLIN_COMPLETION_SCOPED_RECEIVER_MENU_PREFIX", None)
    env.pop("GODOT_KOTLIN_COMPLETION_CALLBACK_BODY_MENU", None)
    if scoped_receiver_menu:
        if coverage:
            return ""
        env["GODOT_KOTLIN_COMPLETION_SCOPED_RECEIVER_MENU_PREFIX"] = prefix
        if callback_body_menu:
            env["GODOT_KOTLIN_COMPLETION_CALLBACK_BODY_MENU"] = "1"
    env.pop("GODOT_KOTLIN_COMPLETION_CONTEXT_PREFIX", None)
    env.pop("GODOT_KOTLIN_COMPLETION_CONTEXT_PROOF", None)
    # An import has no call arguments to narrow a declaration group. Its exact
    # checker must see the complete inventory, including same-name callables.
    env.pop("GODOT_KOTLIN_COMPLETION_COMPLETE_SOURCE_SCOPE", None)
    env.pop("GODOT_KOTLIN_COMPLETION_SCOPED_EFFECT_LOOKUP", None)
    env.pop("GODOT_KOTLIN_COMPLETION_SCOPED_OWNER_TYPE_LOOKUP", None)
    env.pop("GODOT_KOTLIN_COMPLETION_SCOPED_INTERFACE_DELEGATE_LOOKUP", None)
    env.pop("GODOT_KOTLIN_COMPLETION_SCOPED_LAZY_DELEGATE_LOOKUP", None)
    env.pop("GODOT_KOTLIN_COMPLETION_SCOPED_SOURCE_WRITE_LOOKUP", None)
    if source_write_binding is not None:
        env["GODOT_KOTLIN_COMPLETION_SCOPED_SOURCE_WRITE_LOOKUP"] = "1"
    if expected_lazy_calls:
        env["GODOT_KOTLIN_COMPLETION_SCOPED_LAZY_DELEGATE_LOOKUP"] = "1"
    if scoped_owner_type_lookup:
        env["GODOT_KOTLIN_COMPLETION_SCOPED_OWNER_TYPE_LOOKUP"] = "1"
    if scoped_interface_delegate_lookup:
        env["GODOT_KOTLIN_COMPLETION_SCOPED_INTERFACE_DELEGATE_LOOKUP"] = "1"
    if scoped_effect_lookup:
        env["GODOT_KOTLIN_COMPLETION_SCOPED_EFFECT_LOOKUP"] = "1"
    checked_menu_scope = (complete_scope or authored_receiver_menu or callback_body_menu
                          or bool(scoped_receiver_menu and not prefix))
    if checked_menu_scope and not coverage:
        env["GODOT_KOTLIN_COMPLETION_COMPLETE_SOURCE_SCOPE"] = "1"
    libraries = [argument for item in attachments.values() for argument in ("-library", item.klib)]
    env.pop("GODOT_KOTLIN_COMPLETION_LIBRARY_PATHS", None)
    paths = [f"{identifier}\t{item.klib.resolve()}" for identifier, item in attachments.items() if item.sources is not None]
    if env.get("GODOT_KOTLIN_COMPLETION_LOOKUP"):
        if pin in STDLIB_ARCHIVES:
            paths.append(f"stdlib\t{(compiler.resolve().parents[1] / 'klib/common/stdlib').resolve()}")
        env["GODOT_KOTLIN_COMPLETION_LIBRARY_PATHS"] = "\n".join(paths)

    # The first pass sees the whole selected project index. On a binary lookup, unrelated
    # source errors may prevent IR generation. Retry against the deployed libraries and
    # editor buffers only, and accept the IR coordinates if FIR selects the same signature.
    deadline = time.monotonic() + (LARGE_INDEX_HOST_SECONDS if env.get("GODOT_KOTLIN_COMPLETION_LARGE_INDEX") == "1" else STANDARD_HOST_SECONDS)
    if request_deadline is not None:
        deadline = min(deadline, request_deadline)
    if deadline <= time.monotonic() or not source.is_file():
        return ""

    def compile_sources(inputs, destination=output, process_env=env, *, diagnostics=None, metadata_only=False):
        output_options = ("-Xmetadata-klib",) if metadata_only else ()
        return run_cancellable([compiler, "-produce", "library", "-module-name", "godot_editor_probe",
                                "-library", klib, "-library", interop, "-friend-modules", klib,
                                f"-Xplugin={plugin}", *PROJECT_NATIVE_OPT_INS, *output_options, *libraries,
                                *inputs, "-o", destination],
                               process_env, source, deadline, diagnostics=diagnostics)

    if not env.get("GODOT_KOTLIN_COMPLETION_LOOKUP"):
        source_text = source.read_text(encoding="utf-8")
        if CALLABLE_REFERENCE_MARKER in source_text:
            def check_reference(inputs, destination, process_env):
                # Reference menus need the full FIR type check but never resolve binary source coordinates.
                return compile_sources(inputs, destination, process_env, metadata_only=pin == "2.4.21")

            return reference_completions(source_text, sources, output, env, prefix, complete_scope,
                                         coverage, attachments, check_reference)
        if QUOTED_ARGUMENT_MARKER in source_text:
            return quoted_argument_completions(source_text, sources, output, env, prefix, complete_scope,
                                               coverage, compile_sources)
        if TEMPLATE_MEMBER_MARKER in source_text:
            return template_member_completions(source_text, sources, output, env, prefix, complete_scope, coverage,
                                               compile_sources)
        if BARE_EXPRESSION_MARKER in source_text:
            def attached_source(stdout, property_read):
                records = set(BINARY.findall(stdout))
                if len(records) != 1 or len(set(BINARY_CANDIDATE.findall(stdout))) != 1:
                    return False
                record = records.pop()
                return record[0] in attachments and bool(binary_source(compiler, pin, record, attachments, property_read))

            menu_env = dict(env, GODOT_KOTLIN_COMPLETION_LIBRARY_PATHS="\n".join(paths)) if paths else env
            return bare_expression_completions(source_text, sources, output, menu_env, prefix, complete_scope,
                                               coverage, compile_sources, attached_source if paths else None)
        if ANNOTATION_MARKER in source_text:
            return annotation_completions(source_text, sources, output, env, prefix, complete_scope, coverage,
                                          compile_sources)

        if (checked_menu_scope and not coverage and IDENTIFIER.fullmatch(prefix)
                and len(sources) <= 64 and source_text.count(RECEIVER_MARKER) == 1
                and sum(path.stat().st_size for path in sources) <= 384 * 1024):
            env["GODOT_KOTLIN_COMPLETION_CONTEXT_PREFIX"] = prefix

    answer = ""
    if pin == "2.4.21" and verified_lookup is None and not scoped_receiver_menu:
        answer = analysis_lookup(sources, output.parent, compiler, build, env, deadline,
                                 complete_scope and standalone_scope and not attachments)
    if answer or not source.is_file():
        return answer

    lookup = env.get("GODOT_KOTLIN_COMPLETION_LOOKUP")
    # Keep the compiler's diagnostic stream separate from plugin records. Error reports
    # can echo arbitrary source text that must never be interpreted as a destination.
    diagnostics = []
    exit_code, stdout = None, ""
    if lookup and pin == "2.4.21" and buffered_metadata_candidate(source, lookup):
        code, candidate = compile_sources(sources, output.with_name("reference-metadata"), metadata_only=True)
        declarations = set(MEMBER.findall(candidate))
        if code == 1 and not declarations:
            return ""  # The IR source mapper requires a FIR selection.
        # Only a clean result in this buffer can skip the existing diagnostic and IR path.
        if code == 0 and len(declarations) == 1 and next(iter(declarations))[2] == "buffer.kt":
            exit_code, stdout = code, candidate
    if exit_code is None:
        # Plain receiver menus consume FIR types and members only. Keep the IR
        # path for navigation, diagnostic proofs and binary source attachments.
        menu_only = (pin == "2.4.21" and not lookup and not scoped_receiver_menu
                     and not attachments and RECEIVER_MARKER in source_text)
        exit_code, stdout = compile_sources(sources, diagnostics=diagnostics if lookup or scoped_receiver_menu else None,
                                            metadata_only=menu_only)
    members = sorted(set(MEMBER.findall(stdout)))
    if lookup:
        # These exact results require clean compilation of the directive or surrounding value,
        # rather than the exception for diagnostics outside an otherwise resolved call.
        if exit_code not in (0, 1) or len(members) != 1:
            return ""
        if source_write_binding is not None:
            writes = set(SOURCE_WRITE.findall(stdout))
            if source_write_binding:
                if writes != {("buffer.kt", str(source_write_binding))}:
                    return ""
            elif len(writes) != 1 and not (not writes and BINARY.search(stdout)):
                return ""
        if expected_lazy_calls:
            actual_lazy_calls = {tuple(map(int, match)) for match in STANDARD_LAZY.findall(stdout)}
            if not set(expected_lazy_calls).issubset(actual_lazy_calls):
                return ""
        if verified_lookup is not None:
            expected_kind, expected_name = verified_lookup
            kind, name = members[0][:2]
            # These syntax witnesses require a clean, exact FIR result.
            if exit_code != 0 or name != expected_name or (expected_kind is not None and kind != expected_kind):
                return ""
        if exit_code != 0:
            if budget_proven_jump and callable_reference_lookup(source, lookup):
                # Only a recovered budget drop requires clean compilation of the expected type.
                return ""
            exact_values = {"GODOT_K2_IMPORT_CANDIDATE", "GODOT_K2_SINGLETON_VALUE_CANDIDATE",
                            "GODOT_K2_CONSTRUCTOR_ALIAS_REFERENCE_CANDIDATE", "GODOT_K2_ANNOTATION_ALIAS_CANDIDATE",
                            "GODOT_K2_ANNOTATION_ARGUMENT_CANDIDATE", "GODOT_K2_DELEGATED_ARGUMENT_CANDIDATE",
                            "GODOT_K2_IMPLICIT_INVOKE_ARGUMENT_CANDIDATE", "GODOT_K2_NAMED_VARARG_ARGUMENT_CANDIDATE",
                            "GODOT_K2_DATA_COPY_ARGUMENT_CANDIDATE", "GODOT_K2_SUSPEND_CALL_CANDIDATE",
                            "GODOT_K2_TYPE_PARAMETER_CANDIDATE", "GODOT_K2_LOCAL_CLASS_TYPE_CANDIDATE",
                            "GODOT_K2_BACKING_FIELD_CANDIDATE",
                            "GODOT_K2_THIS_RECEIVER_CANDIDATE", "GODOT_K2_SUPER_RECEIVER_CANDIDATE",
                            "GODOT_K2_RETURN_LABEL_CANDIDATE", "GODOT_K2_JUMP_LABEL_CANDIDATE",
                            "GODOT_K2_INHERITED_ARGUMENT_CANDIDATE", "GODOT_K2_CONSTRUCTOR_ALIAS_ARGUMENT_CANDIDATE",
                            "GODOT_K2_INTERFACE_DELEGATE_CANDIDATE"}
            if exact_values.intersection(stdout.splitlines()) or not errors_allow_fir_call(
                    source, lookup, stdout, "".join(diagnostics)):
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
            attached = binary_source(compiler, pin, binary.pop(), attachments, members[0][0] == "4")
            if attached:
                result += "\n" + attached
        return result
    if scoped_receiver_menu:
        if exit_code != 1 or not exact_receiver_menu_diagnostic(source, scoped_receiver_menu, "\n".join(diagnostics)):
            return ""
        actual_lazy_calls = {tuple(map(int, match)) for match in STANDARD_LAZY.findall(stdout)}
        if not set(expected_lazy_calls).issubset(actual_lazy_calls):
            return ""
        members = [member for member in members if member[1].startswith(prefix)]
    types = set(ANSWER.findall(stdout))
    if exit_code not in (0, 1):
        return ""
    if not types:
        packages = set(PACKAGE_RECEIVER.findall(stdout))
        if len(packages) == 1:
            return qualified_package_completions(source_text, sources, output, env, prefix, packages.pop(),
                                                      complete_scope, coverage, compile_sources)
    if len(types) != 1:
        return ""
    class_name, nullable, source_class = types.pop()
    before, _, after = source_text.partition(RECEIVER_MARKER)
    _, trailing_lambda = authored_call_arguments(after.removeprefix(RECEIVER_ARGUMENT_MARKER))
    if trailing_lambda:
        # Scope discovery can report overloads whose receiver fits but whose authored
        # arguments do not. Only FIR's selected call may produce the final row.
        if not checked_menu_scope or coverage or not IDENTIFIER.fullmatch(prefix):
            return ""
        names = {name for kind, name, _, _ in members if kind == "1"}
        names.update(CONTEXT_DEFERRED.findall(stdout))
        names = {name for name in names if name != prefix and name.startswith(prefix) and IDENTIFIER.fullmatch(name)}
        if len(names) > CONTEXT_COMPLETION_CANDIDATES:
            return ""
        verified = verified_completion_rows(before, after.removeprefix(RECEIVER_ARGUMENT_MARKER),
                                            sorted(names), sources, output, env, compile_sources, kinds=("1",))
        return "\n".join([f"{class_name} {nullable} {source_class}", *verified.splitlines()[1:]])
    if "GODOT_KOTLIN_COMPLETION_CONTEXT_PREFIX" in env:
        deferred = {name for name in CONTEXT_DEFERRED.findall(stdout)
                    if name.startswith(prefix) and IDENTIFIER.fullmatch(name)}
        to_verify = deferred.difference(name for _, name, _, _ in members)
        if to_verify and len(deferred) <= CONTEXT_COMPLETION_CANDIDATES:
            before, _, after = source_text.partition(RECEIVER_MARKER)
            # Compile actual calls with the user's existing receiver, arguments,
            # lambda and expected type. A lexical seed cannot supply a menu row.
            verified = verified_completion_rows(before, after, sorted(to_verify), sources, output, env,
                                                compile_sources, kinds=("1",),
                                                proof=("GODOT_KOTLIN_COMPLETION_CONTEXT_PROOF", CONTEXT_CONFIRMED))
            members = sorted({*members, *(tuple(row.split(" ")) for row in verified.splitlines()[1:])})
    if len(members) > 4096:
        return ""
    return "\n".join([f"{class_name} {nullable} {source_class}", *(" ".join(member) for member in members)])


class GradleRoots(NamedTuple):
    paths: list[str]
    complete: bool
    compilation: str = ""
    digest: str = ""


def gradle_root_model(project):
    manifest = project / GRADLE_ROOTS
    try:
        if manifest.resolve() != manifest:
            return GradleRoots([], False)
        data = pinned_file(str(manifest), 16_384)
        if data is None:
            return GradleRoots([], not manifest.exists())
        header, *rows = data.decode("utf-8").splitlines()
        if header != "godot-kotlin-source-roots-v1":
            return GradleRoots([], False)
        compilation = ""
        if rows and rows[0].startswith("COMPILATION\t"):
            compilation = rows.pop(0).partition("\t")[2]
            if not compilation or not all(32 <= ord(ch) != 127 for ch in compilation):
                return GradleRoots([], False)
        incomplete = "INDEX\tpartial" in rows
        roots = [root for root in rows if root != "INDEX\tpartial"]
        return GradleRoots(roots, not incomplete, compilation, hashlib.sha256(data).hexdigest())
    except (OSError, ValueError, UnicodeError, RuntimeError):
        return GradleRoots([], False)


def gradle_roots(project, absolute=False, root_model=None):
    model = gradle_root_model(project) if root_model is None else root_model
    return [root for root in model.paths if Path(root).is_absolute() == absolute][:32]


def gradle_root_model_complete(project, env, root_model=None):
    if root_model is None:
        root_model = gradle_root_model(project)
    roots = root_model.paths
    local = sum(not Path(root).is_absolute() for root in roots)
    manual = env.get("GODOT_KOTLIN_COMPLETION_SOURCE_ROOTS", "").split(os.pathsep)
    if not root_model.complete or local > 32 or len(roots) - local > 32 or len(manual) > 16:
        return False
    external_coverage = []
    authorized_external_roots(project, env, coverage=external_coverage, root_model=root_model)
    return not external_coverage


def source_roots(project, configured, root_model=None):
    # Treat the Gradle manifest as an untrusted list and apply the same containment rules as launch roots.
    roots = []
    parts = configured.split(os.pathsep) if configured else []
    for entry in ["scripts", *parts[:16], *gradle_roots(project, root_model=root_model)]:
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


def external_source_roots(project, configured_project, configured, configured_gradle_bases="", *, coverage=None, root_model=None):
    # An opened project can supply a Gradle manifest, but only the trusted editor launch
    # can grant extra reads. Bind the grant to one canonical project.
    if project is None or configured_project != str(project):
        return []

    def usable_root(root):
        if (not root.is_absolute() or not root.name or root.is_relative_to(project)
                or project.is_relative_to(root) or not safe_relative(root.as_posix()[1:])):
            return False
        try:
            return root.resolve(strict=True) == root and root.is_dir() and not (root / ".gdignore").exists()
        except (OSError, RuntimeError):
            return False

    roots = []
    explicit = configured.split(os.pathsep) if configured else []
    configured_bases = configured_gradle_bases.split(os.pathsep) if configured_gradle_bases else []
    if coverage is not None and (len(explicit) > 8 or len(configured_bases) > 8):
        coverage.append(False)
    explicit = explicit[:8]
    for index, entry in enumerate(explicit, start=1):
        root = Path(entry)
        if usable_root(root) and not any(root.is_relative_to(previous) for previous, _ in roots):
            roots.append((root, f"library/workspace-root-{index}/"))

    bases = [Path(entry) for entry in configured_bases[:8]]
    bases = [base for base in bases if usable_root(base)]
    if bases:
        next_index = len(explicit) + 1
        for entry in gradle_roots(project, absolute=True, root_model=root_model):
            root = Path(entry)
            if not any(root != base and root.is_relative_to(base) for base in bases):
                continue
            if not usable_root(root) or any(root.is_relative_to(previous) for previous, _ in roots):
                continue
            if any((ancestor / ".gdignore").exists() for ancestor in root.parents
                   if any(ancestor.is_relative_to(base) for base in bases)):
                continue
            if len(roots) == 8:
                if coverage is not None:
                    coverage.append(False)
                break
            roots.append((root, f"library/workspace-root-{next_index}/"))
            next_index += 1
    return roots


def skip_whitespace(text, index):
    while index < len(text) and text[index].isspace():
        index += 1
    return index


def angle_brackets_end(text, index):
    """Index past a balanced `<...>`, or None. `->` is one token, and parentheses nest inside it."""
    depth = 0
    parens = 0
    while index < len(text):
        char = text[index]
        if char == "(":
            parens += 1
        elif char == ")":
            if not parens:
                return None
            parens -= 1
        elif not parens:
            if text.startswith("->", index):
                index += 2
                continue
            if char == "<":
                depth += 1
            elif char == ">":
                depth -= 1
                if not depth:
                    return index + 1
        index += 1
    return None


def parentheses_end(text, index):
    depth = 0
    while index < len(text):
        if text[index] in "([":
            depth += 1
        elif text[index] in ")]":
            depth -= 1
            if not depth:
                return index + 1
        index += 1
    return None


def function_name(text, start):
    """The name one `fun` keyword declares and the index of its `(`, or (None, None) when unconfirmable.

    Every declaration is confirmed on its own: a type parameter list, an annotation carrying arguments
    and a receiver type are walked structurally. A name this reader cannot pin down refuses the whole
    file, so a misread head may never stand in for a candidate that is not there.
    """
    name, index = callable_declaration_name(text, start)
    if index is None or index >= len(text) or text[index] != "(":
        return None, None
    return name, index


def callable_declaration_name(text, start):
    """Find a function or property name after any type parameters and receiver segments."""
    index = skip_whitespace(text, start)
    if index < len(text) and text[index] == "<":
        index = angle_brackets_end(text, index)
        if index is None:
            return None, None
        index = skip_whitespace(text, index)
    declared = None
    while True:
        while index < len(text) and text[index] == "@":
            annotation = CLASS_ANNOTATION.match(text, index)
            if annotation is None:
                return None, None
            index = skip_whitespace(text, annotation.end())
            if index < len(text) and text[index] == "(":
                index = parentheses_end(text, index)
                if index is None:
                    return None, None
                index = skip_whitespace(text, index)
        if declared is None and index < len(text) and text[index] == "(":
            # Function types used as receivers are enclosed in another pair of parentheses.
            # A destructuring declaration or anonymous function lacks the receiver's following dot.
            end = parentheses_end(text, index)
            if end is None:
                return None, None
            index = skip_whitespace(text, end)
            if index < len(text) and text[index] == "?":
                index = skip_whitespace(text, index + 1)
            if index >= len(text) or text[index] != ".":
                return None, None
            index = skip_whitespace(text, index + 1)
        word = INDEX_IDENTIFIER.match(text, index)
        if word is None or word.group() in KOTLIN_HARD_KEYWORDS:
            return None, None
        declared = word.group()
        index = skip_whitespace(text, word.end())
        if index < len(text) and text[index] == "<":
            index = angle_brackets_end(text, index)
            if index is None:
                return None, None
            index = skip_whitespace(text, index)
        if index < len(text) and text[index] == "?":
            index = skip_whitespace(text, index + 1)
        if index >= len(text) or text[index] != ".":
            break
        index = skip_whitespace(text, index + 1)
    return declared, index


def mask_index_quoted_names(text):
    """Hide keywords inside an indexed quoted token without moving source offsets."""
    return re.sub(INDEX_QUOTED_NAME, lambda match: " " * len(match[0]), text) if "`" in text else text


def declaration_scan(text):
    """Declaration events in source order: braces, classifier/property names, and each `fun`'s own name.

    The regex's `fun` branch stops at the first `(`, so an annotation with arguments inside a type
    parameter list supplies the annotation's name instead of the function's. Only the structural walk
    decides a function's name. The same parser distinguishes a property name from its receiver type.
    The regex supplies classifier names, property keywords and brace depth.
    """
    events = []
    for match in DECLARATION.finditer(text):
        classifier, property_keyword, _function, brace = match.groups()
        if brace:
            events.append((match.start(), (brace,)))
        elif classifier:
            events.append((match.start(), ("name", classifier)))
        elif property_keyword:
            property_name, _ = callable_declaration_name(text, match.end())
            if property_name:
                events.append((match.start(), ("name", property_name)))
            else:
                events.append((match.start(), ("unknown_property", None)))
    # A keyword within a supported quoted identifier is part of its name.
    plain_function = re.compile(r"\s*" + IDENTIFIER.pattern + r"\s*\(")
    for match in FUN_KEYWORD.finditer(mask_index_quoted_names(text)):
        declared, paren = function_name(text, match.end())
        plain = plain_function.match(text, match.end())
        no_receiver = plain is not None and paren is not None and plain.end() == paren + 1
        events.append((match.start(), ("fun", declared, paren, no_receiver)))
    events.sort(key=lambda event: event[0])
    return [event for _, event in events]


@dataclass
class SourceHeader:
    package: str
    imports: set[str]
    names: set[str]
    references: set[str]
    qualified: set[tuple[str, ...]]
    plain_functions: set[str]
    escaped: bool = False
    unparsed_fun: bool = False
    unparsed_package: bool = False
    nested_comment: bool = False
    incomplete_literal: bool = False


def source_header(content, *, complete_references=False, complete_names=False):
    header, nested_comment, complete_literal = kotlin_source_mask(
        content[:SOURCE_HEADER_BYTES].decode("utf-8", errors="replace"))
    names = set()
    plain_functions = set()
    other_declarations = set()
    depth = 0
    unparsed_fun = False
    unparsed_property = False
    declarations = header
    references = header
    if len(content) > SOURCE_HEADER_BYTES and (complete_names or complete_references):
        # The full census must still see declarations after the priority header.
        full, nested, complete_literal = kotlin_source_mask(content.decode("utf-8", errors="replace"))
        nested_comment |= nested
        if complete_names:
            declarations = full
        if complete_references:
            references = full
    for event in declaration_scan(declarations):
        if event[0] == "{":
            depth += 1
        elif event[0] == "}":
            depth = max(0, depth - 1)
        elif event[0] == "fun":
            # A `fun` whose own name is unconfirmed is a declaration this reader cannot enumerate, so its
            # file may never be used to prove a candidate absent. Counting matches cannot see a misread head.
            if event[1] is None:
                unparsed_fun = True
            elif depth == 0:
                names.add(event[1])
                (plain_functions if event[3] else other_declarations).add(event[1])
        elif depth == 0:
            if event[0] == "unknown_property":
                unparsed_property = True
            else:
                names.add(event[1])
                other_declarations.add(event[1])
    # Imports and the package declaration already have their own lexical rules.
    qualified = {tuple(QUALIFIED_SEPARATOR.split(name))
                 for name in INDEX_QUALIFIED_REFERENCE.findall(PACKAGE_OR_IMPORT.sub(" ", references))}
    package = PACKAGE.search(declarations)
    imports = set(IMPORT.findall(declarations))
    escaped = ("`" in references and ("`" in re.sub(INDEX_QUOTED_NAME, "", references)
                                    or INDEX_QUOTED_DIRECTIVE.search(references) is not None))
    package_name = package[1] if package else ""
    unparsed_package = (REFERENCE_PACKAGE_HEAD.search(declarations) is not None
                        and reference_package(declarations) != package_name)
    known_plain = set() if unparsed_property else plain_functions - other_declarations
    return SourceHeader(package_name, imports, names, set(INDEX_IDENTIFIER.findall(references)),
                        qualified, known_plain, escaped, unparsed_fun, unparsed_package,
                        nested_comment, not complete_literal)


@dataclass
class IndexedSource:
    path: Path
    resource: str
    header: SourceHeader
    metadata: os.stat_result
    digest: str | None


def caret_names(source, lookup):
    """The declaration name a jump request points at, or nothing when the range is unusable."""
    if not lookup:
        return ()
    start, _, end = lookup.partition(":")
    if not start.isdigit() or not end.isdigit():
        return ()
    start, end = int(start), int(end)
    if start > end or end > 256_000:
        return ()
    try:
        # ScriptCompletion.kt reports UTF-16 code units of the buffer with the caret marker removed.
        units = source.read_bytes().decode("utf-8", errors="replace").encode("utf-16-le", errors="surrogatepass")
    except OSError:
        return ()
    if end * 2 > len(units):
        return ()
    for boundary in (start * 2, end * 2):
        if 0 < boundary < len(units) and 0xDC00 <= int.from_bytes(units[boundary:boundary + 2], "little") <= 0xDFFF:
            return ()
    segment = units[start * 2:end * 2].decode("utf-16-le", errors="replace")
    if "`" in segment:
        # An escaped name is not one identifier: splitting it would seed an unrelated trailing word run.
        return ()
    names = IDENTIFIER.findall(segment)
    # A qualified reference ends in the declaration name; the leading segments are its package.
    return (names[-1],) if names else ()


IMPORT_ALIAS = re.compile(r"(?m)^[ \t]*import\s+[\w.]+\*?[ \t]+as[ \t]+")
SIMPLE_ALIAS_IMPORT = re.compile(
    r"(?m)^[ \t]*import[ \t]+((?:" + IDENTIFIER.pattern + r"\.)+" + IDENTIFIER.pattern
    + r")[ \t]+as[ \t]+(" + IDENTIFIER.pattern + r")[ \t]*;?[ \t]*(?=\r?$)"
)
SIMPLE_SOURCE_IMPORT = re.compile(
    r"(?m)^[ \t]*import[ \t]+(?:" + IDENTIFIER.pattern + r"\.)*" + IDENTIFIER.pattern
    + r"(?:\.\*)?[ \t]*;?[ \t]*(?=\r?$)"
)
IMPORT_KEYWORD = re.compile(r"\bimport\b")
IMPORT_CONTINUATION = re.compile(r"\.|as\b")
FUNCTION_SCOPE = re.compile(
    r"(?:(?:public|internal|protected|private|final|open|abstract|sealed|expect|actual|external"
    r"|inline|suspend|operator|infix|tailrec)\s+)*fun\b")
CLASS_SCOPE = re.compile(CLASS_MODIFIERS.pattern + r"(?:class|interface|object)\s+[^\W\d]\w*")
EXTENSION_FUNCTION_SCOPE = re.compile(r"\bfun\s+(?:[^\W\d]\w*\.)+[^\W\d]\w*\s*\(")
LOCAL_BINDING = re.compile(INDEX_QUOTED_NAME + r"|\b(?:val|var)\s+(" + INDEX_IDENTIFIER.pattern
                           + r")\s*(:[^=\n;]*)?(=[^\n;]*)?")
DESTRUCTURED = re.compile(r"\b(?:val|var)\s*\(")
FUNCTION_NAME = re.compile(r"^\s*(?:<[^>]*>\s*)?" + INDEX_IDENTIFIER.pattern)
RECEIVER = re.compile(r"([^\W\d]\w*)\s*(\?)?\.\s*$")
RECEIVER_NAME_AT_END = re.compile(r"(?<!\w)" + IDENTIFIER.pattern + r"\Z")
PLAIN_PARAMETER_TYPE = IDENTIFIER.pattern + r"(?:\s*\.\s*" + IDENTIFIER.pattern + r")*\s*\??"
# Recognize literals and primitive comparisons without adding declaration
# dependencies. The compiler still checks the original expression and its type.
DECIMAL_DIGITS = r"[0-9](?:[0-9_]*[0-9])?"
HEXADECIMAL_DIGITS = r"[0-9a-fA-F](?:[0-9a-fA-F_]*[0-9a-fA-F])?"
BINARY_DIGITS = r"[01](?:[01_]*[01])?"
EXPONENT = r"[eE][+-]?" + DECIMAL_DIGITS
INTEGER_DEFAULT = r"(?:" + DECIMAL_DIGITS + r"|0[xX]" + HEXADECIMAL_DIGITS + r"|0[bB]" + BINARY_DIGITS + r")"
FRACTION_DEFAULT = r"(?:" + DECIMAL_DIGITS + r")?\." + DECIMAL_DIGITS
FLOAT_DEFAULT = (r"(?:" + FRACTION_DEFAULT + r"(?:" + EXPONENT + r")?|"
                 + DECIMAL_DIGITS + EXPONENT + r")[fF]?|" + DECIMAL_DIGITS + r"[fF]")
PLAIN_PARAMETER_DEFAULT = (r"(?:[+-]?(?:" + INTEGER_DEFAULT + r"(?:[lL]|[uU][lL]?)?|"
                           + FLOAT_DEFAULT + r")|true|false|null)")
LITERAL_ESCAPE = r"""\\(?:[btnr"'\\$]|u[0-9a-fA-F]{4})"""
PLAIN_STRING_LITERAL = re.compile(r'"(?:[^"\\$\r\n]|' + LITERAL_ESCAPE + r')*"')
PLAIN_CHAR_LITERAL = re.compile(r"'(?:[^'\\\r\n]|" + LITERAL_ESCAPE + r")'")


class KotlinTemplate(NamedTuple):
    end: int
    entries: list[tuple[bool, str]]
    proof_supported: bool


KOTLIN_HIDDEN_START = re.compile(r"//|/\*|[\"'\x60$]")
KOTLIN_INTERPOLATION_START = re.compile(r"//|/\*|[\"'\x60\x24{}]")
KOTLIN_COMMENT_MARKER = re.compile(r"/\*|\*/")
KOTLIN_LINE_END = re.compile(r"[\r\n]")
KOTLIN_LITERAL_ESCAPE = re.compile(LITERAL_ESCAPE)
MAX_TEMPLATE_DEPTH = 8


def kotlin_comment_end(text, start):
    if text.startswith("//", start):
        end = KOTLIN_LINE_END.search(text, start + 2)
        return (len(text) if end is None else end.start()), False, True
    depth = 1
    nested = False
    for marker in KOTLIN_COMMENT_MARKER.finditer(text, start + 2):
        if marker[0] == "/*":
            depth += 1
            nested = True
        else:
            depth -= 1
            if not depth:
                return marker.end(), nested, True
    return len(text), nested, False


def kotlin_quoted_end(text, start):
    delimiter = text[start]
    index = start + 1
    while index < len(text):
        if text[index] == delimiter:
            return index + 1
        if text[index] in "\r\n":
            return None
        index += 2 if delimiter == "'" and text[index] == "\\" else 1
    return None


def kotlin_interpolation_end(text, start, depth):
    if depth > MAX_TEMPLATE_DEPTH:
        return None
    index = start
    braces = 0
    while marker := KOTLIN_INTERPOLATION_START.search(text, index):
        index = marker.start()
        token = marker[0]
        if token in ("//", "/*"):
            index, _, complete = kotlin_comment_end(text, index)
            if not complete:
                return None
        elif token in ("'", "\x60"):
            index = kotlin_quoted_end(text, index)
            if index is None:
                return None
        elif token in ('"', "$"):
            if token == "$":
                quote = index + 1
                while text[quote:quote + 1] == "$":
                    quote += 1
                if text[quote:quote + 1] != '"':
                    index = quote
                    continue
            literal = kotlin_template(text, index, depth)
            if literal is None:
                return None
            index = literal.end
        elif token == "}":
            if not braces:
                return index
            index += 1
            braces -= 1
        else:
            braces += 1
            if braces > MAX_TEMPLATE_DEPTH:
                return None
            index += 1
    return None


def kotlin_template(text, start, depth=0):
    if depth > MAX_TEMPLATE_DEPTH:
        return None
    index = start
    while text[index:index + 1] == "$":
        index += 1
    threshold = index - start
    if threshold == 1 or text[index:index + 1] != '"':
        return None
    raw = text.startswith('"""', index)
    delimiter = '"""' if raw else '"'
    index += len(delimiter)
    supported = threshold <= 3
    threshold = max(1, threshold)
    entries = []
    while index < len(text):
        if text.startswith(delimiter, index):
            end = index + len(delimiter)
            if raw and text[end:end + 1] == '"':
                # Bounded proof does not depend on runs of closing quotes.
                supported = False
                while text[end:end + 1] == '"':
                    end += 1
            return KotlinTemplate(end, entries, supported)
        char = text[index]
        if not raw:
            if char in "\r\n":
                return None
            if char == "\\":
                escape = KOTLIN_LITERAL_ESCAPE.match(text, index)
                supported &= escape is not None
                index = escape.end() if escape is not None else index + 2
                continue
        if char != "$":
            index += 1
            continue
        dollar = index
        while text[index:index + 1] == "$":
            index += 1
        if index - dollar < threshold:
            continue
        if text[index:index + 1] == "{":
            close = kotlin_interpolation_end(text, index + 1, depth + 1)
            if close is None:
                return None
            if len(entries) < 16:
                entries.append((False, text[index + 1:close]))
            else:
                supported = False
            index = close + 1
        elif identifier := IDENTIFIER.match(text, index):
            if len(entries) < 16:
                entries.append((True, identifier[0]))
            else:
                supported = False
            index = identifier.end()
        elif text[index:index + 1] == "\x60":
            index = kotlin_quoted_end(text, index)
            if index is None:
                return None
            supported = False
    return None


def kotlin_source_mask(text, *, keep_offsets=False):
    """Mask complete Kotlin literals and comments; report a boundary that cannot be proven."""
    nested_comment = False
    if "$" not in text and "/*" not in text:
        return HIDDEN_TEXT.sub(lambda match: " " * (len(match[0]) if keep_offsets else 1), text), False, True

    chunks = []
    copied = 0
    index = 0
    complete = True
    while marker := KOTLIN_HIDDEN_START.search(text, index):
        start = marker.start()
        token = marker[0]
        if token in ("//", "/*"):
            index, nested, complete = kotlin_comment_end(text, start)
            nested_comment |= nested
        elif token in ("'", "\x60"):
            index = kotlin_quoted_end(text, start)
            complete = index is not None
            if complete and token == "\x60":
                continue
        else:
            if token == "$":
                index = start + 1
                while text[index:index + 1] == "$":
                    index += 1
                if text[index:index + 1] != '"' or index - start == 1:
                    continue
            literal = kotlin_template(text, start)
            complete = literal is not None
            index = literal.end if literal is not None else None
        if not complete:
            index = len(text)
        chunks.extend((text[copied:start], " " * (index - start if keep_offsets else 1)))
        copied = index
        if not complete:
            break
    chunks.append(text[copied:])
    return "".join(chunks), nested_comment, complete


PLAIN_PARAMETER = re.compile(r"(" + IDENTIFIER.pattern + r")\s*:\s*")
SIGNED_DECIMAL_DEFAULT = r"[+-]?" + DECIMAL_DIGITS
DECIMAL_COMPARISON_DEFAULT = SIGNED_DECIMAL_DEFAULT + r"\s*(?:<=|>=|<|>)\s*" + SIGNED_DECIMAL_DEFAULT
GROUPED_COMPARISON_DEFAULT = r"\(\s*" + DECIMAL_COMPARISON_DEFAULT + r"\s*\)"
PARAMETER_END = re.compile(
    r"(?:=\s*(?:" + PLAIN_PARAMETER_DEFAULT + r"|#|" + DECIMAL_COMPARISON_DEFAULT
    + "|" + GROUPED_COMPARISON_DEFAULT + r")\s*)?(?:,\s*|$)"
)
PLAIN_FUNCTION_HEADER = re.compile(
    IDENTIFIER.pattern + r"\s*\((?P<parameters>(?:[^()]|"
    + GROUPED_COMPARISON_DEFAULT + r")*)\)(?P<tail>[^()]*)"
)
TYPE_TEST_SCOPE = re.compile(r"(?:^|\n)[ \t]*if\s*\(\s*(" + IDENTIFIER.pattern
                             + r")\s+(!?is)\s+" + PLAIN_PARAMETER_TYPE + r"\s*\)\s*\Z")
GUARD_LITERAL = r'(?:null|true|false|-?[0-9]+|"[^"\\$\r\n]*")'
GUARD_THROW_CALLEE = IDENTIFIER.pattern + r"(?:[ \t]*\.[ \t]*" + IDENTIFIER.pattern + r")*"
TERMINATING_GUARD_BODY = re.compile(
    r"\s*(?:return(?:[ \t]+" + GUARD_LITERAL + r")?|throw[ \t]+" + GUARD_THROW_CALLEE
    + r"[ \t]*\([ \t]*(?:" + GUARD_LITERAL + r")?[ \t]*\))\s*;?\s*\}"
)
ELSE_GUARD_BODY = re.compile(r"[^{}]*\}\s*else\s*\{")


def preserved_mask(text):
    """Mask comments and literals without moving any offset the editor reported."""
    return kotlin_source_mask(text, keep_offsets=True)[0]


def scope_header(original):
    """Keep only the dependency-free fact about a quoted declaration default."""
    def mask_token(match):
        token = match.group()
        if token.startswith(('"', "'")):
            literal = PLAIN_STRING_LITERAL if token.startswith('"') else PLAIN_CHAR_LITERAL
            # Keep quoted literals distinct from numeric operands. Unsupported
            # literals still block the plain-parameter proof.
            marker = "#" if literal.fullmatch(token) else "!"
            return marker + " " * (len(token) - 1)
        return " " * len(token)

    return PACKAGE_OR_IMPORT.sub(" ", HIDDEN_TEXT.sub(mask_token, original)).strip()


def import_alias_scope(masked, original, expected_alias=None, receiver_uses=()):
    """Accept only renamed imports at proven callable type or receiver positions."""
    aliases = {}
    used = {}
    targets = []
    directives = []
    for occurrence in IMPORT_ALIAS.finditer(masked):
        directive = SIMPLE_ALIAS_IMPORT.match(original, occurrence.start())
        if directive is None:
            return None
        alias = directive[2]
        # Kotlin implicit call names (operators, components and delegation) start
        # lowercase and can bind even when their spelling is absent from the source.
        if not alias.isascii() or not alias[0].isupper() or alias in aliases:
            return None
        package, _, name = directive[1].rpartition(".")
        aliases[alias] = (package, name)
        targets.append((package, name))
        directives.append(directive.span())
    if not aliases:
        return targets, masked, original, used

    # Do not let a validated alias hide a different, unreadable import in the same buffer.
    imports = set()
    all_directives = [*directives, *(match.span() for match in SIMPLE_SOURCE_IMPORT.finditer(original))]
    for start, end in all_directives:
        if IMPORT_CONTINUATION.match(masked, skip_whitespace(masked, end)):
            return None
        imports.add(original.index("import", start, end))
    if any(keyword.start() not in imports for keyword in IMPORT_KEYWORD.finditer(masked)):
        return None

    def without_directives(text):
        fragments = []
        cursor = 0
        for start, end in directives:
            fragments.extend((text[cursor:start], " " * (end - start)))
            cursor = end
        fragments.append(text[cursor:])
        return "".join(fragments)

    original_scope = without_directives(original)
    # Templates can use an alias even though the lexical mask hid the string.
    # Verbatim scanning can also decline a name mentioned only in a comment.
    for occurrence in IDENTIFIER.finditer(original_scope):
        name = occurrence[0]
        if name not in aliases:
            continue
        span = occurrence.span()
        if span != expected_alias and (span not in receiver_uses or len(aliases) != 1):
            return None
        used[name] = aliases[name]
    return targets, without_directives(masked), original_scope, used


def visible_packages(header):
    return {header.package, *(name.rpartition(".")[0] for name in header.imports)}


def scope_types(header):
    """The names the innermost surrounding declaration introduces, or None for an unreadable shape.

    A class contributes its constructor and supertypes, a function its parameter and return types.
    Parameter names come along too; they resolve to nothing and cost only a lookup.
    """
    keywords = mask_index_quoted_names(header)
    matches = [*FUNCTION_SCOPE.finditer(keywords), *CLASS_SCOPE.finditer(keywords)]
    if not matches:
        return None
    match = max(matches, key=lambda item: item.start())
    tail = header[match.end():]
    if match.group().endswith("fun"):
        # The enclosing function's own name is not a type the call depends on.
        tail = FUNCTION_NAME.sub("", tail, count=1)
    depth = 0
    for char in tail:
        if char in "([":
            depth += 1
        elif char in ")]":
            depth -= 1
        elif char == "=" and depth == 0:
            # An expression body can open a lambda with its own receiver, which this reader skips.
            return None
    return set(INDEX_IDENTIFIER.findall(tail))


def enclosing_scopes(masked, original, offset, receiver):
    """The open scopes and the first preceding terminal type guard in the same scope."""
    scopes = []
    terminal_braces = set()
    negative_else_braces = set()
    else_openings = set()
    guarded_scope = None
    first_terminal = None
    boundary = 0
    parens = 0
    for index, char in enumerate(masked[:offset]):
        if char in "([":
            parens += 1
        elif char in ")]":
            parens = max(0, parens - 1)
        elif char in "{};" and not parens:
            if char == "{":
                header = PACKAGE_OR_IMPORT.sub(" ", masked[boundary:index]).strip()
                type_test = TYPE_TEST_SCOPE.search(header) if receiver else None
                if index in else_openings:
                    scopes.append((None, index))
                elif type_test is not None and type_test[1] == receiver:
                    if type_test[2] == "!is":
                        alternative = ELSE_GUARD_BODY.match(masked, index + 1, offset)
                        if alternative is not None:
                            negative_else_braces.add(index)
                            else_openings.add(alternative.end() - 1)
                        elif TERMINATING_GUARD_BODY.match(original, index + 1, offset) is not None:
                            # Use the original text so a masked expression cannot hide dependencies.
                            terminal_braces.add(index)
                        else:
                            return None
                    scopes.append((None, index))
                elif scope_types(header) is not None:
                    scopes.append((scope_header(original[boundary:index]), index))
                else:
                    return None
            elif char == "}":
                if not scopes:
                    return None
                header, opening = scopes.pop()
                if header is None and opening not in negative_else_braces:
                    # A completed positive block contributes no fact. A terminal negative test
                    # narrows its receiver only in the same surrounding scope.
                    if opening not in terminal_braces:
                        return None
                    if guarded_scope is not None and guarded_scope != scopes:
                        return None
                    guarded_scope = scopes.copy()
                    if first_terminal is None:
                        first_terminal = opening
            boundary = index + 1
        elif char == "{":
            # A block argument can carry its own receiver, which this reader does not model.
            return None
    if guarded_scope is not None and guarded_scope != scopes:
        return None
    return scopes, first_terminal


def local_bindings(masked):
    """The buffer's own val/var types, None for one whose declaration this reader cannot finish."""
    bindings = {}
    for match in LOCAL_BINDING.finditer(masked):
        if match.group(1) is None:
            # This is an entire escaped token, so its contents cannot declare a binding.
            continue
        text = (match.group(2) or "") + (match.group(3) or "")
        opened = sum(text.count(char) for char in "([{")
        closed = sum(text.count(char) for char in ")]}")
        bindings[match.group(1)] = (set(INDEX_IDENTIFIER.findall(text))
                                    if text.lstrip(":=").strip() and opened == closed else None)
    return bindings


CLOSED_LAMBDA_ATOM = (r"(?:" + IDENTIFIER.pattern + r"|(?=[+.\-0-9])" + PLAIN_PARAMETER_DEFAULT + "|"
                      + PLAIN_CHAR_LITERAL.pattern + "|" + PLAIN_STRING_LITERAL.pattern + ")")
LAMBDA_EXPRESSION_TOKEN = re.compile(
    r"(?P<space>\s+)|(?P<literal>" + PLAIN_CHAR_LITERAL.pattern + "|"
    + FLOAT_DEFAULT + "|" + INTEGER_DEFAULT + r"(?:[lL]|[uU][lL]?)?)|(?P<name>" + IDENTIFIER.pattern + r")|"
    r"(?P<symbol>\?\.|\?:|->|===|!==|==|!=|<=|>=|&&|\|\||\+\+|--|!!|::|\.\.<|\.\.|[+*/%<>=!\-]=|"
    r"[.(),:{}?\[\]+*/%<>=!\-])"
)
LAMBDA_PREFIX_OPERATORS = {"+": "unaryPlus", "-": "unaryMinus", "!": "not"}
LAMBDA_BINARY_OPERATORS = {
    "+": "plus", "-": "minus", "*": "times", "/": "div", "%": "rem",
    "<": "compareTo", "<=": "compareTo", ">": "compareTo", ">=": "compareTo",
    "==": "equals", "!=": "equals",
    "===": None, "!==": None, "&&": None, "||": None, "?:": None,
}


class LambdaDependencies(NamedTuple):
    names: set[str]
    captures: set[str]
    parameter_types: set[str]
    qualified: set[tuple[str, ...]]


def closed_lambda_dependencies(body, *, value_arguments=False, inherited_bindings=None, template_depth=0):
    """Read one bounded expression; the compiler still decides types and overloads."""
    tokens = []
    positions = []
    end = 0
    template_literals = {}
    while end < len(body):
        if len(tokens) >= 256:
            return None
        start = end
        if body[start] in ('"', "$"):
            literal = kotlin_template(body, start)
            if literal is None or not literal.proof_supported:
                return None
            template_literals[start] = literal
            kind = "template"
            end = literal.end
            value = body[start:end]
        else:
            token = LAMBDA_EXPRESSION_TOKEN.match(body, start)
            if token is None:
                return None
            end = token.end()
            if token.lastgroup == "space":
                continue
            kind = token.lastgroup
            value = token[0]
        tokens.append((value, kind))
        positions.append(start)
    tokens.append(("", "end"))
    positions.append(len(body))
    cursor = 0
    dependencies = set()
    captures = set()
    parameter_types = set()
    qualifiers = set()
    binding_scopes = list(inherited_bindings or ())

    def identifier():
        nonlocal cursor
        value, kind = tokens[cursor]
        if kind != "name" or value in KOTLIN_HARD_KEYWORDS:
            return None
        cursor += 1
        return value

    def name(*, member=False):
        value = identifier()
        if value is None:
            return False
        if member:
            dependencies.add(value)
        elif not any(value in bindings for bindings in binding_scopes):
            dependencies.add(value)
            captures.add(value)
        return True

    def take(value):
        nonlocal cursor
        if tokens[cursor][0] != value:
            return False
        cursor += 1
        return True

    def arguments(close, depth):
        nonlocal cursor
        if take(close):
            return True
        for _ in range(16):
            if tokens[cursor][1] == "name" and tokens[cursor + 1][0] == "=":
                if identifier() is None:
                    return False
                cursor += 1  # argument label delimiter
            if not expression(depth + 1):
                return False
            if take(close):
                return True
            if not take(","):
                return False
            if take(close):
                return True
        return False

    def authored_parameter_type():
        nonlocal cursor
        names = set()

        def record(spelling, arguments):
            names.add(spelling)
            return apply_anchor_arguments(spelling, arguments)

        start = positions[cursor]
        if tokens[cursor][1] != "name" and tokens[cursor][0] != "(":
            return None
        parsed = anchor_type(body, start, record)
        if parsed is None or parsed[0] is None:
            return None
        spelling = body[start:parsed[1]]
        if (not re.fullmatch(r"[\w.?,<>*():\s-]+", spelling)
                or re.search(r"\b(?:context\s*\(|suspend\s+(?=[\w(]))", spelling)):
            return None
        while positions[cursor] < parsed[1]:
            cursor += 1
        return names if positions[cursor] == parsed[1] else None

    def destructured_parameter():
        names = []
        components = set()
        for position in range(1, 17):
            element = identifier()
            if element is None:
                return None
            if element != "_":
                names.append(element)
                components.add(f"component{position}")
            if take(")"):
                return names, components
            if not take(","):
                return None
            if take(")"):
                return names, components
        return None

    def lambda_parameters():
        parameters = []
        types = set()
        components = set()
        if take("->"):
            return parameters, types, components
        for _ in range(16):
            if take("("):
                group = destructured_parameter()
                if group is None:
                    return None
                names, operators = group
                parameters.extend(names)
                components.update(operators)
            else:
                parameter = identifier()
                if parameter is None:
                    return None
                if parameter != "_":
                    parameters.append(parameter)
            if take(":"):
                annotation = authored_parameter_type()
                if annotation is None:
                    return None
                types.update(annotation)
            if take("->"):
                return parameters, types, components
            if not take(","):
                return None
        return None

    def lambda_body(depth):
        nonlocal cursor
        if depth > 8:
            return False
        start = cursor
        header = lambda_parameters()
        if header is None:
            cursor = start
            bindings = set()
        else:
            parameters, types, components = header
            bindings = set(parameters)
            if len(bindings) != len(parameters) or len(bindings) > 16:
                return False
            parameter_types.update(types)
            dependencies.update(part for spelling in types for part in IDENTIFIER.findall(spelling))
            # Only a named entry invokes its component function and adds its visible overloads.
            dependencies.update(components)
        binding_scopes.append(bindings)
        parsed = expression(depth)
        binding_scopes.pop()
        return parsed

    def template(literal):
        if template_depth >= MAX_TEMPLATE_DEPTH:
            return False
        for short, fragment in literal.entries:
            if short:
                if fragment in KOTLIN_HARD_KEYWORDS:
                    return False
                if not any(fragment in bindings for bindings in binding_scopes):
                    dependencies.add(fragment)
                    captures.add(fragment)
                continue
            embedded = closed_lambda_dependencies(fragment, inherited_bindings=binding_scopes,
                                                  template_depth=template_depth + 1)
            if embedded is None:
                return False
            dependencies.update(embedded.names)
            captures.update(embedded.captures)
            parameter_types.update(embedded.parameter_types)
            references = {tuple(QUALIFIED_SEPARATOR.split(name))
                          for name in INDEX_QUALIFIED_REFERENCE.findall(preserved_mask(fragment))}
            if any(len(reference) > 17 for reference in references):
                return False
            qualifiers.update(references)
            qualifiers.update(embedded.qualified)
        return True

    def operand(depth):
        nonlocal cursor
        if depth > 8:
            return False
        if tokens[cursor][0] in LAMBDA_PREFIX_OPERATORS:
            dependencies.add(LAMBDA_PREFIX_OPERATORS[tokens[cursor][0]])
            cursor += 1
            return operand(depth + 1)
        if take("("):
            # A generic-call spelling can resemble a comparison followed by a group.
            dependencies.add("invoke")
            if not expression(depth + 1) or not take(")"):
                return False
        elif take("{"):
            if not lambda_body(depth + 1) or not take("}"):
                return False
        elif tokens[cursor][1] == "template":
            if not template(template_literals[positions[cursor]]):
                return False
            cursor += 1
        elif tokens[cursor][1] == "literal" or tokens[cursor][0] in ("true", "false", "null"):
            cursor += 1
        elif not name():
            return False
        while True:
            if take("("):
                dependencies.add("invoke")
                if not arguments(")", depth):
                    return False
            elif take("["):
                dependencies.add("get")
                if not arguments("]", depth):
                    return False
            elif take("?.") or take("."):
                if not name(member=True):
                    return False
            elif take("{"):
                dependencies.add("invoke")
                if not lambda_body(depth + 1) or not take("}"):
                    return False
            else:
                return True

    def expression(depth):
        nonlocal cursor
        if not operand(depth):
            return False
        while tokens[cursor][0] in LAMBDA_BINARY_OPERATORS:
            operator = LAMBDA_BINARY_OPERATORS[tokens[cursor][0]]
            if operator:
                dependencies.add(operator)
            cursor += 1
            if not operand(depth):
                return False
        return True

    if inherited_bindings is not None:
        parsed = expression(0)
    elif value_arguments:
        parsed = take("(") and arguments(")", 0)
    else:
        parsed = lambda_body(0)
    return LambdaDependencies(dependencies, captures, parameter_types, qualifiers) if parsed and tokens[cursor][1] == "end" else None


class CallDependencies(NamedTuple):
    names: set[str]
    lambda_scope: bool
    captures: set[str] | None = None
    parameter_types: set[str] | None = None
    qualified: set[tuple[str, ...]] | None = None


def readable_lambda_capture(masked, original, declaration):
    annotation = declaration[2]
    if annotation is not None:
        declared_type = anchor_type(annotation, skip_whitespace(annotation, 1), apply_anchor_arguments)
        return declared_type is not None and declared_type[0] is not None and declared_type[1] == len(annotation)
    if declaration[3] is None or not masked.startswith("val", declaration.start()):
        return False
    initializer = original[declaration.start(3) + 1:declaration.end(3)].strip()
    if re.fullmatch(CLOSED_LAMBDA_ATOM, initializer) is None:
        return False
    following = skip_whitespace(masked, declaration.end())
    return (following == len(masked) or masked[following] == ";"
            or REFERENCE_FOLLOWING_DECLARATION.match(masked, following) is not None
            or REFERENCE_LOCAL_NEXT.match(masked, following) is not None)


def call_arguments(masked, original, offset):
    """Identifiers in bounded call type, value, and readable trailing lambda arguments."""
    limit = min(len(masked), offset + SOURCE_HEADER_BYTES)
    tail = masked[offset:limit]
    cursor = skip_whitespace(tail, 0)
    value_arguments = None
    if tail[cursor:cursor + 1] == "<":
        parsed = anchor_type_arguments(tail, cursor, apply_anchor_arguments, 0)
        if parsed is None or any(argument is None for argument in parsed[0]):
            return None
        cursor = parsed[1]
    type_arguments = set(INDEX_IDENTIFIER.findall(tail[:cursor]))
    if tail[cursor:cursor + 1] == "(":
        arguments_start = cursor
        depth = 0
        for index in range(cursor, len(tail)):
            char = tail[index]
            if char in "([":
                depth += 1
            elif char in ")]":
                depth -= 1
                if depth == 0:
                    cursor = index + 1
                    break
        else:
            return None
        after = skip_whitespace(tail, cursor)
        if after == len(tail) and limit < len(masked):
            # The bounded window cannot establish whether a trailing lambda follows.
            return None
        source_arguments = original[offset + arguments_start:offset + cursor]
        if tail[after:after + 1] != "{" and "{" not in tail[arguments_start:cursor]:
            if '$"' not in source_arguments and not any(token[0].startswith('"') and "$" in token[0] and not PLAIN_STRING_LITERAL.fullmatch(token[0])
                       for token in HIDDEN_TEXT.finditer(source_arguments)):
                return CallDependencies(set(INDEX_IDENTIFIER.findall(tail[:cursor])), False)
        value_arguments = closed_lambda_dependencies(source_arguments, value_arguments=True)
        if value_arguments is None:
            return None
        if tail[after:after + 1] != "{":
            return CallDependencies(type_arguments | value_arguments.names, True,
                                    value_arguments.captures, value_arguments.parameter_types,
                                    value_arguments.qualified)
        cursor = after
    if tail[cursor:cursor + 1] != "{":
        return None
    depth = 1
    for closing in range(cursor + 1, len(tail)):
        if tail[closing] == "{":
            depth += 1
            if depth > 8:
                return None
        elif tail[closing] == "}":
            depth -= 1
            if depth == 0:
                break
    else:
        return None
    body = closed_lambda_dependencies(original[offset + cursor + 1:offset + closing])
    if body is None:
        return None
    if value_arguments is not None:
        body.names.update(value_arguments.names)
        body.captures.update(value_arguments.captures)
        body.parameter_types.update(value_arguments.parameter_types)
        body.qualified.update(value_arguments.qualified)
    body.names.update(type_arguments)
    return CallDependencies(body.names, True, body.captures, body.parameter_types, body.qualified)


def plain_type_parameters(text):
    """Read the name and optional fully parsed bound of each inline type parameter."""
    # The bounded type parser must consume each bound, including its callable type
    # arguments. Bracketed and braced expressions stay outside the proof.
    if any(char in text for char in "[]{}"):
        return None
    names = set()
    cursor = skip_whitespace(text, 0)
    while cursor < len(text):
        parameter = IDENTIFIER.match(text, cursor)
        if parameter is None or parameter[0] in names or parameter[0] in KOTLIN_HARD_KEYWORDS:
            return None
        names.add(parameter[0])
        cursor = skip_whitespace(text, parameter.end())
        if text[cursor:cursor + 1] == ":":
            bound = anchor_type(text, skip_whitespace(text, cursor + 1), apply_anchor_arguments)
            if bound is None or bound[0] is None:
                return None
            cursor = bound[1]
        if cursor == len(text):
            break
        if text[cursor] != ",":
            return None
        cursor = skip_whitespace(text, cursor + 1)
    return names or None


def plain_function_parameter_types(header):
    """Read a simple named function with no implicit receiver, including one without parameters."""
    declaration = FUNCTION_SCOPE.match(header)
    if declaration is None or not header[declaration.end():declaration.end() + 1].isspace():
        return None
    cursor = skip_whitespace(header, declaration.end())
    type_names = set()
    if header[cursor:cursor + 1] == "<":
        end = angle_brackets_end(header, cursor)
        if end is None:
            return None
        type_names = plain_type_parameters(header[cursor + 1:end - 1])
        if type_names is None:
            return None
        cursor = skip_whitespace(header, end)
    function = PLAIN_FUNCTION_HEADER.fullmatch(header, cursor)
    if function is None:
        return None
    tail = function["tail"].strip()
    if tail.startswith(":"):
        result = anchor_type(tail, skip_whitespace(tail, 1), apply_anchor_arguments)
        if result is None or result[0] is None:
            return None
        tail = tail[result[1]:]
    if tail:
        where = re.match(r"where\s+", tail)
        if where is None:
            return None
        cursor = where.end()
        while True:
            constraint = PLAIN_PARAMETER.match(tail, cursor)
            if constraint is None or constraint[1] not in type_names:
                return None
            bound = anchor_type(tail, constraint.end(), apply_anchor_arguments)
            if bound is None or bound[0] is None:
                return None
            cursor = bound[1]
            if cursor == len(tail):
                break
            if tail[cursor] != ",":
                return None
            cursor = skip_whitespace(tail, cursor + 1)
    types = {}
    parameters = function["parameters"]
    cursor = skip_whitespace(parameters, 0)
    while cursor < len(parameters):
        parameter = PLAIN_PARAMETER.match(parameters, cursor)
        if parameter is None or parameter[1] in types or parameter[1] in KOTLIN_HARD_KEYWORDS:
            return None
        # Reuse the bounded type parser so generic commas remain inside their type. This
        # checks syntax only; scope_types supplies the names for the source closure.
        declared_type = anchor_type(parameters, parameter.end(), apply_anchor_arguments)
        if declared_type is None or declared_type[0] is None:
            return None
        end = PARAMETER_END.match(parameters, declared_type[1])
        if end is None:
            return None
        types[parameter[1]] = declared_type[0]
        cursor = end.end()
    return types


def plain_function_parameters(header):
    types = plain_function_parameter_types(header)
    return set(types) if types is not None else None


def has_plain_function_parameter(header, name):
    return name in (plain_function_parameters(header) or ())


def call_receiver(masked, offset):
    """The receiver's bare name, safe-call flag and grouping, or None for an unsupported qualifier."""
    prefix = masked[:offset]
    if not prefix.rstrip().endswith("."):
        return "", False, False
    match = RECEIVER.search(prefix)
    if match is None:
        # Parentheses do not change a bare receiver's identity. Never unwrap call arguments,
        # postfix expressions or arbitrary receivers merely because their last operand is a name.
        qualifier = prefix.rstrip().removesuffix(".")
        safe = qualifier.endswith("?")
        grouping = qualifier.removesuffix("?").rstrip()
        cursor = len(grouping)
        depth = 0
        while cursor and grouping[cursor - 1] == ")" and depth < 8:
            cursor -= 1
            while cursor and grouping[cursor - 1].isspace():
                cursor -= 1
            depth += 1
        if depth == 0:
            return None
        tail = grouping[:cursor]
        name_match = RECEIVER_NAME_AT_END.search(tail)
        if name_match is None or name_match[0] in KOTLIN_HARD_KEYWORDS:
            return None
        opening = tail[:name_match.start()].rstrip()
        for _ in range(depth):
            if not opening.endswith("("):
                return None
            opening = opening[:-1].rstrip()
        # Require a delimiter that cannot introduce arguments to a preceding expression.
        # In particular, a newline or a masked comment does not prove `f (value)` is grouping.
        if not opening or opening[-1] not in "=([{,;":
            return None
        return name_match[0], safe, True
    preceding = prefix[:match.start(1)]
    before = preceding.rstrip()
    if before and (before[-1] in ".?" or
                   ((before[-1].isalnum() or before[-1] == "_") and "\n" not in preceding[len(before):])):
        # An identifier on the preceding line can end a separate statement, but a qualifier dot
        # can continue a chained receiver across a newline.
        return None
    return match.group(1), bool(match.group(2)), False

CONSTRUCTOR_PROPERTY = re.compile(
    r"[ \t]*(?:(?:public|private|internal)[ \t]+)?val[ \t]+" + IDENTIFIER.pattern
    + r"\s*(?::\s*" + PLAIN_PARAMETER_TYPE + r")?=\s*"
)
CONSTRUCTOR_ARGUMENT = r"(?:" + IDENTIFIER.pattern + r"\s*=\s*)?" + CLOSED_LAMBDA_ATOM
CONSTRUCTOR_RECEIVER = re.compile(
    r"(?<![\w.])(?P<opening>(?:\(\s*){0,8})(?P<name>" + IDENTIFIER.pattern
    + r"(?:\s*\.\s*" + IDENTIFIER.pattern + r"){0,7})\s*\(\s*(?P<arguments>(?:"
    + CONSTRUCTOR_ARGUMENT + r"(?:\s*,\s*"
    + CONSTRUCTOR_ARGUMENT + r")*\s*,?)?)\s*\)(?P<closing>(?:\s*\)){0,8})\Z"
)


class ConstructedReceiver(NamedTuple):
    name: str
    package: str
    safe: bool
    grouped: bool
    arguments: set[str]
    start: int
    name_span: tuple[int, int]


def constructor_call_receiver(masked, original, offset):
    """Recognize one constructor-shaped receiver with explicit arguments."""
    end = len(masked[:offset].rstrip()) - 1
    if end < 0 or masked[end] != ".":
        return None
    safe = end > 0 and masked[end - 1] == "?"
    if safe:
        end -= 1
    end = len(masked[:end].rstrip())
    start = max(0, end - REFERENCE_INITIALIZER_LIMIT)
    match = CONSTRUCTOR_RECEIVER.search(original[start:end])
    if match is None or match["opening"].count("(") != match["closing"].count(")"):
        return None
    if start and match.start() == 0:
        # A truncated prefix could hide an extra group or a qualified receiver.
        return None
    before = masked[:start + match.start()].rstrip()
    if before and before[-1] not in "=([{,;" and not re.search(r"(?<![\w.])return\Z", before):
        return None
    parts = QUALIFIED_SEPARATOR.split(match["name"])
    if KOTLIN_HARD_KEYWORDS.intersection(parts):
        return None
    arguments = preserved_mask(match["arguments"])
    return ConstructedReceiver(parts[-1], ".".join(parts[:-1]), safe, bool(match["opening"]),
                               set(INDEX_IDENTIFIER.findall(arguments)), start + match.start(),
                               (start + match.start("name"), start + match.end("name")))


RECEIVER_SPINE = re.compile(
    r"(?<![\w.])(?P<root>" + IDENTIFIER.pattern + r")(?P<properties>(?:\s*(?:\?\.|\.)\s*"
    + IDENTIFIER.pattern + r"){1,4})\Z"
)


class TypedReceiverSpine(NamedTuple):
    root: str
    properties: tuple[str, ...]
    safe: bool
    start: int


def typed_receiver_spine(masked, offset):
    """Read a short property-only suffix rooted in a typed local or parameter."""
    end = len(masked[:offset].rstrip()) - 1
    if end < 0 or masked[end] != ".":
        return None
    safe = end > 0 and masked[end - 1] == "?"
    end = len(masked[:end - safe].rstrip())
    lower = max(0, end - REFERENCE_INITIALIZER_LIMIT)
    match = RECEIVER_SPINE.search(masked[lower:end])
    if match is None or (lower and match.start() == 0):
        return None
    start = lower + match.start()
    before = masked[:start].rstrip()
    if before and before[-1] not in "=([{,;" and not re.search(r"(?<![\w.])return\Z", before):
        return None
    properties = tuple(IDENTIFIER.findall(match["properties"]))
    if KOTLIN_HARD_KEYWORDS.intersection({match["root"], *properties}):
        return None
    return TypedReceiverSpine(match["root"], properties, safe, start)


def nested_name_shadow(masked, name):
    """An opaque local or nested declaration can hide an ordinary source spelling."""
    depth = 0
    for event in declaration_scan(masked):
        if event[0] == "{":
            depth += 1
        elif event[0] == "}":
            depth = max(0, depth - 1)
        elif depth and event[1] == name:
            return True
    return False


def own_typed_property(masked, owner, name):
    """Read exactly one explicit property type on the named ordinary source classifier."""
    declarations = [item for item in REFERENCE_CLASSIFIER.finditer(masked) if item[2] == owner]
    if len(declarations) != 1:
        return None
    classifier = declarations[0]
    primary = skip_whitespace(masked, classifier.end())
    if masked[primary:primary + 1] == "<":
        return None
    primary_end = parentheses_end(masked, primary) if masked[primary:primary + 1] == "(" else primary
    if primary_end is None:
        return None
    found = []
    for declaration in DECLARATION.finditer(masked, classifier.end()):
        if not declaration[2]:
            continue
        property_name, end = callable_declaration_name(masked, declaration.end())
        if property_name != name:
            continue
        if not (primary < declaration.start() < primary_end):
            scope = enclosing_scopes(masked, masked, declaration.start(), "")
            if scope is None or len(scope[0]) != 1 or scope[0][0][0] is None:
                continue
            class_header = REFERENCE_CLASSIFIER.match(scope[0][0][0])
            if class_header is None or class_header[2] != owner:
                continue
        if masked[end:end + 1] != ":":
            return None
        target = anchor_type(masked, skip_whitespace(masked, end + 1), apply_anchor_arguments)
        if target is None or target[0] is None or re.match(r"by\b", masked[target[1]:]):
            return None
        found.append(target[0])
    return found[0] if len(found) == 1 else None


def declaration_signature(masked, start):
    """One callable's parameter list and declared return type, or None when the shape is unreadable."""
    depth = 0
    for index in range(start, min(len(masked), start + SOURCE_HEADER_BYTES)):
        char = masked[index]
        if char in "([":
            depth += 1
        elif char in ")]":
            depth -= 1
            if depth < 0:
                return None
        elif depth == 0 and char in "={;":
            return masked[start:index]
    return None


def function_candidates(content, name, *, known_result=False, explicit_result=False):
    """Signatures of every top-level `fun name(...)`, or None when a declaration has another shape."""
    masked = preserved_mask(content.decode("utf-8", errors="replace"))
    depth = 0
    signatures = []
    for event in declaration_scan(masked):
        if event[0] == "{":
            depth += 1
        elif event[0] == "}":
            depth = max(0, depth - 1)
        elif depth == 0 and event[1] == name:
            if event[0] != "fun":
                return None
            signature = declaration_signature(masked, event[2])
            if signature is None:
                return None
            if known_result or explicit_result:
                parameters_end = parentheses_end(signature, 0)
                if parameters_end is None:
                    return None
                tail = signature[parameters_end:].strip()
                if tail.startswith(":"):
                    declared_result = anchor_type(tail, skip_whitespace(tail, 1), apply_anchor_arguments)
                    if declared_result is None or declared_result[0] is None or declared_result[1] != len(tail):
                        return None
                else:
                    if explicit_result:
                        return None
                    # A bare parameter result has exactly the authored type of that parameter.
                    body = event[2] + len(signature)
                    if tail or masked[body:body + 1] != "=":
                        return None
                    end = masked.find("\n", body + 1)
                    value = masked[body + 1:end if end >= 0 else len(masked)].strip()
                    parameters = plain_function_parameters("fun " + name + signature.rstrip())
                    if parameters is None or value not in parameters:
                        return None
                    following = skip_whitespace(masked, end + 1) if end >= 0 else len(masked)
                    if following < len(masked) and REFERENCE_FOLLOWING_DECLARATION.match(masked, following) is None:
                        return None
            signatures.append(signature)
    return signatures


def qualified_declarations(references):
    # A prefix may be a package or an expression. Check every prefix that can name a declaration.
    for package, *selectors in sorted(references):
        for selector in selectors[:16]:
            yield selector, package
            package += "." + selector


REFERENCE_VALUE = re.compile(r"(?m)^[ \t]*(?:(?:public|private|internal)[ \t]+)?val[ \t]+"
                             + IDENTIFIER.pattern + r"[ \t]*:[ \t]*")
REFERENCE_INITIALIZER = re.compile(r"=\s*(?:(" + IDENTIFIER.pattern + r")[ \t]*)?::[ \t]*")
REFERENCE_ALIAS_DECLARATION = re.compile(
    r"(?m)^[ \t]*(?:(?:public|private|internal)[ \t]+)?typealias[ \t]+("
    + IDENTIFIER.pattern + r")[ \t]*(?:<[ \t]*(" + IDENTIFIER.pattern
    + r"(?:[ \t]*,[ \t]*" + IDENTIFIER.pattern + r"){0,3})[ \t]*>[ \t]*)?=[ \t]*"
)
REFERENCE_ALIAS_ARGUMENT_TEXT = re.compile(r"[\w \t\r\n.,<>?]+")
REFERENCE_ALIAS_FIXED_TYPES = frozenset("kotlin." + name for name in BUILTIN_ANCHOR_TYPES)
REFERENCE_ALIAS_CONTAINER_ARITY = {
    DEFAULT_ANCHOR_TYPES[name]: count for name, count in (("List", 1), ("Set", 1), ("Map", 2))
}
REFERENCE_PACKAGE_HEAD = re.compile(r"(?m)^[\ufeff \t]*package\b")
REFERENCE_PACKAGE = re.compile(
    r"(?m)^[ \t]*package[ \t]+(" + IDENTIFIER.pattern + r"(?:\." + IDENTIFIER.pattern
    + r")*)[ \t]*;?[ \t]*(?=\r?$)"
)
REFERENCE_ALIAS_CHAIN_LIMIT = 8
REFERENCE_INITIALIZER_LIMIT = 4096
REFERENCE_FUNCTION_TYPE = re.compile(r"kotlin\.Function\d+<.+>")
REFERENCE_LOCAL_FUNCTION = re.compile(r"(?:(?:public|private|internal)\s+)?fun\s+")
REFERENCE_LOCAL_RECEIVER = re.compile(
    r"\s*val[ \t]+(" + IDENTIFIER.pattern + r")[ \t]*:[ \t]*(?P<type_name>"
    + IDENTIFIER.pattern + r")[ \t]*=[ \t]*(?P=type_name)[ \t]*\([ \t]*\)[ \t]*;?\s*"
)
REFERENCE_INFERRED_RECEIVER = re.compile(
    r"\s*val[ \t]+(" + IDENTIFIER.pattern + r")[ \t]*=[ \t]*("
    + IDENTIFIER.pattern + r")[ \t]*\([ \t]*\)[ \t]*;?\s*"
)
REFERENCE_CLASSIFIER = re.compile(
    r"(?m)^[ \t]*(?:(?:public|internal|open|abstract|final|sealed)[ \t]+)*(class|interface)[ \t]+("
    + IDENTIFIER.pattern + r")(?!\w)"
)
REFERENCE_COMPANION = re.compile(r"\bcompanion\s+object\b")
REFERENCE_LOCAL_NEXT = re.compile(r"(?:return|throw)\b|\}")
REFERENCE_END = re.compile(r"[ \t]*(?:(?:;[ \t]*)?(?:\r?\n|\Z)|;)")
REFERENCE_FOLLOWING_DECLARATION = re.compile(
    r"(?:(?:public|private|internal|protected|open|abstract|final|sealed|data|inline|suspend)\s+)*"
    r"(?:val|var|fun|class|interface|object|typealias)\b"
)


def readable_reference_imports(masked, *, renamed=()):
    """Read every import that can influence a typed callable reference."""
    imports = list(SIMPLE_SOURCE_IMPORT.finditer(masked))
    if (len(imports) + len(renamed) != len(IMPORT_KEYWORD.findall(masked))
            or any(IMPORT_CONTINUATION.match(masked, skip_whitespace(masked, item.end()))
                   for item in (*imports, *renamed))):
        return None
    return [IMPORT.match(item[0])[1] for item in imports]


def reference_collection_imports(masked):
    """Recognize renamed imports that the collection proof can bind by a simple name."""
    renamed = list(SIMPLE_ALIAS_IMPORT.finditer(masked))
    imports = readable_reference_imports(masked, renamed=renamed)
    if imports is None:
        return None
    bindings = {}
    for directive in renamed:
        target, alias = directive.groups()
        if not alias.isascii() or not alias[0].isupper() or alias in bindings:
            return None
        bindings[alias] = target
    if bindings and any(QUALIFIED_SEPARATOR.split(item, maxsplit=1)[0] in bindings
                        for item in INDEX_QUALIFIED_REFERENCE.findall(PACKAGE_OR_IMPORT.sub(" ", masked))):
        # A renamed classifier could qualify a nested type rather than name a package.
        return None
    return imports, bindings


def reference_package(masked):
    directive = REFERENCE_PACKAGE.search(masked)
    if directive is None:
        return None if REFERENCE_PACKAGE_HEAD.search(masked) else ""
    if masked.startswith(".", skip_whitespace(masked, directive.end())):
        return None
    return directive[1]


def reference_alias_head(spelling):
    """Read an alias name and up to four explicit, concrete type arguments."""
    name = re.match(ANCHOR_TYPE_NAME, spelling)
    if name is None:
        return None
    qualified = QUALIFIED_SEPARATOR.sub(".", name[0])
    if name.end() == len(spelling):
        return qualified, 0
    start = skip_whitespace(spelling, name.end())
    if spelling[start:start + 1] != "<":
        return None
    parsed = anchor_type_arguments(spelling, start, apply_anchor_arguments, 0)
    if parsed is None:
        return None
    arguments, stop = parsed
    if (stop != len(spelling) or len(arguments) > 4
            or any(argument is None or any(mark in argument for mark in "*+-") for argument in arguments)):
        return None
    return qualified, len(arguments)


def reference_alias_arguments(spelling, start, formals, prove_wrapper=None, *, resolve_collection=None):
    """Count arguments whose complete type dependencies are provable."""
    if spelling[start:start + 1] != "<" or REFERENCE_ALIAS_ARGUMENT_TEXT.fullmatch(spelling, start) is None:
        return None
    used = set()

    def supported_type(name, arguments):
        if not arguments:
            if name in formals:
                used.add(name)
                return name
            return name if name in REFERENCE_ALIAS_FIXED_TYPES else None
        if name in formals:
            return None
        collection = resolve_collection(name) if resolve_collection is not None and "." not in name else name
        if REFERENCE_ALIAS_CONTAINER_ARITY.get(collection) == len(arguments):
            return apply_anchor_arguments(collection, arguments)
        if (collection is not None and "." in collection and prove_wrapper is not None
                and all(argument is not None for argument in arguments)
                and prove_wrapper(collection, len(arguments))):
            return apply_anchor_arguments(collection, arguments)
        return None

    parsed = anchor_type_arguments(spelling, start, supported_type, 0)
    if parsed is None:
        return None
    arguments, stop = parsed
    if (stop != len(spelling) or len(arguments) > 4 or used != formals
            or any(argument is None or any(mark in argument for mark in "*+-") for argument in arguments)):
        return None
    return len(arguments)


def reference_alias_forward(spelling, formals, prove_wrapper=None, *, resolve_collection=None):
    """Read a fixed or parameter-dependent type argument without assuming a classifier binding."""
    target = re.match(ANCHOR_TYPE_NAME, spelling)
    if target is None:
        return None
    qualified = QUALIFIED_SEPARATOR.sub(".", target[0])
    if qualified.partition(".")[0] in formals:
        return None
    start = skip_whitespace(spelling, target.end())
    if start == len(spelling):
        return None if formals else (qualified, 0)
    arity = reference_alias_arguments(spelling, start, formals, prove_wrapper, resolve_collection=resolve_collection)
    return None if arity is None else (qualified, arity)


def reference_alias_rhs(masked, start, stop):
    """Find the end of a bounded type expression, keeping any same-line suffix for validation."""
    limit = min(stop, start + SOURCE_HEADER_BYTES)
    source = masked[start:limit]
    first = skip_whitespace(source, 0)
    parsed = anchor_type(source, first, apply_anchor_arguments)
    if parsed is None or parsed[0] is None:
        return None
    type_end = start + len(source[:parsed[1]].rstrip())
    line_end = masked.find("\n", type_end, limit)
    if line_end == -1 and limit != stop:
        return None
    spelling = masked[start:stop if line_end < 0 else line_end].strip()
    continued = "\n" in masked[start:type_end]
    return spelling, line_end, continued


def reference_container_alias(masked, name, arity, prove_wrapper=None, *, resolve_collection=None):
    """Read a collection hop with closed arguments and every formal accounted for."""
    matches = [alias for alias in REFERENCE_ALIAS_DECLARATION.finditer(masked) if alias[1] == name]
    if len(matches) != 1:
        return None
    alias = matches[0]
    if (alias[0].lstrip().split(maxsplit=1)[0] == "private"
            or enclosing_scopes(masked, masked, alias.start(), "") != ([], None)):
        return None
    parameters = IDENTIFIER.findall(alias[2] or "")
    if len(parameters) != arity or len(set(parameters)) != arity or KOTLIN_HARD_KEYWORDS.intersection(parameters):
        return None
    rhs = reference_alias_rhs(masked, alias.end(), len(masked))
    if rhs is None:
        return None
    spelling, end, _ = rhs
    if not spelling.endswith(";") and end >= 0:
        following = skip_whitespace(masked, end + 1)
        if following < len(masked) and REFERENCE_FOLLOWING_DECLARATION.match(masked, following) is None:
            return None
    spelling = spelling.removesuffix(";").rstrip()
    target = re.match(ANCHOR_TYPE_NAME, spelling)
    if target is None:
        return None
    qualified_target = QUALIFIED_SEPARATOR.sub(".", target[0])
    if "." not in qualified_target:
        if resolve_collection is None or qualified_target in parameters:
            return None
        qualified_target = resolve_collection(qualified_target)
        if qualified_target is None:
            return None
    start = skip_whitespace(spelling, target.end())
    target_arity = reference_alias_arguments(
        spelling, start, set(parameters), prove_wrapper, resolve_collection=resolve_collection)
    return None if target_arity is None else (qualified_target, target_arity)


def reference_alias_dependencies(masked, offset, name, imports, arity=0, *, follow_link=None, external_package=None,
                                 renamed=None, prove_wrapper=None, remaining=REFERENCE_ALIAS_CHAIN_LIMIT):
    """Prove a bounded chain ending in an ordinary function type."""
    declarations = defaultdict(list)
    for declaration in REFERENCE_ALIAS_DECLARATION.finditer(masked, 0, offset):
        declarations[declaration[1]].append(declaration)
    explicit_imports = defaultdict(list)
    for imported in imports:
        package, _, leaf = imported.rpartition(".")
        explicit_imports[leaf].append(package)
    used_renames = set()

    def resolve_renamed_wrapper(name):
        if name not in renamed or name in explicit_imports or name in declarations:
            return None
        target = ".".join(renamed[name])
        # Only source wrappers are proved here. The collection resolver owns pinned Kotlin defaults.
        if target in REFERENCE_ALIAS_CONTAINER_ARITY:
            return None
        used_renames.add(name)
        return target

    visited = set()
    for _ in range(remaining):
        aliases = declarations.get(name, ())
        if name in visited or name in explicit_imports or len(aliases) != 1:
            return None
        alias = aliases[0]
        # A file-private alias cannot witness a declaration used by another file.
        if external_package is not None and not visited and alias[0].lstrip().split(maxsplit=1)[0] == "private":
            return None
        visited.add(name)
        parameters = IDENTIFIER.findall(alias[2] or "")
        formals = set(parameters)
        if len(parameters) != arity or len(formals) != arity or KOTLIN_HARD_KEYWORDS.intersection(formals):
            return None
        if enclosing_scopes(masked, masked, alias.start(), "") != ([], None):
            return None
        rhs = reference_alias_rhs(masked, alias.end(), offset)
        if rhs is None:
            return None
        spelling, line_end, continued = rhs
        semicolon = spelling.endswith(";")
        spelling = spelling.removesuffix(";").rstrip()
        forward = reference_alias_forward(spelling, formals, prove_wrapper,
                                          resolve_collection=resolve_renamed_wrapper if renamed else None)
        hop, hop_arity = forward if forward is not None else (None, 0)
        needs_boundary = continued or arity or hop is not None or len(visited) > 1 or remaining < REFERENCE_ALIAS_CHAIN_LIMIT
        if needs_boundary and not semicolon and line_end >= 0:
            following = skip_whitespace(masked, line_end + 1)
            if following < offset and REFERENCE_FOLLOWING_DECLARATION.match(masked, following) is None:
                return None
        if hop is not None:
            package, _, declared = hop.rpartition(".")
            if package:
                if follow_link is None or (renamed and used_renames != renamed.keys()):
                    return None
                linked = follow_link((package, declared), remaining - len(visited), hop_arity, qualified=True)
                return None if linked is None else visited | linked
            if renamed and hop in renamed:
                used_renames.add(hop)
                if (follow_link is None or hop in declarations or hop in explicit_imports
                        or used_renames != renamed.keys()):
                    return None
                linked = follow_link(renamed[hop], remaining - len(visited), hop_arity)
                return None if linked is None else visited | linked
            packages = explicit_imports.get(hop)
            if packages is None and external_package is not None and hop not in declarations:
                packages = [external_package]
            if packages is not None:
                if (follow_link is None or len(packages) != 1 or hop in declarations
                        or (renamed and used_renames != renamed.keys())
                        or (hop in explicit_imports and not packages[0])):
                    return None
                linked = follow_link((packages[0], hop), remaining - len(visited), hop_arity)
                return None if linked is None else visited | linked
            name = hop
            arity = hop_arity
            continue
        if renamed or not spelling.startswith("("):
            return None
        target = anchor_type(spelling, 0, apply_anchor_arguments)
        if (target is None or target[0] is None or not REFERENCE_FUNCTION_TYPE.fullmatch(target[0])
                or target[1] != len(spelling)):
            return None
        return visited | set(INDEX_IDENTIFIER.findall(spelling))
    return None


def reference_classifier_target(masked, receiver, spelling, renamed=None):
    """Read the explicit receiver type of an ordinary unbound function reference."""
    if not spelling.startswith("("):
        return None
    parameters = anchor_parameter_types(spelling, 0, apply_anchor_arguments, 0)
    if parameters is None or not parameters[0]:
        return None
    imports = readable_reference_imports(masked)
    renamed_receiver = renamed and receiver in renamed
    if renamed_receiver:
        if imports is None or any(item.rpartition(".")[2] == receiver for item in imports):
            return None
        classifier = renamed[receiver]
    else:
        classifier = reference_import_target(imports, receiver)
    if classifier is None:
        return None
    parameter = parameters[0][0]
    package, declared = classifier
    if parameter == receiver and not renamed_receiver:
        return classifier, None
    root = package.partition(".")[0]
    if parameter == receiver and renamed_receiver:
        if not any(item.endswith(".*") for item in imports):
            return classifier, None
    elif parameter == f"{package}.{declared}" and not any(
            item.rpartition(".")[2] in (root, "*") for item in imports):
        return classifier, root
    return None


def reference_import_target(imports, name):
    if imports is None:
        return None
    packages = [item.rpartition(".")[0] for item in imports if item.rpartition(".")[2] == name]
    return (packages[0], name) if len(packages) == 1 and packages[0] else None


def proven_reference_classifier(masked, name, *, constructor=False):
    declarations = [item for item in REFERENCE_CLASSIFIER.finditer(masked) if item[2] == name]
    return (len(declarations) == 1 and (not constructor or declarations[0][1] == "class")
            and enclosing_scopes(masked, masked, declarations[0].start(), "") == ([], None)
            and not REFERENCE_COMPANION.search(masked)
            and not any(item[1] == name for item in LOCAL_BINDING.finditer(masked)))


def typed_reference_initializer(masked, offset):
    """Read one complete val header and its terminal callable reference prefix."""
    line_start = masked.rfind("\n", 0, offset) + 1
    # Retain a complete same-line header even when its indentation is unusually long.
    lower_bound = min(line_start, max(0, offset - REFERENCE_INITIALIZER_LIMIT))
    if lower_bound and masked[lower_bound - 1] != "\n":
        next_line = masked.find("\n", lower_bound, offset)
        if next_line < 0:
            return None
        lower_bound = next_line + 1
    head = masked[lower_bound:offset]
    declaration = None
    for candidate in REFERENCE_VALUE.finditer(head):
        declaration = candidate
    if declaration is None:
        return None
    type_start = skip_whitespace(head, declaration.end())
    expected = anchor_type(head, type_start, apply_anchor_arguments)
    if expected is None or expected[0] is None:
        return None
    initializer = REFERENCE_INITIALIZER.fullmatch(head, expected[1])
    if initializer is None:
        return None
    receiver = initializer[1] or ""
    receiver_span = ((lower_bound + initializer.start(1), lower_bound + initializer.end(1))
                     if receiver else None)
    return (lower_bound + declaration.start(), lower_bound + type_start,
            lower_bound + expected[1], expected[0], receiver, receiver_span)


def reference_alias_use(masked, type_start, type_end):
    """Find the one leading annotation identifier an explicit callable proof may bind."""
    token = IDENTIFIER.match(masked, type_start, type_end)
    if token is None:
        return None
    following = skip_whitespace(masked, token.end())
    return token.span() if masked[following:following + 1] in ("<", "=") else None


def reference_receiver_uses(masked, type_start, expected, receiver, receiver_span):
    """Find the receiver and matching first parameter tokens of a typed reference."""
    if not receiver or not REFERENCE_FUNCTION_TYPE.fullmatch(expected):
        return ()
    if masked[type_start] == "(":
        parameter = IDENTIFIER.match(masked, skip_whitespace(masked, type_start + 1))
        if (parameter is not None and parameter[0] == receiver
                and masked.startswith((",", ")"), skip_whitespace(masked, parameter.end()))):
            return receiver_span, parameter.span()
    return (receiver_span,)


def explicit_reference_types(masked, reference_header, stop, *, local=False, renamed=None):
    """Dependencies and receiver of a reference that is the full initializer of a typed val."""
    declaration_start, type_start, type_end, expected, receiver, _ = reference_header
    spelling = masked[type_start:type_end].strip()
    dependencies = set(INDEX_IDENTIFIER.findall(spelling))
    external_alias = None
    if not (spelling.startswith("(") and REFERENCE_FUNCTION_TYPE.fullmatch(expected)):
        alias_head = reference_alias_head(spelling)
        imports = readable_reference_imports(masked)
        if alias_head is None or imports is None:
            return None
        alias_type, arity = alias_head
        alias_package, _, alias_name = alias_type.rpartition(".")
        targets = [imported.rpartition(".")[0] for imported in imports if imported.rpartition(".")[2] == alias_name]
        if renamed and alias_name in renamed:
            if alias_package or targets:
                return None
            package, name = renamed[alias_name]
            external_alias = (package, name, arity)
        elif alias_package:
            external_alias = (alias_package, alias_name, arity)
        elif targets:
            if len(targets) != 1 or not targets[0]:
                return None
            external_alias = (targets[0], alias_name, arity)
        else:
            alias_dependencies = reference_alias_dependencies(masked, declaration_start, alias_name, imports, arity)
            if alias_dependencies is not None:
                dependencies.update(alias_dependencies)
            else:
                # A same-package alias in another file is usable without an import.
                # The inventory must still prove one visible, selected declaration.
                package = reference_package(masked)
                if package is None:
                    return None
                external_alias = (package, alias_name, arity)
    end = REFERENCE_END.match(masked, stop)
    if end is None:
        return None
    following = skip_whitespace(masked, end.end())
    if (following < len(masked) and REFERENCE_FOLLOWING_DECLARATION.match(masked, following) is None
            and not (local and REFERENCE_LOCAL_NEXT.match(masked, following))):
        return None
    classifier = None
    qualifier_root = None
    if receiver and not local:
        classified = reference_classifier_target(masked, receiver, spelling, renamed)
        if classified is None:
            return None
        classifier, qualifier_root = classified
    return dependencies, external_alias, receiver, classifier, qualifier_root


def jump_scope_inventory(indexed, overlays, overlay_bytes, chosen):
    """Read all declarations with the existing bounded and identity-checked snapshot census."""
    views = {}
    proof_bytes = JUMP_PROOF_READ_BYTES

    def disk_view(index):
        nonlocal proof_bytes
        if index in views:
            return views[index]
        source = indexed[index]
        try:
            current = source.path.stat(follow_symlinks=False)
        except OSError:
            views[index] = None
            return None
        if not mirror_snapshot_matches(source.metadata, current):
            views[index] = None
            return None
        if source.metadata.st_size <= SOURCE_HEADER_BYTES:
            views[index] = source.header
            return views[index]
        # A header is not the whole file. A declaration past it still decides the call, so an excluded
        # file is read within the proof's own allowance, and an allowance that runs out refuses.
        snapshot = chosen.get(index)
        try:
            if snapshot is not None:
                content = snapshot.read_bytes()
            else:
                if source.metadata.st_size > proof_bytes:
                    views[index] = None
                    return None
                fd = os.open(source.path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
                with os.fdopen(fd, "rb") as stream:
                    if not mirror_snapshot_matches(source.metadata, os.fstat(stream.fileno())):
                        views[index] = None
                        return None
                    content = stream.read(source.metadata.st_size + 1)
                    if not mirror_snapshot_matches(source.metadata, os.fstat(stream.fileno())):
                        views[index] = None
                        return None
                if len(content) != source.metadata.st_size:
                    views[index] = None
                    return None
                proof_bytes -= len(content)
        except OSError:
            views[index] = None
            return None
        views[index] = source_header(content, complete_references=True, complete_names=True)
        return views[index]

    entries = []
    declarations = defaultdict(list)
    for index, source in enumerate(indexed):
        view = disk_view(index)
        if view is None or view.escaped or view.unparsed_fun or view.incomplete_literal:
            return None
        entries.append((view, index in chosen, True))
        for declared in view.names:
            declarations[view.package, declared].append(len(entries) - 1)
    for path, content in zip(overlays, overlay_bytes):
        view = source_header(content, complete_references=True, complete_names=True)
        if view.escaped or view.unparsed_fun or view.incomplete_literal:
            return None
        # The active buffer is traced from its call site. A declaration reached in another
        # unsaved tab can still depend on disk files that did not fit the corpus.
        entries.append((view, True, path != overlays[0]))
        for declared in view.names:
            declarations[view.package, declared].append(len(entries) - 1)
    return entries, declarations


def jump_scope_proven(indexed, overlays, chosen, caret, lookup, depth_limit, *, default_collection_scope=None):
    """Whether the corpus alone decides the caret's call, so a unique FIR answer is a real coordinate.

    Only consulted after the scan or a budget dropped something. Every declaration that could win the
    call must be provably present, together with the types it needs; a shape this reader cannot model
    refuses the jump rather than trusting a partial answer.
    """
    if len(caret) != 1 or not LOOKUP.fullmatch(lookup or ""):
        return False
    name = caret[0]
    try:
        overlay_bytes = [path.read_bytes() for path in overlays]
    except OSError:
        return False
    active_text = overlay_bytes[0].decode("utf-8", errors="replace")
    units = active_text.encode("utf-16-le", errors="surrogatepass")
    start, end = map(int, lookup.split(":"))
    if end * 2 > len(units):
        return False
    offset = len(units[:start * 2].decode("utf-16-le", errors="replace"))
    stop = len(units[:end * 2].decode("utf-16-le", errors="replace"))
    masked = preserved_mask(active_text)
    reference = masked[:offset].rstrip().endswith("::")
    reference_header = typed_reference_initializer(masked, offset) if reference else None
    if reference and reference_header is None:
        return False
    alias_use = None
    receiver_uses = ()
    qualifier = call_receiver(masked, offset)
    construction = None
    spine = None
    if qualifier is None:
        construction = constructor_call_receiver(masked, active_text, offset)
        if construction is not None:
            qualifier = construction.name, construction.safe, construction.grouped
            if not construction.package:
                receiver_uses = (construction.name_span,)
        else:
            spine = typed_receiver_spine(masked, offset)
            if spine is None:
                return False
            qualifier = spine.root, spine.safe, False
    if reference_header is not None:
        _, type_start, type_end, expected, receiver, receiver_span = reference_header
        alias_use = reference_alias_use(masked, type_start, type_end)
        receiver_uses = reference_receiver_uses(masked, type_start, expected, receiver, receiver_span)
    # A member call is provable only through a receiver whose own declaration the buffer spells out.
    alias_scope = import_alias_scope(masked, active_text, alias_use, receiver_uses)
    if alias_scope is None:
        return False
    aliases, masked, scope_text, renamed = alias_scope
    if DESTRUCTURED.search(masked):
        return False
    receiver, safe_call, grouped_receiver = qualifier
    scope = enclosing_scopes(masked, scope_text, offset, receiver)
    if scope is None:
        return False
    scopes, terminal_guard = scope
    inline_header = None
    if spine is not None or construction is not None:
        if scopes and (len(scopes) != 1 or scopes[0][0] is None or plain_function_parameters(scopes[0][0]) is None):
            return False
        if not scopes:
            expression_start = spine.start if spine is not None else construction.start
            line_start = masked.rfind("\n", 0, expression_start) + 1
            prior = masked[:line_start]
            prefix = masked[line_start:expression_start].strip()
            if prior.count("(") != prior.count(")") or prior.count("[") != prior.count("]"):
                return False
            if prefix.endswith("=") and plain_function_parameters(prefix[:-1].rstrip()) is not None:
                inline_header = prefix[:-1].rstrip()
            elif spine is not None or CONSTRUCTOR_PROPERTY.fullmatch(masked, line_start, expression_start) is None:
                return False
    external_alias = None
    classifier = None
    qualifier_root = None
    local_reference_receiver = False
    lambda_scope = False
    lambda_captures = None
    lambda_parameter_types = None
    lambda_qualifiers = ()
    if reference:
        if scopes:
            # Only the direct body of one ordinary top-level function can add a local initializer.
            # A class, extension function, context receiver, or nested block can change the receiver stack.
            header = scopes[0][0]
            if (len(scopes) != 1 or header is None or REFERENCE_LOCAL_FUNCTION.match(header) is None
                    or plain_function_parameters(header) is None):
                return False
        expected = explicit_reference_types(masked, reference_header, stop, local=bool(scopes), renamed=renamed)
        if expected is None:
            return False
        arguments, external_alias, receiver, classifier, qualifier_root = expected
        if receiver and classifier is None:
            imports = readable_reference_imports(masked)
            if not scopes or imports is None:
                return False
            # Account for the whole prefix so no other statement can narrow or shadow the receiver.
            declaration_start = reference_header[0]
            prior = masked[scopes[0][1] + 1:declaration_start]
            if prior.strip():
                declaration = REFERENCE_LOCAL_RECEIVER.fullmatch(prior)
                if declaration is None:
                    declaration = REFERENCE_INFERRED_RECEIVER.fullmatch(prior)
                    if declaration is None:
                        return False
                    classifier = reference_import_target(imports, declaration[2])
                    if classifier is None:
                        return False
                if (declaration[1] != receiver
                        or sum(binding[1] == receiver for binding in LOCAL_BINDING.finditer(masked)) != 1):
                    return False
                local_reference_receiver = True
    else:
        call = call_arguments(masked, scope_text, stop)
        if call is None:
            return False
        arguments, lambda_scope, lambda_captures, lambda_parameter_types, lambda_qualifiers = call
        if spine is not None:
            arguments.update(spine.properties)
        if construction is not None:
            imports = readable_reference_imports(masked)
            if construction.package:
                qualifier_root = construction.package.partition(".")[0]
                if (not qualifier_root[0].isascii() or not qualifier_root[0].islower() or imports is None
                        or any(item.rpartition(".")[2] in (qualifier_root, "*") for item in imports)):
                    return False
                classifier = construction.package, receiver
            elif receiver in renamed:
                if imports is None or any(item.rpartition(".")[2] in (receiver, "*") for item in imports):
                    return False
                classifier = renamed[receiver]
            else:
                classifier = reference_import_target(imports, receiver)
                if classifier is None:
                    return False
            arguments.update(construction.arguments)
    declaration_headers = [header for header, _ in scopes if header is not None]
    if inline_header is not None:
        declaration_headers.append(inline_header)
    guard_openings = [opening for header, opening in scopes if header is None]
    if terminal_guard is not None:
        guard_openings.append(terminal_guard)
    guarded_receiver = bool(guard_openings)
    bindings = local_bindings(masked)
    parameter_receiver = (bool(receiver and declaration_headers) and receiver not in bindings and
                          has_plain_function_parameter(declaration_headers[-1], receiver))
    if reference and receiver and not (parameter_receiver or local_reference_receiver or classifier):
        return False
    if classifier is not None and not local_reference_receiver and receiver in bindings:
        return False
    if construction is not None and (parameter_receiver or guarded_receiver):
        return False
    spine_root_type = None
    if spine is not None:
        header = declaration_headers[-1]
        function = FUNCTION_SCOPE.match(header)
        if header[skip_whitespace(header, function.end()):].startswith("<"):
            return False
    if spine is not None and parameter_receiver:
        spine_root_type = plain_function_parameter_types(declaration_headers[-1])[receiver]
    elif spine is not None:
        if len(scopes) != 1 or guarded_receiver:
            return False
        roots = [item for item in LOCAL_BINDING.finditer(masked) if item[1] == receiver]
        if len(roots) != 1:
            return False
        binding = roots[0]
        spelling = binding[2]
        if (not masked.startswith("val", binding.start()) or spelling is None or not binding[3]
                or binding.end() > spine.start or enclosing_scopes(masked, scope_text, binding.start(), receiver) != scope):
            return False
        declared = anchor_type(spelling, skip_whitespace(spelling, 1), apply_anchor_arguments)
        if declared is None or declared[0] is None or declared[1] != len(spelling):
            return False
        spine_root_type = declared[0]
    if (safe_call or guarded_receiver or grouped_receiver) and not (parameter_receiver or construction or spine):
        # The receiver must keep its binding through the type test. Entering a confirmed branch
        # does not introduce a binding, unlike entering another enclosing declaration.
        declarations_of_receiver = [match for match in LOCAL_BINDING.finditer(masked)
                                    if match.group(1) == receiver]
        if len(declarations_of_receiver) != 1:
            return False
        binding = declarations_of_receiver[0]
        binding_scope = enclosing_scopes(masked, scope_text, binding.start(), receiver)
        binding_scopes = binding_scope[0] if binding_scope is not None else None
        if (not declaration_headers or not masked.startswith("val", binding.start())
                or not (binding.group(3) or "")[1:].strip() or binding.end() > offset
                or (guarded_receiver and binding.end() > min(guard_openings))
                or binding_scopes is None or scopes[:len(binding_scopes)] != binding_scopes
                or any(header is not None for header, _ in scopes[len(binding_scopes):])):
            return False
    active = source_header(overlay_bytes[0], complete_references=True, complete_names=True)
    if active.escaped or active.unparsed_fun or active.incomplete_literal:
        return False
    call_scope = visible_packages(active)

    inventory = jump_scope_inventory(indexed, overlays, overlay_bytes, chosen)
    if inventory is None:
        return False
    entries, declarations = inventory
    candidate_paths = [*zip(overlays, range(len(indexed), len(entries))), *((path, index) for index, path in chosen.items())]
    candidates = [(path, entries[index][0]) for path, index in candidate_paths
                  if entries[index][0].package in call_scope and name in entries[index][0].names]

    if lambda_scope and any(view.unparsed_package or view.nested_comment for view, _, _ in entries):
        return False

    parameter_type_dependencies = set()
    if lambda_parameter_types:
        imports = readable_reference_imports(masked)
        if imports is None:
            return False
        for parameter_type in lambda_parameter_types:
            package, _, declared = parameter_type.rpartition(".")
            if not package:
                imported = [item for item in imports if item.rpartition(".")[2] == declared]
                type_keys = [(scope_package, declared) for scope_package in call_scope
                             if (scope_package, declared) in declarations]
                if (len(imported) > 1 or sum(len(declarations[key]) for key in type_keys) > 1
                        or nested_name_shadow(masked, declared)):
                    return False
                parameter_type_dependencies.update(type_keys)
                continue
            root = package.partition(".")[0]
            if (not root[0].isascii() or not root[0].islower() or root in bindings
                    or nested_name_shadow(masked, root)
                    or any(item.rpartition(".")[2] in (root, "*") for item in imports)
                    or any((scope_package, root) in declarations for scope_package in call_scope)
                    or any(has_plain_function_parameter(header, root) for header in declaration_headers)):
                return False
            parent = ""
            for part in package.split("."):
                if (parent, part) in declarations:
                    return False
                parent = f"{parent}.{part}" if parent else part
            key = (package, declared)
            if len(declarations.get(key, ())) > 1:
                return False
            if key in declarations:
                parameter_type_dependencies.add(key)

    def snapshot_source(index):
        return chosen.get(index) if index < len(indexed) else overlays[index - len(indexed)]

    def visible_snapshot(key, scope):
        package, declared = key
        matches = declarations.get(key, ())
        if len(matches) != 1 or any((other, declared) in declarations for other in scope - {package}):
            return None
        index = matches[0]
        path = snapshot_source(index)
        if path is None or path == overlays[0]:
            return None
        try:
            return index, preserved_mask(path.read_bytes().decode("utf-8", errors="replace"))
        except OSError:
            return None

    additional_imports = [f"{package}.{name}" for package, name in renamed.values()]
    classifier_names = {name for name in (qualifier_root, receiver if receiver in renamed else None) if name}
    if classifier_names and (classifier_names.intersection(bindings)
            or any((package, name) in declarations for package in call_scope for name in classifier_names)
            or any(view.unparsed_package or view.nested_comment for view, _, _ in entries)):
        return False
    spine_dependencies = []
    if spine is not None:
        if any(view.unparsed_package or view.nested_comment for view, _, _ in entries):
            return False
        owner_type, owner_source, owner_header = spine_root_type, masked, active
        for selector in (*spine.properties, None):
            owner_name = owner_type.removesuffix("?")
            imports = readable_reference_imports(owner_source)
            if (not IDENTIFIER.fullmatch(owner_name) or imports is None or
                    nested_name_shadow(owner_source, owner_name)):
                return False
            matching = [item for item in imports if item.rpartition(".")[2] == owner_name]
            if len(matching) > 1 or any(item.endswith(".*") for item in imports):
                return False
            package = matching[0].rpartition(".")[0] if matching else owner_header.package
            owner = (package, owner_name)
            witness = visible_snapshot(owner, visible_packages(owner_header))
            if witness is None or not proven_reference_classifier(witness[1], owner_name):
                return False
            spine_dependencies.append(owner)
            if selector is not None:
                owner_type = own_typed_property(witness[1], owner_name, selector)
                if owner_type is None:
                    return False
                owner_source, owner_header = witness[1], entries[witness[0]][0]
    if classifier is not None:
        classifier_package, classifier_name = classifier
        qualified_construction = construction is not None and bool(construction.package)
        if qualified_construction:
            if declaration_headers and has_plain_function_parameter(declaration_headers[-1], qualifier_root):
                return False
            parent = ""
            for part in classifier_package.split("."):
                # A package prefix must not be a value or a nested classifier's owner.
                if (parent, part) in declarations:
                    return False
                parent = f"{parent}.{part}" if parent else part
            additional_imports.append(f"{classifier_package}.{classifier_name}")
        witness = visible_snapshot(classifier, {classifier_package} if qualified_construction else call_scope)
        constructor = local_reference_receiver or construction is not None
        if (construction is not None or spine is not None) and any(
                view.unparsed_package or view.nested_comment for view, _, _ in entries):
            return False
        if witness is not None and proven_reference_classifier(witness[1], classifier_name, constructor=constructor):
            if constructor and (classifier_name in bindings
                    or (declaration_headers and has_plain_function_parameter(declaration_headers[-1], classifier_name))
                    or any(event[0] == "fun" and event[1] == classifier_name
                           for text in (masked, witness[1]) for event in declaration_scan(text))):
                # A same-name factory or callable value can change the inferred receiver type.
                return False
            imports = readable_reference_imports(witness[1])
            if imports is None:
                return False
            additional_imports.extend(imports)
        else:
            if (construction is None or qualified_construction or receiver in renamed
                    or not declarations.get(classifier) or nested_name_shadow(masked, receiver)):
                return False
            # An explicitly imported producer can be overloaded. Select no winner here:
            # every visible declaration must be in the snapshot and have an authored result.
            for package in sorted(call_scope):
                for index in declarations.get((package, receiver), ()):
                    path = snapshot_source(index)
                    if path is None or path == overlays[0]:
                        return False
                    try:
                        if not function_candidates(path.read_bytes(), receiver, known_result=True):
                            return False
                    except OSError:
                        return False

    followed_aliases = set()
    wrapper_dependencies = set()
    # Nested block comments can hide declarations from the ordinary header reader.
    has_nested_comments = any(view.nested_comment for view, _, _ in entries)
    if has_nested_comments:
        default_collection_scope = None
    kotlin_declarations = ({declared for package, declared in declarations
                            if package == "kotlin" or package.startswith("kotlin.")}
                           if default_collection_scope is not None else set())

    def prove_wrapper(qualified_name, arity):
        checked = {}
        chain_imports = []

        def visit(name, count):
            package, _, declared = name.rpartition(".")
            key = (package, declared)
            if key in checked:
                # A declaration still being examined cannot complete its own proof.
                return checked[key] == count
            if len(checked) >= REFERENCE_ALIAS_CHAIN_LIMIT:
                return False
            witness = visible_snapshot(key, {package})
            if witness is None:
                return False
            _, alias_text = witness
            bindings = (reference_collection_imports(alias_text) if default_collection_scope is not None
                        else (readable_reference_imports(alias_text), {}))
            if bindings is None or bindings[0] is None or reference_package(alias_text) != package:
                return False
            imports, renamed = bindings
            used_renames = set()

            def resolve_collection(name):
                # A bare name can only bind a single readable import, a single top-level
                # declaration in this package, or a pinned default with no shadow.
                explicit = [item for item in imports if item.rpartition(".")[2] == name]
                if name in renamed:
                    explicit.append(renamed[name])
                    used_renames.add(name)
                local = declarations.get((package, name), ())
                if (any(item.endswith(".*") for item in imports) or len(explicit) > 1
                        or len(local) > 1 or explicit and local):
                    return None
                if explicit:
                    target = explicit[0]
                    owner, _, leaf = target.rpartition(".")
                    if target in REFERENCE_ALIAS_CONTAINER_ARITY:
                        if (owner, leaf) in declarations:
                            return None
                    elif not owner or (owner, leaf) not in declarations:
                        return None
                elif local:
                    target = f"{package}.{name}"
                else:
                    target = DEFAULT_ANCHOR_TYPES.get(name)
                    if target not in REFERENCE_ALIAS_CONTAINER_ARITY or name in kotlin_declarations:
                        return None
                return target if default_collection_scope() else None

            checked[key] = None
            hop = reference_container_alias(
                alias_text, declared, count, visit,
                resolve_collection=resolve_collection if default_collection_scope is not None else None)
            if hop is None or used_renames != renamed.keys():
                return False
            target, target_arity = hop
            if target in REFERENCE_ALIAS_CONTAINER_ARITY:
                complete = REFERENCE_ALIAS_CONTAINER_ARITY[target] == target_arity
            else:
                complete = visit(target, target_arity)
            if not complete:
                return False
            checked[key] = count
            chain_imports.extend([*imports, *renamed.values()])
            return True

        if not visit(qualified_name, arity):
            return False
        additional_imports.extend(chain_imports)
        wrapper_dependencies.update(checked)
        return True

    def follow_alias(key, scope, remaining, arity=0, *, qualified=False):
        if remaining <= 0 or key in followed_aliases or (not key[0] and has_nested_comments):
            return None
        if qualified:
            # A visible declaration at the first segment can make the RHS a nested type.
            root = key[0].partition(".")[0]
            if any((package, root) in declarations for package in scope):
                return None
            scope = {key[0]}
        witness = visible_snapshot(key, scope)
        if witness is None:
            return None
        followed_aliases.add(key)
        index, alias_text = witness
        alias_package, alias_name = key
        bindings = reference_collection_imports(alias_text)
        if bindings is None or reference_package(alias_text) != alias_package:
            return None
        imports, renamed_links = bindings
        if len(renamed_links) > 4 or any((alias_package, name) in declarations for name in renamed_links):
            return None
        links = {name: tuple(target.rsplit(".", 1)) for name, target in renamed_links.items()}
        alias_scope = visible_packages(entries[index][0])
        additional_imports.extend([*imports, *renamed_links.values()])
        return reference_alias_dependencies(
            alias_text, len(alias_text), alias_name, imports, arity,
            follow_link=lambda next_key, budget, next_arity, qualified=False: follow_alias(
                next_key, alias_scope, budget, next_arity, qualified=qualified),
            external_package=alias_package, renamed=links, prove_wrapper=prove_wrapper, remaining=remaining)

    if external_alias is not None:
        # An unparsed package can hide another declaration from the same-package census.
        if any(view.unparsed_package for view, _, _ in entries):
            return False
        alias_package, alias_name, arity = external_alias
        if follow_alias((alias_package, alias_name), call_scope, REFERENCE_ALIAS_CHAIN_LIMIT, arity) is None:
            return False

    # The call's own name belongs to the closure: an excluded top-level declaration of it, including an
    # extension on the receiver, could win the call instead.
    required = set(arguments) | {name}
    for header in declaration_headers:
        required.update(scope_types(header))
    # An argument's or a receiver's type decides which overload wins, so a local's own declaration has to
    # be in the corpus too. Names this reader cannot finish refuse rather than assume a built-in type.
    if receiver and not parameter_receiver and classifier is None and bindings.get(receiver) is None:
        return False
    captures = defaultdict(list)
    if lambda_scope:
        for declaration in LOCAL_BINDING.finditer(masked):
            if declaration[1] is not None:
                captures[declaration[1]].append(declaration)
    binding_names = lambda_captures if lambda_captures is not None else arguments
    pending = deque(sorted(set(binding_names) | ({receiver} if receiver else set())))
    expanded = set()
    while pending:
        item = pending.popleft()
        if item in expanded or item not in bindings:
            continue
        if len(expanded) >= 4096 or bindings[item] is None:
            return False
        if lambda_scope and (len(captures[item]) != 1
                                or not readable_lambda_capture(masked, scope_text, captures[item][0])):
            return False
        expanded.add(item)
        required.update(bindings[item])
        pending.extend(sorted(bindings[item]))
    dependency_views = [active]
    for path, view in candidates:
        try:
            content = path.read_bytes()
        except OSError:
            return False
        # A property, typealias or classifier of the same name is not a callable this reader can compare.
        if not function_candidates(content, name):
            return False
        dependency_views.append(view)

    # Every declaration has now been enumerated, including those excluded from the snapshot.
    # An identifier/package pair with no declaration in that census cannot spend a proof slot.
    queue = deque((item, package, 0) for item in sorted(required) for package in sorted(call_scope)
                  if (package, item) in declarations)
    queue.extend((name, package, 0) for package, name in sorted(wrapper_dependencies))
    queue.extend((name, package, 0) for package, name in spine_dependencies)
    queue.extend((declared, package, 0) for package, declared in sorted(parameter_type_dependencies))
    queue.extend((item, package, 0) for item, package in qualified_declarations(lambda_qualifiers or ())
                 if (package, item) in declarations)
    def require_imported_owners(imports, distance):
        # A nested type's containing classifier can be outside the import's immediate package.
        for imported in sorted(imports):
            package = ""
            for part in imported.split("."):
                if (package, part) in declarations:
                    queue.append((part, package, distance))
                package = f"{package}.{part}" if package else part

    if external_alias is not None or (reference and receiver) or construction is not None or lambda_scope:
        require_imported_owners([*additional_imports, *IMPORT.findall(masked)], 0)
    for package, name in aliases:
        # Without an enumerated source target the partial scope cannot prove this import.
        if (package, name) not in declarations:
            return False
        queue.append((name, package, 0))

    def require_dependencies(view, distance, *, unqualified):
        if any(len(reference) > 17 for reference in view.qualified):
            return False
        queue.extend((item, package, distance) for item, package in qualified_declarations(view.qualified)
                     if (package, item) in declarations)
        if unqualified:
            if construction is not None or spine is not None or lambda_scope:
                require_imported_owners(view.imports, distance)
            queue.extend((reference, package, distance)
                         for reference in sorted(view.references) for package in sorted(visible_packages(view))
                         if (package, reference) in declarations)
        return True

    for view in dependency_views:
        if not require_dependencies(view, 0, unqualified=view is not active):
            return False
    if (reference or safe_call or guarded_receiver or parameter_receiver or grouped_receiver
            or construction is not None or spine is not None or lambda_scope):
        # Expected types and smart casts can come from other declarations in the active scope.
        queue.extend((item, package, 0) for package, item in declarations
                     if package in call_scope and item in active.references)
    return walk_lookup_closure(queue, entries, declarations, depth_limit,
                               lambda view, distance: require_dependencies(view, distance, unqualified=True))


def walk_lookup_closure(queue, entries, declarations, depth_limit, expand_dependencies, *, required=None):
    seen = set()
    while queue:
        item, package, distance = queue.popleft()
        if (item, package) in seen:
            continue
        if len(seen) >= 4096 or distance >= depth_limit:
            return False
        seen.add((item, package))
        for entry in declarations[package, item]:
            view, present, expand = entries[entry]
            if not present:
                return False
            if required is not None:
                required.add(entry)
            if expand and not expand_dependencies(view, distance + 1):
                return False
    return True


class LookupShape(NamedTuple):
    kind: str
    name: str
    target: tuple[str, str] | None
    aliases: tuple[tuple[str, tuple[str, str]], ...]
    dependencies: LambdaDependencies
    qualified: set[tuple[str, ...]]
    owner: tuple[str, str] | None = None
    local_line: int = 0
    lexical: bool = False
    effects: bool = False
    inheritance: bool = False
    initialization: bool = False
    generic_owner: bool = False
    delegated: bool = False
    delegated_owner: bool = False
    lazy_calls: tuple[tuple[int, int], ...] = ()
    receiver_chain: bool = False
    chain_imports: tuple[tuple[str, str], ...] = ()
    authored_callback: bool = False
    named_local_scope: bool = False
    callback_body: bool = False
    destructured_scope: bool = False
    inferred_local_scope: bool = False
    catch_scope: bool = False
    bound_value_receiver: bool = False
    package_factories: tuple[str, ...] = ()
    qualified_factories: tuple[tuple[str, ...], ...] = ()


def psi_lookup_shape(source, lookup, env, deadline, attempted, *, ordinary=False):
    """Read syntax for an exact UTF-16 use. It gives neither a symbol identity nor a destination."""
    if deadline <= time.monotonic() or not source.is_file():
        return None
    raw = source.read_bytes()
    if len(raw) > 256_000:
        return None
    original = raw.decode("utf-8")
    units = original.encode("utf-16-le")
    start, end = map(int, lookup.split(":"))
    if not 0 <= start < end <= len(units) // 2:
        return None
    symbol = units[start * 2:end * 2].decode("utf-16-le")
    if not IDENTIFIER.fullmatch(symbol):
        return None
    offset = len(units[:start * 2].decode("utf-16-le"))
    stop = len(units[:end * 2].decode("utf-16-le"))
    masked = preserved_mask(original)
    possible_template = "$" in original and not masked[offset:stop].strip()
    possible_alias = any(item[2] == symbol for item in SIMPLE_ALIAS_IMPORT.finditer(original))
    written_symbol = ordinary and masked[offset:stop] == symbol
    reference_spelling = masked[:offset].rstrip().endswith("::")
    possible_ordinary = written_symbol and not reference_spelling
    # Keep existing explicit typed-val proofs on their established path.
    possible_reference = written_symbol and reference_spelling and typed_reference_initializer(masked, offset) is None
    if not (possible_template or possible_alias or possible_ordinary or possible_reference):
        return None

    _, compiler, java = completion_tools(env)
    jar = compiler.resolve().parents[1] / "konan/lib/kotlin-native-compiler-embeddable.jar"
    plugin = compiler_build_directory(env) / "compiler-tools/godot-editor-completion.jar"
    if not (java.is_file() and jar.is_file() and plugin.is_file()):
        return None
    attempted.append(True)
    status, answer = run_cancellable(
        [java, "-XX:TieredStopAtLevel=1", "-Djava.awt.headless=true", "-cp", os.pathsep.join((str(plugin), str(jar))),
         "godot.completion.SourceLookupShape", source, str(start), str(end)], env, source,
        min(deadline, time.monotonic() + 3))
    if status != 0 or not answer or len(answer) > 12_288 or source.read_bytes() != raw:
        return None

    first, *rows = answer.splitlines()
    format_pattern = (r"PSI1\t(\d{1,6})\t(\d{1,6})\t(\d{1,6})\t(\d{1,6})\t(call|read|type|invoke|write|reference)\t"
                      r"([A-Za-z_][A-Za-z_0-9]*)\t(template|alias|lexical)\t([A-Za-z_0-9.]*)")
    shape = re.fullmatch(format_pattern, first)
    if shape is None or len(rows) > 291 or shape[1] != str(start) or shape[2] != str(end) or shape[6] != symbol:
        return None
    envelope_start, envelope_end = int(shape[3]), int(shape[4])
    if not 0 <= envelope_start <= start < end <= envelope_end <= len(units) // 2:
        return None
    expression = units[envelope_start * 2:envelope_end * 2].decode("utf-16-le")
    import_pattern = r"ALIAS\t([A-Za-z_][A-Za-z_0-9]*)\t([A-Za-z_0-9.]+)"
    lexical_pattern = r"LEXICAL\t(\d{1,6})\t([A-Za-z_0-9.]*)\t([A-Za-z_0-9]*)"
    ordinary_lexical = shape[7] == "lexical"
    if shape[5] == "type" and not ordinary_lexical:
        return None
    if (shape[5] == "reference") != possible_reference:
        return None
    if ordinary_lexical and not (possible_ordinary or possible_alias or possible_reference):
        return None
    aliases = {}
    scoped_names = set()
    qualifiers = set()
    lexical = None
    effects = False
    inheritance = False
    initialization = False
    generic_owner = False
    delegated = False
    delegated_owner = False
    lazy_calls = set()
    receiver_chain = False
    authored_callback = False
    named_local_scope = False
    callback_body = False
    destructured_scope = False
    inferred_local_scope = False
    catch_scope = False
    bound_value_receiver = False
    chain_imports = set()
    package_factories = set()
    qualified_factories = set()
    for row in rows:
        item = re.fullmatch(import_pattern, row)
        if item is not None and lexical is None:
            package, _, declared = item[2].rpartition(".")
            if len(aliases) >= 4 or item[1] in aliases or not package or not declared:
                return None
            aliases[item[1]] = (package, declared)
            continue
        item = re.fullmatch(lexical_pattern, row)
        if item is not None and lexical is None and (possible_template or ordinary_lexical):
            lexical = item
            continue
        if lexical is not None and row == "EFFECTS" and not effects:
            effects = True
            continue
        if lexical is not None and lexical[3] and row == "INHERITANCE" and not inheritance:
            inheritance = True
            continue
        if lexical is not None and row == "INITIALIZATION" and not initialization:
            initialization = True
            continue
        if lexical is not None and lexical[3] and row == "GENERIC_OWNER" and not generic_owner:
            generic_owner = True
            continue
        if lexical is not None and row == "DELEGATED" and not delegated:
            delegated = True
            continue
        if (lexical is not None and lexical[3] and inheritance and row == "DELEGATED_OWNER"
                and not delegated_owner):
            delegated_owner = True
            continue
        if lexical is not None and row == "RECEIVER_CHAIN" and not receiver_chain:
            receiver_chain = True
            continue
        if lexical is not None and shape[5] == "call" and row == "BOUND_VALUE_RECEIVER" and not bound_value_receiver:
            bound_value_receiver = True
            continue
        if lexical is not None and row == "AUTHORED_CALLBACK" and not authored_callback:
            authored_callback = True
            continue
        if authored_callback and row == "CALLBACK_BODY" and not callback_body:
            callback_body = True
            continue
        if lexical is not None and row == "NAMED_LOCAL_SCOPE" and not named_local_scope:
            named_local_scope = True
            continue
        if lexical is not None and row == "DESTRUCTURED_SCOPE" and not destructured_scope:
            destructured_scope = True
            continue
        if lexical is not None and row == "INFERRED_LOCAL_SCOPE" and not inferred_local_scope:
            inferred_local_scope = True
            continue
        if lexical is not None and row == "CATCH_SCOPE" and not catch_scope:
            catch_scope = True
            continue
        if lexical is not None and receiver_chain and row.startswith("CHAIN_IMPORT\t"):
            package, _, name = row[13:].rpartition(".")
            key = (package, name)
            if (not package or not IDENTIFIER.fullmatch(name) or len(chain_imports) == 8 or key in chain_imports
                    or any(not IDENTIFIER.fullmatch(part) for part in package.split("."))):
                return None
            chain_imports.add(key)
            continue
        if lexical is not None and receiver_chain and row.startswith("PACKAGE_FACTORY\t"):
            name = row.partition("\t")[2]
            if not IDENTIFIER.fullmatch(name) or len(package_factories) == 8 or name in package_factories:
                return None
            package_factories.add(name)
            continue
        if lexical is not None and receiver_chain and row.startswith("QUALIFIED_FACTORY\t"):
            parts = tuple(row.partition("\t")[2].split("."))
            if (not 2 <= len(parts) <= 17 or len(qualified_factories) == 8 or parts in qualified_factories
                    or any(not IDENTIFIER.fullmatch(part) for part in parts)):
                return None
            qualified_factories.add(parts)
            continue
        if lexical is not None and delegated and row.startswith("LAZY\t"):
            item = re.fullmatch(r"LAZY\t(\d{1,6})\t(\d{1,6})", row)
            if item is None or len(lazy_calls) == 8:
                return None
            first, last = map(int, item.groups())
            span = (first, last)
            if not 0 <= first < last <= len(units) // 2 or span in lazy_calls:
                return None
            lazy_calls.add(span)
            continue
        if lexical is not None and row.startswith("NAME\t") and IDENTIFIER.fullmatch(row[5:]):
            scoped_names.add(row[5:])
            continue
        if lexical is not None and row.startswith("QUAL\t"):
            parts = tuple(row[5:].split("."))
            if 2 <= len(parts) <= 17 and all(IDENTIFIER.fullmatch(part) for part in parts):
                qualifiers.add(parts)
                continue
        return None
    local_line = 0
    owner = None
    if lexical is None:
        if ordinary_lexical:
            return None
        dependencies = closed_lambda_dependencies(expression, inherited_bindings=())
        if dependencies is None:
            return None
        qualifiers = dependencies.qualified | {
            tuple(QUALIFIED_SEPARATOR.split(name)) for name in INDEX_QUALIFIED_REFERENCE.findall(preserved_mask(expression))}
        if any(len(reference) > 17 for reference in qualifiers):
            return None
    else:
        local_line = int(lexical[1])
        allowed_local = ("read", "invoke", "write", "type") if generic_owner else ("read", "invoke", "write")
        if named_local_scope:
            allowed_local += ("call",)
        if local_line and (shape[5] not in allowed_local or local_line > original.count("\n") + 1):
            return None
        owner = (lexical[2], lexical[3]) if lexical[3] else None
        if not owner and lexical[2]:
            return None
        dependencies = LambdaDependencies(scoped_names, set(), set(), qualifiers)
    if shape[5] == "invoke" and not local_line:
        return None
    target = None if local_line or shape[5] == "type" else aliases.get(symbol)
    if (target is not None and shape[5] != "call"
            or shape[8] != ".".join(target or ()) or (shape[7] == "alias" and target is None)
            or (target is None and not (possible_template or ordinary_lexical))):
        return None
    return LookupShape(shape[5], symbol, target, tuple(aliases.items()), dependencies, qualifiers, owner, local_line,
                       ordinary_lexical, effects, inheritance, initialization, generic_owner, delegated, delegated_owner,
                       tuple(sorted(lazy_calls)), receiver_chain, tuple(sorted(chain_imports)), authored_callback,
                       named_local_scope, callback_body, destructured_scope, inferred_local_scope, catch_scope,
                       bound_value_receiver, tuple(sorted(package_factories)), tuple(sorted(qualified_factories)))


DELEGATE_OPERATOR_NAMES = frozenset(("provideDelegate", "getValue", "setValue"))
RECEIVER_CHAIN_OPERATORS = DELEGATE_OPERATOR_NAMES | {
    "invoke", "get", "set", "iterator", "hasNext", "next", "unaryPlus", "unaryMinus", "not", "inc", "dec",
    "plus", "minus", "times", "div", "rem", "rangeTo", "rangeUntil", "contains", "compareTo", "equals",
    "plusAssign", "minusAssign", "timesAssign", "divAssign", "remAssign",
}
COMPONENT_OPERATOR = re.compile(r"component[1-9][0-9]*")


def receiver_chain_operators(declarations):
    return {name for _, name in declarations if name in RECEIVER_CHAIN_OPERATORS or COMPONENT_OPERATOR.fullmatch(name)}


def source_dependency_names(view):
    # This is conservative for soft-keyword uses and for class delegation.
    # The compiler still validates the selected expression and operator calls.
    return view.references | DELEGATE_OPERATOR_NAMES if "by" in view.references else view.references


def scoped_overlay_indices(entries, required, first_overlay):
    overlays = set(range(first_overlay, len(entries)))
    # Keep unnamed and Kotlin/Native library namespaces as well as explicit references.
    roots = {"", "kotlin", "kotlinx", "platform", "cnames", "objcnames", "godot"}
    for index in required | overlays:
        view = entries[index][0]
        if index in required or index == first_overlay:
            roots.add(view.package.partition(".")[0])
        # An otherwise independent draft may still require a neighboring draft.
        roots.update(path.partition(".")[0] for path in view.imports)
        roots.update(reference[0] for reference in view.qualified)
    return {index for index in overlays if index in required or entries[index][0].package.partition(".")[0] in roots}


def psi_jump_scope_proven(indexed, overlays, chosen, shape, depth_limit, *, required=None, missing_packages=None,
                          receiver_menu_prefix=None, compiler_overlays=None):
    overlay_bytes = [path.read_bytes() for path in overlays]
    inventory = jump_scope_inventory(indexed, overlays, overlay_bytes, chosen)
    if inventory is None:
        return False
    entries, declarations = inventory
    # The declaration census now consumes balanced nested comments. Older textual
    # scope readers still refuse them because they use independent masking rules.
    if any(view.unparsed_package for view, _, _ in entries):
        return False
    active = entries[len(indexed)][0]
    call_scope = visible_packages(active)
    receiver_menu = receiver_menu_prefix is not None
    implicit = receiver_chain_operators(declarations) if (shape.receiver_chain or shape.authored_callback
                                                         or shape.named_local_scope or shape.destructured_scope
                                                         or shape.inferred_local_scope or shape.catch_scope
                                                         or receiver_menu) else frozenset()
    if any(key not in declarations for key in shape.chain_imports):
        return False
    if any(name in active.names for name in shape.package_factories):
        return False
    factories = {(active.package, name) for name in shape.package_factories}
    for parts in shape.qualified_factories:
        # A qualified value or classifier can look like a package path to syntax alone.
        # Use the entire census, including omitted files, before admitting that interpretation.
        root = parts[0]
        if (parts not in shape.qualified or any((package, root) in declarations for package in call_scope | {""})
                or any((package, name) in declarations for name, package in qualified_declarations((parts[:-1],)))):
            return False
        factories.add((".".join(parts[:-1]), parts[-1]))
    for package, name in sorted(factories):
        candidates = declarations.get((package, name))
        if not package or name not in shape.dependencies.names or not candidates:
            return False
        for index in candidates:
            if name not in entries[index][0].plain_functions:
                return False
            path = chosen.get(index) if index < len(indexed) else overlays[index - len(indexed)]
            if path is None or not function_candidates(path.read_bytes(), name, explicit_result=True):
                return False
    for visible, key in shape.aliases:
        if visible in active.names:
            return False
        if key not in declarations:
            # A checked write or prefixed receiver menu can depend on a binary import.
            # Rule out source prefixes here; FIR still resolves the import and the use
            # against the same compiled libraries and rejects unrelated diagnostics.
            binary_menu_alias = bool(receiver_menu_prefix and visible.startswith(receiver_menu_prefix))
            imported = (*key[0].split("."), key[1])
            if ((shape.kind != "write" and not binary_menu_alias) or shape.target is not None or len(imported) > 17
                    or ("", imported[0]) in declarations
                    or any((package, name) in declarations for name, package in qualified_declarations((imported,)))):
                return False
    if shape.target is not None:
        for index in declarations[shape.target]:
            path = chosen.get(index) if index < len(indexed) else overlays[index - len(indexed)]
            if path is None or shape.kind != "call" or not function_candidates(path.read_bytes(), shape.target[1]):
                return False
    names = shape.dependencies.names | {shape.name}
    # The PSI envelope has no unmodelled lexical owner. A captured value initializer
    # is accepted only using the same exact bound type/literal rules as other queries.
    masked = preserved_mask(overlay_bytes[0].decode("utf-8"))
    original = overlay_bytes[0].decode("utf-8")
    bindings = local_bindings(masked)
    for captured in shape.dependencies.captures:
        if captured not in bindings:
            continue
        matches = [item for item in LOCAL_BINDING.finditer(masked) if item[1] == captured]
        if len(matches) != 1 or not readable_lambda_capture(masked, original, matches[0]):
            return False
        names.update(bindings[captured])

    queue = deque()

    def add(declared, package, distance):
        if (package, declared) in declarations:
            queue.append((declared, package, distance))

    def expand(view, distance):
        if any(len(reference) > 17 for reference in view.qualified):
            return False
        for name, package in qualified_declarations(view.qualified):
            add(name, package, distance)
        # A downstream inferred type can depend on an implicit source extension.
        for name in sorted(source_dependency_names(view) | implicit):
            for package in sorted(visible_packages(view)):
                add(name, package, distance)
        for imported in sorted(view.imports):
            for name, package in qualified_declarations((tuple(imported.split(".")),)):
                add(name, package, distance)
        return True

    if receiver_menu:
        # Wildcard imports and the current package open callable groups. Explicit imports
        # are already traced by name and do not open every declaration in their package.
        open_packages = {active.package, *(entry[:-2] for entry in active.imports if entry.endswith(".*"))}
        for package, name in sorted(declarations):
            if package not in open_packages or not name.startswith(receiver_menu_prefix):
                continue
            # A lexical value cannot qualify a top-level function without an extension
            # receiver. Explicit references still pull such functions into the closure.
            if (receiver_menu_prefix and shape.bound_value_receiver
                    and all(name in entries[index][0].plain_functions for index in declarations[package, name])):
                continue
            add(name, package, 0)
    for name in sorted(names):
        for package in sorted(call_scope):
            add(name, package, 0)
    for name, package in qualified_declarations(shape.qualified):
        add(name, package, 0)
    for _, (package, name) in shape.aliases:
        add(name, package, 0)
    for package, name in shape.chain_imports:
        add(name, package, 0)
    if (shape.owner is not None or shape.initialization or shape.delegated or shape.kind == "write"
            or shape.receiver_chain or shape.effects or shape.authored_callback or shape.named_local_scope
            or shape.destructured_scope or shape.inferred_local_scope or shape.catch_scope or receiver_menu
            or "by" in active.references):
        if not expand(active, 0):
            return False
    if shape.owner is not None:
        if shape.owner not in declarations:
            return False
        package, name = shape.owner
        add(name, package, 0)
    if not (queue or shape.local_line) or not walk_lookup_closure(
            queue, entries, declarations, depth_limit, expand, required=required):
        return False
    if missing_packages is not None:
        first_overlay = len(indexed)
        retained = (scoped_overlay_indices(entries, required, first_overlay) if compiler_overlays is not None
                    else set(range(first_overlay, len(entries))))
        views = [entries[index][0] for index in required | retained]
        present = {view.package for view in views}
        inventoried = {view.package for view, _, _ in entries}
        imports = {item[:-2] for view in views for item in view.imports if item.endswith(".*")}
        missing = imports & (inventoried - present)
        if len(missing) > 32 or any(not package or any(not IDENTIFIER.fullmatch(part) for part in package.split("."))
                                    for package in missing):
            return False
        missing_packages.update(missing)
        if compiler_overlays is not None:
            compiler_overlays.extend(path for index, path in enumerate(overlays, first_overlay) if index in retained)
    return True


def prioritize_sources(indexed, overlays, prefix, file_limit, depth_limit, caret=(), *,
                       lookup_dependencies=(), lookup_qualified=(), receiver_chain=False,
                       bound_value_menu=False, drops=None):
    packages = defaultdict(list)
    declarations = defaultdict(list)
    for index, source in enumerate(indexed):
        packages[source.header.package].append(index)
        for name in source.header.names:
            declarations[source.header.package, name].append(index)
    # Negative IDs refer to already supplied editor buffers and do not spend disk slots.
    for index, header in enumerate(overlays):
        for name in header.names:
            declarations[header.package, name].append(-index - 1)

    known_packages = set().union(*(visible_packages(header) for header in overlays))
    priorities = {}
    visited_overlays = set()
    scoped_lookup = bool(lookup_dependencies or lookup_qualified)
    implicit = receiver_chain_operators(declarations) if receiver_chain else frozenset()

    def expand(queue, rank):
        while queue and len(priorities) < file_limit:
            header, distance = queue.popleft()
            if distance >= depth_limit:
                # A cut closure can leave a declaration in a package nothing else made visible.
                if drops is not None:
                    drops.append("depth")
                continue
            imports = {name.rpartition(".")[0] for name in header.imports if name.endswith(".*")}
            candidates = set()
            search_packages = (header.package, *imports)
            references = source_dependency_names(header) if scoped_lookup else header.references
            for name in references | implicit:
                for package in search_packages:
                    candidates.update(declarations.get((package, name), ()))
            for selector, package in qualified_declarations(header.qualified):
                candidates.update(declarations.get((package, selector), ()))
            for imported in header.imports:
                package, _, name = imported.rpartition(".")
                if name != "*":
                    candidates.update(declarations.get((package, name), ()))
                known_packages.add(package)
            known_packages.add(header.package)
            for index in sorted(candidates):
                if index < 0:
                    if index not in visited_overlays and distance + 1 < depth_limit:
                        visited_overlays.add(index)
                        queue.append((overlays[-index - 1], distance + 1))
                elif index not in priorities and len(priorities) < file_limit:
                    priorities[index] = rank + distance
                    queue.append((indexed[index].header, distance + 1))

    if overlays:
        active = overlays[0]
        visited_overlays.add(-1)
        # A jump names the declaration it needs. An over-budget closure must not drop that file
        # because of directory order, and the byte allowance must not be spent before it is read,
        # so its whole closure ranks ahead of every ordinary band. This is still lexical: K2
        # resolves the call and refuses ambiguous or invisible candidates exactly as before.
        if caret:
            seeded = deque()
            caret_rank = -depth_limit - 1
            # Actual overloads at the caret have first claim on both budgets.
            # Implicit lambda operators have no source spelling to seed ordinary discovery.
            def seed(keys, distance):
                for name, package in keys:
                    for index in declarations.get((package, name), ()):
                        if index < 0:
                            if index not in visited_overlays:
                                visited_overlays.add(index)
                                seeded.append((overlays[-index - 1], distance))
                        elif index not in priorities and len(priorities) < file_limit:
                            priorities[index] = caret_rank + distance
                            seeded.append((indexed[index].header, distance))

            for names, distance in ((caret, 0), (lookup_dependencies, 1)):
                seed(((name, package) for package in sorted(visible_packages(active)) for name in names), distance)
            seed(qualified_declarations(lookup_qualified), 1)
            expand(seeded, caret_rank)
        # A broad completion prefix can match more files than the entire budget.
        # Resolve the active buffer's explicit names before spending slots on those candidates.
        expand(deque([(active, 0)]), 0)
        queue = deque()
        if prefix:
            for package in sorted(visible_packages(active)):
                for index in packages[package]:
                    if len(priorities) >= file_limit:
                        break
                    source = indexed[index]
                    header = source.header
                    ordinary = (header.plain_functions if bound_value_menu and not header.unparsed_fun
                                and not header.incomplete_literal and source.metadata.st_size <= SOURCE_HEADER_BYTES else ())
                    if any(name.startswith(prefix) and name not in ordinary for name in source.header.names):
                        priorities.setdefault(index, depth_limit)
                        queue.append((header, 1))
        expand(queue, depth_limit)
        # Unrelated dirty tabs still reach the compiler, but their disk dependency
        # closure cannot consume the active tab's budget before it has been explored.
        queue = deque((header, 0) for index, header in enumerate(overlays[1:], start=1)
                      if -index - 1 not in visited_overlays)
        visited_overlays.update(-index - 1 for index in range(1, len(overlays)))
        expand(queue, 2 * depth_limit)

    # Preserve all files in small projects and fill unused capacity from relevant packages
    # when lexical discovery cannot see a declaration.
    preferred = range(len(indexed)) if len(indexed) <= 256 else (
        index for index, source in enumerate(indexed)
        if index in priorities or source.header.package in known_packages
    )
    return [indexed[index] for index in sorted(preferred, key=lambda index: priorities.get(index, 3 * depth_limit))]


def mirror_snapshot_matches(expected, actual):
    return (stat.S_ISREG(actual.st_mode) and os.path.samestat(expected, actual)
            and (actual.st_size, actual.st_mtime_ns, actual.st_ctime_ns)
            == (expected.st_size, expected.st_mtime_ns, expected.st_ctime_ns))


def verified_mirror_digest(source):
    metadata = source.metadata
    try:
        if not source.resource.startswith("res://") and source.path.resolve(strict=True) != source.path:
            return None
        fd = os.open(source.path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, "rb") as stream:
            if not mirror_snapshot_matches(metadata, os.fstat(stream.fileno())):
                return None
            content = stream.read(metadata.st_size + 1)
            if len(content) != metadata.st_size or not mirror_snapshot_matches(metadata, os.fstat(stream.fileno())):
                return None
        return hashlib.sha256(content).hexdigest()
    except OSError:
        return None


def verified_large_mirrors(groups, deadline):
    # Prefix matches only nominate candidates. Verify complete snapshots before
    # duplicates can consume the active dependency graph's file slots.
    remaining = LARGE_MIRROR_VERIFY_BYTES
    duplicates = set()
    for group in groups.values():
        if len(group) < 2:
            continue
        seen = set()
        for source in group:
            if time.monotonic() >= deadline:
                return duplicates
            read_size = source.metadata.st_size + 1
            if read_size > remaining:
                break
            remaining -= read_size
            digest = verified_mirror_digest(source)
            if digest is None:
                continue
            source.digest = digest
            if digest in seen:
                duplicates.add(source.path)
            seen.add(digest)
    return duplicates


def kotlin_source_entries(project, roots, active_source, deadline, dropped):
    """Enumerate each authorized regular Kotlin file under the existing scan limits."""
    entries = 0
    seen_paths = set()
    covered_roots = set()

    def incomplete(_error):
        dropped()

    for root, namespace in roots:
        external = namespace != "res://"
        if entries > 32_768 or time.monotonic() >= deadline:
            dropped()
            break
        for directory, folders, files, directory_fd in os.fwalk(root, follow_symlinks=False, onerror=incomplete):
            entries += len(folders) + len(files)
            if entries > 32_768 or time.monotonic() >= deadline or not active_source.is_file():
                dropped()
                break
            base = Path(directory)
            folders[:] = sorted(folder for folder in folders if not folder.startswith(".")
                                and base / folder not in covered_roots
                                and not (base / folder / ".gdignore").exists())
            if len(base.relative_to(root).parts) >= 16 and folders:
                dropped()
                folders.clear()
            for name in sorted(files):
                if time.monotonic() >= deadline:
                    dropped()
                    break
                candidate = base / name
                relative = candidate.relative_to(root if external else project).as_posix()
                resource = namespace + relative
                if (not name.endswith(".kt") or name.startswith(".") or candidate in seen_paths
                        or any(ord(char) < 32 or ord(char) == 127 for char in resource)
                        or (external and not safe_relative(relative))):
                    continue
                seen_paths.add(candidate)
                try:
                    metadata = os.stat(name, dir_fd=directory_fd, follow_symlinks=False)
                    if not stat.S_ISREG(metadata.st_mode):
                        continue
                    if metadata.st_size > 2 * 1024 * 1024:
                        dropped()
                        continue
                except OSError:
                    dropped()
                    continue
                yield directory_fd, name, candidate, resource, metadata
        covered_roots.add(root)


def source_census(roots, model):
    return hashlib.sha256(json.dumps((model, [(str(root), namespace) for root, namespace in roots]))
                          .encode("ascii"))


def record_source(census, resource, metadata):
    fields = (resource, metadata.st_mode, metadata.st_dev, metadata.st_ino, metadata.st_size,
              metadata.st_mtime_ns, metadata.st_ctime_ns)
    census.update(json.dumps(fields, separators=(",", ":")).encode("ascii") + b"\n")


def verified_source_census(project, roots, model, source):
    census = source_census(roots, model)
    complete = True

    def dropped():
        nonlocal complete
        complete = False

    for _, _, _, resource, metadata in kotlin_source_entries(project, roots, source, time.monotonic() + 4, dropped):
        record_source(census, resource, metadata)
    return census.hexdigest() if complete and source.is_file() else None


def project_sources(project, paths, scratch, overlays, configured="", prefix="", large=False, external_roots=(),
                    *, extra_bytes=False, caret=(), lookup="", coverage=None, root_model=None, scope_proof=None,
                    project_roots=None, complete_inventory=False, budget_proof=None, default_collection_scope=None,
                    lookup_shape=None, ordinary_lookup_shape=None, receiver_chain_stubs=None, receiver_menu=False,
                    compiler_overlays=None):
    excluded = set(paths)
    # Unlike disk index entries, editor buffers already fit the aggregate request cap.
    # Their package, imports and declarations must follow the complete compiler input.
    buffers = [overlay.read_bytes() for overlay in overlays]
    headers = [source_header(buffer, complete_references=True, complete_names=True) for buffer in buffers]
    lookup_dependencies = ()
    lookup_qualified = ()
    exact_lookup = len(caret) == 1 and LOOKUP.fullmatch(lookup)
    if exact_lookup:
        text = buffers[0].decode("utf-8", errors="replace")
        units = text.encode("utf-16-le", errors="surrogatepass")
        masked = preserved_mask(text)
        end = len(units[:int(lookup.partition(":")[2]) * 2].decode("utf-16-le", errors="replace"))
        call = call_arguments(masked, text, end)
        if call is not None and call.lambda_scope:
            lookup_dependencies = tuple(sorted(call.names - headers[0].references))
            lookup_qualified = call.qualified
    indexed = []
    seen_small = set()
    large_mirror_groups = defaultdict(list)
    seen_content = set()
    deadline = time.monotonic() + 4
    if project_roots is None:
        project_roots = source_roots(project, configured, root_model)
    complete = True
    truncated = False
    scan_dropped = False

    def dropped():
        nonlocal complete, truncated, scan_dropped
        complete = False
        truncated = True
        scan_dropped = True

    def budget_dropped():
        nonlocal complete, truncated
        complete = False
        truncated = True

    roots = [(root, "res://") for root in project_roots] + list(external_roots)
    census = source_census(roots, root_model) if scope_proof is not None else None
    for directory_fd, name, candidate, resource, metadata in kotlin_source_entries(
            project, roots, overlays[0], deadline, dropped):
        if census is not None:
            record_source(census, resource, metadata)
        try:
            fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory_fd)
            with os.fdopen(fd, "rb") as stream:
                actual = os.fstat(stream.fileno())
                if not mirror_snapshot_matches(metadata, actual):
                    dropped()
                    continue
                if resource in excluded:
                    # An open buffer supersedes the disk file and its byte-identical mirrors.
                    content = stream.read(2 * 1024 * 1024 + 1)
                    if (len(content) == metadata.st_size
                            and mirror_snapshot_matches(metadata, os.fstat(stream.fileno()))):
                        seen_content.add(hashlib.sha256(content).hexdigest())
                    else:
                        dropped()
                    continue
                content = stream.read(SOURCE_HEADER_BYTES + 1)
                if not mirror_snapshot_matches(metadata, os.fstat(stream.fileno())):
                    dropped()
                    continue
            digest = None
            # A complete small snapshot can be deduplicated before it consumes a graph slot.
            if len(content) == metadata.st_size and len(content) <= SOURCE_HEADER_BYTES:
                digest = hashlib.sha256(content).hexdigest()
                if digest in seen_small:
                    continue
                seen_small.add(digest)
            source = IndexedSource(candidate, resource, source_header(content), metadata, digest)
            indexed.append(source)
            if large and metadata.st_size > SOURCE_HEADER_BYTES and len(content) == SOURCE_HEADER_BYTES + 1:
                key = (metadata.st_size, hashlib.sha256(content).digest())
                large_mirror_groups[key].append(source)
        except OSError:
            dropped()
            continue
    duplicate_paths = verified_large_mirrors(large_mirror_groups, deadline)
    indexed = [source for source in indexed if source.path not in duplicate_paths and source.digest not in seen_content]
    selected = {}
    file_limit, byte_limit, depth_limit = (768, 12 if extra_bytes else 6, 128) if large else (256, 2, 8)
    remaining = byte_limit * 1024 * 1024
    # First count exact mirrors and read the authorized inventory. Normal in-budget
    # source navigation keeps its existing compiler request without starting PSI.
    if lookup_shape is None and ordinary_lookup_shape is not None and (not scan_dropped or receiver_menu):
        if (scan_dropped or len(indexed) > min(file_limit, 256)
                or sum(source.metadata.st_size for source in indexed) > remaining):
            lookup_shape = ordinary_lookup_shape()
    if lookup_shape is not None:
        lookup_dependencies = tuple(sorted(lookup_shape.dependencies.names))
        lookup_qualified = lookup_shape.qualified | {
            tuple(package.split(".")) + (declared,) for _, (package, declared) in lookup_shape.aliases}
        if lookup_shape.owner is not None:
            package, declared = lookup_shape.owner
            if package:
                lookup_qualified.add(tuple(package.split(".")) + (declared,))
    drops = []
    # A lexically relevant subset is useful for ordinary completion and navigation, but
    # exact menus will not use it. Offer these requests the full inventory when it fits
    # the existing caps; partial inventories retain the existing refusal behavior.
    prioritized = (indexed if complete_inventory and not (receiver_menu and lookup_shape is not None) else
                   prioritize_sources(indexed, headers, prefix, file_limit, depth_limit, caret,
                                      lookup_dependencies=lookup_dependencies, lookup_qualified=lookup_qualified,
                                      receiver_chain=bool(lookup_shape and (lookup_shape.receiver_chain
                                                                           or lookup_shape.authored_callback
                                                                           or lookup_shape.named_local_scope
                                                                           or lookup_shape.destructured_scope
                                                                           or lookup_shape.inferred_local_scope
                                                                           or lookup_shape.catch_scope
                                                                           or receiver_menu)),
                                      bound_value_menu=bool(receiver_menu and lookup_shape and lookup_shape.bound_value_receiver),
                                      drops=drops))
    # Past 256 indexed files the selection also keeps only prioritized files and packages visible at the
    # call. That relevance filter never drops a package the call can see, so it is not a lost declaration.
    if drops:
        budget_dropped()
    complete = complete and len(prioritized) == len(indexed)
    positions = {id(source): index for index, source in enumerate(indexed)}
    chosen = {}
    for source in prioritized:
        candidate, resource, metadata = source.path, source.resource, source.metadata
        if len(selected) == file_limit:
            budget_dropped()
            break
        if metadata.st_size > remaining:
            budget_dropped()
            continue
        try:
            if not resource.startswith("res://") and candidate.resolve(strict=True) != candidate:
                dropped()
                continue
            fd = os.open(candidate, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
            with os.fdopen(fd, "rb") as stream:
                actual = os.fstat(stream.fileno())
                if not mirror_snapshot_matches(metadata, actual):
                    dropped()
                    continue
                content = stream.read(metadata.st_size + 1)
                if len(content) != metadata.st_size or not mirror_snapshot_matches(metadata, os.fstat(stream.fileno())):
                    dropped()
                    continue
        except OSError:
            dropped()
            continue
        digest = hashlib.sha256(content).hexdigest()
        if source.digest is not None and source.digest != digest:
            dropped()
            continue
        if digest in seen_content:
            continue
        seen_content.add(digest)
        remaining -= len(content)
        target = scratch / f"indexed-{len(selected)}.kt"
        target.write_bytes(content)
        selected[target] = (resource, digest)
        chosen[positions[id(source)]] = target
    # A jump may only trust a unique answer when nothing that decides the call was left out. Completion
    # can use the truncated corpus because it lists candidates instead of naming one coordinate.
    # A lost scan leaves declarations nobody enumerated, so only a budget drop can still be proven.
    qualified_constructor = False
    if exact_lookup and not complete:
        start = len(units[:int(lookup.partition(":")[0]) * 2].decode("utf-16-le", errors="replace"))
        receiver = constructor_call_receiver(masked, text, start)
        if receiver is not None and receiver.package:
            package = receiver.package
            qualified_constructor = (any(header.package == package for header in headers)
                                     or any(source.header.package == package for source in indexed))

    if not qualified_constructor and lookup_shape is not None and (not complete or receiver_menu):
        # A recognized PSI scope that could not close its candidates must stay
        # unresolved. The independent legacy proof applies to unrecognized syntax.
        prune_scope = (lookup_shape.receiver_chain or lookup_shape.effects or lookup_shape.kind == "write"
                       or lookup_shape.authored_callback or lookup_shape.named_local_scope
                       or lookup_shape.destructured_scope or lookup_shape.inferred_local_scope
                       or lookup_shape.catch_scope or receiver_menu)
        chain_closure = set() if prune_scope and receiver_chain_stubs is not None else None
        missing_packages = set() if chain_closure is not None else None
        jump_scope = not scan_dropped and psi_jump_scope_proven(
            indexed, overlays, chosen, lookup_shape, depth_limit, required=chain_closure,
            missing_packages=missing_packages, receiver_menu_prefix=prefix if receiver_menu else None,
            compiler_overlays=(compiler_overlays if lookup and lookup_shape.inferred_local_scope
                               and lookup_shape.kind in ("call", "read") else None))
        if jump_scope and chain_closure is not None:
            # The full census still guards omitted declarations. Compile only the proved source closure.
            selected = {path: selected[path] for index, path in chosen.items() if index in chain_closure}
            # An unused wildcard import still needs a namespace. These witnessed packages have no
            # participating declarations; an empty file preserves the import without adding symbols.
            for number, package in enumerate(sorted(missing_packages)):
                stub = scratch / f"scope-package-{number}.kt"
                stub.write_text(f"package {package}\n", encoding="utf-8")
                receiver_chain_stubs.append(stub)
    else:
        # A PSI receiver chain can resolve a local value that shadows a real package prefix.
        # Require the qualified constructor census on any partial snapshot, including a relevance cut.
        jump_scope = not (truncated or qualified_constructor) or (not scan_dropped and jump_scope_proven(
            indexed, overlays, chosen, caret, lookup, depth_limit,
            default_collection_scope=default_collection_scope if not external_roots else None))
    if budget_proof is not None and truncated and jump_scope:
        budget_proof.append(True)
    if coverage is not None:
        coverage.append(not truncated and len(prioritized) == len(indexed))
    if census is not None and not scan_dropped and overlays[0].is_file():
        scope_proof.append(census.hexdigest())
    return selected, complete, jump_scope


def authorized_external_roots(project, env, *, coverage=None, root_model=None):
    return external_source_roots(
        project, env.get("GODOT_KOTLIN_COMPLETION_EXTERNAL_PROJECT", ""),
        env.get("GODOT_KOTLIN_COMPLETION_EXTERNAL_SOURCE_ROOTS", ""),
        env.get("GODOT_KOTLIN_COMPLETION_EXTERNAL_GRADLE_BASES", ""), coverage=coverage, root_model=root_model,
    )


def indexed_answer(result, indexed, lookup):
    rows = result.splitlines()
    selected = {path.name: (path, resource, digest) for path, (resource, digest) in indexed.items()}
    metadata = []
    mapped = set()
    kinds = ("0", "1", "4", "5") if lookup else ("1", "4", "5")
    for index, row in enumerate(rows[1:], start=1):
        fields = row.split(" ")
        if len(fields) != 4 or fields[0] not in kinds or fields[2] not in selected:
            continue
        path, resource, digest = selected[fields[2]]
        if resource.startswith("res://"):
            if path in mapped:
                continue
            mapped.add(path)
            metadata.append(f"FILE\t{path.name}\t{digest}\t{resource}")
            if lookup and path.stat().st_size <= 256_000:
                encoded = base64.b64encode(path.read_bytes()).decode("ascii")
                metadata.append(f"SOURCE\t{path.name}\t{encoded}")
            continue
        # Use the same read-only snapshot envelope as attached library source.
        # The engine never receives an external filesystem path.
        rows[index] = " ".join([*fields[:2], "-", "0"])
        if lookup:
            if path.stat().st_size > 256_000:
                return ""
            encoded = base64.b64encode(path.read_bytes()).decode("ascii")
            metadata.append(f"LIB\t{resource}\t{fields[3]}\t{encoded}")
    if lookup:
        # A declaration can stay byte-for-byte identical while its overload resolution
        # changes. Both workspace and project inputs keep only their logical source identifiers.
        metadata.extend(f"GUARD\t{path.stat().st_size}\t{digest}\t{resource}"
                        for path, (resource, digest) in indexed.items())
    return "\n".join([*rows, *metadata])


def source_scope_matches(project, roots, env, source, expected):
    if expected is None or gradle_root_model(project) != roots:
        return False
    index_roots = [(root, "res://") for root in source_roots(
        project, env.get("GODOT_KOTLIN_COMPLETION_SOURCE_ROOTS", ""), roots)]
    index_roots += authorized_external_roots(project, env, root_model=roots)
    return expected == verified_source_census(project, index_roots, roots, source)


def verify_input_snapshots(answer, project, expected, env, source, identities=None):
    roots = gradle_root_model(project)
    build = compiler_build_directory(env)
    model = gradle_attachment_manifest(build, project, roots)
    if not gradle_root_model_complete(project, env, roots) or model.get("complete", True) is not True:
        return None
    if not re.fullmatch("[0-9a-f]{64}", expected):
        return None
    with answer.open("rb") as stream:
        body = stream.read(8 * 1024 * 1024 + 1)
    if len(body) > 8 * 1024 * 1024 or hashlib.sha256(body).hexdigest() != expected:
        return None
    budget = 12 * 1024 * 1024
    paths = set()
    external_roots = authorized_external_roots(project, env, root_model=roots)
    external = {namespace: root for root, namespace in external_roots}
    attachment_expected = None
    scope_expected = None
    for row in body.decode("utf-8").splitlines():
        if row.startswith("ROOTS\t"):
            if scope_expected is not None or not re.fullmatch(r"ROOTS\t[0-9a-f]{64}", row):
                return None
            scope_expected = row.removeprefix("ROOTS\t")
            continue
        if row.startswith("ATTACHMENTS\t"):
            if attachment_expected is not None or not re.fullmatch(r"ATTACHMENTS\t[0-9a-f]{64}", row):
                return None
            attachment_expected = row.removeprefix("ATTACHMENTS\t")
            continue
        if not row.startswith("GUARD\t"):
            continue
        _, raw_size, digest, resource = row.split("\t")
        if (len(paths) >= 768 or resource in paths or not resource.endswith(".kt")
                or not re.fullmatch("[0-9a-f]{64}", digest)):
            return None
        if resource.startswith("res://"):
            root, relative = project, resource.removeprefix("res://")
        else:
            namespace = re.match(r"library/workspace-root-(?:[1-9]|1[0-6])/", resource)
            if namespace is None:
                return None
            root = external.get(namespace[0])
            if root is None:
                return None
            relative = resource[namespace.end():]
        if not safe_relative(relative):
            return None
        paths.add(resource)
        size = int(raw_size)
        if not 0 <= size <= min(2 * 1024 * 1024, budget):
            return None
        budget -= size
        path = root / relative
        if root != project and any((parent / ".gdignore").exists()
                                   for parent in path.parents if parent.is_relative_to(root)):
            return None
        if path.resolve(strict=True) != path:
            return None
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, "rb") as stream:
            before = os.fstat(stream.fileno())
            if not stat.S_ISREG(before.st_mode) or before.st_size != size:
                return None
            content = stream.read(size + 1)
            if (len(content) != size or not mirror_snapshot_matches(before, os.fstat(stream.fileno()))
                    or hashlib.sha256(content).hexdigest() != digest):
                return None
    # The selected snapshots can all be unchanged while a new or formerly omitted file
    # changes which overload wins. Check the authorized Kotlin inventory before delivery.
    if attachment_expected is None or not source_scope_matches(project, roots, env, source, scope_expected):
        return None
    # Reload both attachment manifests and their bounded file pins from disk at delivery.
    model = gradle_attachment_manifest(build, project, roots, identities)
    _, current = load_attachments(env.get("GODOT_KOTLIN_COMPLETION_LIBRARY_ATTACHMENTS"),
                                  None, build, model, [], identities)
    return scope_expected if current == attachment_expected else None


def finish_verification(source, path, payload):
    partial = path.with_suffix(".partial")
    try:
        if source.is_file():
            partial.write_text(payload, encoding="ascii")
            if source.is_file():
                partial.replace(path)
    finally:
        if not source.is_file():
            partial.unlink(missing_ok=True)
            path.unlink(missing_ok=True)
            try:
                path.parent.rmdir()
            except OSError:
                pass


def verify_navigation(stamp_name=None):
    source, answer, project, receipt = map(Path, sys.argv[2:6])
    digest = sys.argv[6]
    # Attached overloads affect source destinations even when the selected
    # declaration itself came from the project index.
    identities = {} if stamp_name is not None else None
    try:
        if stamp_name is not None and not project.is_absolute():
            return
        project = project.resolve()
        if not source.is_file():
            return
        scope = verify_input_snapshots(answer, project, digest, os.environ, source, identities)
        if scope is None:
            return
        if stamp_name is not None:
            witness = {"answer": digest, "project": str(project), "scope": scope, "paths": identities}
            payload = json.dumps(witness, separators=(",", ":"))
            if len(payload) > DELIVERY_STAMP_BYTES:
                return
            finish_verification(source, receipt.with_name(stamp_name), payload)
        finish_verification(source, receipt, digest)
    except (OSError, UnicodeError, ValueError, RuntimeError):
        pass


def unique_delivery_fields(pairs):
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError("duplicate delivery witness fields")
    return fields


def verify_delivery_stamps():
    source, stamps, project, receipt = map(Path, sys.argv[2:6])
    digest = sys.argv[6]
    try:
        if not project.is_absolute() or not source.is_file() or not SHA256.fullmatch(digest):
            return
        project = project.resolve()
        raw = pinned_file(str(stamps), DELIVERY_STAMP_BYTES)
        if raw is None:
            return
        witness = json.loads(raw, object_pairs_hook=unique_delivery_fields)
        keys = {"answer", "project", "scope", "paths"}
        if (not isinstance(witness, dict) or set(witness) != keys
                or witness["answer"] != digest or witness["project"] != str(project)
                or not isinstance(witness["scope"], str) or not SHA256.fullmatch(witness["scope"])):
            return
        paths = witness["paths"]
        if not isinstance(paths, dict) or not 0 < len(paths) <= ATTACHMENT_STAMP_PATHS:
            return
        for filename, expected in paths.items():
            if (not source.is_file() or not Path(filename).is_absolute()
                    or any(ord(char) < 32 or ord(char) == 127 for char in filename)):
                return
            if expected is not None and (not isinstance(expected, list) or len(expected) != 6
                                         or any(type(value) is not int for value in expected)):
                return
            if attachment_path_identity(filename) != expected:
                return
        if not source.is_file():
            return
        roots = gradle_root_model(project)
        if (not gradle_root_model_complete(project, os.environ, roots)
                or not source_scope_matches(project, roots, os.environ, source, witness["scope"])):
            return
        finish_verification(source, receipt, digest)
    except (OSError, UnicodeError, ValueError, RuntimeError):
        pass


def main():
    if sys.argv[1:2] == ["--verify-inputs"]:
        mode = sys.argv[7:]
        if len(sys.argv) == 7:
            verify_navigation()
        elif mode in (["--source-stamp"], ["--attachment-stamps"]):
            verify_navigation(mode[0].removeprefix("--"))
        elif mode in (["--source-scope-only"], ["--attachment-identities-only"]):
            verify_delivery_stamps()
        return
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
                env.pop("GODOT_KOTLIN_COMPLETION_QUALIFIED_NAVIGATION", None)
                env.pop("GODOT_KOTLIN_COMPLETION_ARGUMENT_LABEL_PROOF", None)
                env.pop("GODOT_KOTLIN_COMPLETION_CONSTRUCTOR_ALIAS", None)
                prefix = ""
                caret = ()
                lookup = ""
                if paths and paths[0].startswith("--prefix="):
                    prefix = paths.pop(0).removeprefix("--prefix=")
                    if len(prefix) > 256 or (
                            not IDENTIFIER.fullmatch(prefix)
                            and not (quoted_argument_word_allowed(prefix)
                                     and QUOTED_ARGUMENT_MARKER in source.read_text(encoding="utf-8"))):
                        raise ValueError("invalid Kotlin completion prefix")
                if paths and paths[0].startswith("--lookup="):
                    lookup = paths.pop(0).removeprefix("--lookup=")
                    if not LOOKUP.fullmatch(lookup):
                        raise ValueError("invalid Kotlin lookup offset")
                    env["GODOT_KOTLIN_COMPLETION_LOOKUP"] = lookup
                    env["GODOT_KOTLIN_COMPLETION_QUALIFIED_NAVIGATION"] = "1"
                    caret = caret_names(source, lookup)
                large = env.get("GODOT_KOTLIN_COMPLETION_LARGE_INDEX") == "1"
                lookup_deadline = time.monotonic() + (LARGE_INDEX_HOST_SECONDS if large else STANDARD_HOST_SECONDS)
                psi_attempted = []
                lookup_shape = psi_lookup_shape(source, lookup, env, lookup_deadline, psi_attempted) if lookup else None
                extra_bytes = env.get("GODOT_KOTLIN_COMPLETION_LARGE_INDEX_MIB") == "12"
                indexed, complete, jump_scope = {}, False, project is None
                roots = gradle_root_model(project) if project is not None else GradleRoots([], True)
                root_model_complete = project is None or gradle_root_model_complete(project, env, roots)
                coverage = []
                receiver_chain_stubs = []
                compiler_overlays = []
                exact_completion = False
                receiver_menu_span = None
                scoped_receiver_menu = None
                authored_receiver_menu = False
                open_receiver_menu = False
                if not lookup and project is not None:
                    request_source = source.read_bytes()
                    exact_completion = any(marker.encode("ascii") in request_source for marker in (
                        CALLABLE_REFERENCE_MARKER, BARE_EXPRESSION_MARKER, ANNOTATION_MARKER, QUOTED_ARGUMENT_MARKER, TEMPLATE_MEMBER_MARKER))
                    if not exact_completion and RECEIVER_MARKER.encode("ascii") in request_source:
                        menu_text = request_source.decode("utf-8")
                        before, marker, suffix = menu_text.partition(RECEIVER_MARKER)
                        if suffix.startswith(RECEIVER_ARGUMENT_MARKER):
                            _, authored_receiver_menu = authored_call_arguments(suffix.removeprefix(RECEIVER_ARGUMENT_MARKER))
                            exact_completion = authored_receiver_menu
                        synthetic_receiver = suffix.startswith(f"({RECEIVER_ARGUMENT_MARKER})")
                        if menu_text.count(marker) == 1 and (synthetic_receiver or (prefix and authored_receiver_menu)):
                            offset = len(before.encode("utf-16-le")) // 2
                            receiver_menu_span = f"{offset}:{offset + len(marker)}"
                            open_receiver_menu = synthetic_receiver and not prefix
                            exact_completion = exact_completion or open_receiver_menu
                scope_proof = [] if project is not None else None
                budget_proof = [] if lookup else None
                standalone_scope = False
                configured_attachments = env.get("GODOT_KOTLIN_COMPLETION_LIBRARY_ATTACHMENTS")
                attachment_model = None
                default_collections_complete = None

                def load_ordinary_lookup_shape():
                    nonlocal lookup_shape, scoped_receiver_menu, exact_completion
                    candidate = psi_lookup_shape(source, lookup or receiver_menu_span, env, lookup_deadline,
                                                 psi_attempted, ordinary=True)
                    if candidate is not None and candidate.lexical:
                        if lookup:
                            lookup_shape = candidate
                        elif (candidate.kind == "call" and candidate.name == RECEIVER_MARKER
                              and (candidate.receiver_chain or candidate.callback_body
                                   or authored_receiver_menu or open_receiver_menu)):
                            lookup_shape = candidate
                            scoped_receiver_menu = receiver_menu_span
                            exact_completion = exact_completion or candidate.callback_body
                    return lookup_shape

                def attachment_inputs():
                    nonlocal attachment_model
                    if attachment_model is None:
                        build = compiler_build_directory(env)
                        attachment_model = build, gradle_attachment_manifest(build, project, roots)
                    return attachment_model

                def prove_default_collection_scope():
                    nonlocal default_collections_complete
                    if default_collections_complete is None:
                        build, model = attachment_inputs()
                        default_collections_complete = default_collection_scope_complete(
                            project, roots, configured_attachments, build, model)
                    return default_collections_complete

                try:
                    external = authorized_external_roots(project, env, root_model=roots)
                    if project is not None:
                        project_roots = source_roots(project, configured, roots)
                        # The standalone cross-file worker models only the single scripts root.
                        # Native FIR can check an exact menu against the full authorized corpus.
                        standalone_scope = project_roots == [project / "scripts"] and not external
                        indexed, complete, jump_scope = project_sources(
                            project, paths, scratch, sources, configured, prefix, large, external,
                            extra_bytes=extra_bytes, caret=caret, lookup=lookup, coverage=coverage,
                            root_model=roots, scope_proof=scope_proof, project_roots=project_roots,
                            complete_inventory=exact_completion, budget_proof=budget_proof, lookup_shape=lookup_shape,
                            ordinary_lookup_shape=load_ordinary_lookup_shape if lookup or receiver_menu_span else None,
                            receiver_menu=receiver_menu_span is not None,
                            receiver_chain_stubs=receiver_chain_stubs, compiler_overlays=compiler_overlays,
                            default_collection_scope=(prove_default_collection_scope if lookup and standalone_scope
                                                      and root_model_complete and not configured_attachments else None))
                except OSError:
                    pass
                if open_receiver_menu and complete:
                    scoped_receiver_menu = receiver_menu_span
                guarded_selection = lookup or scoped_receiver_menu or open_receiver_menu
                if guarded_selection and (not (jump_scope and root_model_complete) or scope_proof == []
                                          or (open_receiver_menu and not scoped_receiver_menu)):
                    # The corpus cannot decide this call. A unique FIR candidate out of a truncated
                    # index is a wrong coordinate, so the request is refused instead of answered.
                    result = ""
                else:
                    attachment_drops = []
                    build, model = attachment_inputs()
                    attachments, attachment_receipt = load_attachments(
                        configured_attachments, scratch, build, model, attachment_drops)
                    verified_lookup = None
                    scoped_effect_lookup = False
                    scoped_owner_type_lookup = False
                    scoped_interface_delegate_lookup = False
                    expected_lazy_calls = ()
                    source_write_binding = None
                    if lookup_shape is not None and (not complete or scoped_receiver_menu):
                        scoped_effect_lookup = lookup_shape.effects
                        scoped_interface_delegate_lookup = lookup_shape.delegated_owner
                        expected_lazy_calls = lookup_shape.lazy_calls
                        if lookup_shape.kind == "write":
                            source_write_binding = lookup_shape.local_line
                        scoped_owner_type_lookup = (lookup_shape.generic_owner and lookup_shape.kind == "type"
                                                    and lookup_shape.local_line > 0)
                        kinds = {"type": "0", "invoke": "4", "call": "1", "write": "4"}
                        if (scoped_effect_lookup or lookup_shape.inheritance or lookup_shape.initialization
                                or lookup_shape.generic_owner or lookup_shape.delegated or lookup_shape.receiver_chain
                                or lookup_shape.authored_callback or lookup_shape.named_local_scope
                                or lookup_shape.destructured_scope or lookup_shape.inferred_local_scope
                                or lookup_shape.catch_scope or lookup_shape.kind in ("type", "invoke", "write", "reference")):
                            if lookup:
                                verified_lookup = (kinds.get(lookup_shape.kind), lookup_shape.name)
                    # Restrict compiler inputs only after proof. Keep the original editor snapshots for guards.
                    compiler_inputs = compiler_overlays or sources
                    result = infer([*compiler_inputs, *indexed, *receiver_chain_stubs], scratch / "probe",
                                   env, len(compiler_inputs), complete and root_model_complete, attachment_drops, attachments, prefix,
                                   standalone_scope=standalone_scope, budget_proven_jump=bool(budget_proof),
                                   request_deadline=lookup_deadline if large or psi_attempted else None,
                                   verified_lookup=verified_lookup, scoped_effect_lookup=scoped_effect_lookup,
                                   scoped_owner_type_lookup=scoped_owner_type_lookup,
                                   scoped_interface_delegate_lookup=scoped_interface_delegate_lookup,
                                   expected_lazy_calls=expected_lazy_calls, source_write_binding=source_write_binding,
                                   scoped_receiver_menu=scoped_receiver_menu,
                                   authored_receiver_menu=bool(authored_receiver_menu and scoped_receiver_menu),
                                   callback_body_menu=bool(scoped_receiver_menu and lookup_shape and lookup_shape.callback_body))
                    if lookup and result and lookup_shape is not None and lookup_shape.local_line and source_write_binding is None:
                        local_kind = "1" if lookup_shape.kind == "call" else "[04]"
                        location = re.compile(
                            rf"{local_kind} {re.escape(lookup_shape.name)} buffer\.kt {lookup_shape.local_line}")
                        if sum(bool(location.fullmatch(row)) for row in result.splitlines()) != 1:
                            result = ""
                    if not lookup and project is not None and result and (not exact_completion or "\n" in result):
                        # A declaration's own file can stay unchanged while a separate type
                        # dependency changes the inferred receiver or a checked candidate.
                        if scope_proof:
                            if not source_scope_matches(project, roots, env, source, scope_proof[0]):
                                result = ""
                        elif exact_completion:
                            # Ordinary completion can use a partial scan; a checked menu cannot.
                            result = ""
                    if result:
                        result = indexed_answer(result, indexed, bool(lookup))
                        if result and scope_proof and (lookup or not exact_completion or "\n" in result):
                            result += "\nROOTS\t" + scope_proof[0]
                            result += "\nATTACHMENTS\t" + attachment_receipt
                    if not lookup and project is not None and (coverage != [True] or not root_model_complete or attachment_drops):
                        result = (result or "- false false") + "\nINDEX\tpartial"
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
