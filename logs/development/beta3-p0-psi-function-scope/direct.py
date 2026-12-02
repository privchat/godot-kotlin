import os
from pathlib import Path
import subprocess
import sys
import textwrap

root = Path(sys.argv[1])
repo = root / "repo"
project = root / "direct-project"
scripts = project / "scripts"
scripts.mkdir(parents=True, exist_ok=True)
(scripts / "chain_middle.kt").touch()
runner = (repo / "parity/editor_tooling.py").read_text()
start = runner.index('                elif mode in ("kbudgetcallarguments", "kbudgetlambdaexpression", "kbudgetnestedlambdas",')
end = runner.index('                elif mode in budget_references:', start)
exec(textwrap.dedent(runner[start:end]).removeprefix("el"), {"project": project, "mode": "kbudgetpsifunctionscope"})
d = chr(36)
prefix = ("package test.project\nimport proof.arguments.*\nimport proof.lexical.LexicalItem as ChosenItem\n"
          "import proof.lexical.decorate as finish\nimport proof.lexical.importedCaption as caption\n")
parameter = 'fun describe(item: ChosenItem): String = "😃 '+d+'{item.rank(3)}"\n'
block = ('fun describe(): String {\n    val item: ChosenItem = ChosenItem("item")\n'
         '    return "😃 '+d+'{item.rank(3)}"\n}\n')
local = 'fun describe(): String {\n    val caption: String = "local"\n    return "😃 $caption"\n}\n'
explicit = ('class LocalModel {\n    fun rank(value: Int): Int = value\n    fun rank(value: Any): Int = 0\n'
            '    fun describe(): String = "😃 '+d+'{this.rank(3)}"\n}\n')
safe = 'fun describe(item: ChosenItem?): String = "😃 '+d+'{item?.label ?: 0}"\n'
alias = 'fun describe(item: ChosenItem): String = "😃 '+d+'{item.finish(3)}"\n'
cases = (
    ("parameter", parameter, "rank", "ZLexicalModel.kt", 3),
    ("block", block, "rank", "ZLexicalModel.kt", 3),
    ("local", local, "caption", "buffer.kt", 7),
    ("this", explicit, "rank", "buffer.kt", 7),
    ("safe", safe, "label", "ZLexicalModel.kt", 2),
    ("alias", alias, "finish", "ZLexicalDecorator.kt", 2),
    ("var", block.replace("val item:", "var item:"), "rank", "", 0),
    ("untyped", block.replace("item: ChosenItem", "item"), "rank", "", 0),
    ("labelled", explicit.replace("this.rank", "this@LocalModel.rank"), "rank", "", 0),
)
host = repo / "binding/compiler-tools/editor-completion/host.py"
for name, body, word, expected, line in cases:
    folder = root / "direct" / name
    folder.mkdir(parents=True, exist_ok=True)
    source = folder / "buffer.kt"
    answer = folder / "answer"
    text = prefix + body
    source.write_text(text)
    start = len(text[:text.rindex(word)].encode("utf-16-le")) // 2
    args = [host, source, answer, project, f"--lookup={start}:{start + len(word)}", "res://scripts/debug_store.kt"]
    invoke = subprocess.run(args, capture_output=True, text=True, timeout=24)
    result = answer.read_text().splitlines()
    selected = sum(line.startswith("GUARD\t") for line in result)
    correct = (not result if not expected else len(result) > 1 and result[1].endswith(f" {line}") and
               (f"buffer.kt {line}" in result[1] if expected == "buffer.kt" else any("\tres://scripts/" + expected in row for row in result)))
    print(f"{name} rc={invoke.returncode} selected={selected} correct={correct} result={result[:2]}", flush=True)
    if invoke.stderr:
        print(invoke.stderr[:500], flush=True)
