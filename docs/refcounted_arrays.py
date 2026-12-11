#!/usr/bin/env python3
"""P5-150 — every signature of the pinned dump whose container holds reference counted objects, with its generator
status from logs/development/api-coverage.json. Writes logs/development/refcounted-array-signatures.json.

A signature is listed when its type is `typedarray::X` with X a RefCounted class, or a resource-hint spelling
`typedarray::24/17:X` (PROPERTY_HINT_RESOURCE_TYPE inside an Array hint), for a property, an argument or a return.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
release = json.loads((ROOT / "tools.lock.json").read_text())["godot_release"]
dump = json.loads((ROOT / "godot-api" / release / "extension_api.json").read_text())
coverage = json.loads((ROOT / "logs/development/api-coverage.json").read_text())
parents = {c["name"]: c.get("inherits") for c in dump["classes"]}


def refcounted(name):
    while name:
        if name == "RefCounted":
            return True
        name = parents.get(name)
    return False


def element(type_):
    if not type_ or not type_.startswith("typedarray::"):
        return None
    inner = type_.removeprefix("typedarray::")
    hint = "/" in inner
    if hint:
        inner = inner.split(":", 1)[1] if ":" in inner else ""
    return inner, hint


status = {}
for c in coverage["classes"]:
    for m in c["members"]:
        status[(c["name"], m["kind"], m["name"])] = (m["status"], m.get("reason"), m.get("kotlin"))

rows = []
for c in dump["classes"]:
    if c.get("api_type") == "editor":
        continue
    for p in c.get("properties", []):
        e = element(p["type"])
        if e and (e[1] or refcounted(e[0])):
            rows.append({"class": c["name"], "kind": "property", "name": p["name"], "type": p["type"], "element": e[0],
                         "resource_hint": e[1], "status": status.get((c["name"], "property", p["name"]))})
    for m in c.get("methods", []):
        ret = (m.get("return_value") or {}).get("type")
        e = element(ret)
        if e and (e[1] or refcounted(e[0])):
            rows.append({"class": c["name"], "kind": "return", "name": m["name"], "type": ret, "element": e[0],
                         "resource_hint": e[1], "status": status.get((c["name"], "method", m["name"]))})
        for a in m.get("arguments", []):
            e = element(a["type"])
            if e and (e[1] or refcounted(e[0])):
                rows.append({"class": c["name"], "kind": "argument", "name": m["name"] + "(" + a["name"] + ")", "type": a["type"],
                             "element": e[0], "resource_hint": e[1], "status": status.get((c["name"], "method", m["name"]))})

out = ROOT / "logs/development/refcounted-array-signatures.json"
summary = {}
for r in rows:
    st = r["status"][0] if r["status"] else "not in coverage (class not generated)"
    summary.setdefault(r["kind"], {}).setdefault(st, 0)
    summary[r["kind"]][st] += 1
out.write_text(json.dumps({"summary": summary, "rows": rows}, indent=1) + "\n")
print(json.dumps(summary, indent=1))
print(f"{len(rows)} signatures -> {out.relative_to(ROOT)}")
