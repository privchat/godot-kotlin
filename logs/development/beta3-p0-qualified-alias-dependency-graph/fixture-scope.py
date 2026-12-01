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
mode = "kbudgetgraphhopsreference"
patched = sys.argv[2] == "after"
for name, args, expected, *omit in (
    ("ExternalInt", "Int", True),
    ("ExternalString", "String", patched),
    ("ExternalString", "String", False, True),
    ("ExternalCustom", "String", False),
    ("ExternalLate", "String", False),
):
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp).resolve()
        project = root / "project"
        scripts = project / "scripts"
        scripts.mkdir(parents=True)
        (scripts / "chain_middle.kt").touch()
        env = {"mode": mode, "budget_references": {mode}, "project": project}
        exec(construction, env)
        if omit:
            winner = scripts / "ZString.kt"
            winner.write_text(winner.read_text().replace("fun referencePick", "// " + "x" * 16384
                                                          + "\nfun referencePick"))
        buffer = root / "buffer.kt"
        current = (f"package test.project\nimport proof.reference.*\nimport proof.reference.{name}\n"
                   f"val chosen: {name}<{args}> = ::referencePick\n")
        buffer.write_text(current)
        offset = current.index("::referencePick") + len("::")
        output = root / "selected"
        output.mkdir()
        selected, complete, proven = host.project_sources(project, ["res://scripts/debug_store.kt"], output,
            [buffer], caret=("referencePick",), lookup=f"{offset}:{offset + len('referencePick')}")
        mapped = {Path(path.removeprefix("res://")).name for path, _ in selected.values()}
        print(f"{name}: omit_winner={bool(omit)} complete={complete} proof={proven} "
              f"outer_wrapper={'ProjectList.kt' in mapped} "
              f"inner_wrapper={'InnerList.kt' in mapped} "
              f"late_outer_wrapper={'LateList.kt' in mapped} "
              f"missing_hop={'MissingWrapperHop.kt' in mapped} "
              f"late_wrapper={'ZZOmittedWrapper.kt' in mapped} "
              f"late_alias={'ZZLateRootAlias.kt' in mapped}")
        assert proven == expected and not complete
        assert "ZZOmittedWrapper.kt" not in mapped
        assert ("MissingWrapperHop.kt" in mapped) == (name == "ExternalLate")
        assert ("LateList.kt" in mapped) == (name == "ExternalLate")
        if name == "ExternalLate":
            assert "proof.inner.OmittedList<T>" in (scripts / "LateList.kt").read_text()
        if name == "ExternalString":
            assert {"ProjectList.kt", "ProjectItems.kt", "InnerList.kt", "AAny.kt"} <= mapped
            assert ("ZString.kt" in mapped) == (not omit)
            assert "Map<Int, kotlin.collections.List<String?>>" in (scripts / "ZString.kt").read_text()
        if name == "ExternalCustom":
            assert "Hops.kt" in mapped
            hops = (scripts / "Hops.kt").read_text()
            assert "private typealias PrivateItems<T>" in hops and "proof.middle.PrivateItems<T>" in hops
            assert "kotlin.collections.Map<kotlin.Int, proof.middle.PrivateItems<T>>" in hops
