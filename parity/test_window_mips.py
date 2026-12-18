"""Exercise the window-qualification boundaries without launching a GUI."""
from pathlib import Path
import argparse
import os
import runpy
import subprocess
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
        for option in ([], ["--compute-readback"], ["--gpu-readback"], ["--media", "input"], ["--touch-pair", "pair", "--touch-resize", "resize"]):
            argv = ["launch", "--debug-engine", "a", "--release-engine", "b", "--logs", "out", *option]
            with patch.object(sys, "argv", argv), patch.dict(os.environ, {}, clear=True), patch.object(launch, "run") as run:
                with self.assertRaisesRegex(SystemExit, "Dedicated graphical session required"):
                    launch.main()
                run.assert_not_called()

    def test_mapped_touch_requires_dedicated_session(self):
        for name in ("touch-resize", "subviewport-touch"):
            script = Path(__file__).parent / name / "run.py"
            args = [str(script), "--mapped", "--engine", "a", "--mono", "b", "--official-mono-app", "c", "--logs", "out"]
            with patch.dict(os.environ, {}, clear=True), patch.object(sys, "argv", args), \
                 patch.object(sys, "path", sys.path.copy()), patch.object(subprocess, "Popen") as run, \
                 self.assertRaisesRegex(SystemExit, "Dedicated graphical session required"):
                runpy.run_path(str(script), run_name="__main__")
            run.assert_not_called()

    def test_mapped_touch_args_in_bundle(self):
        for scene in ("touch_pair_probe", "touch_resize_probe"):
            with tempfile.TemporaryDirectory() as tmp, patch.object(launch, "run", return_value=(1, "")) as run:
                base = Path(tmp)
                with self.assertRaises(SystemExit):
                    launch.observe_bundle("debug", base / "test.app", "watch", base / "home", base,
                                          rebind=(scene, "TOUCH_PAIR", [], {}, "--mapped"))
                command = run.call_args.args[0]
                self.assertEqual(command[-3:], ["--", "--probe=" + scene, "--mapped"])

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

    def test_ambiguous_observations_abort_in_either_order(self):
        green = "PASSIVE_OBSERVED activated=false front_unchanged=true pointer_unchanged=true timeout=false child_exit=0"
        for other in (green, green.replace("activated=false", "activated=true"),
                      green.replace("pointer_unchanged=true", "pointer_unchanged=false"),
                      green.replace("front_unchanged=true", "front_unchanged=false"),
                      green.replace("timeout=false", "timeout=true"), green.replace("child_exit=0", "child_exit=1"),
                      "  PASSIVE_OBSERVED incomplete", "PASSIVE_REFUSED desktop_changed",
                      "PASSIVE_BUSY child_started=false", "PASSIVE_LAUNCH_ERROR failed"):
            for first, second in ((green, other), (other, green)):
                with self.subTest(first=first, second=second), self.assertRaisesRegex(SystemExit, "stopping the entire matrix"):
                    require_passive_observation(first + "\n" + second, "GPU")
        with self.assertRaisesRegex(SystemExit, "stopping the entire matrix"):
            require_passive_observation(green, "GPU", 1)

    def test_no_native_runner_starts_on_shared_desktop(self):
        import passive_rd_matrix
        import passive_tooltip_matrix
        base = Path(__file__).resolve().parent
        scripts = ("compute-readback/run.py", "texture-async-mip-readback/run.py",
                   "movie-writer-script/run.py", "rd-image-readback/run_editor.py",
                   "macos_video_reference.py", "macos_input_pair.py", "macos_passive.py",
                   "editor_preview_pair.py", "editor_quick_exit.py", "gridmap_cell_replacements.py",
                   "font_validation.py", "scene-tree-tooltip/run.py", "inspector-revert/run.py",
                   "inspector-slot-warning/run.py")
        args = argparse.Namespace(passive=True, engine=True, metal_engine=True, mono=True)
        with patch.dict(os.environ, {"GODOT_KOTLIN_DEDICATED_DESKTOP": "0"}), \
             patch.object(argparse.ArgumentParser, "parse_args", return_value=args), \
             patch.object(subprocess, "Popen", side_effect=AssertionError("unexpected launch")) as popen:
            for script in scripts:
                with self.subTest(script=script), patch.object(sys, "path", sys.path.copy()), \
                     self.assertRaisesRegex(SystemExit, "Dedicated graphical session required"):
                    runpy.run_path(str(base / script), run_name="__main__")
            with self.assertRaisesRegex(SystemExit, "Dedicated graphical session required"):
                passive_rd_matrix.qualify(None, "probe", None, None, None, None, None, None, None)
            with self.assertRaisesRegex(SystemExit, "Dedicated graphical session required"):
                passive_tooltip_matrix.qualify(None, control="probe", kotlin_fixture=None, csharp_fixture=None,
                                               marker=None, before=None, after=None, screenshots=None)
            popen.assert_not_called()

    def test_rendering_device_aborts_before_second_window(self):
        import passive_rd_matrix as rd
        green = "PASSIVE_OBSERVED activated=false front_unchanged=true pointer_unchanged=true timeout=false child_exit=0"
        for status, output in [(0, ""), (1, green), (0, green + "\n" + green.replace("activated=false", "activated=true"))]:
            with self.subTest(status=status, output=output), tempfile.TemporaryDirectory() as temp:
                root = Path(temp)
                engine = root / "fixture"
                engine.write_text(rd.PASSIVE)
                args = argparse.Namespace(before=engine, before_mono=engine, after=engine, after_mono=engine,
                                          official_mono_app=root, logs=root / "logs")
                # No native tools or real engine. The first two calls simulate signing checks and compilation.
                with patch.object(argparse.ArgumentParser, "parse_args", return_value=args), \
                     patch.object(rd, "require_dedicated_desktop"), patch.object(rd, "version"), \
                     patch.object(rd, "stage", return_value={"kotlin": root, "csharp": root}), \
                     patch.object(subprocess, "run"), patch.object(subprocess, "Popen", side_effect=AssertionError), \
                     patch.object(rd, "run", side_effect=[(0, "", 0), (0, "", 0), (status, output, 0)]) as run:
                    with self.assertRaisesRegex(SystemExit, "stopping the entire matrix"):
                        rd.qualify(None, "probe", "GPU_", "GPU_LOGS", None, None, None, None, "--before")
                    self.assertEqual(run.call_count, 3)
                    self.assertEqual([entry.name for entry in args.logs.iterdir()], ["before-kotlin-mobile-safe"])

    def test_bundle_requires_unique_matching_ownership(self):
        green = "PASSIVE_OBSERVED activated=false front_unchanged=true pointer_unchanged=true timeout=false child_exit=0"
        report = "PASSIVE_OWNERSHIP confirmed=true registered_pid=123 reported_pid=123"
        for owner in ("", report.replace("reported_pid=123", "reported_pid=124"),
                      report.replace("true", "false"), report + "\n" + report):
            with self.subTest(owner=owner), tempfile.TemporaryDirectory() as tmp, \
                 patch.object(launch, "run", return_value=(0, green + "\n" + owner)) as run:
                base = Path(tmp)
                with self.assertRaisesRegex(SystemExit, "ownership unconfirmed"):
                    launch.observe_bundle("debug", base / "test.app", "watch", base / "home", base)
                run.assert_called_once()

    def test_bundle_registration(self):
        owner = "PASSIVE_OWNERSHIP confirmed=true registered_pid=123 reported_pid=123"
        registered = "PASSIVE_LAUNCHSERVICES registered=true window=true"
        launch.check_bundle_receipt(owner + "\n" + registered, "debug")
        for record in ("", registered + "x", registered + "\n" + registered,
                       registered + "\n  " + registered.replace("window=true", "window=false")):
            with self.assertRaisesRegex(ValueError, "registration unconfirmed"):
                launch.check_bundle_receipt(owner + "\n" + record, "debug")

    def test_bundle_hidden_diagnostics(self):
        with tempfile.TemporaryDirectory() as tmp:
            paths = [Path(tmp) / name for name in ("stdout", "stderr", "engine")]
            marker = "MOUSE_RESULT"
            for fallback in (True, False):
                paths[0].write_text("start" if fallback else marker + " stdout")
                paths[1].write_text("")
                paths[2].write_text(marker + " engine")
                self.assertEqual(launch.bundle_output(*paths, marker)[0], paths[2 if fallback else 0].read_text())
                for path in paths:
                    clean = path.read_text()
                    for problem in ("SCRIPT ERROR: failed", "2 RIDs of type Canvas were leaked",
                                    "Never signaled fence.", "ObjectDB instances leaked"):
                        path.write_text(clean + "\n" + problem)
                        with self.assertRaisesRegex(ValueError, "diagnostics"):
                            launch.bundle_output(*paths, marker)
                    path.write_text(clean)

    def test_combined_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            config = project / "project.godot"
            config.write_text("[application]\nconfig/name=\"Demo\"\n")
            launch.stage_unbuffered_output(project)
            self.assertIn("run/flush_stdout_on_print=true\n", config.read_text())
            with self.assertRaises(ValueError):
                launch.stage_unbuffered_output(project)

    def test_readback_callback_ownership(self):
        thread = "MIP_THREAD caller=1 render=9"
        receipt = "MIP_CALLBACK caller=1 bytes=340 owned=3"
        row = "TEXTURE_MIPS square bytes=340 sync=true"
        valid = [thread, receipt, row]
        check = launch.check_readback_threads
        self.assertEqual(check("\n".join(valid), "separate", 1)["readback_callbacks"], 3)
        for lines in ([thread], [thread, row], valid + [receipt], [thread, receipt, receipt, row],
                      [thread, receipt.replace("caller=1", "caller=9"), row],
                      [thread, receipt.replace("340", "224"), row],
                      [thread, receipt.replace("owned=3", "owned=2"), row],
                      [thread, "MIP_CALLBACK foreign=9 caller=1", receipt, row]):
            with self.subTest(lines=lines), self.assertRaises(ValueError):
                check("\n".join(lines), "separate", 1)

    def test_texture_dispatch(self):
        same = "MIP_THREAD caller=1 render=1\n"
        other = "MIP_THREAD caller=1 render=9\n"
        self.assertEqual(launch.check_threads(other * 2, "separate", 2),
                         {"caller": 1, "render": 9, "callbacks": 2})
        self.assertEqual(launch.check_threads(same * 2, "safe", 2)["render"], 1)
        for invalid in (same * 2, other, other * 3, other + other.replace("=9", "=8"),
                        other.replace("=9", "=0") * 2, other * 2 + "MIP_THREAD malformed"):
            with self.assertRaises(ValueError):
                launch.check_threads(invalid, "separate", 2)
        with self.assertRaises(ValueError):
            launch.check_threads(other * 2, "safe", 2)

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
            self.assertEqual(mips.count("RenderingServer.call_on_render_thread("), 1)
            self.assertIn("func integer_cases()", mips)
            self.assertIn("var normalized := channel_cases(true)", mips)
            self.assertIn("FORMATS + integers + normalized", mips)


if __name__ == "__main__":
    unittest.main()
