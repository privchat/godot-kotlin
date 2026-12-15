extends Node2D

# P5-322 — matrix 2.9 (property accessors) parity, run in BOTH the Kotlin project and the official C# reference
# project by parity/csharp_reference.py, which swaps res://scripts/accessor_meta_store.kt ->
# res://scripts/AccessorMetaStore.cs and compares every ACCESSOR_META line. The channel is the engine's real
# named-property path: Object.set / get / get_property_list / property_can_revert / property_get_revert and
# Script.get_script_property_list. C# answers it through the generated property trampolines
# (ScriptPropertiesGenerator.cs:374-419), which spell `((AccessorMetaStore)godotObject).@hp` and therefore run the
# author's accessors; Kotlin answers it through the generated read/write, which go through the Kotlin property.
# Nothing here reads a language-private ledger. The GDScript twins below carry the same `set(value)`/`get` shapes so
# the engine's own parser anchors what a native scripting language answers for the same declarations.
#
# Cells that must hold in BOTH languages increment `failures`: the construction seed did not run the setter
# (writes=0 at mount), an engine write runs the clamping setter and counts itself, an engine write runs the
# normalising setter and an engine read runs the transforming getter (twice, so a cached answer would fail), a
# getter deriving from another property re-evaluates after a write, the accessor-backed exports still publish
# type/hint NONE/empty hint_string/empty class_name and the twin's usage, the Script list still carries them with
# SCRIPT_VARIABLE, and a read-only computed property reads 8 through the engine.
#
# Three faces are language differences, printed as data and never asserted as a shared pass/fail:
#   1. ACCESSOR_META_REVERT — Kotlin answers property_can_revert/property_get_revert with the declared literal; C#
#      generates no revert override and Object::property_can_revert (core/object/object.cpp:652-687) has no fallback
#      to the script's default-value table, so C# answers false/null. C#'s GetGodotPropertyDefaultValues
#      (ScriptPropertyDefValGenerator.cs:374-402, TOOLS-only) feeds the editor through
#      CSharpScript::get_property_default_value (csharp_script.cpp:2860), not this channel.
#   2. ACCESSOR_META_LIST — both languages publish only their exports in the editor, but by different routes and
#      with a different category label. Kotlin lists only @Export properties (script-tables.gradle.kts:6949-6966)
#      and labels the leading category with the file name (withScriptCategories, KotlinScriptProperties.kt:1292-1314,
#      name = path.substringAfterLast('/') at :1301, PROPERTY_USAGE_CATEGORY at :1304, reached through
#      listedProperties at KotlinScriptMethods.kt:356). C# generates a row for EVERY compatible property and
#      field, exported or not, private or public (ScriptPropertiesGenerator.cs:120-130,
#      ExtensionMethods.cs:365-396), stores them all in member_info (csharp_script.cpp:2226) but pushes only
#      `prop.exported` into exported_members_cache (:2228-2231), and the official editor is a TOOLS build, so both
#      CSharpScript::get_script_property_list (:2953-2961) and CSharpInstance::get_property_list (:1587-1590) walk
#      that export-only cache; the non-TOOLS branch (:2962-2976 / :1591-1594) would walk member_info instead. The
#      leading category is the CLASS name there (:2207-2209). The read path does not consult either list:
#      CSharpInstance::get (:1522-1582) still runs the trampoline, so `derived` reads 100 through Object.get in C#
#      and Kotlin opts into the same read via @GodotRead without publishing the member.
#   3. ACCESSOR_META_USAGE — a get-only [Export] is a C# compile error
#      (ScriptPropertyDefValGenerator.cs:168-176, ScriptPropertiesGenerator.cs:512-521), so `doubled` is spelled
#      without [Export] on the C# side. Kotlin's read-only export answers Default|ScriptVariable = 4102
#      (STORAGE 2 | EDITOR 4 | SCRIPT_VARIABLE 4096, core/object/property_info.h:94-124, matching :697); C#
#      publishes no row for it at all in this TOOLS build, so the usage reads null. The generator's non-exported
#      usage is ScriptVariable-only (:665-669), which is what a non-TOOLS build would publish.
#
# Out of scope this round: the reference-bearing accessor ownership composition (P5-103, base_probe H) and the
# Inspector GUI edit of an accessor-backed export (P5-108, editor-gui-run) stay Kotlin-only evidence.

