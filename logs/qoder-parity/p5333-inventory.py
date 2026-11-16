#!/usr/bin/env python3
"""P5-333 inventory — matrix row 1.8 输入: the C# generated face and the headless-triggerable cells.

Self-contained and absolute-pathed so an independent reviewer reproduces it byte-for-byte. Two steps:

  1. measure the C# face from the shipped assembly (offline, no engine, no NuGet, no project build):
     /usr/local/share/dotnet/dotnet run /Users/brian/projects/MMORPG/godot-kotlin/logs/qoder-parity/p5333-csharp-face.cs -- \
       /Users/brian/projects/MMORPG/godot-kotlin-csharp-work/editor/Godot_mono.app/Contents/Resources/GodotSharp/Api/Release/GodotSharp.dll \
       /Users/brian/projects/MMORPG/godot-kotlin/logs/qoder-parity/p5333-csharp-face.json
  2. PYTHONDONTWRITEBYTECODE=1 python3 /Users/brian/projects/MMORPG/godot-kotlin/logs/qoder-parity/p5333-inventory.py

Every denominator is recomputed here from the locked dump; nothing is inherited from a previous batch's prose.
Two independent paths are cross-checked for the Kotlin face: the coverage report's per-member status list and the
emitted bytes' own declarations. The C# face is MEASURED from GodotSharp.dll's ECMA-335 tables (step 1) and the
generator source is cited only to explain each measured shape. Three document inferences were falsified by that
measurement and are corrected here: a typed int array element is C# `int`, not `long`; Input.MouseMode is the enum
TYPE `Input.MouseModeEnum`; and InputEventMIDI is the C# class `InputEventMidi`.
"""
import hashlib
import json
import re
from pathlib import Path

ROOT = Path("/Users/brian/projects/MMORPG/godot-kotlin")
PEER = Path("/Users/brian/projects/MMORPG/godot")
DUMP = ROOT / "godot-api/4.8-beta2/extension_api.json"
GEN = ROOT / "binding/build/generated/godotApi"
# logs/development/api-coverage.json is restored from git before every commit and is permanently stale there
# (6271678 B / ea6f00ef5217911b, a pre-P5-301 report). The authoritative post-P5-332 report is the archived one.
REPORT = ROOT / "logs/qoder-parity/p5332-coverage-after.json"
STALE = ROOT / "logs/development/api-coverage.json"
BG = "modules/mono/editor/bindings_generator.cpp"


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def camel(snake):
    head, *rest = snake.split("_")
    return head + "".join(w[:1].upper() + w[1:] for w in rest)


# Ported from modules/mono/utils/naming_utils.cpp so the C# member/parameter NAMES are derived from the cited rule
# rather than guessed: methods are snake_to_pascal_case (:196-240), parameters snake_to_camel_case (:242-280)
# applied at bindings_generator.cpp:4142, with the same part-override table (:59-86).
PART_OVERRIDES = {"AA": "AA", "AO": "AO", "FILENAME": "FileName", "FADEIN": "FadeIn", "FADEOUT": "FadeOut",
                  "FX": "FX", "GI": "GI", "GZIP": "GZip", "HBOX": "HBox", "ID": "Id", "IO": "IO", "IP": "IP",
                  "IV": "IV", "MACOS": "MacOS", "NODEPATH": "NodePath", "SPIRV": "SpirV", "STDIN": "StdIn",
                  "STDOUT": "StdOut", "USERNAME": "UserName", "UV": "UV", "UV2": "UV2", "VBOX": "VBox",
                  "WHITESPACE": "WhiteSpace", "WM": "WM", "XR": "XR", "XRAPI": "XRApi"}


def snake_to_pascal(identifier):
    """Port of modules/mono/utils/naming_utils.cpp:196-240 with p_input_is_upper=true."""
    ret = ""
    parts = identifier.split("_")
    for i, part in enumerate(parts):
        if part in PART_OVERRIDES:
            ret += PART_OVERRIDES[part]
            continue
        if part:
            chars = list(part)
            chars[0] = chars[0].upper()
            for j in range(1, len(chars)):
                if chars[j - 1].isdigit():
                    chars[j] = chars[j].upper()
                else:
                    chars[j] = chars[j].lower()
            ret += "".join(chars)
        else:
            ret += "_" if (i == 0 or i == len(parts) - 1) else ("__" if parts[i - 1] else "_")
    return ret


def snake_to_camel(identifier):
    """Port of naming_utils.cpp:242-280 with p_input_is_upper=false (the argument-name call site)."""
    ret = ""
    parts = identifier.split("_")
    for i, part in enumerate(parts):
        if part in PART_OVERRIDES:
            override = PART_OVERRIDES[part]
            ret += (override[0].lower() + override[1:]) if i == 0 else override
            continue
        if part:
            chars = list(part)
            chars[0] = chars[0].lower() if i == 0 else chars[0].upper()
            for j in range(1, len(chars)):
                if chars[j - 1].isdigit():
                    chars[j] = chars[j].upper()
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
# The C# face is MEASURED from the shipped GodotSharp.dll's ECMA-335 tables by p5333-csharp-face.cs, not inferred
# from the generator source: the dump alone cannot predict it (scalar widths come from ClassDB metadata, enum names
# can take an "Enum" suffix, and class names are pascal_to_pascal_case'd). Every C# string below comes from here.
FACE = ROOT / "logs/qoder-parity/p5333-csharp-face.json"
face = json.loads(FACE.read_bytes())
fc = {c["requested"]: c for c in face["classes"]}
fe = {e["name"]: e for e in face["enums"]}


def face_method(cls, name, arity=None):
    hits = [m for m in fc[cls]["methods"] if m["name"] == name]
    if arity is not None:
        # C# can carry a hidden compat overload beside the current one (BG:4203-4218, :4236-4242); select by the
        # dump's own argument count so the comparison is against the CURRENT signature, not the compat one.
        hits = [m for m in hits if len(m["parameters"]) == arity]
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

print("P5333_DUMP path=%s bytes=%d sha256=%s" % (DUMP, len(dump_bytes), sha(DUMP)))
print("P5333_REPORT path=%s bytes=%d sha256=%s" % (REPORT, REPORT.stat().st_size, sha(REPORT)))
stale_bytes = STALE.read_bytes()
stale_rc = {c["name"]: c for c in json.loads(stale_bytes)["classes"]}
# The working-tree report is regenerated by every build, so this script must not depend on it being the stale copy:
# it is read only to resolve any skip it names against the live report, and both outcomes are recorded.
print("P5333_REPORT_WORKTREE %s bytes=%d sha256=%s same_as_archived=%s" % (STALE, len(stale_bytes), sha(STALE), sha(STALE) == sha(REPORT)))
print("P5333_DUMP classes=%d builtin=%d global_enums=%d" % (len(dump["classes"]), len(dump["builtin_classes"]), len(dump["global_enums"])))
# The dump carries NO singleton flag at all: the Kotlin generator names its own set (apiSingletons) and the C#
# generator asks ClassDB at generation time. Recording the absence rather than assuming a key.
assert not any("singleton" in c for c in dump["classes"]), "the dump grew a singleton key"
print("P5333_SINGLETON_KEY absent from all %d dump classes (Kotlin: godot-api.gradle.kts:915-933 apiSingletons; C#: %s:3896 ClassDB)" % (len(dump["classes"]), BG))

# --- 1. the input family, recomputed ---------------------------------------------------------------------------
family = sorted({n for n, c in classes.items() if n == "InputEvent" or c.get("inherits", "").startswith("InputEvent")})
FAMILY = ["Input", "InputMap"] + family
assert len(family) == 17, len(family)
assert len(FAMILY) == 19, len(FAMILY)
print("P5333_FAMILY classes=%d (Input, InputMap + InputEvent and its %d descendants)" % (len(FAMILY), len(family) - 1))


def prop_type(cls, prop):
    """P5-299 rule: a property's type is its GETTER's return_value.type, not properties[].type."""
    getter = prop.get("getter", "")
    for m in cls.get("methods", []):
        if m["name"] == getter:
            return m.get("return_value", {}).get("type", "<no return_value>")
    return "<getter %s not in methods>" % getter


