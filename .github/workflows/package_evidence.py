"""Collect only this checkout's current CI outputs, including executable app bundles."""
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]


def collect(root, destination, outcome, env):
    destination.mkdir(parents=True, exist_ok=False)
    temporary = Path(env["RUNNER_TEMP"])
    start = (temporary / "parity-started").stat().st_mtime_ns
    sha = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()
    if sha != env["GITHUB_SHA"]:
        raise ValueError("checkout differs from workflow SHA")
    shutil.copy2(temporary / "acceptance.log", destination)
    lock = root / "tools.lock.json"
    shutil.copy2(lock, destination)
    shutil.copy2(root / "binding/compiler-tools/analysis-probe/dependencies.sha256", destination)
    release = json.loads(lock.read_text())["godot_release"]
    shutil.copy2(root / "tools" / f"release-{release}.json", destination)
    logs = root / "logs/development"
    copied = destination / "logs"
    copied.mkdir()
    for item in sorted(logs.iterdir()):
        if item.is_file() and not item.is_symlink() and item.stat().st_mtime_ns >= start:
            shutil.copy2(item, copied)
    suite = env.get("CI_SUITE")
    if outcome == "success":
        ci = json.loads((copied / (f"ci-{suite}-results.json" if suite else "ci-results.json")).read_text())
        if ci.get("suite") != suite or ci["commit"] != sha or ci["state"] != "finished" or not ci["passed"]:
            raise ValueError("acceptance record does not match the successful run")
        for entry in ci["steps"]:
            if entry["exit"] or not (copied / Path(entry["log"]).name).is_file():
                raise ValueError(f"missing or failed acceptance step: {entry['command']}")
    if outcome == "success" and suite in (None, "exports"):
        for variant, folder in (("debug", "macos"), ("release", "macos-release")):
            app = root / "binding/build" / folder / "KotlinPreview.app"
            subprocess.run(["ditto", "-c", "-k", "--keepParent", str(app),
                            str(destination / f"{variant}.zip")], check=True)
    files = {}
    for item in sorted(destination.rglob("*")):
        if item.is_file():
            with item.open("rb") as handle:
                files[item.relative_to(destination).as_posix()] = hashlib.file_digest(handle, "sha256").hexdigest()
    record = {"suite": suite, "commit": sha, "run_id": env["GITHUB_RUN_ID"], "attempt": env["GITHUB_RUN_ATTEMPT"],
              "repository": env["GITHUB_REPOSITORY"], "machine": platform.machine(), "outcome": outcome,
              "sha256": files}
    (destination / "manifest.json").write_text(json.dumps(record, indent=2) + "\n")


if __name__ == "__main__":
    collect(ROOT, Path(sys.argv[1]), sys.argv[2], os.environ)