var twin_writes := 0

@export var twin_hp: int = 10:
	set(value):
		twin_writes += 1
		twin_hp = clampi(value, 0, 100)

@export var twin_title: String = "Knight":
	get:
		return twin_title.to_upper()
	set(value):
		twin_title = value.strip_edges().replace("-", "_")

@export var twin_doubled: int = 4:
	get:
		return twin_doubled * 2
	set(value):
		twin_doubled = value

var failures := 0
var holder = null
var store_res = null

func _check(condition: bool, detail: String) -> void:
	if not condition:
		failures += 1
		print("ACCESSOR_META_FAIL ", detail)

func _prop(obj: Object, prop_name: String) -> Dictionary:
	for entry in obj.get_property_list():
		if entry.get("name") == prop_name:
			return entry
	return {}

func _script_prop(prop_name: String) -> Dictionary:
	for entry in store_res.get_script_property_list():
		if entry.get("name") == prop_name:
			return entry
	return {}

func _ready() -> void:
	print("ACCESSOR_META_BEGIN godot=", Engine.get_version_info().get("string", "?"))
	store_res = load("res://scripts/accessor_meta_store.kt")
	holder = Node2D.new()
	holder.name = "Holder"
	holder.set_script(store_res)
	add_child(holder)
	_seed()
	_clamp()
	_normalize()
	_derived()
	_metadata()
	_readonly()
	_revert()
	_list()
	_twin()
	_plain()
	print("ACCESSOR_META_RESULT failures=", failures)
	preload("res://scene/probe_result.gd").finish(get_tree(), "accessor_meta_probe", failures)

# --- 2.9 the construction seed did not run the author's setter, and the getter already transforms (shared) --------
func _seed() -> void:
	var head := str(holder.call("kotlin_accessors"))
	_check(head == "hp=10 writes=0 title=KNIGHT doubled=8",
		"at mount the accessors answer %s — a seed that ran the setter would read writes=1" % head)
	_check(int(holder.get("hp")) == 10, "hp read %s through the engine" % str(holder.get("hp")))
	_check(str(holder.get("title")) == "KNIGHT",
		"the getter did not run on the first engine read: %s" % str(holder.get("title")))
	print("ACCESSOR_META_SEED ", head)

# --- 2.9 an engine write runs the clamping setter, and the counter proves how many times (shared) ----------------
func _clamp() -> void:
	holder.set("hp", 150)
	var high := int(holder.get("hp"))
	holder.set("hp", -5)
	var low := int(holder.get("hp"))
	var writes := int(holder.call("kotlin_writes"))
	var method := str(holder.call("kotlin_hp"))
	_check(high == 100, "the setter did not clamp an engine write: %s want=100" % str(high))
	_check(low == 0, "the setter did not clamp a negative write: %s want=0" % str(low))
	_check(writes == 2, "the engine ran the setter %s times, want 2" % str(writes))
	_check(method == str(low), "the method read %s disagrees with the engine read %s" % [method, str(low)])
	print("ACCESSOR_META_CLAMP high=", high, " low=", low, " writes=", writes)