totals = {"methods": 0, "properties": 0, "enums": 0, "generated": 0, "coveredByProperty": 0, "skipped": 0}
print("P5333_DENOM class inherits methods properties enums | report generated coveredByProperty skipped")
for name in FAMILY:
    c = classes[name]
    r = rc[name]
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
    totals["methods"] += nm
    totals["properties"] += np
    totals["enums"] += ne
    totals["generated"] += gen
    totals["coveredByProperty"] += cov
    totals["skipped"] += skip
    print("P5333_DENOM %s %s %d %d %d | %d %d %d" % (name, c.get("inherits", ""), nm, np, ne, gen, cov, skip))
print("P5333_TOTALS %s" % json.dumps(totals, sort_keys=True))
skipped_members = [(name, m) for name in FAMILY for m in rc[name]["members"] if m["status"] not in ("generated", "coveredByProperty")]
assert len(skipped_members) == totals["skipped"]
print("P5333_SKIPPED %d of %d members across the %d input classes:" % (totals["skipped"], totals["methods"] + totals["properties"], len(FAMILY)))
for name, m in skipped_members:
    print("P5333_SKIPPED %s.%s (%s) status=%s reason=%s" % (name, m["name"], m["kind"], m["status"], m["reason"]))
    print("P5333_SKIPPED   signature=%s kotlin=%s" % (m["signature"], m["kotlin"]))
    # Is the refused type actually unwrapped? If it IS generated, the refusal is a named gap, not a missing wrapper.
    refused_type = m["signature"].split(": ", 1)[-1].split(" ", 1)[0]
    wrapped = (GEN / ("engine-%s.kt" % refused_type.lower())).exists()
    print("P5333_SKIPPED   refused type=%s generated_wrapper=%s in_report=%s" % (refused_type, wrapped, refused_type in rc))

# Any skip the working-tree report names is resolved against the live one, so a stale artifact is never carried forward.
stale_skips = [(n, m) for n in FAMILY if n in stale_rc for m in stale_rc[n]["members"]
               if m["status"] not in ("generated", "coveredByProperty")]
for n, m in stale_skips:
    live = next(x for x in rc[n]["members"] if x["kind"] == m["kind"] and x["name"] == m["name"])
    assert live["status"] == "generated", (n, m["name"], live["status"], live["reason"])
    print("P5333_STALE_RESOLVED %s.%s worktree_status=%s reason=%s -> live status=%s" % (n, m["name"], m["status"], m["reason"], live["status"]))
    print("P5333_STALE_RESOLVED   live kotlin=%s" % live["kotlin"])
print("P5333_STALE_RESOLVED %d input-family skips named by the working-tree report, %d still skipped in the live post-P5-332 report" % (len(stale_skips), totals["skipped"]))

# --- 2. two-path cross-check of the emitted Kotlin face ---------------------------------------------------------
# Path A: the coverage report's receiver-qualified `kotlin` spelling. Path B: the emitted file's own declaration.
# The report says `fun Input.isKeyPressed(...)` / `var Input.mouseMode: ...`; the file declares a class member
# `fun isKeyPressed(...)` / `var mouseMode: ...`. Both spellings are tried (the P5-332 locator rule).
DECL_FUN = re.compile(r"^    fun ([A-Za-z0-9_]+)\(", re.M)
DECL_PROP = re.compile(r"^    (?:var|val) ([A-Za-z0-9_]+):", re.M)
mismatch = []
emitted_counts = {}
for name in FAMILY:
    path = GEN / ("engine-%s.kt" % name.lower())
    text = path.read_text(encoding="utf-8")
    funs = set(DECL_FUN.findall(text))
    props = set(DECL_PROP.findall(text))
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
    print("P5333_EMIT %s %s funs=%d props=%d lines=%d" % (name, head.group(0), len(funs), len(props), len(text.splitlines())))
assert not mismatch, mismatch[:10]
print("P5333_CROSSCHECK every 'generated' member of all %d classes is declared in its emitted file (report spelling and member spelling both tried); mismatches=0" % len(FAMILY))
assert emitted_counts["Input"][0] == rc["Input"]["methods"]["generated"], emitted_counts["Input"]
assert emitted_counts["Input"][1] == rc["Input"]["properties"]["generated"]
assert emitted_counts["InputMap"][0] == 14 and emitted_counts["InputMap"][1] == 0
print("P5333_EMIT_TOTALS funs=%d props=%d (report generated=%d)" % (sum(v[0] for v in emitted_counts.values()), sum(v[1] for v in emitted_counts.values()), totals["generated"]))

# The accessor methods the report folds into a property are still emitted as callable spellings (P5-300).
folded = [(name, m["name"], m["reason"]) for name in FAMILY for m in rc[name]["members"] if m["status"] == "coveredByProperty"]
print("P5333_FOLDED %d accessor methods folded into generated properties:" % len(folded))
for name, engine, reason in folded:
    text = (GEN / ("engine-%s.kt" % name.lower())).read_text(encoding="utf-8")
    assert ("fun %s(" % camel(engine)) in text, (name, engine)
    print("P5333_FOLDED %s.%s -> %s() present; %s" % (name, engine, camel(engine), reason))

# --- 3. the typed-array answers, both sides --------------------------------------------------------------------
print("P5333_FACE path=%s bytes=%d sha256=%s" % (FACE, FACE.stat().st_size, sha(FACE)))
print("P5333_FACE assembly=%s version=%s bytes=%d sha256=%s mvid=%s typedefs=%d" % (
    face["assembly"]["name"], face["assembly"]["version"], face["assembly"]["bytes"],
    face["assembly"]["sha256"], face["assembly"]["mvid"], face["assembly"]["typeDefinitions"]))
print("P5333_FACE source=%s (the locked 4.8-beta2 mono editor's own GodotSharp/Api/Release assembly; read offline with System.Reflection.Metadata, no engine run and no NuGet)" % face["assembly"]["path"])


def declaration(name, member):
    text = (GEN / ("engine-%s.kt" % name.lower())).read_text(encoding="utf-8")
    m = re.search(r"^    (?:fun %s\([^\n]*|var %s:[^\n]*)$" % (member, member), text, re.M)
    assert m, (name, member)
    return m.group(0).strip()


# The element type of a typed array is TypeReference(hint_string) — the PLAIN builtin type, which never passes
# through _get_type_name_from_meta. So an int element stays C# `int` even though a scalar int return with no meta
# becomes `long`. Measured, not inferred: the earlier document inference said Array<long> and was wrong.
ARRAYS = [
    ("Input", "get_connected_joypads", "getConnectedJoypads", "typedarray::int", "Godot.Collections.Array<int>",
     "the element bypasses the metadata widening: %s:4095-4097 TypeReference(return_info.hint_string) vs :4110 _get_type_name_from_meta; the plain int builtin is INSERT_INT_TYPE(\"int\", \"Int32\") at :4794" % BG),
    ("InputMap", "get_actions", "getActions", "typedarray::StringName", "Godot.Collections.Array<Godot.StringName>",
     "StringName cs_type at %s:4856-4859" % BG),
    ("InputMap", "action_get_events", "actionGetEvents", "typedarray::InputEvent", "Godot.Collections.Array<Godot.InputEvent>",
     "object cs_type = proxy_name at %s:3920" % BG),
]
print("P5333_TYPED_ARRAYS %d answers in the input family:" % len(ARRAYS))
for cls, engine, member, dtype, want, cite in ARRAYS:
    methods = {m["name"]: m for m in classes[cls].get("methods", [])}
    assert methods[engine]["return_value"]["type"] == dtype, (cls, engine, methods[engine]["return_value"])
    measured = face_method(cls, snake_to_pascal(engine))
    assert measured["returnType"] == want, (cls, engine, measured["returnType"], want)
    assert measured["static"] and measured["public"] and not measured["virtual"], measured
    decl = declaration(cls, member)
    print("P5333_TYPED_ARRAY %s.%s dump=%s" % (cls, engine, dtype))
    print("P5333_TYPED_ARRAY   kotlin: %s" % decl)
    print("P5333_TYPED_ARRAY   csharp[measured]: public %s  [%s]" % (face_sig(measured), cite))
