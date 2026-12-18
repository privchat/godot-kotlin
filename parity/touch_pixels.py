"""Independent nearest-neighbor raster oracle for the two touch workflows."""
from PIL import Image
from verify_interaction_matrix import pixels

PAIR = {"exact": (320, 160, 4), "both": (323, 163, 4), "right": (362, 180, 3),
        "bottom": (360, 182, 3), "unit": (361, 181, 1)}
RESIZE = ("down", "cross", "cancel", "reuse", "finish", "rotate", "retarget")


def check(image, marker, step, mapped, gl, *, packaged=False):
    size = (960, 540) if packaged else (480, 260)
    if image.size != size or image.mode != ("RGBA" if gl else "RGB"):
        raise ValueError(f"Unexpected touch capture {image.size} {image.mode}")
    if marker == "RESIZE_UI":
        if not mapped or step != "down":
            pixels("touch", RESIZE.index(step), image)
            return
        step = "both"
    elif marker != "TOUCH_PAIR":
        raise ValueError(marker)
    width, height, shrink = PAIR[step]
    cols, rows = width // shrink, height // shrink

    def project(x, y):
        # First destination pixel whose center samples the source texel.
        return (40 + (2 * x * width + cols - 1) // (2 * cols),
                30 + (2 * y * height + rows - 1) // (2 * rows))

    expected = Image.new(image.mode, size, (76, 76, 76, 255) if gl else (77, 77, 77))
    for x, y, color in ((cols - 14, rows - 12, "lime"), (4, 3, "blue")):
        expected.paste(color, (*project(x, y), *project(x + 14, y + 12)))
    if image.tobytes() != expected.tobytes():
        raise ValueError(f"Touch geometry mismatch {marker} {step}")
