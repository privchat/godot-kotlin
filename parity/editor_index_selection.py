#!/usr/bin/env python3
"""Verify that a jump request keeps the declaration under the caret inside the index budget.

Pure Python: no compiler, no engine, no build. The before half of every case is the same host
called with `caret=()`, which is the unchanged completion/hover path. Pass `--baseline-host` to
also cross-check that path against a pre-change copy of host.py.
"""

import argparse
import importlib.util
import json
from pathlib import Path
import tempfile

ROOT = Path(__file__).resolve().parents[1]
HOST = ROOT / "binding/compiler-tools/editor-completion/host.py"
PACKAGE = "test.active"
CARET_NAME = "p5295CaretTarget"
CARET_FILE = "ZZZCaret.kt"


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def adapters(module):
    """Let the same assertions run against a pre-change host, which has no caret parameter."""
    accepts_caret = "caret" in module.prioritize_sources.__code__.co_varnames

    def select(indexed, overlays, prefix, file_limit, depth_limit, caret=()):
        if accepts_caret:
            return module.prioritize_sources(indexed, overlays, prefix, file_limit, depth_limit, caret)
        return module.prioritize_sources(indexed, overlays, prefix, file_limit, depth_limit)

    def disk(project, scratch, buffer, caret, *, large=True, extra_bytes=True, prefix=""):
        overlay = scratch / "buffer.kt"
        overlay.write_text(buffer)
        workspace = scratch / "snapshot"
        workspace.mkdir(exist_ok=True)
        kwargs = {"extra_bytes": extra_bytes}
        if "caret" in module.project_sources.__code__.co_varnames:
            kwargs["caret"] = caret
        return module.project_sources(project, [], workspace, [overlay], "", prefix, large, (), **kwargs)

    return (getattr(module, "caret_names", lambda source, lookup: ()), select, disk)


def load_mirrored(path, scratch, name):
    # host.py derives ROOT from its own directory depth, so a copy needs the same layout.
    mirror = scratch / name / "binding/compiler-tools/editor-completion/host.py"
    mirror.parent.mkdir(parents=True)
    mirror.write_bytes(path.read_bytes())
    return load(mirror, name)


def utf16_range(text, needle):
    start = text.index(needle)
    end = start + len(needle)
    units = lambda part: len(part.encode("utf-16-le", errors="surrogatepass")) // 2
    return units(text[:start]), units(text[:end])


def active_text(dependencies, caret_name=CARET_NAME, package=PACKAGE, imports=()):
    lines = [f"package {package}"]
    lines += [f"import {name}" for name in imports]
    lines += [""]
    lines += [f"fun dep{index:03}() = {index}" for index in range(dependencies)]
    lines += ["fun active() {"]
    lines += [f"    dep{index:03}()" for index in range(dependencies)]
    lines += [f"    {caret_name}()", "}"]
    return "\n".join(lines) + "\n"


def synthetic_index(host, dependencies, caret_package=PACKAGE, caret_name=CARET_NAME,
                    caret_text=None, extra=()):
    indexed = []
    for index in range(dependencies):
        text = f"package {PACKAGE}\nfun dep{index:03}() = {index}\n"
        indexed.append(host.IndexedSource(Path(f"A{index:03}.kt"), f"res://scripts/A{index:03}.kt",
                                          host.source_header(text.encode()), None, None))
    for name, text in extra:
        indexed.append(host.IndexedSource(Path(name), f"res://scripts/{name}",
                                          host.source_header(text.encode()), None, None))
    body = caret_text if caret_text is not None else f"fun {caret_name}() = 295"
    text = f"package {caret_package}\n{body}\n"
    # Sorts after every A###.kt, so scan order alone puts the caret declaration last.
    indexed.append(host.IndexedSource(Path(CARET_FILE), f"res://scripts/{CARET_FILE}",
                                      host.source_header(text.encode()), None, None))
    return indexed


