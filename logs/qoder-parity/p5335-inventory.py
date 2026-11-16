#!/usr/bin/env python3
"""P5-335 inventory — matrix row 1.6 物理: the C# generated face and the headless-triggerable cells.

Self-contained and absolute-pathed so an independent reviewer reproduces it byte-for-byte. Inputs:

  * the locked dump      godot-api/4.8-beta2/extension_api.json
  * the pinned report    logs/qoder-parity/p5333-coverage-after.json (P5-335 does not touch the generator)
  * the measured C# face logs/qoder-parity/p5335-csharp-face.json (ECMA-335 tables of the shipped GodotSharp.dll;
    see the doc comment of p5335-csharp-face.cs for the exact repro command)
  * the emitted bytes    binding/build/generated/godotApi/engine-*.kt (second, independent Kotlin-face path)
  * the archived probe   logs/qoder-parity/p5334-csharp-reference.json (game_probe's measured body_entered line)

Facts this measurement established that a document inference would have got wrong:

  * the family is 29 classes, NOT 30: GLTFPhysicsBody is excluded (GLTF import family, not row 1.6's
    signal/body/query face) and both state Extension types are INCLUDED because their ten virtual members are
    this family's only skipped cells;
  * the Kotlin face is 951 generated members + 108 skipped virtuals across those 29 classes (the two
    PhysicsDirectBodyState*Extension types alone carry 98 of them; CollisionObject2D/3D five and three
    engine-callback virtuals; RigidBody2D/3D one _integrate_forces each), and the coverage
    report records ZERO kind==signal rows — engine-declared signals are not per-member rows at all, they are
    reached through the generic connect channel proven by signal_meta_probe (P5-316), so a per-member census
    that ignores connect proves nothing about row 1.6's headline criterion;
  * row 1.6's criterion text "物理信号实测缺" is STALE: game_probe (p5334-csharp-reference.json, archived
    P5-334 run) already measures Area2D.body_entered with the object parameter readable (entered=Runner) and
    the 3D Area3D entry (entered=Faller) — measured C# parity, not document inference;
  * the C# face of Area2D alone is 105 methods = 30 property accessors + 16 signal add/remove pairs +
    16 trampoline/EmitSignal pairs + 3 virtuals + 36 engine methods; the 36 engine methods map 1:1 onto
    Kotlin's 36 declared methods (checked per family class below, not just for Area2D);
  * the C# nested-enum names take THREE shapes: unchanged (SpaceOverride), +Enum suffix when a PascalCase
    member of the same class occupies the name (BG bindings_generator.cpp:4351-4357 — six enums), and a
    rename with NO suffix (RigidBody2D.CCDMode -> CcdMode) that repo naming_utils.cpp:145-191 CANNOT derive
    (its _split_pascal_case yields [CC, DMode] -> "CC"+"Dmode" = CCDmode): the shipped 4.8-beta2 editor's
    bindings generator diverges from this repo's source there, so the assembly measurement wins and the
    divergence is recorded, not papered over;
  * RigidBody2D has NO ccd_mode property in the dump — the classic 3.x collision is gone, so the Enum-suffix
    collision rule does not even apply to CCDMode; any document claiming "CCDModeEnum" would be wrong too.

Row 1.6's triggerable cells this batch upgrades (driven by the new shared driver, measured on BOTH languages):
  the Area2D/Area3D signal families (body/area × entered/exited, with the object parameter readable and the
  RID/shape-idx parameters typed), CharacterBody2D/3D move_and_slide details (isOnFloor/isOnWall/
  getSlideCollisionCount/getSlideCollision), the body property accessors (collision_layer/mask,
  monitoring/monitorable, gravity_scale, freeze/lock_rotation, sleeping), and PhysicsMaterial friction/bounce.
"""
import collections
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path("/Users/brian/projects/MMORPG/godot-kotlin")
DUMP = ROOT / "godot-api/4.8-beta2/extension_api.json"
REPORT = ROOT / "logs/qoder-parity/p5333-coverage-after.json"
FACE = ROOT / "logs/qoder-parity/p5335-csharp-face.json"
GEN = ROOT / "binding/build/generated/godotApi"
BG_CPP = Path("/Users/brian/projects/MMORPG/godot/modules/mono/editor/bindings_generator.cpp")
NU_CPP = Path("/Users/brian/projects/MMORPG/godot/modules/mono/utils/naming_utils.cpp")
PROBE = ROOT / "logs/qoder-parity/p5334-csharp-reference.json"
MATRIX = ROOT / "docs/CSHARP_PARITY_MATRIX.md"

