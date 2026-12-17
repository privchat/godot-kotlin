"""Independent local RenderingDevice control for the final 1x1 mip of 257x129."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile


def verify(text, original, backend):
    lines = text.splitlines()
    if sum(line.startswith(f'HEADLESS_LOCAL_{backend.upper()} device= Apple ') for line in lines) != 1:
        raise ValueError("missing device")
    expected = []
    for i in range(8):
        correct = not original or i % 2 == 0
        prior = original or i % 2 == 0
        expected.append(f"TAIL round={i} prefix=true correct={str(correct).lower()} prior={str(prior).lower()}")
    if [line for line in lines if line.startswith("TAIL ")] != expected:
        raise ValueError("unexpected final mip or control")
    if any(word in text for word in ("ERROR:", "leaked", "falling back to")):
        raise ValueError("engine diagnostics")


def verify_sync(text):
    expected = ["SYNC initial=true"] + [
        f"SYNC round={i} updated=true stable=true" for i in range(8)
    ]
    if [line for line in text.splitlines() if line.startswith("SYNC ")] != expected:
        raise ValueError("missing or incorrect initial, updated or post-callback synchronous readback")


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("original", "vulkan", "metal", "icd", "logs"):
        parser.add_argument("--" + key, required=True, type=Path)
    args = parser.parse_args()
    args.logs.mkdir(parents=True)
    source = Path(__file__).with_suffix(".gd")
    report = {"script": digest(source), "icd": digest(args.icd)}
    with tempfile.TemporaryDirectory() as tmp:
        project = Path(tmp)
        (project / "project.godot").write_text("config_version=5\n")
        (project / source.name).write_bytes(source.read_bytes())
        for name in ("original", "vulkan", "metal"):
            engine = getattr(args, name).resolve(strict=True)
            backend = "metal" if name == "metal" else "vulkan"
            env = dict(os.environ, GODOT_KOTLIN_HEADLESS_VULKAN=str(int(backend == "vulkan")),
                       GODOT_KOTLIN_HEADLESS_METAL=str(int(backend == "metal")))
            if backend == "vulkan":
                env["VK_DRIVER_FILES"] = str(args.icd.resolve(strict=True))
            for mode in ("safe", "separate"):
                key = name + "-" + mode
                cmd = [str(engine), "--headless", "--render-thread", mode, "--script", "res://" + source.name]
                if name == "original":
                    cmd += ["--", "--expect-incorrect-mips"]
                run = subprocess.run(cmd, cwd=project, env=env, text=True, stdout=subprocess.PIPE,
                                     stderr=subprocess.STDOUT, timeout=45)
                (args.logs / (key + ".log")).write_text(run.stdout)
                report[key] = dict(command=cmd, engine=digest(engine), exit=run.returncode)
                (args.logs / "runs.json").write_text(json.dumps(report, indent=2) + "\n")
                run.check_returncode()
                verify(run.stdout, name == "original", backend)
                verify_sync(run.stdout)
                print(key, "8/8 expected outcomes")


if __name__ == "__main__":
    main()
