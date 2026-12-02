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
start = runner.index('                elif mode in ("kbudgetcallarguments", "kbudgetlambdaexpression"):')
end = runner.index('                elif mode in budget_references:', start)
fixture = textwrap.dedent(runner[start:end]).removeprefix("el")
mode = "kbudgetlambdaexpression"
nested = "budgetLambda { deriveArgument(deriveArgument(3)).inc() * 2 }"
safe = "budgetLambda(2) { item -> (holderArgument(item)?.values?.get(0) ?: 0) + item }"
operated = "budgetLambda { (packedArgument(7) + packedArgument(9))[0] }"
outer_operator = "budgetLambda((packedArgument(7) + packedArgument(9))[0]) { item -> item }"
cases = (
    ("simple_control", "budgetLambda { deriveArgument(3) }", "", True, True),
    ("paired_control", "budgetLambda(2) { item -> deriveArgument(item) }", "", True, True),
    ("nested_calls", nested, "", False, True),
    ("safe_pipeline", safe, "", False, True),
    ("operators", operated, "", False, True),
    ("compound_arguments", outer_operator, "", True, True),
    ("boolean_comparison", "budgetLambda { (deriveArgument(2) < 7 && cachedArgument != 0) }", "", False, True),
    ("named_nested_argument", "budgetLambda { deriveArgument(value = deriveArgument(value = 2)).inc() }", "", False, True),
    ("parenthesized_unary", "budgetLambda { -(cachedArgument + 3) }", "", False, True),
    ("omitted_operator", operated, "ZArgumentPlus", False, False),
    ("omitted_outer_operator", outer_operator, "ZArgumentPlus", True, False),
    ("omitted_nested_helper", nested, "ZLambdaHelper", False, False),
    ("omitted_operator_import_owner", operated, "owner", False, False),
    ("omitted_outer_hidden_template", 'budgetLambda("$cachedArgument".length) { 7 }', "", True, False),
    ("mutation_prefix", "budgetLambda { ++mutableArgument }", "", False, False),
    ("mutation_postfix", "budgetLambda { mutableArgument++ + 4 }", "", False, False),
    ("template", 'budgetLambda { "score $cachedArgument".length }', "", False, False),
    ("scope", "budgetLambda { val local = deriveArgument(3); local }", "", False, False),
    ("nested_lambda", "budgetLambda { budgetLambda { 7 } }", "", False, False),
    ("dangling_operator", "budgetLambda { deriveArgument(3) + }", "", False, False),
    ("unbalanced", "budgetLambda { ((deriveArgument(3)) }", "", False, False),
    ("lexer_between", "budgetLambda { deriveArgument(3) /* unsafe */ + 1 }", "", False, False),
    ("forbidden_infix", "budgetLambda { deriveArgument(3) in 0..5 }", "", False, False),
    ("typed_capture", "budgetLambda { deriveArgument(captured).inc() }", "typed_capture", False, True),
    ("atomic_capture", "budgetLambda { deriveArgument(captured).inc() }", "atomic_capture", False, True),
    ("opaque_inferred_capture", "budgetLambda { captured[0] }", "opaque_capture", False, False),
    ("multiline_inferred_capture", "budgetLambda { captured[0] }", "continuation_capture", False, False),
    ("utf16_operator_seed", operated, "utf16", False, True),
    ("nested_inventory", nested, "nested", False, False),
)
for label, code, kind, baseline, expected in cases:
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory).resolve()
        project = root / "project"
        scripts = project / "scripts"
        scripts.mkdir(parents=True)
        (scripts / "chain_middle.kt").touch()
        exec(fixture, {"mode": mode, "project": project})
        if kind == "nested":
            (scripts / "Nested.kt").write_text("/* nested /* comment */ test */\n")
        if kind == "owner":
            plus = scripts / "ZArgumentPlus.kt"
            text = plus.read_text().replace("package proof.arguments\n",
                "package proof.arguments\nimport external.operators.Outer.Nested\n")
            plus.write_text(text.replace("ArgumentPack = ArgumentPack", "Nested = error(\"not available\") // ArgumentPack"))
            (scripts / "ZZLateOwner.kt").write_text(
                "package external.operators\n// " + "x" * 16_384 + "\nclass Outer { class Nested }\n")
        filepath = scripts / f"{kind}.kt"
        if kind and filepath.is_file():
            package, _, body = filepath.read_text().partition("\n")
            filepath.unlink()
            (scripts / f"ZZOmitted{kind}.kt").write_text(package + "\n// " + "x" * 16_384 + "\n" + body)
        capture = {
            "typed_capture": "val captured: Int = 7\n",
            "atomic_capture": "val captured = 7\n",
            "opaque_capture": "val captured = packedArgument(3) + packedArgument(4)\n",
            "continuation_capture": "val captured = cachedArgument\n    + deriveArgument(4)\n",
            "utf16": "// Previous authored characters 🎮 正常\n",
        }.get(kind, "")
        content = "package test.project\nimport proof.arguments.*\n" + capture + "val chosen = " + code + "\n"
        buffer = root / "buffer.kt"
        buffer.write_text(content)
        output = root / "selected"
        output.mkdir()
        offset = len(content[:content.index("budgetLambda")].encode("utf-16-le")) // 2
        proof = []
        files, complete, proven = host.project_sources(
            project, ["res://scripts/debug_store.kt"], output, [buffer], caret=("budgetLambda",),
            lookup=f"{offset}:{offset + len('budgetLambda')}", budget_proof=proof)
        print(f"{label}: complete={complete} proven={proven} selected={len(files)}", flush=True)
        assert not complete and len(files) == 256 and proven == bool(proof) == (expected if candidate else baseline), label

if candidate:
    parse = host.closed_lambda_dependencies
    assert parse("callee(" + "true, " * 2000 + "!unsupported)") is None
    assert parse("(((((((((2)))))))))") is None
    assert parse("value++ + 3") is None
    assert parse("item -> (holder(item)?.values?.get(0) ?: 0) + item") == {
        "item", "invoke", "holder", "values", "get", "plus"
    }
    print("lexer_limits=true operators_exact=true", flush=True)
