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
mode = "kbudgettypedlambdas"
plain = "budgetLambda { withInput { item: VisibleInput -> item.value } }"
qualified = "budgetLambda(2) { seed: Int -> withInput { item: proof.typed.VisibleInput -> item.value + seed } }"
generic = "budgetLambda({ withValues { items: List<VisibleInput?> -> items[0]?.value ?: 0 } })"
with_type = "import proof.typed.VisibleInput\n"
cases = (
    ("simple_control", "budgetLambda { deriveArgument(3) }", "import proof.arguments.deriveArgument\n", "", "", True, True),
    ("untyped_nested_control", "budgetLambda { withInput { item -> item.value } }", "", "", "", True, True),
    ("simple_imported", plain, with_type, "", "", False, True),
    ("fully_qualified", qualified, "", "", "", False, True),
    ("generic_nullable", generic, with_type, "", "", False, True),
    ("generic_qualified", generic.replace("VisibleInput", "proof.typed.VisibleInput"), "", "", "", False, True),
    ("nested_nominal", generic.replace("List<VisibleInput?>", "List<Set<VisibleInput?>?>"), with_type, "", "", False, True),
    ("primitive_outer", "budgetLambda(2) { seed: Int -> seed }", "", "", "", False, True),
    ("explicit_conflicting_imports", plain, with_type + "import proof.alternate.VisibleInput\n", "", "", False, False),
    ("star_conflicting_imports", plain, with_type + "import proof.alternate.*\n", "", "", False, False),
    ("rebound_package_import", qualified, "import proof.typed.VisibleInput as proof\n", "", "", False, False),
    ("rebound_qualified_type", qualified, "", "class proof\n", "", False, False),
    ("omitted_simple_type", plain, with_type, "", "ZVisibleInput", False, False),
    ("omitted_qualified_type", qualified, "", "", "ZVisibleInput", False, False),
    ("omitted_generic_type", generic, with_type, "", "ZVisibleInput", False, False),
    ("destructuring", plain.replace("item: VisibleInput", "(item, other)"), with_type, "", "", False, False),
    ("function_shaped", plain.replace("VisibleInput ->", "(Int) -> Int ->"), "", "", "", False, False),
    ("annotation_syntax", plain.replace("VisibleInput ->", "@SomeType VisibleInput ->"), with_type, "", "", False, False),
    ("utf16_prefix", plain, with_type, "// 😃 项目\n", "", False, True),
    ("annotation_only_type", "budgetLambda { authoredOnly { item: VisibleInput? -> item?.value ?: 0 } }",
     with_type, "", "", False, True),
    ("omitted_annotation_only_type", "budgetLambda { authoredOnly { item: VisibleInput? -> item?.value ?: 0 } }",
     with_type, "", "ZVisibleInput", False, False),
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
            filepath.write_text(package + "\n// " + "x" * 16_384 + "\n" + body)
        if "authoredOnly" in code:
            (scripts / "ZAuthoredOnly.kt").write_text(
                "package proof.arguments\nfun <T> authoredOnly(body: (T?) -> Int): Int = body(null)\n")
            producers = "import proof.arguments.authoredOnly\n"
        else:
            producers = "import proof.arguments.withInput\nimport proof.arguments.withValues\n"
        content = ("package test.project\nimport proof.arguments.budgetLambda\n"
                   + producers + imports + prefix + "val chosen = " + code + "\n")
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
    parsed = host.closed_lambda_dependencies("item: List<proof.typed.VisibleInput?> -> item[0]?.value ?: fallback")
    assert parsed.parameter_types == {"List", "proof.typed.VisibleInput"}
    assert parsed.captures == {"fallback"}
    assert host.closed_lambda_dependencies("item: " + "List<" * 10 + "Int" + ">" * 10 + " -> item") is None
    print("parameter_types_separate=true bounded_type_nesting=true", flush=True)
