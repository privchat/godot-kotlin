import importlib.util
from pathlib import Path
import sys
import tempfile
import textwrap
import time

repo = Path(sys.argv[1]).resolve()
candidate = sys.argv[2] == "candidate"
spec = importlib.util.spec_from_file_location("host", repo / "binding/compiler-tools/editor-completion/host.py")
host = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = host
spec.loader.exec_module(host)
runner = (repo / "parity/editor_tooling.py").read_text()
start = runner.index('                elif mode == "kbudgetcallarguments":')
end = runner.index('                elif mode in budget_references:', start)
fixture = textwrap.dedent(runner[start:end]).removeprefix("el")
mode = "kbudgetcallarguments"
nested = "budgetInvoke<Map<Int, List<(ArgumentPayload) -> Int>?>>(payload = 7)"
paired = "budgetLambda(2) { item -> deriveArgument(item) }"
cases = (
    ("nested_callable", "budgetInvoke", nested, "", False, True),
    ("nested_map", "budgetInvoke", "budgetInvoke<Map<Int, List<ArgumentPayload>>>(7)", "", False, True),
    ("nested_omitted_type", "budgetInvoke", nested, "ArgumentPayload", False, False),
    ("unclosed", "budgetInvoke", "budgetInvoke<Map<Int, List<ArgumentPayload>>(7)", "", False, False),
    ("simple_generic", "budgetInvoke", "budgetInvoke<ArgumentPayload>(7)", "", True, True),
    ("ordinary", "budgetInvoke", "budgetInvoke(7)", "", True, True),
    ("lambda_only", "budgetLambda", "budgetLambda { deriveArgument(3) }", "", False, True),
    ("lambda_literal", "budgetLambda", "budgetLambda { 3 }", "", False, True),
    ("lambda_identifier", "budgetLambda", "budgetLambda { argumentConstant }", "", False, True),
    ("lambda_paired", "budgetLambda", paired, "", True, True),
    ("lambda_omitted_helper", "budgetLambda", paired, "ZLambdaHelper", True, False),
    ("lambda_omitted_implicit_invoke", "budgetLambda", "budgetLambda(2) { item -> argumentDelegate(item) }", "invoke", True, False),
    ("lambda_only_omitted_helper", "budgetLambda", "budgetLambda { deriveArgument(3) }", "ZLambdaHelper", False, False),
    ("lambda_receiver_chain", "budgetLambda", "budgetLambda { deriveArgument(3).inc() }", "", False, False),
    ("lambda_hidden_template", "budgetLambda", 'budgetLambda(2) { item -> deriveArgument("$item") }', "", True, False),
    ("lambda_operators", "budgetLambda", "budgetLambda { 3 + 1 }", "", False, False),
    ("lambda_scoped_names", "budgetLambda", "budgetLambda { val hidden = 3; hidden }", "", False, False),
    ("lambda_nested", "budgetLambda", "budgetLambda { { deriveArgument(3) }() }", "", False, False),
    ("lambda_unclosed", "budgetLambda", "budgetLambda { deriveArgument(3)", "", False, False),
)
for label, symbol, code, omitted, baseline, expected in cases:
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory).resolve()
        project = root / "project"
        scripts = project / "scripts"
        scripts.mkdir(parents=True)
        (scripts / "chain_middle.kt").touch()
        exec(fixture, {"mode": mode, "project": project})
        if omitted == "invoke":
            (scripts / "ZZOmittedInvoke.kt").write_text(
                "package proof.arguments\n// " + "x" * 16_384
                + "\noperator fun ArgumentPayload.invoke(value: Int): Int = value\n")
        elif omitted:
            omitted_file = scripts / (omitted + ".kt")
            package, _, declaration = omitted_file.read_text().partition("\n")
            omitted_file.unlink()
            (scripts / f"ZZOmitted{omitted}.kt").write_text(package + "\n// " + "x" * 16_384 + "\n" + declaration)
        header = "package test.project\nimport proof.arguments.*\nval argumentConstant = 7\nval argumentDelegate = ArgumentPayload()\n"
        content = header + "val chosen = " + code + "\n"
        buffer = root / "buffer.kt"
        buffer.write_text(content)
        output = root / "selected"
        output.mkdir()
        offset = content.index(symbol)
        proof = []
        files, complete, proven = host.project_sources(
            project, ["res://scripts/debug_store.kt"], output, [buffer], caret=(symbol,),
            lookup=f"{offset}:{offset + len(symbol)}", budget_proof=proof)
        print(f"{label}: complete={complete} proven={proven} selected={len(files)}", flush=True)
        assert not complete and len(files) == 256 and proven == bool(proof) == (expected if candidate else baseline), label

if candidate:
    started = time.monotonic()
    assert host.CLOSED_TRAILING_LAMBDA.fullmatch("callee(" + "true, " * 2000 + "!unsupported)") is None
    assert host.CLOSED_TRAILING_LAMBDA.fullmatch('callee(true, 1, -2.5, null, "text")') is not None
    elapsed = round((time.monotonic() - started) * 1000)
    print(f"long_ambiguous_atoms_refused=true elapsed_ms={elapsed}", flush=True)