assert "List<Long>" in declaration("Input", "getConnectedJoypads")
assert "List<Any?>" in declaration("InputMap", "getActions")
assert "List<InputEvent?>" in declaration("InputMap", "actionGetEvents")
print("P5333_TYPED_ARRAY_GAP InputMap.getActions is still erased to List<Any?> on the Kotlin side while C# declares Array<StringName>: the StringName element reader is P5-332 part (b), not this slice")
print("P5333_TYPED_ARRAY_SHAPE InputMap.actionGetEvents answers an OWNED List<InputEvent?> in Kotlin (the generator adds an owner parameter) vs a bare Array<InputEvent> in C#; the element is nullable in Kotlin and non-nullable in C#")
print("P5333_TYPED_ARRAY_WIDTH Input.getConnectedJoypads answers List<Long> in Kotlin and Array<int> in C#: the Kotlin generator widens every int to Long (godot-api.gradle.kts:260-266) while the C# element keeps the engine's 32-bit width")

# A packed array is a DIFFERENT mechanism from a typed array: C# emits a managed T[], Kotlin a List<Long>.
PACKED = [("Input", "get_joy_touchpad_fingers", "getJoyTouchpadFingers", "PackedInt32Array", "int[]",
           "INSERT_ARRAY(PackedInt32Array, godot_packed_int32_array, int) at %s:4979" % BG)]
for cls, engine, member, dtype, want, cite in PACKED:
    methods = {m["name"]: m for m in classes[cls].get("methods", [])}
    assert methods[engine]["return_value"]["type"] == dtype, (cls, engine, methods[engine]["return_value"])
    measured = face_method(cls, snake_to_pascal(engine))
    assert measured["returnType"] == want, (cls, engine, measured["returnType"], want)
    decl = declaration(cls, member)
    assert "List<Long>" in decl, decl
    print("P5333_PACKED %s.%s dump=%s" % (cls, engine, dtype))
    print("P5333_PACKED   kotlin: %s  (apiPackedTypes at godot-api.gradle.kts:287-289 widens int32 to Long)" % decl)
    print("P5333_PACKED   csharp[measured]: public %s  [%s]" % (face_sig(measured), cite))
print("P5333_PACKED_DIFFERENCE a packed answer is a managed array in C# (int[]) and a List<Long> in Kotlin: the element width differs (32-bit vs 64-bit) and the container kind differs (array vs list), both measured by the same cell")

# --- 3b. scalar widths: the dump's `meta` field is what C# honours and Kotlin ignores -----------------------------
# extension_api.json carries arg/return `meta` (int32, float, …). C# maps it through _get_type_name_from_meta
# (BG:3697-3757); the Kotlin generator's apiScalarToKotlin (godot-api.gradle.kts:260-266) maps int->Long and
# float->Double unconditionally. Every input-family member with a meta is enumerated and both sides compared.
META_CS = {"int8": "sbyte", "int16": "short", "int32": "int", "int64": "long",
           "uint8": "byte", "uint16": "ushort", "uint32": "uint", "uint64": "ulong",
           "char16": "char", "char32": "long", "float": "float", "double": "double"}
META_KOTLIN = {"int": "Long", "float": "Double"}
# The dump's meta table has 14 slots, not 12: core/extension/extension_api_dump.cpp:92 argmeta[13] = "required",
# which is GodotTypeInfo::METADATA_OBJECT_IS_REQUIRED (core/variant/type_info.h:54) — an object-argument marker,
# NOT a scalar width. C# never routes it through _get_type_name_from_meta: the object branch at BG:4124-4125
# sets cname = class_name before the else at :4138 is reached. Both kinds are enumerated separately.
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
print("P5333_META %d input-family scalar slots carry a width `meta` (of %d methods across %d classes); %d object argument slots and %d object return slots carry meta=required:" % (
    len(meta_rows), sum(len(classes[c].get("methods", [])) for c in FAMILY), len(FAMILY), len(required_rows), len(required_ret_rows)))
meta_kinds = {}
width_diff_slots = 0
width_same_slots = 0
ARITY = {(cls, m["name"]): len(m.get("arguments", [])) for cls in FAMILY for m in classes[cls].get("methods", [])}
for cls, engine, slot, dtype, meta, member, cs_method, argname in meta_rows:
    want = META_CS[meta]
    measured = face_method(cls, cs_method, ARITY[(cls, engine)])
    if argname is None:
        got = measured["returnType"]
    else:
        # C# parameter names are snake_to_camel_case of the engine's snake_case (BG:4142); `event` is escaped to
        # @event in source but the metadata name is the unescaped identifier.
        want_name = snake_to_camel(argname)
        hits = [p for p in measured["parameters"] if p["name"] == want_name]
        assert len(hits) == 1, (cls, engine, argname, [p["name"] for p in measured["parameters"]])
        got = hits[0]["type"]
    assert got == want, (cls, engine, slot, meta, got, want)
    kt = declaration(cls, member)
    assert META_KOTLIN[dtype] in kt, (cls, member, dtype, kt)
    meta_kinds[(dtype, meta, want, META_KOTLIN[dtype])] = meta_kinds.get((dtype, meta, want, META_KOTLIN[dtype]), 0) + 1
for (dtype, meta, cs, kt), n in sorted(meta_kinds.items()):
    # Compare WIDTHS, not spellings: C# `long` and Kotlin `Long` are the same 64-bit integer, so a string
    # comparison would report a difference where there is none (char32 and int64 both land on long/Long).
    width = {"sbyte": "int8", "byte": "uint8", "short": "int16", "ushort": "uint16", "int": "int32", "uint": "uint32",
             "long": "int64", "ulong": "uint64", "char": "char16", "float": "real32", "double": "real64",
             "Long": "int64", "Int": "int32", "Double": "real64", "Float": "real32"}
    differs = width[cs] != width[kt]
    print("P5333_META_KIND dump=%s meta=%s -> csharp[measured]=%s (%s) kotlin=%s (%s) slots=%d%s" % (
        dtype, meta, cs, width[cs], kt, width[kt], n, "  <-- WIDTH DIFFERENCE" if differs else "  (same width, different spelling)"))
    if differs:
        width_diff_slots += n
    else:
        width_same_slots += n
print("P5333_META_WIDTH_TOTAL %d of the %d scalar slots differ in width between the two languages; %d carry the same width under a different spelling. The differing slots are enumerated by kind above, not just counted." % (
    width_diff_slots, len(meta_rows), width_same_slots))
for cls, engine, argname, dtype, member, cs_method in required_rows:
    measured = face_method(cls, cs_method, ARITY[(cls, engine)])
    hits = [p for p in measured["parameters"] if p["name"] == snake_to_camel(argname)]
    assert len(hits) == 1, (cls, engine, argname)
    assert hits[0]["type"] == "Godot." + dtype, (cls, engine, argname, hits[0]["type"], dtype)
    assert hits[0]["optional"] is False and hits[0]["hasDefault"] is False, (cls, engine, argname, hits[0])
    kt = declaration(cls, member)
    assert ("%s: %s" % (camel(argname), dtype)) in kt, (cls, member, argname, kt)
    print("P5333_META_REQUIRED %s.%s arg %s dump=%s meta=required -> csharp[measured]=%s (non-optional, no default) kotlin=%s: %s" % (
        cls, engine, argname, dtype, hits[0]["type"], camel(argname), dtype))
print("P5333_META_REQUIRED_NOTE meta=required is METADATA_OBJECT_IS_REQUIRED (core/variant/type_info.h:54, dumped at core/extension/extension_api_dump.cpp:92 argmeta[13]); C# takes the object branch at %s:4124-4125 so the marker never reaches _get_type_name_from_meta, and the parameter stays non-optional with no default. Kotlin declares the same non-nullable object type. No width difference here — the two kinds must not be conflated." % BG)
for cls, engine, dtype, member, cs_method in required_ret_rows:
    measured = face_method(cls, cs_method, ARITY[(cls, engine)])
    assert measured["returnType"] == "Godot." + dtype, (cls, engine, measured["returnType"], dtype)
    kt = declaration(cls, member)
    print("P5333_META_REQUIRED_RETURN %s.%s dump=%s meta=required -> csharp[measured]=%s (non-nullable) kotlin=%s" % (
        cls, engine, dtype, measured["returnType"], kt))
    assert kt.endswith(": %s? =" % dtype), (cls, member, kt)
