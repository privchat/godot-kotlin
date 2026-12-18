from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from PIL import Image
from mouse_frame import valid_mouse_frame


class MouseFrameTest(unittest.TestCase):
    def test_packaged_frames(self):
        marker = "MOUSE_FRAME size=(960, 540) saved=0"
        for variant in ("debug", "release"):
            path = Path(__file__).resolve().parents[1] / f"logs/development/macos-app-{variant}-frame.png"
            self.assertTrue(valid_mouse_frame(path, path.with_name(f"macos-app-{variant}.log").read_text()))
            with TemporaryDirectory() as tmp:
                out = Path(tmp) / "frame.png"
                self.assertFalse(valid_mouse_frame(out, marker))
                for bad in ("", marker + "\n" + marker, marker.replace("960", "961"), marker[:-1] + "1"):
                    self.assertFalse(valid_mouse_frame(path, bad))
                out.write_bytes(path.read_bytes()[:1100])
                self.assertFalse(valid_mouse_frame(out, marker))
                with Image.open(path) as image:
                    image.resize((1920, 1080)).save(out)
                    self.assertTrue(valid_mouse_frame(out, marker.replace("960, 540", "1920, 1080")))
                    for box in ((0, 0, 960, 540), (40, 40, 140, 140), (200, 40, 300, 140), (360, 40, 460, 140)):
                        changed = image.copy()
                        changed.paste("black", box)
                        changed.save(out)
                        self.assertFalse(valid_mouse_frame(out, marker))
                    for dx, dy in ((6, 0), (0, -6)):
                        image.transform(image.size, Image.Transform.AFFINE, (1, 0, dx, 0, 1, dy)).save(out)
                        self.assertFalse(valid_mouse_frame(out, marker))
                    image.paste((51, 128, 230, 255), (40, 40, 460, 140))
                    image.save(out)
                    self.assertFalse(valid_mouse_frame(out, marker))
            print(variant, "archive and scaled control accepted, 13 negatives rejected")


if __name__ == "__main__":
    unittest.main()
