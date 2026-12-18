"""Compile original expressions with a noisy namespace and check candidate identities."""
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[3]
HOST = ROOT / "binding/compiler-tools/editor-completion/host.py"
marker = "__godot_kotlin_editor_template_member_42"
with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    project = root / "project"
    scripts = project / "scripts"
    scripts.mkdir(parents=True)
    helper = scripts / "Helpers.kt"
    source = root / "buffer.kt"
    noise = "".join(f"fun describeOther{i}() = {i}\nval heroNickOther{i} = {i}\n" for i in range(11))
    base = "package helpers\nval String.playerNickname: String get() = this\nfun String.describePlayer() = this\n"
    for name, kind, imports, body, extra, wanted in (
        ("call", "String", "import helpers.describePlayer", f"x.{marker}()", "", "1 describePlayer indexed-0.kt 3"),
        ("wrong", "Int", "import helpers.describePlayer", f"x.{marker}()", "", ""),
        ("invisible", "String", "", f"x.{marker}()", "", ""),
        ("alias", "String?", "import helpers.playerNickname as heroNickname", f"x?.{marker}", "", "4 heroNickname indexed-0.kt 2"),
        ("package", "Int", "", f"helpers.{marker}()", "", "1 describeOther10 indexed-0.kt 24"),
        ("overflow", "String", "import helpers.*", f"x.{marker}()", "".join(f"fun String.describeMore{i}() = this\n" for i in range(8)), ""),
    ):
        helper.write_text(base + noise + extra)
        source.write_text('package game\n' + imports + '\nfun probe(x:' + kind + ') = "🧪 ${' + body + '} tail"\n')
        answer = root / name
        prefix = {"alias": "heroNick", "package": "describeOther1"}.get(name, "descri")
        subprocess.run([HOST, source, answer, project, "--prefix=" + prefix, "res://scripts/Probe.kt"], check=True, timeout=40)
        lines = answer.read_text().splitlines()
        options = [row for row in lines if row.startswith(("0 ", "1 ", "4 ", "5 "))]
        print(name, lines[:2], flush=True)
        if not lines or options != ([wanted] if wanted else []):
            raise RuntimeError(name)
