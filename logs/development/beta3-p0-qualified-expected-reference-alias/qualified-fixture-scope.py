from pathlib import Path
import ast
import importlib.util
import sys
import tempfile
import textwrap

repo = Path(sys.argv[1])
source = repo / "binding/compiler-tools/editor-completion/host.py"
spec = importlib.util.spec_from_file_location("host", source)
host = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = host
spec.loader.exec_module(host)
runner = (repo / "parity/editor_tooling.py").read_text()
begin = runner.index("                elif mode in budget_references:\n")
end = runner.index("                elif mode ==", begin + 1)
construction = textwrap.dedent(runner[begin:end]).removeprefix("el")
assert ast.parse(construction)
mode = "kbudgetqualifiedaliasreference"
patched = sys.argv[2] == "after"
cases = (
    ("bare_control", "ExternalInt<Int>", True),
    ("qualified_int", "proof.reference.ExternalInt<Int>", patched),
    ("qualified_graph", "proof.reference.ExternalString<String>", patched),
    ("qualified_no_star", "proof.reference.ExternalString<String>", patched),
    ("missing_overload", "proof.reference.ExternalString<String>", False),
    ("missing_alias", "proof.reference.OmittedRoot<String>", False),
    ("private_target", "proof.reference.ExternalPrivate<String>", False),
    ("missing_subgraph", "proof.reference.ExternalLate<String>", False),
    ("missing_package", "absent.proof.ExternalString<String>", False),
    ("unknown_arity", "proof.reference.ExternalString<String, Int>", False),
    ("projection", "proof.reference.ExternalString<out String>", False),
    ("plain_qualified", "proof.reference.PlainInt", patched),
    ("qualified_whitespace", "proof . reference . ExternalInt<Int>", patched),
    ("omitted_shadow", "proof.reference.ExternalString<String>", False),
)
for case, spelling, expected in cases:
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp).resolve()
        project = root / "project"
        scripts = project / "scripts"
        scripts.mkdir(parents=True)
        (scripts / "chain_middle.kt").touch()
        exec(construction, {"mode": mode, "budget_references": {mode}, "project": project})
        if case == "missing_overload":
            winner = scripts / "ZString.kt"
            winner.write_text(winner.read_text().replace("fun referencePick", "// " + "x" * 16384
                                                          + "\nfun referencePick"))
        if case == "missing_alias":
            (scripts / "ZZOmittedRoot.kt").write_text(
                "package proof.reference\nimport proof.reference.ExternalString\n// "
                + "x" * 16384 + "\ntypealias OmittedRoot<T> = ExternalString<T>\n")
        if case == "plain_qualified":
            (scripts / "PlainInt.kt").write_text("package proof.reference\ntypealias PlainInt = (Int?) -> Int\n")
        if case == "omitted_shadow":
            (scripts / "ZZShadow.kt").write_text(
                "package test.project\n// " + "x" * 16384 + "\nclass proof\n")
        import_line = "import proof.reference.ExternalInt\n" if case == "bare_control" else ""
        buffer = root / "buffer.kt"
        pick_import = "referencePick" if case == "qualified_no_star" else "*"
        current = (f"package test.project\nimport proof.reference.{pick_import}\n{import_line}"
                   f"val chosen: {spelling} = ::referencePick\n")
        buffer.write_text(current)
        offset = current.index("::referencePick") + len("::")
        output = root / "selected"
        output.mkdir()
        budget = []
        selected, complete, proven = host.project_sources(project, ["res://scripts/debug_store.kt"], output,
            [buffer], caret=("referencePick",), lookup=f"{offset}:{offset + len('referencePick')}", budget_proof=budget)
        mapped = {Path(path.removeprefix("res://")).name for path, _ in selected.values()}
        print(f"{case}: complete={complete} proven={proven} selected={len(selected)} "
              f"witness={'Alias.kt' in mapped} selected_winner={'ZString.kt' in mapped}")
        assert proven == expected and bool(budget) == expected and not complete and len(selected) == 256, case
        if case == "qualified_graph":
            assert {"Alias.kt", "ProjectList.kt", "ProjectItems.kt", "InnerList.kt", "ZString.kt"} <= mapped
        if case == "missing_overload":
            assert "ZString.kt" not in mapped
        if case == "missing_alias":
            assert "ZZOmittedRoot.kt" not in mapped
        if case == "omitted_shadow":
            assert "ZZShadow.kt" not in mapped
