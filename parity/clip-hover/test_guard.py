"""No GUI: replay the archived watcher verdicts."""
from pathlib import Path
import sys
import unittest
from zipfile import ZipFile

root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root / "parity"))
from passive_tooltip_matrix import frame_matches, require_passive_observation
from window_pair import FRAME_GROUPS, check_embedded, check_routes, expected, official_rows


class PassiveGuard(unittest.TestCase):
    def test_only_expected_visual_equivalences_are_allowed(self):
        images = dict(FRAME_GROUPS)
        names = set(images)
        self.assertTrue(frame_matches(images, names, FRAME_GROUPS))
        self.assertFalse(frame_matches(images, names))
        self.assertTrue(frame_matches({n: n for n in names}, names))
        for name in names:
            missing = images.copy()
            del missing[name]
            self.assertFalse(frame_matches(missing, names, FRAME_GROUPS))
        for replacement in ({"clip.png": "base"}, {"ignore.png": "different"},
                            {"shift_out.png": "shifted"}, {"extra.png": "base"}):
            self.assertFalse(frame_matches(images | replacement, names, FRAME_GROUPS))

    def test_activation_or_uncertain_observation_aborts_batch(self):
        with ZipFile(root / "logs/development/stable-4.8-clip-hover/windows.zip") as z:
            red = z.read("after/safe-kotlin-mobile/engine.log").decode()
            green = z.read("after/safe-kotlin-forward_plus/engine.log").decode()
        for log in (red, "", green + red, green + green,
                    green.replace("timeout=false", "timeout=true"),
                    green.replace("child_exit=0", "child_exit=1"),
                    green.replace("pointer_unchanged=true", "pointer_unchanged=unknown")):
            with self.assertRaises(SystemExit):
                require_passive_observation(log, "probe")
        self.assertEqual(require_passive_observation(green, "probe").groups(), ("true", "true"))


    def test_route_projection_and_alternate_receivers(self):
        # Build a synthetic native trace from two independent headless archives.
        base = root / "logs/development"
        with ZipFile(base / "stable-4.8-evaluator-owners/logs.zip") as z:
            pixels = z.read("metal/debug-pixels-safe.log").decode()
        check_routes(pixels, kotlin=True, native=False)
        with self.assertRaises(ValueError):
            check_routes(pixels.replace("damaged_refused=true", "damaged_refused=false"), kotlin=True, native=False)
        frames = {r.split()[1]: r for r in pixels.splitlines() if r.startswith("ROUTE_FRAME ")}
        with ZipFile(base / "stable-4.8-window-control/logs.zip") as z:
            rows = z.read("kotlin-patched-safe-virtual.log").decode().splitlines()
        trace = []
        for row in rows:
            if row.startswith(("ALTERNATE ", "WINDOW_DROP ")) and "focus_cancel" not in row:
                frame = frames.pop(row.split()[1], None)
                if frame:
                    trace.append(frame)
                trace.append(row)
        self.assertFalse(frames)
        trace.extend(["WINDOW_DROP_RESULT passed=true released=true",
                      "instance_create=42 instance_free=42 instances_alive=0"])
        text = "\n".join(trace)
        check_routes(text, kotlin=True)
        check_routes(text, kotlin=False)
        for i, row in enumerate(trace):
            with self.subTest(row=row), self.assertRaises(ValueError):
                check_routes("\n".join(trace[:i] + trace[i+1:]), kotlin=True)
        for old, new in (("local=(65, 30)", "local=(64, 30)"), ("matched=true", "matched=false"),
                         ("->35,35", "->35,36"), ("instance_free=42", "instance_free=41")):
            with self.assertRaises(ValueError):
                check_routes(text.replace(old, new), kotlin=True)

    def test_focus_cancellation_is_only_an_embedded_control(self):
        native = list(expected(False, layout=True, transitions=True, roundtrip=True))
        self.assertEqual(len(native), 18)
        self.assertFalse(any("focus_cancel" in row for row in native))
        with ZipFile(root / "logs/development/stable-4.8-window-control/logs.zip") as archive:
            for language in ("kotlin", "csharp"):
                log = archive.read(f"official-{language}.log").decode()
                self.assertIn("--headless", log.splitlines()[0])
                self.assertTrue(log.rstrip().endswith("[exit 0]"))
                self.assertEqual([r for r in log.splitlines() if r.startswith("WINDOW_DROP ")], official_rows())
                check_embedded(log, stock=True, kotlin=language == "kotlin")
                for variant in ("stock", "patched"):
                    for mode in ("safe", "separate"):
                        trace = archive.read(f"{language}-{variant}-{mode}-virtual.log").decode()
                        check_embedded(trace, stock=variant == "stock", kotlin=language == "kotlin")
                for marker in ("WINDOW_DROP focus_cancel", "POST dragging=true", "ALTERNATE late_return",
                               "WINDOW_DROP_RESULT", "FOCUS_CANCEL focused=true"):
                    with self.assertRaises(ValueError):
                        check_embedded(log.replace(marker, "missing"), stock=True, kotlin=language == "kotlin")


if __name__ == "__main__":
    unittest.main()
