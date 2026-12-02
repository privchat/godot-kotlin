import os
from pathlib import Path
import subprocess
import sys
import textwrap

root = Path(sys.argv[1])
repo = root / "repo"
project = root / "direct-large-project"
scripts = project / "scripts"
scripts.mkdir(parents=True, exist_ok=True)
(scripts / "chain_middle.kt").touch()
runner = (repo / "parity/editor_tooling.py").read_text()
start = runner.index('                elif mode in ("kbudgetcallarguments", "kbudgetlambdaexpression", "kbudgetnestedlambdas",')
end = runner.index("                elif mode in budget_references:", start)
exec(textwrap.dedent(runner[start:end]).removeprefix("el"),
     {"project": project, "mode": "kbudgetpsitemplatelookup"})
for index in range(800):
    (scripts / f"Extra{index:04}.kt").write_text(f"package proof.arguments\nclass Extra{index:04}\n")
buffer = root / "direct-large-active"
buffer.mkdir(exist_ok=True)
source = buffer / "buffer.kt"
out = buffer / "answer"
text = ('package test.project\nimport proof.arguments.*\nimport proof.foreign.templateQualified as choose\n'
        + 'val query = """😃 ' + chr(36) + '{choose(3)}"""\n')
source.write_text(text)
start = len(text[:text.rindex("choose")].encode("utf-16-le")) // 2
host = repo / "binding/compiler-tools/editor-completion/host.py"
env = dict(os.environ, GODOT_KOTLIN_COMPLETION_LARGE_INDEX="1", GODOT_KOTLIN_COMPLETION_LARGE_INDEX_MIB="12")
args = [host, source, out, project, f"--lookup={start}:{start + 6}", "res://scripts/debug_store.kt"]
subprocess.run(args, check=True, env=env, timeout=30)
answer = out.read_text()
selected = sum(line.startswith("GUARD\t") for line in answer.splitlines())
assert selected == 768 and "\tres://scripts/ZQualifiedTemplate.kt" in answer
prefer = scripts / "ZQualifiedTemplate.kt"
before = prefer.read_text()
try:
    package, _, declaration = before.partition("\n")
    prefer.rename(scripts / "ZZOmittedQualifiedTemplate.kt")
    omitted = scripts / "ZZOmittedQualifiedTemplate.kt"
    omitted.write_text(package + "\n// " + "x" * 16_384 + "\n" + declaration)
    subprocess.run(args, check=True, env=env, timeout=30)
    assert out.read_text() == "", "truncated PSI closure accepted the broader overload"
finally:
    omitted.unlink()
    prefer.write_text(before)
print(f"PSI_LARGE files={len(list(scripts.glob('*.kt')))} selected={selected} exact=true omitted_preferred_refused=true")
