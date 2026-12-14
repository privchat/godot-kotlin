"""No GUI: replay the archived watcher verdicts."""
from pathlib import Path
import sys
import unittest
from zipfile import ZipFile

root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root / "parity"))
from passive_tooltip_matrix import require_passive_observation


class PassiveGuard(unittest.TestCase):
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
