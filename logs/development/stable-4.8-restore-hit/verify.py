"""Replay restored geometry, location, release, snapshots and callback ownership."""
from pathlib import Path
from zipfile import ZipFile
import json
import subprocess
import sys

here = Path(__file__).resolve().parent
root = here.parents[2]
clip = root / "parity/clip-hover"
sys.path.insert(0, str(clip))
from window_pair import check_embedded, check_routes, READY_GROUPS, expected, ready_order
from mask import expected_snapshots
from mip_contract import check_readback_threads

if not __debug__:
    raise RuntimeError("Assertions required")
official = json.loads((here / "official/official.json").read_text())["official_headless"]
for lang in ("kotlin", "csharp"):
    record = official[lang]
    assert record["passed"] and record["exit"] == 0
    check_embedded((here / f"official/official-{lang}.log").read_text(), stock=True, kotlin=lang=="kotlin")
assert official["kotlin"]["trace"] == official["csharp"]["trace"]
print("Official embedded drops", sum(line.startswith("WINDOW_DROP ") for line in official["kotlin"]["trace"]), flush=True)
order = ready_order([row.split()[1] + ".png" for row in expected(True, layout=True, roundtrip=True)])
assert len(order) == 16
with ZipFile(here / "reference.zip") as ref, ZipFile(here / "logs.zip") as prod:
    for backend in ("metal", "vulkan"):
        for mode in ("safe", "separate"):
            for language in ("kotlin", "csharp"):
                folder = f"{backend}/{language}-{mode}/"
                trace = ref.read(folder + "engine.log").decode()
                assert trace.rstrip().endswith("exit=0") and "ERROR:" not in trace and "leaked" not in trace
                assert f"HEADLESS_LOCAL_{backend.upper()} device= Apple " in trace
                check_routes(trace, kotlin=language == "kotlin", native=False, stock=True, restored=True)
                snapshots = [line for line in trace.splitlines() if line.startswith("LANGUAGE_SNAPSHOT ")]
                assert snapshots == expected_snapshots(READY_GROUPS, order)
                for filename in order:
                    assert ref.read(folder + filename) == ref.read(f"{backend}/csharp-safe/{filename}")
                assert ref.read(folder + "restore.png") != ref.read(folder + "restore_ready.png")
                for name in ("restore_ready", "reenable_ready"):
                    assert ref.read(folder + name + ".png") == ref.read(folder + "normal.png")
                    marker = f"ROUTE_FRAME {name} point=(90, 60) local=(70, 40) matched=true"
                    for change in ("", marker.replace("70, 40", "71, 40"), marker.replace("true", "false")):
                        try:
                            check_routes(trace.replace(marker, change), kotlin=False, native=False, stock=True, restored=True)
                        except ValueError:
                            continue
                        raise AssertionError("Accepted missing or damaged route")
            for name in ("textures-cs", "debug", "release"):
                log = prod.read(f"{backend}/{name}-{mode}.log").decode()
                assert check_readback_threads(log, mode, 2)["readback_callbacks"] == 138
print("128 editor PNGs, 256 snapshots, 48 tampered traces rejected", flush=True)
subprocess.run([sys.executable, "-B", clip / "verify_packed.py", here, "--restored"], check=True)
