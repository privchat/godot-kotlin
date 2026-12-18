"""Offline verification of both language runs."""
import json
import re
import sys
from pathlib import Path
from run import HERE, MARKS, ref


def natural_trace(text, scene, count, cs):
    frames = (0, 1, 4, 30, 60, 120, 180, 240, 300)
    rows = ref.prefixed(text, "NATURAL ")
    assert len(rows) == len(frames) and "--natural" in text
    previous_frame = elapsed = -1
    previous = [-1] * count
    counters = [0] * 3
    for frame, row in zip(frames, rows):
        match = re.fullmatch(rf"NATURAL {scene} frame={frame} elapsed_us=(\d+) last=(\[.*\]) gc=(.*)", row)
        assert match, row
        stamp, values, gc = match.groups()
        assert int(stamp) > elapsed
        elapsed = int(stamp)
        current = json.loads(values)
        assert len(current) == count
        for old, last in zip(previous, current):
            assert type(last) is int and old <= last <= frame
            if old < previous_frame:
                assert last == old, "Released ID reappeared"
        if cs:
            observed = [int(v) for v in gc.split(",")]
            assert len(observed) == 3 and all(a <= b for a, b in zip(counters, observed))
            counters = observed
        else:
            assert gc == "native"
        previous_frame, previous = frame, current
    assert elapsed >= 4_500_000
    return previous


def verify(out, *, natural=False):
    if not __debug__:
        raise RuntimeError("Assertions required")
    assert (out / "build.log").read_text().rstrip().endswith("[exit 0]")
    expected = json.loads((HERE.parent / "shared_scene_diagnostics.json").read_text())
    prefixes = {scene: prefix for scene, _, prefix, _ in ref.PROBES}
    for key in [*MARKS, "rebind"]:
        scene = key + "_probe"
        traces = []
        for lang in ("csharp", "kotlin"):
            cs = lang == "csharp"
            text = (out / f"{lang}-{key}.log").read_text()
            assert text.rstrip().endswith("[exit 0]") and "--headless" in text
            assert "4.8.stable." + ("mono." if cs else "") + "official.6b1d9928d" in text
            assert "leaked" not in text and "still in use" not in text
            errors = [s for s in text.splitlines() if s.startswith(("ERROR:", "USER ERROR:", "SCRIPT ERROR:"))]
            assert errors == expected.get(scene + "/" + lang, []), errors
            if not cs:
                stats = dict(re.findall(r"(\w+)=(\d+)", next(s for s in text.splitlines() if "instances_alive=" in s)))
                assert stats["instances_alive"] == stats["conn_live"] == stats["conn_handout_live"] == "0"
                assert stats["instance_create"] == stats["instance_free"]
                assert stats["conn_created"] == stats["conn_engine_freed"]
            if key == "rebind":
                assert ref.prefixed(text, "REBIND ") == [f"REBIND cycles=32 baseline={int(cs)} failures=0"]
                continue
            count = {"signal_ownership": 14, "ref_life": 2}.get(key, 1)
            if natural or "--natural" in text:
                last = natural_trace(text, scene, count, cs)
                print(lang, scene, "last observed", last)
            row, = ref.prefixed(text, "LIFETIME ")
            assert re.fullmatch(f"LIFETIME {scene} tracked={count} before=([0-9]+) remaining=0 "
                                f"scene_freed=true barriers={3 if cs else 0} failures=0", row), row
            prefix = prefixes[scene]
            rows = ref.prefixed(text, prefix)
            assert rows[-1] == prefix.rstrip("_") + "_RESULT failures=0"
            traces.append(rows)
        if traces:
            diff = ref.unexpected_trace_difference(scene, *traces)
            assert diff is None, (scene, diff)
    print("PASS 18 runs, 22 targets and 32 receiver replacements per language")


if __name__ == "__main__":
    verify(Path(sys.argv[1]), natural="--natural" in sys.argv[2:])
