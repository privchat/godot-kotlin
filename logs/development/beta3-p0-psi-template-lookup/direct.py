from pathlib import Path
import ast, os, subprocess, sys, textwrap

r=Path(sys.argv[1])
repo=r/"repo"
root=r/"direct-project"
scripts=root/"scripts"
scripts.mkdir(parents=True,exist_ok=True)
(scripts/"chain_middle.kt").touch()
runner=(repo/"parity/editor_tooling.py").read_text()
start=runner.index('                elif mode in ("kbudgetcallarguments", "kbudgetlambdaexpression", "kbudgetnestedlambdas",')
end=runner.index('                elif mode in budget_references:',start)
exec(textwrap.dedent(runner[start:end]).removeprefix("el"),{"project":root,"mode":"kbudgetpsitemplatelookup"})
host=repo/"binding/compiler-tools/editor-completion/host.py"
env=dict(os.environ,GODOT_KOTLIN_COMPLETION_BUILD_DIR=str(r/"psi-build"))
d=chr(36)
cases=(
    ("property", '"😃 value '+d+'templateLabel"', "templateLabel"),
    ("multi_property", d*3+'"""😃 '+d*2+'literal '+d*3+'templateLabel"""', "templateLabel"),
    ("alias_template", '"😃 '+d+'{choose(3)}"', "choose"),
    ("alias_plain", "choose(3)", "choose"),
    ("qualified", '"😃 '+d+'{proof.foreign.templateQualified(3)}"', "templateQualified"),
)
for name, body, word in cases:
 folder=r/"direct"/name
 folder.mkdir(parents=True,exist_ok=True)
 source=folder/"buffer.kt"
 query="package test.project\nimport proof.arguments.*\nimport proof.foreign.templateQualified as choose\nval query = "+body+"\n"
 source.write_text(query)
 offset=len(query[:query.rindex(word)].encode("utf-16-le"))//2
 response=folder/"answer"
 cmd=[host,source,response,root,f"--lookup={offset}:{offset+len(word)}","res://scripts/debug_store.kt"]
 run=subprocess.run(cmd,env=env,capture_output=True,text=True,timeout=22)
 result=response.read_text().splitlines()[:4]
 print(name,run.returncode,result,run.stderr[:500],flush=True)
