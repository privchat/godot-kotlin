"""Offline audit of the native shortcut popup regression and exported input routing."""
import hashlib
import json
from pathlib import Path
import sys
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from verify_interactions import OBSERVED, require

METHODS = {"mobile": "Forward Mobile", "forward_plus": "Forward+", "gl_compatibility": "Compatibility"}
KEYS = "KEY_TOOLTIP_KEYS counts=[1, 1, 2, 2, 2, 2, 3, 3, 4, 4]"
END = "KEY_TOOLTIP_RESULT passed=true released=true"
FRAMES = ("initial.png", "updated.png", "plain.png", "key-only.png")
TRACE = [
    "KEY_TOOLTIP native=true raw=true updated=true stationary=true",
    "KEY_TOOLTIP_ACTIONS replaced=true detached=true described=true plain=true shown=true key_only=true "
    "cleared=true dismissed=true captured=true stationary=true",
    "KEY_TOOLTIP_CUSTOM quiet=true reopened=true released=true raw=true suppressed=true",
    KEYS, END,
]


def read_trace(log):
    return [line for line in log.splitlines() if line.startswith("KEY_TOOLTIP")]


def check_window(output, launch, method, thread):
    require(OBSERVED in launch and launch.strip().endswith("[exit 0]") and
            "--render-thread " + thread in launch and "--rendering-method " + method in launch and
            " - " + METHODS[method] + " - Using Device" in output and
            read_trace(output) == TRACE and "ERROR:" not in output, (method, thread))


def verify(folder):
    commit = json.loads((Path(__file__).resolve().parents[2] / "tools.lock.json").read_text())["engine_commit"]
    crashes = json.loads((folder / "crash-summary.json").read_text())
    require(len(crashes) == 4 and all(r["signal"] == "SIGSEGV" and r["thread"] == 0 and
            r["frames"][0].endswith("_render_clear_render_area()") and "-[NSWindow _close]" in r["frames"]
            for r in crashes), "native window crash")
    with ZipFile(folder / "routing.zip") as z:
        def text(file):
            return z.read(file).decode()

        def images(prefix):
            return {key: hashlib.sha256(z.read(prefix + key)).hexdigest() for key in FRAMES}

        before, pair, apps = [json.loads(z.read(group + "/result.json")) for group in ("before", "pair", "apps")]
        require(not before["passed"] and pair["passed"] and apps["passed"] and apps["pck_matches"]
                and apps["distinct_uuids"] and before["engine_commit"] == pair["engine_commit"] == commit,
                "same source revision")
        products = apps["products"]
        require(before["kotlin_dylib_sha256"] == pair["kotlin_dylib_sha256"] == products["debug"]["deployed_sha256"],
                "same Kotlin binding")
        for lang in ("kotlin", "csharp"):
            for group in ("before", "pair"):
                official = text(f"{group}/official-{lang}.log")
                require(".official." + commit[:9] in official and "--headless" in official
                        and official.strip().endswith("[exit 0]") and read_trace(official) ==
                        ["KEY_TOOLTIP_API raw=true hidden=true cleared=true", KEYS, END], lang)
            require(pair["official_headless"][lang] == before["official_headless"][lang], lang)
        for variant in ("debug", "release"):
            p = products[variant]
            require(p["passed"] and p["artifact_matches"] and p["export_exit"] == p["signature_exit"] == 0
                    and p["launch"]["clicked"] and p["launch"]["dragged"] and
                    OBSERVED in text(f"apps/{variant}-launcher.log"), variant)
        for method in METHODS:
            for thread in ("safe", "separate"):
                key = f"{method}-{thread}"
                reference = images(f"pair/{thread}-csharp-{method}/")
                require(len(set(reference.values())) == 4, key)
                for lang in ("kotlin", "csharp"):
                    name = f"{thread}-{lang}-{method}"
                    baseline = text(f"before/{name}/engine.log")
                    if thread == "separate" and method != "gl_compatibility":
                        require("child_exit=11" in baseline and baseline.strip().endswith("[exit 11]")
                                and not before["runs"][name]["passed"], name)
                    else:
                        check_window(baseline, baseline, method, thread)
                        require(images(f"before/{name}/") == reference, name)
                    output = text(f"pair/{name}/engine.log")
                    check_window(output, output, method, thread)
                    require(images(f"pair/{name}/") == reference == pair["runs"][name]["screenshots"], name)
                for variant in ("debug", "release"):
                    prefix = f"apps/{variant}-shortcut-{key}-"
                    launch = text(prefix + "launcher.log")
                    output = text(prefix + "app.log")
                    check_window(output, launch, method, thread)
                    require("PASSIVE_LAUNCHSERVICES registered=true window=true" in launch
                            and "PROBE_REQUEST channel=argv scene=shortcut_probe" in output
                            and "PROBE_CLEANUP scene=shortcut_probe failures=0" in output
                            and images(prefix) == reference == products[variant]["shortcut"][key]["frames"], prefix)
                    verdict = json.loads(z.read(prefix + "probe-result.json"))
                    require(verdict["scene"] == "shortcut_probe" and verdict["failures"] == 0
                            and verdict["callables_balanced"] and len(verdict["cleanup"]) == 7
                            and not any(verdict["cleanup"].values()), prefix)
    print("Verified 4 prior crashes, 2 official workflows, 12 paired windows, 12 packaged windows, 96 popup images and 2 launch checks")


if __name__ == "__main__":
    verify(Path(sys.argv[1]))
