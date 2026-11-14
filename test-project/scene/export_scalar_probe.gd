extends Node2D

# P5-313 — matrix 3.2 (Inspector scalar properties) + 3.5 (hints & defaults) parity, run in BOTH the Kotlin project
# and the official C# reference project by parity/csharp_reference.py, which swaps
# res://scripts/export_scalar_store.kt -> res://scripts/ExportScalarStore.cs and compares every EXPORT_SCALAR line.
# The engine's real property path (Object.set / get / get_property_list / property_can_revert / property_get_revert)
# is the channel for every cell; nothing here reads a language-private ledger. The GDScript twins are declared in
# this same file so the engine's own parser produces the metadata both scripts claim to match.
#
# Cells that must hold in BOTH languages increment `failures`. The revert virtuals, the enum's hint_string,
# class_name and CLASS_IS_ENUM usage bit, and the Int out-of-range write, are printed as data lines the harness
# records, never asserted as a shared pass/fail:
#   1. Revert — Kotlin's script answers property_can_revert / property_get_revert with the declared default; C#
#      [Export] fields do not implement the revert virtuals (can_revert false, get_revert null).
#   2. Enum hint spelling — Kotlin "IDLE:0,GUARD:1,CHARGE:2" (script-tables.gradle.kts:1525-1527), C# names-only
#      "IDLE,GUARD,CHARGE" for a default-valued enum (ScriptPropertiesGenerator.cs:778-784). The GDScript
#      @export_enum twin spells it with values, like Kotlin.
#   3. Enum class_name + CLASS_IS_ENUM — Kotlin names "ExportScalarStore.ScalarStance" and sets the usage bit; C#
#      leaves class_name empty (className only for Object variants, :632-636) and does not set CLASS_IS_ENUM (:697).
#   4. Int out-of-range — Kotlin refuses the INT outside Int's range (keeps the prior value), C# truncates to 32 bits.
# The Float narrowing is a shared cell: both store a 32-bit float, so 0.1 reads back narrowed on both sides.

@export var twin_label: String = "scalarstore"
@export var twin_count: int = 4
@export var twin_ratio: float = 0.5
@export var twin_armed: bool = true
@export var twin_lives: int = 3
@export var twin_pace: float = 1.5
@export var twin_tag: StringName = &"idle"
@export_range(0, 100, 1) var twin_speed: int = 10
@export_enum("IDLE:0", "GUARD:1", "CHARGE:2") var twin_stance: int = 1

var failures := 0
var holder = null

func _check(condition: bool, detail: String) -> void:
	if not condition:
		failures += 1
		print("EXPORT_SCALAR_FAIL ", detail)

func _prop(node: Object, name: String) -> Dictionary:
	for entry in node.get_property_list():
		if entry.get("name") == name:
			return entry
	return {}

func _ready() -> void:
	print("EXPORT_SCALAR_BEGIN godot=", Engine.get_version_info().get("string", "?"))
	holder = Node2D.new()
	holder.name = "Holder"
	holder.set_script(load("res://scripts/export_scalar_store.kt"))
	add_child(holder)
	_scalar_metadata()
	_defaults_revert()
	_roundtrip()
	_range_hint()
	_enum_metadata()
	_numeric_edges()
	print("EXPORT_SCALAR_RESULT failures=", failures)
	preload("res://scene/probe_result.gd").finish(get_tree(), "export_scalar_probe", failures)

