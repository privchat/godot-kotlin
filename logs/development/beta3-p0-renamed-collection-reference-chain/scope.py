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
    ("verified_imports_and_same_package", "QualifiedChain<String>", "imported", True),
    ("no_scope_proof", "QualifiedChain<String>", "disabled", False),
    ("private_custom_import", "QualifiedChain<String>", "private-import", False),
    ("omitted_custom_import", "QualifiedChain<String>", "omitted-import", False),
    ("missing_custom_import", "QualifiedChain<String>", "missing-import", False),
    ("ambiguous_named_import", "QualifiedChain<String>", "duplicate-import", False),
    ("ambiguous_local_and_imported", "QualifiedChain<String>", "local-import-collision", False),
    ("private_same_package_alias", "QualifiedChain<String>", "private-local", False),
    ("omitted_same_package_alias", "QualifiedChain<String>", "omitted-local", False),
    ("duplicate_same_package_alias", "QualifiedChain<String>", "duplicate-local", False),
    ("unrelated_other_package_alias", "QualifiedChain<String>", "unrelated", True),
    ("direct_collection_import", "QualifiedChain<String>", "direct", True),
    ("import_star_not_provable", "QualifiedChain<String>", "star", False),
    ("proven_renamed_imports", "QualifiedChain<String>", "renamed", expected_candidate),
    ("proven_rename_and_ordinary_same_target", "QualifiedChain<String>", "double-import", expected_candidate),
    ("alias_name_shadows_same_package", "QualifiedChain<String>", "alias-shadow", False),
    ("rename_collides_ordinary_import", "QualifiedChain<String>", "ordinary-collision", False),
    ("duplicate_rename", "QualifiedChain<String>", "duplicate-rename", False),
    ("rename_of_omitted_dependency", "QualifiedChain<String>", "omitted-rename", False),
    ("rename_of_private_dependency", "QualifiedChain<String>", "private-rename", False),
    ("rename_of_missing_dependency", "QualifiedChain<String>", "missing-rename", False),
    ("star_alongside_rename", "QualifiedChain<String>", "rename-star", False),
    ("rename_unused_in_witness", "QualifiedChain<String>", "unused-rename", False),
    ("rename_qualifies_nested_type", "QualifiedChain<String>", "qualified-rename", False),
    ("rename_outside_standalone_project", "QualifiedChain<String>", "external-rename", False),
    ("external_root_not_provable", "QualifiedChain<String>", "external", False),
    ("wrapper_cycle", "QualifiedChain<String>", "cycle", False),
    ("wrong_arity", "QualifiedChain<String>", "arity", False),
    ("concrete_instead_of_alias", "QualifiedChain<String>", "concrete", False),
    ("unproven_wrapper_projection", "QualifiedChain<String>", "projection", False),
    ("original_private", "QualifiedPrivate<String>", "imported", False),
    ("original_omitted", "QualifiedLate<String>", "imported", False),
    ("original_shadow", "QualifiedShadow<String>", "imported", False),
    ("previous_qualified", "QualifiedChain<String>", "qualified", True),
    ("previous_default", "QualifiedChain<String>", "previous-default", True),
)

