"""Replay Int64 edits, Inspector reverts, inheritance and the two exported games."""
from io import BytesIO
import json
from pathlib import Path
import sys
from zipfile import ZipFile

from PIL import Image, ImageChops
from verify_products import verify_products
from verify_scalars import log, replay


def verify_pair(z):
    assert b"SCALAR_FAIL imageFlags missing" in z.read("raw/kotlin.log")
    assert b"revert=44" in z.read("raw/kotlin.log")
    result = json.loads(z.read("result.json"))
    assert "TOOL_BUILD " + result["binding"] in z.read("after.log").decode()
    high = (1 << 61) | (1 << 40)
    fields = {"loadError": 44, "imageFlags": 3}
    for lang in ("csharp", "kotlin"):
        kt = lang == "kotlin"
        expected = (high | 2) if kt else 2
        assert "codesign --verify" in log(z, lang + "-signature")
        for key in fields:
            pair = [Image.open(BytesIO(z.read(f"{lang}-Derived-{key}-{stage}.png"))).convert("RGB")
                    for stage in ("override", "base")]
            assert pair[0].size == pair[1].size and ImageChops.difference(*pair).getbbox()
        for suffix in ("", "-window"):
            name = lang + suffix
            text = log(z, name)
            assert result[name]["passed"] and result[name]["exit"] == 0 and "SCALAR_RESULT failures=0" in text
            if suffix:
                assert "Metal " in text and "kotlin_passive.6b1d9928d" in text
                assert "PASSIVE_OBSERVED activated=false front_unchanged=true pointer_unchanged=true timeout=false child_exit=0" in text
                assert [s.split()[1] for s in text.splitlines() if s.startswith("REVERT ")] == list(fields)
            else:
                assert "official.6b1d9928d" in text and "--headless" in text and "REVERT " not in text
            assert f"FLAG_EDIT high={high} after={expected} label=" in text
            if kt:
                assert "FLAG_SIGN value=-9223372036854775807" in text
            assert f"FLAG_UNDO value={high | 3}" in text
            assert f"FLAG_DISK value={expected} field={expected}" in text
            traces = []
            for key, edited in fields.items():
                for step in ("loaded", "clicked", "undo", "redo"):
                    value = edited if step in ("loaded", "undo") else 0
                    answer = "0" if kt else "null"
                    traces.append(f"SCALAR key={key} step={step} value={value} field={value} revert={answer} ok=true")
            assert result[name]["trace"] == traces == [s for s in text.splitlines() if s.startswith("SCALAR ")]
            root, unit = z.read(name + "-saved.tscn").decode().split('[node name="Unit"')
            assert root.splitlines()[-3:-1] == ["loadError = 0", "imageFlags = 0"]
            assert unit.splitlines()[1:] == ["lives = 27", "speed = 42", "stance = 0"]
            for revision, error, mask in ((1, 44, 3), (2, 2, 1)):
                assert f"loadError = {error}\nimageFlags = {mask}" in z.read(f"{name}-base{revision}.tscn").decode()
                game = log(z, f"{name}-reload{revision}")
                assert "official.6b1d9928d" in game and "--headless" in game and "INHERIT_RESULT passed=true" in game
                for key in fields:
                    assert f"INHERIT {key} 0 field=0 ok=true" in game
                if kt:
                    for output in (text, game):
                        assert "instances_alive=0 " in output and "prop_set_fail=0 " in output
    print("Verified 32 edit states, 4 high-bit disk reads, 8 Metal rows and 16 inherited values.")


if __name__ == "__main__":
    root = Path(sys.argv[1])
    with ZipFile(root / "flags.zip") as archive:
        verify_pair(archive)
    with ZipFile(root / "control.zip") as controls:
        for lang in ("csharp", "kotlin"):
            for window in (False, True):
                replay(controls, lang, window)
        scalar_binding = json.loads(controls.read("result.json"))["binding"]
    with ZipFile(root / "headless.zip") as archive:
        first = json.loads(archive.read("first-suite/csharp-reference.json"))
        assert [k for k, v in first.items() if isinstance(v, dict) and v.get("passed") is False] == ["xr_suggestions"]
        assert archive.read("first-suite/official.exit").strip() == b"1"
        assert b"Scan thread aborted" in archive.read("first-suite/csharp-reference-xr-suggestions-csharp.log")
        for lang in ("kotlin", "csharp"):
            xr = log(archive, "csharp-reference-xr-suggestions-" + lang)
            assert "Scan thread aborted" not in xr
            assert "CSHARP_XR_SUGGESTIONS before=true trackers=true poses=true tracker_input=true removed=true released=true native=true" in xr
        assert "TOOL_BUILD " + scalar_binding in archive.read("scalars.log").decode()
        assert b"verifyNativeOnly refused" in archive.read("interference.log")
        audit = archive.read("parallel.log").decode()
        assert "concurrent scalar build exit 0 negative exit 1" in audit
        assert "unchanged inputs " + audit.splitlines()[0].removeprefix("live inputs ") in audit
        native = json.loads(archive.read("isolation/native-only.json"))
        assert native["clean"] == native["isolated"] and set(native["linked"]) == {"debug", "release"}
        refusals = set(native) - {"clean", "isolated", "linked"}
        assert len(refusals) == 9
        for label in refusals:
            output = archive.read(f"isolation/native-only-{label}.log").decode()
            assert native[label] in output and output.rstrip().endswith("EXIT=1")
        for label in ("clean", "isolated", "restored"):
            assert archive.read(f"isolation/native-only-{label}.log").strip().endswith(b"EXIT=0")
        inputs = None
        for step in ("verify_native_only", "export_macos", "export_macos_release"):
            lines = archive.read(step + ".out").decode().splitlines()
            inputs = inputs or lines[0]
            assert inputs == lines[0] and lines[-1] == "unchanged " + inputs.removeprefix("inputs ")
        for suffix, kind in (("", "debug"), ("-release", "release")):
            deploy = json.loads(archive.read(f"deployment{suffix}.json"))
            product = json.loads(archive.read(f"macos{suffix}-export.json"))
            assert deploy["dylib_sha256"] in inputs
            assert deploy["dylib_sha256"] == product["deployed_dylib_sha256"]
            assert deploy[kind + "_uuid"] == product["product_dylib_uuid"]
        binding = json.loads(archive.read("deployment.json"))["dylib_sha256"]
    verify_products(root, binding)
