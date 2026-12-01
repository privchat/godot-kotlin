from pathlib import Path
import importlib.util
import sys
import tempfile

host_path = Path(sys.argv[1]) / "binding/compiler-tools/editor-completion/host.py"
spec = importlib.util.spec_from_file_location("host", host_path)
host = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = host
spec.loader.exec_module(host)
for case in ("int", "text", "omitted_hop", "omitted_winner", "private_root", "private_hop", "star_only_root", "ambiguous_hop", "unreadable_package", "untyped"):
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
        if case == "omitted_winner":
            winner = "// " + "x" * 16384 + "\n" + winner
        (scripts / "ZInt.kt").write_text("package proof.reference\n" + winner)
        (scripts / "AAny.kt").write_text("package proof.reference\nfun referencePick(value: Any): Int = 0\n")
        (scripts / "ZString.kt").write_text("package proof.reference\nfun referencePick(value: String): Int = value.length\n")
        (scripts / "Roots.kt").write_text(
            "package proof.target\ntypealias IntRoot<Input> = (Input) -> Int\n"
            "typealias TextRoot<Input, Output> = (Input) -> Output\n")
        (scripts / "Hops.kt").write_text(
            "package proof.reference\nimport proof.target.IntRoot\nimport proof.target.TextRoot\n"
            + ("private " if case == "private_hop" else "") + "typealias IntHop<N> = IntRoot<N>\n"
            + "typealias TextHop<Input, Output> = TextRoot<Input, Output>\n")
        (scripts / "ZZOmittedAlias.kt").write_text(
            "package proof.reference\nimport proof.target.IntRoot\n// " + "x" * 16384 + "\ntypealias LateHop<N> = IntRoot<N>\n")
        if case == "ambiguous_hop":
            (scripts / "DuplicateHop.kt").write_text("package proof.shadow\ntypealias IntHop<N> = (N) -> String\n")
        if case == "unreadable_package":
            (scripts / "OtherPackage.kt").write_text("package proof . reference\ntypealias IntHop<N> = (N) -> String\n")
        (scripts / "Alias.kt").write_text(
            "package proof.reference\n" + ("import proof.shadow.*\n" if case == "ambiguous_hop" else "")
            + ("private " if case == "private_root" else "") + "typealias ExternalInt<T> = IntHop<T>\ntypealias ExternalText<T, R> = TextHop<T, R>\n")
        (scripts / "ZZLateRootAlias.kt").write_text(
            "package proof.reference\ntypealias ExternalLate<T> = LateHop<T>\n")
        binding = {"text": ("ExternalText", "String, Int"),
                   "omitted_hop": ("ExternalLate", "Int")}.get(case, ("ExternalInt", "Int"))
        name, args = binding
        expr = "val chosen = " if case == "untyped" else f"val chosen: {name}<{args}> = "
        header = "package test.project\nimport proof.reference.*\n" if case == "star_only_root" else "package proof.reference\n"
        source = header + expr + "::referencePick\n"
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
