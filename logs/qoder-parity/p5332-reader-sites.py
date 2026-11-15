"""P5-332 — reconcile the emitted typed-array reader call sites against the 166 named members.

Two different denominators are easy to confuse, so this counts both and explains the gap:

  * the gate's `TYPED_ARRAY_READS` (typedArray 149 / typedArrayRows 14 / typedArrayAnyRows 3 = 166) is a
    PER-NAMED-MEMBER tally: one reader per member the batch moved, found at that member's own declaration;
  * the raw emitted bytes carry 171 call sites, because a property's engine read is emitted twice — once as the
    property getter and once as the accessor method P5-300 emits beside it — and five row properties were already
    typed by P5-299, so their getters are extra sites the batch did not move.

Run: PYTHONDONTWRITEBYTECODE=1 python3 logs/qoder-parity/p5332-reader-sites.py
Inputs are absolute: the locked dump, the archived affected-member list, and the generated sources Gradle wrote.
"""
import collections
import json
import pathlib
import re

ROOT = pathlib.Path("/Users/brian/projects/MMORPG/godot-kotlin")
DUMP = ROOT / "godot-api/4.8-beta2/extension_api.json"
GENERATED = ROOT / "binding/build/generated/godotApi"
AFFECTED = ROOT / "logs/qoder-parity/p5332-affected-members.json"
BEFORE = ROOT / "logs/qoder-parity/p5332-coverage-before.json"

dump = json.loads(DUMP.read_text())
classes = {entry["name"]: entry for entry in dump["classes"]}
affected = json.loads(AFFECTED.read_text())
before = json.loads(BEFORE.read_text())

# A property's element type is its GETTER's return type (the P5-299 rule), so the getter names the engine read.
getter = {}
for name, entry in classes.items():
    for prop in entry.get("properties", []):
        getter[(name, prop["name"])] = prop["getter"]

sites = []
for path in sorted(GENERATED.glob("*.kt")):
    if path.name == "engine-api-stats.kt":
        continue
    lines = path.read_text().splitlines()
    for index, line in enumerate(lines):
        reader = re.search(r"EngineCall\.(typedArrayRows|typedArrayAnyRows|typedArray)\b", line)
        if not reader:
            continue
        # A static read passes 0L where an instance read passes instanceId.
        target = re.search(r'\((?:instanceId|0L), "([A-Za-z0-9_]+)", "([a-z0-9_]+)"', line)
        assert target, f"{path.name}:{index + 1} does not name its engine read: {line}"
        kind = None
        for back in range(index, max(-1, index - 9), -1):
            text = lines[back].strip()
            if text.startswith("get() ="):
                kind = "property-getter"
                break
            if text.startswith("fun "):
                kind = "method"
                break
        assert kind, f"{path.name}:{index + 1} has no declaration above it"
        sites.append({"cls": target.group(1), "reader": reader.group(1), "engine": target.group(2),
                      "kind": kind, "site": f"{path.name}:{index + 1}"})

print(f"raw emitted call sites={len(sites)}  by reader={dict(collections.Counter(s['reader'] for s in sites))}")
print(f"raw sites by declaration kind={dict(collections.Counter(s['kind'] for s in sites))}")
print("raw sites by reader and kind:")
for key, count in sorted(collections.Counter((s["reader"], s["kind"]) for s in sites).items()):
    print(f"  {key}: {count}")

# Each named member owns exactly one site: a method owns the `fun` site, a property owns the `get() =` site.
tally = collections.Counter()
owned = set()
for entry in affected:
    engine = entry["eng"] if entry["kind"] == "method" else getter[(entry["cls"], entry["eng"])]
    want = "method" if entry["kind"] == "method" else "property-getter"
    hits = [s for s in sites if (s["cls"], s["engine"], s["kind"]) == (entry["cls"], engine, want)]
    assert len(hits) == 1, f"{entry['cls']}.{entry['eng']} ({entry['kind']}) owns {len(hits)} sites, expected 1"
    tally[hits[0]["reader"]] += 1
    owned.add((hits[0]["cls"], hits[0]["engine"], hits[0]["kind"], hits[0]["site"]))
print(f"named members={len(affected)}  per-member reader tally={dict(tally)}  sum={sum(tally.values())}")
assert sum(tally.values()) == len(affected) == 166
assert dict(tally) == {"typedArray": 149, "typedArrayRows": 14, "typedArrayAnyRows": 3}, dict(tally)

extra = [s for s in sites if (s["cls"], s["engine"], s["kind"], s["site"]) not in owned]
print(f"sites the batch did not move={len(extra)}  (raw {len(sites)} - named {len(affected)} = {len(sites) - len(affected)})")
assert len(extra) == len(sites) - len(affected)
listed_before = {(c["name"], m["kind"], m["name"]): m for c in before["classes"] for m in c["members"]}
for s in sorted(extra, key=lambda s: s["site"]):
    prop = next((p for p in classes[s["cls"]].get("properties", []) if p["getter"] == s["engine"]), None)
    assert prop is not None and s["kind"] == "property-getter", s
    member = listed_before[(s["cls"], "property", prop["name"])]
    # The erasure is the WHOLE declared type `List<Any?>`; a row property declares `List<List<Any?>>`, which
    # contains that substring but is not erased, so compare the type after the last ": " instead.
    declared = member["kotlin"].rsplit(": ", 1)[-1]
    assert member["status"] == "generated" and declared != "List<Any?>", member
    print(f"  {s['cls']}.{prop['name']} already typed before this batch: {member['kotlin']}  [{s['site']}]")

# The five extras are exactly the P5-299 row properties whose getter twin is not a named member.
assert {(s["cls"], s["engine"]) for s in extra} == {
    ("GLTFState", "get_buffers"),
    ("GLTFObjectModelProperty", "get_json_pointers"),
    ("NavigationMeshSourceGeometryData2D", "get_obstruction_outlines"),
    ("NavigationMeshSourceGeometryData2D", "get_traversable_outlines"),
    ("OggPacketSequence", "get_packet_data"),
}, sorted({(s["cls"], s["engine"]) for s in extra})
print(f"reconciliation: {len(sites)} raw sites = {len(affected)} named members + {len(extra)} already-typed "
      "P5-299 property getters — exact")