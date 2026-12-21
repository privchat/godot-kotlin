#!/usr/bin/env python3
"""Headless CodeEdit acceptance for the P5-295 overload mis-jump.

Needs a built binding (`dev.py build`) and the official Godot editor pinned by tools.lock.json under tools/. Each session
launches the real headless editor over a disposable copy of test-project with one overload corpus, because
a file or byte budget is global to a request and its two sides cannot share a project. The probe emits a
real `symbol_lookup` from a CodeEdit and reports the coordinate it actually reached, or that it refused.

`--baseline-host` re-runs the two over-budget sides against the pre-fix host, where the same click must
still open the wrong `Any` overload.
"""

import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HOST = ROOT / "binding/compiler-tools/editor-completion/host.py"
ENGINE = ROOT / "tools/Godot.app/Contents/MacOS/Godot"
MARKER = "KOTLIN_OVERLOAD_JUMP_RESULT"
SOURCES = "p5295-overload-sources"
PACKAGE = "p5295.overload"
EXACT = f"res://{SOURCES}/ZExact.kt"
WRONG = f"res://{SOURCES}/BAny.kt"
OVERLAY = "res://scripts/chain_middle.kt"
# The read-only preview accepts at most 256,000 bytes, so the byte tier crosses the same 12 MiB budget
# with many previewable candidates instead of a few 1.6 MB ones. 50 fit; the 51st sorts last and is dropped.
BYTE_PADDING = 249_900
ROW = re.compile(r"^KOTLIN_OVERLOAD_JUMP case=(\S+) expect=(\S+) actual=(\S+) location=(\S+) line=(\d+) "
                 r"declaration=(.*?) buffer_unchanged=(\S+) readonly=(\S+)$")


def overload_corpus(directory, count, padding=0):
    """The review's overload set: an applicable Any, unrelated class overloads, the exact Int sorting last."""
    directory.mkdir(parents=True)
    suffix = "/*" + " " * padding + "*/\n" if padding else ""
    (directory / "BAny.kt").write_text(f"package {PACKAGE}\nfun reviewPick(x: Any) = 1\n" + suffix)
    for index in range(count - 2):
        (directory / f"C{index:03}.kt").write_text(
            f"package {PACKAGE}\nclass Input{index}\nfun reviewPick(x: Input{index}) = {index}\n" + suffix)
    (directory / "ZExact.kt").write_text(f"package {PACKAGE}\nfun reviewPick(x: Int) = 2\n" + suffix)
    return len(list(directory.iterdir()))


def multiline_corpus(directory, count):
    """The review's wrapped Int overload: `fun <T>` alone on a line, among inapplicable two-arg overloads."""
    directory.mkdir(parents=True)
    (directory / "AAny.kt").write_text(f"package {PACKAGE}\nfun <T> reviewPick(x: Any, y: T) = 1\n")
    for index in range(count - 2):
        (directory / f"C{index:03}.kt").write_text(
            f"package {PACKAGE}\nclass Input{index}\nfun reviewPick(x: Input{index}, y: String) = {index}\n")
    (directory / "ZExact.kt").write_text(f"package {PACKAGE}\nfun <T>\nreviewPick(x: Int, y: T) = 2\n")
    return len(list(directory.iterdir()))


def enumerable_corpus(directory, anonymous):
    """A wrapped Int overload that caret seeding reaches over budget, plus one unenumerable `fun`."""
    directory.mkdir(parents=True)
    (directory / "AAny.kt").write_text(f"package {PACKAGE}\nfun <T> reviewPick(x: Any, y: T) = 1\n")
    for index in range(767):
        extra = "val anonymous = fun(x: Int) = x\n" if anonymous and index == 0 else ""
        (directory / f"C{index:03}.kt").write_text(
            f"package {PACKAGE}\nfun filler{index:03}() = {index}\n" + extra)
    (directory / "ZExact.kt").write_text(f"package {PACKAGE}\nfun <T>\nreviewPick(x: Int, y: T) = 2\n")
    return len(list(directory.iterdir()))


