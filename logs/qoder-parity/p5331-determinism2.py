#!/usr/bin/env python3
"""P5-331 (matrix 6.5) — scene-log determinism control, second and wider round.

The first control (p5331-determinism.json, 3+2+2 runs) showed the new threaded_probe log is NOT byte-stable while
the already-accepted threaded_load and the non-threaded fileio_probe were. Two runs is a thin denominator for an
absence claim, so this round widens it to 6+6+4 Kotlin runs and adds 3 C# runs of the same shared driver, and it
records the exact algebraic relation between the varying counters instead of only their names.

Run it from anywhere; every path below is absolute:
    PYTHONDONTWRITEBYTECODE=1 python3 /Users/brian/projects/MMORPG/godot-kotlin/logs/qoder-parity/p5331-determinism2.py
"""
import hashlib
import json
import pathlib
import re
import sys

ROOT = pathlib.Path("/Users/brian/projects/MMORPG/godot-kotlin")
OUT = ROOT / "logs" / "qoder-parity"
sys.path.insert(0, str(ROOT))
import dev  # noqa: E402
sys.path.insert(0, str(ROOT / "parity"))
import csharp_reference as H  # noqa: E402

KT = [("threaded_probe", "threaded-probe", "THR_", 6),
      ("threaded_load", "threaded-load", "THREADED_", 6),
      ("fileio_probe", "fileio-probe", "FIO_", 4)]
CS_RUNS = 3
GATED = ["instances_alive", "boundary", "err_invalid_argument", "owned_live", "script_refs_held",
         "conn_live", "conn_handout_live", "cb_held_live", "pending_release"]


def sha(data):
    return hashlib.sha256(data).hexdigest()[:16]


def counters(text):
    # The binding's exit dump, not a driver's mid-scene snapshot: threaded_load also prints THREADED_TAIL_STATE=
    # with the same field names (its own T-d witness), so selecting on `slot_alloc=` alone matches two lines.
    lines = [l for l in text.splitlines() if l.startswith("[godot-kotlin] script counters:")]
    if not lines:
        return None
    assert len(lines) == 1, len(lines)
    return dict(re.findall(r"(\w+)=(-?\d+)", lines[0]))


def cells(text, prefix):
    return [l for l in text.splitlines() if l.startswith(prefix)]


def analyse(runs, prefix):
    blobs = [r["bytes"] for r in runs]
    texts = [b.decode() for b in blobs]
    cellsets = [cells(t, prefix) for t in texts]
    ctrs = [counters(t) for t in texts]
    result = {"runs": len(runs), "exit_codes": [r["exit"] for r in runs],
              "byte_identical": len(set(blobs)) == 1,
              "cells_identical": all(c == cellsets[0] for c in cellsets),
              "cell_line_count": len(cellsets[0]),
              "shas": [sha(b) for b in blobs], "sizes": sorted({len(b) for b in blobs})}
    if all(c is not None for c in ctrs):
        keys = sorted(ctrs[0])
        assert all(sorted(c) == keys for c in ctrs), "the counter field SET changed between runs"
        varying = {k: sorted({c[k] for c in ctrs}, key=int) for k in keys if len({c[k] for c in ctrs}) > 1}
        result["total_counter_fields"] = len(keys)
        result["varying_counter_fields"] = varying
        result["varying_field_count"] = len(varying)
        result["gated_all_zero"] = all(c[k] == "0" for c in ctrs for k in GATED)
        result["gated_values"] = {k: sorted({c[k] for c in ctrs}) for k in GATED}
        # The signature under test: every extra poll of the 2-argument load_threaded_get_status carves exactly
        # three slots (one per argument at NodeAccess.kt:528-533, one return slot at :542) and one return slot.
        # If the ONLY thing that varies is a whole number of those polls, alloc - 3*carved is a run invariant.
        inv = sorted({int(c["slot_alloc"]) - 3 * int(c["slot_return_carved"]) for c in ctrs})
        result["alloc_minus_3x_return_carved"] = inv
        result["alloc_equals_destroyed"] = all(c["slot_alloc"] == c["slot_destroyed"] for c in ctrs)
        result["slot_alloc_values"] = sorted({int(c["slot_alloc"]) for c in ctrs})
        result["slot_return_carved_values"] = sorted({int(c["slot_return_carved"]) for c in ctrs})
        result["ref_destroy_values"] = sorted({int(c["ref_destroy"]) for c in ctrs})
        result["ref_take_values"] = sorted({int(c["ref_take"]) for c in ctrs})
        pairs = sorted({(int(c["slot_alloc"]), int(c["ref_destroy"])) for c in ctrs})
        result["alloc_ref_destroy_pairs"] = [list(p) for p in pairs]
        result["ref_destroy_independent_of_alloc"] = len({a for a, _ in pairs}) < len(pairs)
    else:
        result["total_counter_fields"] = 0
        result["varying_counter_fields"] = {}
        result["varying_field_count"] = 0
    return result


def main():
    report = {"root": str(ROOT), "kotlin": {}, "csharp": {}}
    for scene, name, prefix, times in KT:
        runs = []
        for i in range(1, times + 1):
            error = None
            try:
                dev.run_scene(scene, name, expected=prefix + "RESULT failures=0")
            except RuntimeError as exc:
                error = str(exc)
            log = dev.LOGS / (name + ".log")
            data = log.read_bytes()
            archive = OUT / f"p5331-det2-{scene}-{i}.log"
            archive.write_bytes(data)
            # dev.execute writes its own trailer (dev.py:55), not the C# harness's `[exit N]` one (csharp_reference.py:372).
            exit_code = int(re.search(r"DEVELOPMENT_EXIT_CODE=(-?\d+)\s*$", data.decode()).group(1))
            runs.append({"exit": exit_code, "bytes": data, "error": error})
            print(f"{name} run {i}: exit={exit_code} error={error}", flush=True)
        report["kotlin"][scene] = analyse(runs, prefix)
        r = report["kotlin"][scene]
        print(f"{scene} byte_identical={r['byte_identical']} cells_identical={r['cells_identical']} "
              f"varying={r['varying_field_count']}/{r['total_counter_fields']} "
              f"{sorted(r['varying_counter_fields'])}", flush=True)

    binary = H.WORK / "editor" / "Godot_mono.app" / "Contents" / "MacOS" / "Godot"
    project = H.WORK / "project"
    assert binary.exists() and (project / "scene" / "threaded_probe.tscn").exists(), "the C# work project is gone"
    env = H.dotnet_env()
    runs = []
    for i in range(1, CS_RUNS + 1):
        archive = OUT / f"p5331-det2-cs-threaded_probe-{i}.log"
        code, _, secs = H.run([str(binary), "--headless", "--path", str(project), "--quit-after", "600",
                               "res://scene/threaded_probe.tscn"], archive, env=env, timeout=600)
        runs.append({"exit": code, "bytes": archive.read_bytes(), "error": None})
        print(f"csharp threaded_probe run {i}: exit={code} seconds={secs}", flush=True)
    report["csharp"]["threaded_probe"] = analyse(runs, "THR_")
    r = report["csharp"]["threaded_probe"]
    print(f"csharp threaded_probe byte_identical={r['byte_identical']} cells_identical={r['cells_identical']}",
          flush=True)

    (OUT / "p5331-determinism2.json").write_text(json.dumps(report, indent=2) + "\n")
    print("WROTE p5331-determinism2.json", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())