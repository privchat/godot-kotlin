"""Independently reconstruct the expected RGBA rows and check all four routes."""
import hashlib
import json
from pathlib import Path
import sys
from zipfile import ZipFile


def expected():
    for first, (a, b) in enumerate(((37, 59), (59, 37))):
        for op, width, color in (("BYTES", a, "ff0000"), ("BYTES", b, "00ff00"),
                                 ("BYTES", b, "ffff00"), ("IMPORT", a, "ff0000"),
                                 ("BYTES", a, "ff00ff")):
            row = (color + "ff") * 17 + "0000ffff" * (width - 17)
            digest = hashlib.sha256((row * 31).encode()).hexdigest()
            yield f"DRAW_{op} width={width} size={width * 31 * 4} hex_sha256={digest}"
        yield (f"DUAL_DRAW first={first} distinct=true retired=true peer_pending=true "
               "pixels=true adopted=true closed=true shared=true")


def check(path):
    inputs = json.loads((path / "inputs.json").read_text())
    observed = "PASSIVE_OBSERVED activated=false front_unchanged=true pointer_unchanged=true timeout=false child_exit=0"
    with ZipFile(path / "runs.zip") as z:
        assert z.testzip() is None
        for mode in ("safe", "separate"):
            app = f"apps-{mode}/"
            pair = f"pair-{mode}/"
            report = json.loads(z.read(app + "result.json"))
            reference = json.loads(z.read(pair + "result.json"))
            assert reference["passed"] and reference["render_thread"] == mode
            assert reference["binaries"] == inputs["editors"] and report["engine_sha256"] == inputs["templates"]
            assert reference["kotlin_dylib_sha256"] == inputs["debug"]
            assert all(report[k] for k in ("passed", "pck_matches", "distinct_uuids", "same_input_frames",
                                           "same_menu_frames", "same_texture_frames", "same_graph_frames"))
            for lang in ("kotlin", "csharp"):
                text = z.read(pair + "headless-" + lang + ".log").decode()
                assert "official.6b1d9928d" in text and "[exit 0]" in text
                assert "LOCAL_DEVICE_NO_RENDERER unavailable=true close_refused=true" in text
            for backend, key in (("mobile", "launch"), ("forward_plus", "forward_plus")):
                for target in ("kotlin", "csharp", "debug", "release"):
                    if target in ("debug", "release"):
                        product = report["products"][target]
                        assert product["passed"] and product["signature_exit"] == product["export_exit"] == 0
                        assert product["built_sha256"] == product["deployed_sha256"] == inputs[target]
                        prefix = app + target + ("" if backend == "mobile" else "-forward-plus")
                        launch = product[key]
                        assert launch["passed"] and launch["clicked"] and launch["dragged"]
                        assert launch["launchservices_window"] and "focused=false" in launch["window"]
                        verdict = json.loads(z.read(prefix + "-probe-result.json"))
                        assert verdict == launch["verdict"] and verdict["callables_balanced"]
                        assert verdict["failures"] == 0 and not any(verdict["cleanup"].values())
                        for item in ("input", "menu"):
                            assert hashlib.sha256(z.read(prefix + "-" + item + ".png")).hexdigest() == launch[item + "_frame_sha256"]
                        text = z.read(prefix + "-app.log").decode()
                        launcher = z.read(prefix + "-launcher.log").decode()
                        assert "PASSIVE_LAUNCHSERVICES registered=true window=true" in launcher
                        assert "ERROR:" not in z.read(prefix + "-app-stderr.log").decode()
                    else:
                        launcher = text = z.read(pair + backend + "-" + target + ".log").decode()
                        assert "--dual-draw" in launcher
                    assert observed in launcher and "[exit 0]" in launcher
                    assert f"--render-thread {mode}" in launcher and f"--rendering-method {backend}" in launcher
                    assert "Metal 4.0" in text and "ERROR:" not in text and "Never signaled fence" not in text
                    assert [s for s in text.splitlines() if s.startswith(("DRAW_", "DUAL_DRAW "))] == list(expected()), (mode, backend, target)
    print("Verified 16 windows, 32 handoffs, 160 RGBA readbacks and 4 headless controls.")


if __name__ == "__main__":
    check(Path(sys.argv[1]))