# --- 3.2 declaration metadata: each plain scalar names the engine type, hint NONE, empty hint_string, twin usage --
func _scalar_metadata() -> void:
	var rows := [
		["label", "twin_label", TYPE_STRING],
		["count", "twin_count", TYPE_INT],
		["ratio", "twin_ratio", TYPE_FLOAT],
		["armed", "twin_armed", TYPE_BOOL],
		["lives", "twin_lives", TYPE_INT],
		["pace", "twin_pace", TYPE_FLOAT],
		["tag", "twin_tag", TYPE_STRING_NAME],
	]
	for row in rows:
		var ours := _prop(holder, row[0])
		var twin := _prop(self, row[1])
		_check(int(ours.get("type", -1)) == row[2], "m %s type=%s want=%s" % [row[0], str(ours.get("type")), str(row[2])])
		_check(int(ours.get("type", -1)) == int(twin.get("type", -2)), "m %s type differs from the twin" % row[0])
		_check(int(ours.get("hint", -1)) == PROPERTY_HINT_NONE, "m %s hint=%s" % [row[0], str(ours.get("hint"))])
		_check(ours.get("hint_string", "x") == "", "m %s hint_string=%s" % [row[0], str(ours.get("hint_string"))])
		_check(int(ours.get("usage", -1)) == int(twin.get("usage", -2)),
			"m %s usage=%s twin=%s" % [row[0], str(ours.get("usage")), str(twin.get("usage"))])
	print("EXPORT_SCALAR_META label=", _prop(holder, "label").get("type"), " count=", _prop(holder, "count").get("type"),
		" ratio=", _prop(holder, "ratio").get("type"), " armed=", _prop(holder, "armed").get("type"),
		" lives=", _prop(holder, "lives").get("type"), " pace=", _prop(holder, "pace").get("type"),
		" tag=", _prop(holder, "tag").get("type"))

# --- 3.5 defaults: the declared default reads back on both sides; revert support is a recorded difference ---------
func _defaults_revert() -> void:
	var rows := [
		["label", "scalarstore"],
		["count", 4],
		["ratio", 0.5],
		["armed", true],
		["lives", 3],
		["pace", 1.5],
		["tag", &"idle"],
		["speed", 10],
		["stance", 1],
	]
	for row in rows:
		var name: String = row[0]
		_check(holder.get(name) == row[1], "d %s default=%s want=%s" % [name, str(holder.get(name)), str(row[1])])
	# Revert is a language difference, printed as data and never asserted as a shared pass/fail: Kotlin's script
	# answers property_can_revert / property_get_revert with the declared default, while C# [Export] fields do not
	# implement the revert virtuals (can_revert false, get_revert null) unless the author overrides them.
	var revert_cells := []
	for row in rows:
		var name: String = row[0]
		revert_cells.append(name + ":" + str(holder.property_can_revert(name)) + "/" + str(holder.property_get_revert(name)))
	print("EXPORT_SCALAR_REVERT ", " ".join(revert_cells))
	print("EXPORT_SCALAR_DEFAULTS label=", holder.get("label"), " count=", holder.get("count"),
		" ratio=", holder.get("ratio"), " armed=", holder.get("armed"), " lives=", holder.get("lives"),
		" pace=", holder.get("pace"), " tag=", holder.get("tag"), " speed=", holder.get("speed"),
		" stance=", holder.get("stance"))

# --- 3.2 set/get round-trip: the engine write reaches the field and the reader confirms it ------------------------
func _roundtrip() -> void:
	holder.set("label", "changed")
	_check(holder.get("label") == "changed" and holder.call("kotlin_label") == "changed", "r label=%s" % holder.call("kotlin_label"))
	holder.set("count", 9)
	_check(holder.get("count") == 9 and holder.call("kotlin_count") == "9", "r count=%s" % holder.call("kotlin_count"))
	holder.set("ratio", 2.5)
	_check(holder.get("ratio") == 2.5 and holder.call("kotlin_ratio") == "2.5", "r ratio=%s" % holder.call("kotlin_ratio"))
	holder.set("armed", false)
	_check(holder.get("armed") == false and holder.call("kotlin_armed") == "false", "r armed=%s" % holder.call("kotlin_armed"))
	holder.set("lives", 7)
	_check(holder.get("lives") == 7 and holder.call("kotlin_lives") == "7", "r lives=%s" % holder.call("kotlin_lives"))
	holder.set("tag", &"run")
	_check(holder.get("tag") == &"run" and holder.call("kotlin_tag") == "run", "r tag=%s" % holder.call("kotlin_tag"))
	holder.set("speed", 50)
	_check(holder.get("speed") == 50 and holder.call("kotlin_speed") == "50", "r speed=%s" % holder.call("kotlin_speed"))
	holder.set("stance", 2)
	_check(holder.get("stance") == 2 and holder.call("kotlin_stance") == "CHARGE", "r stance=%s" % holder.call("kotlin_stance"))
	print("EXPORT_SCALAR_ROUNDTRIP label=", holder.call("kotlin_label"), " count=", holder.call("kotlin_count"),
		" ratio=", holder.call("kotlin_ratio"), " armed=", holder.call("kotlin_armed"), " lives=", holder.call("kotlin_lives"),
		" tag=", holder.call("kotlin_tag"), " speed=", holder.call("kotlin_speed"), " stance=", holder.call("kotlin_stance"))

