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
end = runner.index('                elif mode == "kobjectextensioncompletion":', start)
fixture = textwrap.dedent(runner[start:end]).removeprefix("el")

cases = (
    ("root_cross_file_chain", "RootExpected", ""),
    ("root_private_alias", "RootPrivate", ""),
    ("root_dependency_omitted", "RootOmitted", ""),
    ("root_nonexistent_alias", "RootAbsent", ""),
    ("root_dependency_missing", "RootExpected", "missing"),
    ("root_dependency_duplicate", "RootExpected", "duplicate"),
    ("root_dependency_other_package", "RootExpected", "other-package"),
    ("root_dependency_private", "RootExpected", "private"),
    ("root_dependency_cycle", "RootExpected", "cycle"),
    ("root_dependency_wrong_arity", "RootExpected", "wrong-arity"),
    ("root_dependency_bad_package", "RootExpected", "bad-package"),
    ("root_inventory_nested_comment", "RootExpected", "nested-comment"),
    ("named_package_compatibility", "QualifiedChain", "prior"),
)
for label, name, variation in cases:
    mode = "kbudgetrenamedfunctionchain" if variation == "prior" else "kbudgetrootfunctionchain"
    expected = variation == "prior" or (is_candidate and label == "root_cross_file_chain")
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory).resolve()
        project = root / "project"
        scripts = project / "scripts"
        scripts.mkdir(parents=True)
        (scripts / "chain_middle.kt").touch()
        exec(fixture, {"mode": mode, "budget_references": {mode}, "project": project})
        target = scripts / "RootFunction.kt"
        if variation == "missing":
            target.unlink()
        elif variation == "duplicate":
            (scripts / "Duplicate.kt").write_text("typealias RootFunction<T> = (String) -> T\n")
        elif variation == "other-package":
            target.write_text("package another\n" + target.read_text())
        elif variation == "private":
            target.write_text("private " + target.read_text())
        elif variation == "cycle":
            target.write_text("typealias RootFunction<T> = RootExpected<T>\n")
        elif variation == "wrong-arity":
            target.write_text("typealias RootFunction<T, R> = (T) -> R\n")
        elif variation == "bad-package":
            target.write_text("package\n" + target.read_text())
        elif variation == "nested-comment":
            (scripts / "Misidentified.kt").write_text(
                "/* /* hidden */ package misleading\n*/\ntypealias RootFunction<T> = (String) -> T\n")
        header = "import proof.reference.referencePick\n"
        if variation == "prior":
            header = "package test.project\n" + header + "import proof.reference.QualifiedChain\n"
        content = header + f"val chosen: {name}<String> = ::referencePick\n"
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