print("P5333_REQUIRED_RETURN_DIFFERENCE the engine marks InputEvent.xformed_by's answer METADATA_OBJECT_IS_REQUIRED, and C# honours it with a non-nullable Godot.InputEvent return; the Kotlin declaration for this same member is InputEvent?, so a Kotlin caller must null-check a value the engine promises is never null. Denominator: this is the ONLY required-return slot among the %d methods of the %d input-family classes (enumerated above); whether the Kotlin generator honours the marker elsewhere in the API was NOT surveyed in this slice. The difference is a Kotlin-side nullability widening on this member, not an engine difference." % (sum(len(classes[c].get("methods", [])) for c in FAMILY), len(FAMILY)))
print("P5333_META_DIFFERENCE C# honours the engine's per-slot width metadata (int32 -> int, float -> float, %s:3697-3757 applied at :4110/:4139/:4290); Kotlin widens every int to Long and every float to Double (godot-api.gradle.kts:260-266). A float answer therefore loses precision in C# at the boundary and keeps it in Kotlin — the INPUT_WIDTH cell measures the same engine value through both using float-exact values." % BG)
# The property side: a property's C# type comes from its getter, which carries the same metadata.
for cls, prop, kt_prop in (("Input", "MouseMode", "mouseMode"),):
    measured = face_prop(cls, prop)
    print("P5333_META_PROPERTY %s.%s csharp[measured]=static %s %s kotlin=%s" % (cls, prop, measured["type"], prop, declaration(cls, kt_prop)))

# --- 3c. compatibility overloads: C# keeps a hidden old-signature overload, Kotlin keeps one declaration ---------
# The dump records hash_compatibility per method. ClassDB lists EVERY compat bind (core/object/class_db.cpp:977-984)
# and the C# generator holds them aside (BG:4203-4218, is_hidden=true) then adds only those whose signature does not
# conflict (BG:4236-4242 -> :5163-5193: same argument count AND same per-position types => dropped). Compat methods
# never receive default arguments (BG:2953). The Kotlin generator emits one declaration with Kotlin defaults.
COMPAT = [(cls, m["name"], m["hash"], m["hash_compatibility"], camel(m["name"]), snake_to_pascal(m["name"]))
          for cls in FAMILY for m in classes[cls].get("methods", []) if m.get("hash_compatibility")]
print("P5333_COMPAT %d input-family methods carry hash_compatibility in the dump:" % len(COMPAT))
extra_overloads = []
for cls, engine, h, compat_hashes, member, cs_method in COMPAT:
    overloads = face_overloads(cls, cs_method)
    kt_decls = re.findall(r"^    fun %s\([^\n]*$" % member, (GEN / ("engine-%s.kt" % cls.lower())).read_text(encoding="utf-8"), re.M)
    assert len(kt_decls) == 1, (cls, member, len(kt_decls))
    current = face_method(cls, cs_method, ARITY[(cls, engine)])
    others = [m for m in overloads if m is not current]
    for o in others:
        extra_overloads.append((cls, cs_method, o))
        assert not any(p["hasDefault"] for p in o["parameters"]), (cls, cs_method, o)
    print("P5333_COMPAT %s.%s hash=%d compat=%s -> csharp[measured] overloads=%d kotlin declarations=%d" % (
        cls, engine, h, compat_hashes, len(overloads), len(kt_decls)))
    print("P5333_COMPAT   current: public %s" % face_sig(current))
    for o in others:
        print("P5333_COMPAT   compat[measured]: public %s  (no default arguments, BG:2953; is_hidden, BG:4216)" % face_sig(o))
    print("P5333_COMPAT   kotlin: %s" % kt_decls[0].strip())
assert len(extra_overloads) == 1, [(c, n) for c, n, _ in extra_overloads]
assert (extra_overloads[0][0], extra_overloads[0][1]) == ("Input", "VibrateHandheld"), extra_overloads[0][:2]
print("P5333_COMPAT_TOTAL %d of the %d compat-carrying methods produce an extra C# overload; the other %d produce none. ClassDB lists every compat bind and the only drop rules on that path are the blacklist (BG:5196-5200, Object.to_string/_to_string/_init only — none of these %d names) and the pointer filter (BG:4027-4031 — none takes a pointer), so the conflict rule at BG:5168-5193 is what fired: those compat signatures have the same arity and per-position types as the current one. The compat MethodInfo itself was NOT read (that needs an engine run); the per-method cause is derived from the cited rule plus the measured absence, not measured directly." % (
    len(extra_overloads), len(COMPAT), len(COMPAT) - len(extra_overloads), len(COMPAT)))
print("P5333_COMPAT_DIFFERENCE C# exposes TWO VibrateHandheld overloads — VibrateHandheld(int durationMs, float amplitude = …) and the hidden compat VibrateHandheld(int durationMs) with no default — while Kotlin exposes ONE, vibrateHandheld(durationMs: Long = 500L, amplitude: Double = -1.0). A one-argument call site compiles in both languages, but by different mechanisms: C# has two applicable overloads, Kotlin fills the default. WHICH C# overload binds for a one-argument call was NOT measured (that needs a compile against the assembly), so no claim is made about it; the cell calls the two-argument form explicitly so both sides exercise the same engine hash.")

# --- 3d. nullable value-type defaults: C# renders Nullable<T> = null, Kotlin a real value default ----------------
# A math-struct default argument makes C# use ArgumentInterface::NULLABLE_VAL (BG:4539-4572) and render the
# parameter as Nullable<T> with `= null` (BG:2935-2945), because a C# default must be a compile-time constant.
# Kotlin has no such restriction and emits the actual value (godot-api.gradle.kts callExpression).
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
print("P5333_NULLABLE_DEFAULT %d input-family parameters are rendered Nullable<T> in C#:" % len(nullable_rows))
for cls, engine, member, p in nullable_rows:
    kt = declaration(cls, member)
    inner = p["type"][len("System.Nullable<"):-1]
    assert p["hasDefault"] and p["optional"], (cls, engine, p)
    assert ("%s: %s = " % (p["name"], inner.replace("Godot.", "godot.scripting."))) in kt, (cls, member, p["name"], inner, kt)
    print("P5333_NULLABLE_DEFAULT %s.%s arg %s csharp[measured]=%s %s = null kotlin=%s" % (
        cls, engine, p["name"], p["type"], p["name"], kt))
print("P5333_NULLABLE_DEFAULT_DIFFERENCE C# cannot put `new Vector2(0, 0)` in a default-argument position (it is not a compile-time constant), so a defaulted math-struct parameter becomes Nullable<T> = null and the icall substitutes the engine default; Kotlin emits the value itself. Both call sites omit the argument and get the same engine answer, but the C# signature carries a nullable wrapper the Kotlin signature does not — measured, not inferred (%s:4539-4572, :2935-2945)." % BG)

# --- 4. the enum / bitfield surface ----------------------------------------------------------------------------
# Both naming rules are ported from their cited sources so every constant is ENUMERATED, not just counted.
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


def csharp_constants(values):
    """Port of bindings_generator.cpp:1457-1525 (_determine_enum_prefix + _apply_prefix_to_enum_constants)."""
    names = [v["name"] for v in values]
    front = names[0].split("_")
    candidate = len(front) - 1
    if candidate == 0:
        return {snake_to_pascal(v["name"]): v["value"] for v in values}
    for n in names:
        parts = n.split("_")
        i = 0
        while i < candidate and i < len(parts):
            if front[i] != parts[i]:
                break
            i += 1
        candidate = i
        if candidate == 0:
            return {snake_to_pascal(v["name"]): v["value"] for v in values}
    out = {}
    for v in values:
        parts = v["name"].split("_")
        length = candidate
        if len(parts) <= length:
            out.setdefault(snake_to_pascal(v["name"]), v["value"])
            continue
        if parts[length][0].isdigit():
            length -= 1
            while length > 0 and parts[length][0].isdigit():
                length -= 1
        out.setdefault(snake_to_pascal("_".join(parts[length:])), v["value"])
    return out


