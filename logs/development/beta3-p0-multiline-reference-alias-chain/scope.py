import importlib.util
from pathlib import Path
import sys
import tempfile
import textwrap

repo = Path(sys.argv[1]).resolve()
expected_candidate = sys.argv[2] == "candidate"
spec = importlib.util.spec_from_file_location("host", repo / "binding/compiler-tools/editor-completion/host.py")
host = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = host
spec.loader.exec_module(host)
runner = (repo / "parity/editor_tooling.py").read_text()
start = runner.index("                elif mode in budget_references:\n")
end = runner.index("                elif mode ==", start + 1)
fixture = textwrap.dedent(runner[start:end]).removeprefix("el")
cases = (
    ("multiline_full_chain", "QualifiedChain<String>", "", "multiline", expected_candidate),
    ("qualified_same_file", "QualifiedChain<String>", "", "same-file", True),
    ("plain", "QualifiedPlain", "", "plain", True),
    ("private", "QualifiedPrivate<String>", "", "", False),
    ("omitted", "QualifiedLate<String>", "", "", False),
    ("absent", "QualifiedAbsent<String>", "", "", False),
    ("arity", "QualifiedChain<String, Int>", "", "", False),
    ("private_hop", "QualifiedChain<String>", "", "private-hop", False),
    ("absent_hop", "QualifiedChain<String>", "", "absent-hop", False),
    ("cycle", "QualifiedChain<String>", "", "cycle", False),
    ("ambiguous", "QualifiedChain<String>", "", "duplicate", False),
    ("shadow", "QualifiedChain<String>", "", "shadow", False),
    ("ordinary_import", "ExternalString<String>", "", "", True),
    ("renamed_import", "Selected<String>", " as Selected", "renamed-import", True),
    ("single_line_control", "QualifiedChain<String>", "", "single-line", True),
    ("multiline_private", "QualifiedPrivate<String>", "", "multiline", False),
    ("multiline_omitted", "QualifiedLate<String>", "", "multiline", False),
    ("multiline_absent", "QualifiedAbsent<String>", "", "multiline", False),
    ("unclosed", "QualifiedChain<String>", "", "unclosed", False),
    ("projection", "QualifiedChain<String>", "", "projection", False),
    ("extra_continuation", "QualifiedChain<String>", "", "extra-continuation", False),
    ("rhs_over_bound", "QualifiedChain<String>", "", "large-rhs", False),
    ("multiline_outer_only", "QualifiedChain<String>", "", "outer-only", expected_candidate),
    ("multiline_wrapper_only", "QualifiedChain<String>", "", "wrapper-only", expected_candidate),
    ("multiline_terminal_only", "QualifiedChain<String>", "", "terminal-only", expected_candidate),
)

for label, name, rename, variation, expected in cases:
    fixture_mode = ("kbudgetmultilinealiaschain" if variation in {
        "multiline", "unclosed", "projection", "extra-continuation", "large-rhs",
    } else "kbudgetqualifiedaliaschain")
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp).resolve()
        project = root / "project"
        sources = project / "scripts"
        sources.mkdir(parents=True)
        (sources / "chain_middle.kt").touch()
        exec(fixture, {"mode": fixture_mode, "budget_references": {fixture_mode}, "project": project})
        base_type = name.partition("<")[0] if not rename else "ExternalString"
        chain = sources / "QualifiedChain.kt"
        hop = sources / "QualifiedHop.kt"
        if variation == "private-hop":
            hop.write_text(hop.read_text().replace("typealias QualifiedHop", "private typealias QualifiedHop"))
        elif variation == "absent-hop":
            hop.unlink()
        elif variation == "cycle":
            hop.write_text("package proof.forward\ntypealias QualifiedHop<T> = proof.reference.QualifiedChain<T>\n")
        elif variation == "shadow":
            (sources / "Shadow.kt").write_text("package proof.reference\nobject proof\n")
        elif variation == "duplicate":
            (sources / "Duplicate.kt").write_text("package proof.forward\ntypealias QualifiedHop<T> = (T) -> Int\n")
        elif variation == "plain":
            chain.write_text("package proof.reference\ntypealias QualifiedPlain = proof.forward.PlainHop\n")
            (sources / "PlainHop.kt").write_text("package proof.forward\ntypealias PlainHop = (String) -> Int\n")
        elif variation == "unclosed":
            hop.write_text(hop.read_text().replace(">\n", "\n"))
        elif variation == "projection":
            hop.write_text(hop.read_text().replace("ProjectList<T>", "ProjectList<out T>"))
        elif variation == "extra-continuation":
            hop.write_text(hop.read_text() + ".Other\n")
        elif variation == "large-rhs":
            hop.write_text(hop.read_text().replace("StringRoot<\n", "StringRoot<\n" + " " * 16_384))
        elif variation in ("outer-only", "wrapper-only", "terminal-only"):
            file, before, after = {
                "outer-only": (chain, " = proof.forward", " =\n  proof.forward"),
                "wrapper-only": (sources / "ProjectList.kt", "<proof.items", "<\n  proof.items"),
                "terminal-only": (sources / "QualifiedRoots.kt", "(T)", "(\n  T\n)"),
            }[variation]
            file.write_text(file.read_text().replace(before, after))
        elif variation == "same-file":
            chain.write_text(
                "package proof.reference\n"
                "typealias QualifiedChain<T> = proof.reference.SameFile<T>\n"
                "typealias SameFile<T> = proof.forward.QualifiedHop<T>\n")
        text = (f"package test.project\nimport proof.reference.referencePick\n"
                f"import proof.reference.{base_type}{rename}\nval chosen: {name} = ::referencePick\n")
        buffer = root / "buffer.kt"
        buffer.write_text(text)
        offset = text.index("::") + 2
        output = root / "selected"
        output.mkdir()
        proof = []
        selected, complete, proven = host.project_sources(
            project, ["res://scripts/debug_store.kt"], output, [buffer], caret=("referencePick",),
            lookup=f"{offset}:{offset + len('referencePick')}", budget_proof=proof)
        print(f"{label}: complete={complete} proven={proven} selected={len(selected)}", flush=True)
        assert not complete and len(selected) == 256 and proven == bool(proof) == expected, label
