"""Validate all shortcut transitions, including the two pre-fix reproductions."""
from pathlib import Path
import re
import sys


def verify(directory, prior=False, scoped=True):
    for language in ("kotlin", "csharp"):
        for mode in ("safe", "separate"):
            for variant in (["prior"] if prior else []) + ["stock", "patched"]:
                folder = directory / "prior" if variant == "prior" else directory
                name = "patched" if variant == "prior" else variant
                path = folder / f"{language}-{name}-{mode}.log"
                text = path.read_text()
                prefix = "mono." if language == "csharp" else ""
                kind = "official" if variant == "stock" else "kotlin_passive"
                version = f"Godot Engine v4.8.stable.{prefix}{kind}.6b1d9928d"
                if version not in text or not re.search(r"engine=[a-f0-9]{64} exit=0\s*\Z", text):
                    raise ValueError(f"Unexpected build or exit in {path}")
                if any(marker in text for marker in ("ERROR:", "leaked", "Orphan")):
                    raise ValueError(f"Engine diagnostic in {path}")
                expected = []
                for action in "control disable pause move queued panel replace restrict close".split():
                    first = (action == "control" or (variant == "stock" and action != "replace")
                             or (variant == "prior" and not scoped and action in ("queued", "panel")))
                    expected.append(f"RAPID {action} mutations=1 first={int(first)} fresh=1")
                actual = [line for line in text.splitlines() if line.startswith("RAPID ")]
                if actual != expected:
                    raise ValueError(f"Unexpected fallback in {path}: {actual}")
                if scoped:
                    first = int(variant != "patched")
                    expected = [f"SCOPED {action} mutations=1 first={1 if action == 'control' else first} fresh=1"
                                for action in ("control", "disable", "queued", "panel", "context")]
                    actual = [line for line in text.splitlines() if line.startswith("SCOPED ")]
                    if actual != expected:
                        raise ValueError(f"Unexpected scoped dispatch in {path}: {actual}")
    print(f"Verified {14 if scoped else 9} transitions per run across Kotlin/C# and both thread modes")


if __name__ == "__main__":
    verify(Path(sys.argv[1]), prior="--prior" in sys.argv, scoped=Path(sys.argv[1]).name != "stable-4.8-shortcut-rapid")
