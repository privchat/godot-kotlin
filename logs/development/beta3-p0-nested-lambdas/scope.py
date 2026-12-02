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
start = runner.index('                elif mode in ("kbudgetcallarguments", "kbudgetlambdaexpression", "kbudgetnestedlambdas"):')
end = runner.index('                elif mode in budget_references:', start)
fixture = textwrap.dedent(runner[start:end]).removeprefix("el")
mode = "kbudgetnestedlambdas"
nested = "budgetLambda { withArgument { item -> withArgument(2) { other -> item + other } } }"
shadow = "budgetLambda(2) { seed -> withArgument({ item -> deriveArgument(item + seed) }) }"
positional = "budgetLambda({ withArgument { item -> (packedArgument(item) + packedArgument(1))[0] } })"
cases = (
    ("simple_control", "budgetLambda { deriveArgument(3) }", "", "", True, True),
    ("expression_control", "budgetLambda { deriveArgument(deriveArgument(3)).inc() * 2 }", "", "", True, True),
    ("nested_trailing", nested, "", "", False, True),
    ("nested_named_capture", "budgetLambda(2) { seed -> withArgument { item -> deriveArgument(seed + item) } }", "", "", False, True),
    ("nested_positional_shadow", shadow, "val item = deriveArgument(2).inc()\n", "", False, True),
    ("nested_positional_outer", positional, "", "", True, True),
    ("nested_implicit_it", "budgetLambda { withArgument { deriveArgument(it).inc() } }", "", "", False, True),
    ("member_not_a_local_capture", "budgetLambda { withArgument { item -> holderArgument(item)?.values?.get(0) ?: 0 } }",
      "val values = deriveArgument(2).inc()\n", "", False, True),
    ("typed_free_capture", "budgetLambda { withArgument { item -> item + captured } }", "val captured: Int = 9\n", "", False, True),
    ("atomic_free_capture", "budgetLambda { withArgument { item -> item + captured } }", "val captured = 9\n", "", False, True),
    ("opaque_free_capture", "budgetLambda { withArgument { item -> item + captured } }", "val captured = deriveArgument(9)\n", "", False, False),
    ("positional_with_tail", "budgetLambda(withArgument({ value -> value })) { item -> withArgument { item2 -> item + item2 } }",
      "val value = deriveArgument(2).inc()\n", "", False, True),
    ("omitted_nested_helper", nested, "", "ZWithArgument", False, False),
    ("omitted_nested_operator", positional, "", "ZArgumentPlus", True, False),
    ("omitted_nested_argument_owner", nested, "", "ZLambdaHelper", False, True),
    ("mutation", "budgetLambda { withArgument { ++mutableArgument } }", "", "", False, False),
    ("declaration", "budgetLambda { withArgument { item -> val copy = item; copy } }", "", "", False, False),
    ("duplicate_parameters", "budgetLambda { withArgument { item, item -> item } }", "", "", False, False),
    ("nested_template", 'budgetLambda { withArgument { "score $cachedArgument".length } }', "", "", False, False),
    ("typed_parameter_not_modelled", "budgetLambda { withArgument { item: Int -> item } }", "", "", False, False),
    ("destructuring_not_modelled", "budgetLambda { withArgument { (item, other) -> item + other } }", "", "", False, False),
    ("unclosed_nested_block", "budgetLambda { withArgument { item -> item + 1 }", "", "", False, False),
    ("nested_inventory", nested, "", "nested", False, False),
    ("utf16_nested_seed", positional, "// 😃 项目\n", "", True, True),
)
for label, code, prefix, kind, baseline, expected in cases:
    with tempfile.TemporaryDirectory() as directory:
        work = Path(directory).resolve()
        project = work / "project"
        scripts = project / "scripts"
        scripts.mkdir(parents=True)
        (scripts / "chain_middle.kt").touch()
        exec(fixture, {"mode": mode, "project": project})
        if kind == "nested":
            (scripts / "Nested.kt").write_text("/* nested /* comment */ test */\n")
        filepath = scripts / f"{kind}.kt"
        if kind and filepath.is_file():
            package, _, body = filepath.read_text().partition("\n")
            filepath.unlink()
            (scripts / f"ZZOmitted{kind}.kt").write_text(package + "\n// " + "x" * 16_384 + "\n" + body)
        content = "package test.project\nimport proof.arguments.*\n" + prefix + "val chosen = " + code + "\n"
        buffer = work / "buffer.kt"
        buffer.write_text(content)
        output = work / "selected"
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
    dependencies = parse("seed -> withArgument { item -> holderArgument(seed).values[item] + free }")
    assert dependencies.names == {"withArgument", "holderArgument", "values", "get", "invoke", "plus", "free"}
    assert dependencies.captures == {"withArgument", "holderArgument", "free"}
    assert parse(("func { " * 9) + "value" + (" }" * 9)) is None
    assert parse("callee(" + "true, " * 2000 + "!unsupported)") is None
    print("lexical_scopes=true members_are_not_captures=true nesting_limit=true token_limit=true", flush=True)
