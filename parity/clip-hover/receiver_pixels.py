"""Validate saved receiver images independently of the runtime and peer hashes."""
from io import BytesIO
from pathlib import Path


# Window coordinates, right and lower bounds excluded.
FOOTPRINTS = {
    "base": (20, 20, 120, 120),
    "clipped": (20, 20, 50, 120),
    "shifted": (30, 40, 130, 140),
    "outside": (100, 20, 160, 120),
    "third": (15, 25, 115, 125),
    "mirror_out": (0, 20, 20, 120),
}


def check_receiver(data, state, label):
    from PIL import Image, ImageChops
    with Image.open(BytesIO(data), formats=("PNG",)) as image:
        if image.size != (160, 160) or image.n_frames != 1:
            raise ValueError(f"{label}: expected a single 160x160 receiver")
        actual = image.convert("RGBA")
    expected = Image.new("RGBA", actual.size, (255, 0, 0, 255))
    expected.paste((0, 255, 0, 255), FOOTPRINTS["base" if state == "stacked" else state])
    if state == "stacked":
        expected.paste((255, 255, 0, 255), (60, 30, 160, 130))
    # Same color limits as matches_frame, checked on saved bytes including alpha.
    for band, channel, tolerance in zip(ImageChops.difference(actual, expected).split(), "RGBA", (25, 25, 25, 2)):
        if band.getextrema()[1] > tolerance:
            box = band.point(lambda delta: 255 if delta > tolerance else 0).getbbox()
            raise ValueError(f"{label}: {state} channel {channel} differs in {box}")


def check_folder(directory, groups):
    images = {p.name: p for p in Path(directory).glob("*.png")}
    if images.keys() != groups.keys():
        raise ValueError(f"Receiver capture set mismatch: {images.keys() ^ groups.keys()}")
    for name, state in groups.items():
        check_receiver(images[name].read_bytes(), state, name)
