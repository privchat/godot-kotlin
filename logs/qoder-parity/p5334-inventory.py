#!/usr/bin/env python3
"""P5-334 inventory — matrix row 1.5 动画: the C# generated face and the headless-triggerable cells.

Self-contained and absolute-pathed so an independent reviewer reproduces it byte-for-byte. Two steps:

  1. measure the C# face from the shipped assembly (offline, no engine, no NuGet, no project build):
     cd /tmp && /usr/local/share/dotnet/dotnet run /Users/brian/projects/MMORPG/godot-kotlin/logs/qoder-parity/p5334-csharp-face.cs -- \
       /Users/brian/projects/MMORPG/godot-kotlin-csharp-work/editor/Godot_mono.app/Contents/Resources/GodotSharp/Api/Release/GodotSharp.dll \
       /Users/brian/projects/MMORPG/godot-kotlin/logs/qoder-parity/p5334-csharp-face.json
  2. PYTHONDONTWRITEBYTECODE=1 python3 /Users/brian/projects/MMORPG/godot-kotlin/logs/qoder-parity/p5334-inventory.py

Every denominator is recomputed here from the locked dump; nothing is inherited from a previous batch's prose.
Two independent paths are cross-checked for the Kotlin face: the coverage report's per-member status list and the
emitted bytes' own declarations. The C# face is MEASURED from GodotSharp.dll's ECMA-335 tables (step 1) and the
generator source is cited only to explain each measured shape.

Facts this measurement established that a document inference would have got wrong:
  * the row's enum denominator is 27 TYPES, not the 24 the family declares — Error (global) and Tween.EaseType /
    Tween.TransitionType are reached from AnimationLibrary.add_animation and AnimationMixer.capture, so excluding
    the Tween family's MEMBERS does not exclude its enum TYPES;
  * ten nested enums take the C# `Enum` suffix because a PascalCase property already occupies the name;
  * Kotlin renames the global Error enum to GodotError, and C# strips its ERR_ prefix by a HARDCODED rule
    (bindings_generator.cpp:5115-5122) that the generic prefix port does not predict;
  * all ten animation-node authoring virtuals are `public virtual` in C# and are emitted NOWHERE in Kotlin;
  * AnimationNodeExtension's two STATIC methods sit in Kotlin's companion object at 8 spaces, not among the
    instance members at 4 — a 4-space-only declaration scan reports them as missing;
  * C# declares a SECOND ReadOnlySpan<float> overload for each of those two statics (BG:2393-2405), so the C# face
    has 4 declarations where Kotlin has 2. The family's only other packed-array argument belongs to a virtual,
    which BG:2851-2853 refuses a span overload;
  * 5 of the 325 width-metadata slots belong to the refused virtuals: C# declares them, Kotlin has nothing to
    compare, so the two-language width census runs over 320 slots and the 5 are enumerated separately.

Three naming traps the archived reds (p5334-inventory-red1..7.log) exposed, now fixed and asserted here:
  * snake_to_pascal_case's override lookup UPPERCASES the part when p_input_is_upper is false (the method call
    site), so set_fadein_time is SetFadeInTime, not SetFadeinTime; constants pass true and are lowercased;
  * Kotlin's camelCase (godot-api.gradle.kts:872-876) FILTERS empty parts, so a leading underscore disappears
    (_post_process_key_value -> postProcessKeyValue) while C# keeps it (_PostProcessKeyValue);
  * a virtual's absence must be proved by reconciling EVERY declaration in the file against the report, not by
    searching for one spelling that was never going to be there.
"""
import hashlib
import json
import re
from pathlib import Path

ROOT = Path("/Users/brian/projects/MMORPG/godot-kotlin")
PEER = Path("/Users/brian/projects/MMORPG/godot")
DUMP = ROOT / "godot-api/4.8-beta2/extension_api.json"
GEN = ROOT / "binding/build/generated/godotApi"
# logs/development/api-coverage.json is restored from git before every commit and is permanently stale there.
# The authoritative post-P5-333 report is the archived one; P5-334 does not touch the generator, so it is reused.
REPORT = ROOT / "logs/qoder-parity/p5333-coverage-after.json"
STALE = ROOT / "logs/development/api-coverage.json"
BG = "modules/mono/editor/bindings_generator.cpp"
FACE = ROOT / "logs/qoder-parity/p5334-csharp-face.json"


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def camel(snake):
    """Port of binding/godot-api.gradle.kts:872-876 camelCase.

    Empty parts are FILTERED OUT, so a leading underscore DISAPPEARS: _post_process_key_value -> postProcessKeyValue.
    C# keeps it (_PostProcessKeyValue, naming_utils.cpp:225-227). A naive head+rest join that keeps the empty head
    produces 'PostProcessKeyValue' — capital P — which is neither language's spelling and silently looks up nothing.
    """
    parts = [p for p in snake.split("_") if p]
    if not parts:
        return snake
    return parts[0].lower() + "".join(p[:1].upper() + p[1:] for p in parts[1:])


# Ported from modules/mono/utils/naming_utils.cpp so the C# member/parameter NAMES are derived from the cited rule
# rather than guessed: methods are snake_to_pascal_case (:196-240), parameters snake_to_camel_case (:242-280)
# applied at bindings_generator.cpp:4142, with the same part-override table (:59-86).
PART_OVERRIDES = {"AA": "AA", "AO": "AO", "FILENAME": "FileName", "FADEIN": "FadeIn", "FADEOUT": "FadeOut",
                  "FX": "FX", "GI": "GI", "GZIP": "GZip", "HBOX": "HBox", "ID": "Id", "IO": "IO", "IP": "IP",
                  "IV": "IV", "MACOS": "MacOS", "NODEPATH": "NodePath", "SPIRV": "SpirV", "STDIN": "StdIn",
                  "STDOUT": "StdOut", "USERNAME": "UserName", "UV": "UV", "UV2": "UV2", "VBOX": "VBox",
                  "WHITESPACE": "WhiteSpace", "WM": "WM", "XR": "XR", "XRAPI": "XRApi"}


def snake_to_pascal(identifier, input_is_upper=False):
    """Port of modules/mono/utils/naming_utils.cpp:196-240.

    p_input_is_upper defaults to FALSE (naming_utils.h:37) and that flag does TWO things, both of which matter:
      * _get_pascal_case_part_override (:88-99) UPPERCASES the part before the override lookup when the flag is
        false. Method names arrive lower-snake, so 'fadein' -> 'FADEIN' -> 'FadeIn' and set_fadein_time becomes
        SetFadeInTime. Looking the raw lowercase part up in the table misses every override (the first run of this
        script predicted SetFadeinTime and found 0 hits in the measured face; archived p5334-inventory-red5.log).
      * the remaining characters are lowercased ONLY when the flag is true, which is the constant-name call site
        (:1522, :4363, :4408, :5087 pass true; :4160 methods / :3969 properties / :4298 signals use the default).
    The empty-part branch preserves a leading underscore (_process -> _Process); a naive capitalize-join drops it.
    """
    ret = ""
    parts = identifier.split("_")
    for i, part in enumerate(parts):
        key = part if input_is_upper else part.upper()
        if key in PART_OVERRIDES:
            ret += PART_OVERRIDES[key]
            continue
        if part:
            chars = list(part)
            chars[0] = chars[0].upper()
            for j in range(1, len(chars)):
                if chars[j - 1].isdigit():
                    chars[j] = chars[j].upper()
                elif input_is_upper:
                    chars[j] = chars[j].lower()
            ret += "".join(chars)
        else:
            ret += "_" if (i == 0 or i == len(parts) - 1) else ("__" if parts[i - 1] else "_")
    return ret


def snake_to_camel(identifier, input_is_upper=False):
    """Port of naming_utils.cpp:242-285, the argument-name call site (BG:4142, :4293; default flag false)."""
    ret = ""
    parts = identifier.split("_")
    for i, part in enumerate(parts):
        key = part if input_is_upper else part.upper()
        if key in PART_OVERRIDES:
            override = PART_OVERRIDES[key]
            ret += (override[0].lower() + override[1:]) if i == 0 else override
            continue
        if part:
            chars = list(part)
            chars[0] = chars[0].lower() if i == 0 else chars[0].upper()
            for j in range(1, len(chars)):
                if chars[j - 1].isdigit():
                    chars[j] = chars[j].upper()
                elif input_is_upper:
                    chars[j] = chars[j].lower()
            ret += "".join(chars)
        else:
            ret += "_" if (i == 0 or i == len(parts) - 1) else ("__" if parts[i - 1] else "_")
    return ret


dump_bytes = DUMP.read_bytes()
dump = json.loads(dump_bytes)
classes = {c["name"]: c for c in dump["classes"]}
globals_ = {e["name"]: e for e in dump["global_enums"]}
report = json.loads(REPORT.read_bytes())
rc = {c["name"]: c for c in report["classes"]}
face = json.loads(FACE.read_bytes())
fc = {c["requested"]: c for c in face["classes"]}
# Four enum names repeat across classes (LoopMode, BlendMode, SyncMode, AnimationProcessCallback), so the face is
# keyed by (declaring class, engine name); "" means a global enum. A bare-name key would be ambiguous.
fe = {(e["declaring"], e["name"]): e for e in face["enums"]}


def face_method(cls, name, arity=None):
    hits = [m for m in fc[cls]["methods"] if m["name"] == name]
    # C# emits a second ReadOnlySpan<T> overload beside the array one for every non-internal non-virtual method with
    # a span-compatible argument (BG:2393-2405, :3024-3026). It is the SAME dump method, so it is not a candidate.
    hits = [m for m in hits if not any("ReadOnlySpan" in p["type"] for p in m["parameters"])]
    if arity is not None:
        # C# can carry a hidden compat overload beside the current one (BG:4203-4218, :4236-4242); select by the
        # dump's own argument count so the comparison is against the CURRENT signature, not the compat one.
        hits = [m for m in hits if len(m["parameters"]) == arity]
    if len(hits) > 1:
        # Arity alone is not enough: four animation compat overloads share the current arity and differ only in a
        # parameter TYPE (StringName vs string, AnimationRootNode vs AnimationNode), and AnimationMixer's
        # _post_process_key_value has a virtual ulong-objectId form beside a non-virtual GodotObject form.
        assert arity is not None, (cls, name, "ambiguous without an arity")
        dms = [m for m in classes[cls].get("methods", [])
               if snake_to_pascal(m["name"]) == name and len(m.get("arguments", [])) == arity]
        assert len(dms) == 1, (cls, name, arity, len(dms))
        dm = dms[0]
        # A virtual is emitted `public virtual` (BG:3082-3091) and a compat overload never is, so the dump's own
        # is_virtual flag separates the two forms before any type comparison is needed.
        hits = [m for m in hits if m["virtual"] == bool(dm.get("is_virtual"))]
    if len(hits) > 1:
        # Still ambiguous: discriminate on the object-typed positions, whose C# spelling is Godot.<dump type> and
        # carries no width metadata to confuse the comparison.
        obj_pos = [(i, a["type"]) for i, a in enumerate(dm.get("arguments", []))
                   if a["type"] in classes or a["type"] in {"StringName", "NodePath", "Callable", "Signal", "Rid"}]
        assert obj_pos, (cls, name, "no object-typed position to discriminate on")
        scored = [m for m in hits if all(m["parameters"][i]["type"] == "Godot." + t for i, t in obj_pos)]
        assert len(scored) == 1, (cls, name, arity, [face_sig(m) for m in hits], obj_pos)
        hits = scored
    assert len(hits) == 1, (cls, name, arity, len(hits))
    return hits[0]


def face_overloads(cls, name):
    return [m for m in fc[cls]["methods"] if m["name"] == name]


def face_sig(m):
    ps = ", ".join("%s %s%s" % (p["type"], p["name"], " = …" if p["hasDefault"] else "") for p in m["parameters"])
    return "%s%s %s(%s)" % ("static " if m["static"] else "", m["returnType"], m["name"], ps)


def face_prop(cls, name):
    hits = [p for p in fc[cls]["properties"] if p["name"] == name]
    assert len(hits) == 1, (cls, name, len(hits))
    return hits[0]


def kt_text(cls):
    return (GEN / ("engine-%s.kt" % cls.lower())).read_text(encoding="utf-8")


