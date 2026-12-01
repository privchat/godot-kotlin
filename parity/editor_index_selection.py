#!/usr/bin/env python3
"""Verify that a jump request keeps the declaration under the caret inside the index budget.

Pure Python: no compiler, no engine, no build. The before half of every case is the same host
called with `caret=()`, which is the unchanged completion/hover path. Pass `--baseline-host` to
also cross-check that path against a pre-change copy of host.py.
"""

import argparse
import importlib.util
import json
import os
from pathlib import Path
import tempfile
from unittest.mock import patch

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

    def disk(project, scratch, buffer, caret, *, large=True, extra_bytes=True, prefix="", lookup="",
             extra_overlays=()):
        overlay = scratch / "buffer.kt"
        overlay.write_text(buffer)
        overlays = [overlay]
        for index, text in enumerate(extra_overlays):
            extra = scratch / f"overlay-{index}.kt"
            extra.write_text(text)
            overlays.append(extra)
        workspace = scratch / "snapshot"
        workspace.mkdir(exist_ok=True)
        kwargs = {"extra_bytes": extra_bytes}
        if "caret" in module.project_sources.__code__.co_varnames:
            kwargs["caret"] = caret
        if "lookup" in module.project_sources.__code__.co_varnames:
            kwargs["lookup"] = lookup
        result = module.project_sources(project, [], workspace, overlays, "", prefix, large, (), **kwargs)
        if len(result) == 2:
            # A pre-change host trusted whatever it selected: it never refused a jump.
            return (*result, True)
        return result

    return (getattr(module, "caret_names", lambda source, lookup: ()), select, disk)


def load_mirrored(path, scratch, name):
    # host.py derives ROOT from its own directory depth, so a copy needs the same layout.
    mirror = scratch / name / "binding/compiler-tools/editor-completion/host.py"
    mirror.parent.mkdir(parents=True)
    mirror.write_bytes(path.read_bytes())
    return load(mirror, name)


def full_header(module, content):
    """Whole-file declarations, on a host that predates the complete_names parameter."""
    if "complete_names" in module.source_header.__code__.co_varnames:
        return module.source_header(content, complete_names=True)
    return module.source_header(content)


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


def caret_range(text, call, name):
    """UTF-16 range of `name` inside the first occurrence of `call`, which must contain it."""
    begin, _ = utf16_range(text, call)
    start = begin + call.index(name)
    return start, start + len(name)


