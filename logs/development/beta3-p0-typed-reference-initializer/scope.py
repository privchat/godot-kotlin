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
mode = "kbudgettypedreferenceinitializer"
forms = {
    "ordinary": (" (TYPE, ARG) -> Int", " = ", "\n"),
    "long_same_line": (" " * 4096 + "(TYPE, ARG) -> Int", " = ", "\n"),
    "sole": (" (TYPE) -> Int", " = ", "\n"),
    "multiline": (" (\n    TYPE,\n    ARG,\n) -> Int", " =\n    ", "\n"),
    "split_annotation": ("\n    (\n    TYPE,\n    ARG,\n) -> Int", " =\n    ", "\n"),
    "named_sole": (" (subject: TYPE) -> Int", " = ", "\n"),
    "continued": (" (\n    TYPE,\n    ARG,\n) -> Int", " =\n    ", "\n    .invoke(first, second)\n"),
    "disconnected": (" (\n    TYPE,\n    ARG,\n) -> Int", "\ncall()\n", "\n"),
    "limit": (" (\n" + " " * 4096 + "TYPE,\n    ARG,\n) -> Int", " =\n    ", "\n"),
}
cases = (
    ("ordinary", "ordinary", "ExtensionReceiver", "ReferenceAlias", "ReferenceAlias", "Int", "", True),
    ("long_same_line", "long_same_line", "ExtensionReceiver", "ReferenceAlias", "ReferenceAlias", "Int", "", True),
    ("ordinary_member", "ordinary", "MemberReceiver", "ReferenceAlias", "ReferenceAlias", "String", "", True),
    ("multiline", "multiline", "ExtensionReceiver", "ReferenceAlias", "ReferenceAlias", "Int", "", candidate),
    ("multiline_member", "multiline", "MemberReceiver", "ReferenceAlias", "ReferenceAlias", "String", "", candidate),
    ("sole_member", "sole", "MemberReceiver", "ReferenceAlias", "ReferenceAlias", "", "", candidate),
    ("multiline_plain", "multiline", "ExtensionReceiver", "ExtensionReceiver", "ExtensionReceiver", "Int", "", candidate),
    ("split_annotation", "split_annotation", "ExtensionReceiver", "ReferenceAlias", "ReferenceAlias", "Int", "", candidate),
    ("wildcard", "multiline", "ExtensionReceiver", "ReferenceAlias", "ReferenceAlias", "Int", "wildcard", False),
    ("shadow", "multiline", "ExtensionReceiver", "ReferenceAlias", "ReferenceAlias", "Int", "shadow", False),
    ("invisible", "multiline", "ExtensionReceiver", "ReferenceAlias", "ReferenceAlias", "Int", "nested", False),
    ("nullable", "sole", "MemberReceiver", "ReferenceAlias", "ReferenceAlias?", "", "", False),
    ("mismatch", "multiline", "ExtensionReceiver", "ReferenceAlias", "proof.other.ExtensionReceiver", "Int", "", False),
    ("unmodeled_parameter_label", "named_sole", "MemberReceiver", "ReferenceAlias", "ReferenceAlias", "", "", False),
    ("omitted", "multiline", "ExtensionReceiver", "ReferenceAlias", "ReferenceAlias", "Int", "omitted", False),
    ("computed", "multiline", "ExtensionReceiver", "ReferenceAlias", "ReferenceAlias", "Int", "computed", False),
    ("continued", "continued", "ExtensionReceiver", "ReferenceAlias", "ReferenceAlias", "Int", "", False),
    ("disconnected", "disconnected", "ExtensionReceiver", "ReferenceAlias", "ReferenceAlias", "Int", "", False),
    ("limit", "limit", "ExtensionReceiver", "ReferenceAlias", "ReferenceAlias", "Int", "", False),
)
for label, form, imported, receiver, expected_type, arg, variation, expected in cases:
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory).resolve()
        project = root / "project"
        scripts = project / "scripts"
        scripts.mkdir(parents=True)
        (scripts / "chain_middle.kt").touch()
        exec(fixture, {"mode": mode, "budget_references": {mode}, "project": project})
        header = f"package test.project\nimport proof.reference.referencePick\nimport proof.reference.{imported}"
        header += f" as {receiver}\n" if imported != receiver else "\n"
        if variation == "ordinary":
            header += "import external.Container.ReferenceAlias\n"
        if variation == "wildcard":
            header += "import external.unknown.*\n"
        if variation == "root-import":
            header += "import external.Container.proof\n"
        if variation == "shadow":
            (scripts / "Shadow.kt").write_text("package test.project\nclass ReferenceAlias\n")
        if variation == "nested":
            (scripts / "Nested.kt").write_text("/* nested /* comment */ note */\n")
        if variation == "extra":
            header += "import external.Container as ExtraRename\n"
        if variation == "omitted":
            winner = scripts / "ZInt.kt"
            winner.write_text(winner.read_text().replace("fun ", "// " + "x" * 16_384 + "\nfun "))
        if variation == "computed":
            receiver += "()"
        annotation, initializer, closing = forms.get(form, forms["ordinary"])
        annotation = annotation.replace("TYPE", expected_type).replace("ARG", arg)
        content = header + "val chosen:" + annotation + initializer + receiver + "::referencePick" + closing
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