print("P5334_DUMP path=%s bytes=%d sha256=%s" % (DUMP, len(dump_bytes), sha(DUMP)))
print("P5334_REPORT path=%s bytes=%d sha256=%s" % (REPORT, REPORT.stat().st_size, sha(REPORT)))
stale_bytes = STALE.read_bytes()
print("P5334_REPORT_WORKTREE %s bytes=%d sha256=%s same_as_archived=%s" % (STALE, len(stale_bytes), sha(STALE), sha(STALE) == sha(REPORT)))
print("P5334_DUMP classes=%d builtin=%d global_enums=%d" % (len(dump["classes"]), len(dump["builtin_classes"]), len(dump["global_enums"])))
print("P5334_FACE path=%s bytes=%d sha256=%s" % (FACE, FACE.stat().st_size, sha(FACE)))
print("P5334_FACE assembly=%s version=%s bytes=%d sha256=%s mvid=%s typedefs=%d" % (
    face["assembly"]["name"], face["assembly"]["version"], face["assembly"]["bytes"],
    face["assembly"]["sha256"], face["assembly"]["mvid"], face["assembly"]["typeDefinitions"]))
print("P5334_FACE source=%s (the locked 4.8-beta2 mono editor's own GodotSharp/Api/Release assembly; read offline with System.Reflection.Metadata — no engine run, no NuGet, no project build)" % face["assembly"]["path"])

# --- 1. the animation family, recomputed -----------------------------------------------------------------------
# The row is 动画: every Animation* class plus the two AnimatedSprite nodes and their SpriteFrames resource.
# Derived from the dump's own names, not hand-listed, so a new class in a future dump cannot silently escape.
animation_star = sorted(n for n in classes if n.startswith("Animation"))
FAMILY = sorted(set(animation_star) | {"AnimatedSprite2D", "AnimatedSprite3D", "SpriteFrames"})
assert len(animation_star) == 30, len(animation_star)
assert len(FAMILY) == 33, len(FAMILY)
assert set(FAMILY) == set(fc), (sorted(set(FAMILY) - set(fc)), sorted(set(fc) - set(FAMILY)))
print("P5334_FAMILY classes=%d (%d Animation* + AnimatedSprite2D + AnimatedSprite3D + SpriteFrames)" % (len(FAMILY), len(animation_star)))


def descendants(base):
    """Transitive closure of `inherits` from the dump, so an exclusion is enumerated rather than asserted."""
    out = {base}
    changed = True
    while changed:
        changed = False
        for n, c in classes.items():
            if c.get("inherits", "") in out and n not in out:
                out.add(n)
                changed = True
    return sorted(out)


# The Tween family is a DIFFERENT matrix row's subject (tweening is not keyframe animation). It is excluded from
# this row's MEMBER denominator, and the exclusion is enumerated with its own measured denominator so the boundary
# is auditable. Its enum TYPES are still reachable from AnimationMixer.capture and are measured in §4.
TWEEN = sorted(set(descendants("Tween")) | set(descendants("Tweener")))
assert not (set(TWEEN) & set(FAMILY)), sorted(set(TWEEN) & set(FAMILY))


def denom(names):
    t = {"methods": 0, "properties": 0, "enums": 0, "generated": 0, "coveredByProperty": 0, "skipped": 0}
    for name in names:
        c, r = classes[name], rc[name]
        nm, np, ne = len(c.get("methods", [])), len(c.get("properties", [])), len(c.get("enums", []))
        assert r["methods"]["total"] == nm and r["properties"]["total"] == np, (name, r["methods"], nm)
        statuses = {}
        for m in r["members"]:
            statuses[m["status"]] = statuses.get(m["status"], 0) + 1
        gen = statuses.get("generated", 0)
        cov = statuses.get("coveredByProperty", 0)
        skip = sum(v for k, v in statuses.items() if k not in ("generated", "coveredByProperty"))
        assert gen + cov + skip == nm + np, (name, statuses, nm, np)
        assert r["methods"]["generated"] + r["properties"]["generated"] == gen, (name, r["methods"], r["properties"], gen)
        t["methods"] += nm
        t["properties"] += np
        t["enums"] += ne
        t["generated"] += gen
        t["coveredByProperty"] += cov
        t["skipped"] += skip
    return t


def prop_type(cls, prop):
    """P5-299 rule: a property's type is its GETTER's return_value.type, not properties[].type."""
    getter = prop.get("getter", "")
    for m in cls.get("methods", []):
        if m["name"] == getter:
            return m.get("return_value", {}).get("type", "<no return_value>")
    return "<getter %s not in methods>" % getter


totals = denom(FAMILY)
print("P5334_DENOM class inherits methods properties enums | report generated coveredByProperty skipped")
for name in FAMILY:
    c, r = classes[name], rc[name]
    nm, np, ne = len(c.get("methods", [])), len(c.get("properties", [])), len(c.get("enums", []))
    statuses = {}
    for m in r["members"]:
        statuses[m["status"]] = statuses.get(m["status"], 0) + 1
    gen = statuses.get("generated", 0)
    cov = statuses.get("coveredByProperty", 0)
    skip = sum(v for k, v in statuses.items() if k not in ("generated", "coveredByProperty"))
    print("P5334_DENOM %s %s %d %d %d | %d %d %d" % (name, c.get("inherits", ""), nm, np, ne, gen, cov, skip))
print("P5334_TOTALS %s" % json.dumps(totals, sort_keys=True))
assert totals == {"methods": 476, "properties": 104, "enums": 24, "generated": 570, "coveredByProperty": 0, "skipped": 10}, totals
tw_totals = denom(TWEEN)
print("P5334_TWEEN_EXCLUDED classes=%d %s" % (len(TWEEN), ", ".join(TWEEN)))
print("P5334_TWEEN_EXCLUDED_TOTALS %s" % json.dumps(tw_totals, sort_keys=True))
print("P5334_TWEEN_EXCLUDED_NOTE the Tween family's %d members (%d methods, all generated, 0 skipped) are NOT in this row's denominator; tweening is a separate capability. Its four nested enums are still measured in §4 because AnimationMixer.capture's arguments reach Tween.TransitionType / Tween.EaseType — excluding members does not exclude types. All %d Tween-family classes ARE present in the coverage report, so the exclusion is a scoping decision, not a coverage hole." % (
    tw_totals["methods"] + tw_totals["properties"], tw_totals["methods"], len(TWEEN)))

skipped_members = [(name, m) for name in FAMILY for m in rc[name]["members"] if m["status"] not in ("generated", "coveredByProperty")]
assert len(skipped_members) == totals["skipped"]
print("P5334_SKIPPED %d of %d members across the %d animation classes:" % (totals["skipped"], totals["methods"] + totals["properties"], len(FAMILY)))
for name, m in skipped_members:
    print("P5334_SKIPPED %s.%s (%s) status=%s reason=%s" % (name, m["name"], m["kind"], m["status"], m["reason"]))
    print("P5334_SKIPPED   signature=%s kotlin=%s" % (m["signature"], m["kotlin"]))
assert all(m["reason"] == "virtual (an override, not a call)" for _, m in skipped_members), [(n, m["reason"]) for n, m in skipped_members]
assert all(m["kind"] == "method" for _, m in skipped_members)
print("P5334_SKIPPED_KIND all %d are methods refused as virtuals; 0 properties are skipped and 0 accessors are folded into a property in this family (coveredByProperty=%d), unlike the input family" % (len(skipped_members), totals["coveredByProperty"]))

# --- 2. two-path cross-check of the emitted Kotlin face ---------------------------------------------------------
# Path A: the coverage report's receiver-qualified `kotlin` spelling. Path B: the emitted file's own declaration.
# A dump method with is_static is emitted INSIDE the companion object at 8 spaces, not as an instance member at 4.
# The first run of this script matched only 4 spaces and reported AnimationNodeExtension's two statics as missing
# (archived as p5334-inventory-red1.log). Both indents are matched here; `wrap` is the generator's own companion
# helper and is NOT a dump member, so it is subtracted explicitly rather than silently ignored.
DECL_FUN = re.compile(r"^(?:    |        )fun ([A-Za-z0-9_]+)\(", re.M)
DECL_PROP = re.compile(r"^(?:    |        )(?:var|val) ([A-Za-z0-9_]+):", re.M)
WRAP_FUN = re.compile(r"^        fun wrap\(id: Long\): ", re.M)
mismatch = []
emitted_counts = {}
static_members = {}
for name in FAMILY:
    text = kt_text(name)
    all_funs = DECL_FUN.findall(text)
    funs = set(all_funs)
    props = set(DECL_PROP.findall(text))
    assert len(WRAP_FUN.findall(text)) == 1, (name, "wrap is no longer the single 8-space companion helper")
    assert "wrap" in funs and "wrap" not in props, (name, "wrap moved out of the companion object")
    funs.discard("wrap")
    statics = sorted({m["name"] for m in classes[name].get("methods", []) if m.get("is_static")})
    static_members[name] = statics
    emitted_counts[name] = (len(funs), len(props), len(text.splitlines()))
    head = re.search(r"^(object|open class|class) %s\b.*$" % name, text, re.M)
    assert head, name
    for m in rc[name]["members"]:
        if m["status"] != "generated":
            continue
        kotlin = m["kotlin"]
        member = kotlin.split("(", 1)[0].rsplit(".", 1)[-1] if m["kind"] == "method" else kotlin.split(":", 1)[0].rsplit(".", 1)[-1].strip()
        pool = funs if m["kind"] == "method" else props
        if member not in pool:
            mismatch.append((name, m["kind"], m["name"], kotlin, member))
    print("P5334_EMIT %s %s funs=%d props=%d lines=%d statics=%s" % (name, head.group(0), len(funs), len(props), len(text.splitlines()), ",".join(statics) or "-"))
assert not mismatch, mismatch[:10]
print("P5334_CROSSCHECK every 'generated' member of all %d classes is declared in its emitted file (report spelling and member spelling both tried); mismatches=0" % len(FAMILY))
print("P5334_EMIT_TOTALS funs=%d props=%d (report generated=%d)" % (sum(v[0] for v in emitted_counts.values()), sum(v[1] for v in emitted_counts.values()), totals["generated"]))
assert sum(v[0] for v in emitted_counts.values()) + sum(v[1] for v in emitted_counts.values()) == totals["generated"]
folded = [(name, m["name"]) for name in FAMILY for m in rc[name]["members"] if m["status"] == "coveredByProperty"]
assert folded == [], folded
# Twelve Animation* classes declare no members of their own; they exist for the base chain and the downcast surface.
empty = [n for n in FAMILY if not classes[n].get("methods") and not classes[n].get("properties")]
print("P5334_EMPTY_CLASSES %d of the %d classes declare 0 methods and 0 properties of their own (they inherit everything): %s" % (len(empty), len(FAMILY), ", ".join(empty)))
assert len(empty) == 12, len(empty)


def declaration(name, member):
    text = kt_text(name)
    m = re.search(r"^(?:    |        )(?:fun %s\([^\n]*|(?:var|val) %s:[^\n]*)$" % (member, member), text, re.M)
    assert m, (name, member)
    return m.group(0).strip()


# --- 2b. statics and the C# span overloads: a difference the document baseline never named -----------------------
# The dump's is_static flag decides where Kotlin puts the declaration (companion object) and C# puts `static`.
fam_statics = sorted((n, m) for n, ms in static_members.items() for m in ms)
dump_statics = sum(1 for c in dump["classes"] for m in c.get("methods", []) if m.get("is_static"))
print("P5334_STATICS family=%d of the dump's %d static methods: %s" % (len(fam_statics), dump_statics, "; ".join("%s.%s" % x for x in fam_statics)))
assert fam_statics == [("AnimationNodeExtension", "get_remaining_time"), ("AnimationNodeExtension", "is_looping")], fam_statics
for cls, engine in fam_statics:
    dm = next(m for m in classes[cls]["methods"] if m["name"] == engine)
    # The array and the span overload have the SAME arity, so arity cannot select between them; the span one is
    # identified by its parameter type instead.
    plain = [o for o in face_overloads(cls, snake_to_pascal(engine))
             if not any("ReadOnlySpan" in p["type"] for p in o["parameters"])]
    assert len(plain) == 1, (cls, engine, [face_sig(o) for o in face_overloads(cls, snake_to_pascal(engine))])
    cs = plain[0]
    assert len(cs["parameters"]) == len(dm.get("arguments", [])), (cls, engine, cs)
    assert cs["static"] is True and cs["virtual"] is False, (cls, engine, cs)
    kt = declaration(cls, camel(engine))
    assert re.search(r"^        fun %s\(" % camel(engine), kt_text(cls), re.M), (cls, engine, "not in the companion object")
    print("P5334_STATIC %s.%s C#=%s Kotlin=%s" % (cls, engine, face_sig(cs), kt))

# C# emits a SECOND overload taking ReadOnlySpan<T> for every non-internal, non-virtual method that has a
# span-compatible argument (BG:2393-2405 second _generate_cs_method call; BG:2851-2853 virtuals refused;
# BG:2855-2877 has_span_argument + shared method bind; BG:3024-3026 no span argument => no overload;
# BG:4959-4975 INSERT_ARRAY_FULL sets c_type_in=ReadOnlySpan<T> and is_span_compatible for all ten packed arrays).
# Kotlin has no span concept: the same argument is a List<T> and there is exactly one declaration.
PACKED_TYPES = {"PackedByteArray", "PackedInt32Array", "PackedInt64Array", "PackedFloat32Array", "PackedFloat64Array",
                "PackedStringArray", "PackedColorArray", "PackedVector2Array", "PackedVector3Array", "PackedVector4Array"}
