import importlib.util
from pathlib import Path
import sys
import tempfile
import textwrap

repo = Path(sys.argv[1]).resolve()
candidate = sys.argv[2] == "candidate"
spec = importlib.util.spec_from_file_location("host", repo / "binding/compiler-tools/editor-completion/host.py")
host = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = host
spec.loader.exec_module(host)
runner = (repo / "parity/editor_tooling.py").read_text()
start = runner.index("                elif mode in budget_references:\n")
end = runner.index('                elif mode == "kobjectextensioncompletion":', start)
fixture = textwrap.dedent(runner[start:end]).removeprefix("el")

cases = (
    ("both_names_used", "QualifiedChain", ""),
    ("private_alias", "QualifiedPrivate", ""),
    ("alias_omitted", "QualifiedLate", ""),
    ("unused_import", "QualifiedUnused", ""),
    ("wrapper_omitted", "QualifiedChain", "omitted"),
    ("wrapper_missing", "QualifiedChain", "missing"),
    ("wrapper_private", "QualifiedChain", "private"),
    ("wrapper_same_package_collision", "QualifiedChain", "same-package"),
    ("wrapper_ordinary_import_collision", "QualifiedChain", "ordinary-import"),
    ("wrapper_wrong_arity", "QualifiedChain", "wrong-arity"),
    ("wrapper_not_provable", "QualifiedChain", "not-provable"),
    ("pinned_default_cannot_bypass_proof", "QualifiedChain", "pinned"),
    ("qualified_target_renamed_argument", "QualifiedChain", "qualified"),
    ("explicit_target_renamed_argument", "QualifiedChain", "explicit-target"),
    ("existing_one_renamed_target", "QualifiedChain", "prior"),
)
for label, alias, variation in cases:
    mode = "kbudgetrenamedfunctionchain" if variation == "prior" else "kbudgetcombinedrenamedchain"
    expected = variation == "prior" or (candidate and label in (
        "both_names_used", "qualified_target_renamed_argument", "explicit_target_renamed_argument"))
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory).resolve()
        project = root / "project"
        scripts = project / "scripts"
        scripts.mkdir(parents=True)
        (scripts / "chain_middle.kt").touch()
        exec(fixture, {"mode": mode, "budget_references": {mode}, "project": project})
        wrapper = scripts / "ProjectList.kt"
        hop = scripts / "QualifiedHop.kt"
        source = hop.read_text()
        if variation == "omitted":
            target = scripts / "ZZOmittedWrapper.kt"
            target.write_text(wrapper.read_text().replace("typealias", "// " + "x" * 16_384 + "\ntypealias"))
            wrapper.unlink()
        elif variation == "missing":
            wrapper.unlink()
        elif variation == "private":
            wrapper.write_text(wrapper.read_text().replace("typealias", "private typealias"))
        elif variation == "same-package":
            (scripts / "Conflicting.kt").write_text(
                "package proof.forward\ntypealias RenamedWrapper<T> = kotlin.collections.Set<T>\n")
        elif variation == "ordinary-import":
            hop.write_text(source.replace("typealias", "import proof.conflict.RenamedWrapper\ntypealias"))
            (scripts / "Conflicting.kt").write_text(
                "package proof.conflict\ntypealias RenamedWrapper<T> = kotlin.collections.Set<T>\n")
        elif variation == "wrong-arity":
            hop.write_text(source.replace("RenamedWrapper<T>", "RenamedWrapper<T, kotlin.Int>"))
        elif variation == "not-provable":
            wrapper.write_text("package proof.wrapper\ntypealias ProjectList<T> = proof.other.Custom<T>\n")
        elif variation == "pinned":
            hop.write_text(source.replace("proof.wrapper.ProjectList", "kotlin.collections.List"))
        elif variation == "qualified":
            hop.write_text(source.replace("import proof.target.StringRoot as RenamedFunction\n", "").replace(
                "RenamedFunction<", "proof.target.StringRoot<"))
        elif variation == "explicit-target":
            hop.write_text(source.replace(" as RenamedFunction", "").replace("RenamedFunction<", "StringRoot<"))
        content = ("package test.project\nimport proof.reference.referencePick\n"
                   f"import proof.reference.{alias}\nval chosen: {alias}<String> = ::referencePick\n")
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
