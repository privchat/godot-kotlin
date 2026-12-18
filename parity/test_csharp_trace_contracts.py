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

    def test_shared_diagnostic_contract(self):
        import json
        from pathlib import Path
        from parity.csharp_reference import PROBES, check_shared_report

        expected = json.loads(Path(__file__).with_name("shared_scene_diagnostics.json").read_text())
        probes = [dict(scene=scene, comparison_passed=True, kotlin_passed=True, csharp_passed=True,
                       csharp_only_lines=[], kotlin_only_lines=[]) for scene, *_ in PROBES]
        report = dict(probes=probes, kotlin_runtime={"deployed_matches_build": True})
        self.assertTrue(check_shared_report(report, expected))
        key = next(k for k, lines in expected.items() if len(set(lines)) > 1)
        for errors in ([], expected[key][::-1], expected[key] * 2, ["ERROR: unexpected"]):
            self.assertFalse(check_shared_report(report, {**expected, key: errors}))
            self.assertEqual(report["diagnostic_mismatches"], [key])
        self.assertFalse(check_shared_report(report, {**expected, "extra/kotlin": ["ERROR: unexpected"]}))
        self.assertFalse(check_shared_report(report, {k: v for k, v in expected.items() if k != key}))
        self.assertFalse(check_shared_report(dict(report, probes=probes[:-1] + probes[:1]), expected))
        report["kotlin_runtime"]["deployed_matches_build"] = False
        self.assertFalse(check_shared_report(report, expected))

    def test_duplicate_marker_trace_locations(self):
        from parity.csharp_reference import shared_deltas
        rows = shared_deltas([dict(scene="null_slot_probe", different_rows=[3, 8],
                                   csharp_only_lines=["NULL_SLOT_NONNULL a", "NULL_SLOT_NONNULL b"],
                                   kotlin_only_lines=["NULL_SLOT_NONNULL c", "NULL_SLOT_NONNULL d"])])
        self.assertEqual([row["trace_row"] for row in rows], [3, 8])
