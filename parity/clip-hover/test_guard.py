"""No GUI: replay the archived watcher verdicts."""
from pathlib import Path
import sys
import unittest
from zipfile import ZipFile

root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root / "parity"))
from passive_tooltip_matrix import frame_matches, require_passive_observation
from window_pair import FRAME_GROUPS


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
        for log in (red, "", green + red, green + green):
            with self.assertRaises(SystemExit):
                require_passive_observation(log, "probe")
        self.assertEqual(require_passive_observation(green, "probe").groups(), ("true", "true"))


if __name__ == "__main__":
    unittest.main()
