"""Validate the post-drop viewport, before the keyboard and menu probes."""


def valid_mouse_frame(path, output):
    from PIL import Image

    rows = [line for line in output.splitlines() if line.startswith("MOUSE_FRAME")]
    if len(rows) != 1 or not path.is_file() or path.stat().st_size <= 1000:
        return False
    try:
        with Image.open(path) as frame:
            if frame.format != "PNG" or frame.size not in ((960, 540), (1920, 1080)):
                return False
            if rows[0] != f"MOUSE_FRAME size={frame.size} saved=0":
                return False
            frame.verify()
        with Image.open(path) as frame:
            image = frame.convert("RGBA")
    except (OSError, SyntaxError, ValueError, Image.DecompressionBombError):
        return False

    # Sample inside each ColorRect and on both sides of every edge. Avoid
    # antialiasing at the boundary and allow minor renderer rounding.
    scale = image.width // 960

    def blue(x, y):
        rgba = image.getpixel((x * scale, y * scale))
        return all(abs(a - b) <= 3 for a, b in zip(rgba, (51, 128, 230, 255)))

    for x in (40, 200, 360):
        for offset in (3, 50, 96):
            if not all(blue(x + offset, y) for y in (43, 90, 136)):
                return False
            if blue(x + offset, 36) or blue(x + offset, 143):
                return False
            if blue(x - 4, 40 + offset) or blue(x + 103, 40 + offset):
                return False
    return True
