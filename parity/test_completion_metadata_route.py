"""Exercise the FIR routing hint independently of the compiler's authority to navigate."""
from pathlib import Path
import runpy
import tempfile
import unittest


class MetadataRouting(unittest.TestCase):
    def test_buffered_target(self):
        host = Path(__file__).resolve().parents[1] / "binding/compiler-tools/editor-completion/host.py"
        candidate = runpy.run_path(str(host))["buffered_metadata_candidate"]
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "buffer.kt"
            for declaration, call, expected in (
                ("fun pick() = 1", "::pick", True),
                ("fun pick() = 1", "pick(7) { it }", True),
                ("fun pick() = 1", "pick { it }", True),
                ("fun pick() = 1", "pick(7)", False),
                ("// fun pick() = 1", "pick { it }", False),
                ("val pick = 1", "pick { it }", False),
                ("fun other() = 1", "::pick", False),
            ):
                with self.subTest(declaration=declaration, call=call):
                    text = f"// 🎮\n{declaration}\nval x = {call}"
                    source.write_text(text, encoding="utf-8")
                    start = len(text[:text.rfind("pick")].encode("utf-16-le")) // 2
                    self.assertEqual(candidate(source, f"{start}:{start + 4}"), expected)