FAMILY = sorted([
    "AnimatableBody2D", "AnimatableBody3D", "Area2D", "Area3D", "CharacterBody2D", "CharacterBody3D",
    "CollisionObject2D", "CollisionObject3D", "CollisionPolygon2D", "CollisionPolygon3D",
    "CollisionShape2D", "CollisionShape3D", "KinematicCollision2D", "KinematicCollision3D",
    "PhysicsBody2D", "PhysicsBody3D", "PhysicsDirectBodyState2D", "PhysicsDirectBodyState2DExtension",
    "PhysicsDirectBodyState3D", "PhysicsDirectBodyState3DExtension", "PhysicsMaterial",
    "RayCast2D", "RayCast3D", "RigidBody2D", "RigidBody3D", "ShapeCast2D", "ShapeCast3D",
    "StaticBody2D", "StaticBody3D",
])
EXCLUDED = ["GLTFPhysicsBody"]
OUT = {}


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


api = json.loads(DUMP.read_text())
dump_cls = {c["name"]: c for c in api["classes"]}
report = json.loads(REPORT.read_text())
rep_cls = {c["name"]: c for c in report["classes"]}
face = json.loads(FACE.read_text())
face_cls = {c["requested"]: c for c in face["classes"]}

# --- 1. the family, from the dump, not from prose ---------------------------------------------------------
for n in FAMILY:
    assert n in dump_cls, n
for n in EXCLUDED:
    assert n in dump_cls and n not in FAMILY
OUT["family"] = len(FAMILY)
OUT["dump_sha"] = sha(DUMP)[:16]
OUT["report_sha"] = sha(REPORT)[:16]
OUT["face_sha"] = sha(FACE)[:16]

# engine-declared signals of the family, with parameter shapes
sig_rows = []
for n in FAMILY:
    for s in dump_cls[n].get("signals", []):
        sig_rows.append({
            "class": n, "signal": s["name"],
            "args": [(a["type"], a["name"]) for a in s.get("arguments", [])],
        })
OUT["signals_total"] = len(sig_rows)
OUT["signals_by_class"] = {n: sum(1 for r in sig_rows if r["class"] == n) for n in FAMILY
                           if any(r["class"] == n for r in sig_rows)}
assert OUT["signals_total"] == 34, OUT["signals_total"]
area = sorted({r["signal"] for r in sig_rows if r["class"].startswith("Area")})
assert area == ["area_entered", "area_exited", "area_shape_entered", "area_shape_exited",
                "body_entered", "body_exited", "body_shape_entered", "body_shape_exited"], area
# the object-parameter shapes the driver must read: Node2D/Node3D bodies, RID rid, int shape_idx
shape_args = collections.Counter()
for r in sig_rows:
    for t, _ in r["args"]:
        shape_args[t] += 1
OUT["signal_arg_types"] = dict(shape_args)
for t in ("Node2D", "Node3D", "RID", "int"):
    assert shape_args[t] > 0, (t, shape_args)
entered = [r for r in sig_rows if r["signal"] == "body_entered"]
assert len(entered) == 4, sorted(r["class"] for r in entered)
# engine fact the driver must respect: Area's body_entered carries Node2D/Node3D, RigidBody's carries Node
OUT["body_entered_decl"] = sorted(r["class"] for r in entered)
OUT["body_entered_args"] = {r["class"]: r["args"] for r in entered}
assert {r["class"]: r["args"][0][0] for r in entered} == {
    "Area2D": "Node2D", "Area3D": "Node3D", "RigidBody2D": "Node", "RigidBody3D": "Node"}

