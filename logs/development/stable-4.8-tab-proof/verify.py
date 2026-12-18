from pathlib import Path
import json

if not __debug__:
    raise RuntimeError("Assertions required")
here = Path(__file__).resolve().parent
assert len({line.split()[0] for line in (here / "hosts.txt").read_text().splitlines()}) == 3
for name in ("official", "control", "local"):
    folder = here / name
    report = json.loads((folder / "editor-source-root-completion.json").read_text())
    row, = report["records"]
    assert report["passed"] and row["passed"] and row["editor_exit"] == 0 and row["disk_preserved"]
    text = (folder / row["log"]).read_text()
    assert ("4.8.stable." + ("official" if name == "official" else "kotlin_passive") + ".6b1d9928d") in text
    assert text.rstrip().endswith("[exit 0]") and "ERROR:" not in text and "leaked at exit" not in text
    tab = "ProbeScriptTab" if name == "local" else "ScriptTextEditor"
    receipt = 'false options=[]' if name == "local" else 'true options=["tabProbe"]'
    assert [s for s in text.splitlines() if s.startswith("TAB_")] == [
        f"TAB_TYPE {tab} path=res://scripts/chain_base.kt", "TAB_REQUEST dispatched=" + receipt]
    results = [json.loads(s.partition(" ")[2]) for s in text.splitlines() if s.startswith("SOURCE_ROOT_COMPLETION ")]
    assert results == row["workflows"] == [dict.fromkeys("parameter alias type dirty completion dispatch preserved closed recovered".split(), True)]
    print(name, receipt, "passed")
