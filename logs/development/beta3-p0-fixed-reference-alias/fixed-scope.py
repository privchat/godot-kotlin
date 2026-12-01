from pathlib import Path
import importlib.util
import sys
import tempfile

host_path = Path(sys.argv[1]) / "binding/compiler-tools/editor-completion/host.py"
spec = importlib.util.spec_from_file_location("host", host_path)
host = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = host
spec.loader.exec_module(host)
for case in ("int", "text", "closed", "omitted_hop", "omitted_winner", "wrapped_parameter",
             "nullable_parameter", "unknown_fixed", "unused_parameter", "duplicate_hop", "untyped"):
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
        winner = "fun referencePick(value: Int): Int = value\n"
        (scripts / "ZInt.kt").write_text("package proof.reference\n" + winner)
        (scripts / "AAny.kt").write_text("package proof.reference\nfun referencePick(value: Any): Int = 0\n")
        string_winner = "fun referencePick(value: String): Int = value.length\n"
        if case == "omitted_winner":
            string_winner = "// " + "x" * 16384 + "\n" + string_winner
        (scripts / "ZString.kt").write_text("package proof.reference\n" + string_winner)
        (scripts / "Roots.kt").write_text(
            "package proof.target\ntypealias IntRoot<Input, Output> = (Input) -> Output\n"
            "typealias TextRoot<Input, Output> = (Input) -> Output\n")
        arguments = {"wrapped_parameter": "List<Input>, kotlin.Int", "nullable_parameter": "Input?, kotlin.Int",
                     "unknown_fixed": "Input, AnotherInt", "unused_parameter": "kotlin.String, kotlin.Int"}
        text_forward = arguments.get(case, "Input, kotlin.Int")
        (scripts / "Hops.kt").write_text(
            "package proof.middle\nimport proof.target.IntRoot\nimport proof.target.TextRoot\n"
            "typealias IntHop<N> = IntRoot<N, N>\n"
            f"typealias TextHop<Input> = TextRoot<{text_forward}>\n"
            "typealias ClosedHop = TextRoot<kotlin.String, kotlin.Int>\n")
        (scripts / "ZZOmittedAlias.kt").write_text(
            "package proof.middle\nimport proof.target.IntRoot\n// " + "x" * 16384 + "\ntypealias LateHop<N> = IntRoot<N, N>\n")
        if case == "duplicate_hop":
            (scripts / "DuplicateHop.kt").write_text("package proof.middle\ntypealias IntHop<N> = (N) -> String\n")
        (scripts / "Alias.kt").write_text(
            "package proof.reference\nimport proof.middle.IntHop\nimport proof.middle.TextHop\nimport proof.middle.ClosedHop\n"
            "typealias ExternalInt<T> = IntHop<T>\ntypealias ExternalText<T> = TextHop<T>\n"
            "typealias ExternalClosed = ClosedHop\n")
        (scripts / "ZZLateRootAlias.kt").write_text(
            "package proof.reference\nimport proof.middle.LateHop\ntypealias ExternalLate<T> = LateHop<T>\n")
        if case in ("text", "omitted_winner", *arguments):
            name, type_args = "ExternalText", "<String>"
        elif case == "closed":
            name, type_args = "ExternalClosed", ""
        elif case == "omitted_hop":
            name, type_args = "ExternalLate", "<Int>"
        else:
            name, type_args = "ExternalInt", "<Int>"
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
            expected = case in {"int", "text", "closed"}
            assert proven == expected and bool(budget_proof) == expected, case