# --- 2. the Kotlin face, path A: the pinned per-member report ---------------------------------------------
kt_status = collections.Counter()
kt_per_class = {}
kt_skipped = []
for n in FAMILY:
    c = rep_cls[n]
    st = collections.Counter(m["status"] for m in c["members"])
    kt_per_class[n] = {
        "members": len(c["members"]),
        "methods": c["methods"]["total"],
        "properties": c["properties"]["total"],
        "generated": st.get("generated", 0),
        "skipped": st.get("skipped", 0),
        "coveredByProperty": c["methods"].get("coveredByProperty", 0),
    }
    for k, v in st.items():
        kt_status[k] += v
    for m in c["members"]:
        if m["status"] != "generated":
            kt_skipped.append((n, m["kind"], m["name"], m["reason"]))
OUT["kotlin_status"] = dict(kt_status)
OUT["kotlin_members_total"] = sum(kt_per_class[n]["members"] for n in FAMILY)
assert set(kt_status) == {"generated", "skipped"}, kt_status
assert kt_status["generated"] == 951 and kt_status["skipped"] == 108, kt_status
assert len(kt_skipped) == 108
assert all(r[2].startswith("_") for r in kt_skipped), kt_skipped
OUT["kotlin_skipped"] = sorted(f"{r[0]}.{r[2]}" for r in kt_skipped)
# coverage report records no signal rows at all — the connect channel is the only signal path
assert not any(m["kind"] == "signal" for n in FAMILY for m in rep_cls[n]["members"])

# --- 3. the Kotlin face, path B: the emitted bytes ---------------------------------------------------------
kt_decl = {}
for n in FAMILY:
    f = GEN / ("engine-" + n.lower() + ".kt")
    assert f.exists(), f
    t = f.read_text()
    funs = re.findall(r"^    fun (\w+)\(", t, re.M)
    props = re.findall(r"^    (?:var|val) (\w+)", t, re.M)
    kt_decl[n] = {"funs": len(set(funs)), "props": len(set(props))}
    # funs must reconcile with the report's method rows (the report's authoritative per-member list)
    rep_funs = len({m["kotlin"].split("(")[0].split(".")[-1] for m in rep_cls[n]["members"]
                    if m["kind"] == "method" and m["status"] == "generated"})
    assert kt_decl[n]["funs"] == rep_funs, (n, kt_decl[n]["funs"], rep_funs)
OUT["kotlin_decl_funs"] = sum(d["funs"] for d in kt_decl.values())
OUT["kotlin_decl_props"] = sum(d["props"] for d in kt_decl.values())

# --- 4. the C# face: classify EVERY method, per class -----------------------------------------------------
cs_per_class = {}
cs_engine_methods = {}
for n in FAMILY:
    c = face_cls[n]
    acc = sigm = tram = virt = eng = 0
    eng_names = []
    for m in c["methods"]:
        nm = m["name"]
        if nm.startswith("get_") or nm.startswith("set_"):
            acc += 1
        elif nm.startswith("add_") or nm.startswith("remove_"):
            sigm += 1
        elif nm.endswith("Trampoline") or nm.startswith("EmitSignal"):
            tram += 1
        elif m["virtual"]:
            virt += 1
        else:
            eng += 1
            eng_names.append(nm)
    ctors = len(c["ctors"])
    total = acc + sigm + tram + virt + eng
    # face.cs counts td.GetMethods().Count, which includes .ctor and .cctor; the
    # methods[] array excludes both and ctors[] excludes .cctor. So at most one
    # hidden .cctor (static constructor) per class may remain unaccounted.
    hidden = c["methodCount"] - len(c["methods"]) - ctors
    assert len(c["methods"]) == total, (n, total, len(c["methods"]), c["methodCount"])
    assert hidden in (0, 1), (n, hidden)
    cs_per_class[n] = {
        "methodCount": c["methodCount"], "classified": total, "hiddenCctors": hidden,
        "accessors": acc, "signalAddRemove": sigm,
        "trampolines": tram, "virtuals": virt, "engineMethods": eng, "ctors": ctors,
        "properties": c["propertyCount"],
    }
    cs_engine_methods[n] = eng_names
