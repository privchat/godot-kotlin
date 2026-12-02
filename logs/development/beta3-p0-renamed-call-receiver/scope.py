import importlib.util
from pathlib import Path
import sys
import tempfile

repo = Path(sys.argv[1]).resolve()
candidate = sys.argv[2] == "candidate"
spec = importlib.util.spec_from_file_location("host", repo / "binding/compiler-tools/editor-completion/host.py")
host = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = host
spec.loader.exec_module(host)
runner = (repo / "parity/editor_tooling.py").read_text()
start = runner.index('                elif mode in ("kbudgetconstructedcallreceiver", "kbudgetrenamedcallreceiver"):')
end = runner.index('                elif mode == "kbudgetcallarguments":', start)
fixture = "\n".join(line.removeprefix(" " * 16) for line in runner[start:end].splitlines()).removeprefix("el")
mode = "kbudgetrenamedcallreceiver"
receiver = "SelectedReceiver"
actual = "BudgetConstructedReceiver"
direct = f"val result = {receiver}().constructedPick(7)\n"
def function(call, parameters=""):
    return f"fun inspect({parameters}): Int {{\n    return {call}\n}}\n"

cases = (
    ("ordinary_constructor_control", direct.replace(receiver, actual), "ordinary", True, True),
    ("direct", direct, "", False, True),
    ("direct_alias_only", direct, "no_extension_import", False, True),
    ("grouped_named", function(f'(({receiver}(label = title)))?.constructedPick("x")', "title: String"), "", False, True),
    ("secondary_extension", function(f"{receiver}(5).constructedPick(true)"), "", False, True),
    ("top_level_typed", f"private val result: Int = {receiver}().constructedPick(7)\n", "", False, True),
    ("multiline", function(f"{receiver}(\n        label = title,\n    ).constructedPick(7)", "title: String"), "", False, True),
    ("omitted_owner", direct, "owner", False, False),
    ("omitted_extension", function(f"{receiver}(5).constructedPick(true)"), "extension", False, False),
    ("omitted_factory", direct, "factory", False, False),
    ("unknown_package", direct, "package", False, False),
    ("nested_inventory", direct, "nested", False, False),
    ("local_callable", function(f"{receiver}().constructedPick(0)", f"{receiver}: () -> OtherReceiver"), "", False, False),
    ("expression_body", f"fun inspect({receiver}: () -> OtherReceiver): Int = {receiver}().constructedPick(0)\n", "", False, False),
    ("member_context", f"class Surrounding {{\n{function(f'{receiver}().constructedPick(7)')}\n}}\n", "", False, False),
    ("qualified", function(f"proof.constructed.{receiver}().constructedPick(7)"), "", False, False),
    ("qualified_wrapped", function(f"(proof.constructed.{receiver}()).constructedPick(7)"), "", False, False),
    ("template", function(f'{receiver}("$title").constructedPick(7)', "title: String"), "", False, False),
    ("computed", function(f"{receiver}(makeTitle()).constructedPick(7)"), "", False, False),
    ("callable_factory", function("makeReceiver().constructedPick(7)"), "", False, False),
    ("shadowed", direct, "shadowed", False, False),
    ("wildcard_unbound", direct, "unbound", False, False),
    ("alias_hidden_string", function(f'{receiver}("contains {receiver}").constructedPick(7)'), "", False, False),
    ("alias_annotation_use", direct.replace("val result", f"val result: {receiver}"), "", False, False),
    ("alias_named_argument_collision", function(f"{receiver}({receiver} = title).constructedPick(7)", "title: String"), "", False, False),
    ("alias_direct_import_collision", direct, "collision", False, False),
    ("second_rename", direct, "second_alias", False, False),
    ("explicit_factory", direct, "explicit_factory", False, False),
    ("wildcard_in_scope", direct, "wildcard", False, False),
    ("unbalanced_group", function(f"(({receiver}()).constructedPick(7)"), "", False, False),
)
for label, source, kind, baseline, expected in cases:
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory).resolve()
        project = root / "project"
        scripts = project / "scripts"
        scripts.mkdir(parents=True)
        (scripts / "chain_middle.kt").touch()
        exec(fixture, {"mode": mode, "project": project})
        header = f"package test.project\nimport proof.constructed.{actual} as {receiver}\nimport proof.constructed.constructedPick\n"
        if kind == "ordinary":
            header = header.replace(f" as {receiver}", "")
        if kind == "no_extension_import":
            header = header.replace("import proof.constructed.constructedPick\n", "")
        if kind == "collision":
            header += f"import second.scope.{receiver}\n"
        if kind == "second_alias":
            header += "import second.scope.External as UnusedAlias\n"
        if kind == "explicit_factory":
            header = header.replace(actual, "makeOtherReceiver")
        if kind == "wildcard":
            header += "import second.scope.*\n"
        if kind == "factory":
            (scripts / "ZZCompetingFactory.kt").write_text(
                "package proof.constructed\n// " + "x" * 16_384
                + f"\nfun {actual}(): OtherReceiver = OtherReceiver()\n")
        if kind in ("owner", "extension"):
            name = "ReceiverOwner" if kind == "owner" else "ReceiverExtension"
            containing = scripts / f"{name}.kt"
            package, _, body = containing.read_text().partition("\n")
            containing.unlink()
            (scripts / f"ZZ{name}.kt").write_text(package + "\n// " + "x" * 16_384 + "\n" + body)
        if kind == "package":
            (scripts / "Unknown.kt").write_text("package ambiguous.\nconstructed\n")
        if kind == "nested":
            (scripts / "Nested.kt").write_text("/* nested /* comment */ note */\n")
        if kind == "shadowed":
            (scripts / "Shadowed.kt").write_text(f"package test.project\nfun {receiver}(): Int = 1\n")
        if kind == "unbound":
            header = "package test.project\nimport proof.constructed.*\n"
        content = header + source
        buffer = root / "buffer.kt"
        buffer.write_text(content)
        output = root / "selected"
        output.mkdir()
        offset = content.index(".constructedPick(") + 1
        proof = []
        files, complete, proven = host.project_sources(
            project, ["res://scripts/debug_store.kt"], output, [buffer], caret=("constructedPick",),
            lookup=f"{offset}:{offset + len('constructedPick')}", budget_proof=proof)
        print(f"{label}: complete={complete} proven={proven} selected={len(files)}", flush=True)
        assert not complete and len(files) == 256 and proven == bool(proof) == (expected if candidate else baseline), label
