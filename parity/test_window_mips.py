"""Exercise the window-qualification boundaries without launching a GUI."""
from pathlib import Path
import os
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import macos_launchservices as launch
from passive_tooltip_matrix import require_passive_observation


class WindowMipTest(unittest.TestCase):
    def test_dedicated_session_before_any_variant(self):
        for option in ([], ["--compute-readback"], ["--gpu-readback"], ["--media", "input"]):
            argv = ["launch", "--debug-engine", "a", "--release-engine", "b", "--logs", "out", *option]
            with patch.object(sys, "argv", argv), patch.dict(os.environ, {}, clear=True), patch.object(launch, "run") as run:
                with self.assertRaisesRegex(SystemExit, "Dedicated graphical session required"):
                    launch.main()
                run.assert_not_called()

    def test_desktop_change_invalidates_entire_run(self):
        green = "PASSIVE_OBSERVED activated=false front_unchanged=true pointer_unchanged=true timeout=false child_exit=0"
        self.assertEqual(require_passive_observation(green, "control").groups(), ("true", "true"))
        for field in ("front_unchanged", "pointer_unchanged"):
            output = green.replace(field + "=true", field + "=false")
            with self.subTest(field=field), self.assertRaisesRegex(SystemExit, "stopping the entire matrix"):
                require_passive_observation(output, "gpu")
            with tempfile.TemporaryDirectory() as tmp, patch.object(launch, "run", return_value=(0, output)) as run:
                base = Path(tmp)
                with self.subTest(bundle=field), self.assertRaisesRegex(SystemExit, "stopping the entire matrix"):
                    launch.observe_bundle("debug", base / "test.app", "watch", base / "home", base)
                run.assert_called_once()

    def test_watcher_failure_aborts_before_panel_dispatch(self):
        green = "PASSIVE_OBSERVED activated=false front_unchanged=true pointer_unchanged=true timeout=false child_exit=0"
        for code, observed in [(0, ""), (0, green + "\n" + green), (0, green.replace("activated=false", "activated=true")),
                               (0, green.replace("timeout=false", "timeout=true")), (1, green)]:
            with tempfile.TemporaryDirectory() as tmp, patch.object(launch, "run", return_value=(code, observed)) as run:
                base = Path(tmp)
                with self.assertRaisesRegex(SystemExit, "stopping the entire matrix"):
                    launch.observe_bundle("debug", base / "test.app", "watch", base / "home", base)
                run.assert_called_once()

    def test_export_driver_loads_extended_formats(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            scene = project / "scene"
            scene.mkdir()
            shutil.copy2(launch.ROOT / "test-project/scene/mouse_probe.gd", scene)
            launch.stage_input_probe(project, compute=True)
            driver = (scene / "mouse_probe.gd").read_text()
            self.assertEqual(driver.count('preload("res://scene/mips.gd").new().run_extended('), 1)
            mips = (scene / "mips.gd").read_text()
            self.assertIn("func integer_cases()", mips)
            self.assertIn("var normalized := channel_cases(true)", mips)
            self.assertIn("FORMATS + integers + normalized", mips)


if __name__ == "__main__":
    unittest.main()
