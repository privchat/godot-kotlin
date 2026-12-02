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
start = runner.index('                elif mode in ("kbudgetcallarguments", "kbudgetlambdaexpression", "kbudgetnestedlambdas",')
end = runner.index('                elif mode in budget_references:', start)
fixture = textwrap.dedent(runner[start:end]).removeprefix("el")
mode = "kbudgetdestructuredlambdas"
pair = "budgetLambda { withPair { (first, second) -> first + second } }"
groups = ("budgetLambda(3) { seed -> withPairs { (first, _): InputPair, (second, third) "
          "-> first + second + third + seed } }")
packet = "budgetLambda({ withPacket { (first, second) -> first + second } })"
skipped = "budgetLambda({ withPacket { (first, _) -> first } })"
cases = (
    ("bare_grouped_expression", "budgetLambda { (deriveArgument(3)) }", "", "", True, True),
    ("typed_regular_control", "budgetLambda(3) { seed: Int -> seed + 1 }", "", "", True, True),
    ("data_class_component", pair, "", "", False, True),
    ("typed_and_untyped_groups", groups, "", "", False, True),
    ("positional_extension_components", packet, "", "", False, True),
    ("component_skipped", skipped, "", "ZPacketSecond", False, True),
    ("extension_preferred_omitted", packet, "", "ZPacketSecond", False, False),
    ("extension_fallback_omitted", packet, "", "APacketFallbackSecond", False, False),
    ("first_component_omitted", skipped, "", "ZPacketFirst", False, False),
    ("unreferenced_named_component_omitted", packet.replace("first + second", "first"), "", "ZPacketSecond", False, False),
    ("skip_repeated", packet.replace("(first, second) -> first + second", "(_, _) -> 0"), "", "ZPacketFirst", False, True),
    ("mixed_parameters_and_shadow", groups.replace("(first, _)", "(outer, _)").replace("first +", "outer +"),
     "val outer = deriveArgument(3)\n", "", False, True),
    ("typed_group_annotation_omitted", groups, "", "ZInputPair", False, False),
    ("duplicate_group_name", pair.replace("(first, second)", "(first, first)"), "", "", False, False),
    ("duplicate_across_groups", groups.replace("(second, third)", "(first, third)"), "", "", False, False),
    ("nested_tuple_not_modelled", pair.replace("(first, second)", "(first, (second, third))"), "", "", False, False),
    ("entry_type_not_modelled", pair.replace("(first, second)", "(first: Int, second)"), "", "", False, False),
    ("utf16_prefix", pair, "// 😃 项目\n", "", False, True),
)
for label, code, prefix, omitted, baseline, expected in cases:
    with tempfile.TemporaryDirectory() as directory:
        work = Path(directory).resolve()
        project = work / "project"
        scripts = project / "scripts"
        scripts.mkdir(parents=True)
        (scripts / "chain_middle.kt").touch()
        exec(fixture, {"mode": mode, "project": project})
        if omitted:
            filepath = scripts / f"{omitted}.kt"
            package, _, body = filepath.read_text().partition("\n")
            filepath.unlink()
            (scripts / f"ZZOmitted{omitted}.kt").write_text(package + "\n// " + "x" * 16_384 + "\n" + body)
        content = "package test.project\nimport proof.arguments.*\n" + prefix + "val chosen = " + code + "\n"
        buffer = work / "buffer.kt"
        buffer.write_text(content)
        output = work / "selected"
        output.mkdir()
        offset = len(content[:content.index("budgetLambda", content.index("val chosen"))].encode("utf-16-le")) // 2
        proof = []
        files, complete, proven = host.project_sources(
            project, ["res://scripts/debug_store.kt"], output, [buffer], caret=("budgetLambda",),
            lookup=f"{offset}:{offset + len('budgetLambda')}", budget_proof=proof)
        print(f"{label}: complete={complete} proven={proven} selected={len(files)}", flush=True)
        assert not complete and len(files) == 256 and proven == bool(proof) == (expected if candidate else baseline), label

if candidate:
    parse = host.closed_lambda_dependencies
    parsed = parse("seed -> withPair { (first, _), (other, fourth) -> first + other + fourth + seed + outside }")
    assert parsed.names == {"withPair", "invoke", "component1", "component2", "plus", "outside"}
    assert parsed.captures == {"withPair", "outside"}
    assert parse("(_, _) -> 0").names == set()
    assert parse("(x,), y -> y + x").names == {"component1", "plus"}
    assert parse("(" + ", ".join(["_"] * 17) + ") -> 0") is None
    assert parse(", ".join(["_"] * 17) + " -> 0") is None
    print("lexical_components=true discarded_components_absent=true bounded_parameters=true", flush=True)