packed_args = [(n, m["name"], a["name"], a["type"], bool(m.get("is_virtual")), bool(m.get("is_static")))
               for n in FAMILY for m in classes[n].get("methods", []) for a in m.get("arguments", []) if a["type"] in PACKED_TYPES]
print("P5334_PACKED_ARGS %d packed-array arguments in the family (the other packed usage is all RETURNS, which get no span overload):" % len(packed_args))
for row in packed_args:
    print("P5334_PACKED_ARG %s.%s %s:%s virtual=%s static=%s" % row)
assert len(packed_args) == 3, packed_args
span_expected = sorted({(n, m) for n, m, _, _, virtual, _ in packed_args if not virtual})
span_measured = sorted({(c["requested"], m["name"]) for c in face["classes"] for m in c["methods"]
                        if any("ReadOnlySpan" in p["type"] for p in m["parameters"])})
assert span_measured == [(n, snake_to_pascal(m)) for n, m in span_expected], (span_measured, span_expected)
print("P5334_SPAN_OVERLOADS C#=%d %s; the virtual _process_animation_node is refused a span overload by BG:2851-2853 and is also the one Kotlin skips" % (
    len(span_measured), "; ".join("%s.%s" % x for x in span_measured)))
for cls, engine in span_expected:
    over = face_overloads(cls, snake_to_pascal(engine))
    assert len(over) == 2, (cls, engine, len(over))
    arr = [o for o in over if any(p["type"].endswith("[]") for p in o["parameters"])]
    spn = [o for o in over if any("ReadOnlySpan" in p["type"] for p in o["parameters"])]
    assert len(arr) == 1 and len(spn) == 1, (cls, engine, [face_sig(o) for o in over])
    kt_decls = re.findall(r"^(?:    |        )fun %s\([^\n]*$" % camel(engine), kt_text(cls), re.M)
    assert len(kt_decls) == 1, (cls, engine, kt_decls)
    print("P5334_SPAN %s.%s C# array=%s | C# span=%s | Kotlin single=%s" % (cls, engine, face_sig(arr[0]), face_sig(spn[0]), kt_decls[0].strip()))
print("P5334_SPAN_NOTE this is a marshalling convenience, not a missing capability: Kotlin's List<Double> reaches the same method bind. It is recorded because the C# face has %d declarations where Kotlin has %d for these two methods." % (2 * len(span_expected), len(span_expected)))


# --- 3. the typed-array answers: six StringName elements, all still erased --------------------------------------
ARRAYS = []
for cls in FAMILY:
    for m in classes[cls].get("methods", []):
        rv = m.get("return_value", {})
        if rv.get("type", "").startswith("typedarray::"):
            ARRAYS.append((cls, m["name"], camel(m["name"]), rv["type"]))
print("P5334_TYPED_ARRAYS %d typed-array answers in the animation family:" % len(ARRAYS))
assert len(ARRAYS) == 6, len(ARRAYS)
assert all(t == "typedarray::StringName" for _, _, _, t in ARRAYS), ARRAYS
for cls, engine, member, dtype in ARRAYS:
    measured = face_method(cls, snake_to_pascal(engine), len(next(m for m in classes[cls]["methods"] if m["name"] == engine).get("arguments", [])))
    assert measured["returnType"] == "Godot.Collections.Array<Godot.StringName>", (cls, engine, measured["returnType"])
    decl = declaration(cls, member)
    assert decl.endswith("List<Any?> ="), (cls, member, decl)
    print("P5334_TYPED_ARRAY %s.%s dump=%s" % (cls, engine, dtype))
    print("P5334_TYPED_ARRAY   kotlin: %s" % decl)
    print("P5334_TYPED_ARRAY   csharp[measured]: public %s  [the element is TypeReference(hint_string), the PLAIN builtin, so it never passes through _get_type_name_from_meta: %s:4095-4097 vs :4110; StringName cs_type at :4856-4859]" % (face_sig(measured), BG))
print("P5334_TYPED_ARRAY_GAP all %d answers are StringName-element arrays: C# declares Array<StringName> and Kotlin still erases to List<Any?>. This is exactly the P5-332 part (b) gap that the input row witnessed once (InputMap.getActions); the animation row witnesses it SIX times, in six different classes. The cell reads the elements through the erased list and compares their STRING spelling, so the shared criterion holds while the declaration difference is recorded as a named gap, not claimed as parity." % len(ARRAYS))

# A packed array is a DIFFERENT mechanism: C# emits a managed T[], Kotlin a List<T>.
PACKED = []
for cls in FAMILY:
    for m in classes[cls].get("methods", []):
        rv = m.get("return_value", {})
        if rv.get("type", "").startswith("Packed"):
            PACKED.append((cls, m["name"], camel(m["name"]), rv["type"], m["name"] in {x[1]["name"] for x in skipped_members if x[0] == cls}))
print("P5334_PACKED %d packed-array answers in the animation family:" % len(PACKED))
packed_cs = {"PackedStringArray": "string[]", "PackedFloat32Array": "float[]", "PackedFloat64Array": "double[]"}
packed_kt = {"PackedStringArray": "List<String>", "PackedFloat32Array": "List<Double>", "PackedFloat64Array": "List<Double>"}
for cls, engine, member, dtype, is_skipped in PACKED:
    measured = face_method(cls, snake_to_pascal(engine), len(next(m for m in classes[cls]["methods"] if m["name"] == engine).get("arguments", [])))
    assert measured["returnType"] == packed_cs[dtype], (cls, engine, measured["returnType"], packed_cs[dtype])
    if is_skipped:
        print("P5334_PACKED %s.%s dump=%s -> csharp[measured] %s; NOT emitted in Kotlin (the virtual is refused, §5)" % (cls, engine, dtype, measured["returnType"]))
        continue
    decl = declaration(cls, member)
    assert packed_kt[dtype] in decl, (cls, member, decl)
    print("P5334_PACKED %s.%s dump=%s" % (cls, engine, dtype))
    print("P5334_PACKED   kotlin: %s" % decl)
    print("P5334_PACKED   csharp[measured]: public %s  [INSERT_ARRAY at %s:4979 ff.]" % (face_sig(measured), BG))
print("P5334_PACKED_DIFFERENCE a packed answer is a managed array in C# (string[]) and a List<String> in Kotlin: the container kind differs, the element type does not. The float-packed pair belongs to the refused AnimationNodeExtension virtual, where C# answers float[] from a double[] argument and Kotlin emits nothing at all.")

# --- 3b. scalar widths: the dump's `meta` field is what C# honours and Kotlin ignores -----------------------------
META_CS = {"int8": "sbyte", "int16": "short", "int32": "int", "int64": "long",
           "uint8": "byte", "uint16": "ushort", "uint32": "uint", "uint64": "ulong",
           "char16": "char", "char32": "long", "float": "float", "double": "double"}
META_KOTLIN = {"int": "Long", "float": "Double"}
meta_rows = []
required_rows = []
required_ret_rows = []
for cls in FAMILY:
    for m in classes[cls].get("methods", []):
        rv = m.get("return_value", {})
        if rv.get("meta") == "required":
            required_ret_rows.append((cls, m["name"], rv["type"], camel(m["name"]), snake_to_pascal(m["name"])))
        elif rv.get("meta"):
            meta_rows.append((cls, m["name"], "return", rv["type"], rv["meta"], camel(m["name"]), snake_to_pascal(m["name"]), None))
        for a in m.get("arguments", []):
            if a.get("meta") == "required":
                required_rows.append((cls, m["name"], a["name"], a["type"], camel(m["name"]), snake_to_pascal(m["name"])))
            elif a.get("meta"):
                meta_rows.append((cls, m["name"], "arg:" + a["name"], a["type"], a["meta"], camel(m["name"]), snake_to_pascal(m["name"]), a["name"]))
print("P5334_META %d animation-family scalar slots carry a width `meta` (of %d methods across %d classes); %d object argument slots and %d object return slots carry meta=required:" % (
    len(meta_rows), sum(len(classes[c].get("methods", [])) for c in FAMILY), len(FAMILY), len(required_rows), len(required_ret_rows)))
assert len(meta_rows) == 325, len(meta_rows)
assert required_rows == [] and required_ret_rows == [], (required_rows, required_ret_rows)
print("P5334_META_REQUIRED_NONE 0 of the %d methods carries meta=required (METADATA_OBJECT_IS_REQUIRED, core/variant/type_info.h:54), so the input row's xformed_by nullability difference has NO counterpart here. Denominator: every argument and every return of all %d methods was scanned." % (sum(len(classes[c].get("methods", [])) for c in FAMILY), sum(len(classes[c].get("methods", [])) for c in FAMILY)))
meta_kinds = {}
width_diff_slots = 0
width_same_slots = 0
ARITY = {(cls, m["name"]): len(m.get("arguments", [])) for cls in FAMILY for m in classes[cls].get("methods", [])}
WIDTH = {"sbyte": "int8", "byte": "uint8", "short": "int16", "ushort": "uint16", "int": "int32", "uint": "uint32",
         "long": "int64", "ulong": "uint64", "char": "char16", "float": "real32", "double": "real64",
         "Long": "int64", "Int": "int32", "Double": "real64", "Float": "real32"}
SKIPPED = {(n, m["name"]) for n, m in skipped_members}
virtual_meta_slots = []
for cls, engine, slot, dtype, meta, member, cs_method, argname in meta_rows:
    want = META_CS[meta]
    measured = face_method(cls, cs_method, ARITY[(cls, engine)])
    if argname is None:
        got = measured["returnType"]
    else:
        want_name = snake_to_camel(argname)
        hits = [p for p in measured["parameters"] if p["name"] == want_name]
        assert len(hits) == 1, (cls, engine, argname, [p["name"] for p in measured["parameters"]])
        got = hits[0]["type"]
    assert got == want, (cls, engine, slot, meta, got, want)
    if (cls, engine) in SKIPPED:
        # The ten refused virtuals still carry width metadata, and C# still declares them. Kotlin has no declaration
        # to compare, so the slot is measured on the C# side only and counted separately rather than silently dropped.
        assert not re.search(r"^(?:    |        )(?:open )?fun %s\(" % member, kt_text(cls), re.M), (cls, member)
        virtual_meta_slots.append((cls, engine, slot, dtype, meta, got))
        continue
    kt = declaration(cls, member)
    assert META_KOTLIN[dtype] in kt, (cls, member, dtype, kt)
    key = (dtype, meta, want, META_KOTLIN[dtype])
    meta_kinds[key] = meta_kinds.get(key, 0) + 1
print("P5334_META_VIRTUAL_SLOTS %d of the %d width slots belong to the %d refused virtuals: C# declares them with the engine's width, Kotlin declares nothing. They are excluded from the two-language width census below and enumerated here instead." % (
    len(virtual_meta_slots), len(meta_rows), len(SKIPPED)))
for row in virtual_meta_slots:
    print("P5334_META_VIRTUAL_SLOT %s.%s %s dump=%s meta=%s -> csharp[measured]=%s kotlin=ABSENT" % row)
assert len(virtual_meta_slots) + sum(meta_kinds.values()) == len(meta_rows), (len(virtual_meta_slots), sum(meta_kinds.values()), len(meta_rows))
for (dtype, meta, cs, kt), n in sorted(meta_kinds.items()):
    differs = WIDTH[cs] != WIDTH[kt]
    print("P5334_META_KIND dump=%s meta=%s -> csharp[measured]=%s (%s) kotlin=%s (%s) slots=%d%s" % (
        dtype, meta, cs, WIDTH[cs], kt, WIDTH[kt], n, "  <-- WIDTH DIFFERENCE" if differs else "  (same width, different spelling)"))
    if differs:
        width_diff_slots += n
    else:
        width_same_slots += n
print("P5334_META_WIDTH_TOTAL %d of the %d TWO-LANGUAGE scalar slots differ in width between the two languages; %d carry the same width under a different spelling. (The other %d slots belong to the refused virtuals and have no Kotlin side; see P5334_META_VIRTUAL_SLOTS.) The differing slots are enumerated by kind above, not just counted." % (
    width_diff_slots, sum(meta_kinds.values()), width_same_slots, len(virtual_meta_slots)))
