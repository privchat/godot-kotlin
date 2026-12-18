"""Replay device, phase and transfer evidence, without starting Godot."""
import json
from pathlib import Path
import sys
from zipfile import ZipFile

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parents[2] / "parity/texture-async-mip-readback"))
from headless_metal import verify
from mip_contract import check_all_cube_faces, check_readback_threads, full_mip_rows, verify_transfers

if not __debug__:
    raise RuntimeError("Assertions required")


def reject(fn, *args):
    try:
        fn(*args)
    except ValueError:
        return
    raise AssertionError("Accepted inconsistent evidence")


with ZipFile(here / "logs.zip") as z:
    for build in ("after", "vulkan", "before"):
        folder = "strict-control-" + build + "/"
        runs = json.loads(z.read(folder + "runs.json"))
        assert len(runs) == 8
        original = build == "before"
        baseline = None
        for lang in ("kotlin", "csharp"):
            for mode in ("safe", "separate", "official", "disabled"):
                key = lang + "-" + mode
                run = runs[key]
                assert run["exit"] == 0 and "--headless" in run["args"]
                text = z.read(folder + key + ".log").decode()
                active = mode in ("safe", "separate")
                verify(text, active, mode == "separate", original,
                       "vulkan" if build == "vulkan" else "metal", archived=False)
                if not active:
                    for marker in ("MIP_THREAD caller=1 render=1", "MIP_CALLBACK caller=1 bytes=340 owned=3",
                                   "CUBE_READBACK bad", "BC_CUBE bad", "OFFSCREEN display=headless rd=true"):
                        reject(verify, text + "\n" + marker, False)
                    continue
                assert check_readback_threads(text, mode, 2)["readback_callbacks"] == 318
                check_all_cube_faces(text)
                verify_transfers(text, not original)
                rows = full_mip_rows(text, original, lang == "kotlin", integers=True, normalized=True)
                assert len(rows) == 106
                if baseline is None:
                    baseline = rows
                assert baseline == rows
                lines = text.splitlines()
                first, second = [i for i, line in enumerate(lines) if line.startswith("MIP_THREAD")]
                for i, j in ((second, first), (first, len(lines)), (second, len(lines))):
                    changed = lines.copy()
                    changed.insert(j, changed.pop(i))
                    reject(check_readback_threads, "\n".join(changed), mode, 2)
        print(build, "4 x 106 GPU rows, 4 device controls, 32 invalid traces rejected")