def overload_files(name, count, padding=0):
    """One applicable Any overload, unrelated class overloads, and the exact Int overload sorting last."""
    suffix = "/*" + " " * padding + "*/\n" if padding else ""
    files = [("BAny.kt", f"package {PACKAGE}\nfun {name}(x: Any) = 1\n" + suffix)]
    files += [(f"C{index:03}.kt", f"package {PACKAGE}\nclass Input{index}\nfun {name}(x: Input{index}) = {index}\n" + suffix)
              for index in range(count - 2)]
    files.append(("ZExact.kt", f"package {PACKAGE}\nfun {name}(x: Int) = 2\n" + suffix))
    return files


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

        def jump(project, directory, body, name, call=None, *, extra_overlays=()):
            """One jump request through the real scanner, caret on `name` inside its call."""
            call = call if call is not None else f"    {name}("
            directory.mkdir(parents=True, exist_ok=True)
            buffer = directory / "buffer.kt"
            buffer.write_text(body)
            begin, finish = caret_range(body, call, name)
            ranged = f"{begin}:{finish}"
            seed = caret_names(buffer, ranged)
            selected, complete, scope = disk(project, directory, body, seed, lookup=ranged,
                                             extra_overlays=extra_overlays)
            return selected, complete, scope, seed

        # Read a declaration beyond the bounded header, then rewrite the file in place
        # between prioritization and the full snapshot read.
        race_body = f"package {PACKAGE}\n// " + "x" * (host.SOURCE_HEADER_BYTES + 1) + f"\nfun {CARET_NAME}() = 295\n"
        race = write_project(scratch / "snapshot-race", [(CARET_FILE, race_body)])
        race_target = race / "scripts" / CARET_FILE
        race_source = active_text(0)
        stable, stable_complete, stable_scope, _ = jump(race, scratch / "snapshot-stable", race_source, CARET_NAME)
        check("snapshot_race", "unchanged_source_selected",
              f"res://scripts/{CARET_FILE}" in resources(stable) and stable_complete and stable_scope)
        original_stat = race_target.stat()
        prioritize = host.prioritize_sources

        def rewrite_after_ordering(*args, **kwargs):
            result = prioritize(*args, **kwargs)
            race_target.write_text(race_body.replace(" = 295", " = 296"))
            return result

        with patch.object(host, "prioritize_sources", side_effect=rewrite_after_ordering):
            rewritten, rewritten_complete, rewritten_scope, _ = jump(
                race, scratch / "snapshot-rewritten", race_source, CARET_NAME)
        changed_stat = race_target.stat()
        check("snapshot_race", "same_inode_and_length",
              (original_stat.st_ino, original_stat.st_size) == (changed_stat.st_ino, changed_stat.st_size))
        check("snapshot_race", "rewritten_source_refused",
              not rewritten and not rewritten_complete and not rewritten_scope)

        # Exact answers cannot claim completeness after an authorized root is omitted.
        if hasattr(host, "gradle_root_model_complete"):
            root_project = scratch / "external-root-project"
            root_project.mkdir()
            external = [scratch / f"external-root-{index}" for index in range(9)]
            children = [root / "sources" for root in external]
            for child in children:
                child.mkdir(parents=True)
            for option, described in (
                    ("EXTERNAL_SOURCE_ROOTS", []),
                    ("EXTERNAL_GRADLE_BASES", [str(child) for child in children])):
                model = host.GradleRoots(described, True)
                for count in (8, 9):
                    env = {
                        "GODOT_KOTLIN_COMPLETION_EXTERNAL_PROJECT": str(root_project),
                        "GODOT_KOTLIN_COMPLETION_" + option: os.pathsep.join(map(str, external[:count])),
                    }
                    coverage = []
                    roots = host.authorized_external_roots(root_project, env, coverage=coverage, root_model=model)
                    check("external_root_budget", f"{option}_{count}_selected", len(roots) == 8)
                    check("external_root_budget", f"{option}_{count}_complete",
                          host.gradle_root_model_complete(root_project, env, model) == (count == 8)
                          and coverage == ([False] if count == 9 else []))
                env["GODOT_KOTLIN_COMPLETION_EXTERNAL_PROJECT"] = str(scratch)
                check("external_root_budget", f"{option}_other_project_ignored",
                      not host.authorized_external_roots(root_project, env, root_model=model))
        else:
            check("external_root_budget", "covered", False)

        # Files omitted by the compiler budget still participate in the delivery-time scope check.
        if not hasattr(host, "verified_source_census"):
            check("scope_census", "verified_at_delivery", False)
        else:
            scope_project = write_project(scratch / "scope-census", [
                (f"A{index:03}.kt", f"package {PACKAGE}\nfun filler{index:03}() = {index}\n")
                for index in range(256)
            ] + [("ZClosed.kt", f"package {PACKAGE}\nfun closed() = 1\n")])
            scope_buffer = scratch / "scope-buffer.kt"
            scope_buffer.write_text(f"package {PACKAGE}\nfun inspect() = 0\n")
            scope_scratch = scratch / "scope-snapshot"
            scope_scratch.mkdir()
            scope_model = host.gradle_root_model(scope_project)
            scope_roots = [(scope_project / "scripts", "res://")]
            scope_proof = []
            scoped, _, _ = host.project_sources(
                scope_project, [], scope_scratch, [scope_buffer], root_model=scope_model, scope_proof=scope_proof)
            omitted = scope_project / "scripts" / "ZClosed.kt"
            check("scope_census", "omitted_by_file_budget",
                  len(scoped) == 256 and "res://scripts/ZClosed.kt" not in resources(scoped))
            check("scope_census", "unchanged_verifies",
                  scope_proof == [host.verified_source_census(scope_project, scope_roots, scope_model, scope_buffer)])
            original_metadata = omitted.stat()
            omitted.write_text(omitted.read_text().replace(" = 1", " = 2"))
            os.utime(omitted, ns=(original_metadata.st_atime_ns, original_metadata.st_mtime_ns))
            current_metadata = omitted.stat()
            check("scope_census", "omitted_edit_detected_with_same_size_and_mtime",
                  (original_metadata.st_size, original_metadata.st_mtime_ns) ==
                  (current_metadata.st_size, current_metadata.st_mtime_ns) and
                  scope_proof != [host.verified_source_census(scope_project, scope_roots, scope_model, scope_buffer)])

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
        before_selected, before_complete, before_scope = disk(project, scratch / "disk-files", text, (), lookup=lookup)
        after_selected, after_complete, after_scope = disk(project, scratch / "disk-files", text, seed, lookup=lookup)
        caret_resource = f"res://scripts/{CARET_FILE}"
        check("disk_file_budget", "before_drops_caret", caret_resource not in resources(before_selected))
        check("disk_file_budget", "after_selects_caret", caret_resource in resources(after_selected))
        check("disk_file_budget", "after_snapshots_caret_first",
              after_selected.get(scratch / "disk-files/snapshot/indexed-0.kt", ("", ""))[0] == caret_resource)
        check("disk_file_budget", "before_honours_file_limit", len(before_selected) == limit, len(before_selected))
        check("disk_file_budget", "after_honours_file_limit", len(after_selected) == limit, len(after_selected))
        check("disk_file_budget", "before_marks_incomplete", before_complete is False)
        check("disk_file_budget", "after_marks_incomplete", after_complete is False)
        # The review's rule: a dropped corpus may only answer a jump when the call's own closure is provable.
        check("disk_file_budget", "before_refuses_jump", before_scope is False)
        check("disk_file_budget", "after_proves_jump", after_scope is True)
        cases["disk_file_budget"].update(before_files=len(before_selected), after_files=len(after_selected),
                                         before_jump_scope=before_scope, after_jump_scope=after_scope)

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
        before_bytes, before_byte_complete, before_byte_scope = disk(
            byte_project, scratch / "disk-bytes", byte_text, (), lookup=f"{byte_start}:{byte_end}")
        after_bytes, after_byte_complete, after_byte_scope = disk(
            byte_project, scratch / "disk-bytes", byte_text, byte_seed, lookup=f"{byte_start}:{byte_end}")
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
        # Without a seed the proof has no caret name to reason about, so it refuses. With one, the excluded
        # 192 KiB file is read in full and nothing it declares is reachable, so the jump stays provable.
        check("disk_byte_budget", "before_refuses_jump", before_byte_scope is False)
        check("disk_byte_budget", "after_proves_jump", after_byte_scope is True)
        cases["disk_byte_budget"].update(before_files=len(before_bytes), after_files=len(after_bytes),
                                         allowance=12 * 1024 * 1024,
                                         before_jump_scope=before_byte_scope, after_jump_scope=after_byte_scope)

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
        small_start, small_end = utf16_range(small_text, CARET_NAME)
        small_lookup = f"{small_start}:{small_end}"
        small_disk_before, small_complete_before, small_scope_before = disk(
            small_project, scratch / "disk-small", small_text, (), large=False, extra_bytes=False, lookup=small_lookup)
        small_disk_after, small_complete_after, small_scope_after = disk(
            small_project, scratch / "disk-small", small_text, seed, large=False, extra_bytes=False, lookup=small_lookup)
        check("fitting_graph", "same_disk_resources",
              resources(small_disk_before) == resources(small_disk_after))
        check("fitting_graph", "disk_stays_complete", small_complete_before is True and small_complete_after is True)
        check("fitting_graph", "whole_corpus_proves_jump", small_scope_before is True and small_scope_after is True)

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

        # 11. The review's mis-jump: an applicable Any overload, unrelated class overloads, and the
        # exact Int overload sorting last. Both sides of the file budget, through the real scanner.
        pick = "p5295ReviewPick"
        exact, wrong = "res://scripts/ZExact.kt", "res://scripts/BAny.kt"
        inspect_body = f"package {PACKAGE}\nfun inspect() {{\n    {pick}(1)\n}}\n"
        for count, label, proven in ((768, "within", True), (769, "over", False)):
            case = f"overload_file_budget_{label}"
            directory = scratch / f"overload-files-{label}"
            overload_project = write_project(directory, overload_files(pick, count))
            selected, complete, scope, seeded = jump(overload_project, directory, inspect_body, pick)
            check(case, "seed_names_call", seeded == (pick,), seeded)
            check(case, "jump_scope", scope is proven, scope)
            check(case, "exact_overload_selected", (exact in resources(selected)) is proven)
            check(case, "applicable_any_overload_selected", wrong in resources(selected))
            check(case, "file_budget_respected", len(selected) == min(count, limit), len(selected))
            check(case, "completeness_flag", complete is (count <= limit), complete)
            cases[case].update(candidates=count, selected=len(selected), jump_scope=scope)

        # 12. The same overload set at the 12 MiB byte tier: seven ~1.6 MB candidates fit, eight do not.
        for count, label, proven in ((7, "within", True), (8, "over", False)):
            case = f"overload_byte_budget_{label}"
            directory = scratch / f"overload-bytes-{label}"
            overload_project = write_project(directory, overload_files(pick, count, padding=1_600_000))
            selected, complete, scope, seeded = jump(overload_project, directory, inspect_body, pick)
            spent = sum(path.stat().st_size for path in selected)
            check(case, "jump_scope", scope is proven, scope)
            check(case, "exact_overload_selected", (exact in resources(selected)) is proven)
            check(case, "applicable_any_overload_selected", wrong in resources(selected))
            check(case, "byte_budget_respected", spent <= 12 * 1024 * 1024, spent)
            check(case, "completeness_flag", complete is (count <= 7), complete)
            cases[case].update(candidates=count, selected=len(selected), bytes=spent, jump_scope=scope)

        # 13. An over-budget closure stays provable while the call's own type dependencies are present,
        # and refuses when the argument's declaration is the file the budget dropped.
        for argument, label, proven in (("dep000()", "present", True), ("dep899()", "dropped", False)):
            case = f"argument_type_closure_{label}"
            directory = scratch / f"argument-{label}"
            body = text.replace(f"    {CARET_NAME}()", f"    {CARET_NAME}({argument})")
            selected, complete, scope, seeded = jump(project, directory, body, CARET_NAME)
            check(case, "seed_names_call", seeded == (CARET_NAME,), seeded)
            check(case, "caret_declaration_selected", caret_resource in resources(selected))
            check(case, "jump_scope", scope is proven, scope)
            check(case, "file_budget_respected", len(selected) == limit, len(selected))
            cases[case].update(argument=argument, jump_scope=scope)

        # 14. A local's own declaration carries the argument's type, so it belongs to the closure too.
        for initialiser, label, proven in (("dep000()", "present", True), ("dep899()", "dropped", False),
                                           ("\n        dep899()", "multiline", False)):
            case = f"local_type_closure_{label}"
            directory = scratch / f"local-{label}"
            body = text.replace(f"    {CARET_NAME}()",
                                f"    val subject = {initialiser}\n    {CARET_NAME}(subject)")
            selected, complete, scope, seeded = jump(project, directory, body, CARET_NAME)
            check(case, "jump_scope", scope is proven, scope)
            check(case, "caret_declaration_selected", caret_resource in resources(selected))
            cases[case].update(initialiser=initialiser.replace("\n", "\\n"), jump_scope=scope)

        # 15. An enclosing function's parameter type decides the overload just as an argument does.
        type_files = list(files)
        for index in (0, 899):
            name, body = type_files[index]
            type_files[index] = (name, body.replace(f"fun dep{index:03}()",
                                                    f"class Input{index:03}\nfun dep{index:03}()"))
        type_project = write_project(scratch / "parameter-types", type_files)
        for index, label, proven in ((0, "present", True), (899, "dropped", False)):
            case = f"parameter_type_closure_{label}"
            directory = scratch / f"parameter-{label}"
            body = text.replace("fun active() {", f"fun active(subject: Input{index:03}) {{")
            body = body.replace(f"    {CARET_NAME}()", f"    {CARET_NAME}(subject)")
            selected, complete, scope, seeded = jump(type_project, directory, body, CARET_NAME)
            check(case, "jump_scope", scope is proven, scope)
            cases[case].update(parameter=f"Input{index:03}", jump_scope=scope)

        # 16. An alias renames the declaration and a qualifier can name an expression: neither is
        # provable by name. A plain import of the same declaration still proves.
        imported = text.replace(f"package {PACKAGE}\n", f"package {PACKAGE}\nimport {PACKAGE}.{CARET_NAME}\n", 1)
        aliased = imported.replace(f"import {PACKAGE}.{CARET_NAME}\n",
                                   f"import {PACKAGE}.{CARET_NAME} as renamed\n")
        aliased = aliased.replace(f"    {CARET_NAME}()", "    renamed()")
        qualified = text.replace(f"    {CARET_NAME}()", f"    {PACKAGE}.{CARET_NAME}()")
        for body, name, call, label, proven, caret_in in (
                (imported, CARET_NAME, None, "plain_import", True, True),
                (aliased, "renamed", None, "import_alias", False, False),
                (qualified, CARET_NAME, f"    {PACKAGE}.{CARET_NAME}(", "qualified_name", False, True)):
            case = f"alias_and_qualified_{label}"
            directory = scratch / f"alias-{label}"
            selected, complete, scope, seeded = jump(project, directory, body, name, call)
            check(case, "seed_names_call", seeded == (name,), seeded)
            check(case, "jump_scope", scope is proven, scope)
            check(case, "caret_declaration_selected", (caret_resource in resources(selected)) is caret_in)
            check(case, "file_budget_respected", len(selected) == limit, len(selected))
            cases[case].update(jump_scope=scope)

        # 17. Declaration shapes this reader cannot model refuse instead of trusting a unique candidate.
        property_files = files[:-1] + [(CARET_FILE, f"package {PACKAGE}\nval {CARET_NAME} = 1\n")]
        property_project = write_project(scratch / "shape-property", property_files)
        selected, complete, scope, seeded = jump(property_project, scratch / "shape-property", text, CARET_NAME)
        check("unknown_shape", "property_candidate_refuses", scope is False, scope)
        check("unknown_shape", "property_candidate_still_selected", caret_resource in resources(selected))
        for label, replacement in (
                ("with_receiver", f"    with(helper) {{\n        {CARET_NAME}()\n    }}"),
                ("run_block", f"    run {{\n        {CARET_NAME}()\n    }}"),
                ("lambda_value", f"    val action = {{\n        {CARET_NAME}()\n    }}")):
            directory = scratch / f"shape-{label}"
            body = text.replace(f"    {CARET_NAME}()", replacement)
            selected, complete, scope, seeded = jump(project, directory, body, CARET_NAME,
                                                     f"        {CARET_NAME}(")
            check("unknown_shape", f"{label}_refuses", scope is False, scope)
        expression = text.replace("fun active() {", "fun active() = run {")
        selected, complete, scope, seeded = jump(project, scratch / "shape-expression", expression, CARET_NAME)
        check("unknown_shape", "expression_body_refuses", scope is False, scope)
        selected, complete, scope, seeded = jump(project, scratch / "shape-control", text, CARET_NAME)
        check("unknown_shape", "plain_function_proves", scope is True, scope)

        # A multi-word escaped infix declaration in another indexed file must not
        # make every ordinary caret unprovable. Its complete spelling still
        # participates in the dependency graph.
        quote_source = project / "scripts" / "ZQuotedInfix.kt"
        for label, extra, proven in (
                ("supported", f"package {PACKAGE}\nprivate infix fun Int.`with fun offset`(right: Int) = right\n"
                              "fun complex() = 1 `with fun offset` 2\n", True),
                ("unsupported_name", f"package {PACKAGE}\nfun `oneWord`() = 1\n", False),
                ("unsupported_directive", f"package {PACKAGE}\nimport test.other.`with offset`\n", False),
                ("directive_after_separator", f"package {PACKAGE}; import test.other.`with offset`\n", False),
                ("wrapped_directive", f"package {PACKAGE}\nimport test.other.\n    `with offset`\n", False)):
            quote_source.write_text(extra)
            selected, complete, scope, _ = jump(project, scratch / f"quoted-{label}", text, CARET_NAME)
            check("quoted_index_scope", f"{label}_scope", scope is proven, scope)
            check("quoted_index_scope", f"{label}_candidate_retained", caret_resource in resources(selected))
        quote_source.unlink()
        quote_header = full_header(host, (f"package {PACKAGE}\n"
                                         "fun `with fun offset`() = 1\n"
                                         "fun other() = model.`with fun offset`()\n").encode())
        check("quoted_index_scope", "name_is_one_token", "`with fun offset`" in quote_header.names)
        check("quoted_index_scope", "reference_is_one_token",
              "`with fun offset`" in quote_header.references and "offset" not in quote_header.references)
        check("quoted_index_scope", "qualified_reference_keeps_name",
              ("model", "`with fun offset`") in quote_header.qualified)

        # An ordinary caret can depend on the complete spelling in an active
        # parameter and a local binding. Cutting that file still refuses.
        active_quote = (active_text(0).replace("fun active() {", "fun active(x: `Quoted fun Input`) {")
                        .replace(f"    {CARET_NAME}()",
                                 f"    val `val input`: `Quoted fun Input` = x\n    {CARET_NAME}(`val input`)"))
        quoted_project = write_project(scratch / "quoted-active-project", [
            (f"A{index:03}.kt", f"package {PACKAGE}\nval filler{index:03} = {index}\n")
            for index in range(770)
        ] + [(CARET_FILE, f"package {PACKAGE}\nfun {CARET_NAME}(x: `Quoted fun Input`) = 295\n")])
        quoted_type = quoted_project / "scripts" / "ZZZZQuotedType.kt"
        for label, padding, body, proven in (
                ("present", "", active_quote, True),
                ("unsupported", "", active_quote.replace("`val input`", "`valInput`"), False),
                ("omitted", "/*" + " " * 16_384 + "*/\n", active_quote, False)):
            quoted_type.write_text(f"package {PACKAGE}\n{padding}class `Quoted fun Input`\n")
            selected, _, scope, _ = jump(quoted_project, scratch / f"quoted-active-{label}", body, CARET_NAME)
            check("quoted_active_scope", f"{label}_proof", scope is proven, scope)
            check("quoted_active_scope", f"{label}_candidate_retained", caret_resource in resources(selected))
            check("quoted_active_scope", f"{label}_quoted_type_available",
                  ("res://scripts/ZZZZQuotedType.kt" in resources(selected)) is (label != "omitted"))

        # 18. An unsaved buffer reaches the compiler whole, so it can be proven; an unreadable one cannot.
        for label, overlays, proven in (("declaring", (f"package {PACKAGE}\nfun {CARET_NAME}() = 7\n",), True),
                                        ("property", (f"package {PACKAGE}\nval {CARET_NAME} = 7\n",), False),
                                        ("none", (), True)):
            case = f"unsaved_overlay_{label}"
            directory = scratch / f"overlay-{label}"
            selected, complete, scope, seeded = jump(project, directory, text, CARET_NAME,
                                                     extra_overlays=overlays)
            check(case, "jump_scope", scope is proven, scope)
            check(case, "caret_declaration_selected", caret_resource in resources(selected))
            check(case, "file_budget_respected", len(selected) == limit, len(selected))
            cases[case].update(overlays=len(overlays), jump_scope=scope)

        # 19. Ambiguity and invisibility stay with K2: a provable corpus is still offered, and the host
        # neither picks a winner nor filters a private declaration.
        ambiguous_files = [(f"A{index:03}.kt", f"package {PACKAGE}\nfun dep{index:03}() = {index}\n")
                           for index in range(900)]
        ambiguous_files += [("Left.kt", f"package test.left\nfun {CARET_NAME}() = 1\n"),
                            ("Right.kt", f"package test.right\nfun {CARET_NAME}() = 2\n"),
                            (CARET_FILE, f"package test.unrelated\nfun {CARET_NAME}() = 3\n")]
        ambiguous_project = write_project(scratch / "disk-ambiguous", ambiguous_files)
        ambiguous_body = active_text(900, imports=(f"test.left.{CARET_NAME}", f"test.right.{CARET_NAME}"))
        selected, complete, scope, seeded = jump(ambiguous_project, scratch / "disk-ambiguous",
                                                 ambiguous_body, CARET_NAME)
        check("ambiguity_and_visibility", "both_candidates_proven", scope is True, scope)
        check("ambiguity_and_visibility", "both_candidates_selected",
              {"res://scripts/Left.kt", "res://scripts/Right.kt"} <= resources(selected))
        check("ambiguity_and_visibility", "unimported_declaration_dropped",
              caret_resource not in resources(selected))
        private_files = files[:-1] + [(CARET_FILE, f"package {PACKAGE}\nprivate fun {CARET_NAME}() = 295\n")]
        private_project = write_project(scratch / "disk-private", private_files)
        selected, complete, scope, seeded = jump(private_project, scratch / "disk-private", text, CARET_NAME)
        check("ambiguity_and_visibility", "private_candidate_proven", scope is True, scope)
        check("ambiguity_and_visibility", "private_candidate_selected", caret_resource in resources(selected))

        # 20. A declaration past the 16 KiB header still decides the call. The better overload hides behind
        # a full byte budget, so only a complete read of the excluded file can refuse the wrong winner.
        def padded(body):
            return body + "// " + "x" * (block - len(body) - 4) + "\n"

        def late_body(declaration):
            head = f"package {PACKAGE}\n"
            return head + "// " + "x" * (block - len(head) - len(declaration) - 4) + "\n" + declaration

        for label, hidden, proven in (("excluded", True, False), ("headered", False, True)):
            case = f"late_excluded_overload_{label}"
            directory = scratch / f"late-overload-{label}"
            declaration = f"fun {pick}(x: Int) = 1\n"
            late_files = [(f"B{index:02}.kt", padded(f"package {PACKAGE}\nfun big{index:02}() = {index}\n"))
                          for index in range(64)]
            late_files.append(("ZExact.kt", f"package {PACKAGE}\nfun {pick}(x: Any) = 295\n"))
            late_files.append(("ZLate.kt", late_body(declaration) if hidden
                               else f"package {PACKAGE}\n{declaration}"))
            late_project = write_project(directory, late_files)
            calls = "\n".join(f"    big{index:02}()" for index in range(64))
            late_body_text = f"package {PACKAGE}\nfun inspect() {{\n{calls}\n    {pick}(1)\n}}\n"
            selected, complete, scope, seeded = jump(late_project, directory, late_body_text, pick)
            late_path = late_project / "scripts" / "ZLate.kt"
            check(case, "seed_names_call", seeded == (pick,), seeded)
            check(case, "jump_scope", scope is proven, scope)
            check(case, "applicable_any_overload_selected", "res://scripts/ZExact.kt" in resources(selected))
            check(case, "better_overload_excluded",
                  ("res://scripts/ZLate.kt" not in resources(selected)) is hidden)
            check(case, "header_hides_declaration",
                  (host.source_header(late_path.read_bytes()).names == set()) is hidden)
            check(case, "byte_budget_respected",
                  sum(path.stat().st_size for path in selected) <= 12 * 1024 * 1024)
            cases[case].update(declaration_past_header=hidden, jump_scope=scope)

        # 21. The proof's own read allowance. Excluded source it can still enumerate stays provable; an
        # allowance that runs out refuses instead of assuming the unread declarations are absent.
        for count, label, proven in ((100, "within", True), (150, "over", False)):
            case = f"proof_read_allowance_{label}"
            directory = scratch / f"proof-read-{label}"
            allowance_files = [(f"B{index:03}.kt", padded(f"package {PACKAGE}\nfun big{index:03}() = {index}\n"))
                               for index in range(count)]
            allowance_files.append(("ZExact.kt", f"package {PACKAGE}\nfun {pick}(x: Int) = 295\n"))
            allowance_project = write_project(directory, allowance_files)
            calls = "\n".join(f"    big{index:03}()" for index in range(count))
            allowance_body = f"package {PACKAGE}\nfun inspect() {{\n{calls}\n    {pick}(1)\n}}\n"
            selected, complete, scope, seeded = jump(allowance_project, directory, allowance_body, pick)
            excluded = [name for name, _ in allowance_files
                        if f"res://scripts/{name}" not in resources(selected)]
            excluded_bytes = sum((allowance_project / "scripts" / name).stat().st_size for name in excluded)
            check(case, "jump_scope", scope is proven, scope)
            check(case, "caret_declaration_selected", "res://scripts/ZExact.kt" in resources(selected))
            check(case, "byte_budget_respected",
                  sum(path.stat().st_size for path in selected) <= 12 * 1024 * 1024)
            check(case, "excluded_bytes_cross_allowance",
                  (excluded_bytes > 16 * 1024 * 1024) is (not proven), excluded_bytes)
            cases[case].update(files=count, excluded=len(excluded), excluded_bytes=excluded_bytes,
                               jump_scope=scope)

        # 22. The relevance filter is not a budget drop. Past 256 indexed files the selection keeps only
        # prioritized files and packages visible at the call, so a large project of unrelated packages
        # loses files while every budget still holds. Member and qualified jumps must survive that: the
        # filter never drops a package the call can see, and refusing here costs the whole host deadline.
        relevance_files = [("Target.kt", f"package {PACKAGE}\nclass Subject {{ fun pick(x: Int) = 2 }}\n"
                                         "fun makeSubject() = Subject()\n")]
        relevance_files += [(f"Unrelated{index:03}.kt", f"package other.pkg{index}\nfun unrelated{index}() = {index}\n")
                            for index in range(398)]
        relevance_project = write_project(scratch / "relevance", relevance_files)
        member_body = (f"package {PACKAGE}\nfun inspect() {{\n    val subject = makeSubject()\n"
                       "    subject.pick(1)\n}\n")
        qualified_body = f"package {PACKAGE}\nfun inspect() {{\n    {PACKAGE}.makeSubject()\n}}\n"
        for label, body, name, call in (("plain", f"package {PACKAGE}\nfun inspect() {{\n    makeSubject()\n}}\n",
                                         "makeSubject", "    makeSubject("),
                                        ("member", member_body, "pick", "    subject.pick("),
                                        ("qualified", qualified_body, "makeSubject", f"    {PACKAGE}.makeSubject(")):
            case = f"relevance_filter_{label}"
            directory = scratch / f"relevance-{label}"
            selected, complete, scope, seeded = jump(relevance_project, directory, body, name, call)
            check(case, "seed_names_call", seeded == (name,), seeded)
            check(case, "jump_scope", scope is True, scope)
            check(case, "target_selected", "res://scripts/Target.kt" in resources(selected))
            check(case, "unrelated_files_filtered", len(selected) < len(relevance_files), len(selected))
            check(case, "file_budget_respected", len(selected) <= 768, len(selected))
            check(case, "byte_budget_respected",
                  sum(path.stat().st_size for path in selected) <= 12 * 1024 * 1024)
            cases[case].update(disk_files=len(relevance_files), selected=len(selected),
                               completeness_flag=complete, jump_scope=scope)

        # 23. A member call on a local val is provable through the receiver's own closure, which is how the
        # 34-file chain jump survives an over-budget package. A receiver closure that itself exceeds the
        # budget, and every qualifier this reader cannot resolve to a declaration, still refuse.
        chain_files = [(f"Chain{index:02}.kt", f"package {PACKAGE}\nfun chain{index:02}() = chain{index + 1:02}()\n")
                       for index in range(9)]
        chain_files.append(("Leaf.kt", f"package {PACKAGE}\nfun chain09() = Leaf()\n"
                                       "class Leaf { fun memberPick() = 1 }\n"))
        chain_files += [(f"Filler{index:03}.kt", f"package {PACKAGE}\nfun filler{index:03}() = {index}\n")
                        for index in range(800)]
        member_body = (f"package {PACKAGE}\nfun inspect() {{\n    val chosen = chain00()\n"
                       "    chosen.memberPick()\n}\n")
        parameter_body = (f"package {PACKAGE}\nfun inspect(count: Int, chosen: Leaf?,) {{\n"
                          "    chosen?.memberPick()\n}\n")
        guarded_parameter = parameter_body.replace("    chosen?.memberPick()",
            "    if (chosen is Leaf) { chosen.memberPick() }")
        guarded_local = member_body.replace("    chosen.memberPick()",
            "    if (chosen is Leaf) { chosen.memberPick() }")
        early_parameter = guarded_parameter.replace(
            "if (chosen is Leaf) { chosen.memberPick() }", "if (chosen !is Leaf) { return }\n    chosen.memberPick()")
        early_local = guarded_local.replace(
            "if (chosen is Leaf) { chosen.memberPick() }", "if (chosen !is Leaf) { return; }\n    chosen.memberPick()")
        guard_else = guarded_parameter.replace(
            "if (chosen is Leaf) { chosen.memberPick() }", "if (chosen !is Leaf) { chosen.toString() } else { chosen.memberPick() }")
        guard_throw = early_local.replace("return;", 'throw IllegalArgumentException("wrong receiver")')
        guard_value = early_parameter.replace(") {\n", "): Int {\n", 1).replace("return }", "return 0 }")
        # A receiver closure that outruns the file and depth budgets loses its far links, so the
        # receiver's own type is no longer provably in the corpus.
        long_chain = [(f"Chain{index:03}.kt", f"package {PACKAGE}\nfun chain{index:03}() = chain{index + 1:03}()\n")
                      for index in range(800)]
        long_chain.append(("Leaf.kt", f"package {PACKAGE}\nfun chain800() = Leaf()\n"
                                      "class Leaf { fun memberPick() = 1 }\n"))
        long_body = (f"package {PACKAGE}\nfun inspect() {{\n    val chosen = chain000()\n"
                     "    chosen.memberPick()\n}\n")
        generic_files = [(name, text + "class GenericLeaf<T> { fun memberPick() = 2 }\n"
                          if name == "Leaf.kt" else text) for name, text in chain_files]
        where_body = (f"package {PACKAGE}\nfun <T> inspect(chosen: T?): List<Int> "
                      "where T : GenericLeaf<Map<String, List<Int>?>> {\n"
                      "    chosen?.memberPick()\n    return emptyList()\n}\n")
        for label, base, body, name, call, proven in (
                ("present", chain_files, member_body, "memberPick", "    chosen.memberPick(", True),
                ("closure_dropped", long_chain, long_body, "memberPick", "    chosen.memberPick(", False),
                ("dotted", chain_files, f"package {PACKAGE}\nfun inspect() {{\n    {PACKAGE}.chain00()\n}}\n",
                 "chain00", f"    {PACKAGE}.chain00(", False),
                ("safe", chain_files, member_body.replace("chosen.memberPick", "chosen?.memberPick"),
                 "memberPick", "    chosen?.memberPick(", True),
                ("safe_named_initializer", chain_files, member_body.replace(
                    "fun inspect()", "fun inspect(seed: Leaf?)").replace(
                    "chosen = chain00()", "chosen = seed").replace("chosen.memberPick", "chosen?.memberPick"),
                 "memberPick", "    chosen?.memberPick(", True),
                ("safe_parameter", chain_files, parameter_body, "memberPick", "    chosen?.memberPick(", True),
                ("plain_parameter", chain_files, parameter_body.replace("Leaf?", "Leaf").replace(
                    "chosen?.memberPick", "chosen.memberPick"), "memberPick", "    chosen.memberPick(", True),
                ("guard_else", chain_files, guard_else,
                 "memberPick", " chosen.memberPick(", True),
                ("guard_throw", chain_files, guard_throw,
                 "memberPick", "    chosen.memberPick(", True),
                ("guard_value", chain_files, guard_value,
                 "memberPick", "    chosen.memberPick(", True),
                ("guard_else_nested", chain_files, guard_else.replace(
                    "{ chosen.toString() }", "{ run { chosen.toString() } }"),
                 "memberPick", " chosen.memberPick(", False),
                ("guard_else_closed", chain_files, guard_else.replace(
                    "{ chosen.memberPick() }", "{ chosen.toString() }\n    chosen.memberPick()"),
                 "memberPick", "    chosen.memberPick(", False),
                ("guard_throw_interpolated", chain_files, guard_throw.replace("wrong receiver", "$chosen"),
                 "memberPick", "    chosen.memberPick(", False),
                ("early_parameter", chain_files, early_parameter,
                 "memberPick", "    chosen.memberPick(", True),
                ("early_local", chain_files, early_local,
                 "memberPick", "    chosen.memberPick(", True),
                ("early_nonterminating", chain_files, early_parameter.replace("{ return }", "{ chosen.toString() }"),
                 "memberPick", "    chosen.memberPick(", False),
                ("early_labelled", chain_files, early_parameter.replace("return }", "return@inspect }"),
                 "memberPick", "    chosen.memberPick(", False),
                ("early_shadowed", chain_files, early_parameter.replace(
                    "    chosen.memberPick()", "    val chosen = chain00()\n    chosen.memberPick()"),
                 "memberPick", "    chosen.memberPick(", False),
                ("early_masked_value", chain_files, early_parameter.replace('return }', 'return "$chosen" }'),
                 "memberPick", "    chosen.memberPick(", False),
                ("early_type_dropped", [*chain_files, ("ZLate.kt", f"package {PACKAGE}\n/*" +
                    " " * 16_384 + "*/\ntypealias NarrowReceiver = Leaf\n")],
                 early_parameter.replace("chosen !is Leaf", "chosen !is NarrowReceiver"),
                 "memberPick", "    chosen.memberPick(", False),
                ("guarded_parameter", chain_files, guarded_parameter,
                 "memberPick", " chosen.memberPick(", True),
                ("guarded_local", chain_files, guarded_local,
                 "memberPick", " chosen.memberPick(", True),
                ("guarded_mutable", chain_files, guarded_local.replace("val chosen", "var chosen"),
                 "memberPick", " chosen.memberPick(", False),
                ("guarded_other", chain_files, guarded_parameter.replace("chosen is Leaf", "other is Leaf"),
                 "memberPick", " chosen.memberPick(", False),
                ("guarded_compound", chain_files, guarded_parameter.replace("chosen is Leaf", "chosen is Leaf && true"),
                 "memberPick", " chosen.memberPick(", False),
                ("guarded_closed", chain_files, guarded_local.replace(
                    "{ chosen.memberPick() }", "{ chosen.toString() }\n    chosen.memberPick()"),
                 "memberPick", "    chosen.memberPick(", False),
                ("guarded_type_dropped", [*chain_files, ("ZLate.kt", f"package {PACKAGE}\n/*" +
                    " " * 16_384 + "*/\ntypealias NarrowReceiver = Leaf\n")],
                 guarded_parameter.replace("chosen is Leaf", "chosen is NarrowReceiver"),
                 "memberPick", " chosen.memberPick(", False),
                ("parameter_default", chain_files, parameter_body.replace("Leaf?,", "Leaf? = null,"),
                 "memberPick", "    chosen?.memberPick(", True),
                ("parameter_quoted_defaults", chain_files, parameter_body.replace("count: Int,",
                    """label: String = "parcel, ) {;}", separator: Char = ',',"""),
                 "memberPick", "    chosen?.memberPick(", True),
                ("parameter_numeric_defaults", chain_files, parameter_body.replace("count: Int,",
                    "amount: Float = -.2e+3F, mask: UInt = 0xAB_CDu, flags: Long = 0b01_10L,"),
                 "memberPick", "    chosen?.memberPick(", True),
                ("parameter_applied_type", generic_files, parameter_body.replace("Leaf?,",
                    "GenericLeaf<Map<String, List<Int>?>>? = null,"),
                 "memberPick", "    chosen?.memberPick(", True),
                ("parameter_applied_type_projection", generic_files, parameter_body.replace("Leaf?,",
                    "GenericLeaf<Map<String, *>>?,"),
                 "memberPick", "    chosen?.memberPick(", True),
                ("parameter_applied_type_unclosed", generic_files, parameter_body.replace("Leaf?,",
                    "GenericLeaf<Map<String, List<Int>?,"),
                 "memberPick", "    chosen?.memberPick(", False),
                ("parameter_applied_type_dropped", [*generic_files, ("ZLateType.kt", f"package {PACKAGE}\n// " +
                    "x" * 16_384 + "\nclass ZLateType\n")], parameter_body.replace("Leaf?,",
                    "GenericLeaf<Map<String, List<ZLateType>>>?,"),
                 "memberPick", "    chosen?.memberPick(", False),
                ("parameter_where_applied", generic_files, where_body,
                 "memberPick", "    chosen?.memberPick(", True),
                ("parameter_where_bad_return", generic_files, where_body.replace(": List<Int> where", ": List<Int where"),
                 "memberPick", "    chosen?.memberPick(", False),
                ("parameter_where_foreign", generic_files, where_body.replace("where T :", "where U :"),
                 "memberPick", "    chosen?.memberPick(", False),
                ("parameter_where_dropped", [*generic_files, ("ZLateType.kt", f"package {PACKAGE}\n// " +
                    "x" * 16_384 + "\nclass ZLateType\n")], where_body.replace("List<Int>?", "List<ZLateType>?"),
                 "memberPick", "    chosen?.memberPick(", False),
                ("parameter_template_default", chain_files, parameter_body.replace("count: Int,",
                    """label: String = "parcel", message: String = "$label","""),
                 "memberPick", "    chosen?.memberPick(", False),
                ("parameter_concatenated_default", chain_files, parameter_body.replace("count: Int,",
                    """label: String = "par" + "cel","""),
                 "memberPick", "    chosen?.memberPick(", False),
                ("parameter_computed_default", chain_files, parameter_body.replace("Leaf?,", "Leaf? = chain00(),"),
                 "memberPick", "    chosen?.memberPick(", False),
                ("parameter_named_default", chain_files, parameter_body.replace("Leaf?,", "Leaf? = fallback,"),
                 "memberPick", "    chosen?.memberPick(", False),
                ("parameter_outer", chain_files, parameter_body.replace("    chosen?.memberPick()",
                    "    fun nested() { chosen?.memberPick() }"), "memberPick", " chosen?.memberPick(", False),
                ("parameter_type_test_dropped", [*chain_files, ("ZLate.kt", f"package {PACKAGE}\n/*" +
                    " " * 16_384 + "*/\ntypealias NarrowReceiver = Leaf\n")],
                 parameter_body.replace("    chosen?.memberPick", "    if (chosen is NarrowReceiver) chosen?.memberPick"),
                 "memberPick", " chosen?.memberPick(", False),
                ("safe_closure_dropped", long_chain, long_body.replace("chosen.memberPick", "chosen?.memberPick"),
                 "memberPick", "    chosen?.memberPick(", False),
                ("safe_mutable", chain_files, member_body.replace("val chosen", "var chosen").replace(
                    "chosen.memberPick", "chosen?.memberPick"), "memberPick", "    chosen?.memberPick(", False),
                ("safe_shadowed", chain_files, member_body.replace("chosen.memberPick", "chosen?.memberPick") +
                    "fun elsewhere() { val chosen = 1 }\n", "memberPick", "    chosen?.memberPick(", False),
                ("safe_chain", chain_files, member_body.replace("chosen.memberPick", "chosen?.next?.memberPick"),
                 "memberPick", "    chosen?.next?.memberPick(", False),
                ("safe_wrapped_chain", chain_files, member_body.replace(
                    "chosen.memberPick", "chosen?.\n        next?.memberPick"),
                 "memberPick", "        next?.memberPick(", False),
                ("safe_type_test_dropped", [*chain_files, ("ZLate.kt", f"package {PACKAGE}\n/*" +
                    " " * 16_384 + "*/\ntypealias NarrowReceiver = Leaf\n")],
                 member_body.replace("    chosen.memberPick", "    if (chosen is NarrowReceiver) chosen?.memberPick"),
                 "memberPick", " chosen?.memberPick(", False),
                ("expression", chain_files, f"package {PACKAGE}\nfun inspect() {{\n    chain00().memberPick()\n}}\n",
                 "memberPick", "    chain00().memberPick(", False),
                ("unknown", chain_files, f"package {PACKAGE}\nfun inspect() {{\n    absent.memberPick()\n}}\n",
                 "memberPick", "    absent.memberPick(", False)):
            case = f"member_receiver_{label}"
            directory = scratch / f"member-{label}"
            member_project = write_project(directory, base)
            selected, complete, scope, seeded = jump(member_project, directory, body, name, call)
            check(case, "seed_names_call", seeded == (name,), seeded)
            check(case, "jump_scope", scope is proven, scope)
            check(case, "file_budget_respected", len(selected) == 768, len(selected))
            check(case, "package_over_budget", len(base) > 768)
            if proven:
                if label in ("present", "safe", "guarded_local", "early_local", "guard_throw"):
                    check(case, "receiver_closure_selected",
                          all(f"res://scripts/Chain{index:02}.kt" in resources(selected) for index in range(9)))
                check(case, "leaf_selected", "res://scripts/Leaf.kt" in resources(selected))
            if label in ("parameter_applied_type_dropped", "parameter_where_dropped"):
                check(case, "type_argument_excluded", "res://scripts/ZLateType.kt" not in resources(selected))
            cases[case].update(files=len(base), selected=len(selected), jump_scope=scope)

        # 24. A type parameter list may wrap before the function name, and the review's Int overload does.
        # The reader has to see that candidate to seed it and to prove it present. Where it cannot
        # enumerate every `fun` in a file, "not recognized" may never stand in for "does not exist".
        multiline_body = f'package {PACKAGE}\nfun inspect() {{\n    {pick}(1, "text")\n}}\n'
        for label, style, anonymous, exact_selected, proven in (
                ("within_budget", "pair", False, True, True),
                ("over_budget", "review", False, False, False),
                ("enumerable_proves", "filler", False, True, True),
                ("unenumerable_refuses", "filler", True, True, False)):
            case = f"multiline_{label}"
            directory = scratch / f"multiline-{label}"
            multiline_files = [("AAny.kt", f"package {PACKAGE}\nfun <T> {pick}(x: Any, y: T) = 1\n")]
            if style == "review":
                multiline_files += [(f"C{index:03}.kt", f"package {PACKAGE}\nclass Input{index}\n"
                                                        f"fun {pick}(x: Input{index}, y: String) = {index}\n")
                                    for index in range(767)]
            elif style == "filler":
                multiline_files += [(f"C{index:03}.kt", f"package {PACKAGE}\nfun filler{index:03}() = {index}\n"
                                                        + ("val anonymous = fun(x: Int) = x\n"
                                                           if anonymous and index == 0 else ""))
                                    for index in range(767)]
            multiline_files.append(("ZExact.kt", f"package {PACKAGE}\nfun <T>\n{pick}(x: Int, y: T) = 2\n"))
            multiline_project = write_project(directory, multiline_files)
            buffer = directory / "buffer.kt"
            buffer.write_text(multiline_body)
            begin, finish = caret_range(multiline_body, f"    {pick}(", pick)
            ranged = f"{begin}:{finish}"
            seed = caret_names(buffer, ranged)
            selected, complete, scope = disk(multiline_project, directory, multiline_body, seed, lookup=ranged)
            exact = "res://scripts/ZExact.kt"
            wrapped = full_header(host, (multiline_project / "scripts" / "ZExact.kt").read_bytes())
            check(case, "wrapped_declaration_recognized", pick in wrapped.names, sorted(wrapped.names))
            check(case, "seed_names_call", seed == (pick,), seed)
            check(case, "jump_scope", scope is proven, scope)
            # The review's mis-jump in one line: a proved jump may never leave the Int overload out.
            check(case, "no_proof_without_exact", not (scope and exact not in resources(selected)), scope)
            check(case, "exact_overload_selected", (exact in resources(selected)) is exact_selected)
            check(case, "file_budget_respected", len(selected) <= 768, len(selected))
            check(case, "package_over_budget", (len(multiline_files) > 768) is not complete,
                  len(multiline_files))
            if anonymous:
                unreadable = full_header(host, (multiline_project / "scripts" / "C000.kt").read_bytes())
                check(case, "unenumerable_fun_flagged", getattr(unreadable, "unparsed_fun", False) is True)
            cases[case].update(files=len(multiline_files), selected=len(selected),
                               completeness_flag=complete, jump_scope=scope)

        # 25. An annotation carrying arguments inside a type parameter list is not the function's name.
        # The regex head stops at the first `(`, so it yields the annotation and still counts one name per
        # `fun`: only confirming each declaration individually tells a misread head from a real one.
        annotation = ("@Target(AnnotationTarget.TYPE_PARAMETER)\n"
                      "annotation class ReviewMark(val label: String)\n")
        for label, style, wrap, anonymous, exact_selected, proven in (
                ("within_multiline", "pair", True, False, True, True),
                ("within_singleline", "pair", False, False, True, True),
                ("over_multiline", "review", True, False, False, False),
                ("over_singleline", "review", False, False, False, False),
                ("enumerable_proves", "filler", True, False, True, True),
                ("unenumerable_refuses", "filler", True, True, True, False)):
            case = f"annotated_{label}"
            directory = scratch / f"annotated-{label}"
            head = 'fun <@ReviewMark("x") T>' + ("\n" if wrap else " ")
            annotated_files = [("AAny.kt", f"package {PACKAGE}\nfun <T> {pick}(x: Any, y: T) = 1\n")]
            if style == "review":
                annotated_files += [(f"C{index:03}.kt", f"package {PACKAGE}\nclass Input{index}\n"
                                                        f"fun {pick}(x: Input{index}, y: String) = {index}\n")
                                    for index in range(767)]
            elif style == "filler":
                annotated_files += [(f"C{index:03}.kt", f"package {PACKAGE}\nfun filler{index:03}() = {index}\n"
                                                        + ("val anonymous = fun(x: Int) = x\n"
                                                           if anonymous and index == 0 else ""))
                                    for index in range(767)]
            annotated_files.append(("ZExact.kt",
                                    f"package {PACKAGE}\n{annotation}{head}{pick}(x: Int, y: T) = 2\n"))
            annotated_project = write_project(directory, annotated_files)
            buffer = directory / "buffer.kt"
            buffer.write_text(multiline_body)
            begin, finish = caret_range(multiline_body, f"    {pick}(", pick)
            ranged = f"{begin}:{finish}"
            seed = caret_names(buffer, ranged)
            selected, complete, scope = disk(annotated_project, directory, multiline_body, seed, lookup=ranged)
            exact = "res://scripts/ZExact.kt"
            content = (annotated_project / "scripts" / "ZExact.kt").read_bytes()
            confirmed = full_header(host, content)
            check(case, "annotated_declaration_recognized", pick in confirmed.names, sorted(confirmed.names))
            check(case, "seed_names_call", seed == (pick,), seed)
            check(case, "jump_scope", scope is proven, scope)
            check(case, "no_proof_without_exact", not (scope and exact not in resources(selected)), scope)
            check(case, "exact_overload_selected", (exact in resources(selected)) is exact_selected)
            check(case, "file_budget_respected", len(selected) <= 768, len(selected))
            check(case, "package_over_budget", (len(annotated_files) > 768) is not complete,
                  len(annotated_files))
            # The signature is the candidate's own: a reader that named the annotation cannot produce it.
            candidates = getattr(host, "function_candidates", lambda text, symbol: None)
            check(case, "candidate_signature_confirmed", bool(candidates(content, pick)),
                  candidates(content, pick))
            masked = host.HIDDEN_TEXT.sub(" ", content.decode())
            # Property keywords now occupy group 2; this control isolates the legacy fun-name branch.
            heads = [match.group(3) for match in host.DECLARATION.finditer(masked) if match.group(3)]
            keyword = getattr(host, "FUN_KEYWORD", None)
            if keyword is not None:
                # Why a count cannot carry this proof: the misread head still matches one name per `fun`.
                check(case, "count_alone_would_pass", len(heads) == len(keyword.findall(masked)), heads)
                check(case, "regex_head_is_the_annotation", heads == ["ReviewMark"], heads)
            if anonymous:
                unreadable = full_header(host, (annotated_project / "scripts" / "C000.kt").read_bytes())
                check(case, "unenumerable_fun_flagged", getattr(unreadable, "unparsed_fun", False) is True)
            cases[case].update(files=len(annotated_files), selected=len(selected),
                               completeness_flag=complete, jump_scope=scope)

        # A qualified dependency outside the call's imports can decide which overload is valid.
        # The initial graph scan can miss the reference after its header or the declaration past
        # another file's header. The proof has full snapshots and must account for both.
        qualified_call = f"package {PACKAGE}\nfun inspect() {{\n    qualifiedPick(1)\n}}\n"
        gap = "/*" + " " * host.SOURCE_HEADER_BYTES + "*/\n"
        fillers = [(f"Filler{index:03}.kt", f"package {PACKAGE}\nval filler{index:03} = {index}\n")
                   for index in range(770)]
        for label, ref_prefix, dep_prefix, expected in (
                ("both_indexed", "", "", True),
                ("reference_after_header", gap, "", False),
                ("declaration_after_header", "", gap, False)):
            case = f"qualified_dependency_{label}"
            directory = scratch / case
            qualified_files = [
                ("AAny.kt", f"package {PACKAGE}\nfun qualifiedPick(value: Any) = 1\n"),
                ("BExact.kt", f"package {PACKAGE}\nfun qualifiedPick(value: Int) =\n"
                 + ref_prefix + "outside.types.makeValue()\n"),
                ("ZDependency.kt", "package outside.types\n" + dep_prefix + "fun makeValue() = 2\n"),
                *fillers,
            ]
            qualified_project = write_project(directory, qualified_files)
            selected, complete, scope, _ = jump(qualified_project, directory, qualified_call,
                                                 "qualifiedPick", "    qualifiedPick(")
            check(case, "incomplete", not complete)
            check(case, "overloads_selected", {"res://scripts/AAny.kt", "res://scripts/BExact.kt"}
                  <= resources(selected))
            check(case, "dependency_selected", ("res://scripts/ZDependency.kt" in resources(selected)) is expected)
            check(case, "jump_scope", scope is expected, scope)
            cases[case].update(selected=len(selected), jump_scope=scope)

        # The disk header may cut off declarations, but the compiler already receives each bounded
        # unsaved buffer in full. A long license must not hide its own package or imports from indexing.
        long_preamble = "/*" + " " * host.SOURCE_HEADER_BYTES + "*/\n"
        late_sources = [
            ("Exact.kt", "package late.imported\nfun lateTarget(value: Int) = 2\n"),
            ("Unseen.kt", "package late.unseen\nfun lateTarget(value: Int) = 3\n"),
        ] + [(f"Noise{index}.kt", f"package late.noise.p{index}\nval noise = {index}\n")
             for index in range(270)]
        late_project = write_project(scratch / "late-overlay-imports", late_sources)
        for label, body, overlays in (
                ("preamble", long_preamble + "package test.active\nimport late.imported.lateTarget\n"
                 "fun inspect() = lateTarget(1)\n", ()),
                ("import", "package test.active\n" + long_preamble + "import late.imported.lateTarget\n"
                 "fun inspect() = lateTarget(1)\n", ()),
                ("other_dirty_tab", "package test.active\nfun inspect() = fromTab()\n",
                 ("package test.active\n" + long_preamble + "import late.imported.lateTarget\n"
                  "fun fromTab() = lateTarget(1)\n",))):
            case_dir = scratch / f"late-overlay-{label}"
            case_dir.mkdir()
            selected, _, scope = disk(late_project, case_dir, body, "", extra_overlays=overlays)
            check("late_overlay_imports", f"{label}:dependent_file_selected",
                  "res://scripts/Exact.kt" in resources(selected))
            check("late_overlay_imports", f"{label}:unrelated_package_filtered",
                  "res://scripts/Unseen.kt" not in resources(selected))
            check("late_overlay_imports", f"{label}:retains_scope", scope)

        # An unsaved declaration is present but its on-disk dependencies may have
        # been dropped. An unrelated dirty tab does not belong to the call's proof.
        dirty_body = f"package {PACKAGE}\nfun inspect() {{\n    qualifiedPick(fromDirtyTab())\n}}\n"
        for label, late, argument, proven in (
                ("complete", False, "fromDirtyTab()", True),
                ("dropped", True, "fromDirtyTab()", False),
                ("unrelated", True, "1", True)):
            case = f"dirty_dependency_{label}"
            directory = scratch / case
            files = [
                ("AAny.kt", f"package {PACKAGE}\nfun qualifiedPick(value: Any) = 1\n"),
                ("BExact.kt", f"package {PACKAGE}\nfun qualifiedPick(value: Int) = 2\n"),
                ("ZDependency.kt", "package outside.types\n" + (gap if late else "") + "fun makeValue() = 2\n"),
                *fillers,
            ]
            project = write_project(directory, files)
            overlay = f"package {PACKAGE}\nfun fromDirtyTab(): Int = outside.types.makeValue()\n"
            body = dirty_body.replace("fromDirtyTab()", argument)
            selected, complete, scope, _ = jump(project, directory, body, "qualifiedPick", "    qualifiedPick(",
                                                 extra_overlays=(overlay,))
            check(case, "incomplete", not complete)
            check(case, "overloads_selected", {"res://scripts/AAny.kt", "res://scripts/BExact.kt"}
                  <= resources(selected))
            check(case, "dependency_selected", ("res://scripts/ZDependency.kt" in resources(selected)) is not late)
            check(case, "jump_scope", scope is proven, scope)
            cases[case].update(selected=len(selected), jump_scope=scope)

        # 26. Completion and hover keep the pre-change selection exactly.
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
            check("completion_unchanged", "baseline_has_no_jump_proof",
                  not hasattr(baseline, "jump_scope_proven"))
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