print("P5334_META_DIFFERENCE C# honours the engine's per-slot width metadata (int32 -> int, float -> float, uint64 -> ulong, %s:3697-3757 applied at :4110/:4139/:4290); Kotlin widens every int to Long and every float to Double (godot-api.gradle.kts:260-266). Which slots actually narrow is decided by the dump's `meta` slot, NOT by the declared `float` type: get_length and track_get_key_time carry meta=double and C# declares them `double`, the same width as Kotlin. The ANIM_WIDTH cell's own eight slots are enumerated and asserted in P5334_WIDTH_SLOT below; it uses values exactly representable in float32 so the cell holds in both languages and the width difference is carried by the declarations measured here." % BG)
# The property side: a property's C# type comes from its getter, which carries the same metadata.
for cls, prop, kt_prop in (("Animation", "Length", "length"), ("AnimationPlayer", "SpeedScale", "speedScale"),
                           ("AnimationMixer", "AudioMaxPolyphony", "audioMaxPolyphony")):
    measured = face_prop(cls, prop)
    print("P5334_META_PROPERTY %s.%s csharp[measured]=%s %s { get=%s set=%s } kotlin=%s" % (
        cls, prop, measured["type"], prop, measured["getter"], measured["setter"], declaration(cls, kt_prop)))

# --- 3d. the ANIM_WIDTH cell's own slots, measured rather than assumed -----------------------------------------
# The first draft of this inventory claimed in prose that "Animation.length, every key time and every interpolate
# answer is a 32-bit float in C#". The dump falsifies it: get_length and track_get_key_time carry meta=double, so C#
# declares them `double` — the SAME width as Kotlin's Double. Only the meta=float slots narrow. The cell's slots are
# enumerated and asserted here so the claim is a measurement, and the archived before-state is
# p5334-inventory-widthprose-before.{py,log}.
WIDTH_SLOTS = [
    ("Animation", "get_length", "length", "prop"),
    ("Animation", "get_step", "step", "prop"),
    ("Animation", "track_get_key_time", "trackGetKeyTime", "method"),
    ("Animation", "track_get_key_transition", "trackGetKeyTransition", "method"),
    ("AnimationPlayer", "get_speed_scale", "speedScale", "prop"),
    ("AnimationPlayer", "get_playing_speed", "getPlayingSpeed", "method"),
    ("AnimationPlayer", "get_current_animation_position", "currentAnimationPosition", "prop"),
    ("SpriteFrames", "get_animation_speed", "getAnimationSpeed", "method"),
]
width_cell = []
for cls, engine, member, kind in WIDTH_SLOTS:
    dm = [m for m in classes[cls].get("methods", []) if m["name"] == engine]
    assert len(dm) == 1, (cls, engine, len(dm))
    rv = dm[0]["return_value"]
    assert rv["type"] == "float", (cls, engine, rv)
    meta = rv["meta"]
    want = META_CS[meta]
    kt = declaration(cls, member)
    assert "Double" in kt, (cls, member, kt)
    if kind == "prop":
        props = [p for p in classes[cls].get("properties", []) if p["getter"] == engine]
        assert len(props) == 1, (cls, engine, len(props))
        got = face_prop(cls, snake_to_pascal(props[0]["name"]))["type"]
    else:
        got = face_method(cls, snake_to_pascal(engine), len(dm[0].get("arguments", [])))["returnType"]
    assert got == want, (cls, engine, meta, got, want)
    differs = WIDTH[got] != WIDTH["Double"]
    width_cell.append((cls, engine, member, meta, got, differs))
    print("P5334_WIDTH_SLOT %s.%s -> %s dump=float meta=%s csharp[measured]=%s (%s) kotlin=Double (%s)%s" % (
        cls, engine, member, meta, got, WIDTH[got], WIDTH["Double"],
        "  <-- WIDTH DIFFERENCE" if differs else "  (same width, different spelling)"))
width_cell_diff = sum(1 for r in width_cell if r[-1])
assert len(width_cell) == 8 and width_cell_diff == 4, (len(width_cell), width_cell_diff)
print("P5334_WIDTH_CELL %d slots, %d narrow in C# (meta=float) and %d keep Kotlin's width (meta=double). The driver hands every value in from GDScript at a float32-exact magnitude, so the cell holds in both languages; the width difference is carried by the declarations measured here, not by a runtime divergence." % (
    len(width_cell), width_cell_diff, len(width_cell) - width_cell_diff))

# --- 3c. compatibility overloads -------------------------------------------------------------------------------
COMPAT = [(cls, m["name"], m["hash"], m["hash_compatibility"], camel(m["name"]), snake_to_pascal(m["name"]))
          for cls in FAMILY for m in classes[cls].get("methods", []) if m.get("hash_compatibility")]
print("P5334_COMPAT %d animation-family methods carry hash_compatibility in the dump:" % len(COMPAT))
assert len(COMPAT) == 41, len(COMPAT)
extra_overloads = []
same_arity = []
for cls, engine, h, compat_hashes, member, cs_method in COMPAT:
    overloads = face_overloads(cls, cs_method)
    kt_decls = re.findall(r"^    fun %s\([^\n]*$" % member, kt_text(cls), re.M)
    assert len(kt_decls) == 1, (cls, member, len(kt_decls))
    current = face_method(cls, cs_method, ARITY[(cls, engine)])
    others = [m for m in overloads if m is not current]
    for o in others:
        extra_overloads.append((cls, cs_method, o))
        assert not any(p["hasDefault"] for p in o["parameters"]), (cls, cs_method, o)
        if len(o["parameters"]) == len(current["parameters"]):
            same_arity.append((cls, engine, current, o))
    print("P5334_COMPAT %s.%s hash=%d compat=%s -> csharp[measured] overloads=%d kotlin declarations=%d" % (
        cls, engine, h, compat_hashes, len(overloads), len(kt_decls)))
    if others:
        print("P5334_COMPAT   current: public %s" % face_sig(current))
        for o in others:
            print("P5334_COMPAT   compat[measured]: public %s  (no default arguments, BG:2953; is_hidden, BG:4216)" % face_sig(o))
        print("P5334_COMPAT   kotlin: %s" % kt_decls[0].strip())
print("P5334_COMPAT_TOTAL %d of the %d compat-carrying methods produce an extra C# overload; the other %d produce none. ClassDB lists every compat bind and the only drop rules on that path are the blacklist (BG:5196-5200, Object.to_string/_to_string/_init only — none of these %d names) and the pointer filter (BG:4027-4031 — none takes a pointer), so the conflict rule at BG:5168-5193 is what fired: those compat signatures have the same arity AND the same per-position types as the current one. The compat MethodInfo itself was NOT read (that needs an engine run); the per-method cause is derived from the cited rule plus the measured absence, not measured directly." % (
    len(extra_overloads), len(COMPAT), len(COMPAT) - len(extra_overloads), len(COMPAT)))
assert len(extra_overloads) == 15, len(extra_overloads)
print("P5334_COMPAT_SAME_ARITY %d of the %d extra overloads have the SAME argument count as the current signature and differ only in a parameter TYPE — the conflict rule cannot drop them because the types differ:" % (len(same_arity), len(extra_overloads)))
for cls, engine, current, o in same_arity:
    diff = [(a["name"], a["type"], b["type"]) for a, b in zip(current["parameters"], o["parameters"]) if a["type"] != b["type"]]
    assert diff, (cls, engine)
    print("P5334_COMPAT_SAME_ARITY %s.%s current=%s compat=%s differing positions=%s" % (
        cls, engine, [(p["type"], p["name"]) for p in current["parameters"]], [(p["type"], p["name"]) for p in o["parameters"]], diff))
assert len(same_arity) == 4, len(same_arity)
print("P5334_COMPAT_DIFFERENCE C# exposes TWO overloads for 15 of these methods while Kotlin exposes ONE declaration with Kotlin defaults. Four of the fifteen are same-arity type pairs (StringName vs string for AnimationPlayer.setCurrentAnimation/setAssignedAnimation/setAutoplay, AnimationRootNode vs AnimationNode for AnimationTree.setTreeRoot), so a C# call site that passes a bare string literal or a base-typed node binds by overload resolution, not by the engine hash. WHICH overload binds was NOT measured (that needs a compile against the assembly); the driver therefore passes an explicitly typed StringName / AnimationRootNode on the C# side so both languages exercise the SAME current hash, and the ambiguity is recorded as a language difference rather than resolved by guesswork.")

# --- 3d. nullable value-type defaults --------------------------------------------------------------------------
nullable_rows = []
for cls in FAMILY:
    for m in classes[cls].get("methods", []):
        cs_method = snake_to_pascal(m["name"])
        for measured in face_overloads(cls, cs_method):
            if len(measured["parameters"]) != len(m.get("arguments", [])):
                continue
            for p in measured["parameters"]:
                if p["type"].startswith("System.Nullable<"):
                    nullable_rows.append((cls, m["name"], camel(m["name"]), p))
print("P5334_NULLABLE_DEFAULT %d animation-family parameters are rendered Nullable<T> in C#:" % len(nullable_rows))
assert len(nullable_rows) == 4, len(nullable_rows)
for cls, engine, member, p in nullable_rows:
    kt = declaration(cls, member)
    inner = p["type"][len("System.Nullable<"):-1]
    assert p["hasDefault"] and p["optional"], (cls, engine, p)
    assert ("%s: %s = " % (p["name"], inner.replace("Godot.", "godot.scripting."))) in kt, (cls, member, p["name"], inner, kt)
    print("P5334_NULLABLE_DEFAULT %s.%s arg %s csharp[measured]=%s %s = null kotlin=%s" % (cls, engine, p["name"], p["type"], p["name"], kt))
print("P5334_NULLABLE_DEFAULT_DIFFERENCE C# cannot put `new Vector2(0, 0)` in a default-argument position (it is not a compile-time constant), so a defaulted math-struct parameter becomes Nullable<T> = null and the icall substitutes the engine default; Kotlin emits the value itself (%s:4539-4572, :2935-2945). All four are Vector2: Animation.bezierTrackInsertKey's inHandle/outHandle and the blend-point position of AnimationNodeBlendTree.addNode / AnimationNodeStateMachine.addNode." % BG)

# --- 4. the enum / bitfield surface ----------------------------------------------------------------------------
RESERVED_KOTLIN = {"object", "class", "fun", "val", "var", "in", "is", "as", "if", "else", "when", "for", "while",
                   "return", "break", "continue", "true", "false", "null", "this", "super", "package", "import"}


def kotlin_constants(values):
    """Port of godot-api.gradle.kts:571-589 enumConstants."""
    names = [v["name"] for v in values]
    prefix = (names[0].split("_", 1)[0] + "_") if names else ""
    if not prefix or any(not n.startswith(prefix) for n in names):
        prefix = ""
    while prefix:
        longer = names[0][len(prefix):].split("_", 1)[0]
        candidate = prefix + longer + "_"
        if not longer or any(not n.startswith(candidate) for n in names):
            break
        prefix = candidate
    out = {}
    for v in values:
        constant = v["name"][len(prefix):] if v["name"].startswith(prefix) else v["name"]
        if not constant or not constant[0].isalpha() or constant in RESERVED_KOTLIN:
            constant = v["name"]
        out.setdefault(constant, v["value"])
    return out


def csharp_constants(values, force_prefix=None):
    """Port of bindings_generator.cpp:1457-1525 (_determine_enum_prefix + _apply_prefix_to_enum_constants).

    force_prefix reproduces the HARDCODED Error rule at :5115-5122: the generic prefix is computed first (and the
    source ERR_PRINTs if it is not empty), then overridden to 1 so ERR_ is stripped from everything except the
    one-word OK and FAILED, which _apply_prefix_to_enum_constants leaves alone (parts.size() <= prefix_length).
    """
    names = [v["name"] for v in values]
    front = names[0].split("_")
    candidate = len(front) - 1
    if candidate != 0:
        for n in names:
            parts = n.split("_")
            i = 0
            while i < candidate and i < len(parts):
                if front[i] != parts[i]:
                    # HARDCODED exception at :1474-1476 for FLAG_/FLAGS_ pairs.
                    hardcoded = (i == candidate - 1 and ((front[i] == "FLAGS" and parts[i] == "FLAG") or (front[i] == "FLAG" and parts[i] == "FLAGS")))
                    if not hardcoded:
                        break
                i += 1
            candidate = i
            if candidate == 0:
                break
    if force_prefix is not None:
        assert candidate == 0, ("the Error prefix is no longer empty — the hardcoded rule's guard would ERR_PRINT", candidate)
        candidate = force_prefix
    # Constant names are UPPER_SNAKE and the generator passes p_input_is_upper=true (:1522, :4363, :4408, :5087),
    # so the override table is looked up as-is and the remaining characters ARE lowercased.
    if candidate == 0:
        return {snake_to_pascal(v["name"], True): v["value"] for v in values}
    out = {}
    for v in values:
        parts = v["name"].split("_")
        length = candidate
        if len(parts) <= length:
            out.setdefault(snake_to_pascal(v["name"], True), v["value"])
            continue
        if parts[length][0].isdigit():
            length -= 1
            while length > 0 and parts[length][0].isdigit():
                length -= 1
        out.setdefault(snake_to_pascal("_".join(parts[length:]), True), v["value"])
    return out