# --- 3.5 range hint: PROPERTY_HINT_RANGE "0,100,1" on the store and the twin -------------------------------------
func _range_hint() -> void:
	var ours := _prop(holder, "speed")
	var twin := _prop(self, "twin_speed")
	_check(int(ours.get("hint", -1)) == PROPERTY_HINT_RANGE, "h speed hint=%s" % str(ours.get("hint")))
	_check(ours.get("hint_string", "") == "0,100,1", "h speed hint_string=%s" % str(ours.get("hint_string")))
	_check(int(twin.get("hint", -1)) == PROPERTY_HINT_RANGE, "h twin speed hint=%s" % str(twin.get("hint")))
	# The twin confirms the hint TYPE only: GDScript spells the range bounds as floats ("0.0,100.0,1.0"), while both
	# Kotlin and C# emit the integer spelling "0,100,1" asserted above. The twin's spelling is printed as data.
	print("EXPORT_SCALAR_RANGE speed_hint=", ours.get("hint"), " speed_hint_string=", ours.get("hint_string"),
		" twin_hint_string=", twin.get("hint_string"))

# --- 3.5 enum hint: type INT + hint ENUM are shared; hint_string / class_name / usage are recorded differences ----
func _enum_metadata() -> void:
	var ours := _prop(holder, "stance")
	var twin := _prop(self, "twin_stance")
	_check(int(ours.get("type", -1)) == TYPE_INT, "e stance type=%s" % str(ours.get("type")))
	_check(int(ours.get("hint", -1)) == PROPERTY_HINT_ENUM, "e stance hint=%s" % str(ours.get("hint")))
	_check(int(twin.get("hint", -1)) == PROPERTY_HINT_ENUM, "e twin stance hint=%s" % str(twin.get("hint")))
	print("EXPORT_SCALAR_ENUM hint_string=", ours.get("hint_string"), " class_name=", ours.get("class_name"),
		" usage=", ours.get("usage"), " twin_hint_string=", twin.get("hint_string"),
		" twin_class_name=", twin.get("class_name"), " twin_usage=", twin.get("usage"))
	# Out-of-range ordinals: Kotlin refuses them silently (keeps CHARGE), C# accepts any underlying int. Data.
	holder.set("stance", 2)
	var at2 = holder.get("stance")
	holder.set("stance", 3)
	var at3 = holder.get("stance")
	holder.set("stance", -1)
	var atneg = holder.get("stance")
	print("EXPORT_SCALAR_ENUM_EDGE at2=", at2, " at3=", at3, " atneg1=", atneg, " read=", holder.call("kotlin_stance"))
	holder.set("stance", 1)

# --- numeric edges: the Int out-of-range refusal is a difference; the Float narrowing is shared ------------------
func _numeric_edges() -> void:
	holder.set("lives", 7)
	holder.set("lives", 1 << 40)
	print("EXPORT_SCALAR_INT_EDGE lives_after=", holder.get("lives"), " read=", holder.call("kotlin_lives"))
	holder.set("pace", 0.1)
	var narrowed = holder.get("pace")
	_check(narrowed != 0.1 and is_equal_approx(narrowed, 0.1), "n pace was not narrowed: %s" % str(narrowed))
	print("EXPORT_SCALAR_FLOAT_EDGE pace_after=", narrowed, " exact=", narrowed == 0.1,
		" approx=", is_equal_approx(narrowed, 0.1), " read=", holder.call("kotlin_pace"))
	holder.set("lives", 3)
	holder.set("pace", 1.5)