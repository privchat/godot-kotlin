"""Replay the headless controls used by the native texture gates."""
import json
from pathlib import Path
import sys
from zipfile import ZipFile

if not __debug__:
    raise RuntimeError("Assertions required")
here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parents[2] / "parity/texture-async-mip-readback"))
from headless_metal import verify
from mip_contract import full_mip_rows, verify_transfers

with ZipFile(here / "logs.zip") as z:
    def read(name):
        return z.read("budget106-" + name).decode()

    for build in ("after", "vulkan"):
        original = False
        inputs = json.loads(read(build + "/inputs.json"))
        assert inputs["kotlin/addons/godot-kotlin/bin/debug/libgodot_kotlin_binding.dylib"].startswith("d5432ab13bf15e1f")
        runs = json.loads(read(build + "/runs.json"))
        reference = None
        assert len(runs) == 8
        for lang in ("kotlin", "csharp"):
            for mode in ("safe", "separate", "disabled", "official"):
                key = lang + "-" + mode
                text = read(build + "/" + key + ".log")
                assert runs[key]["exit"] == 0 and "--headless" in runs[key]["args"]
                enabled = mode in ("safe", "separate")
                verify(text, enabled, mode == "separate", original, "vulkan" if build == "vulkan" else "metal", archived=False)
                if not enabled:
                    continue
                verify_transfers(text, not original)
                rows = full_mip_rows(text, original, lang == "kotlin", integers=True, normalized=True)
                assert len(rows) == 106
                if reference is None:
                    reference = rows
                assert rows == reference
                for damaged in (text.replace(rows[-24], rows[-23]), text.replace(rows[-1], ""), text.replace(rows[-1], rows[-1] + "\n" + rows[-1]),
                                text.replace(rows[-1], rows[-1].replace("sync=true", "sync=false"))):
                    try:
                        full_mip_rows(damaged, original, lang == "kotlin", integers=True, normalized=True)
                    except ValueError:
                        continue
                    raise AssertionError("Invalid normalized transfer accepted")
        print(build, "4 x 106 rows and four disabled controls")

report = json.loads((here / "editor-source-root-completion.json").read_text())
assert report["passed"] and len(report["records"]) == 9
assert sum(len(row["workflows"][0]) for row in report["records"]) == 66
for row in report["records"]:
    assert row["disk_preserved"] and row["editor_exit"] == 0 and row["passed"]
    assert all(row["workflows"][0].values())
    assert "SOURCE_ROOT_COMPLETION " in (here / row["log"]).read_text()
print("Source roots: 9 profiles and 66 checks")
runner = (here / "runner.log").read_text()
assert "OVERLOAD_JUMP_RESULT sessions=9 failures=0" in runner
logs = list(here.glob("kcaretoverload-*.log"))
assert len(logs) == 9
rows = []
for log in logs:
    raw = log.read_text()
    assert "KOTLIN_OVERLOAD_JUMP_RESULT failures=0" in raw
    rows.extend(line for line in raw.splitlines() if line.startswith("KOTLIN_OVERLOAD_JUMP case="))
assert len(rows) == 15
for line in rows:
    assert "buffer_unchanged=true" in line and line in runner
    assert "BAny.kt" not in line
    assert line.split()[2].split("=")[1] == line.split()[3].split("=")[1]
print("CodeEdit navigation: 9 sessions and 15 targets/refusals")
