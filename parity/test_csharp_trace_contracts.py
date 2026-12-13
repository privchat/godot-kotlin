"""Negative controls for the official shared-driver comparison."""
import unittest

from parity.csharp_reference import REFERENCE_LIFECYCLES, TRACE_CONTRACTS, unexpected_trace_difference


class TraceContracts(unittest.TestCase):
    def test_paired_observations(self):
        for scene, pairs in TRACE_CONTRACTS.items():
            cs, kt = map(list, zip(*pairs))
            self.assertIsNone(unexpected_trace_difference(scene, cs, kt))
            for i in range(len(pairs)):
                with self.subTest(scene=scene, row=i):
                    def replace(rows, changes):
                        return rows[:i] + changes + rows[i + 1:]
                    for a, b in [([cs[i] + "!"], [kt[i]]), ([cs[i]], [kt[i] + "!"]),
                                 ([kt[i] + "!"], [kt[i] + "!"]), ([], []), ([], [kt[i]]),
                                 ([cs[i]] * 2, [kt[i]] * 2)]:
                        self.assertIsNotNone(unexpected_trace_difference(scene, replace(cs, a), replace(kt, b)))
                    if i:
                        self.assertIsNotNone(unexpected_trace_difference(
                            scene, cs[i:] + cs[:i], kt[i:] + kt[:i]))

    def test_release_timing(self):
        for scene, (marker, _) in REFERENCE_LIFECYCLES.items():
            early, late = [f"{marker} immediate=true"], [f"{marker} immediate=false"]
            self.assertIsNone(unexpected_trace_difference(scene, early, early))
            self.assertIsNone(unexpected_trace_difference(scene, late, early))
            self.assertIsNotNone(unexpected_trace_difference(scene, early, late))
            self.assertIsNotNone(unexpected_trace_difference(scene, late, late))

    def test_other_rows(self):
        self.assertIsNotNone(unexpected_trace_difference("other", ["A", "B"], ["B", "A"]))
        self.assertIsNotNone(unexpected_trace_difference("other", ["X value=1"], ["X value=2"]))
        self.assertIsNotNone(unexpected_trace_difference("cross_script_probe", [], []))