ENUMS = [
    ("Key", "global", 193, False), ("KeyLocation", "global", 3, False),
    ("KeyModifierMask", "global", 9, True),
    ("MouseButton", "global", 10, False), ("MouseButtonMask", "global", 5, True),
    ("JoyButton", "global", 29, False), ("JoyAxis", "global", 9, False),
    ("MIDIMessage", "global", 19, False),
    ("MouseMode", "Input", 6, False), ("CursorShape", "Input", 17, False),
]
# The denominator is DERIVED, not hand-picked: every enum::/bitfield:: type reachable from the family's own
# method returns, method arguments and property getters, plus every enum the family classes declare.
reachable = {}


def note_enum(dtype, src):
    m = re.fullmatch(r"(?:enum|bitfield)::([A-Za-z0-9_]+)", dtype or "")
    if m:
        reachable.setdefault(m.group(1), set()).add(src)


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
        reachable.setdefault(e["name"], set()).add("%s nested enum" % cls)
assert set(reachable) == {n for n, _, _, _ in ENUMS}, (sorted(set(reachable) - {n for n, _, _, _ in ENUMS}),
                                                      sorted({n for n, _, _, _ in ENUMS} - set(reachable)))
print("P5333_ENUM_DENOMINATOR %d enums are reachable from the %d input-family classes' own signatures (method returns, method arguments, property getters) and nested declarations; the census below covers exactly that set, each with its first witness:" % (len(reachable), len(FAMILY)))
for name, _, _, _ in ENUMS:
    print("P5333_ENUM_WITNESS %s <- %s" % (name, sorted(reachable[name])[0]))
gen_enums = (GEN / "engine-global-enums.kt").read_text(encoding="utf-8")
input_text = (GEN / "engine-input.kt").read_text(encoding="utf-8")
print("P5333_ENUMS %d enums reach the input cells:" % len(ENUMS))
enum_diffs = {}
enum_renames = []
for name, where, count, bitfield in ENUMS:
    mf = fe[name]
    assert mf["underlying"] == "long", (name, mf["underlying"])
    assert mf["flags"] == bitfield, (name, mf["flags"], bitfield)
    assert mf["nested"] == (where != "global"), (name, mf["nested"])
    if mf["renamed"]:
        enum_renames.append((name, mf["measuredName"]))
    short = mf["qualified"][len("Godot."):] if mf["qualified"].startswith("Godot.") else mf["qualified"]
    if where == "global":
        e = globals_[name]
        assert len(e["values"]) == count and bool(e.get("is_bitfield")) == bitfield, (name, len(e["values"]), e.get("is_bitfield"))
        body = gen_enums
        csharp = ("[System.Flags] " if bitfield else "") + "public enum %s : long" % short
        cite = "%s:1653/:1717-1719 (top-level in namespace Godot), [Flags] at :1711-1713, members at :1737-1741" % BG
    else:
        e = next(x for x in classes[where]["enums"] if x["name"] == name)
        assert len(e["values"]) == count, (name, len(e["values"]))
        body = input_text
        csharp = ("[System.Flags] " if bitfield else "") + "public enum %s : long" % short
        cite = "%s:2250-2259 nested, proxy_name = itype.proxy_name + \".\" + enum at :4396-4398" % BG
        if mf["suffixApplied"]:
            cite += "; the name takes the Enum suffix because it collides with the PascalCase property %s.%s (:4351-4357)" % (where, name)
    indent = "" if where == "global" else "    "
    m = re.search(r"^%svalue class %s\(val value: Long\) \{\n(.*?)^%s\}" % (indent, name, indent), body, re.S | re.M)
    assert m, name
    emitted = re.findall(r"val ([A-Z0-9_]+) = %s\((-?\d+)L\)" % name, m.group(1))
    assert len(emitted) == count, (name, len(emitted), count)
    want_k = kotlin_constants(e["values"])
    assert [c[0] for c in emitted] == list(want_k), (name, [c[0] for c in emitted][:5], list(want_k)[:5])
    assert [int(c[1]) for c in emitted] == [v["value"] for v in e["values"]], name
    want_c = csharp_constants(e["values"])
    assert len(want_c) == count, (name, len(want_c), count)
    assert list(want_c.values()) == [v["value"] for v in e["values"]], name
    # Third path: the shipped assembly's own Constant table. The port above is a prediction; this is the measurement.
    measured_names = [c["name"] for c in mf["constants"]]
    measured_values = [c["value"] for c in mf["constants"]]
    assert all(c["literal"] for c in mf["constants"]), name
    assert measured_values == [v["value"] for v in e["values"]], (name, measured_values[:5])
    assert measured_names == list(want_c), (name, [(a, b) for a, b in zip(measured_names, want_c) if a != b][:5])
    diffs = [(k, c) for k, c in zip(want_k, want_c) if k != c]
    enum_diffs[name] = diffs
    ops = [op for op in ("infix fun or(", "infix fun and(", "operator fun contains(") if op in m.group(1)]
    print("P5333_ENUM %s (%s) values=%d bitfield=%s kotlin=value class + %d companion constants%s" % (name, where, count, bitfield, len(emitted), (" + " + "/".join(o.split("(")[0].split()[-1] for o in ops)) if ops else ""))
    print("P5333_ENUM   csharp[measured]: %s  [%s]" % (csharp, cite))
    print("P5333_ENUM   naming differences=%d of %d%s" % (len(diffs), count, (": " + ", ".join("%s->%s" % d for d in diffs[:6]) + (" …" if len(diffs) > 6 else "")) if diffs else ""))
# The digit rule, enumerated rather than assumed: both sides keep a prefix when stripping would leave a digit.
assert ("KEY_0", "Key0") in enum_diffs["Key"], enum_diffs["Key"][:5]
assert enum_diffs["MouseButtonMask"] == [("LEFT", "Left"), ("RIGHT", "Right"), ("MIDDLE", "Middle"),
                                         ("MB_XBUTTON1", "MbXbutton1"), ("MB_XBUTTON2", "MbXbutton2")], enum_diffs["MouseButtonMask"]
assert enum_diffs["MouseMode"] == [("VISIBLE", "Visible"), ("HIDDEN", "Hidden"), ("CAPTURED", "Captured"),
                                   ("CONFINED", "Confined"), ("CONFINED_HIDDEN", "ConfinedHidden"), ("MAX", "Max")], enum_diffs["MouseMode"]
print("P5333_ENUM_DIFFERENCE Kotlin keeps UPPER_SNAKE and drops the shared prefix unless that would leave a non-identifier (engine KEY_A -> Kotlin Key.A, engine MOUSE_BUTTON_MASK_LEFT -> Kotlin MouseButtonMask.LEFT, engine KEY_0 stays KEY_0 because stripping would leave a digit, godot-api.gradle.kts:585); C# PascalCases the same engine name and shortens the prefix by one word for a digit (KEY_A -> Key.A, KEY_0 -> Key.Key0, %s:1504-1512 + naming_utils.cpp:196-240). A bitfield is a Kotlin value class with infix or/and + operator contains vs a C# [System.Flags] enum with | & HasFlag. Both carry the same engine integer." % BG)
print("P5333_ENUM_TOTALS constants=%d naming_differences=%d" % (sum(c for _, _, c, _ in ENUMS), sum(len(v) for v in enum_diffs.values())))
# The INPUT_ENUM cell names eight constants in three spellings (engine, Kotlin, C#). All three are measured here
# rather than typed into the cell text: the engine integer comes from the pinned dump, the Kotlin spelling from the
# emitted bytes, the C# spelling from the shipped assembly's own Constant table.
cell_constants = [
    ("Key", "KEY_0", "KEY_0", "Key0"),
    ("MouseButtonMask", "MOUSE_BUTTON_MASK_LEFT", "LEFT", "Left"),
    ("MouseButtonMask", "MOUSE_BUTTON_MASK_RIGHT", "RIGHT", "Right"),
    ("KeyModifierMask", "KEY_MASK_SHIFT", "MASK_SHIFT", "MaskShift"),
    ("KeyModifierMask", "KEY_MASK_CTRL", "MASK_CTRL", "MaskCtrl"),
    ("JoyButton", "JOY_BUTTON_INVALID", "INVALID", "Invalid"),
    ("JoyAxis", "JOY_AXIS_INVALID", "INVALID", "Invalid"),
    ("MIDIMessage", "MIDI_MESSAGE_NOTE_ON", "NOTE_ON", "NoteOn"),
]
for enum_name, engine_name, kt_name, cs_name in cell_constants:
    value = next(x["value"] for x in globals_[enum_name]["values"] if x["name"] == engine_name)
    needle = "val %s = %s(%dL)" % (kt_name, enum_name, value)
    assert needle in gen_enums, needle
    measured = next(c for c in fe[enum_name]["constants"] if c["name"] == cs_name)
    assert measured["value"] == value, (enum_name, cs_name, measured["value"], value)
