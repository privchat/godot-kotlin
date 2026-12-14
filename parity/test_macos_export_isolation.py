"""Reproduce simultaneous Inspector staging during the missing-library export."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import dev
from parity.csharp_reference import stage_kotlin_extension


class ExportIsolation(unittest.TestCase):
    def test_descriptor_stays_valid_for_readers(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            project = root / "test-project"
            relative = Path("addons/godot-kotlin/godot_kotlin.gdextension")
            real = project / relative
            real.parent.mkdir(parents=True)
            original = (dev.PROJECT / relative).read_bytes()
            real.write_bytes(original)
            lib = real.parent / "bin/debug/libgodot_kotlin_binding.dylib"
            lib.parent.mkdir(parents=True)
            lib.write_bytes(b"fixture")
            (project / "scripts").mkdir()
            (project / "scripts/test.kt").touch()
            with patch.object(dev, "PROJECT", project), patch.object(dev, "DEPLOYED", lib):
                for variant in ("debug", "release"):
                    for outcome in ("normal", "interrupted", "missing diagnostic", "shipped library"):
                        with self.subTest(variant=variant, outcome=outcome):
                            self.exercise(root, relative, original, variant, outcome)

    def exercise(self, root, relative, original, variant, outcome):
        copies = []
        entry = "bin/" + variant
        missing = entry + "/libNOT_BUILT_kotlin_binding.dylib"

        def observe(cmd, name, timeout):
            private = Path(cmd[cmd.index("--path") + 1])
            copies.append(private)
            self.assertNotEqual(private, dev.PROJECT)
            self.assertIn(missing, (private / relative).read_text())
            self.assertEqual((dev.PROJECT / relative).read_bytes(), original)
            with ThreadPoolExecutor(max_workers=1) as pool:
                shared = root / "reader"
                pool.submit(stage_kotlin_extension, shared, "test.kt", dev).result()
                self.assertEqual((shared / relative).read_bytes(), original)
            if outcome == "interrupted":
                raise TimeoutError("export interrupted")
            if outcome == "missing diagnostic":
                return ""
            if outcome == "shipped library":
                shipped = Path(cmd[-1]) / "Contents/Frameworks" / dev.LIB_NAME
                shipped.parent.mkdir(parents=True)
                shipped.touch()
            return f"ERROR: Can't open dynamic library: {missing}"

        with patch.object(dev, "execute", side_effect=observe):
            args = entry, "--export-" + variant, "test", "macos", dev.LIB_NAME
            if outcome == "normal":
                dev.verify_missing_macos_library(*args)
            else:
                with self.assertRaises(TimeoutError if outcome == "interrupted" else RuntimeError):
                    dev.verify_missing_macos_library(*args)
        self.assertEqual(len(copies), 1)
        self.assertFalse(copies[0].parent.exists())
        self.assertEqual((dev.PROJECT / relative).read_bytes(), original)
