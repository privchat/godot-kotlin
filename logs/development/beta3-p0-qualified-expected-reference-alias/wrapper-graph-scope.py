from pathlib import Path
import importlib.util
import sys
import tempfile

host_path = Path(sys.argv[1]) / "binding/compiler-tools/editor-completion/host.py"
spec = importlib.util.spec_from_file_location("host", host_path)
host = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = host
spec.loader.exec_module(host)
unchanged = {"int", "direct", "chain", "same_file_chain", "eight_steps"}
unchanged.update({"reordered_later", "repeat", "fixed_and_reorder", "fixed_intermediate"})
unchanged.update({"nullable", "nested", "nested_intermediate", "nested_nullable_collections", "nested_terminal"})
added = {"graph_intermediate", "graph_terminal", "graph_diamond", "graph_eight_steps", "graph_wide_eight"}
graph_cases = ("graph_intermediate", "graph_terminal", "graph_diamond", "graph_eight_steps",
               "graph_nine_steps", "graph_cycle", "graph_self_cycle", "graph_private", "graph_omitted",
               "graph_unqualified", "graph_duplicate", "graph_wrong_arity", "graph_projection",
               "graph_wide_eight", "graph_wide_nine")

cases = ("int", "direct", "chain", "same_file_chain", "eight_steps", "nine_steps", "cycle",
         "unqualified_later", "reordered_later", "repeat", "fixed_and_reorder", "fixed_intermediate",
         "dropped", "unqualified_fixed", "projection", "nullable", "nested", "missing_intermediate",
         "omitted_wrapper", "omitted_later",
         "omitted_winner", "private_wrapper", "private_later", "unqualified_wrapper",
         "ambiguous_wrapper", "ambiguous_later", "custom_terminal", "wrong_arity",
         "unparsed_wrapper_package", "untyped", "nested_intermediate",
         "nested_nullable_collections", "nested_terminal", "nested_custom", "nested_unqualified",
         "nested_wrong_arity", "nested_dropped_formal", "nested_projection", "nested_star",
         "nested_function_type", "nested_omitted_alias") + graph_cases
