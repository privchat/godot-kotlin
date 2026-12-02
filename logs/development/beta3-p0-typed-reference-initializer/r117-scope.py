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
mode = "kbudgetaliasreceiverreference"
cases = (
    ("renamed_extension", "ExtensionReceiver", "ReferenceAlias", "proof.reference.ExtensionReceiver", "Int", ""),
    ("renamed_member", "MemberReceiver", "ReferenceAlias", "proof.reference.MemberReceiver", "String", ""),
    ("qualified_extension_control", "ExtensionReceiver", "ExtensionReceiver", "proof.reference.ExtensionReceiver", "Int", ""),
    ("qualified_member_control", "MemberReceiver", "MemberReceiver", "proof.reference.MemberReceiver", "String", ""),
    ("same_alias_extension", "ExtensionReceiver", "ReferenceAlias", "ReferenceAlias", "Int", ""),
    ("same_alias_member", "MemberReceiver", "ReferenceAlias", "ReferenceAlias", "String", ""),
    ("same_alias_nullable", "ExtensionReceiver", "ReferenceAlias", "ReferenceAlias?", "Int", ""),
    ("same_alias_parameter_shadow", "ExtensionReceiver", "ReferenceAlias", "ReferenceAlias", "Int", "shadow"),
    ("same_alias_external_wildcard", "ExtensionReceiver", "ReferenceAlias", "ReferenceAlias", "Int", "wildcard"),
    ("same_alias_import_collision", "ExtensionReceiver", "ReferenceAlias", "ReferenceAlias", "Int", "ordinary"),
    ("same_alias_nested_inventory", "ExtensionReceiver", "ReferenceAlias", "ReferenceAlias", "Int", "nested"),
    ("same_alias_omitted_overload", "ExtensionReceiver", "ReferenceAlias", "ReferenceAlias", "Int", "omitted"),
    ("same_alias_computed_receiver", "ExtensionReceiver", "ReferenceAlias", "ReferenceAlias", "Int", "computed"),
    ("same_alias_extra_alias", "ExtensionReceiver", "ReferenceAlias", "ReferenceAlias", "Int", "extra"),
    ("same_alias_both_parameters", "ExtensionReceiver", "ReferenceAlias", "ReferenceAlias", "ReferenceAlias", ""),
    ("mismatched_receiver", "ExtensionReceiver", "ReferenceAlias", "proof.other.ExtensionReceiver", "Int", ""),
    ("nullable_receiver", "ExtensionReceiver", "ReferenceAlias", "proof.reference.ExtensionReceiver?", "Int", ""),
    ("ordinary_import_collision", "ExtensionReceiver", "ReferenceAlias", "proof.reference.ExtensionReceiver", "Int", "ordinary"),
    ("wildcard_root_scope", "ExtensionReceiver", "ReferenceAlias", "proof.reference.ExtensionReceiver", "Int", "wildcard"),
    ("packed_qualifier_shadow", "ExtensionReceiver", "ReferenceAlias", "proof.reference.ExtensionReceiver", "Int", "root-import"),
    ("on_disk_alias_shadow", "ExtensionReceiver", "ReferenceAlias", "proof.reference.ExtensionReceiver", "Int", "shadow"),
    ("hidden_inventory", "ExtensionReceiver", "ReferenceAlias", "proof.reference.ExtensionReceiver", "Int", "nested"),
    ("extra_rename", "ExtensionReceiver", "ReferenceAlias", "proof.reference.ExtensionReceiver", "Int", "extra"),
    ("omitted_winner", "ExtensionReceiver", "ReferenceAlias", "proof.reference.ExtensionReceiver", "Int", "omitted"),
    ("computed_receiver", "ExtensionReceiver", "ReferenceAlias", "proof.reference.ExtensionReceiver", "Int", "computed"),
)
for label, imported, receiver, expected_type, arg, variation in cases:
    expected = label.endswith("_control") or label.startswith("renamed_") or (candidate and label in ("same_alias_extension", "same_alias_member"))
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