def position(ordered, name):
    return next((index for index, source in enumerate(ordered) if source.path.name == name), None)


def names(ordered, limit):
    return [source.path.name for source in ordered[:limit]]


def write_project(scratch, files):
    project = scratch / "project"
    scripts = project / "scripts"
    scripts.mkdir(parents=True)
    for name, text in files:
        (scripts / name).write_text(text)
    return project


def resources(selected):
    return {resource for resource, _ in selected.values()}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", type=Path, default=HOST, help="host.py under test; point it at a pre-change copy to see the gate go red")
    parser.add_argument("--baseline-host", type=Path, help="pre-change host.py for equivalence cross-checks")
    parser.add_argument("--evidence", type=Path)
    args = parser.parse_args()

    host = None
    baseline = None
    failures = []
    cases = {}

    def check(case, label, condition, detail=None):
        cases.setdefault(case, {})[label] = bool(condition)
        if not condition:
            failures.append(f"{case}/{label}" + (f": {detail}" if detail is not None else ""))

    with tempfile.TemporaryDirectory(prefix="godot-kotlin-index-selection-") as temp:
        # The host only scans canonical roots, and macOS temporary directories live behind /var.
        scratch = Path(temp).resolve()
        host = load_mirrored(args.host, scratch, "kotlin_host_current")
        caret_names, select, disk = adapters(host)
        if args.baseline_host:
            baseline = load_mirrored(args.baseline_host, scratch, "kotlin_host_baseline")

        # 1. The reported defect: a genuinely reachable closure larger than the expanded tier.
        dependencies, limit, depth = 900, 768, 128
        text = active_text(dependencies)
        start, end = utf16_range(text, CARET_NAME)
        lookup = f"{start}:{end}"
        buffer = scratch / "synthetic-buffer.kt"
        buffer.write_text(text)
        indexed = synthetic_index(host, dependencies)
        active = host.source_header(text.encode(), complete_references=True)
        seed = caret_names(buffer, lookup)
        before = select(indexed, [active], "", limit, depth)
        after = select(indexed, [active], "", limit, depth, seed)
        check("over_budget_file_limit", "seed_names_caret", seed == (CARET_NAME,), seed)
        check("over_budget_file_limit", "before_drops_caret", CARET_FILE not in names(before, limit),
              position(before, CARET_FILE))
        check("over_budget_file_limit", "before_position_is_last", position(before, CARET_FILE) == dependencies,
              position(before, CARET_FILE))
        check("over_budget_file_limit", "after_selects_caret", CARET_FILE in names(after, limit))
        check("over_budget_file_limit", "after_ranks_caret_first", position(after, CARET_FILE) == 0,
              position(after, CARET_FILE))
        check("over_budget_file_limit", "file_budget_respected", len(after[:limit]) == limit)
        check("over_budget_file_limit", "reachable_closure_exceeds_budget", len(indexed) > limit)
        cases["over_budget_file_limit"].update(reachable=len(indexed), budget=limit, lookup=lookup,
                                               before_position=position(before, CARET_FILE),
                                               after_position=position(after, CARET_FILE))

        # 2. The same project on disk, through the real scanner and snapshot writer.
        files = [(f"A{index:03}.kt", f"package {PACKAGE}\nfun dep{index:03}() = {index}\n")
                 for index in range(dependencies)]
        files.append((CARET_FILE, f"package {PACKAGE}\nfun {CARET_NAME}() = 295\n"))
        project = write_project(scratch / "disk-files", files)
        before_selected, before_complete = disk(project, scratch / "disk-files", text, ())
        after_selected, after_complete = disk(project, scratch / "disk-files", text, seed)
        caret_resource = f"res://scripts/{CARET_FILE}"
        check("disk_file_budget", "before_drops_caret", caret_resource not in resources(before_selected))
        check("disk_file_budget", "after_selects_caret", caret_resource in resources(after_selected))
        check("disk_file_budget", "after_snapshots_caret_first",
              after_selected.get(scratch / "disk-files/snapshot/indexed-0.kt", ("", ""))[0] == caret_resource)
        check("disk_file_budget", "before_honours_file_limit", len(before_selected) == limit, len(before_selected))
        check("disk_file_budget", "after_honours_file_limit", len(after_selected) == limit, len(after_selected))
        check("disk_file_budget", "before_marks_incomplete", before_complete is False)
        check("disk_file_budget", "after_marks_incomplete", after_complete is False)
        cases["disk_file_budget"].update(before_files=len(before_selected), after_files=len(after_selected))

        # 3. The byte allowance: 64 files of exactly 192 KiB fill the 12 MiB tier to the byte.
        block = 192 * 1024
        large_files = []
        for index in range(64):
            body = f"package {PACKAGE}\nfun big{index:02}() = {index}\n"
            large_files.append((f"B{index:02}.kt", body + "// " + "x" * (block - len(body) - 4) + "\n"))
        caret_body = f"package {PACKAGE}\nfun {CARET_NAME}() = 295\n"
        large_files.append((CARET_FILE, caret_body))
        byte_text = active_text(0).replace(f"    {CARET_NAME}()",
                                           "\n".join(f"    big{index:02}()" for index in range(64))
                                           + f"\n    {CARET_NAME}()")
        byte_project = write_project(scratch / "disk-bytes", large_files)
        byte_start, byte_end = utf16_range(byte_text, CARET_NAME)
        byte_buffer = scratch / "byte-buffer.kt"
        byte_buffer.write_text(byte_text)
        byte_seed = caret_names(byte_buffer, f"{byte_start}:{byte_end}")
        before_bytes, before_byte_complete = disk(byte_project, scratch / "disk-bytes",
                                                           byte_text, ())
        after_bytes, after_byte_complete = disk(byte_project, scratch / "disk-bytes",
                                                         byte_text, byte_seed)
        check("disk_byte_budget", "seed_names_caret", byte_seed == (CARET_NAME,), byte_seed)
        check("disk_byte_budget", "fixtures_fill_allowance",
              sum((byte_project / "scripts" / name).stat().st_size for name, _ in large_files[:64])
              == 12 * 1024 * 1024)
        check("disk_byte_budget", "before_drops_caret", caret_resource not in resources(before_bytes))
        check("disk_byte_budget", "after_selects_caret", caret_resource in resources(after_bytes))
        check("disk_byte_budget", "after_snapshots_caret_first",
              after_bytes.get(scratch / "disk-bytes/snapshot/indexed-0.kt", ("", ""))[0] == caret_resource)
        for label, selected in (("before", before_bytes), ("after", after_bytes)):
            total = sum(path.stat().st_size for path in selected)
            check("disk_byte_budget", f"{label}_within_byte_limit", total <= 12 * 1024 * 1024, total)
            check("disk_byte_budget", f"{label}_within_file_limit", len(selected) <= limit, len(selected))
        check("disk_byte_budget", "before_marks_incomplete", before_byte_complete is False)
        check("disk_byte_budget", "after_marks_incomplete", after_byte_complete is False)
        cases["disk_byte_budget"].update(before_files=len(before_bytes), after_files=len(after_bytes),
                                         allowance=12 * 1024 * 1024)

        # 4. Unusable ranges must not guess a name, including escaped names. The request keeps the
        # ordinary graph order.
        emoji_text = "// \U0001f9ea\nfun " + CARET_NAME + "() = 295\n"
        emoji_buffer = scratch / "emoji-buffer.kt"
        emoji_buffer.write_text(emoji_text)
        emoji_start, emoji_end = utf16_range(emoji_text, CARET_NAME)
        malformed = ["", "abc", "12", "5:3", "-1:5", "0:256001", "1e3:5", " 5:9", "5:9:11", "0:", ":9",
                     f"0:{len(text.encode('utf-16-le')) // 2 + 1}"]
        # A range that begins or ends on the low half of a surrogate pair is not a character boundary.
        pair_start, _ = utf16_range(emoji_text, "\U0001f9ea")
        low = pair_start + 1
        surrogate = [f"{low}:{emoji_end}", f"0:{low}"]
        for value in malformed:
            for label, source in (("buffer", buffer), ("emoji", emoji_buffer)):
                resolved = caret_names(source, value)
                check("invalid_lookup", f"no_seed[{label}][{value}]", resolved == (), resolved)
        for value in surrogate:
            resolved = caret_names(emoji_buffer, value)
            check("invalid_lookup", f"no_seed[surrogate][{value}]", resolved == (), resolved)
        check("invalid_lookup", "engine_gate_rejects_malformed",
              all(host.LOOKUP.fullmatch(value) is None
                  for value in ["abc", "12", "-1:5", "1e3:5", " 5:9", "5:9:11", "0:", ":9"]))
        for value in malformed + surrogate:
            source = emoji_buffer if value in surrogate else buffer
            ordered = select(indexed, [active], "", limit, depth,
                                              caret_names(source, value))
            check("invalid_lookup", f"selection_matches_unseeded[{value}]",
                  [item.path.name for item in ordered] == [item.path.name for item in before])
        # An escaped declaration name is not one identifier. Seeding its trailing word run would rank an
        # unrelated declaration ahead of the jump target, so such a range seeds nothing instead.
        escaped_name = "`p5295-caret`"
        escaped_text = active_text(dependencies, caret_name=escaped_name)
        escaped_buffer = scratch / "escaped-buffer.kt"
        escaped_buffer.write_text(escaped_text)
        escaped_start, escaped_end = utf16_range(escaped_text, escaped_name)
        escaped_seed = caret_names(escaped_buffer, f"{escaped_start}:{escaped_end}")
        check("invalid_lookup", "no_seed[escaped]", escaped_seed == (), escaped_seed)
        escaped_index = synthetic_index(host, dependencies, caret_name=escaped_name, extra=[
            ("Unrelated.kt", f"package {PACKAGE}\nfun caret() = 1\n"),
        ])
        escaped_active = host.source_header(escaped_text.encode(), complete_references=True)
        escaped_before = select(escaped_index, [escaped_active], "", limit, depth)
        escaped_after = select(escaped_index, [escaped_active], "", limit, depth, escaped_seed)
        check("invalid_lookup", "selection_matches_unseeded[escaped]",
              [item.path.name for item in escaped_after] == [item.path.name for item in escaped_before])
        word_run = select(escaped_index, [escaped_active], "", limit, depth, ("caret",))
        check("invalid_lookup", "word_run_seed_would_displace",
              position(word_run, "Unrelated.kt") == 0 and position(escaped_before, "Unrelated.kt") != 0,
              (position(word_run, "Unrelated.kt"), position(escaped_before, "Unrelated.kt")))

        # 5. Offsets are UTF-16 code units, not bytes.
        check("utf16_offsets", "supplementary_seed", caret_names(emoji_buffer, f"{emoji_start}:{emoji_end}")
              == (CARET_NAME,))
        byte_start = len(emoji_text[:emoji_text.index(CARET_NAME)].encode())
        check("utf16_offsets", "byte_offsets_differ", byte_start != emoji_start, (byte_start, emoji_start))
        check("utf16_offsets", "byte_offsets_do_not_name_caret",
              caret_names(emoji_buffer, f"{byte_start}:{byte_start + len(CARET_NAME)}") != (CARET_NAME,))
        accent_text = "// café \U0001f9ea\nfun " + CARET_NAME + "() = 1\n"
        accent_buffer = scratch / "accent-buffer.kt"
        accent_buffer.write_text(accent_text)
        accent_start, accent_end = utf16_range(accent_text, CARET_NAME)
        check("utf16_offsets", "composed_and_supplementary_seed",
              caret_names(accent_buffer, f"{accent_start}:{accent_end}") == (CARET_NAME,))
        qualified_text = "package test.active\nfun active() { test.lib." + CARET_NAME + "() }\n"
        qualified_buffer = scratch / "qualified-buffer.kt"
        qualified_buffer.write_text(qualified_text)
        qualified_start, qualified_end = utf16_range(qualified_text, CARET_NAME)
        check("utf16_offsets", "qualified_reference_names_declaration",
              caret_names(qualified_buffer, f"{qualified_start}:{qualified_end}") == (CARET_NAME,))

        # 6. Two visible packages declaring the same name: the host seeds both and chooses neither.
        # A third declaration in an unimported package must not be seeded at all.
        ambiguous = synthetic_index(host, dependencies, caret_package="test.unrelated", extra=[
            ("Left.kt", f"package test.left\nfun {CARET_NAME}() = 1"),
            ("Right.kt", f"package test.right\nfun {CARET_NAME}() = 2"),
        ])
        ambiguous_text = active_text(dependencies, imports=(f"test.left.{CARET_NAME}", f"test.right.{CARET_NAME}"))
        ambiguous_buffer = scratch / "ambiguous-buffer.kt"
        ambiguous_buffer.write_text(ambiguous_text)
        ambiguous_start, ambiguous_end = utf16_range(ambiguous_text, CARET_NAME)
        ambiguous_seed = caret_names(ambiguous_buffer, f"{ambiguous_start}:{ambiguous_end}")
        ambiguous_active = host.source_header(ambiguous_text.encode(), complete_references=True)
        ambiguous_order = select(ambiguous, [ambiguous_active], "", limit, depth, ambiguous_seed)
        check("ambiguous_name", "both_candidates_seeded",
              set(names(ambiguous_order, 2)) == {"Left.kt", "Right.kt"}, names(ambiguous_order, 2))
        check("ambiguous_name", "unimported_package_not_seeded", CARET_FILE not in names(ambiguous_order, limit),
              position(ambiguous_order, CARET_FILE))
        check("ambiguous_name", "host_does_not_pick_a_winner",
              len([item for item in ambiguous_order[:2] if item.path.name in ("Left.kt", "Right.kt")]) == 2)

        # 7. Visibility stays with K2: the lexical seed does not filter private declarations.
        private_indexed = synthetic_index(host, dependencies, caret_text=f"private fun {CARET_NAME}() = 295")
        private_order = select(private_indexed, [active], "", limit, depth, seed)
        check("invisible_declaration", "lexical_seed_still_selects", CARET_FILE in names(private_order, limit))
        check("invisible_declaration", "refusal_left_to_compiler",
              position(private_order, CARET_FILE) == position(after, CARET_FILE))

        # 8. A closure that fits keeps the same selected set and the same completeness flag.
        small = synthetic_index(host, 12)
        small_active = host.source_header(active_text(12).encode(), complete_references=True)
        small_before = select(small, [small_active], "", 256, 8)
        small_after = select(small, [small_active], "", 256, 8, seed)
        check("fitting_graph", "same_selected_set",
              {source.path.name for source in small_before} == {source.path.name for source in small_after})
        check("fitting_graph", "same_file_count", len(small_before) == len(small_after) == 13)
        small_project = write_project(scratch / "disk-small",
                                      [(f"A{index:03}.kt", f"package {PACKAGE}\nfun dep{index:03}() = {index}\n")
                                       for index in range(12)]
                                      + [(CARET_FILE, f"package {PACKAGE}\nfun {CARET_NAME}() = 295\n")])
        small_text = active_text(12)
        small_disk_before, small_complete_before = disk(small_project, scratch / "disk-small",
                                                                 small_text, (), large=False, extra_bytes=False)
        small_disk_after, small_complete_after = disk(small_project, scratch / "disk-small",
                                                               small_text, seed, large=False, extra_bytes=False)
        check("fitting_graph", "same_disk_resources",
              resources(small_disk_before) == resources(small_disk_after))
        check("fitting_graph", "disk_stays_complete", small_complete_before is True and small_complete_after is True)

        # 9. The caret's own dependency closure still stops at the depth limit.
        chain = [(f"Chain{index:02}.kt", f"package {PACKAGE}\nfun chain{index:02}() = chain{index + 1:02}()")
                 for index in range(20)]
        chain.append(("Chain20.kt", f"package {PACKAGE}\nfun chain20() = 20"))
        deep_indexed = synthetic_index(host, 300, caret_text=f"fun {CARET_NAME}() = chain00()", extra=chain)
        deep_order = select(deep_indexed, [active], "", 256, 8, seed)
        deep_names = names(deep_order, 256)
        check("depth_limit", "caret_selected", CARET_FILE in deep_names)
        check("depth_limit", "closure_within_limit",
              all(f"Chain{index:02}.kt" in deep_names for index in range(8)), deep_names[:10])
        check("depth_limit", "closure_beyond_limit_dropped",
              not any(f"Chain{index:02}.kt" in deep_names for index in range(8, 21)))
        check("depth_limit", "file_budget_respected", len(deep_names) == 256)

        # 10. A cancelled request can delete the buffer before the seed is read.
        vanished = scratch / "vanished-buffer.kt"
        check("cancelled_buffer", "missing_file_yields_no_seed", caret_names(vanished, lookup) == ())
        check("cancelled_buffer", "directory_yields_no_seed", caret_names(scratch, lookup) == ())
        vanished.write_text(text)
        vanished.unlink()
        check("cancelled_buffer", "removed_after_range_yields_no_seed", caret_names(vanished, lookup) == ())

        # 11. Completion and hover keep the pre-change selection exactly.
        if baseline is not None:
            shapes = [
                (synthetic_index(host, dependencies), active, "", 768, 128),
                (synthetic_index(host, 12), small_active, "", 256, 8),
                (synthetic_index(host, 400), host.source_header(active_text(400).encode(),
                                                                complete_references=True), "dep", 256, 8),
                (deep_indexed, active, "", 256, 8),
                (ambiguous, ambiguous_active, "", 768, 128),
            ]
            for index, (sources, header, prefix, file_limit, depth_limit) in enumerate(shapes):
                current = select(sources, [header], prefix, file_limit, depth_limit)
                previous = baseline.prioritize_sources(sources, [header], prefix, file_limit, depth_limit)
                check("completion_unchanged", f"shape{index}_identical_order",
                      [source.path.name for source in current] == [source.path.name for source in previous])
            check("completion_unchanged", "baseline_reproduces_defect",
                  CARET_FILE not in names(baseline.prioritize_sources(indexed, [active], "", 768, 128), 768))
            check("completion_unchanged", "baseline_has_no_caret_parameter",
                  "caret" not in baseline.prioritize_sources.__code__.co_varnames)
        else:
            cases["completion_unchanged"] = {"skipped": "no --baseline-host supplied"}

    if args.evidence:
        args.evidence.parent.mkdir(parents=True, exist_ok=True)
        args.evidence.write_text(json.dumps({
            "probe": "editor-index-selection",
            "host": str(args.host),
            "baseline_host": str(args.baseline_host) if args.baseline_host else None,
            "cases": cases,
            "failures": failures,
        }, ensure_ascii=False, indent=2) + "\n")
    for failure in failures:
        print(f"INDEX_SELECTION_FAILURE {failure}")
    print(f"INDEX_SELECTION_RESULT cases={len(cases)} checks={sum(len(value) for value in cases.values())} "
          f"failures={len(failures)}")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())