for label, name, variation, expected in cases:
    fixture_mode = {
        "qualified": "kbudgetqualifiedaliaschain",
        "previous-default": "kbudgetdefaultcollectionchain",
    }.get(variation, "kbudgetrenamedcollectionchain" if variation in {
        "renamed", "double-import", "alias-shadow", "ordinary-collision", "duplicate-rename",
        "omitted-rename", "private-rename", "missing-rename", "rename-star", "unused-rename",
        "qualified-rename", "external-rename",
    } else "kbudgetimportedcollectionchain")
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp).resolve()
        project = root / "project"
        sources = project / "scripts"
        sources.mkdir(parents=True)
        (sources / "chain_middle.kt").touch()
        exec(fixture, {"mode": fixture_mode, "budget_references": {fixture_mode}, "project": project})
        external_roots = ()
        wrapper = sources / "ProjectList.kt"
        inner_map = sources / "InnerMap.kt"
        local_alias = sources / "LocalItems.kt"
        if variation in ("private-import", "private-rename"):
            inner_map.write_text(inner_map.read_text().replace("typealias", "private typealias"))
        elif variation in ("omitted-import", "omitted-local", "omitted-rename"):
            late = inner_map if variation in ("omitted-import", "omitted-rename") else local_alias
            (sources / ("ZZ" + late.name)).write_text("// " + "x" * 16_384 + "\n" + late.read_text())
            late.unlink()
        elif variation in ("missing-import", "missing-rename"):
            inner_map.unlink()
        elif variation == "duplicate-import":
            (sources / "OtherMap.kt").write_text("package proof.other\ntypealias InnerMap<V, K> = kotlin.collections.Map<K, V>\n")
            wrapper.write_text(wrapper.read_text().replace("import proof.inner.InnerMap\n",
                                "import proof.inner.InnerMap\nimport proof.other.InnerMap\n"))
        elif variation == "local-import-collision":
            (sources / "OtherMap.kt").write_text("package proof.wrapper\ntypealias InnerMap<V, K> = kotlin.collections.Map<K, V>\n")
        elif variation == "private-local":
            local_alias.write_text(local_alias.read_text().replace("typealias", "private typealias"))
        elif variation == "duplicate-local":
            (sources / "DuplicateLocal.kt").write_text(local_alias.read_text().replace("List<kotlin.collections.Set<T?>>", "List<T?>"))
        elif variation == "unrelated":
            (sources / "UnrelatedLocal.kt").write_text(local_alias.read_text().replace("proof.items", "proof.other"))
        elif variation == "direct":
            wrapper.write_text(wrapper.read_text().replace("proof.inner.InnerMap", "kotlin.collections.List").replace(
                "InnerMap<ProjectItems<T>, kotlin.Int>", "List<ProjectItems<T>>"))
        elif variation == "star":
            wrapper.write_text(wrapper.read_text().replace("proof.inner.InnerMap", "proof.inner.*"))
        elif variation == "double-import":
            wrapper.write_text(wrapper.read_text().replace("import proof.inner.InnerMap as ImportedMap",
                               "import proof.inner.InnerMap\nimport proof.inner.InnerMap as ImportedMap"))
        elif variation == "alias-shadow":
            (sources / "Shadow.kt").write_text("package proof.wrapper\nclass ImportedMap<V, K>\n")
        elif variation == "ordinary-collision":
            (sources / "OtherMap.kt").write_text(
                "package proof.other\ntypealias ImportedMap<V, K> = kotlin.collections.Map<K, V>\n")
            wrapper.write_text(wrapper.read_text().replace("import proof.inner.InnerMap as ImportedMap",
                               "import proof.other.ImportedMap\nimport proof.inner.InnerMap as ImportedMap"))
        elif variation == "duplicate-rename":
            wrapper.write_text(wrapper.read_text().replace("import proof.inner.InnerMap as ImportedMap",
                               "import proof.inner.InnerMap as ImportedMap\n"
                               "import kotlin.collections.Map as ImportedMap"))
        elif variation == "rename-star":
            wrapper.write_text(wrapper.read_text().replace("import proof.inner.InnerMap as ImportedMap",
                               "import proof.inner.*\nimport proof.inner.InnerMap as ImportedMap"))
        elif variation == "unused-rename":
            wrapper.write_text(wrapper.read_text().replace("import proof.inner.InnerMap as ImportedMap",
                               "import proof.inner.InnerMap as ImportedMap\n"
                               "import kotlin.collections.Set as UnusedAlias"))
        elif variation == "qualified-rename":
            wrapper.write_text(wrapper.read_text() + "typealias Nested<T> = ImportedMap.Sub<T>\n")
        elif variation in ("external", "external-rename"):
            external = root / "authorized-source"
            external.mkdir()
            external_roots = [(external, "library/workspace-root-1/")]
            (external / "Unrelated.kt").write_text("package outside\nclass Unrelated\n")
        elif variation == "cycle":
            local_alias.write_text("package proof.items\ntypealias LocalItems<T> = ProjectItems<T>\n")
        elif variation == "arity":
            inner_map.write_text(inner_map.read_text().replace("Map<Key, Value>", "Map<Key>"))
        elif variation == "concrete":
            inner_map.write_text("package proof.inner\nclass InnerMap<V, K>\n")
        elif variation == "projection":
            wrapper.write_text(wrapper.read_text().replace("InnerMap<ProjectItems", "InnerMap<out ProjectItems"))
        base_type = name.partition("<")[0]
        text = (f"package test.project\nimport proof.reference.referencePick\n"
                f"import proof.reference.{base_type}\nval chosen: {name} = ::referencePick\n")
        buffer = root / "buffer.kt"
        buffer.write_text(text)
        offset = text.index("::") + 2
        output = root / "selected"
        output.mkdir()
        proof = []
        selected, complete, proven = host.project_sources(
            project, ["res://scripts/debug_store.kt"], output, [buffer], caret=("referencePick",),
            lookup=f"{offset}:{offset + len('referencePick')}", budget_proof=proof, external_roots=external_roots,
            default_collection_scope=lambda: variation != "disabled")
        print(f"{label}: complete={complete} proven={proven} selected={len(selected)}", flush=True)
        assert not complete and len(selected) == 256 and proven == bool(proof) == expected, label