def annotated_corpus(directory, count, wrap=True):
    """The review's annotated type parameter list: a regex head names the annotation, not the function."""
    directory.mkdir(parents=True)
    (directory / "AAny.kt").write_text(f"package {PACKAGE}\nfun <T> reviewPick(x: Any, y: T) = 1\n")
    for index in range(count - 2):
        (directory / f"C{index:03}.kt").write_text(
            f"package {PACKAGE}\nclass Input{index}\nfun reviewPick(x: Input{index}, y: String) = {index}\n")
    head = 'fun <@ReviewMark("x") T>' + ("\n" if wrap else " ")
    (directory / "ZExact.kt").write_text(f"package {PACKAGE}\n{ANNOTATION}{head}reviewPick(x: Int, y: T) = 2\n")
    return len(list(directory.iterdir()))


def annotated_enumerable_corpus(directory, anonymous):
    """Seeding reaches the annotated Int overload over budget, until one file's `fun` is unenumerable."""
    directory.mkdir(parents=True)
    (directory / "AAny.kt").write_text(f"package {PACKAGE}\nfun <T> reviewPick(x: Any, y: T) = 1\n")
    for index in range(767):
        extra = "val anonymous = fun(x: Int) = x\n" if anonymous and index == 0 else ""
        (directory / f"C{index:03}.kt").write_text(
            f"package {PACKAGE}\nfun filler{index:03}() = {index}\n" + extra)
    (directory / "ZExact.kt").write_text(
        f"package {PACKAGE}\n{ANNOTATION}fun <@ReviewMark(\"x\") T>\nreviewPick(x: Int, y: T) = 2\n")
    return len(list(directory.iterdir()))


def qualified_dependency_corpus(directory, delayed):
    """A cross-package dependency can appear past the initial source header."""
    directory.mkdir(parents=True)
    gap = "/*" + " " * 16_384 + "*/\n"
    (directory / "BAny.kt").write_text(f"package {PACKAGE}\nfun reviewPick(x: Any) = 1\n")
    (directory / "ZExact.kt").write_text(
        f"package {PACKAGE}\nfun reviewPick(x: Int): Int =\n"
        + (gap if delayed else "") + "review.external.makeValue()\n")
    (directory / "Dependency.kt").write_text("package review.external\nfun makeValue() = 2\n")
    for index in range(770):
        (directory / f"Filler{index:03}.kt").write_text(
            f"package {PACKAGE}\nval filler{index:03} = {index}\n")
    return 773



def dirty_dependency_corpus(directory, delayed):
    directory.mkdir(parents=True)
    gap = "/*" + " " * 16_384 + "*/\n"
    (directory / "BAny.kt").write_text(f"package {PACKAGE}\nfun reviewPick(x: Any) = 1\n")
    (directory / "ZExact.kt").write_text(f"package {PACKAGE}\nfun reviewPick(x: Int) = 2\n")
    (directory / "Dependency.kt").write_text(
        "package review.external\n" + (gap if delayed else "") + "fun makeValue() = 2\n")
    for index in range(770):
        (directory / f"Filler{index:03}.kt").write_text(
            f"package {PACKAGE}\nval filler{index:03} = {index}\n")
    return 773


def long_buffer_corpus(directory):
    """The >256-file relevance filter must retain the package imported after a long comment."""
    directory.mkdir(parents=True)
    (directory / "ZExact.kt").write_text(f"package {PACKAGE}\nfun reviewPick(x: Int) = 2\n")
    (directory / "Hidden.kt").write_text(f"package {PACKAGE}\nprivate fun p5295Private(x: Int) = 295\n")
    for index in range(270):
        (directory / f"Noise{index:03}.kt").write_text(
            f"package p5295.noise.p{index:03}\nval noise = {index}\n")
    return 272


def quoted_type_corpus(directory, delayed):
    """An ordinary call needs the quoted overload type in the same compiler snapshot."""
    directory.mkdir(parents=True)
    padding = "/*" + " " * 16_384 + "*/\n" if delayed else ""
    (directory / "ZZType.kt").write_text(f"package {PACKAGE}\n{padding}class `Quoted fun Input`\n")
    (directory / "ZExact.kt").write_text(f"package {PACKAGE}\nfun reviewPick(x: `Quoted fun Input`) = 2\n")
    (directory / "BAny.kt").write_text(f"package {PACKAGE}\nfun reviewPick(x: Any) = 1\n")
    for index in range(770):
        (directory / f"Filler{index:03}.kt").write_text(f"package {PACKAGE}\nval filler{index:03} = {index}\n")
    return 773