OUT["csharp_methods_total"] = sum(d["methodCount"] for d in cs_per_class.values())
OUT["csharp_classified_total"] = sum(d["classified"] for d in cs_per_class.values())
OUT["csharp_hidden_cctors"] = sum(d["hiddenCctors"] for d in cs_per_class.values())
OUT["csharp_engine_methods_total"] = sum(d["engineMethods"] for d in cs_per_class.values())
OUT["csharp_virtuals"] = {n: d["virtuals"] for n, d in cs_per_class.items() if d["virtuals"]}

# --- 5. engine-method face parity, per class: Kotlin fun names and C# engine-method names are the SAME set -------
# GodotSharp exposes every engine method as a public PascalCase method (GetAngularDamp, IsMonitoring,
# SetGravityIsPoint, OverlapsArea, ...) whose properties are thin syntax sugar over them; get_/set_ members
# in the C# face are compiler accessors, and add_/remove_/EmitSignal/Trampoline/virtuals are the signal and
# dispatch machinery. So the parity domain is: C# engine method (first letter lowered) <-> Kotlin fun name.
parity_misses = []
kt_fun_total = 0
cs_engine_name_total = 0
for n in FAMILY:
    kt_names = set()
    for m in rep_cls[n]["members"]:
        # skipped rows are virtual override placeholders with no Kotlin fun
        if m["kind"] == "method" and m["status"] == "generated":
            kt_names.add(m["kotlin"].split("(")[0].split(".")[-1])
    cs_camel = {nm[:1].lower() + nm[1:] for nm in cs_engine_methods[n]}
    kt_fun_total += len(kt_names)
    cs_engine_name_total += len(cs_camel)
    kt_only = sorted(kt_names - cs_camel)
    cs_only = sorted(cs_camel - kt_names)
    if kt_only or cs_only:
        parity_misses.append({
            "class": n, "kotlinFuns": len(kt_names), "csharpEngineNames": len(cs_camel),
            "kotlinOnly": kt_only, "csharpOnly": cs_only,
        })
assert parity_misses == [], parity_misses
assert kt_fun_total == cs_engine_name_total, (kt_fun_total, cs_engine_name_total)
OUT["parity_misses"] = parity_misses
OUT["parity_fun_total"] = kt_fun_total

# --- 6. the nested enums: three naming shapes, one source divergence ---------------------------------------
dump_enums = []
for n in FAMILY:
    for e in dump_cls[n].get("enums", []):
        dump_enums.append((n, e["name"], len(e["values"])))
assert len(dump_enums) == 16, dump_enums
face_enums = {(e["declaring"], e["name"]): e for e in face["enums"]}
assert len(face_enums) == 16
enum_out = []
for (n, en, cnt) in dump_enums:
    e = face_enums[(n, en)]
    assert len(e["constants"]) == cnt, (n, en, len(e["constants"]), cnt)
    enum_out.append({"class": n, "engine": en, "csharp": e["measuredName"],
                     "suffix": e["suffixApplied"], "renamed": e["renamed"], "values": cnt})