print("P5333_ENUM_CELL_SPELLINGS %d constants named by the INPUT_ENUM cell, each measured in all three spellings (engine -> Kotlin emitted bytes -> C# assembly): %s" % (len(cell_constants), ", ".join("%s -> %s.%s -> %s.%s" % (e, n, k, fe[n]["measuredName"], c) for n, e, k, c in cell_constants)))
assert enum_renames == [("MIDIMessage", "MidiMessage")], enum_renames
print("P5333_ENUM_RENAME %d of the %d measured enum TYPES carry a different C# name: %s — the same pascal_to_pascal_case acronym rule that renames the class InputEventMIDI (naming_utils.cpp:145-190). Kotlin keeps the engine spelling MIDIMessage (engine-global-enums.kt:415)." % (len(enum_renames), len(ENUMS), ", ".join("%s -> %s" % r for r in enum_renames)))
midi_prop = next(p for p in face["classes"] if p["requested"] == "InputEventMIDI")["properties"]
midi_message = next(p for p in midi_prop if p["name"] == "Message")
midi_dump = next(p for p in classes["InputEventMIDI"]["properties"] if p["name"] == "message")
assert midi_dump["type"] == "int" and midi_message["type"] == "Godot.MidiMessage", (midi_dump["type"], midi_message["type"])
assert "var message: MIDIMessage" in (GEN / "engine-inputeventmidi.kt").read_text(encoding="utf-8")
print("P5333_ENUM_PROPERTY InputEventMIDI.message dump declaration type=%s but its getter answers enum::MIDIMessage; BOTH languages resolve the property through the getter (the P5-299 rule): csharp[measured]=%s %s kotlin=var message: MIDIMessage. The declaration type would have given int on both sides." % (midi_dump["type"], midi_message["type"], midi_message["name"]))
assert fe["MouseMode"]["qualified"] == "Godot.Input.MouseModeEnum" and fe["MouseMode"]["suffixApplied"]
assert fe["CursorShape"]["qualified"] == "Godot.Input.CursorShape" and not fe["CursorShape"]["suffixApplied"]
print("P5333_ENUM_NAME_DIFFERENCE the enum TYPE name differs too: Kotlin nests `Input.MouseMode`, C# names it `Input.MouseModeEnum` because the PascalCase property Input.MouseMode already occupies that name (%s:4351-4357). Input.CursorShape has no such collision and keeps its name on both sides. The other declaration of the same engine enum, Godot.DisplayServer.MouseMode, is a separate type with the same six values." % BG)
for r in face["relatedEnumDeclarations"]:
    print("P5333_ENUM_RELATED %s isEnum=%s constants=%d" % (r["qualified"], r["isEnum"], r["constantCount"]))

# --- 4b. class names, base chains and constructors --------------------------------------------------------------
renamed = [(c["requested"], c["name"]) for c in face["classes"] if c["renamed"]]
assert renamed == [("InputEventMIDI", "InputEventMidi")], renamed
print("P5333_CLASS_RENAME %d of %d measured classes carry a different C# name: %s" % (len(renamed), len(face["classes"]), ", ".join("%s -> %s" % r for r in renamed)))
print("P5333_CLASS_RENAME   cause: pascal_to_pascal_case lowercases an acronym longer than two letters (naming_utils.cpp:145-190, _split_pascal_case :102-143); Kotlin keeps the engine's own spelling InputEventMIDI (engine-inputeventmidi.kt)")
non_instantiable = []
for cls in FAMILY:
    c = fc[cls]
    d = classes[cls]
    base = d.get("inherits", "")
    if cls in ("Input", "InputMap"):
        # A C# singleton is a static class: it has NO base type at all (%s:2194 excludes singletons).
        assert c["static"] and c["baseType"] == "System.Object", (cls, c["static"], c["baseType"])
    else:
        want_base = "Godot." + ("GodotObject" if base == "Object" else base) if base else ""
        assert c["baseType"] == want_base, (cls, c["baseType"], want_base)
    instantiable = bool(d.get("is_instantiable"))
    public_ctor = [x for x in c["ctors"] if x["public"] and x["parameterCount"] == 0]
    if cls in ("Input", "InputMap"):
        # A static class has NO constructors at all, so the dump's is_instantiable flag does not apply: C# cannot
        # construct Godot.Input, and Kotlin's `object Input` is a singleton instance rather than a constructible class.
        assert c["ctors"] == [], (cls, c["ctors"])
        print("P5333_CLASS_CTOR %s dump is_instantiable=%s but the C# class is static and declares %d constructors; Kotlin emits `object %s` (one shared instance), not a class with a constructor" % (
            cls, instantiable, len(c["ctors"]), cls))
    else:
        assert bool(public_ctor) == instantiable, (cls, instantiable, c["ctors"])
        if not instantiable:
            non_instantiable.append(cls)
    kt_head = re.search(r"^(?:object|open class|class) %s(?: : ([A-Za-z0-9_]+))?" % cls,
                        (GEN / ("engine-%s.kt" % cls.lower())).read_text(encoding="utf-8"), re.M)
    assert kt_head, cls
    print("P5333_CLASS %s kotlin=%s csharp=%s base=%s instantiable=%s publicParameterlessCtor=%s" % (
        cls, kt_head.group(0), c["qualified"], c["baseType"], instantiable, bool(public_ctor)))
# Kotlin's wrap(id) + asXOrNull() surface is emitted for EVERY class, instantiable or not: measure it per class
# rather than claiming it is the non-instantiable substitute.
stats_text = (GEN / "engine-api-stats.kt").read_text(encoding="utf-8")
wrap_classes = []
for cls in FAMILY:
    if cls in ("Input", "InputMap"):
        continue
    kt = (GEN / ("engine-%s.kt" % cls.lower())).read_text(encoding="utf-8")
    assert ("fun wrap(id: Long): %s = %s().also { it.instanceId = id }" % (cls, cls)) in kt, cls
    assert ("fun GodotObject.as%sOrNull(): %s? =" % (cls, cls)) in stats_text, cls
    wrap_classes.append(cls)
# The dump's is_instantiable is parsed into ApiClass but has no reader anywhere in the generator, so Kotlin's
# class declaration stays openly constructible where C# emits an internal constructor.
gen_text = (ROOT / "binding/godot-api.gradle.kts").read_text(encoding="utf-8")
assert gen_text.count("isInstantiable") == 1, gen_text.count("isInstantiable")
assert "    val isInstantiable: Boolean," in gen_text
assert 'json["is_instantiable"] == true,' in gen_text
print("P5333_KOTLIN_WRAP %d of the %d non-singleton input classes each emit BOTH `companion object { fun wrap(id: Long) }` and `fun GodotObject.as<Cls>OrNull(): <Cls>?` (engine-api-stats.kt), regardless of the dump's is_instantiable" % (len(wrap_classes), len(FAMILY) - 2))
print("P5333_KOTLIN_INSTANTIABLE ApiClass.isInstantiable is declared at godot-api.gradle.kts:526 and populated positionally at :685 from json[\"is_instantiable\"], and the identifier occurs %d time(s) in the whole generator — its declaration only, so it has ZERO readers. The flag therefore does not gate the emitted Kotlin class head." % gen_text.count("isInstantiable"))
print("P5333_CLASS_DIFFERENCE an instantiable event class gets a public parameterless C# constructor (%s:2355-2362) so `new InputEventKey()` is legal; a non-instantiable one gets an internal constructor (:2365) so `new InputEvent()` does not compile from user code. Kotlin draws no such line: all %d non-singleton classes are emitted as an openly constructible `open class <Cls> : <Base>()` with wrap(id) and as<Cls>OrNull() alongside, because isInstantiable has no reader in the generator (measured above). The %d non-instantiable classes in this family, enumerated: %s — for these the C# side refuses a construction the Kotlin side accepts." % (BG, len(wrap_classes), len(non_instantiable), ", ".join(non_instantiable)))