def safe_receiver_corpus(directory, delayed):
    """The receiver picks a more specific extension than the Any fallback."""
    directory.mkdir(parents=True)
    padding = "/*" + " " * 16_384 + "*/\n" if delayed else ""
    (directory / "ZZSubject.kt").write_text(f"package {PACKAGE}\n{padding}class P5295NullableSubject\n")
    (directory / "BAny.kt").write_text(f"package {PACKAGE}\nfun Any.reviewPick(x: Int) = 1\n")
    (directory / "ZExact.kt").write_text(
        f"package {PACKAGE}\nfun P5295NullableSubject.reviewPick(x: Int) = 2\n")
    for index in range(770):
        (directory / f"Filler{index:03}.kt").write_text(f"package {PACKAGE}\nval filler{index:03} = {index}\n")
    return 773


def smart_receiver_corpus(directory, delayed):
    """Both base and narrowed receiver extensions fit; the narrowed type may be absent."""
    directory.mkdir(parents=True)
    padding = "/*" + " " * 16_384 + "*/\n" if delayed else ""
    (directory / "Base.kt").write_text(f"package {PACKAGE}\nopen class P5295GuardBase\n")
    (directory / "ZZDerived.kt").write_text(
        f"package {PACKAGE}\n{padding}class P5295GuardDerived : P5295GuardBase()\n")
    (directory / "BAny.kt").write_text(f"package {PACKAGE}\nfun P5295GuardBase.reviewPick(x: Int) = 1\n")
    (directory / "ZExact.kt").write_text(f"package {PACKAGE}\nfun P5295GuardDerived.reviewPick(x: Int) = 2\n")
    for index in range(770):
        (directory / f"Filler{index:03}.kt").write_text(f"package {PACKAGE}\nval filler{index:03} = {index}\n")
    return 774


def ambiguous_smart_receiver_corpus(directory):
    files = smart_receiver_corpus(directory, False)
    (directory / "ZAmbiguous.kt").write_text(
        f"package {PACKAGE}\nfun P5295GuardDerived.reviewPick(x: Int) = 3\n")
    return files + 1


def small_corpus(directory):
    """Ambiguity, a private candidate and an unsaved-tab overload, none of them near a budget."""
    directory.mkdir(parents=True)
    (directory / "AnyOnly.kt").write_text("package test.project\nfun reviewPick(x: Any) = 1\n")
    (directory / "Left.kt").write_text("package p5295.left\nfun p5295Ambig(x: Int) = 1\n")
    (directory / "Right.kt").write_text("package p5295.right\nfun p5295Ambig(x: Int) = 2\n")
    (directory / "Hidden.kt").write_text(f"package {PACKAGE}\nprivate fun p5295Private(x: Int) = 295\n")
    return len(list(directory.iterdir()))


def preview(path, declaration, line=2):
    return {"actual": "preview", "location": path, "declaration": declaration, "line": line, "readonly": "true"}


def tab(path, declaration, line=2):
    return {"actual": "tab", "location": path, "declaration": declaration, "line": line}


REFUSED = {"actual": "refused", "location": "-", "declaration": "-", "line": 0}
EXACT_DECLARATION = "fun reviewPick(x: Int) = 2"
WRONG_DECLARATION = "fun reviewPick(x: Any) = 1"
# The wrapped declaration's own line, which is where the preview caret lands.
MULTILINE_EXACT_DECLARATION = "reviewPick(x: Int, y: T) = 2"
MULTILINE_WRONG_DECLARATION = "fun <T> reviewPick(x: Any, y: T) = 1"
MULTILINE_WRONG = f"res://{SOURCES}/AAny.kt"
# The annotation the review puts inside the type parameter list, whose name a regex head mistakes for the
# function's. The Int overload's own line is 5 when the head wraps and 4 when it does not.
ANNOTATION = ('@Target(AnnotationTarget.TYPE_PARAMETER)\n'
              'annotation class ReviewMark(val label: String)\n')
ANNOTATED_EXACT_LINE = 5
ANNOTATED_SINGLE_EXACT_LINE = 4
# On one line the declaration the preview shows carries the annotation, exactly as the wrapped shape's
# wrong-overload line carries `fun <T>`.
ANNOTATED_SINGLE_DECLARATION = 'fun <@ReviewMark("x") T> reviewPick(x: Int, y: T) = 2'
OVERLAY_DECLARATION = "fun reviewPick(x: Int) = 295"
# The probe appends "\nfun reviewPick(x: Int) = 295\n" to the saved tab, so the declaration lands here.
OVERLAY_LINE = (ROOT / "test-project/scripts/chain_middle.kt").read_text().count("\n") + 2

