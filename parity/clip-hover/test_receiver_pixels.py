"""Exercise equal-but-wrong language frames without opening a window."""
from io import BytesIO
from pathlib import Path
import tempfile
import unittest
from zipfile import ZipFile

from PIL import Image
from receiver_pixels import check_receiver, check_folder
from window_pair import MIRROR_GROUPS
from passive_tooltip_matrix import frame_matches, sha256


class ReceiverPixels(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        archive = Path(__file__).resolve().parents[2] / "logs/development/stable-4.8-mirror-window/reference.zip"
        with ZipFile(archive) as reference:
            for name in MIRROR_GROUPS:
                (self.folder / name).write_bytes(reference.read("metal/csharp-safe/" + name))
        check_folder(self.folder, MIRROR_GROUPS)

    def test_stacked_receiver_edges_and_overlap(self):
        archive = Path(__file__).resolve().parents[2] / "logs/development/stable-4.8-overlap-drop/reference.zip"
        with ZipFile(archive) as reference:
            for name in ("overlay", "retarget"):
                data = reference.read("metal/csharp-safe/" + name + ".png")
                check_receiver(data, "stacked", name)
                for point, wrong in (((90, 60), "green"), ((59, 30), "yellow"),
                                     ((159, 129), "red"), ((60, 130), "yellow")):
                    with Image.open(BytesIO(data)) as image:
                        image.putpixel(point, (0, 255, 0, 255) if wrong == "green" else
                                       (255, 255, 0, 255) if wrong == "yellow" else (255, 0, 0, 255))
                        changed = BytesIO()
                        image.save(changed, format="PNG")
                        with self.assertRaises(ValueError):
                            check_receiver(changed.getvalue(), "stacked", name)

    def test_shared_wrong_edge(self):
        # A one-pixel shift common to both renderers preserves all digest groups.
        for name, group in MIRROR_GROUPS.items():
            if group == "mirror_out":
                path = self.folder / name
                with Image.open(path) as image:
                    image.paste((0, 255, 0, 255), (20, 20, 21, 120))
                    image.save(path)
        hashes = {name: sha256(self.folder / name) for name in MIRROR_GROUPS}
        self.assertTrue(frame_matches(hashes, set(MIRROR_GROUPS), MIRROR_GROUPS))
        with self.assertRaisesRegex(ValueError, r"\(20, 20, 21, 120\)"):
            check_folder(self.folder, MIRROR_GROUPS)

    def test_channel_boundaries(self):
        for name, group in MIRROR_GROUPS.items():
            with Image.open(self.folder / name) as image:
                for channel, limit in enumerate((25, 25, 25, 2)):
                    for step in (0, 1):
                        pixel = [255, 0, 0, 255]
                        pixel[channel] = abs(pixel[channel] - limit - step)
                        image.putpixel((159, 159), tuple(pixel))
                        data = BytesIO()
                        image.save(data, format="PNG")
                        if step:
                            with self.assertRaisesRegex(ValueError, "channel " + "RGBA"[channel]):
                                check_receiver(data.getvalue(), group, name)
                        else:
                            check_receiver(data.getvalue(), group, name)

    def test_unexpected_and_missing(self):
        (self.folder / "mirror.png").rename(self.folder / "unexpected.png")
        with self.assertRaisesRegex(ValueError, "capture set"):
            check_folder(self.folder, MIRROR_GROUPS)

    def test_size(self):
        data = BytesIO()
        Image.new("RGB", (159, 160)).save(data, format="PNG")
        with self.assertRaisesRegex(ValueError, "160x160"):
            check_receiver(data.getvalue(), "base", "normal")


if __name__ == "__main__":
    unittest.main()
