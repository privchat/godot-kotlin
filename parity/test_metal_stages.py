import unittest

from parity.metal_stages import measure, pixel


def trace(*, concurrent=True):
    rows = []
    for n in range(10):
        base = n * 100 + 1
        for q in range(2):
            start = base if (n % 2 == q) else base + (30 if n < 2 else 10)
            end = start + 6
            fragment = start + (12 if concurrent or n < 2 else 18)
            rgba = ",".join(map(str, pixel(2 * n + q + 1)))
            rows.append(f"METAL_STAGE round={n} queue={q} vertex={start},{end} "
                        f"fragment={fragment},{fragment + 6} pixel={rgba}")
    rows.append("XR_STAGE_OVERLAP controls=2 trials=8 observed=8")
    return "\n".join(rows)


class MetalStageChecks(unittest.TestCase):
    def test_alternating_direction(self):
        self.assertEqual(measure(trace()), [4] * 8)

    def test_overlapping_envelopes_without_stage_overlap(self):
        with self.assertRaises(ValueError):
            measure(trace(concurrent=False))

    def test_invalid_samples(self):
        original = trace()
        for bad in (
            original.replace("vertex=1,7", "vertex=0,7"),
            original.replace("vertex=1,7", f"vertex=1,{2**64 - 1}"),
            original.replace("vertex=31,37", "vertex=15,21"),
            original.replace("pixel=1,34,18,255", "pixel=1,34,19,255"),
            original.replace("observed=8", "observed=7"),
            original + "\n" + original.splitlines()[0],
        ):
            self.assertNotEqual(bad, original)
            with self.assertRaises(ValueError):
                measure(bad)