# --- 2.9 the setter normalises and the getter transforms, re-evaluated on a second write (shared) ---------------
func _normalize() -> void:
	holder.set("title", "  ma-ge ")
	var first := str(holder.get("title"))
	holder.set("title", " rogue- ")
	var second := str(holder.get("title"))
	_check(first == "MA_GE", "setter+getter answered %s want=MA_GE" % first)
	_check(second == "ROGUE_", "the getter did not re-run on a second write: %s want=ROGUE_" % second)
	_check(str(holder.call("kotlin_title")) == second, "the method read disagrees with the engine read")
	_check(int(holder.call("kotlin_writes")) == 2, "a title write ran the hp setter")
	print("ACCESSOR_META_NORMALIZE first=", first, " second=", second)

# --- 2.9 a getter deriving from another property re-evaluates after an engine write (shared) --------------------
func _derived() -> void:
	_check(holder.get("derived") == 0, "derived must reflect the preceding clamp to zero")
	holder.set("hp", 50)
	var hp := int(holder.get("hp"))
	var method := str(holder.call("kotlin_derived"))
	var writes := int(holder.call("kotlin_writes"))
	_check(hp == 50, "hp=%s want=50" % str(hp))
	_check(holder.get("derived") == 100, "Object.get did not reevaluate the unlisted getter")
	_check(_prop(holder, "derived").is_empty() and _script_prop("derived").is_empty(), "computed getter leaked into property metadata")
	_check(method == "100", "the derived getter answered %s want=100" % method)
	_check(writes == 3, "the engine ran the hp setter %s times, want 3" % str(writes))
	print("ACCESSOR_META_DERIVED hp=", hp, " method=", method, " writes=", writes)

# --- 2.9 an accessor-backed export still publishes the plain scalar metadata, twin usage included (shared) ------
func _metadata() -> void:
	var hp := _prop(holder, "hp")
	var title := _prop(holder, "title")
	var twin_hp := _prop(self, "twin_hp")
	var twin_title := _prop(self, "twin_title")
	_check(int(hp.get("type", -1)) == TYPE_INT, "hp type=%s want=INT" % str(hp.get("type")))
	_check(int(title.get("type", -1)) == TYPE_STRING, "title type=%s want=STRING" % str(title.get("type")))
	_check(int(hp.get("hint", -1)) == PROPERTY_HINT_NONE, "hp hint=%s" % str(hp.get("hint")))
	_check(int(title.get("hint", -1)) == PROPERTY_HINT_NONE, "title hint=%s" % str(title.get("hint")))
	_check(hp.get("hint_string", "x") == "", "hp hint_string=%s" % str(hp.get("hint_string")))
	_check(title.get("hint_string", "x") == "", "title hint_string=%s" % str(title.get("hint_string")))
	_check(str(hp.get("class_name", "")) == "", "hp class_name=%s" % str(hp.get("class_name")))
	_check(int(hp.get("usage", -1)) == int(twin_hp.get("usage", -2)),
		"hp usage=%s twin=%s" % [str(hp.get("usage")), str(twin_hp.get("usage"))])
	_check(int(title.get("usage", -1)) == int(twin_title.get("usage", -2)),
		"title usage=%s twin=%s" % [str(title.get("usage")), str(twin_title.get("usage"))])
	print("ACCESSOR_META_META hp_type=", hp.get("type"), " hp_hint=", hp.get("hint"),
		" title_type=", title.get("type"), " title_hint=", title.get("hint"),
		" hp_usage=", hp.get("usage"), " title_usage=", title.get("usage"),
		" twin_hp_usage=", twin_hp.get("usage"), " twin_title_usage=", twin_title.get("usage"))
	# Only hp/title are exports on BOTH sides: C# refuses a get-only [Export] at compile time
	# (ScriptPropertyDefValGenerator.cs:168-176), so `doubled` cannot be one there. Its Script-list membership is
	# therefore a language difference, recorded in ACCESSOR_META_LIST, not a shared requirement.
	var shp := _script_prop("hp")
	var stitle := _script_prop("title")
	_check(not shp.is_empty() and not stitle.is_empty(),
		"the Script property list is missing an accessor-backed export")
	_check(int(shp.get("usage", -1)) & PropertyUsageFlags.PROPERTY_USAGE_SCRIPT_VARIABLE != 0,
		"hp lost its script-variable usage in the Script list: %s" % str(shp.get("usage")))
	print("ACCESSOR_META_SCRIPT hp=", not shp.is_empty(), " title=", not stitle.is_empty(),
		" hp_usage=", shp.get("usage"))

