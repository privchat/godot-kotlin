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
    ("default_nested", "QualifiedChain<String>", "default", expected_candidate),
    ("source_without_default_proof", "QualifiedChain<String>", "disabled", False),
    ("same_package_shadow", "QualifiedShadow<String>", "default", False),
    ("omitted_same_package_shadow", "QualifiedChain<String>", "late-shadow", False),
    ("imported_shadow", "QualifiedChain<String>", "import-shadow", False),
    ("star_import", "QualifiedChain<String>", "star-shadow", False),
    ("renamed_import", "QualifiedChain<String>", "rename-shadow", False),
    ("nested_comment_shadow", "QualifiedChain<String>", "nested-comment", False),
    ("quoted_shadow", "QualifiedChain<String>", "quoted-shadow", False),
    ("kotlin_package_shadow", "QualifiedChain<String>", "kotlin-shadow", False),
    ("unrelated_package_collection", "QualifiedChain<String>", "unrelated", expected_candidate),
    ("external_wrapper", "QualifiedChain<String>", "external-wrapper", False),
    ("external_root", "QualifiedChain<String>", "external-root", False),
    ("private", "QualifiedPrivate<String>", "default", False),
    ("omitted", "QualifiedLate<String>", "default", False),
    ("absent", "QualifiedAbsent<String>", "default", False),
    ("wrong_arity", "QualifiedChain<String>", "wrong-arity", False),
    ("nested_projection", "QualifiedChain<String>", "projection", False),
    ("formal_shadow", "QualifiedChain<String>", "formal-shadow", False),
    ("qualified", "QualifiedChain<String>", "qualified", True),
    ("multiline", "QualifiedChain<String>", "multiline", True),
)

for label, name, variation, expected in cases:
    fixture_mode = {
        "qualified": "kbudgetqualifiedaliaschain",
        "multiline": "kbudgetmultilinealiaschain",
    }.get(variation, "kbudgetdefaultcollectionchain")
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp).resolve()
        project = root / "project"
        sources = project / "scripts"
        sources.mkdir(parents=True)
        (sources / "chain_middle.kt").touch()
        exec(fixture, {"mode": fixture_mode, "budget_references": {fixture_mode}, "project": project})
        external_roots = ()
        items = sources / "ProjectItems.kt"
        if variation == "late-shadow":
            (sources / "ZZLateShadow.kt").write_text(
                "package proof.items\n// " + "x" * 16_384 + "\nclass List<T>\n")
        elif variation in ("import-shadow", "star-shadow", "rename-shadow"):
            (sources / "DecoySets.kt").write_text("package proof.decoy\nclass Set<T>\nclass Other<T>\n")
            imported = {"import-shadow": "proof.decoy.Set", "star-shadow": "proof.decoy.*",
                        "rename-shadow": "proof.decoy.Other as Set"}[variation]
            items.write_text(items.read_text().replace("\ntypealias", f"\nimport {imported}\ntypealias"))
        elif variation == "nested-comment":
            (sources / "ZZNestedComment.kt").write_text(
                "package proof.items\n/* /* nested */ { still a comment */\nclass List<T>\n")
        elif variation == "quoted-shadow":
            (sources / "QuotedList.kt").write_text("package proof.items\nclass `List`<T>\n")
        elif variation == "kotlin-shadow":
            (sources / "KotlinList.kt").write_text("package kotlin.text\nclass List<T>\n")
        elif variation == "unrelated":
            (sources / "OtherMap.kt").write_text("package proof.other\nclass Map<K, V>\n")
        elif variation in ("external-wrapper", "external-root"):
            external = root / "authorized-source"
            external.mkdir()
            external_roots = [(external, "library/workspace-root-1/")]
            if variation == "external-wrapper":
                items.rename(external / items.name)
            else:
                (external / "Unrelated.kt").write_text("package outside\nclass Unrelated\n")
        elif variation == "wrong-arity":
            items.write_text(items.read_text().replace("Set<T?>", "Set<T?, T>"))
        elif variation == "projection":
            items.write_text(items.read_text().replace("List<Set", "List<out Set"))
        elif variation == "formal-shadow":
            items.write_text("package proof.items\ntypealias ProjectItems<List> = List<Set<List?>>\n")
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
            **({"default_collection_scope": lambda: variation != "disabled"} if expected_candidate else {}))
        print(f"{label}: complete={complete} proven={proven} selected={len(selected)}", flush=True)
        assert not complete and len(selected) == 256 and proven == bool(proof) == expected, label
