from pathlib import Path
import ast
import importlib.util
import sys
import tempfile
import textwrap

repo = Path(sys.argv[1])
source = repo / "binding/compiler-tools/editor-completion/host.py"
spec = importlib.util.spec_from_file_location("host", source if sys.argv[2] == "after" else Path(sys.argv[3]))
host = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = host
spec.loader.exec_module(host)
runner = (repo / "parity/editor_tooling.py").read_text()
begin = runner.index("                elif mode in budget_references:\n")
end = runner.index("                elif mode ==", begin + 1)
construction = textwrap.dedent(runner[begin:end]).removeprefix("el")
assert ast.parse(construction)
mode = "kbudgetqualifiedaliasreference"
patched = sys.argv[2] == "after"

cases = (
    ("plain", "", "proof.reference.ExternalString<String>", "", True),
    ("rename", "import proof.reference.ExternalString as Selected", "Selected<String>", "", patched),
    ("private", "import proof.reference.ExternalPrivate as Selected", "Selected<String>", "", False),
    ("omitted", "import proof.reference.ExternalLate as Selected", "Selected<String>", "", False),
    ("absent", "import proof.reference.Absent as Selected", "Selected<String>", "", False),
    ("projection", "import proof.reference.ExternalString as Selected", "Selected<out String>", "", False),
    ("arity", "import proof.reference.ExternalString as Selected", "Selected<String, Int>", "", False),
    ("additional", "import proof.reference.ExternalString as Selected", "Selected<String>",
     "val hidden: Selected<String>? = null", False),
    ("collision", "import proof.reference.ExternalString as Selected",
     "Selected<String>", "val Selected = 1", False),
    ("same_name_import", "import proof.reference.ExternalString as Selected\nimport proof.reference.Selected",
     "Selected<String>", "", False),
    ("same_alias_import", "import proof.reference.ExternalString as Selected\nimport proof.reference.ExternalInt as Selected",
     "Selected<String>", "", False),
)
for label, alias_line, type_name, suffix, expected in cases:
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp).resolve()
        project = root / "project"
        scripts = project / "scripts"
        scripts.mkdir(parents=True)
        (scripts / "chain_middle.kt").touch()
        exec(construction, {"mode": mode, "budget_references": {mode}, "project": project})
        buffer = root / "buffer.kt"
        current = (f"package test.project\nimport proof.reference.referencePick\n{alias_line}\n"
                   f"val chosen: {type_name} = ::referencePick\n{suffix}\n")
        buffer.write_text(current)
        offset = current.index("::referencePick") + len("::")
        output = root / "selected"
        output.mkdir()
        budget = []
        selected, complete, proven = host.project_sources(project, ["res://scripts/debug_store.kt"], output,
            [buffer], caret=("referencePick",), lookup=f"{offset}:{offset + len('referencePick')}", budget_proof=budget)
        print(f"{label}: complete={complete} proven={proven} selected={len(selected)}")
        assert proven == expected and bool(budget) == expected and not complete and len(selected) == 256, label
