#!/usr/bin/env python3
"""P5-4 — a versioned local release package, and its proof that it builds from what it contains.

  python3 release.py pack      — dist/godot-kotlin-<version>+<commit>.tar.gz (+ .sha256), from a clean tree
  python3 release.py verify    — extract the newest package into a temporary directory, re-hash every file against
                                 MANIFEST.json, then `dev.py setup` + `demo.py check` from the extracted source

Layout inside the archive (`godot-kotlin-<version>+<commit>/`):
  source/        `git archive` of the commit: the binding, its build, the tools, docs, test project and sample game
  addon/         addons/godot-kotlin as a game copies it (plugin, export plugin, build panel, .gdextension); the
                 libraries are per game — they carry that game's compiled script tables — so they are built, not shipped
  prebuilt/      Kotlin Dodge's exported macOS app, a runnable artefact of this commit
  MANIFEST.json  version, commit, pinned toolchains, and the SHA-256 of every other file in the package
  RELEASE_NOTES.md
Nothing is uploaded anywhere: the package stays in dist/.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DIST = ROOT / "dist"
ADDON_FILES = ("plugin.cfg", "godot_kotlin.gdextension", "kotlin_editor_plugin.gd", "kotlin_export_plugin.gd",
               "kotlin_build_panel.gd")


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def extract(tar, target):
    """`extractall` with the "data" safety filter where this Python has it (3.12+; Xcode's python3 is 3.9)."""
    if hasattr(tarfile, "data_filter"):
        tar.extractall(target, filter="data")
    else:
        tar.extractall(target)


def git(*args):
    return subprocess.run(["git", *args], cwd=ROOT, check=True, capture_output=True, text=True).stdout.strip()


def version():
    base = re.search(r'^version = "([^"]+)"', (ROOT / "binding/build.gradle.kts").read_text(), re.M).group(1)
    return f"{base}+{git('rev-parse', '--short=8', 'HEAD')}"


def pack():
    if git("status", "--porcelain", "--untracked-files=no"):
        raise RuntimeError("release: the working tree has uncommitted changes; a release is cut from a commit")
    product = ROOT / "binding/build-dodge/macos/KotlinDodge.app"
    if not product.exists():
        raise RuntimeError("release: no Kotlin Dodge product; run `python3 demo.py export` first")
    name = f"godot-kotlin-{version()}"
    stage = DIST / name
    if stage.exists():
        shutil.rmtree(stage)  # exclusively this script's output
    (stage / "source").mkdir(parents=True)
    archive = subprocess.run(["git", "archive", "--format=tar", "HEAD"], cwd=ROOT, check=True, capture_output=True).stdout
    with tarfile.open(fileobj=__import__("io").BytesIO(archive)) as tar:
        extract(tar, stage / "source")
    (stage / "addon/godot-kotlin").mkdir(parents=True)
    for file in ADDON_FILES:
        shutil.copyfile(ROOT / "test-project/addons/godot-kotlin" / file, stage / "addon/godot-kotlin" / file)
    (stage / "prebuilt").mkdir()
    shutil.copytree(product, stage / "prebuilt/KotlinDodge.app", symlinks=True)
    lock = json.loads((ROOT / "tools.lock.json").read_text())
    gradle = re.search(r"gradle-([\d.]+)-bin", (ROOT / "binding/gradle/wrapper/gradle-wrapper.properties").read_text()).group(1)
    kotlin = re.search(r'kotlin\("multiplatform"\) version "([^"]+)"', (ROOT / "binding/build.gradle.kts").read_text()).group(1)
    status = (ROOT / "logs/qoder-parity/STATUS.md").read_text().split("\n\n")
    notes = [block for block in status if block.startswith("**P")][:12]
    (stage / "RELEASE_NOTES.md").write_text(
        f"# godot-kotlin {version()}\n\nCommit `{git('rev-parse', 'HEAD')}`. Godot {lock['godot_release']} "
        f"(`{lock['engine_commit'][:9]}`), Kotlin {kotlin}, Gradle {gradle}.\n\nBuild from `source/` with the README; "
        f"the archives the build needs are pinned in `source/tools.lock.json`.\n\n## Latest milestones\n\n"
        + "\n\n".join(notes) + "\n")
    files = {}
    for path in sorted(stage.rglob("*")):
        if path.is_file() and not path.is_symlink():
            files[str(path.relative_to(stage))] = sha256(path)
    manifest = {"name": name, "version": version(), "commit": git("rev-parse", "HEAD"),
                "godot": lock["godot_release"], "engine_commit": lock["engine_commit"], "kotlin": kotlin,
                "gradle": gradle, "pinned_archives": lock["required"], "files": files}
    (stage / "MANIFEST.json").write_text(json.dumps(manifest, indent=2) + "\n")
    tarball = DIST / f"{name}.tar.gz"
    with tarfile.open(tarball, "w:gz") as tar:
        tar.add(stage, arcname=name)
    (DIST / f"{name}.tar.gz.sha256").write_text(f"{sha256(tarball)}  {tarball.name}\n")
    print(f"release: {tarball.relative_to(ROOT)} ({tarball.stat().st_size} B, {len(files)} files, "
          f"sha256 {sha256(tarball)[:16]})")
    return tarball


def verify(tools, *, headless=False):
    tarballs = sorted(DIST.glob("godot-kotlin-*.tar.gz"), key=lambda p: p.stat().st_mtime)
    if not tarballs:
        raise RuntimeError("release: nothing packed yet")
    tarball = tarballs[-1]
    expected = (DIST / f"{tarball.name}.sha256").read_text().split()[0]
    if sha256(tarball) != expected:
        raise RuntimeError("release: the archive does not match its .sha256")
    work = Path(tempfile.mkdtemp(prefix="godot-kotlin-release-"))
    with tarfile.open(tarball) as tar:
        extract(tar, work)
    root = next(work.iterdir())
    manifest = json.loads((root / "MANIFEST.json").read_text())
    bad = [name for name, digest in manifest["files"].items() if sha256(root / name) != digest]
    if bad:
        raise RuntimeError(f"release: {len(bad)} file(s) differ from MANIFEST.json, first {bad[0]}")
    source = root / "source"
    results = {"package": tarball.name, "extracted_to": str(root), "files_checked": len(manifest["files"]), "steps": []}
    demo_check = ["demo.py", "check"]
    if headless:
        demo_check.append("--headless")
        results["window_checks_skipped"] = True
    for step in (["dev.py", "setup", "--from", str(tools)], demo_check):
        log = ROOT / "logs/development" / ("release-verify-" + "-".join(step[:2]).replace(".py", "") + ".log")
        with open(log, "w") as out:
            code = subprocess.run([sys.executable, *step], cwd=source, stdout=out, stderr=subprocess.STDOUT).returncode
        results["steps"].append({"command": " ".join(step), "exit": code, "log": str(log.relative_to(ROOT))})
        if code:
            break
    results["passed"] = all(step["exit"] == 0 for step in results["steps"]) and len(results["steps"]) == 2
    (ROOT / "logs/development/release-verify.json").write_text(json.dumps(results, indent=2) + "\n")
    if not results["passed"]:
        raise RuntimeError(f"release: building from the package failed; see logs/development/release-verify.json")
    print(f"release verify: {results['files_checked']} files match MANIFEST.json; setup + {' '.join(demo_check)} passed "
          f"from {source}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=("pack", "verify"))
    parser.add_argument("--tools", default=str(ROOT / "tools"))
    parser.add_argument("--headless", action="store_true", help="verify without opening the demo window")
    args = parser.parse_args()
    try:
        pack() if args.command == "pack" else verify(args.tools, headless=args.headless)
    except (RuntimeError, OSError, subprocess.CalledProcessError) as failure:
        print("FAILED:", failure)
        raise SystemExit(1)