# name, corpus builder, extra source root, cases, what the fixed host reaches, what the pre-fix host reaches.
QUALIFIED_DECLARATION = "fun reviewPick(x: Int): Int ="
SESSIONS = [
    ("guard-flow-present", lambda project: smart_receiver_corpus(project / SOURCES, False), SOURCES,
     ["guard-else", "guard-throw", "guard-value-return"],
     {case: preview(EXACT, "fun P5295GuardDerived.reviewPick(x: Int) = 2")
      for case in ("guard-else", "guard-throw", "guard-value-return")},
     {case: REFUSED for case in ("guard-else", "guard-throw", "guard-value-return")}),
    ("guard-flow-dropped", lambda project: smart_receiver_corpus(project / SOURCES, True), SOURCES,
     ["guard-dropped"], {"guard-dropped": REFUSED}, {}),
    ("guard-flow-ambiguous", lambda project: ambiguous_smart_receiver_corpus(project / SOURCES), SOURCES,
     ["guard-ambiguous"], {"guard-ambiguous": REFUSED}, {}),
    ("early-return-present", lambda project: smart_receiver_corpus(project / SOURCES, False), SOURCES,
     ["early-return-parameter", "early-return-local"],
     {case: preview(EXACT, "fun P5295GuardDerived.reviewPick(x: Int) = 2")
      for case in ("early-return-parameter", "early-return-local")},
     {case: REFUSED for case in ("early-return-parameter", "early-return-local")}),
    ("early-return-dropped", lambda project: smart_receiver_corpus(project / SOURCES, True), SOURCES,
     ["early-return-dropped"], {"early-return-dropped": REFUSED}, {}),
    ("smart-receiver-present", lambda project: smart_receiver_corpus(project / SOURCES, False), SOURCES,
     ["smart-receiver-parameter", "smart-receiver-local"],
     {case: preview(EXACT, "fun P5295GuardDerived.reviewPick(x: Int) = 2")
      for case in ("smart-receiver-parameter", "smart-receiver-local")},
     {case: REFUSED for case in ("smart-receiver-parameter", "smart-receiver-local")}),
    ("smart-receiver-dropped", lambda project: smart_receiver_corpus(project / SOURCES, True), SOURCES,
     ["smart-receiver-dropped"], {"smart-receiver-dropped": REFUSED}, {}),
    ("parameter-receiver-present", lambda project: safe_receiver_corpus(project / SOURCES, False), SOURCES,
     ["parameter-receiver-safe", "parameter-receiver-plain"],
     {case: preview(EXACT, "fun P5295NullableSubject.reviewPick(x: Int) = 2")
      for case in ("parameter-receiver-safe", "parameter-receiver-plain")},
     {case: REFUSED for case in ("parameter-receiver-safe", "parameter-receiver-plain")}),
    ("parameter-receiver-dropped", lambda project: safe_receiver_corpus(project / SOURCES, True), SOURCES,
     ["parameter-receiver-dropped"], {"parameter-receiver-dropped": REFUSED}, {}),
    ("safe-receiver-present", lambda project: safe_receiver_corpus(project / SOURCES, False), SOURCES,
     ["safe-receiver-present"],
     {"safe-receiver-present": preview(EXACT, "fun P5295NullableSubject.reviewPick(x: Int) = 2")},
     {"safe-receiver-present": REFUSED}),
    ("safe-receiver-dropped", lambda project: safe_receiver_corpus(project / SOURCES, True), SOURCES,
     ["safe-receiver-dropped"], {"safe-receiver-dropped": REFUSED}, {}),
    ("quoted-active-present", lambda project: quoted_type_corpus(project / SOURCES, False), SOURCES,
     ["quoted-active-present"],
     {"quoted-active-present": preview(EXACT, "fun reviewPick(x: `Quoted fun Input`) = 2")},
     {"quoted-active-present": REFUSED}),
    ("quoted-active-dropped", lambda project: quoted_type_corpus(project / SOURCES, True), SOURCES,
     ["quoted-active-dropped"], {"quoted-active-dropped": REFUSED}, {}),
    ("dirty-dependency-present", lambda project: dirty_dependency_corpus(project / SOURCES, False), SOURCES,
     ["dirty-dependency-present"], {"dirty-dependency-present": preview(EXACT, EXACT_DECLARATION)}, {}),
    ("dirty-dependency-dropped", lambda project: dirty_dependency_corpus(project / SOURCES, True), SOURCES,
     ["dirty-dependency-dropped", "dirty-dependency-unrelated"],
     {"dirty-dependency-dropped": REFUSED, "dirty-dependency-unrelated": preview(EXACT, EXACT_DECLARATION)},
     {"dirty-dependency-dropped": preview(EXACT, EXACT_DECLARATION)}),
    ("long-buffer", lambda project: long_buffer_corpus(project / SOURCES), SOURCES,
     ["long-buffer-preamble", "long-buffer-import", "long-buffer-private"],
     {"long-buffer-preamble": preview(EXACT, EXACT_DECLARATION),
      "long-buffer-import": preview(EXACT, EXACT_DECLARATION), "long-buffer-private": REFUSED},
     {"long-buffer-preamble": REFUSED, "long-buffer-import": REFUSED}),
    ("qualified-present", lambda project: qualified_dependency_corpus(project / SOURCES, False), SOURCES,
     ["qualified-present"], {"qualified-present": preview(EXACT, QUALIFIED_DECLARATION)}, {}),
    ("qualified-omitted", lambda project: qualified_dependency_corpus(project / SOURCES, True), SOURCES,
     ["file-over"], {"file-over": REFUSED}, {"file-over": preview(EXACT, QUALIFIED_DECLARATION)}),
    ("file-768", lambda project: overload_corpus(project / SOURCES, 768), SOURCES, ["file-within"],
     {"file-within": preview(EXACT, EXACT_DECLARATION)}, {}),
    ("file-769", lambda project: overload_corpus(project / SOURCES, 769), SOURCES, ["file-over", "overlay-over"],
     {"file-over": REFUSED, "overlay-over": REFUSED},
     {"file-over": preview(WRONG, WRONG_DECLARATION)}),
    ("byte-50", lambda project: overload_corpus(project / SOURCES, 50, BYTE_PADDING), SOURCES, ["byte-within"],
     {"byte-within": preview(EXACT, EXACT_DECLARATION)}, {}),
    ("byte-51", lambda project: overload_corpus(project / SOURCES, 51, BYTE_PADDING), SOURCES, ["byte-over"],
     {"byte-over": REFUSED}, {"byte-over": preview(WRONG, WRONG_DECLARATION)}),
    # The review's own 1.6 MB shape: over budget it must refuse. Its coordinate is not measurable in the
    # editor because every candidate is past the preview cap, so the real-K2 control carries that side.
    ("byte-8", lambda project: overload_corpus(project / SOURCES, 8, 1_600_000), SOURCES, ["byte-over"],
     {"byte-over": REFUSED}, {}),
    ("small", lambda project: small_corpus(project / SOURCES), SOURCES,
     ["ambiguous", "private", "absent", "overlay"],
     {"ambiguous": REFUSED, "private": REFUSED, "absent": REFUSED,
      "overlay": tab(OVERLAY, OVERLAY_DECLARATION, OVERLAY_LINE)}, {}),
    # The review's wrapped type parameter list. Over budget the Int overload cannot be seeded into a full
    # file budget, so the click must refuse; the pre-fix host read the unrecognized declaration as absent
    # and opened the Any overload instead.
    ("multiline-769", lambda project: multiline_corpus(project / SOURCES, 769), SOURCES, ["multiline-over"],
     {"multiline-over": REFUSED},
     {"multiline-over": preview(MULTILINE_WRONG, MULTILINE_WRONG_DECLARATION)}),
    # Seeding reaches the wrapped Int overload here, so the same over-budget corpus is a provable positive
    # until one selected file carries a `fun` this reader cannot enumerate.
    ("multiline-enumerable", lambda project: enumerable_corpus(project / SOURCES, False), SOURCES,
     ["multiline-enumerable"], {"multiline-enumerable": preview(EXACT, MULTILINE_EXACT_DECLARATION, 3)}, {}),
    ("multiline-unenumerable", lambda project: enumerable_corpus(project / SOURCES, True), SOURCES,
     ["multiline-unenumerable"], {"multiline-unenumerable": REFUSED}, {}),
    # The review's annotated type parameter list, wrapped and on one line. The regex head names the
    # annotation and still counts one name per `fun`, so a count could not tell this file was misread.
    ("annotated-769", lambda project: annotated_corpus(project / SOURCES, 769), SOURCES, ["annotated-over"],
     {"annotated-over": REFUSED},
     {"annotated-over": preview(MULTILINE_WRONG, MULTILINE_WRONG_DECLARATION)}),
    ("annotated-single-769", lambda project: annotated_corpus(project / SOURCES, 769, wrap=False), SOURCES,
     ["annotated-single-over"], {"annotated-single-over": REFUSED},
     {"annotated-single-over": preview(MULTILINE_WRONG, MULTILINE_WRONG_DECLARATION)}),
    ("annotated-2", lambda project: annotated_corpus(project / SOURCES, 2), SOURCES, ["annotated-within"],
     {"annotated-within": preview(EXACT, MULTILINE_EXACT_DECLARATION, ANNOTATED_EXACT_LINE)}, {}),
    ("annotated-single-2", lambda project: annotated_corpus(project / SOURCES, 2, wrap=False), SOURCES,
     ["annotated-single-within"],
     {"annotated-single-within": preview(EXACT, ANNOTATED_SINGLE_DECLARATION, ANNOTATED_SINGLE_EXACT_LINE)}, {}),
    ("annotated-enumerable", lambda project: annotated_enumerable_corpus(project / SOURCES, False), SOURCES,
     ["annotated-enumerable"],
     {"annotated-enumerable": preview(EXACT, MULTILINE_EXACT_DECLARATION, ANNOTATED_EXACT_LINE)}, {}),
    ("annotated-unenumerable", lambda project: annotated_enumerable_corpus(project / SOURCES, True), SOURCES,
     ["annotated-unenumerable"], {"annotated-unenumerable": REFUSED}, {}),
]


