"""Cross-check archived input traces across stock and offscreen Metal binaries."""
import json
from pathlib import Path
from zipfile import ZipFile

base = Path(__file__).resolve().parent


def read(folder, run):
    with ZipFile(base.parent / ("stable-4.8-mouse-" + folder) / "runs.zip") as z:
        return json.loads(z.read(run + "/report.json"))


stock = read("stock", "mouse-stock1")
reference = stock["official"]["csharp"]["trace"]
if len(reference) != 3 or reference[-1] != "MOUSE_RESULT failures=0":
    raise ValueError(reference)


def check(name, row, gpu):
    trace = list(row["trace"])
    if gpu and trace.pop(2) != "MOUSE_FRAME size=(960, 540) saved=0":
        raise ValueError(name)
    if row["exit"] or trace != reference:
        raise ValueError(name)
    print(name, "matched")


for lang in ("kotlin", "csharp"):
    check(lang, stock["official"][lang], False)
products = read("products", "mouse-prod1")["products"]
for variant in ("debug", "release"):
    package = stock["products"][variant]
    current = package["runs"]["mouse-stock"]
    check(variant, current, False)
    if not package["passed"] or package["library_uuid"] != products[variant]["library_uuid"]:
        raise ValueError(variant)
    for renderer in ("mobile", "forward_plus"):
        for thread in ("safe", "separate"):
            key = f"mouse-canvas-{renderer}-{thread}"
            row = products[variant]["runs"][key]
            check(variant + "-" + key, row, True)
            if row["cleanup"] != current["cleanup"]:
                raise ValueError(key)
for folder, run in (("canvas", "mouse-off3"), ("products", "mouse-off4")):
    rows = read(folder, run)["runs"]
    for lang in ("kotlin", "csharp"):
        for renderer in ("mobile", "forward_plus"):
            for thread in ("safe", "separate"):
                key = f"mouse-{lang}-{renderer}-{thread}"
                check(run + "-" + key, rows[key], True)
