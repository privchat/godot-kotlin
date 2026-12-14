"""Recheck uploaded apps against the reports for both macOS configurations."""
import hashlib
from io import BytesIO
import json
import unittest
from zipfile import ZipFile, ZipInfo

from parity.verify_ci_artifact import verify_exports


class CIExports(unittest.TestCase):
    def setUp(self):
        self.lock = {"required": {"export_templates": {"sha256": "locked"}}}
        self.entries = {}
        self.reports = {}
        scenes = [f"probe_{n}" for n in range(65)]
        cleanup = dict.fromkeys(("cb_held_live", "conn_handout_live", "conn_live", "instances_alive",
                                 "owned_live", "pending_release", "script_refs_held"), 0)
        for variant, tag in (("debug", "macos"), ("release", "macos-release")):
            stream = BytesIO()
            library = variant.encode()
            with ZipFile(stream, "w") as app:
                binary = ZipInfo("KotlinPreview.app/Contents/MacOS/game")
                binary.external_attr = 0o100755 << 16
                app.writestr(binary, bytes.fromhex("cffaedfe0c0000010000000002000000"))
                app.writestr("KotlinPreview.app/Contents/Frameworks/libgodot_kotlin_binding.dylib", library)
                app.writestr("KotlinPreview.app/Contents/Resources/game.pck", b"game")
            self.entries[variant + ".zip"] = stream.getvalue()
            self.reports[tag] = dict(
                binary="game", binary_bytes=16, binary_arch="arm64", template_tpz_sha256="locked",
                project_state="same", preset="macOS " + variant.title(), packed_script_sources=[],
                product_dylib_uuid=variant, product_dylib_sha256=hashlib.sha256(library).hexdigest(),
                pck_sha256=hashlib.sha256(b"game").hexdigest(), scenes=scenes,
                results=[dict(scene=s, platform="macOS", arm64=True, failures=0, callables_balanced=True,
                              cleanup=cleanup.copy()) for s in scenes])
            for scene in scenes:
                self.entries[f"logs/{tag}-product-{scene}.log"] = b"DEVELOPMENT_EXIT_CODE=0\n"

    def check(self):
        stream = BytesIO()
        with ZipFile(stream, "w") as z:
            for key, data in self.entries.items():
                z.writestr(key, data)
            for tag, report in self.reports.items():
                z.writestr(f"logs/{tag}-export.json", json.dumps(report))
        with ZipFile(stream) as z:
            verify_exports(z, self.lock)

    def test_pair(self):
        self.check()

    def test_substituted_app(self):
        self.entries["release.zip"] = self.entries["debug.zip"]
        with self.assertRaisesRegex(ValueError, "release export mismatch"):
            self.check()

    def test_bad_pck(self):
        self.reports["macos"]["pck_sha256"] = "old"
        with self.assertRaisesRegex(ValueError, "pck_sha256"):
            self.check()

    def test_repeated_scene(self):
        rows = self.reports["macos"]["results"]
        rows[-1] = rows[0]
        with self.assertRaisesRegex(ValueError, "probe inventory"):
            self.check()

    def test_unreleased_callback(self):
        self.reports["macos-release"]["results"][2]["cleanup"]["cb_held_live"] = 1
        with self.assertRaisesRegex(ValueError, "failed release scene"):
            self.check()

    def test_failed_exit(self):
        self.entries["logs/macos-product-probe_5.log"] = b"DEVELOPMENT_EXIT_CODE=1"
        with self.assertRaisesRegex(ValueError, "missing debug exit"):
            self.check()

    def test_mismatched_project(self):
        self.reports["macos-release"]["project_state"] = "old"
        with self.assertRaisesRegex(ValueError, "different product inputs"):
            self.check()
