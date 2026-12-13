"""Cross-check the raw Metal frames of menu-action apps and bilingual reference runs."""
import argparse
import hashlib
import json
from pathlib import Path
import re


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify(directory, *, gpu=False):
    def report(name):
        return json.loads((directory / name / "result.json").read_text())

    old, fixed, apps = map(report, ("before", "pair", "apps"))
    if old["passed"] or not (fixed["passed"] and fixed["matched"] and apps["passed"]):
        raise ValueError("Expected a negative control and two passing candidates")
    frames = {"mouse_probe_frame.png": ("frame", "frame_png_sha256"),
              "export_input.png": ("input", "input_frame_sha256"),
              "export_menu.png": ("menu", "menu_frame_sha256")}
    if gpu:
        rd = report("rd-partial-mips")
        if not (rd["passed"] and rd["same_language_frames"] and apps["same_texture_frames"]):
            raise ValueError("Missing RD acceptance in a reference or app")
    result = {}
    for method, slot, suffix in (("mobile", "launch", ""), ("forward_plus", "forward_plus", "-forward-plus")):
        expected = fixed["runs"]["kotlin-" + method]["frames"]
        for language in ("kotlin", "csharp"):
            name = language + "-" + method
            before = old["runs"][name]
            stale = ("EXPORT_MENU baseline=true reordered=false suppressed=false opened=true drawn=true "
                     "selected=true released=true hits=[11, 10, 10, 11]")
            if before["exit"] != 1 or before["rows"].count(stale) != 1 or "MOUSE_RESULT failures=1" not in before["rows"]:
                raise ValueError(f"{name}: did not isolate the shortcut regression")
            if before["frames"]["export_menu.png"] == expected["export_menu.png"]:
                raise ValueError(f"{name}: disabled appearance unchanged")
            for group, code in (("before", 1), ("pair", 0)):
                log = (directory / group / name / "engine.log").read_text()
                observation = f"PASSIVE_OBSERVED activated=false front_unchanged=true pointer_unchanged=true timeout=false child_exit={code}"
                if observation not in log or "ERROR:" in log or "leaked at exit" in log:
                    raise ValueError(f"{group}/{name}: unexpected diagnostics or desktop activity")
            for frame in frames:
                file, = (directory / "pair" / name).rglob(frame)
                if digest(file) != expected[frame]:
                    raise ValueError(f"{name}: unmatched reference {frame}")

        for variant in ("debug", "release"):
            name = variant + suffix
            launch = apps["products"][variant][slot]
            for frame, (label, key) in frames.items():
                actual = digest(directory / "apps" / f"{name}-{label}.png")
                if actual != expected[frame] or actual != launch[key]:
                    raise ValueError(f"{name}: unmatched app {frame}")
            log = (directory / "apps" / f"{name}-app.log").read_text()
            counters, = [line for line in log.splitlines() if "script counters:" in line]
            ledger = {key: int(count) for key, count in re.findall(
                r"\b(instance_create|instance_free|instances_alive|owned_live)=(\d+)", counters)}
            if not (ledger["instance_create"] == ledger["instance_free"] > 0
                    and ledger["instances_alive"] == ledger["owned_live"] == 0):
                raise ValueError(f"{name}: unexpected cleanup {ledger}")
            result[name] = dict(frames=expected, ledger=ledger)
            if gpu:
                for label in ("partial", "complete"):
                    actual = digest(directory / "apps" / f"{name}-{label}.png")
                    if actual != launch["texture_frames"][label]:
                        raise ValueError(f"{name}: {label} app frame mismatch")
                    for language in ("kotlin", "csharp"):
                        for mode in ("safe", "separate"):
                            ref = f"after-{language}-{method}-{mode}"
                            frame = label + ".png"
                            if (not rd["runs"][ref]["passed"] or actual != rd["runs"][ref]["frames"][frame]
                                    or actual != digest(directory / "rd-partial-mips" / ref / frame)):
                                raise ValueError(f"{name}: {label} differs from {ref}")
                result[name]["textures"] = launch["texture_frames"]
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="Parent of before, pair and apps log directories")
    parser.add_argument("--gpu-readback", action="store_true", help="Also compare both mip frames with rd-partial-mips")
    args = parser.parse_args()
    print(json.dumps(verify(args.directory, gpu=args.gpu_readback), indent=2))
