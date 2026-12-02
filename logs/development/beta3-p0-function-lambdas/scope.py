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
mode = "kbudgetfunctionlambdas"
ordinary = "budgetLambda { withCallback { transform: (item: CallbackInput) -> Int -> transform(CallbackInput(3)) } }"
receiver = ("budgetLambda(3) { seed -> withReceiver { transform: proof.callback.CallbackInput.() "
            "-> Int -> transform(CallbackInput(seed)) } }")
nested = ("budgetLambda({ withNested { transform: (((CallbackInput) -> Int) -> Int)? "
          "-> transform?.invoke { it.value } ?: 0 } })")
cases = (
    ("nominal_control", "budgetLambda(3) { seed: Int -> seed }", "", "", "", True, True),
    ("ordinary_named_type_parameter", ordinary, "", "", "", False, True),
    ("fully_qualified_function_receiver", receiver, "", "", "", False, True),
    ("nested_nullable_positional", nested, "", "", "", False, True),
    ("generic_with_function_argument", nested.replace("(((CallbackInput) -> Int) -> Int)?", "List<(CallbackInput) -> Int?>"),
     "", "", "", False, True),
    ("same_spelling_type_label_unused", ordinary.replace("item:", "ManyLabels:"), "", "", "", False, True),
    ("nested_two_function_types", ordinary.replace("item: CallbackInput", "item: (CallbackInput) -> Int, label: (String) -> Int"),
     "", "", "", False, True),
    ("omitted_input_type", ordinary, "", "", "ZCallbackInput", False, False),
    ("omitted_qualified_receiver_type", receiver, "", "", "ZCallbackInput", False, False),
    ("omitted_nested_input_type", nested, "", "", "ZCallbackInput", False, False),
    ("omitted_higher_order_helper", nested, "", "", "ZCallbackProducers", False, False),
    ("explicit_conflicting_input", ordinary, "import proof.alternate.CallbackInput\n", "", "", False, False),
    ("qualified_root_shadow", receiver, "", "class proof\n", "", False, False),
    ("qualified_root_aliased", receiver, "import proof.callback.CallbackInput as proof\n", "", "", False, False),
    ("qualified_root_wildcard", receiver, "import proof.alternate.*\n", "", "", False, False),
    ("unsupported_suspend", ordinary.replace("(item:", "suspend (item:"), "", "", "", False, False),
    ("unsupported_nested_suspend", nested.replace("((CallbackInput) -> Int)", "(suspend (CallbackInput) -> Int)"),
     "", "", "", False, False),
    ("unsupported_context", ordinary.replace("(item:", "context(CallbackInput) (item:"), "", "", "", False, False),
    ("unsupported_type_annotation", ordinary.replace("(item:", "@Complex (item:"), "", "", "", False, False),
    ("utf16_prefix", receiver, "", "// 😃 项目\n", "", False, True),
)
for label, code, imports, prefix, omitted, baseline, expected in cases:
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
        content = ("package test.project\nimport proof.arguments.budgetLambda\n"
                   "import proof.arguments.withCallback\nimport proof.arguments.withReceiver\n"
                   "import proof.arguments.withNested\nimport proof.callback.CallbackInput\n"
                   + imports + prefix + "val chosen = " + code + "\n")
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
    parsed = parse("transform: ((item: proof.callback.Input) -> Result)? -> transform?.invoke(input)")
    assert parsed.parameter_types == {"proof.callback.Input", "Result"}
    assert parsed.captures == {"input"}
    assert "item" not in parsed.names
    assert not parse("f: " + "(" * 12 + "(Int) -> Int" + ")" * 12 + " -> f(1)")
    print("parameter_labels_not_dependencies=true deferred_function_binding=true bounded_type_nesting=true", flush=True)