# --- 2.9 a read-only computed property reads through the engine (shared; its usage is a difference) ------------
func _readonly() -> void:
	var value := int(holder.get("doubled"))
	var method := str(holder.call("kotlin_doubled"))
	_check(value == 8, "the read-only getter answered %s through the engine, want 8" % str(value))
	_check(method == "8", "the read-only getter answered %s through the method, want 8" % method)
	print("ACCESSOR_META_READONLY doubled=", value, " method=", method)

# --- 2.9 revert: Kotlin answers the declared literal, C# answers false/null (data) -----------------------------
func _revert() -> void:
	var cells := []
	for prop_name in ["hp", "title", "doubled"]:
		cells.append(prop_name + ":" + str(holder.property_can_revert(prop_name)) + "/" +
			str(holder.property_get_revert(prop_name)))
	print("ACCESSOR_META_REVERT ", " ".join(cells))

# --- 2.9 which members the engine can see at all, and with what usage (data) ----------------------------------
func _list() -> void:
	var names := []
	for entry in store_res.get_script_property_list():
		names.append(str(entry.get("name")))
	var derived_entry := _prop(holder, "derived")
	var writes_entry := _prop(holder, "hpWrites")
	var doubled_entry := _prop(holder, "doubled")
	print("ACCESSOR_META_LIST names=", ",".join(names), " doubled_listed=", not _script_prop("doubled").is_empty(),
		" derived_listed=", not derived_entry.is_empty(),
		" derived_get=", str(holder.get("derived")), " hpWrites_listed=", not writes_entry.is_empty())
	print("ACCESSOR_META_USAGE doubled=", doubled_entry.get("usage"), " derived=", derived_entry.get("usage"),
		" hpWrites=", writes_entry.get("usage"))

# --- the engine-level anchor: GDScript's own set(value)/get answer the same contract (shared) -----------------
func _twin() -> void:
	var seed_writes := twin_writes
	var seed_hp := twin_hp
	var seed_title := twin_title
	var seed_doubled := twin_doubled
	_check(seed_writes == 0, "the GDScript twin's member initializer ran its setter %s times" % str(seed_writes))
	_check(seed_hp == 10 and seed_title == "KNIGHT" and seed_doubled == 8,
		"the GDScript twin seeds hp=%s title=%s doubled=%s" % [str(seed_hp), seed_title, str(seed_doubled)])
	twin_hp = 150
	var high := twin_hp
	twin_hp = -5
	var low := twin_hp
	twin_title = "  ma-ge "
	var first := twin_title
	_check(high == 100 and low == 0, "the GDScript twin clamped to %s/%s want=100/0" % [str(high), str(low)])
	_check(twin_writes == 2, "the GDScript twin ran its setter %s times, want 2" % str(twin_writes))
	_check(first == "MA_GE", "the GDScript twin normalised to %s want=MA_GE" % first)
	print("ACCESSOR_META_TWIN seed_writes=", seed_writes, " high=", high, " low=", low,
		" writes=", twin_writes, " title=", first, " doubled=", seed_doubled)

# --- the fixed-arity method the negative control mutates (shared) ---------------------------------------------
func _plain() -> void:
	var plain := Callable(holder, "kotlin_plain")
	var answer = plain.call(3)
	_check(plain.get_argument_count() == 1, "kotlin_plain answers arity %s want=1" % str(plain.get_argument_count()))
	_check(int(answer) == 6, "kotlin_plain(3)=%s want=6" % str(answer))
	print("ACCESSOR_META_PLAIN args=", plain.get_argument_count(), " call=", answer)