# The denominator is DERIVED: every enum::/bitfield:: type reachable from the family's own method returns, method
# arguments and property getters, UNION every enum the family classes declare. Reachable types are keyed by
# (declaring class, name) because a signature spells a nested enum qualified (enum::Animation.LoopMode) while a
# declaration spells it bare; four names repeat across classes, so a bare-name key would merge distinct types.
reachable = {}


def note_enum(dtype, src):
    m = re.fullmatch(r"(?:enum|bitfield)::([A-Za-z0-9_.]+)", dtype or "")
    if not m:
        return
    q = m.group(1)
    owner, name = q.split(".", 1) if "." in q else ("", q)
    reachable.setdefault((owner, name), set()).add(src)


for cls in FAMILY:
    d = classes[cls]
    for m in d.get("methods", []):
        note_enum(m.get("return_value", {}).get("type"), "%s.%s ret" % (cls, m["name"]))
        for a in m.get("arguments", []):
            note_enum(a.get("type"), "%s.%s arg %s" % (cls, m["name"], a["name"]))
    for p in d.get("properties", []):
        getter = next((m for m in d.get("methods", []) if m["name"] == p.get("getter")), None)
        if getter:
            note_enum(getter.get("return_value", {}).get("type"), "%s.%s getter" % (cls, p["name"]))
    for e in d.get("enums", []):
        reachable.setdefault((cls, e["name"]), set()).add("%s nested enum" % cls)
assert set(reachable) == set(fe), (sorted(set(reachable) - set(fe)), sorted(set(fe) - set(reachable)))
declared = {(cls, e["name"]) for cls in FAMILY for e in classes[cls].get("enums", [])}
external = sorted(set(reachable) - declared)
assert len(declared) == 24 and len(reachable) == 27, (len(declared), len(reachable))
assert external == [("", "Error"), ("Tween", "EaseType"), ("Tween", "TransitionType")], external
print("P5334_ENUM_DENOMINATOR %d enum TYPES = %d declared by the family + %d reached from outside it; the census below covers exactly that set, each with its first witness:" % (len(reachable), len(declared), len(external)))
for key in sorted(reachable):
    print("P5334_ENUM_WITNESS %s.%s <- %s%s" % (key[0] or "<global>", key[1], sorted(reachable[key])[0], "  [EXTERNAL to the family]" if key in external else ""))
print("P5334_ENUM_EXTERNAL the three external types are reached by name: AnimationLibrary.add_animation answers enum::Error, and AnimationMixer.capture takes enum::Tween.TransitionType / enum::Tween.EaseType. Excluding the Tween family's MEMBERS (§1) therefore does not exclude its enum TYPES from this row's face.")

gen_enums = (GEN / "engine-global-enums.kt").read_text(encoding="utf-8")
# Kotlin renames the global Error enum because kotlin.Error already exists; the rule is a literal map in the
# generator, cited rather than guessed.
gen_text = (ROOT / "binding/godot-api.gradle.kts").read_text(encoding="utf-8")
assert gen_text.count('if (name == "Error") "GodotError" else name') == 1
assert gen_text.count('val renamed = mapOf("Error" to "GodotError")') == 1
KT_ENUM_RENAME = {("", "Error"): "GodotError"}
enum_diffs = {}
enum_suffixes = []
enum_constants_total = 0
for key in sorted(reachable):
    owner, name = key
    mf = fe[key]
    assert mf["underlying"] == "long", (key, mf["underlying"])
    if owner == "":
        e = globals_[name]
        bitfield = bool(e.get("is_bitfield"))
        body, indent = gen_enums, ""
        kt_name = KT_ENUM_RENAME.get(key, name)
        cite = "%s:1653/:1717-1719 (top-level in namespace Godot), members at :1737-1741" % BG
        if name == "Error":
            cite += "; the ERR_ prefix is HARDCODED at :5115-5122 (prefix_length = 1, OK/FAILED untouched)"
    else:
        e = next(x for x in classes[owner]["enums"] if x["name"] == name)
        bitfield = bool(e.get("is_bitfield"))
        body, indent = kt_text(owner), "    "
        kt_name = name
        cite = "%s:2250-2259 nested, proxy_name = itype.proxy_name + \".\" + enum at :4396-4398" % BG
        if mf["suffixApplied"]:
            # The colliding property is FOUND in the dump, not guessed from the enum name: its C# spelling is
            # snake_to_pascal(property name) (BG:3969), and that must equal the enum's own PascalCase name.
            clash = [p["name"] for p in classes[owner].get("properties", []) if snake_to_pascal(p["name"]) == name]
            assert len(clash) == 1, (owner, name, clash)
            assert face_prop(owner, name)["name"] == name, (owner, name)
            enum_suffixes.append((owner, name, mf["measuredName"], clash[0]))
            cite += "; the name takes the Enum suffix because the property %s.%s already occupies the PascalCase name %s (:4351-4357)" % (owner, clash[0], name)
    assert mf["flags"] == bitfield, (key, mf["flags"], bitfield)
    assert mf["nested"] == (owner != ""), (key, mf["nested"])
    count = len(e["values"])
    enum_constants_total += count
    short = mf["qualified"][len("Godot."):] if mf["qualified"].startswith("Godot.") else mf["qualified"]
    csharp = ("[System.Flags] " if bitfield else "") + "public enum %s : long" % short
    m = re.search(r"^%svalue class %s\(val value: Long\) \{\n(.*?)^%s\}" % (indent, kt_name, indent), body, re.S | re.M)
    assert m, (key, kt_name)
    emitted = re.findall(r"val ([A-Z0-9_]+) = %s\((-?\d+)L\)" % kt_name, m.group(1))
    assert len(emitted) == count, (key, len(emitted), count)
    want_k = kotlin_constants(e["values"])
    assert [c[0] for c in emitted] == list(want_k), (key, [c[0] for c in emitted][:5], list(want_k)[:5])
    assert [int(c[1]) for c in emitted] == [v["value"] for v in e["values"]], key
    want_c = csharp_constants(e["values"], force_prefix=1 if key == ("", "Error") else None)
    assert len(want_c) == count, (key, len(want_c), count)
    assert list(want_c.values()) == [v["value"] for v in e["values"]], key
    # Third path: the shipped assembly's own Constant table. The ports above are predictions; this is the measurement.
    measured_names = [c["name"] for c in mf["constants"]]
    measured_values = [c["value"] for c in mf["constants"]]
    assert all(c["literal"] for c in mf["constants"]), key
    assert measured_values == [v["value"] for v in e["values"]], (key, measured_values[:5])
    assert measured_names == list(want_c), (key, [(a, b) for a, b in zip(measured_names, want_c) if a != b][:5])
    diffs = [(k, c) for k, c in zip(want_k, want_c) if k != c]
    enum_diffs[key] = diffs
    ops = [op for op in ("infix fun or(", "infix fun and(", "operator fun contains(") if op in m.group(1)]
    print("P5334_ENUM %s.%s values=%d bitfield=%s kotlin=%s%s value class + %d companion constants%s" % (
        owner or "<global>", name, count, bitfield, (owner + ".") if owner else "", kt_name, len(emitted),
        (" + " + "/".join(o.split("(")[0].split()[-1] for o in ops)) if ops else ""))
    print("P5334_ENUM   csharp[measured]: %s  [%s]" % (csharp, cite))
    print("P5334_ENUM   naming differences=%d of %d%s" % (len(diffs), count, (": " + ", ".join("%s->%s" % d for d in diffs[:6]) + (" …" if len(diffs) > 6 else "")) if diffs else ""))
assert enum_constants_total == 147, enum_constants_total
assert len(enum_suffixes) == 10, len(enum_suffixes)
print("P5334_ENUM_SUFFIX %d of the %d nested enum TYPES take the C# `Enum` suffix because a PascalCase property of the same name already occupies it (%s:4351-4357); Kotlin keeps the engine name and nests it inside the class, so the two languages disagree on the TYPE name while every integer agrees:" % (len(enum_suffixes), len(declared), BG))
for owner, name, measured, prop in enum_suffixes:
    print("P5334_ENUM_SUFFIX %s.%s (collides with the property %s.%s) -> kotlin %s.%s / csharp %s" % (owner, name, owner, prop, owner, name, fe[(owner, name)]["qualified"]))
collisions = {}
for owner, name in declared:
    collisions.setdefault(name, []).append(owner)
repeated = {n: sorted(o) for n, o in collisions.items() if len(o) > 1}
print("P5334_ENUM_NAME_COLLISION %d engine enum names are declared by MORE THAN ONE class in this family, so a bare-name lookup is ambiguous and the face is keyed by (declaring class, name): %s" % (
    len(repeated), ", ".join("%s -> %s" % (n, "/".join(o)) for n, o in sorted(repeated.items()))))
assert repeated == {"AnimationProcessCallback": ["AnimationPlayer", "AnimationTree"],
                    "BlendMode": ["AnimationNodeBlendSpace1D", "AnimationNodeBlendSpace2D"],
                    "LoopMode": ["Animation", "SpriteFrames"],
                    "SyncMode": ["AnimationNodeBlendSpace1D", "AnimationNodeBlendSpace2D"]}, repeated
print("P5334_ENUM_RELATED %d declarations of the requested names exist in the whole assembly (nested AND top-level), enumerated so a same-named type elsewhere cannot be mistaken for this row's:" % len(face["relatedEnumDeclarations"]))
for r in face["relatedEnumDeclarations"]:
    print("P5334_ENUM_RELATED %s declaring=%s isEnum=%s constants=%d" % (r["qualified"], r["declaring"] or "<global>", r["isEnum"], r["constantCount"]))
print("P5334_ENUM_KOTLIN_RENAME Kotlin renames the global Error enum to GodotError (godot-api.gradle.kts:892 and the literal map at :2062) because kotlin.Error is a built-in; C# keeps Godot.Error and strips ERR_ by the hardcoded rule. AnimationLibrary.add_animation therefore answers GodotError in Kotlin and Godot.Error in C# — the same 49 integers under two type names and two constant spellings (OK -> OK / Ok, ERR_UNAVAILABLE -> ERR_UNAVAILABLE / Unavailable).")
print("P5334_ENUM_DIFFERENCE Kotlin keeps UPPER_SNAKE and drops the shared prefix unless that would leave a non-identifier (godot-api.gradle.kts:571-589); C# PascalCases the same engine name and shortens the prefix by one word for a digit (%s:1504-1512 + naming_utils.cpp:196-240). No enum in this family is a bitfield (all %d measured flags=False), so there is no or/and/contains algebra to compare — unlike the input row's three masks." % (BG, len(reachable)))
print("P5334_ENUM_TOTALS types=%d constants=%d naming_differences=%d suffixes=%d kotlin_renames=%d" % (
    len(reachable), enum_constants_total, sum(len(v) for v in enum_diffs.values()), len(enum_suffixes), len(KT_ENUM_RENAME)))

# --- 4b. class names, base chains and constructors --------------------------------------------------------------
renamed = [(c["requested"], c["name"]) for c in face["classes"] if c["renamed"]]
assert renamed == [], renamed
print("P5334_CLASS_RENAME %d of %d measured classes carry a different C# name — unlike the input family's InputEventMIDI -> InputEventMidi, no animation class name contains an acronym longer than two letters, so pascal_to_pascal_case (naming_utils.cpp:145-190) is the identity on all %d." % (len(renamed), len(face["classes"]), len(face["classes"])))
non_instantiable = []
for cls in FAMILY:
    c, d = fc[cls], classes[cls]
    base = d.get("inherits", "")
    want_base = "Godot." + ("GodotObject" if base == "Object" else base) if base else ""
    assert c["baseType"] == want_base, (cls, c["baseType"], want_base)
    assert not c["static"] and not c["interface"], (cls, c["static"], c["interface"])
    instantiable = bool(d.get("is_instantiable"))
    public_ctor = [x for x in c["ctors"] if x["public"] and x["parameterCount"] == 0]
    assert bool(public_ctor) == instantiable, (cls, instantiable, c["ctors"])
    if not instantiable:
        non_instantiable.append(cls)
    kt_head = re.search(r"^(?:object|open class|class) %s(?: : ([A-Za-z0-9_]+))?" % cls, kt_text(cls), re.M)
    assert kt_head, cls
    print("P5334_CLASS %s kotlin=%s csharp=%s base=%s instantiable=%s publicParameterlessCtor=%s ctors=%d" % (
        cls, kt_head.group(0), c["qualified"], c["baseType"], instantiable, bool(public_ctor), len(c["ctors"])))