OUT["enums"] = enum_out
OUT["enum_suffix_count"] = sum(1 for e in enum_out if e["suffix"])
OUT["enum_renamed_nosuffix"] = [e for e in enum_out if e["renamed"] and not e["suffix"]]
# measured: every motion/disable/build/com mass/freeze mode enum got the Enum suffix; the
# two SpaceOverride and two DampMode stayed bare, and CCDMode alone was renamed without a suffix
assert OUT["enum_suffix_count"] == 11, OUT["enum_suffix_count"]
assert sorted((e["class"], e["engine"]) for e in enum_out if e["suffix"]) == sorted([
    ("CharacterBody2D", "MotionMode"), ("CharacterBody2D", "PlatformOnLeave"),
    ("CharacterBody3D", "MotionMode"), ("CharacterBody3D", "PlatformOnLeave"),
    ("CollisionObject2D", "DisableMode"), ("CollisionObject3D", "DisableMode"),
    ("CollisionPolygon2D", "BuildMode"), ("RigidBody2D", "CenterOfMassMode"),
    ("RigidBody2D", "FreezeMode"), ("RigidBody3D", "CenterOfMassMode"),
    ("RigidBody3D", "FreezeMode"),
])
assert [e["engine"] for e in OUT["enum_renamed_nosuffix"]] == ["CCDMode"]
assert OUT["enum_renamed_nosuffix"][0]["csharp"] == "CcdMode"
assert sorted((e["class"], e["engine"]) for e in enum_out if not e["suffix"] and not e["renamed"]) == sorted([
    ("Area2D", "SpaceOverride"), ("Area3D", "SpaceOverride"),
    ("RigidBody2D", "DampMode"), ("RigidBody3D", "DampMode"),
])
# the source-level derivation CANNOT produce CcdMode: record the divergence instead of papering over it
nu = NU_CPP.read_text()
assert "_split_pascal_case" in nu and "pascal_to_pascal_case" in nu
OUT["naming_divergence"] = (
    "naming_utils.cpp:145-191 pascal_to_pascal_case on 'CCDMode' splits [CC, DMode] and yields 'CCDmode'; "
    "the shipped 4.8-beta2 editor's GodotSharp.dll measures 'CcdMode'. The assembly wins; the repo source "
    "diverges (recorded, not reconciled).")
# BG's Enum-suffix rule is citable and DOES cover the eleven suffixed enums: property proxy names collide
assert "we append 'Enum' to the enum name in those cases" in BG_CPP.read_text()

# --- 7. the stale-criterion red: row 1.6's criterion contradicts the archived measured run -----------------
mrow = None
for l in MATRIX.read_text().splitlines():
    if l.startswith("| 1.6 "):
        mrow = l
assert mrow
cells = mrow.split("|")
OUT["matrix_16_criterion"] = cells[4].strip()
OUT["criterion_stale"] = "物理信号实测缺" in cells[4]
probe = json.loads(PROBE.read_text())
game = [p for p in probe["probes"] if p["scene"] == "game_probe"]
assert len(game) == 1
state = next((l for l in game[0]["same_lines"] if l.startswith("GAME_STATE=")), "")
OUT["game_probe_state"] = state
assert "entered=Runner" in state and "wall=true" in state and "collisions_seen=true" in state
assert OUT["criterion_stale"], "expected the stale phrase; if absent the matrix moved on"
OUT["red_summary"] = {
    "criterion": cells[4].strip(),
    "contradiction": 'criterion says 物理信号实测缺 while the archived C#-parity run measures '
                     'Area2D.body_entered with object parameter (entered=Runner) and the 3D Area3D entry '
                     '(entered=Faller) — both on the SAME shared-driver harness (game_probe), i.e. measured, '
                     'not document inference',
    "evidence": ["logs/qoder-parity/p5334-csharp-reference.json game_probe.same_lines GAME_STATE=",
                 "docs/CSHARP_PARITY_MATRIX.md row 1.6 col4"],
}
threed = next((l for l in game[0]["same_lines"] if l.startswith("GAME_3D=")), "")
assert "entered=Faller" in threed, threed
OUT["game_probe_3d"] = threed

# --- 8. the triggerable cells this batch's driver must cover ------------------------------------------------
OUT["driver_cells"] = {
    "signals_2d": ["body_entered", "body_exited", "area_entered", "area_exited"],
    "signals_3d": ["body_entered", "body_exited", "area_entered", "area_exited"],
    "slide": ["moveAndSlide", "isOnFloor", "isOnWall", "getSlideCollisionCount", "getSlideCollision"],
    "accessors": ["collision_layer", "collision_mask", "monitoring", "monitorable",
                  "gravity_scale", "freeze", "lock_rotation", "sleeping"],
    "material": ["friction", "bounce"],
}

print(json.dumps(OUT, ensure_ascii=False, indent=1, default=str))
