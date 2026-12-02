import importlib.util
from pathlib import Path
import sys
import tempfile

repo = Path(sys.argv[1]).resolve()
candidate = sys.argv[2] == "candidate"
spec = importlib.util.spec_from_file_location("host", repo / "binding/compiler-tools/editor-completion/host.py")
host = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = host
spec.loader.exec_module(host)
runner = (repo / "parity/editor_tooling.py").read_text()
start = runner.index('                elif mode in ("kbudgetconstructedcallreceiver", "kbudgetrenamedcallreceiver",')
end = runner.index('                elif mode == "kbudgetcallarguments":', start)
fixture = "\n".join(line.removeprefix(" " * 16) for line in runner[start:end].splitlines()).removeprefix("el")
mode = "kbudgetqualifiedcallreceiver"
actual = "BudgetConstructedReceiver"
receiver = f"proof.constructed.{actual}"
direct = f"val result = {receiver}().constructedPick(7)\n"
def function(call, parameters=""):
    return f"fun inspect({parameters}): Int {{\n    return {call}\n}}\n"

cases = (
    ("omitted_property_expected_type", direct.replace("val result", "val result: LateExpected"), "expected", False, False),
)
for label, source, kind, baseline, expected in cases:
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory).resolve()
        project = root / "project"
        scripts = project / "scripts"
        scripts.mkdir(parents=True)
        (scripts / "chain_middle.kt").touch()
        exec(fixture, {"mode": mode, "project": project})
        header = "package test.project\nimport proof.constructed.constructedPick\n"
        if kind == "expected":
            (scripts / "ZZLateExpected.kt").write_text(
                "package test.project\n// " + "x" * 16_384 + "\ntypealias LateExpected = Int\n")
        if kind == "ordinary":
            header += f"import {receiver}\n"
        if kind == "alias":
            header += f"import {receiver} as SelectedReceiver\n"
        if kind == "no_extension_import":
            header = "package test.project\n"
        if kind == "namespace":
            (scripts / "ZZCompetingNamespace.kt").write_text(
                "package proof\n// " + "x" * 16_384 + "\nobject constructed\n")
        if kind == "default_namespace":
            (scripts / "ZZDefaultNamespace.kt").write_text("// " + "x" * 16_384 + "\nobject proof\n")
        if kind == "root_import":
            header += "import unrelated.root.proof\n"
        if kind == "wildcard":
            header += "import unrelated.root.*\n"
        if kind == "other_leaf":
            header += f"import unrelated.root.{actual}\n"
            (scripts / "UnrelatedLeaf.kt").write_text(f"package unrelated.root\nclass {actual}\n")
        if kind == "upper_root":
            owner = scripts / "ReceiverOwner.kt"
            owner.write_text(owner.read_text().replace("package proof.", "package Proof."))
        if kind == "factory":
            (scripts / "ZZCompetingFactory.kt").write_text(
                "package proof.constructed\n// " + "x" * 16_384
                + f"\nfun {actual}(): OtherReceiver = OtherReceiver()\n")
        if kind in ("owner", "extension"):
            name = "ReceiverOwner" if kind == "owner" else "ReceiverExtension"
            containing = scripts / f"{name}.kt"
            package, _, body = containing.read_text().partition("\n")
            containing.unlink()
            (scripts / f"ZZ{name}.kt").write_text(package + "\n// " + "x" * 16_384 + "\n" + body)
        if kind == "package":
            (scripts / "Unknown.kt").write_text("package ambiguous.\nconstructed\n")
        if kind == "nested":
            (scripts / "Nested.kt").write_text("/* nested /* comment */ note */\n")
        if kind == "shadowed":
            (scripts / "Shadowed.kt").write_text("package test.project\nobject proof\n")
        content = header + source
        buffer = root / "buffer.kt"
        buffer.write_text(content)
        output = root / "selected"
        output.mkdir()
        offset = content.index(".constructedPick(") + 1
        proof = []
        files, complete, proven = host.project_sources(
            project, ["res://scripts/debug_store.kt"], output, [buffer], caret=("constructedPick",),
            lookup=f"{offset}:{offset + len('constructedPick')}", budget_proof=proof)
        print(f"{label}: complete={complete} proven={proven} selected={len(files)}", flush=True)
        assert not complete and len(files) == 256 and proven == bool(proof) == (expected if candidate else baseline), label
