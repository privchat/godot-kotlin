#!/usr/bin/env python3
"""Compose the tested 4.8-stable window/Metal fixes without editing an engine checkout."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
# The bridge already returns the device to the main thread on shutdown.
# Applying render-thread-device-shutdown as well would patch that path twice.
PATCHES = (
    "macos-passive-window",
    "macos-passive-startup",
    "macos-passive-pointer",
    "macos-subwindow-render-sync",
    "control-stale-focus-paths",
    "shortcut-context-lifetime",
    "subviewport-stretch-mapping",
    "inspector-resource-tooltip-refresh",
    "menu-bar-popup-identity",
    "rd-texture-bridge-ordering",
    "rd-texture-material-placeholder",
    "rd-texture-attachment-validation",
    "rd-volume-image-readback",
    "rd-image-readback-channels",
    "rd-partial-image-mips",
    "texture-async-mip-extent",
    "decal-clear-render-buffer",
    "animated-texture-clear-proxy",
    "vrs-attachment-unbind",
)


# Apply dependent patches after the layout and hover paths they extend.
INTERACTION_PATCHES = (
    "item-list-tooltip-refresh",
    "tree-tooltip-refresh",
    "tab-menu-tooltip-refresh",
    "rich-text-image-tooltip-refresh",
    "rich-text-link-hover-refresh",
    "graphedit-connection-hover-refresh",
    "graphedit-suspended-connection-geometry",
    "graphedit-drag-target-refresh",
    "scene-tree-tooltip-refresh",
)


def compose(engine, *, editor_preview=False, interactions=False, local_device=False, button_shortcuts=False, control_hover=False, word_hover=False):
    lock = json.loads((ROOT / "tools.lock.json").read_text())
    if lock["godot_release"] != "4.8-stable":
        raise ValueError("Requalify the Metal profile before changing the release")
    commit = lock["engine_commit"]
    git = ["git", "-C", str(engine.resolve(strict=True))]
    if subprocess.check_output([*git, "rev-parse", "HEAD"], text=True).strip() != commit:
        raise ValueError(f"Expected engine HEAD {commit}")
    objects = subprocess.check_output([*git, "rev-parse", "--git-path", "objects"], text=True).strip()
    patches = ROOT / "patches" / "godot-4.8-stable"
    with tempfile.TemporaryDirectory(prefix="metal-patch-") as directory:
        scratch = Path(directory)
        (scratch / "objects").mkdir()
        # Use the pinned tree, never the caller's index or local modifications.
        env = dict(os.environ, GIT_INDEX_FILE=str(scratch / "index"),
                   GIT_OBJECT_DIRECTORY=str(scratch / "objects"),
                   GIT_ALTERNATE_OBJECT_DIRECTORIES=str((engine / objects).resolve()))

        def run(*args):
            return subprocess.check_output([*git, *args], env=env)

        run("read-tree", commit)
        for name in PATCHES:
            run("apply", "--cached", "--whitespace=error-all", str(patches / (name + ".patch")))
        if editor_preview:
            from editor_kotlin_preview import PREVIEW_PATCHES
            for patch in PREVIEW_PATCHES:
                if "probe" in patch.name:
                    continue
                # The third context line is an include added only by the test hooks.
                context = ["-C2"] if patch.name == "editor-resource-preview-kotlin-default-small.patch" else []
                run("apply", "--cached", "--whitespace=error-all", *context, str(patch))
            for name in ("editor-help-deferred-shutdown", "editor-preview-registration-cache",
                         "editor-preview-path-cache", "editor-gradient-preview-worker"):
                run("apply", "--cached", "--whitespace=error-all", str(patches / (name + ".patch")))
        if local_device:
            run("apply", "--cached", "--whitespace=error-all", str(patches / "metal-empty-frame-fence.patch"))
        if interactions:
            for name in INTERACTION_PATCHES:
                run("apply", "--cached", "--whitespace=error-all", str(patches / (name + ".patch")))
        if button_shortcuts:
            run("apply", "--cached", "--whitespace=error-all", str(patches / "button-shortcut-tooltip.patch"))
        if control_hover:
            if not button_shortcuts:
                raise ValueError("Control hover requires --button-shortcuts")
            run("apply", "--cached", "--whitespace=error-all", str(patches / "control-hover-ownership.patch"))
            run("apply", "--cached", "--whitespace=error-all", str(patches / "control-clip-repick.patch"))
            run("apply", "--cached", "--whitespace=error-all", str(patches / "control-clip-drop.patch"))
            run("apply", "--cached", "--whitespace=error-all", str(patches / "control-drag-focus-loss.patch"))
            run("apply", "--cached", "--whitespace=error-all", str(patches / "control-drag-source-exit.patch"))
        if word_hover:
            if not control_hover:
                raise ValueError("Word hover requires --control-hover")
            run("apply", "--cached", "--whitespace=error-all", str(patches / "text-edit-word-tooltip.patch"))
        run("diff", "--cached", "--check", commit)
        return run("diff", "--cached", "--no-color", "--no-ext-diff", "--no-textconv",
                   "--src-prefix=a/", "--dst-prefix=b/", "--abbrev=10", commit)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("engine", type=Path, help="Local clone at the locked upstream commit")
    parser.add_argument("output", type=Path, help="New patch file, must not exist")
    parser.add_argument("--editor-preview", action="store_true", help="Include preview dispatch without test hooks")
    parser.add_argument("--interactions", action="store_true", help="Include stationary tooltips and GraphEdit fixes")
    parser.add_argument("--local-device", action="store_true", help="Signal fences for empty Metal local-device frames")
    parser.add_argument("--button-shortcuts", action="store_true", help="Refresh visible shortcut labels after rebinding")
    parser.add_argument("--control-hover", action="store_true", help="Refresh inherited Control and folded title tooltips")
    parser.add_argument("--word-hover", action="store_true", help="Refresh TextEdit word hints on edit, scroll and rebinding")
    args = parser.parse_args()
    patch = compose(args.engine, editor_preview=args.editor_preview, interactions=args.interactions,
                    local_device=args.local_device, button_shortcuts=args.button_shortcuts, control_hover=args.control_hover,
                    word_hover=args.word_hover)
    with args.output.open("xb") as stream:
        stream.write(patch)
