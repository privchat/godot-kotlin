"""P5-332 typed-array answer census — recomputed from the pinned dump and the archived coverage reports.

Denominator: the 1058 classes the coverage report lists (editor/bulk exclusions already applied). A property's
element type is resolved through its GETTER's return_value.type, not its own `type` declaration — the P5-299 rule
(CodeEdit.code_completion_prefixes declares PackedStringArray but its getter answers typedarray::String).

Run: PYTHONDONTWRITEBYTECODE=1 python3 logs/qoder-parity/p5332-census.py
"""
import collections
import json
import pathlib

ROOT = pathlib.Path("/Users/brian/projects/MMORPG/godot-kotlin")
dump = json.loads((ROOT / "godot-api/4.8-beta2/extension_api.json").read_text())
before = json.loads((ROOT / "logs/qoder-parity/p5332-coverage-before.json").read_text())
after = json.loads((ROOT / "logs/qoder-parity/p5332-coverage-after.json").read_text())


def index(report):
    return {(c["name"], m["kind"], m["name"]): m for c in report["classes"] for m in c["members"]}


B, A = index(before), index(after)
reported = {c["name"] for c in after["classes"]}
cls = {c["name"]: c for c in dump["classes"]}
builtin = {b["name"] for b in dump["builtin_classes"]}
packed = {n for n in builtin if n.startswith("Packed")}
scalar = {"bool", "int", "float", "String"}
mathonly = builtin - (scalar | packed | {"NodePath", "RID", "Dictionary", "Array", "Variant", "StringName", "Callable", "Signal"})
objectclasses = {c["name"] for c in dump["classes"]}


def kind(element):
    if element in scalar or element in mathonly or element in packed or element in ("NodePath", "RID", "Dictionary", "Array"):
        return "a"
    if element in ("StringName", "Variant"):
        return "b"
    return "c"


rows = []
for cname in sorted(reported):
    c = cls.get(cname)
    if c is None:
        continue
    methods = {m["name"]: m for m in c.get("methods", [])}
    for m in c.get("methods", []):
        t = (m.get("return_value") or {}).get("type", "")
        if t.startswith("typedarray::"):
            rows.append((cname, "method", m["name"], t.split("::", 1)[1]))
    for p in c.get("properties", []):
        getter = methods.get(p.get("getter", ""))
        t = (getter.get("return_value") or {}).get("type", "") if getter else p["type"]
        if t.startswith("typedarray::"):
            rows.append((cname, "property", p["name"], t.split("::", 1)[1]))

R = {(cn, k, n): e for cn, k, n, e in rows}
moved = {key for key in B.keys() & A.keys() if B[key]["kotlin"] != A[key]["kotlin"]}

print(f"reported classes={len(reported)}  listed members before={len(B)} after={len(A)}")
print(f"appeared={len(A.keys() - B.keys())}  vanished={len(B.keys() - A.keys())}")
print(f"typedarray answers/properties in the dump over those classes={len(rows)} "
      f"({dict(collections.Counter(k for _, k, _, _ in rows))})")
print(f"distinct element spellings={len({e for _, _, _, e in rows})}")
print(f"class split={dict(collections.Counter(kind(e) for _, _, _, e in rows))}")
status = collections.Counter((kind(e), A.get(key, {}).get("status", "absent")) for key, e in R.items())
for key in sorted(status):
    print(f"  {key}: {status[key]}")
generated = {key for key, e in R.items() if A.get(key, {}).get("status") == "generated"}
print(f"generated typedarray face={len(generated)}")
for k in ("a", "b", "c"):
    sub = {key for key in generated if kind(R[key]) == k}
    print(f"  {k}-class generated={len(sub)}  moved this batch={len(sub & moved)}  still erased={len(sub - moved)}")
print(f"moved={len(moved)} ({dict(collections.Counter(k[1] for k in moved))})  distinct elements={len({R[k] for k in moved})}")
print(f"moved is a subset of the dump rows: {moved <= set(R)}")
agen = {key for key in generated if kind(R[key]) == "a"}
print(f"a-class generated already typed before this batch={len(agen - moved)}")
for key in sorted(agen - moved):
    print(f"  {key[0]}.{key[2]} element={R[key]} kotlin={A[key]['kotlin']}")
print("a-class skipped reasons:",
      dict(collections.Counter(A.get(key, {}).get("reason") for key, e in R.items()
                               if kind(e) == "a" and A.get(key, {}).get("status") == "skipped")))
print("b-class generated elements:", dict(collections.Counter(R[k] for k in generated if kind(R[k]) == "b")))
cgen = {key for key in generated if kind(R[key]) == "c"}
print(f"c-class generated={len(cgen)} distinct object element classes={len({R[k] for k in cgen})} "
      f"all are dump classes={all(R[k] in objectclasses for k in cgen)}")
dist = collections.Counter(R[k] for k in moved)
print("moved element distribution:", dict(dist.most_common()))
print("distribution sum:", sum(dist.values()))
print("totals before:", before["totals"])
print("totals after :", after["totals"])
print("totals identical:", before["totals"] == after["totals"])
print("manifest before:", before["manifest"]["generated"][:16], "after:", after["manifest"]["generated"][:16])
print("handWrittenHashesChecked:", after["handWrittenHashesChecked"])
changed_fields = [f for f in ("status", "reason", "signature")
                  if any(B[k][f] != A[k][f] for k in B.keys() & A.keys())]
print("fields changed besides kotlin:", changed_fields)