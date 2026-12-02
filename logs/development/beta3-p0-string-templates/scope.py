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
mode = "kbudgetstringtemplates"
dollar = chr(36)

def interpolation(expression):
    return dollar + "{" + expression + "}"

tail = 'budgetLambda { withText { item -> "score $item ' + interpolation("templateRender(item + captured)") + '" } }'
positional = 'budgetTemplate("text $templateLabel ' + interpolation("templateRender(3)") + '")'
escaped = 'budgetLambda({ withText { item -> "\\$notABinding ' + interpolation("templateRender(item)") + '" } })'
cases = (
    ("plain_string_control", 'budgetTemplate("note")', "", "", True, True),
    ("tail_local_and_shorthand", tail, "val captured: Int = 7\n", "", False, True),
    ("plain_positional_interpolation", positional, "", "", True, True),
    ("escaped_and_positional_lambda", escaped, "", "", False, True),
    ("untyped_atomic_free_value", tail, "val captured = 7\n", "", False, True),
    ("shadowed_lexical_parameter", tail, "val captured = 7\nval item = templateRender(5)\n", "", False, True),
    ("opaque_free_value", tail, "val captured = templateRender(7)\n", "", False, False),
    ("higher_overload_omitted", positional, "", "ZTemplateProducer", True, False),
    ("wider_overload_omitted", positional, "", "ZTemplateBroad", True, False),
    ("shorthand_declaration_omitted", positional, "", "ZTemplateLabel", True, False),
    ("omitted_producer_inside_lambda", tail, "val captured = 7\n", "ZTemplateProducer", False, False),
    ("unmodelled_mutation", positional.replace("templateRender(3)", "++mutableArgument"), "", "", True, False),
    ("unmodelled_qualified_expression", positional.replace("templateRender(3)", "proof.arguments.templateRender(3)"),
     "", "", True, False),
    ("unmodelled_nested_quote", positional.replace("templateRender(3)", 'templateRender("other".length)'),
     "", "", True, False),
    ("unmodelled_raw_template", positional.replace('"', '"""'), "", "", True, False),
    ("too_many_interpolations", 'budgetTemplate("' + "$templateLabel " * 17 + '")', "", "", True, False),
    ("utf16_prefix", tail, "// 😃 项目\nval captured: Int = 7\n", "", False, True),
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
        target = code.partition("(")[0].partition(" ")[0]
        offset = len(content[:content.index(target, content.index("val chosen"))].encode("utf-16-le")) // 2
        proof = []
        files, complete, proven = host.project_sources(
            project, ["res://scripts/debug_store.kt"], output, [buffer], caret=(target,),
            lookup=f"{offset}:{offset + len(target)}", budget_proof=proof)
        print(f"{label}: complete={complete} proven={proven} selected={len(files)}", flush=True)
        assert not complete and len(files) == 256 and proven == bool(proof) == (expected if candidate else baseline), label

if candidate:
    parse = host.closed_lambda_dependencies
    result = parse('item -> "\\$notABinding $item ' + interpolation("render(item + captured)") + '"')
    assert result.names == {"render", "invoke", "plus", "captured"}
    assert result.captures == {"render", "captured"}
    assert not parse('"' + interpolation("proof.render(3)") + '"')
    assert not parse('"' + interpolation("val unrelated = captured") + '"')
    assert not parse('"' + interpolation("item -> item") + '"')
    print("lexical_bindings=true escaped_dollar_is_literal=true bounded_template_parts=true", flush=True)
