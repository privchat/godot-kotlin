"""P5-332 — audit the coverage gate's pin delta against HEAD, item by item.

Advancing a pinned baseline to record a proven capability increase is upkeep only if the delta is exactly the
named members, every other pin is preserved verbatim, and each new spelling is independently recomputable from
the archived before/after reports and the emitted bytes. This checks all three, plus the two tables that must
NOT move (the refused table and the accessor-method baseline path).

Run: PYTHONDONTWRITEBYTECODE=1 python3 logs/qoder-parity/p5332-gate-pins.py
"""
import ast
import importlib.util
import json
import pathlib
import subprocess
import sys

ROOT = pathlib.Path("/Users/brian/projects/MMORPG/godot-kotlin")


def assign_node(text, name):
    tree = ast.parse(text)
    hits = [node for node in ast.walk(tree)
            if isinstance(node, ast.Assign) and any(getattr(t, "id", None) == name for t in node.targets)]
    assert len(hits) == 1, f"{name}: {len(hits)} assignments, expected 1"
    return hits[0]


def literal_assign(text, name):
    return ast.literal_eval(assign_node(text, name).value)


def path_assign(text, name):
    """A baseline path is `ROOT / "logs/..."`, not a literal — evaluate it against this checkout's own roots."""
    node = assign_node(text, name)
    return eval(compile(ast.Expression(node.value), "<pin>", "eval"),
                {"ROOT": ROOT, "LOGS": dev.LOGS, "BINDING": dev.BINDING})


head = subprocess.run(["git", "show", "HEAD:dev.py"], cwd=ROOT, capture_output=True, text=True, check=True).stdout
spec = importlib.util.spec_from_file_location("devmod", ROOT / "dev.py")
dev = importlib.util.module_from_spec(spec)
sys.modules["devmod"] = dev
spec.loader.exec_module(dev)

old = literal_assign(head, "ACCESSOR_TYPE_GENERATED")
new = dev.ACCESSOR_TYPE_GENERATED
print(f"ACCESSOR_TYPE_GENERATED: HEAD {len(old)} entries, now {len(new)} entries")
assert set(old) == set(new), (sorted(set(old) ^ set(new)))
changed = {key for key in old if old[key] != new[key]}
print(f"keys added=0  keys removed=0  spellings changed={len(changed)}  preserved verbatim={len(old) - len(changed)}")

before = json.loads((ROOT / "logs/qoder-parity/p5332-coverage-before.json").read_text())
after = json.loads((ROOT / "logs/qoder-parity/p5332-coverage-after.json").read_text())


def members(report):
    return {(c["name"], m["kind"], m["name"]): m for c in report["classes"] for m in c["members"]}


was, now = members(before), members(after)
named = set(dev.TYPED_ARRAY_MEMBER_SPELLINGS)
for key in sorted(changed):
    cls, prop = key
    member = now[(cls, "property", prop)]
    emitted = (dev.GENERATED_API / f"engine-{cls.lower()}.kt").read_text().splitlines()
    start = dev._typed_array_declaration(emitted, "property", member["kotlin"])
    assert start is not None, f"{cls}.{prop}: the emitted file does not declare {member['kotlin']!r}"
    print(f"  {cls}.{prop}")
    print(f"    HEAD pin : {old[key]}")
    print(f"    new pin  : {new[key]}")
    print(f"    report   : {member['kotlin']}")
    print(f"    emitted  : engine-{cls.lower()}.kt:{start + 1} {emitted[start].strip()}")
    assert new[key] == member["kotlin"], (key, new[key], member["kotlin"])
    assert was[(cls, "property", prop)]["kotlin"] == old[key], (key, old[key], was[(cls, "property", prop)]["kotlin"])
    assert (cls, "property", prop) in named, f"{cls}.{prop} moved but the gate does not name it"

# Every changed pin must be one of the 31 named properties, and every named property must be pinned or already
# typed before this batch — no property may move without either a pin advance or a pre-existing typed spelling.
moved_properties = {key for key in was.keys() & now.keys()
                    if key[1] == "property" and was[key]["kotlin"] != now[key]["kotlin"]}
named_properties = {key for key in named if key[1] == "property"}
named_methods = {key for key in named if key[1] == "method"}
advanced = {(cls, "property", prop) for cls, prop in changed}
old_pinned = {(cls, "property", prop) for cls, prop in old}
print(f"properties whose declaration moved={len(moved_properties)}  pins advanced={len(advanced)}  "
      f"named properties={len(named_properties)}  named methods={len(named_methods)}")
# Only the properties HEAD already pinned advance a pin; the others were never in that table and are covered by
# the new named-member table instead. Both routes together must account for every moved property, none left over.
assert advanced == old_pinned & moved_properties, sorted(advanced ^ (old_pinned & moved_properties))
assert moved_properties == named_properties, sorted(moved_properties ^ named_properties)
unpinned = moved_properties - advanced
assert unpinned == named_properties - old_pinned, sorted(unpinned ^ (named_properties - old_pinned))
assert len(advanced) == 12 and len(unpinned) == 19, (len(advanced), len(unpinned))
print(f"moved properties already pinned at HEAD={len(advanced)} — each advanced verbatim above")
print(f"moved properties never pinned at HEAD={len(unpinned)} — covered by TYPED_ARRAY_MEMBER_SPELLINGS:")
for cls, _kind, prop in sorted(unpinned):
    print(f"  {cls}.{prop}")

# The refused table and the accessor-method baseline must not move: this batch unlocks declarations, not ownership.
old_refused = literal_assign(head, "ACCESSOR_TYPE_REFUSED")
assert dev.ACCESSOR_TYPE_REFUSED == old_refused, (old_refused, dev.ACCESSOR_TYPE_REFUSED)
print(f"ACCESSOR_TYPE_REFUSED unchanged: {dev.ACCESSOR_TYPE_REFUSED}")
for name in ("CALLABLE_OBJECT_PROPERTY_TOTAL", "CALLABLE_OBJECT_PROPERTY_READS", "EXPECTED_GLOBAL_CLASSES"):
    head_value = literal_assign(head, name)
    assert getattr(dev, name) == head_value, (name, head_value, getattr(dev, name))
    print(f"{name} unchanged: {head_value}")
for name in ("ACCESSOR_METHOD_BASELINE", "CALLABLE_OBJECT_BASELINE"):
    head_value = path_assign(head, name)
    assert getattr(dev, name) == head_value, (name, head_value, getattr(dev, name))
    print(f"{name} unchanged: {head_value.relative_to(ROOT)}")

# The new typed-array table is a NEW assertion, and its exemption must not swallow the pre-existing freeze.
print(f"TYPED_ARRAY_MEMBER_TOTAL={dev.TYPED_ARRAY_MEMBER_TOTAL} "
      f"TYPED_ARRAY_PROPERTY_TOTAL={dev.TYPED_ARRAY_PROPERTY_TOTAL} reads={dev.TYPED_ARRAY_READS}")
assert len(dev.TYPED_ARRAY_MEMBER_SPELLINGS) == dev.TYPED_ARRAY_MEMBER_TOTAL
assert dev.typed_array_member_problems(after) == [], dev.typed_array_member_problems(after)
print("typed_array_member_problems(after-report) = [] — the new gate is green on the archived after-report")