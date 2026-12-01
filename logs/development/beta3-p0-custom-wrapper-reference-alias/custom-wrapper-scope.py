from pathlib import Path
import importlib.util
import sys
import tempfile

host_path = Path(sys.argv[1]) / "binding/compiler-tools/editor-completion/host.py"
spec = importlib.util.spec_from_file_location("host", host_path)
host = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = host
spec.loader.exec_module(host)
for case in ("int", "text", "omitted_wrapper", "omitted_winner", "private_wrapper",
             "unqualified_wrapper", "ambiguous_wrapper", "custom_terminal", "wrong_arity",
             "unparsed_wrapper_package", "untyped"):
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp).resolve()
        project = root / "project"
        scripts = project / "scripts"
        scripts.mkdir(parents=True)
        buffer = root / "buffer.kt"
        output = root / "selected"
        output.mkdir()
        for i in range(260):
            (scripts / f"Filler{i:03}.kt").write_text(f"package proof.reference\nfun other{i:03}() = 0\n")
        winner = "fun referencePick(value: Int?): Int = value ?: 0\n"
        (scripts / "ZInt.kt").write_text("package proof.reference\n" + winner)
        (scripts / "AAny.kt").write_text("package proof.reference\nfun referencePick(value: Any?): Int = 0\n")
        string_winner = "fun referencePick(value: kotlin.collections.List<String>): Int = value.size\n"
        if case == "omitted_winner":
            string_winner = "// " + "x" * 16384 + "\n" + string_winner
        (scripts / "ZString.kt").write_text("package proof.reference\n" + string_winner)
        (scripts / "Roots.kt").write_text(
            "package proof.target\ntypealias IntRoot<Input, Output> = (Input) -> Output\n"
            "typealias TextRoot<Input, Output> = (Input) -> Output\n")
        qualifier = "ProjectList" if case == "unqualified_wrapper" else "proof.wrapper.ProjectList"
        if case == "omitted_wrapper":
            qualifier = "proof.wrapper.LateList"
        if case == "wrong_arity":
            forwarded = f"{qualifier}<Input, kotlin.Int>"
        else:
            forwarded = f"{qualifier}<Input>"
        hops_import = "import proof.wrapper.ProjectList\n" if case == "unqualified_wrapper" else ""
        (scripts / "Hops.kt").write_text(
            "package proof.middle\nimport proof.target.IntRoot\nimport proof.target.TextRoot\n"
            + hops_import + "typealias IntHop<N> = IntRoot<N?, kotlin.Int>\n"
            + f"typealias TextHop<Input> = TextRoot<{forwarded}, kotlin.Int>\n")
        package = "proof . wrapper" if case == "unparsed_wrapper_package" else "proof.wrapper"
        visibility = "private " if case == "private_wrapper" else ""
        terminal = "CustomBox<T>" if case == "custom_terminal" else "kotlin.collections.List<T>"
        (scripts / "ProjectList.kt").write_text(
            f"package {package}\n{visibility}typealias ProjectList<T> = {terminal}\n"
            + ("class CustomBox<T>\n" if case == "custom_terminal" else ""))
        (scripts / "ZZOmittedWrapper.kt").write_text(
            "package proof.wrapper\n// " + "x" * 16384 + "\ntypealias LateList<T> = kotlin.collections.List<T>\n")
        if case == "ambiguous_wrapper":
            (scripts / "OtherWrapper.kt").write_text("package proof.wrapper\ntypealias ProjectList<T> = kotlin.collections.Set<T>\n")
        (scripts / "Alias.kt").write_text(
            "package proof.reference\nimport proof.middle.IntHop\nimport proof.middle.TextHop\n"
            "typealias ExternalInt<T> = IntHop<T>\ntypealias ExternalText<T> = TextHop<T>\n")
        name, type_args = ("ExternalInt", "<Int>") if case in ("int", "untyped") else ("ExternalText", "<String>")
        expr = "val chosen = " if case == "untyped" else f"val chosen: {name}{type_args} = "
        source = f"package test.project\nimport proof.reference.*\nimport proof.reference.{name}\n" + expr + "::referencePick\n"
        buffer.write_text(source)
        position = source.index("::referencePick") + len("::")
        lookup = f"{position}:{position + len('referencePick')}"
        budget_proof = []
        selected, complete, proven = host.project_sources(project, ["res://scripts/debug_store.kt"], output,
            [buffer], caret=("referencePick",), lookup=lookup, budget_proof=budget_proof)
        present = ",".join(Path(path.removeprefix("res://")).name for path, _ in selected.values()
                            if "Filler" not in path)
        print(f"{case}: selected_files={len(selected)} complete={complete} proven={proven} partial={budget_proof} candidates={present}")
        if len(sys.argv) > 2 and sys.argv[2] == "assert":
            assert len(selected) == 256 and not complete, case
            expected = case in {"int", "text"}
            assert proven == expected and bool(budget_proof) == expected, case