assert non_instantiable == ["AnimationMixer", "AnimationNodeObserver"], non_instantiable
stats_text = (GEN / "engine-api-stats.kt").read_text(encoding="utf-8")
wrap_classes = []
for cls in FAMILY:
    kt = kt_text(cls)
    assert ("fun wrap(id: Long): %s = %s().also { it.instanceId = id }" % (cls, cls)) in kt, cls
    assert ("fun GodotObject.as%sOrNull(): %s? =" % (cls, cls)) in stats_text, cls
    wrap_classes.append(cls)
assert gen_text.count("isInstantiable") == 1, gen_text.count("isInstantiable")
assert "    val isInstantiable: Boolean," in gen_text
assert 'json["is_instantiable"] == true,' in gen_text
print("P5334_KOTLIN_WRAP all %d animation classes each emit BOTH `companion object { fun wrap(id: Long) }` and `fun GodotObject.as<Cls>OrNull(): <Cls>?` (engine-api-stats.kt), regardless of the dump's is_instantiable" % len(wrap_classes))
print("P5334_KOTLIN_INSTANTIABLE ApiClass.isInstantiable is declared in godot-api.gradle.kts and populated from json[\"is_instantiable\"], and the identifier occurs %d time(s) in the whole generator — its declaration only, so it has ZERO readers. The flag therefore does not gate the emitted Kotlin class head." % gen_text.count("isInstantiable"))
print("P5334_CLASS_DIFFERENCE an instantiable class gets a public parameterless C# constructor (%s:2355-2362) so `new Animation()` is legal; a non-instantiable one gets an internal constructor (:2365) so `new AnimationMixer()` does not compile from user code. Kotlin draws no such line: all %d classes are emitted as an openly constructible `open class <Cls> : <Base>()`. The %d non-instantiable classes in this family, enumerated: %s — for these the C# side refuses a construction the Kotlin side accepts. AnimationMixer is the base of both AnimationPlayer and AnimationTree, so the refusal is about constructing the BASE directly, not about using the derived players." % (BG, len(wrap_classes), len(non_instantiable), ", ".join(non_instantiable)))
# C# method counts include the GodotObject base plumbing, so they must never be compared to the dump's own counts.
print("P5334_CLASS_COUNT_NOTE the measured C# methodCount EXCEEDS the dump's per-class method count for every class that inherits plumbing (e.g. Animation 105 vs 85, AnimationPlayer 105 vs 56, AnimationNodeAdd2 7 vs 0): the assembly carries the inherited GodotObject/Resource/Node members and the signal add_/remove_ pairs on each type. The two counts are therefore NOT comparable, and the denominator in §1 is the dump's own, cross-checked against the coverage report and the emitted bytes — never against methodCount.")
for cls in ("Animation", "AnimationPlayer", "AnimationNodeAdd2"):
    print("P5334_CLASS_COUNT %s dump methods=%d csharp[measured] methodCount=%d properties=%d/%d ctors=%d" % (
        cls, len(classes[cls].get("methods", [])), fc[cls]["methodCount"],
        len(classes[cls].get("properties", [])), fc[cls]["propertyCount"], len(fc[cls]["ctors"])))

# --- 5. the ten animation-node authoring virtuals: present in C#, absent in Kotlin -------------------------------
VIRTUALS = [
    ("AnimationMixer", "_post_process_key_value", "scene/animation/animation_mixer.h:366 GDVIRTUAL5RC(Variant, _post_process_key_value, Ref<Animation>, int, Variant, ObjectID, int)"),
    ("AnimationNode", "_get_caption", "scene/animation/animation_tree.h:198 GDVIRTUAL0RC(String, _get_caption)"),
    ("AnimationNode", "_get_child_by_name", "scene/animation/animation_tree.h:194 GDVIRTUAL1RC(Ref<AnimationNode>, _get_child_by_name, StringName)"),
    ("AnimationNode", "_get_child_nodes", "scene/animation/animation_tree.h:192 GDVIRTUAL0RC(Dictionary, _get_child_nodes)"),
    ("AnimationNode", "_get_parameter_default_value", "scene/animation/animation_tree.h:195 GDVIRTUAL1RC(Variant, _get_parameter_default_value, StringName)"),
    ("AnimationNode", "_get_parameter_list", "scene/animation/animation_tree.h:193 GDVIRTUAL0RC(Array, _get_parameter_list)"),
    ("AnimationNode", "_has_filter", "scene/animation/animation_tree.h:199 GDVIRTUAL0RC(bool, _has_filter)"),
    ("AnimationNode", "_is_parameter_read_only", "scene/animation/animation_tree.h:196 GDVIRTUAL1RC(bool, _is_parameter_read_only, StringName)"),
    ("AnimationNode", "_process", "scene/animation/animation_tree.h:197 GDVIRTUAL4R(double, _process, double, bool, bool, bool)"),
    ("AnimationNodeExtension", "_process_animation_node", "scene/animation/animation_node_extension.h:47 GDVIRTUAL2R_REQUIRED(PackedFloat32Array, _process_animation_node, PackedFloat64Array, bool)"),
]
assert {(c, n) for c, n, _ in VIRTUALS} == {(n, m["name"]) for n, m in skipped_members}, "the virtual list and the report's skips must be the same set"
tree_h = (PEER / "scene/animation/animation_tree.h").read_text(encoding="utf-8")
mixer_h = (PEER / "scene/animation/animation_mixer.h").read_text(encoding="utf-8")
ext_h = (PEER / "scene/animation/animation_node_extension.h").read_text(encoding="utf-8")
print("P5334_VIRTUALS %d animation-node authoring virtuals — the report's %d skips, each measured on both sides:" % (len(VIRTUALS), len(skipped_members)))
kt_absent = 0
for owner, engine, cite in VIRTUALS:
    header = tree_h if owner == "AnimationNode" else (mixer_h if owner == "AnimationMixer" else ext_h)
    assert ("_process_animation_node" if owner == "AnimationNodeExtension" else engine) in header, (owner, engine)
    overloads = face_overloads(owner, snake_to_pascal(engine))
    assert overloads, (owner, engine)
    current = next(m for m in overloads if m["virtual"])
    assert current["public"] and not current["abstract"] and not current["static"], (owner, engine, current)
    text = kt_text(owner)
    kt_name = camel(engine)
    # Non-vacuous absence: enumerate EVERY fun declaration in the file (both indents, minus the generator's own
    # companion `wrap`) and reconcile it against the report's generated methods. "No declaration" is then a counted
    # result over the whole file, not a failed search for one spelling — searching for the snake name would pass
    # even if the member existed, because Kotlin never spells a member in snake_case.
    declared = set(DECL_FUN.findall(text)) - {"wrap"}
    reported = {m["kotlin"].split("(", 1)[0].rsplit(".", 1)[-1] for m in rc[owner]["members"]
                if m["kind"] == "method" and m["status"] == "generated"}
    assert declared == reported, (owner, sorted(declared - reported), sorted(reported - declared))
    assert kt_name not in declared, (owner, engine, kt_name)
    assert re.search(r"^(?:    |        )(?:open )?fun %s\(" % re.escape(kt_name), text, re.M) is None, (owner, kt_name)
    kt_absent += 1
    print("P5334_VIRTUAL %s.%s -> csharp[measured] public virtual %s  [%s; %s:4040-4043 METHOD_FLAG_VIRTUAL, :3082/:3090-3091 public virtual, naming_utils.cpp:225-227 keeps the leading underscore]" % (owner, engine, face_sig(current), cite, BG))
    print("P5334_VIRTUAL   kotlin: NO declaration — engine-%s.kt declares exactly %d funs, all %d reconciled one-by-one with the report's generated methods, and the generator's own spelling '%s' (godot-api.gradle.kts:872-876 camelCase drops the leading underscore that C# keeps) is not among them; the engine name occurs %d time(s) in the file, all inside other members' doc comments. The coverage report refuses it as '%s'" % (
        owner.lower(), len(declared), len(reported), kt_name, text.count(engine),
        next(m["reason"] for n, m in skipped_members if n == owner and m["name"] == engine)))
    for o in overloads:
        if o is not current:
            print("P5334_VIRTUAL   compat[measured]: public %s (non-virtual)" % face_sig(o))
assert kt_absent == 10
print("P5334_VIRTUAL_GAP all %d virtuals are `public virtual` in the measured C# face and are emitted NOWHERE in Kotlin (0 of %d have a declaration). A C# script can therefore subclass AnimationNode / AnimationNodeExtension / AnimationMixer and override _Process / _ProcessAnimationNode / _PostProcessKeyValue to author a custom animation node; a Kotlin script cannot — the generated class offers no open member to override. This is a NAMED CAPABILITY GAP of matrix row 1.5, not a parity claim: the row's C# baseline is upgraded to [C#实测] for the %d generated members, and the gap is recorded beside it. Denominator: the %d virtuals are exactly the report's %d skips for this family, and no other animation member is refused." % (kt_absent, len(VIRTUALS), totals["generated"], len(VIRTUALS), totals["skipped"]))
# The one compat overload whose hash the dump does NOT name.
pp = face_overloads("AnimationMixer", "_PostProcessKeyValue")
assert len(pp) == 2, len(pp)
dump_pp = next(m for m in classes["AnimationMixer"]["methods"] if m["name"] == "_post_process_key_value")
assert "hash_compatibility" not in dump_pp, dump_pp
compat_inc = (PEER / "scene/animation/animation_mixer.compat.inc").read_text(encoding="utf-8")
assert "bind_compatibility_method(D_METHOD(\"_post_process_key_value\"" in compat_inc
print("P5334_VIRTUAL_COMPAT_UNNAMED AnimationMixer._post_process_key_value carries NO hash_compatibility in the dump (measured: the key is absent from its %d-key record) yet C# declares TWO overloads — the virtual ulong objectId form and a non-virtual Godot.GodotObject object form. The engine does register that compat bind (scene/animation/animation_mixer.compat.inc:37-45, _post_process_key_value_bind_compat_86687 forwards to the ObjectID form), so the C# face is right and the DUMP under-predicts it. Why the dump omits the compat hash for this virtual was NOT investigated in this slice; the consequence is recorded: a dump-only prediction of the C# face would miss this overload, which is why the face is measured from the assembly." % len(dump_pp))
# The generic call channel CANNOT reach these virtuals. The engine registers them as method INFO in a SEPARATE
# table, so neither has_method nor callp sees them; the earlier draft of this inventory claimed call() could
# compare the engine's base answers on both sides, and a real headless run falsified that claim.
assert "fun GodotObject.call(method: StringName, vararg args: Any?): Any?" in (GEN / "engine-object.kt").read_text(encoding="utf-8")
assert "fun GodotObject.getMethodList(): List<Map<String, Any?>>" in (GEN / "engine-object.kt").read_text(encoding="utf-8")
assert "fun GodotObject.hasMethod(method: StringName): Boolean" in (GEN / "engine-object.kt").read_text(encoding="utf-8")
object_h = (PEER / "core/object/object.h").read_text(encoding="utf-8")
assert "#define GDVIRTUAL_BIND(m_name, ...) ::ClassDB::add_virtual_method(get_class_static(), _gdvirtual_##m_name##_get_method_info(), true, sarray(__VA_ARGS__));" in object_h
class_db_cpp = (PEER / "core/object/class_db.cpp").read_text(encoding="utf-8")
assert "classes[p_class].virtual_methods_map[p_method.name] = mi;" in class_db_cpp
assert "mi.flags |= METHOD_FLAG_VIRTUAL;" in class_db_cpp


def cbody(text, signature):
    i = text.index(signature)
    return text[i:text.index("\n}\n", i)]


avm = cbody(class_db_cpp, "void ClassDB::add_virtual_method(const StringName &p_class, const MethodInfo &p_method, bool p_virtual, const Vector<String> &p_arg_names, bool p_object_core) {")
assert "methodbind_map" not in avm and "virtual_methods.push_back(mi)" in avm
gml = cbody(class_db_cpp, "void ClassDB::get_method_list(const StringName &p_class, List<MethodInfo> *p_methods, bool p_no_inheritance) {")
assert "ClassDB::get_virtual_methods(p_class, p_methods, p_no_inheritance);" in gml
assert gml.index("#ifdef DEBUG_ENABLED") < gml.index("get_virtual_methods")
object_cpp = (PEER / "core/object/object.cpp").read_text(encoding="utf-8")
hm = cbody(object_cpp, "bool Object::has_method(const StringName &p_method) const {")
cp = cbody(object_cpp, "Variant Object::callp(const StringName &p_method, const Variant **p_args, int p_argcount, Callable::CallError &r_error) {")
ogml = cbody(object_cpp, "void Object::get_method_list(List<MethodInfo> *p_list) const {")
assert "virtual_methods" not in hm and "get_gdtype().members().getptr(p_method)" in hm
assert "virtual_methods" not in cp and "r_error.error = Callable::CallError::CALL_ERROR_INVALID_METHOD;" in cp
assert "ClassDB::get_method_list(get_class_name(), p_list);" in ogml
flags = {v["name"]: v["value"] for v in globals_["MethodFlags"]["values"]}
assert flags["METHOD_FLAG_VIRTUAL"] == 8 and flags["METHOD_FLAG_CONST"] == 4 and flags["METHOD_FLAG_VIRTUAL_REQUIRED"] == 128
# The flags and the has_method/listed predicates are MEASURED, not inferred: one cheap headless GDScript run
# against the locked official editor, archived verbatim. 12 = CONST|VIRTUAL, 8 = VIRTUAL, 136 = VIRTUAL_REQUIRED|VIRTUAL.
mech2 = (ROOT / "logs/qoder-parity/p5334-mechanics-scratch2.log").read_text(encoding="utf-8")
for name in ("_get_caption", "_has_filter", "_get_parameter_list", "_get_child_nodes", "_get_child_by_name",
             "_get_parameter_default_value", "_is_parameter_read_only"):
    assert "%s:has=false:listed=1:flags=12" % name in mech2, name
