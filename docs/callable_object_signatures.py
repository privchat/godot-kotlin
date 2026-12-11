#!/usr/bin/env python3
"""P5-155 — every generated-API signature of the pinned dump that answers or takes a `Callable`, or answers a bare
`Object`, with its generator status from logs/development/api-coverage.json. Writes
logs/development/callable-object-signatures.json."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
release = json.loads((ROOT / "tools.lock.json").read_text())["godot_release"]
dump = json.loads((ROOT / "godot-api" / release / "extension_api.json").read_text())
coverage = json.loads((ROOT / "logs/development/api-coverage.json").read_text())
status = {(c["name"], m["kind"], m["name"]): (m["status"], m.get("reason"), m.get("kotlin"))
          for c in coverage["classes"] for m in c["members"]}
rows = []
for c in dump["classes"]:
    if c.get("api_type") == "editor":
        continue
    for m in c.get("methods", []):
        ret = (m.get("return_value") or {}).get("type")
        kinds = []
        if ret == "Callable":
            kinds.append("callable-return")
        if ret == "Object":
            kinds.append("object-return")
        if any(a["type"] == "Callable" for a in m.get("arguments", [])):
            kinds.append("callable-argument")
        for kind in kinds:
            rows.append({"class": c["name"], "method": m["name"], "kind": kind, "virtual": m.get("is_virtual", False),
                         "status": status.get((c["name"], "method", m["name"]), ("class not generated", None, None))})
summary = {}
for r in rows:
    summary.setdefault(r["kind"], {}).setdefault(r["status"][0], 0)
    summary[r["kind"]][r["status"][0]] += 1
(ROOT / "logs/development/callable-object-signatures.json").write_text(json.dumps({"summary": summary, "rows": rows}, indent=1) + "\n")
print(json.dumps(summary))
for r in rows:
    if r["status"][0] != "generated":
        print(" ", r["kind"], r["class"] + "." + r["method"], r["status"][0], r["status"][1])
