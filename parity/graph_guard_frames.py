"""GraphEdit guard contract for passive native windows and local Metal readback."""
from PIL import Image

ACTIONS = ("valid", "removed", "disabled", "replaced", "recovered", "reverse",
           "reverse_removed", "remount_disabled", "detach", "final")
VALID = ("valid", "recovered", "reverse", "final")


def state(action, phase):
    if phase == "snap" or (phase == "held" and action in VALID):
        return "connected"
    if action in ("removed", "reverse_removed"):
        return action
    if action in ("disabled", "remount_disabled"):
        return "disabled"
    return "idle"


GROUPS = {f"{action}-{phase}.png": state(action, phase) for action in ACTIONS
          for phase in ("snap", "held", "end") if (action, phase) != ("remount_disabled", "held")}


def trace():
    rows = []
    for action in ACTIONS:
        origin = "Target:0:false" if action.startswith("reverse") else "Source:0:true"
        connect = ",connect:Source:0→Target:0" if action in VALID else ""
        rows.append(f"GRAPH_STOCK {action} start:{origin}{connect},end")
    return rows + ["GRAPH_STOCK passed=true"]


def check_frame(image, name):
    if image.size != (468, 250):
        raise ValueError("unexpected graph size " + name)
    pixels = image.convert("RGB").load()
    group = GROUPS[name]
    port, wire = (0, 0, 205), (102, 102, 255)
    background = pixels[200, 20]
    if group == "connected":
        if any(pixels[x, 109] != wire for x in range(124, 340)):
            raise ValueError("missing snapped wire " + name)
    elif any(pixels[x, y] != background for x in range(136, 328) for y in range(104, 115)):
        raise ValueError("residual wire " + name)
    left = (background, background) if group == "reverse_removed" else (port, wire if group == "connected" else port)
    right = (background, background) if group == "removed" else ((34, 34, 34) if group == "disabled" else port, port)
    if tuple(pixels[x, 109] for x in (24, 124, 340, 440)) != left + right:
        raise ValueError("unexpected port state " + name)


def check_native(output, folder, *, kotlin):
    for name in GROUPS:
        with Image.open(folder / name) as image:
            check_frame(image, name)