assert "_process:has=false:listed=1:flags=8" in mech2
assert "S2 ext has=false listed=1 flags=136" in mech2
assert "S2 mixer has=false listed=1 flags=12" in mech2
print("P5334_VIRTUAL_REGISTRATION the %d virtuals are registered by GDVIRTUAL_BIND (core/object/object.h:142) as ::ClassDB::add_virtual_method, which pushes MethodInfo into classes[].virtual_methods/virtual_methods_map (core/object/class_db.cpp:1667-1696) and NEVER into the MethodBind member table. Three consequences, each read out of the engine source and then MEASURED headless (logs/qoder-parity/p5334-mechanics-scratch2.log): (1) Object::has_method (core/object/object.cpp:738-758) consults the script instance and the GDType METHOD member table only, so it answers FALSE for all %d — measured has=false for the 8 AnimationNode virtuals on AnimationNodeTimeScale, for AnimationNodeExtension._process_animation_node and for AnimationMixer._post_process_key_value on AnimationPlayer; (2) Object::callp (core/object/object.cpp:902-906) misses the same table and returns CALL_ERROR_INVALID_METHOD with a null Variant, so Kotlin's generated `GodotObject.call(StringName(\"_get_caption\"))` cannot reach the engine's base implementation either — the earlier claim that the untyped channel witnesses the shared base answer is WITHDRAWN; (3) Object::get_method_list (core/object/object.cpp:689-694) delegates to ClassDB::get_method_list (core/object/class_db.cpp:926-949), which appends ClassDB::get_virtual_methods under #ifdef DEBUG_ENABLED, so the official debug editor DOES list them — measured listed=1 for every one, with flags 12 (METHOD_FLAG_CONST|METHOD_FLAG_VIRTUAL) for the 7 const AnimationNode virtuals and _post_process_key_value, 8 (METHOD_FLAG_VIRTUAL) for _process, and 136 (METHOD_FLAG_VIRTUAL_REQUIRED|METHOD_FLAG_VIRTUAL) for _process_animation_node. The ANIM_VIRTUAL cell therefore compares the REGISTRATION predicates (hasMethod=false, listed=true, flags), which are real bound Object methods on both sides, instead of an impossible base-answer call." % (len(VIRTUALS), len(VIRTUALS)))
print("P5334_VIRTUAL_CSHARP_BODY the C# member is an OVERRIDE HOOK, not an engine call: bindings_generator.cpp:3080-3113 emits `public virtual <ret> <Name>(...)` and then, for is_virtual, the comment 'Godot virtual method must be overridden, therefore we return a default value by default.' followed by `return default;` (empty body for void) and `return OK; // Won't increment method bind count`. So a C# script that does not override _GetCaption() gets null, _HasFilter() gets false and _Process(...) gets 0.0 from the MANAGED body without touching the engine, while a Kotlin script has no member to call or override at all. The gap is a declaration gap on the Kotlin side and a hook on the C# side; neither language can read the engine's base answer through these names, which is why the cell measures registration instead.")
# Two AnimationNode reads and the parameter accessors ERR_FAIL outside processing, so they are out of scope.
tree_cpp = (PEER / "scene/animation/animation_tree.cpp").read_text(encoding="utf-8")
for fn in ("is_process_testing", "get_processing_animation_tree_instance_id"):
    b = cbody(tree_cpp, "AnimationNode::%s(" % fn) if ("AnimationNode::%s(" % fn) in tree_cpp else ""
    assert b, fn
    assert "ERR_FAIL_NULL" in b, fn
mech3 = (ROOT / "logs/qoder-parity/p5334-mechanics-scratch3.log").read_text(encoding="utf-8")
assert 'ERROR: Parameter "tls_process_state" is null.' in mech3
assert "at: is_process_testing (scene/animation/animation_tree.cpp:398)" in mech3
assert "at: get_processing_animation_tree_instance_id (scene/animation/animation_tree.cpp:393)" in mech3
print("P5334_VIRTUAL_OUT_OF_SCOPE AnimationNode.is_process_testing and get_processing_animation_tree_instance_id ERR_FAIL_NULL(tls_process_state) outside a tree process pass (scene/animation/animation_tree.cpp:393/:398, MEASURED in logs/qoder-parity/p5334-mechanics-scratch3.log), and get_parameter/set_parameter bind to get_parameter_ex/set_parameter_ex which ERR_FAIL_NULL the same TLS state (:84-94, :572-573). They are therefore NOT called by the driver: a cell that printed an engine error would break the row's zero-error criterion. AnimationNodeTimeScale's `scale` and AnimationNodeTimeSeek's `seek_request` are process-time parameters reached only through those accessors, so the two classes are exercised through their inherited AnimationNode input/filter surface and the generated downcast instead. Named, not silently dropped.")

# --- 5b. the driver's measured mechanics: every ordering/shape constraint the shared cells depend on -----------
mech4 = (ROOT / "logs/qoder-parity/p5334-mechanics-scratch4.log").read_text(encoding="utf-8")
assert "ERROR" not in mech4 and "WARNING" not in mech4, "the mechanics run must be silent"
filters_body = cbody(tree_cpp, "Array AnimationNode::_get_filters() const {")
assert "paths.push_back(String(E)); // Use strings, so sorting is possible." in filters_body
assert "paths.sort();" in filters_body
assert next(p for p in classes["AnimationNode"]["properties"] if p["name"] == "filters")["type"] == "Array"
assert "S4 na filters=[\"Target:position\"] typeof=4" in mech4
assert "S4 filters type=0 []" in mech4
player_cpp = (PEER / "scene/animation/animation_player.cpp").read_text(encoding="utf-8")
section_red = (ROOT / "logs/qoder-parity/p5334-mechanics-section-red.log").read_text(encoding="utf-8")
assert "S5 playing=false cur=" in section_red and "S5 whileplaying has=true start=0.25 end=1.5" in section_red
for fn, line in (("set_section", 758), ("get_section_start_time", 771), ("get_section_end_time", 776)):
    assert "AnimationPlayer has no current animation." in cbody(player_cpp, "AnimationPlayer::%s(" % fn), fn
    assert "at: %s (scene/animation/animation_player.cpp:%d)" % (fn, line) in section_red, (fn, line)
assert section_red.count("ERROR: AnimationPlayer has no current animation.") == 3
for name in ("find_animation", "find_animation_library"):
    dm = next(m for m in classes["AnimationMixer"]["methods"] if m["name"] == name)
    assert dm["arguments"][0]["type"] == "Animation", (name, dm["arguments"])
assert "S3 sm list=[&\"End\", &\"Start\", &\"idle\", &\"walk\"]" in mech3
assert "S2 bt list=[&\"anim\", &\"graph_out\", &\"output\"]" in mech2
assert "S4 sf names=[\"default\", \"run\"]" in mech4 and "S4 sf clearall=1" in mech4
assert "S2 b1 count=2 pos=0.0 name=p0 find=1 min=-1.0 max=1.0 snap=0.10000000149012 label=value" in mech2
assert "S4 pb node=walk playing=true pos=0.0 len=2.0" in mech4
assert "S3 pb node=idle playing=true pos=0.0 len=0.0" in mech3
assert "get_fading_from_play_position" in {m["name"] for m in classes["AnimationNodeStateMachinePlayback"]["methods"]}
print("P5334_MECHANICS the shared cells' ordering and shape constraints, each MEASURED headless against the locked official editor and archived (p5334-mechanics-scratch2/3/4.log; scratch4 is silent — 0 ERROR and 0 WARNING lines): (1) AnimationNode.filters is an UNTYPED Array (dump type 'Array', get_typed_builtin()==0) whose elements are STRING, not NodePath — animation_tree.cpp:412-421 converts each NodePath with String(E) 'so sorting is possible' and sorts, measured typeof=4 (Variant::STRING); both languages therefore read strings, and this property is NOT one of the row's six typed-StringName answers. (2) AnimationPlayer.set_section/get_section_start_time/get_section_end_time ERR_FAIL 'AnimationPlayer has no current animation.' (animation_player.cpp:758/771/776) while stopped, so the section cell plays first — the refusal is reproduced on purpose and archived as p5334-mechanics-section-red.log/.gd (exactly 3 ERROR lines while stopped, then start=0.25 end=1.5 once playing). (3) AnimationMixer.find_animation/find_animation_library take an Animation OBJECT, not a name (dump argument type 'Animation'); passing a StringName is a GDScript parse error. (4) AnimationNodeStateMachine auto-creates Start and End and get_node_list() is SORTED (measured [End, Start, idle, walk]); AnimationNodeBlendTree auto-creates an 'output' node (measured [anim, graph_out, output]); SpriteFrames auto-creates 'default' and clear_all() leaves exactly 1. (5) AnimationNodeBlendSpace1D's default snap is a float32 0.1, which reads back as the double 0.10000000149011612 — the width cell must hand in the engine's own double, never a decimal literal. (6) The state-machine playback only reports real lengths while the animation library is STILL registered on the player: scratch3 removed it first and measured len=0.0/node=idle, scratch4 kept it and measured len=2.0/node=walk, so the tree cell runs before any remove_animation_library. (7) The fading getter is get_fading_from_play_position (the dump's spelling); get_fading_from_position does not exist.")

# --- 6. no singleton in this family ----------------------------------------------------------------------------
m = re.search(r"val apiSingletons = setOf\((.*?)\n\)", gen_text, re.S)
assert m, "apiSingletons not found"
singleton_names = set(re.findall(r'"([A-Za-z0-9_]+)"', m.group(1)))
assert not (singleton_names & set(FAMILY)), sorted(singleton_names & set(FAMILY))
assert all(not fc[c]["static"] for c in FAMILY)
print("P5334_SINGLETON_NONE 0 of the %d animation classes is a singleton: the Kotlin generator's apiSingletons set (%d names) contains none of them, and all %d measured C# classes are non-static instance classes. Every entry point in this row is therefore an instance call on a constructed or scene-owned object, unlike the input row's Input/InputMap statics." % (len(FAMILY), len(singleton_names), len(FAMILY)))

# --- 7. the selected headless-triggerable cells ----------------------------------------------------------------
def enum_value(owner, name, constant):
    """The engine's own integer for a constant, read from the pinned dump — never a hardcoded guess."""
    e = globals_[name] if owner == "" else next(x for x in classes[owner]["enums"] if x["name"] == name)
    return next(v["value"] for v in e["values"] if v["name"] == constant)


