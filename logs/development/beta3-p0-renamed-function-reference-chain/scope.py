import importlib.util
from pathlib import Path
import sys
import tempfile
import textwrap

repo = Path(sys.argv[1]).resolve()
is_candidate = sys.argv[2] == "candidate"
spec = importlib.util.spec_from_file_location("host", repo / "binding/compiler-tools/editor-completion/host.py")
host = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = host
spec.loader.exec_module(host)
runner = (repo / "parity/editor_tooling.py").read_text()
start = runner.index("                elif mode in budget_references:\n")
end = runner.index("                elif mode ==", start + 1)
fixture = textwrap.dedent(runner[start:end]).removeprefix("el")

cases = (
    ("renamed_function_hop", "QualifiedChain", "new", is_candidate),
    ("ordinary_qualified_hop", "QualifiedChain", "ordinary", True),
    ("ordinary_collection_rename", "QualifiedChain", "collection", True),
    ("chain_with_two_rename_edges", "QualifiedChain", "second-file", is_candidate),
    ("renamed_name_collides_same_package", "QualifiedChain", "shadow", False),
    ("renamed_name_collides_ordinary_import", "QualifiedChain", "import-shadow", False),
    ("renamed_name_collides_local_alias", "QualifiedChain", "local-shadow", False),
    ("renamed_target_private", "QualifiedChain", "private-target", False),
    ("renamed_target_missing", "QualifiedChain", "missing-target", False),
    ("renamed_target_omitted", "QualifiedChain", "omitted-target", False),
    ("renamed_target_duplicate", "QualifiedChain", "ambiguous-target", False),
    ("renamed_target_unmatched_arity", "QualifiedChain", "wrong-arity", False),
    ("rename_creates_cycle", "QualifiedChain", "cycle", False),
    ("unused_single_rename", "QualifiedChain", "unused", False),
    ("rename_qualifies_a_nested_type", "QualifiedChain", "nested", False),
    ("private_callable_alias", "QualifiedPrivate", "new", False),
    ("omitted_callable_alias", "QualifiedLate", "new", False),
    ("unused_multiple_renames", "QualifiedUnused", "new", False),
)
for label, name, variation, expected in cases:
    mode = {"ordinary": "kbudgetqualifiedaliaschain", "collection": "kbudgetrenamedcollectionchain"}.get(
        variation, "kbudgetrenamedfunctionchain")
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory).resolve()
        project = root / "project"
        scripts = project / "scripts"
        scripts.mkdir(parents=True)
        (scripts / "chain_middle.kt").touch()
        exec(fixture, {"mode": mode, "budget_references": {mode}, "project": project})
        intermediary = scripts / "QualifiedHop.kt"
        target = scripts / "QualifiedRoots.kt"
        if variation == "second-file":
            target.write_text("package proof.target\nimport proof.finaltypes.FinalAlias as LeafAlias\n"
                              "typealias StringRoot<T, R> = LeafAlias<T, R>\n")
            (scripts / "FinalAlias.kt").write_text("package proof.finaltypes\ntypealias FinalAlias<T, R> = (T) -> R\n")
        elif variation == "shadow":
            (scripts / "SamePackage.kt").write_text("package proof.forward\nclass RenamedFunction\n")
        elif variation == "import-shadow":
            intermediary.write_text(intermediary.read_text().replace("import proof.target.StringRoot",
                "import proof.other.RenamedFunction\nimport proof.target.StringRoot"))
        elif variation == "local-shadow":
            intermediary.write_text(intermediary.read_text() + "typealias RenamedFunction<T, R> = (T) -> R\n")
        elif variation == "private-target":
            target.write_text(target.read_text().replace("typealias", "private typealias"))
        elif variation == "missing-target":
            target.unlink()
        elif variation == "omitted-target":
            (scripts / "ZZOmittedFunctionRoot.kt").write_text("// " + "x" * 16_384 + "\n" + target.read_text())
            target.unlink()
        elif variation == "ambiguous-target":
            (scripts / "DuplicateFunctionRoot.kt").write_text(target.read_text().replace("(T) -> R", "(R) -> T"))
        elif variation == "wrong-arity":
            target.write_text("package proof.target\ntypealias StringRoot<T> = (T) -> Int\n")
        elif variation == "cycle":
            target.write_text("package proof.target\ntypealias StringRoot<T, R> = proof.forward.QualifiedHop<T>\n")
        elif variation == "unused":
            intermediary.write_text(intermediary.read_text().replace("= RenamedFunction", "= proof.target.StringRoot"))
        elif variation == "nested":
            intermediary.write_text(intermediary.read_text().replace("= RenamedFunction", "= RenamedFunction.Nested"))
        content = ("package test.project\nimport proof.reference.referencePick\n"
                   f"import proof.reference.{name}\nval chosen: {name}<String> = ::referencePick\n")
        buffer = root / "buffer.kt"
        buffer.write_text(content)
        output = root / "selected"
        output.mkdir()
        offset = content.index("::") + 2
        proof = []
        selected, complete, proven = host.project_sources(
            project, ["res://scripts/debug_store.kt"], output, [buffer], caret=("referencePick",),
            lookup=f"{offset}:{offset + len('referencePick')}", budget_proof=proof,
            default_collection_scope=lambda: True)
        print(f"{label}: complete={complete} proven={proven} selected={len(selected)}", flush=True)
        assert not complete and len(selected) == 256 and proven == bool(proof) == expected, label
