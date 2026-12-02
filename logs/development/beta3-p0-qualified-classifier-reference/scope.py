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
mode = "kbudgetqualifiedclassifierreference"
cases = [
    ("qualified_extension", "proof.reference.ExtensionReceiver", "ExtensionReceiver", "ExtensionReceiver", "Int", ""),
    ("qualified_member", "proof.reference.MemberReceiver", "MemberReceiver", "MemberReceiver", "String", ""),
    ("simple_extension", "ExtensionReceiver", "ExtensionReceiver", "ExtensionReceiver", "Int", ""),
    ("simple_member", "MemberReceiver", "MemberReceiver", "MemberReceiver", "String", ""),
    ("wrong_package", "proof.other.ExtensionReceiver", "ExtensionReceiver", "ExtensionReceiver", "Int", ""),
    ("nullable_type", "proof.reference.ExtensionReceiver?", "ExtensionReceiver", "ExtensionReceiver", "Int", ""),
    ("no_import", "proof.reference.ExtensionReceiver", "", "ExtensionReceiver", "Int", ""),
    ("conflicting_import", "proof.reference.ExtensionReceiver", "ExtensionReceiver", "ExtensionReceiver", "Int", "import"),
    ("classifier_shadows_root", "proof.reference.ExtensionReceiver", "ExtensionReceiver", "ExtensionReceiver", "Int", "shadow"),
    ("guarded_source_census", "proof.reference.ExtensionReceiver", "ExtensionReceiver", "ExtensionReceiver", "Int", "nested"),
    ("wildcard_root_scope", "proof.reference.ExtensionReceiver", "ExtensionReceiver", "ExtensionReceiver", "Int", "wildcard"),
    ("explicit_root_import", "proof.reference.ExtensionReceiver", "ExtensionReceiver", "ExtensionReceiver", "Int", "root-import"),
    ("computed_receiver", "proof.reference.ExtensionReceiver", "ExtensionReceiver", "ExtensionReceiver()", "Int", ""),
    ("omitted_overload", "proof.reference.ExtensionReceiver", "ExtensionReceiver", "ExtensionReceiver", "Int", "omitted"),
]
for label, expected_type, imported, receiver, arg, variation in cases:
    expected = label.startswith("simple_") or (candidate and label.startswith("qualified_"))
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory).resolve()
        project = root / "project"
        scripts = project / "scripts"
        scripts.mkdir(parents=True)
        (scripts / "chain_middle.kt").touch()
        exec(fixture, {"mode": mode, "budget_references": {mode}, "project": project})
        header = "package test.project\nimport proof.reference.referencePick\n"
        if imported:
            header += f"import proof.reference.{imported}\n"
        if variation == "import":
            header += "import proof.other.ExtensionReceiver\n"
        if variation == "wildcard":
            header += "import external.unknown.*\n"
        if variation == "root-import":
            header += "import external.Container.proof\n"
        if variation == "shadow":
            (scripts / "Shadow.kt").write_text("package test.project\nclass proof\n")
        if variation == "nested":
            (scripts / "Nested.kt").write_text("/* nested /* comment */ note */\n")
        if variation == "omitted":
            winner = scripts / "ZInt.kt"
            winner.write_text(winner.read_text().replace("fun ", "// " + "x" * 16_384 + "\nfun "))
        content = header + f"val chosen: ({expected_type}, {arg}) -> Int = {receiver}::referencePick\n"
        buffer = root / "buffer.kt"
        buffer.write_text(content)
        output = root / "selected"
        output.mkdir()
        offset = content.index("::") + 2
        proof = []
        selected, complete, proven = host.project_sources(
            project, ["res://scripts/debug_store.kt"], output, [buffer], caret=("referencePick",),
            lookup=f"{offset}:{offset + len('referencePick')}", budget_proof=proof)
        print(f"{label}: complete={complete} proven={proven} selected={len(selected)}", flush=True)
        assert not complete and len(selected) == 256 and proven == bool(proof) == expected, label