# --- 5. the input virtuals -------------------------------------------------------------------------------------
VIRTUALS = [
    ("Node", "_input", "_Input", "scene/main/node.h:441-444 GDVIRTUAL1(_input, RequiredParam<InputEvent>)"),
    ("Node", "_unhandled_input", "_UnhandledInput", "scene/main/node.h GDVIRTUAL1(_unhandled_input, …)"),
    ("Node", "_unhandled_key_input", "_UnhandledKeyInput", "scene/main/node.h GDVIRTUAL1(_unhandled_key_input, …)"),
    ("Node", "_shortcut_input", "_ShortcutInput", "scene/main/node.h GDVIRTUAL1(_shortcut_input, …)"),
    ("Control", "_gui_input", "_GuiInput", "scene/gui/control.h:501 GDVIRTUAL1(_gui_input, RequiredParam<InputEvent>)"),
]
node_h = (PEER / "scene/main/node.h").read_text(encoding="utf-8")
control_h = (PEER / "scene/gui/control.h").read_text(encoding="utf-8")
print("P5333_VIRTUALS %d input virtuals:" % len(VIRTUALS))
for owner, kotlin, csharp, cite in VIRTUALS:
    header = node_h if owner == "Node" else control_h
    assert ("GDVIRTUAL1(%s," % kotlin) in header, (owner, kotlin)
    measured = face_method(owner, csharp)
    assert measured["virtual"] and measured["public"] and not measured["abstract"] and not measured["static"], measured
    assert measured["returnType"] == "void", measured
    assert [p["type"] for p in measured["parameters"]] == ["Godot.InputEvent"], measured
    assert [p["name"] for p in measured["parameters"]] == ["event"], measured
    print("P5333_VIRTUAL %s.%s -> kotlin fun %s(event: InputEvent) / csharp[measured] public virtual %s  [%s; %s:4040-4043 METHOD_FLAG_VIRTUAL, :3082/:3090-3091 public virtual, naming_utils.cpp:225-227 keeps the leading underscore, string_utils.cpp:142-144 escapes the C# keyword `event` in source only — the metadata name stays `event`]" % (owner, kotlin, kotlin, face_sig(measured), cite, BG))
node_cpp = (PEER / "scene/main/node.cpp").read_text(encoding="utf-8")
ready_block = node_cpp[node_cpp.index("case NOTIFICATION_READY: {"):]
for virtual in ("_input", "_shortcut_input", "_unhandled_input", "_unhandled_key_input"):
    assert ("GDVIRTUAL_IS_OVERRIDDEN(%s)" % virtual) in ready_block[:900], virtual
print("P5333_VIRTUAL_PROCESSING the input-processing flags are turned on by the ENGINE, not by either language binding: scene/main/node.cpp:255-270 `case NOTIFICATION_READY` calls set_process_input/set_process_shortcut_input/set_process_unhandled_input/set_process_unhandled_key_input(true) under GDVIRTUAL_IS_OVERRIDDEN(<virtual>). Both languages reach the same gate through their script instance's virtual table; lifecycle_probe.gd:65-66 witnesses the four flags on a Kotlin store.")
print("P5333_VIRTUAL_DIFFERENCE the only declaration difference is that C# needs `override` on a generated `public virtual` base and escapes the parameter to @event in source, while Kotlin declares a plain `fun _input(event: InputEvent)`; the processing turn-on itself is shared engine behaviour (measured above), not a Kotlin-side mechanism.")

# --- 6. the singleton / static-call shape ----------------------------------------------------------------------
singletons = (ROOT / "binding/godot-api.gradle.kts").read_text(encoding="utf-8")
m = re.search(r"val apiSingletons = setOf\((.*?)\n\)", singletons, re.S)
assert m and '"Input"' in m.group(1) and '"InputMap"' in m.group(1)
assert "object Input : GodotObject()" in input_text
assert 'init { instanceId = NodeAccess.singletonId("Input") }' in input_text
assert "object InputMap : GodotObject()" in (GEN / "engine-inputmap.kt").read_text(encoding="utf-8")
print("P5333_SINGLETON_SHAPE kotlin: object Input / object InputMap, instanceId = NodeAccess.singletonId(name) (godot-api.gradle.kts:915-933, :1986-1992)")
for cls in ("Input", "InputMap"):
    c = fc[cls]
    assert c["static"] and c["baseType"] == "System.Object" and not c["ctors"], (cls, c["static"], c["baseType"], c["ctors"])
    assert all(m["static"] for m in c["methods"]), cls
    # The only non-public members are the signal trampolines: BG:3237 emits `private static void <Signal>Trampoline`.
    nonpublic = [m["name"] for m in c["methods"] if not m["public"]]
    assert all(n.endswith("Trampoline") for n in nonpublic), (cls, nonpublic)
    assert all(p["static"] for p in c["properties"]), cls
    singleton = face_prop(cls, "Singleton")
    assert singleton["type"] == "Godot.%sInstance" % cls and singleton["setter"] == "", singleton
    print("P5333_SINGLETON_MEASURED %s: static=%s base=%s methods=%d (all static; %d public, %d private signal trampoline) properties=%d (all static) Singleton: %s { get=%s }" % (
        cls, c["static"], c["baseType"], len(c["methods"]), len(c["methods"]) - len(nonpublic), len(nonpublic),
        len(c["properties"]), singleton["type"], singleton["getter"]))
    signals = [m["name"][4:] for m in c["methods"] if m["name"].startswith("add_")]
    for s in signals:
        assert any(m["name"] == "remove_" + s for m in c["methods"]), (cls, s)
        dump_signal = next(x for x in classes[cls].get("signals", []) if snake_to_pascal(x["name"]) == s)
        nargs = len(dump_signal.get("arguments", []))
        # BG:3204-3209: a parameterless signal uses System.Action and emits NO delegate and NO trampoline;
        # only a signal with arguments gets <Name>EventHandler (:3225) and <Name>Trampoline (:3237).
        has_trampoline = any(m["name"] == s + "Trampoline" for m in c["methods"])
        assert has_trampoline == (nargs > 0), (cls, s, nargs, has_trampoline)
        print("P5333_SINGLETON_SIGNAL %s.%s arguments=%d csharp[measured] add_%s/remove_%s trampoline=%s (%s:3204-3209 parameterless -> System.Action, no delegate/trampoline; :3225 delegate, :3237 private static trampoline)" % (
            cls, s, nargs, s, s, has_trampoline, BG))
    kt_text = (GEN / ("engine-%s.kt" % cls.lower())).read_text(encoding="utf-8")
    print("P5333_SINGLETON_SIGNAL_KOTLIN %s emitted file mentions the signal name %d time(s); the Kotlin singleton exposes methods and properties only — no event/delegate surface is generated for engine signals" % (
        cls, sum(kt_text.count(camel(s)) for s in signals)))
print("P5333_SINGLETON_SHAPE csharp[measured]: public static partial class Input / InputMap (%s:2182-2184), no base class (:2194), static methods (:3082/:3088-3089) whose icall passes the singleton pointer internally (:3039-3043), static properties (:2775/:2781-2783) typed via the getter (:2785-2789), nested enums kept (:2250-2259), plus a public InputInstance/InputMapInstance (:4443-4453) and a lazy `Singleton` accessor (:2316-2334, suffix :90)" % BG)
print("P5333_SINGLETON_CALL both languages call Input.IsActionPressed(\"x\") / InputMap.HasAction(\"x\") as a plain static call; C# does not need the Singleton accessor at the call site")
print("P5333_SINGLETON_DIFFERENCE Kotlin's `object Input : GodotObject()` is a real instance carrying instanceId, so it can be passed where a GodotObject is expected and its id compared with GDScript's Input singleton; C#'s static Input has no instance at all and exposes the engine object only through the separate InputInstance type via Input.Singleton. The INPUT_SINGLETON cell measures the Kotlin id against the id GDScript reads, and the C# side against Input.Singleton.GetInstanceId().")

