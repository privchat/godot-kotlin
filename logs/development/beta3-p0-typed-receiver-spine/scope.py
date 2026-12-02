import importlib.util
from pathlib import Path
import sys
import tempfile
import textwrap

repo = Path(sys.argv[1]).resolve()
candidate = sys.argv[2] == "candidate"
large = len(sys.argv) > 3 and sys.argv[3] == "large"
spec = importlib.util.spec_from_file_location("host", repo / "binding/compiler-tools/editor-completion/host.py")
host = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = host
spec.loader.exec_module(host)
runner = (repo / "parity/editor_tooling.py").read_text()
start = runner.index('                elif mode == "kbudgetreceiverspine":')
end = runner.index('                elif mode in ("kbudgetconstructedcallreceiver",', start)
fixture = textwrap.dedent(runner[start:end]).removeprefix("el")
if large:
    fixture = fixture.replace("range(260)", "range(773)")
mode = "kbudgetreceiverspine"
typed = "fun inspect(holder: SpineHolder): Int = holder.child.spinePick(7)\n"
local = ("fun inspect(holder: SpineHolder): Int {\n    val chosen: SpineHolder = holder\n"
         "    return chosen.nested.child.spinePick(\"label\")\n}\n")
safe = 'fun inspect(holder: SpineHolder?): Int? = holder?.child?.spinePick("label")\n'
factory = "val result = makeSpineLeaf(number = 7).spinePick(true)\n"
identity = "fun inspect(holder: SpineLeaf): Int = plainIdentity(holder).spinePick(7)\n"
ordinary = "fun inspect(holder: SpineLeaf): Int {\n    val result = holder.spinePick(7)\n    return result\n}\n"
cases = (
    ("ordinary_control", ordinary, "", True, True),
    ("typed_parameter", typed, "", False, True),
    ("typed_local", local, "", False, True),
    ("typed_safe", safe, "", False, True),
    ("typed_factory", factory, "", False, True),
    ("identity_factory", identity, "", False, True),
    ("factory_string_overload", factory.replace("number = 7", 'text = "label"'), "", False, True),
    ("typed_body_property", typed.replace("child", "bodyChild"), "body_property", False, True),
    ("omitted_spine_owner", local, "SpineMiddle", False, False),
    ("omitted_spine_leaf", typed, "SpineLeaf", False, False),
    ("omitted_inherited_owner", local, "LeafBase", False, False),
    ("omitted_factory_winner", factory, "ZFactoryInt", False, False),
    ("omitted_factory_overload", factory, "AFactoryString", False, False),
    ("inferred_property", typed.replace("child", "implicit"), "", False, False),
    ("mutable_local", local.replace("val chosen", "var chosen"), "", False, False),
    ("inferred_local", local.replace("chosen: SpineHolder", "chosen"), "", False, False),
    ("own_scope_unavailable", ordinary.replace("holder.spinePick", "holder.child.spinePick").replace("holder: SpineLeaf", "holder: MissingHolder"), "", False, False),
    ("factory_input_shadow", "fun inspect(makeSpineLeaf: SpineHolder): Int = makeSpineLeaf(7).spinePick(7)\n", "", False, False),
    ("local_factory_rebinding", "fun inspect(): Int {\n    fun makeSpineLeaf(number: Int): OtherLeaf = OtherLeaf()\n"
       "    return makeSpineLeaf(9).spinePick(true)\n}\n", "", False, False),
    ("local_owner_rebinding", local.replace("    val chosen", "    class SpineHolder {}\n    val chosen"), "", False, False),
    ("unproved_generic_refinement", typed.replace("fun inspect", "fun <SpineHolder> inspect"), "", False, False),
    ("nested_owner_rebinding", typed, "nested_owner", False, False),
    ("factory_namespace_not_explicit", factory, "wildcard", False, False),
    ("factory_missing_nested_import", factory, "nested_import", False, False),
    ("opaque_factories", factory.replace("makeSpineLeaf(number = 7)", "opaqueSpine()"), "opaque", False, False),
    ("unmodelled_member_call", typed.replace(".child.", ".child()."), "", False, False),
    ("inaccessible_inventory", typed, "nested", False, False),
    ("complete_unselected_typed_owner", typed, "body_other", False, False),
)
for label, source, kind, baseline, expected in cases:
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory).resolve()
        project = root / "project"
        scripts = project / "scripts"
        scripts.mkdir(parents=True)
        (scripts / "chain_middle.kt").touch()
        exec(fixture, {"mode": mode, "project": project})
        header = ("package test.project\nimport proof.spine.SpineHolder\nimport proof.spine.SpineLeaf\n"
                  "import proof.spine.spinePick\nimport proof.spine.makeSpineLeaf\nimport proof.spine.plainIdentity\n")
        if kind in ("body_property", "body_other"):
            owner = scripts / "SpineHolder.kt"
            value = "    val bodyChild: SpineLeaf = SpineLeaf()" if kind == "body_property" else "    val child = SpineLeaf()"
            owner.write_text("package proof.spine\nclass SpineHolder {\n" + value + "\n}\n"
                             "class UnrelatedOwner(val child: SpineLeaf = SpineLeaf())\n")
        if kind == "nested_owner":
            (scripts / "SpineHolder.kt").write_text(
                "package proof.spine\nclass SpineHolder {\n"
                "    class SpineLeaf { fun spinePick(value: Int): Int = 0 }\n"
                "    val child: SpineLeaf = SpineLeaf()\n}\n")
        if kind == "nested_import":
            (scripts / "ZFactoryInt.kt").write_text(
                "package proof.spine\nimport external.details.Outer.Nested\n"
                "fun makeSpineLeaf(number: Int): Nested = error(\"late class\")\n")
            (scripts / "ZZLateOwner.kt").write_text(
                "package external.details\n// " + "x" * 16_384 + "\nclass Outer { class Nested }\n")
        if kind == "nested":
            (scripts / "Nested.kt").write_text("/* nested /* comment */ owner */\n")
        if kind == "opaque":
            header += "import proof.spine.opaqueSpine\n"
        if kind == "wildcard":
            header = "package test.project\nimport proof.spine.*\n"
        omitted_file = scripts / f"{kind}.kt"
        if kind and omitted_file.is_file():
            package, _, body = omitted_file.read_text().partition("\n")
            omitted_file.unlink()
            (scripts / f"ZZOmitted{kind}.kt").write_text(package + "\n// " + "x" * 16_384 + "\n" + body)
        content = header + source
        buffer = root / "buffer.kt"
        buffer.write_text(content)
        output = root / "selected"
        output.mkdir()
        offset = content.index(".spinePick(") + 1
        proof = []
        files, complete, proven = host.project_sources(
            project, ["res://scripts/debug_store.kt"], output, [buffer], caret=("spinePick",),
            lookup=f"{offset}:{offset + len('spinePick')}", budget_proof=proof, large=large)
        print(f"{label}: complete={complete} proven={proven} selected={len(files)}", flush=True)
        assert not complete and len(files) == (768 if large else 256) and proven == bool(proof) == (expected if candidate else baseline), label
