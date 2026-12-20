"""Fetch CI-only inputs and verify them against the repository's release records."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
CENTRAL = "https://repo.maven.apache.org/maven2"
INTELLIJ = "https://packages.jetbrains.team/maven/p/ij/intellij-dependencies"
GROUPS = {
    "caffeine": (CENTRAL, "com/github/ben-manes/caffeine"),
    "checker-qual": (CENTRAL, "org/checkerframework"),
    "error_prone_annotations": (CENTRAL, "com/google/errorprone"),
    "kotlin-compiler-embeddable": (CENTRAL, "org/jetbrains/kotlin"),
    "kotlin-stdlib": (CENTRAL, "org/jetbrains/kotlin"),
    "kotlinx-coroutines-core-jvm": (INTELLIJ, "com/intellij/platform"),
    "kotlinx-serialization-core-jvm": (CENTRAL, "org/jetbrains/kotlinx"),
    "opentelemetry-api": (CENTRAL, "io/opentelemetry"),
    "opentelemetry-context": (CENTRAL, "io/opentelemetry"),
    "swift-export-embeddable": (CENTRAL, "org/jetbrains/kotlin"),
}


def fetch(folder, name, url, digest):
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / name
    temporary = target.with_suffix(target.suffix + ".part")
    try:
        subprocess.run(["curl", "--fail", "--silent", "--show-error", "--location",
                        "--retry", "3", "--output", str(temporary), url], check=True)
        with temporary.open("rb") as content:
            if hashlib.file_digest(content, "sha256").hexdigest() != digest:
                raise ValueError(f"SHA-256 mismatch for {name}")
        temporary.replace(target)
        print(f"Verified {name} SHA-256 {digest}", flush=True)
    finally:
        temporary.unlink(missing_ok=True)


def main(folder, *, runtime_only=False):
    lock = json.loads((ROOT / "tools.lock.json").read_text())
    for asset in lock["required"].values():
        fetch(folder, asset["name"], asset["url"], asset["sha256"])
    if runtime_only:
        return
    release = json.loads((ROOT / "tools" / f"release-{lock['godot_release']}.json").read_text())
    mono_name = f"Godot_v{lock['godot_release']}_mono_macos.arm64.zip"
    mono = next(asset for asset in release["assets"] if asset["name"] == mono_name)
    fetch(folder, mono_name, mono["browser_download_url"], mono["digest"].removeprefix("sha256:"))
    jar_lock = ROOT / "binding/compiler-tools/analysis-probe/dependencies.sha256"
    for line in jar_lock.read_text().splitlines():
        digest, name = line.split()
        artifact = next(key for key in GROUPS if name.startswith(key + "-"))
        version = name.removeprefix(artifact + "-").removesuffix(".jar")
        registry, group = GROUPS[artifact]
        fetch(folder / "analysis", name, f"{registry}/{group}/{artifact}/{version}/{name}", digest)
    with (folder / "mono-name").open("w") as record:
        print(mono_name, file=record)


if __name__ == "__main__":
    main(Path(sys.argv[1]), runtime_only="--runtime-only" in sys.argv[2:])