def mirrored_host(scratch, host, label):
    """The editor spawns the host directly: it needs the executable bit and host.py's own ROOT layout."""
    if host == HOST:
        return host
    root = scratch / f"host-{label}"
    shutil.copytree(ROOT / "binding/compiler-tools", root / "binding/compiler-tools")
    shutil.copyfile(ROOT / "binding/build.gradle.kts", root / "binding/build.gradle.kts")
    mirror = root / "binding/compiler-tools/editor-completion/host.py"
    shutil.copyfile(host, mirror)
    mirror.chmod(0o755)
    return mirror


def launch(scratch, engine, name, build, roots, cases, host, expectations, measure_only, failures, *, max_fps=None):
    project = scratch / f"project-{name}"
    subprocess.run(["cp", "-cR", ROOT / "test-project", project], check=True)
    files = build(project)
    env = dict(os.environ, GODOT_KOTLIN_EDITOR_PROBE="kcompilercompletion",
               GODOT_KOTLIN_EDITOR_PROBE_FOCUS="caretoverload",
               GODOT_KOTLIN_OVERLOAD_CASES=",".join(cases),
               GODOT_KOTLIN_COMPLETION_HOST=str(host),
               GODOT_KOTLIN_COMPLETION_BUILD_DIR=str(ROOT / "binding/build"),
               GODOT_KOTLIN_COMPLETION_LARGE_INDEX="1",
               GODOT_KOTLIN_COMPLETION_LARGE_INDEX_MIB="12",
               GODOT_KOTLIN_COMPLETION_SOURCE_ROOTS=roots,
               GODOT_KOTLIN_TEST_OPENER=str(scratch / "editor-opener.log"))
    if env.get("GITHUB_ACTIONS") == "true":
        env["GODOT_KOTLIN_COMPLETION_SLOW_HOST"] = "overlay" if name.startswith("overlay-") else "1"
    if measure_only:
        # The pre-fix host is expected to mis-jump, so the probe measures and the runner asserts.
        env["GODOT_KOTLIN_OVERLOAD_MEASURE_ONLY"] = "1"
    for variable in ("GODOT_KOTLIN_COMPLETION_EXTERNAL_PROJECT", "GODOT_KOTLIN_COMPLETION_EXTERNAL_SOURCE_ROOTS",
                     "GODOT_KOTLIN_COMPLETION_EXTERNAL_GRADLE_BASES", "GODOT_KOTLIN_COMPLETION_LIBRARY_ATTACHMENTS",
                     "GODOT_KOTLIN_COMPLETION_LOOKUP"):
        env.pop(variable, None)
    began = time.monotonic()
    command = [engine, "--headless", "--editor", "--path", str(project), "--log-file", str(scratch / (name + ".log"))]
    if max_fps is not None:
        command.extend(("--max-fps", str(max_fps)))
    result = subprocess.run(command, capture_output=True, text=True, timeout=900, env=env)
    elapsed = time.monotonic() - began
    output = result.stdout + result.stderr
    print(f"[{name}] rc={result.returncode} elapsed={elapsed:.1f}s corpus_files={files} cases={','.join(cases)}")
    reached = {}
    for line in output.splitlines():
        if line.startswith("KOTLIN_OVERLOAD_JUMP ") or line.startswith("KOTLIN_OVERLOAD_JUMP_BUFFER "):
            print(f"[{name}]   {line}")
        if line.startswith("KOTLIN_OVERLOAD_JUMP "):
            match = ROW.match(line)
            if match is None:
                failures.append(f"{name}/unparsable_row: {line}")
                continue
            case, expect, actual, location, line_no, declaration, unchanged, readonly = match.groups()
            reached[case] = {"actual": actual, "location": location, "declaration": declaration,
                             "line": int(line_no), "readonly": readonly}
            wanted = expectations.get(case)
            if wanted is None:
                failures.append(f"{name}/{case}: no expectation")
                continue
            if not measure_only and expect != wanted["actual"]:
                failures.append(f"{name}/{case}: probe expected {expect}, runner expected {wanted['actual']}")
            for field in ("actual", "location", "declaration"):
                if reached[case][field] != wanted[field]:
                    failures.append(f"{name}/{case}/{field}: {reached[case][field]!r} != {wanted[field]!r}")
            if "line" in wanted and reached[case]["line"] != wanted["line"]:
                failures.append(f"{name}/{case}/line: {reached[case]['line']} != {wanted['line']}")
            if "readonly" in wanted and readonly != wanted["readonly"]:
                failures.append(f"{name}/{case}/readonly: {readonly}")
            if unchanged != "true":
                failures.append(f"{name}/{case}: the request changed the buffer")
        elif line.startswith("EDITOR_PLACEHOLDER_FAIL:"):
            print(f"[{name}]   {line}")
            failures.append(f"{name}/{line}")
    for case in expectations:
        if case not in reached:
            failures.append(f"{name}/{case}: the probe never reported it")
    if result.returncode or f"{MARKER} failures=0" not in output:
        failures.append(f"{name}/engine: rc={result.returncode} marker absent or non-zero")
    unexpected = [line for line in output.splitlines()
                  if "ERROR:" in line or "Leaked instance" in line or "leaked at exit" in line
                  or ("[godot-kotlin] save " in line and not line.endswith(" result=0"))]
    if unexpected:
        failures.append(f"{name}/engine_errors: {unexpected[0]}")
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--host", type=Path, default=HOST)
    parser.add_argument("--baseline-host", type=Path,
                        help="pre-fix host.py matching the selected sessions’ baseline outcomes")
    parser.add_argument("--session", action="append", choices=[name for name, *_ in SESSIONS],
                        help="run only these sessions (default: all)")
    parser.add_argument("--log-dir", type=Path, default=ROOT / "logs/development")
    args = parser.parse_args()

    failures = []
    runs = []
    with tempfile.TemporaryDirectory(prefix="godot-kotlin-overload-jump-") as temp:
        # macOS temporary directories live behind /var, and the host only scans canonical roots.
        scratch = Path(temp).resolve()
        app = scratch / "Godot.app"
        (scratch / "_sc_").touch()
        subprocess.run(["cp", "-cR", ENGINE.parents[2], app], check=True)
        engine = app / "Contents/MacOS/Godot"
        for name, build, roots, cases, fixed, broken in SESSIONS:
            if args.session and name not in args.session:
                continue
            runs.append((name, build, roots, args.host.resolve(), cases, fixed, False))
            if args.baseline_host and broken:
                runs.append((f"{name}-before", build, roots, args.baseline_host.resolve(), list(broken), broken, True))
        for name, build, roots, host, cases, expectations, measure_only in runs:
            spawned = mirrored_host(scratch, host, name)
            output = launch(scratch, engine, name, build, roots, cases, spawned, expectations, measure_only, failures)
            (args.log_dir / f"kcaretoverload-{name}.log").write_text(
                output + f"\n[session {name}]\n[host {host}]\n[spawned {spawned}]\n")

    for failure in failures:
        print("OVERLOAD_JUMP_FAILURE", failure)
    print(f"OVERLOAD_JUMP_RESULT sessions={len(runs)} failures={len(failures)}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())