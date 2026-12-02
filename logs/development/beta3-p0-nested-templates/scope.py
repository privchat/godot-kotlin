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
mode = "kbudgetnestedtemplates"
dollar = chr(36)

def interpolation(expression):
    return dollar + "{" + expression + "}"

ordinary = ('budgetLambda { withText { item -> "'
            + interpolation('templateRender("note ' + interpolation("item + captured") + '".length)') + '" } }')
raw = ('budgetLambda({ withText { item -> """'
       + interpolation('proof.foreign.templateQualified("""abc $item""".length)') + '""" } })')
double = ('budgetTemplate($$"cost $notABinding $' + interpolation("templateRender(3)") + ' $$templateLabel")')
triple = ('budgetTemplate($$$"""cost $$notABinding\n$$'
          + interpolation("proof.foreign.queryLabel()?.length ?: 0") + ' $$$templateLabel""")')
cases = (
    ("plain_template_control", 'budgetTemplate("' + interpolation("templateRender(7)") + '")', "", "", True, True),
    ("qualified_template_control", 'budgetTemplate("""' + interpolation("proof.foreign.queryLabel()?.length ?: 0") + '""")',
     "", "", True, True),
    ("nested_ordinary_outer_capture", ordinary, "val captured: Int = 7\n", "", False, True),
    ("nested_raw_cross_package", raw, "", "", False, True),
    ("two_dollar_short_and_block", double, "", "", False, True),
    ("three_dollar_short_and_block", triple, "", "", False, True),
    ("opaque_free_capture", ordinary, "val captured = templateRender(7)\n", "", False, False),
    ("ambiguous_free_capture", ordinary, "val captured: Int = 7\nval captured: Int = 8\n", "", False, False),
    ("omitted_nested_helper", ordinary, "val captured = 7\n", "ZTemplateProducer", False, False),
    ("omitted_nested_qualified_call", raw, "", "ZQualifiedTemplate", False, False),
    ("omitted_duplicate_qualified_call", raw, "", "ZQualifiedTemplateBroad", False, False),
    ("omitted_three_dollar_short_name", triple, "", "ZTemplateLabel", False, False),
    ("omitted_three_dollar_block_helper", triple, "", "ZQualifiedLabel", False, False),
    ("nested_mutation", ordinary.replace("item + captured", "++mutableArgument"), "val captured = 7\n", "", False, False),
    ("unclosed_outer", triple.removesuffix('""")'), "", "", False, False),
    ("unclosed_inner", ordinary.replace('}".length', '}.length'), "val captured = 7\n", "", False, False),
    ("over_part_limit", double.replace("$$templateLabel", "$$templateLabel " * 17), "", "", False, False),
    ("over_threshold", triple.replace('$$$"""', '$$$$"""'), "", "", False, False),
    ("utf16_prefix", raw, "// 😃 项目\n", "", False, True),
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
    deps = parse('item -> "quote ' + interpolation('render("note ' + interpolation("item + captured") + '".length)') + '"')
    assert deps.captures == {"render", "captured"}
    assert parse('$$"below $notABinding $$bound"').captures == {"bound"}
    assert parse('$$$"""below $$notABinding $$$bound"""').captures == {"bound"}
    assert parse('$$"$$$bound"').captures == {"bound"}
    assert not parse('$$$$"unsupported interpolation width"')
    nested = "last"
    for _ in range(12):
        nested = '"' + interpolation(nested) + '"'
    assert not parse(nested)
    prefix = 'package proof.graph\nval example = "' + interpolation('render("paper } )".length)') + '"\n'
    after = 'fun visible() = 1\n'
    view = host.source_header((prefix + after).encode(), complete_references=True, complete_names=True)
    assert "visible" in view.names and not view.incomplete_literal
    assert len(host.preserved_mask(prefix + after)) == len(prefix + after)
    assert host.source_header((prefix + 'val value = "$' + '{unclosed\n').encode()).incomplete_literal
    print("lexical_captures=true exact_dollar_threshold=true depth_limit=true census_offsets=true", flush=True)