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
mode = "kbudgetqualifiedtemplates"
dollar = chr(36)

def interpolation(expression):
    return dollar + "{" + expression + "}"

tail = 'budgetLambda { withText { item -> "score ' + interpolation("proof.foreign.templateQualified(item + captured)") + '" } }'
positional = 'budgetTemplate("""path $templateLabel\n' + interpolation("proof.foreign.queryLabel()?.length ?: 0") + '""")'
member = 'budgetLambda({ withText { item -> "score ' + interpolation("box?.format(item) ?: 0") + '" } })'
cases = (
    ("plain_template_control", 'budgetTemplate("' + interpolation("templateRender(7)") + '")', "", "", True, True),
    ("raw_template_control", 'budgetTemplate("""' + interpolation("templateRender(7)") + '""")', "", "", True, True),
    ("qualified_function_in_tail_lambda", tail, "val captured: Int = 7\n", "", False, True),
    ("raw_positional_qualified_safe_chain", positional, "", "", False, True),
    ("safe_local_extension", member, "val box: TemplateBox? = null\n", "", False, True),
    ("plain_local_extension", member.replace("box?.format", "box.format"), "val box: TemplateBox = TemplateBox(4)\n",
     "", False, True),
    ("typed_implicit_qualification_shadow", tail, "val captured = 7\nval proof: TemplateBox = TemplateBox(4)\n", "", False, True),
    ("opaque_implicit_qualification_shadow", tail, "val captured = 7\nval proof = TemplateBox(4)\n", "", False, False),
    ("opaque_other_capture", tail, "val captured = templateRender(7)\n", "", False, False),
    ("preferred_foreign_overload_omitted", tail, "val captured = 7\n", "ZQualifiedTemplate", False, False),
    ("fallback_foreign_overload_omitted", tail, "val captured = 7\n", "ZQualifiedTemplateBroad", False, False),
    ("raw_chain_root_omitted", positional, "", "ZQualifiedLabel", False, False),
    ("local_extension_omitted", member, "val box: TemplateBox? = null\n", "ZTemplateFormat", False, False),
    ("local_receiver_class_omitted", member, "val box: TemplateBox? = null\n", "ZTemplateBox", False, False),
    ("mutation", positional.replace("proof.foreign.queryLabel()?.length ?: 0",
                                     "proof.foreign.templateQualified(++mutableArgument)"), "", "", False, False),
    ("nested_literals", positional.replace("proof.foreign.queryLabel()?.length ?: 0",
                                      'proof.foreign.templateQualified("other".length)'), "", "", False, False),
    ("quoted_identifier_not_modelled", positional.replace("queryLabel", chr(96) + "query label" + chr(96)), "", "", False, False),
    ("over_qualification_limit", positional.replace("proof.foreign", ".".join(["wide"] * 17)), "", "", False, False),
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
    result = parse('item -> "quote ' + interpolation("proof.foreign.render(item) + box?.width ?: 0") + '"')
    assert result.captures == {"proof", "box"}
    assert result.qualified == {("proof", "foreign", "render")}
    assert dict(host.qualified_declarations(result.qualified)) == {"foreign": "proof", "render": "proof.foreign"}
    assert not parse('"' + interpolation(".".join(["wide"] * 18)) + '"')
    print("qualified_inventory=true safe_member_is_lexical=true bounded_package_segments=true", flush=True)