for case in cases:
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
        inner = "package proof.inner\ntypealias InnerList<Input> = kotlin.collections.List<Input>\n"
        same_file_tail = ""
        if case in {"chain", "cycle", "unqualified_later", "ambiguous_later", "omitted_later", "private_later"}:
            terminal = "proof.inner.InnerList<T>"
            if case == "cycle":
                inner = inner.replace("kotlin.collections.List<Input>", "proof.wrapper.ProjectList<Input>")
            if case == "unqualified_later":
                inner = inner.replace("kotlin.collections.List<Input>", "List<Input>")
            if case == "private_later":
                inner = inner.replace("typealias InnerList", "private typealias InnerList")
            if case == "omitted_later":
                inner = inner.replace("\ntypealias", "\n// " + "x" * 16384 + "\ntypealias")
            if case == "ambiguous_later":
                (scripts / "OtherInner.kt").write_text(inner.replace("collections.List", "collections.Set"))
            (scripts / "InnerList.kt").write_text(inner)
        if case == "same_file_chain":
            terminal = "proof.wrapper.InnerList<T>"
            same_file_tail = inner.removeprefix("package proof.inner\n")
        if case in {"eight_steps", "nine_steps"}:
            count = 7 if case == "eight_steps" else 8
            declarations = []
            for i in range(count):
                target = f"proof.inner.Layer{i + 1}" if i + 1 < count else "kotlin.collections.List"
                declarations.append(f"typealias Layer{i}<Input> = {target}<Input>\n")
            (scripts / "Layers.kt").write_text("package proof.inner\n" + "".join(declarations))
            terminal = "proof.inner.Layer0<T>"
        formals = "T"
        if case == "reordered_later":
            formals = "K, V"
            forwarded = "proof.wrapper.ProjectList<Input, kotlin.String>"
            terminal = "proof.inner.InnerList<K, V>"
            (scripts / "InnerList.kt").write_text(
                "package proof.inner\ntypealias InnerList<A, B> = kotlin.collections.Map<B, A>\n")
            hops = scripts / "Hops.kt"
            hops.write_text(hops.read_text().replace("proof.wrapper.ProjectList<Input>", forwarded))
        if case in {"repeat", "fixed_and_reorder", "unqualified_fixed", "projection", "nullable", "nested"}:
            terminal = {
                "repeat": "kotlin.collections.Map<T, T>",
                "fixed_and_reorder": "kotlin.collections.Map<kotlin.Int, T>",
                "unqualified_fixed": "kotlin.collections.Map<Int, T>",
                "projection": "kotlin.collections.Map<in T, T>",
                "nullable": "kotlin.collections.Map<kotlin.Int?, T>",
                "nested": "kotlin.collections.Map<kotlin.collections.List<T>, T>",
            }[case]
        if case == "dropped":
            formals = "T, U"
            hops = scripts / "Hops.kt"
            hops.write_text(hops.read_text().replace("proof.wrapper.ProjectList<Input>",
                                                      "proof.wrapper.ProjectList<Input, kotlin.String>"))
        if case in {"fixed_intermediate", "missing_intermediate"}:
            terminal = "proof.inner.InnerMap<T, kotlin.Int>"
            comment = "// " + "x" * 16384 + "\n" if case == "missing_intermediate" else ""
            (scripts / "InnerList.kt").write_text("package proof.inner\n" + comment +
                "typealias InnerMap<Value, Key> = kotlin.collections.Map<Key, Value>\n")
        if case.startswith("nested_"):
            terminal = {
                "nested_intermediate": "proof.inner.InnerMap<kotlin.collections.List<T?>, kotlin.Int>",
                "nested_nullable_collections": "kotlin.collections.List<kotlin.collections.Set<T?>?>",
                "nested_terminal": "kotlin.collections.Map<kotlin.Int, kotlin.collections.List<kotlin.collections.Set<T?>>>",
                "nested_custom": "kotlin.collections.List<proof.hidden.Foreign<T>>",
                "nested_unqualified": "kotlin.collections.List<List<T>>",
                "nested_wrong_arity": "kotlin.collections.List<kotlin.collections.Map<T>>",
                "nested_dropped_formal": "kotlin.collections.List<kotlin.collections.List<kotlin.String>>",
                "nested_projection": "kotlin.collections.List<kotlin.collections.List<out T>>",
                "nested_star": "kotlin.collections.Map<T, kotlin.collections.List<*>>",
                "nested_function_type": "kotlin.collections.List<(T) -> kotlin.Int>",
                "nested_omitted_alias": "proof.inner.InnerMap<kotlin.collections.List<T?>, kotlin.Int>",
            }[case]
            if case in {"nested_intermediate", "nested_omitted_alias"}:
                padding = "// " + ("x" * 16384) + "\n" if case == "nested_omitted_alias" else ""
                (scripts / "InnerMap.kt").write_text("package proof.inner\n" + padding
                    + "typealias InnerMap<Value, Key> = kotlin.collections.Map<Key, Value>\n")
        if case.startswith("graph_"):
            inner_decl = "typealias Nested<A> = kotlin.collections.List<A?>"
            terminal = "kotlin.collections.Map<kotlin.Int, proof.inner.Nested<T>>"
            if case == "graph_intermediate":
                terminal = "proof.inner.Middle<proof.inner.Nested<T>, kotlin.Int>"
                inner_decl += "\ntypealias Middle<V, K> = kotlin.collections.Map<K, V>"
            if case == "graph_diamond":
                terminal = "proof.inner.Middle<proof.inner.Nested<T>, proof.inner.Nested<T>>"
                inner_decl += "\ntypealias Middle<K, V> = kotlin.collections.Map<K, V>"
            if case == "graph_self_cycle":
                terminal = "kotlin.collections.Map<kotlin.Int, proof.wrapper.ProjectList<T>>"
            if case == "graph_cycle":
                inner_decl = "typealias Nested<A> = kotlin.collections.List<proof.wrapper.ProjectList<A>>"
            if case == "graph_private":
                inner_decl = "private " + inner_decl
            if case == "graph_omitted":
                inner_decl = "// " + ("x" * 16384) + "\n" + inner_decl
            if case == "graph_unqualified":
                terminal = "kotlin.collections.Map<kotlin.Int, Nested<T>>"
            if case == "graph_duplicate":
                (scripts / "OtherInner.kt").write_text("package proof.inner\n" + inner_decl.replace("collections.List", "collections.Set") + "\n")
            if case == "graph_wrong_arity":
                terminal = "kotlin.collections.Map<kotlin.Int, proof.inner.Nested<T, T>>"
            if case == "graph_projection":
                terminal = "kotlin.collections.Map<kotlin.Int, proof.inner.Nested<out T>>"
            if case in {"graph_eight_steps", "graph_nine_steps"}:
                count = 7 if case == "graph_eight_steps" else 8
                inner_decl = "\n".join(
                    f"typealias G{i}<T> = kotlin.collections.List<"
                    + (f"proof.inner.G{i+1}<T>" if i + 1 < count else "T") + ">"
                    for i in range(count))
                terminal = "kotlin.collections.List<proof.inner.G0<T>>"
            if case in {"graph_wide_eight", "graph_wide_nine"}:
                sizes = (4, 3) if case == "graph_wide_eight" else (4, 4)
                inner_decl = "\n".join(
                    f"typealias {prefix}{i}<T> = kotlin.collections.List<"
                    + (f"proof.inner.{prefix}{i+1}<T>" if i + 1 < count else "T") + ">"
                    for prefix, count in zip(("A", "B"), sizes, strict=True) for i in range(count))
                terminal = "kotlin.collections.Map<proof.inner.A0<T>, proof.inner.B0<T>>"
            (scripts / "Graph.kt").write_text("package proof.inner\n" + inner_decl + "\n")
        (scripts / "ProjectList.kt").write_text(
            f"package {package}\n{visibility}typealias ProjectList<{formals}> = {terminal}\n"
            + ("class CustomBox<T>\n" if case == "custom_terminal" else "") + same_file_tail)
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
        if len(sys.argv) > 2 and sys.argv[2] in {"before", "after"}:
            assert len(selected) == 256 and not complete, case
            expected = case in (unchanged | added if sys.argv[2] == "after" else unchanged)
            assert proven == expected and bool(budget_proof) == expected, case
