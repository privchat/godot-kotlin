#!/usr/bin/env python3
"""P5-163 — every class of the pinned dump the generated API does not wrap (95 before P5-164), each with its reason,
split as the matrix asks: what kind of editor API it is and how it lives, whether a running game has it at all, and
which are generator signature limits. Writes logs/development/ungenerated-classes.json.

Runtime availability is measured, not assumed: api_probe X14 prints `class_registered=` from inside the exported
Debug and Release products (export templates, built without the editor) and from a desktop game run of the tools
binary; see logs/development/macos-*product-api_probe.log and api-probe.log.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
release = json.loads((ROOT / "tools.lock.json").read_text())["godot_release"]
dump = json.loads((ROOT / "godot-api" / release / "extension_api.json").read_text())
coverage = json.loads((ROOT / "logs/development/api-coverage.json").read_text())
generated = {c["name"] for c in coverage["classes"]}
parents = {c["name"]: c.get("inherits") for c in dump["classes"]}
singletons = {s["name"] for s in dump["singletons"]}
EXTENSION_POINTS = {"EditorScript", "EditorSyntaxHighlighter", "GDScriptSyntaxHighlighter", "EditorVCSInterface",
                    "EditorResourcePreviewGenerator", "EditorSceneFormatImporter", "EditorScenePostImport",
                    "EditorExportPlatformExtension", "EditorNode3DGizmo"}


def ancestors(name):
    out = []
    while name:
        name = parents.get(name)
        if name:
            out.append(name)
    return out


def measured(log):
    path = ROOT / "logs/development" / log
    if not path.exists():
        return None
    line = next((l for l in path.read_text().splitlines() if l.startswith("API_EDITOR_BOUNDARY=")), None)
    return line and line.split("class_registered=")[1].split(" ")[0] == "true"


runtime = {"exported debug product": measured("macos-product-api_probe.log"),
           "exported release product": measured("macos-release-product-api_probe.log"),
           "desktop game run (tools binary)": measured("api-probe.log")}
rows = []
for c in dump["classes"]:
    name = c["name"]
    editor = c.get("api_type") == "editor"
    if name in generated and not editor:
        continue
    chain = ancestors(name)
    if name in generated:
        kind, reason = "editor: generated", "editor API reached from an editor object or a Kotlin tool script"
    elif name == "GridMapEditorPlugin":
        kind, reason = "editor: built-in GridMap editor", "engine-owned module factory, no user plugin registration entry"
    elif name == "GDScriptSyntaxHighlighter":
        kind, reason = "editor: built-in GDScript highlighter", "stock native factory drops an attached script; the optional pinned clone patch preserves it"
    elif name == "EditorVCSInterface":
        kind, reason = "editor: extension point", "native KotlinGitStatus adapter supports tracked status, history, diffs and guarded local operations; the base has no generated Kotlin wrapper"
    elif name == "EditorResourcePreviewGenerator":
        kind, reason = "editor: extension point", "optional pinned engine patch validates registry and shutdown with a headless CPU generator; Kotlin worker callbacks and renderer paths remain open"
    elif not editor and name in singletons and name.endswith("Manager"):
        kind, reason = "out of scope: server registry singleton", "registers server implementations; not a game API"
    elif not editor and (name.startswith("Java") or name.startswith("JavaScript")):
        kind, reason = "other platform bridge", "Android (Java) and Web (JavaScript) bridges; no macOS behaviour to bind"
    elif not editor and any(p in singletons for p in chain[:1]):
        kind, reason = "generator limit: derives from a singleton", "the singleton is a Kotlin object, which nothing can extend"
    elif name in singletons:
        kind, reason = "editor: singleton", "editor-process singleton (language server)"
    elif name.endswith("Plugin") or name in EXTENSION_POINTS:
        kind, reason = "editor: extension point", "subclassed and registered with the editor (EditorPlugin.add_*); needs a Kotlin EditorPlugin path, not a call surface"
    elif name.startswith("ResourceImporter") or name.startswith("EditorExportPlatform") or \
            (name.startswith("EditorSceneFormatImporter") and name != "EditorSceneFormatImporter"):
        kind, reason = "editor: built-in importer / export platform", "engine-owned instances behind import and export; few or no methods"
    elif "Control" in chain or name in ("EditorInspector",):
        kind, reason = "editor: editor UI (Control)", "nodes of the editor's own UI, owned by the editor"
    else:
        kind, reason = "editor: editor object", "objects the editor hands to plugins and tools (sessions, presets, profiles, previews)"
    rows.append({"class": name, "api_type": c.get("api_type"), "kind": kind, "reason": reason,
                 "methods": len(c.get("methods", [])), "runtime": "editor process only" if editor else "registered in every build"})
summary = {}
for r in rows:
    summary[r["kind"]] = summary.get(r["kind"], 0) + 1
out = {"runtime_measured_class_registered": runtime, "summary": summary, "rows": rows}
(ROOT / "logs/development/ungenerated-classes.json").write_text(json.dumps(out, indent=1) + "\n")
print(json.dumps(runtime))
print(json.dumps(summary, indent=1))