# --- 7. the selected headless-triggerable cells ----------------------------------------------------------------
def enum_value(enum_name, constant):
    """The engine's own integer for a constant, read from the pinned dump — never a hardcoded guess."""
    where = next(w for n, w, _, _ in ENUMS if n == enum_name)
    e = globals_[enum_name] if where == "global" else next(x for x in classes[where]["enums"] if x["name"] == enum_name)
    return next(v["value"] for v in e["values"] if v["name"] == constant)


CELLS = [
    ("INPUT_BEGIN", "the engine version witness, printed by the driver itself"),
    ("INPUT_SINGLETON", "Input/InputMap typed entry points hold the engine's own instance ids (handed IN from GDScript); InputMap.hasAction(\"ui_accept\") agrees with GDScript; a static property round-trips (useAccumulatedInput) and is restored"),
    ("INPUT_KEY", "construct InputEventKey, write keycode/physicalKeycode/unicode/echo/location/pressed, read every one back, asText()/asTextKeycode()/asTextPhysicalKeycode()/asTextLocation()/getKeycodeWithModifiers(); the GDScript twin's own as_text() is handed IN as the expected string"),
    ("INPUT_MODIFIERS", "InputEventWithModifiers shift/ctrl/alt/meta round-trip, getModifiersMask() (KeyModifierMask bitfield) and isCommandOrControlPressed(); the mask integer is handed IN from the GDScript twin"),
    ("INPUT_MOUSE", "InputEventMouseButton buttonIndex (MouseButton enum) / position / globalPosition / buttonMask (MouseButtonMask bitfield) / doubleClick / factor; InputEventMouseMotion relative / velocity / screenRelative; isMatch() and accumulate() against the GDScript twin's own answers"),
    ("INPUT_JOYPAD", "InputEventJoypadButton/Motion construction and round-trip; Input.getConnectedJoypads() (typed List<Long> vs the measured Array<int>), isJoyKnown(0), getJoyAxis(0, JoyAxis.LEFT_X), getJoyName(0), getJoyInfo(0) — headless has no pad, so the empty/zero answers are the measurement"),
    ("INPUT_ACTION_MAP", "InputMap.addAction / actionAddEvent / actionHasEvent / actionGetEvents (owned List<InputEvent?> vs Array<InputEvent>) / actionSetDeadzone / actionGetDeadzone / getActionDescription / eventIsAction / actionEraseEvent / actionEraseEvents / eraseAction / getActions (erased List<Any?> vs Array<StringName>)"),
    ("INPUT_ACTION_STATE", "Input.actionPress / actionRelease and isActionPressed / isActionJustPressed / isActionJustReleased / getActionStrength / getActionRawStrength / getAxis / getVector / isAnythingPressed / isKeyPressed / isPhysicalKeyPressed / isMouseButtonPressed, each witnessed against GDScript's own read of the same engine state"),
    ("INPUT_ENUM", "the ten enums' engine integers and the bitfield algebra, each named engine -> Kotlin -> C#: KEY_0 -> Key.KEY_0 -> Key.Key0 carries %d; MOUSE_BUTTON_MASK_LEFT|MOUSE_BUTTON_MASK_RIGHT -> MouseButtonMask.LEFT or RIGHT -> MouseButtonMask.Left | Right carries %d and contains LEFT/Left; KEY_MASK_SHIFT|KEY_MASK_CTRL -> KeyModifierMask.MASK_SHIFT or MASK_CTRL -> KeyModifierMask.MaskShift | MaskCtrl carries %d; JOY_BUTTON_INVALID and JOY_AXIS_INVALID -> JoyButton.INVALID / JoyAxis.INVALID -> JoyButton.Invalid / JoyAxis.Invalid both carry %d; MIDI_MESSAGE_NOTE_ON -> MIDIMessage.NOTE_ON -> MidiMessage.NoteOn carries %d. Every line prints the INTEGER, so the %d constant-naming differences and the %d enum-type rename cannot break the shared cell; the Kotlin spellings named here are asserted against the emitted bytes below" % (
        enum_value("Key", "KEY_0"),
        enum_value("MouseButtonMask", "MOUSE_BUTTON_MASK_LEFT") | enum_value("MouseButtonMask", "MOUSE_BUTTON_MASK_RIGHT"),
        enum_value("KeyModifierMask", "KEY_MASK_SHIFT") | enum_value("KeyModifierMask", "KEY_MASK_CTRL"),
        enum_value("JoyButton", "JOY_BUTTON_INVALID"),
        enum_value("MIDIMessage", "MIDI_MESSAGE_NOTE_ON"),
        sum(len(v) for v in enum_diffs.values()), len(enum_renames))),
    ("INPUT_MIDI", "construct InputEventMIDI (C# InputEventMidi), write message/channel/pitch/velocity/instrument/pressure/controllerNumber/controllerValue and read every one back; the message property is typed MIDIMessage / Godot.MidiMessage on both sides although the dump declares it int (P5333_ENUM_PROPERTY); asText() reaches the engine's own InputEventMIDI::as_text (core/input/input_event.cpp:1883) and is witnessed against the GDScript twin's own as_text()"),
    ("INPUT_WIDTH", "the meta-driven scalar widths measured behaviourally with float-exact values: actionPress(action, 0.5) then getActionStrength / getActionRawStrength / getAxis / getVector, and getJoyTouchpadFingers(0).size; C# reads them as float/int and Kotlin as Double/Long, so the cell uses values exactly representable in both and the width difference itself is carried by the declaration measurement (P5333_META)"),
    ("INPUT_INJECT", "Input.parseInputEvent + flushBufferedEvents delivers a typed InputEventKey into the store's _input and _unhandled_input virtuals; the store records the runtime class through the generated downcast and the keycode; Input.isKeyPressed afterwards agrees with GDScript"),
    ("INPUT_GUI", "a Control store receives _gui_input through the viewport's own picking (push_input(e, true)) and downcasts the event to InputEventMouseButton; the wrong-class downcast answers null in Kotlin and fails the `is` pattern in C# (the FIO_CAST shape)"),
    ("INPUT_FLAGS", "the emulateMouseFromTouch / emulateTouchFromMouse / ignoreJoypadOnUnfocusedApplication boolean properties round-trip and restore; mouseMode and the cursor shape are READ only (a headless DisplayServer refuses the writes, so they are not exercised)"),
    ("INPUT_RESULT", "failures=0, then probe_result.gd's seven cleanup keys"),
]
print("P5333_CELLS %d selected, all headless-triggerable:" % len(CELLS))
for tag, what in CELLS:
    print("P5333_CELL %s — %s" % (tag, what))
print("P5333_OUT_OF_SCOPE mobile touch activating a Button (the user's macOS-only ruling 2026-11-05 13:56Z, matrix 1.8 p[4], attribution logs/qoder-parity/p2-17-touch-button-attribution.log); real OS pointer posting (macOS 'post events' permission not granted, logs/development/p5-macos-input-permission.log); mouseMode/cursor writes, warpMouse, setCustomMouseCursor and joy vibration under DisplayServerHeadless — read-only or not exercised, to be measured rather than guessed")
print("P5333_EXISTING_EVIDENCE lifecycle_probe.gd:51/:54 (Input.parse_input_event, already C#-measured through LifecycleStore.cs), level_store.kt:34-48/:75-82/:104-116/:130-131 (action/mouse/joypad/touch), hud_panel.kt:31-32/:47 and control_virtuals.kt:37-38 (_gui_input typed downcast), mouse_probe.gd (WINDOW-only, matrix 7.1 — its _send injection pattern is reused but the probe itself is not a headless template)")
print("P5333_INVENTORY classes=%d members=%d generated=%d folded=%d skipped=%d typed_arrays=%d packed=%d meta_slots=%d enums=%d enum_constants=%d class_renames=%d enum_renames=%d virtuals=%d cells=%d" % (len(FAMILY), totals["methods"] + totals["properties"], totals["generated"], totals["coveredByProperty"], totals["skipped"], len(ARRAYS), len(PACKED), len(meta_rows), len(ENUMS), sum(c for _, _, c, _ in ENUMS), len(renamed), len(enum_renames), len(VIRTUALS), len(CELLS)))