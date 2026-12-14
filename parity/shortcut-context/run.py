"""Reproduce the stock shortcut fallback and compare fixed windows on both render threads."""
import argparse
from pathlib import Path
import sys
from zipfile import ZIP_DEFLATED, ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from passive_tooltip_matrix import qualify


def trace(original):
    values = [(1, 0, 0), (1, 1, 0), (1, 1, 1)]
    values.extend([(1, 2, 1), (1, 2, 2), (1, 2, 3)] if original else [(1, 1, 2), (1, 1, 2), (1, 1, 3)])
    values.append((1, 2, 4) if original else (1, 1, 4))
    return [f"CONTEXT_UI step={name} hits={v}" for name, v in zip(
        ("child", "self", "outside", "removed", "restricted", "rebound", "global"), values, strict=True)]


if __name__ == "__main__":
    cli = argparse.ArgumentParser(add_help=False, allow_abbrev=False)
    cli.add_argument("--before")
    cli.add_argument("--logs", type=Path)
    args, _ = cli.parse_known_args()
    frames = {step + ".png" for step in ("child", "self", "outside", "removed", "rebound")}
    result = qualify(
        Path(__file__).with_name("probe.gd"), control="ShortcutContext",
        kotlin_fixture="kotlin_shortcut_tooltip.kt", csharp_fixture="ShortcutTooltipReference.cs",
        compare_threads=args.before is None, marker="CONTEXT_UI",
        before=trace(True), after=trace(False), screenshots=frames, before_screenshots=frames,
        official_traces=trace(True), official_stale=True,
    )
    if not result:
        directory = args.logs
        with ZipFile(directory / "evidence.zip", "x", ZIP_DEFLATED) as archive:
            for path in sorted(directory.rglob("*")):
                if path.is_file() and path.suffix in (".png", ".log", ".json"):
                    archive.write(path, path.relative_to(directory))
    raise SystemExit(result)