CELLS = [
    ("ANIM_BEGIN", "the engine version witness, printed by the driver itself"),
    ("ANIM_RESOURCE", "Animation length/step/loopMode round-trip and restore; addTrack(TYPE_VALUE)/getTrackCount/trackGetType/trackGetPath/trackSetPath/findTrack; trackSetEnabled/trackIsEnabled, trackSetImported/trackIsImported, trackMoveUp/trackMoveDown/trackMoveTo/trackSwap, removeTrack, clear; value-track keys via trackInsertKey/trackGetKeyCount/trackGetKeyValue/trackGetKeyTime/trackSetKeyValue/trackSetKeyTime/trackSetKeyTransition/trackGetKeyTransition/trackFindKey/trackRemoveKey/trackRemoveKeyAtTime; trackSetInterpolationType/trackGetInterpolationType and trackSetInterpolationLoopWrap/trackGetInterpolationLoopWrap; valueTrackSetUpdateMode/valueTrackGetUpdateMode; markers addMarker/hasMarker/getMarkerAtTime/getNextMarker/getPrevMarker/getMarkerTime/getMarkerNames (packed string[] vs List<String>)/setMarkerColor/getMarkerColor/removeMarker"),
    ("ANIM_INTERPOLATE", "the engine's own evaluation, read not guessed: positionTrackInsertKey + positionTrackInterpolate, rotationTrackInterpolate, scaleTrackInterpolate, blendShapeTrackInterpolate, valueTrackInterpolate and bezierTrackInsertKey/bezierTrackInterpolate/bezierTrackGetKeyInHandle/bezierTrackGetKeyOutHandle at float-exact times, each witnessed against the GDScript twin's own answer for the same constructed Animation"),
    ("ANIM_LIBRARY", "AnimationLibrary.addAnimation answers enum::Error (Kotlin GodotError.OK / C# Godot.Error.Ok, both integer %d), hasAnimation/getAnimation/getAnimationList (typed StringName, erased in Kotlin)/getAnimationListSize/renameAnimation/removeAnimation; AnimationMixer.addAnimationLibrary/hasAnimationLibrary/getAnimationLibrary/getAnimationLibraryList (typed)/renameAnimationLibrary/removeAnimationLibrary/hasAnimation/getAnimation/getAnimationList (packed)/findAnimation/findAnimationLibrary" % enum_value("", "Error", "OK")),
    ("ANIM_PLAYER", "AnimationPlayer play/pause/stop/isPlaying/isAnimationActive, queue/getQueue (typed StringName, erased)/clearQueue, seek, currentAnimation/assignedAnimation/autoplay (explicitly typed StringName on the C# side because of the same-arity string overload), speedScale/getPlayingSpeed, currentAnimationLength/currentAnimationPosition, animationSetNext/animationGetNext, setBlendTime/getBlendTime/setDefaultBlendTime/getDefaultBlendTime, setSection/setSectionWithMarkers/getSectionStartTime/getSectionEndTime/hasSection/resetSection, setProcessCallback/getProcessCallback and setMethodCallMode/getMethodCallMode"),
    ("ANIM_ADVANCE", "deterministic evaluation without a running timeline: AnimationMixer.deterministic=true + callbackModeProcess=MANUAL, then advance(delta) drives a value track onto a target Node2D and the resulting property is read back; both languages advance the SAME constructed animation by the SAME float-exact delta and compare the engine's answer, so no frame timing enters the criterion"),
    ("ANIM_METHOD", "a method track (TYPE_METHOD) whose keys call a named method on the store with Variant parameters; methodTrackGetName/methodTrackGetParams read the keys back, callbackModeMethod selects immediate vs deferred, and advance() witnesses the call count and the arguments actually received — the same engine dispatch on both sides"),
    ("ANIM_TREE", "AnimationTree treeRoot (Kotlin getTreeRoot(owner) answers AnimationRootNode? / C# AnimationRootNode), animPlayer NodePath, advanceExpressionBaseNode, setProcessCallback/getProcessCallback; the tree is advanced manually so the criterion does not depend on the scene loop"),
    ("ANIM_STATE_MACHINE", "AnimationNodeStateMachine addNode/getNode/hasNode/getNodeName/getNodeList (typed StringName, erased)/renameNode/replaceNode/removeNode/setNodePosition/getNodePosition, addTransition/hasTransition/getTransition/getTransitionFrom/getTransitionTo/getTransitionCount/removeTransition/removeTransitionByIndex, stateMachineType/allowTransitionToSelf/resetEnds/graphOffset; AnimationNodeStateMachineTransition switchMode/advanceMode/xfadeTime/priority/disabled; AnimationNodeStateMachinePlayback travel/start/next/stop/isPlaying/getCurrentNode/getCurrentPlayPosition/getCurrentLength/getTravelPath (typed StringName, erased) and the fading getters, reached through the tree's parameters/playback property"),
    ("ANIM_BLEND", "AnimationNodeBlendTree addNode/getNode/hasNode/connectNode/disconnectNode/getNodeList (typed)/renameNode/removeNode/setNodePosition/getNodePosition/graphOffset; AnimationNodeAnimation animation/playMode/advanceOnStart/useCustomTimeline/timelineLength/stretchTimeScale/startOffset/loopMode; AnimationNodeOneShot mixMode/fadeinTime/fadeoutTime/breakLoopAtEnd/abortOnReset/autorestart/autorestartDelay/autorestartRandomDelay; AnimationNodeTransition inputCount/xfadeTime/allowTransitionToSelf and the per-input flags; AnimationNodeBlendSpace1D addBlendPoint/getBlendPointCount/setBlendPointPosition/setBlendPointNode/setBlendPointName/findBlendPointByName/reorderBlendPoint/removeBlendPoint/minSpace/maxSpace/snap/valueLabel/blendMode/sync/syncMode/cyclicLength; AnimationNodeBlendSpace2D addBlendPoint (an explicit name is required: animation_blend_space_2d.cpp:75 WARNs when it is empty)/addTriangle/getTrianglePoint/getTriangleCount/removeTriangle and the same space properties, with autoTriangles=false first because the default true already builds the triangle and add_triangle then ERR_FAILs on the duplicate (animation_blend_space_2d.cpp:290, both MEASURED in p5334-mechanics-scratch2.log); AnimationNodeTimeScale (ZERO declared members) and AnimationNodeTimeSeek (explicitElapse only) are exercised through their inherited AnimationNode input/filter surface and the generated downcast — their `scale`/`seek_request` parameters are process-time only and their accessors ERR_FAIL outside a process pass (P5334_VIRTUAL_OUT_OF_SCOPE), so the earlier draft's 'scale/seekPosition' claim is WITHDRAWN; the zero-member AnimationNodeAdd2/Add3/Blend2/Blend3/Sub2/Output/RootNode are exercised the same way (measured: Add2/Blend2/Sub2 each report getInputCount()==2)"),
    ("ANIM_SPRITE", "SpriteFrames addAnimation/hasAnimation/getAnimationNames (packed)/setAnimationSpeed/getAnimationSpeed/setAnimationLoop/getAnimationLoop/setAnimationLoopMode/getAnimationLoopMode/addFrame/getFrameCount/getFrameTexture/getFrameDuration/setFrame/removeFrame/renameAnimation/duplicateAnimation/removeAnimation/clear/clearAll, with frames built procedurally from Image.create + ImageTexture.create_from_image so no asset file is needed; AnimatedSprite2D spriteFrames/animation/autoplay/frame/frameProgress/speedScale/centered/offset/flipH/flipV/play/playBackwards/pause/stop/isPlaying/setFrameAndProgress/getPlayingSpeed; AnimatedSprite3D through the same subset"),
    ("ANIM_ENUM", "the %d enum types' engine integers, each named engine -> Kotlin -> C# so the %d constant-naming differences, the %d `Enum` suffixes and the GodotError rename cannot break the shared cell: Animation.TYPE_VALUE -> Animation.TrackType.VALUE -> Animation.TrackType.Value carries %d; Animation.LOOP_LINEAR -> Animation.LoopMode.LINEAR -> Animation.LoopModeEnum.Linear carries %d; AnimationNodeAnimation.PLAY_MODE_FORWARD -> AnimationNodeAnimation.PlayMode.FORWARD -> AnimationNodeAnimation.PlayModeEnum.Forward carries %d (PlayMode has exactly %d values, FORWARD and BACKWARD — there is no LOOP member, the loop is Animation.LoopMode); AnimationPlayer.ANIMATION_PROCESS_MANUAL -> AnimationPlayer.AnimationProcessCallback.MANUAL -> AnimationPlayer.AnimationProcessCallback.Manual carries %d; SpriteFrames.LOOP_LINEAR -> SpriteFrames.LoopMode.LINEAR -> SpriteFrames.LoopMode.Linear carries %d (the SAME engine enum name and the SAME integers, a DIFFERENT C# type name from Animation's because only Animation's collides with a property); OK -> GodotError.OK -> Error.Ok carries %d and ERR_UNAVAILABLE -> GodotError.ERR_UNAVAILABLE -> Error.Unavailable carries %d; Tween.TRANS_LINEAR -> Tween.TransitionType.LINEAR -> Tween.TransitionType.Linear carries %d. Every line prints the INTEGER" % (
        len(reachable), sum(len(v) for v in enum_diffs.values()), len(enum_suffixes),
        enum_value("Animation", "TrackType", "TYPE_VALUE"),
        enum_value("Animation", "LoopMode", "LOOP_LINEAR"),
        enum_value("AnimationNodeAnimation", "PlayMode", "PLAY_MODE_FORWARD"),
        len(next(x for x in classes["AnimationNodeAnimation"]["enums"] if x["name"] == "PlayMode")["values"]),
        enum_value("AnimationPlayer", "AnimationProcessCallback", "ANIMATION_PROCESS_MANUAL"),
        enum_value("SpriteFrames", "LoopMode", "LOOP_LINEAR"),
        enum_value("", "Error", "OK"), enum_value("", "Error", "ERR_UNAVAILABLE"),
        enum_value("Tween", "TransitionType", "TRANS_LINEAR"))),
    ("ANIM_WIDTH", "the meta-driven scalar widths measured behaviourally with float32-exact values over the eight slots enumerated in P5334_WIDTH_SLOT: %s. %d of the eight narrow in C# (meta=float -> float) and %d keep Kotlin's width (meta=double -> double), so the cell holds in both languages and the width difference is carried by the declaration measurement, not by a runtime divergence. The int32 track/key indices are a ninth difference the same cell exercises (C# int, Kotlin Long)." % (
        "; ".join("%s.%s csharp=%s" % (c, m, t) for c, e, m, meta, t, d in width_cell),
        width_cell_diff, len(width_cell) - width_cell_diff)),
    ("ANIM_COMPAT", "the %d extra C# overloads: the driver calls the CURRENT signature explicitly on both sides (AnimationPlayer.seek with all three arguments, Animation.valueTrackInterpolate with three, AnimationNodeBlendSpace1D.addBlendPoint with four, AnimationPlayer.setCurrentAnimation with an explicitly typed StringName, AnimationTree.setTreeRoot with an explicitly typed AnimationRootNode), so both languages exercise the same engine hash; the same-arity type pairs are recorded as a language difference, not resolved by guessing which overload binds" % len(extra_overloads)),
    ("ANIM_VIRTUAL", "the engine's REGISTRATION of the authoring virtuals, which is the only part both languages can reach: hasMethod(StringName) answers false and getMethodList() lists the name with METHOD_FLAG_VIRTUAL set, on AnimationNodeTimeScale (the 8 AnimationNode virtuals), AnimationNodeExtension (_process_animation_node, also VIRTUAL_REQUIRED) and AnimationPlayer (_post_process_key_value). The flags integers are handed in from the GDScript twin's own get_method_list() answer. The base answers are NOT comparable — Object::callp has no MethodBind for them (P5334_VIRTUAL_REGISTRATION) and the C# member is a `return default` override hook (P5334_VIRTUAL_CSHARP_BODY) — so the declaration gap (C# can override, Kotlin emits nothing) stays recorded as a named gap of this row rather than as a differing driver line"),
    ("ANIM_RESULT", "failures=0, then probe_result.gd's seven cleanup keys"),
]
print("P5334_CELLS %d selected, all headless-triggerable:" % len(CELLS))
for tag, what in CELLS:
    print("P5334_CELL %s — %s" % (tag, what))
print("P5334_OUT_OF_SCOPE audio tracks (audioTrackInsertKey/audioTrackSetKeyStream and the audio polyphony path need an AudioStreamPlayer and a real audio driver; headless has none), real device playback timing (the criterion uses manual advance() instead of the scene loop), root motion on a moving skeleton, AnimationNodeExtension authoring (the virtual is refused in Kotlin, §5), movie-maker mode (movieQuitOnFinish), and the Tween family's own members (§1). Each is named rather than silently dropped.")
print("P5334_EXISTING_EVIDENCE the Kotlin side already has animation evidence from earlier batches — query_probe's AnimatedSprite2D/AnimationTree/state-machine/blend cells and GodotObject.getRef's docstring (binding/src/nativeMain/kotlin/godot/scripting/Node.kt:70-77) which cites matrix 1.5 and the C# `(AnimationNodeStateMachinePlayback)tree.Get(\"parameters/playback\")` shape. What this row ADDS is the measured C# comparison: the same cells run against the locked official .NET editor, so the baseline stops being a document inference.")
print("P5334_INVENTORY classes=%d members=%d generated=%d folded=%d skipped=%d tween_excluded_classes=%d tween_excluded_members=%d typed_arrays=%d packed=%d meta_slots=%d compat=%d extra_overloads=%d nullable_defaults=%d enum_types=%d enum_constants=%d enum_suffixes=%d class_renames=%d virtuals=%d cells=%d" % (
    len(FAMILY), totals["methods"] + totals["properties"], totals["generated"], totals["coveredByProperty"], totals["skipped"],
    len(TWEEN), tw_totals["methods"] + tw_totals["properties"], len(ARRAYS), len(PACKED), len(meta_rows), len(COMPAT),
    len(extra_overloads), len(nullable_rows), len(reachable), enum_constants_total, len(enum_suffixes), len(renamed), len(VIRTUALS), len(CELLS)))