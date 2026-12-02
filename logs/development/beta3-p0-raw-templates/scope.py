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
mode = "kbudgetrawtemplates"
dollar = chr(36)

def interpolation(expression):
    return dollar + "{" + expression + "}"

tail = 'budgetLambda { withText { item -> """score "$item"\n' + interpolation("templateRender(item + captured)") + '""" } }'
positional = 'budgetTemplate("""C:\\$templateLabel\n' + interpolation("templateRender(3)") + '""")'
raw_backslash = 'budgetLambda({ withText { item -> """\\' + interpolation("templateRender(item)") + '""" } })'
cases = (
    ("plain_str_control", 'budgetTemplate("note")', "", "", True, True),
    ("plain_raw_control", 'budgetTemplate("""a ""quote""\nstill text""")', "", "", True, True),
    ("multiline_tail_local", tail, "val captured: Int = 7\n", "", False, True),
    ("plain_positional_quoted_path", positional, "", "", False, True),
    ("raw_braced_backslash", raw_backslash, "", "", False, True),
    ("untyped_atomic_capture", tail, "val captured = 7\n", "", False, True),
    ("shadowed_lexical_parameter", tail, "val captured = 7\nval item = templateRender(5)\n", "", False, True),
    ("opaque_free_capture", tail, "val captured = templateRender(7)\n", "", False, False),
    ("higher_overload_omitted", positional, "", "ZTemplateProducer", False, False),
    ("wider_overload_omitted", positional, "", "ZTemplateBroad", False, False),
    ("raw_backslash_binding_omitted", positional, "", "ZTemplateLabel", False, False),
    ("raw_backslash_braced_omitted", raw_backslash, "", "ZTemplateProducer", False, False),
    ("mutation", positional.replace("templateRender(3)", "++mutableArgument"), "", "", False, False),
    ("qualified_path", positional.replace("templateRender(3)", "proof.arguments.templateRender(3)"),
     "", "", False, False),
    ("nested_string_quote", positional.replace("templateRender(3)", 'templateRender("other".length)'),
     "", "", False, False),
    ("multi_dollar_prefix", positional.replace('budgetTemplate(', 'budgetTemplate($$'), "", "", False, False),
    ("raw_closing_quote_suffix_unmodelled", positional.replace('""")', '"""")'), "", "", False, False),
    ("over_part_limit", 'budgetTemplate("""' + "$templateLabel " * 17 + '""")', "", "", False, False),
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
    result = parse('item -> """\\$item ' + interpolation("render(item + captured)") + '"""')
    assert result.names == {"render", "invoke", "plus", "captured"}
    assert result.captures == {"render", "captured"}
    assert parse('"""\\$label"""').captures == {"label"}
    assert parse('"\\$label"').captures == set()
    assert not parse('$$"""' + interpolation("render(1)") + '"""')
    print("lexical_bindings=true raw_backslash_retains_capture=true ordinary_escape_unchanged=true", flush=True)
