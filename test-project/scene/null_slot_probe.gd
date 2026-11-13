extends Node2D

# P5-307 — matrix 3.4 null-slot parity, run in BOTH the Kotlin project and the official C# reference project by
# parity/csharp_reference.py, which swaps res://scripts/null_slot_store.kt -> res://scripts/NullSlotStore.cs and
# compares every NULL_SLOT line. The engine's real property path (Object.set / Object.get / get_property_list) is the
# channel for every cell; nothing here reads a language-private ledger.
#
# The GDScript twins are declared in this same file so the engine's own parser produces the metadata both scripts
# claim to match. Cells that must hold in BOTH languages increment `failures`; two behaviours are Kotlin-only and are
# printed as data lines the harness records, never asserted as a shared pass/fail:
#   1. The non-null refusal — Kotlin refuses the whole [x, null] write (size stays 1), C# Array<T> keeps the slot
#      (size 2). The shared assertion is only that the write does not fault and the property stays readable.
#   2. The native read-back typed-ness — Kotlin's siGet rebuilds a typed Array (is_typed() true), but C#'s setter
#      ConvertToArray<T> wraps a copy of the untyped incoming Variant through Array<T>(Array), which does NOT call
#      SetTypedForUnderlyingArray (GodotSharp Core/Array.cs:1188-1197, VariantUtils.cs:576-577), so the native array
#      read back is untyped even though the property metadata still declares 24/17:LabelSettings. The declaration
#      metadata is the shared parity cell; the runtime native typed-ness is a recorded difference.

@export var twin_looks: Array[LabelSettings] = []
@export var twin_strict_looks: Array[LabelSettings] = []
@export var twin_squad: Array[Node2D] = []
@export var twin_strict_squad: Array[Node2D] = []

var failures := 0
var holder = null

func _check(condition: bool, detail: String) -> void:
	if not condition:
		failures += 1
		print("NULL_SLOT_FAIL ", detail)

func _prop(node: Object, name: String) -> Dictionary:
	for entry in node.get_property_list():
		if entry.get("name") == name:
			return entry
	return {}

# Native read-back typed-ness, printed as data: Kotlin rebuilds a typed Array, C# wraps the untyped incoming copy.
func _typed(a: Array) -> String:
	return str(a.is_typed()) + ":" + str(a.get_typed_class_name())

func _ready() -> void:
	print("NULL_SLOT_BEGIN godot=", Engine.get_version_info().get("string", "?"))
	holder = Node2D.new()
	holder.name = "Holder"
	holder.set_script(load("res://scripts/null_slot_store.kt"))
	add_child(holder)
	_metadata()
	_nullable_accepts()
	_nonnull_divergence()
	_replace_readback()
	await _ownership()
	print("NULL_SLOT_RESULT failures=", failures)
	preload("res://scene/probe_result.gd").finish(get_tree(), "null_slot_probe", failures)

# --- declaration metadata: nullable and non-null name the identical typed Array, on both sides and the twin ------
func _metadata() -> void:
	var rows := [
		["looks", "twin_looks", "24/17:LabelSettings"],
		["strictLooks", "twin_strict_looks", "24/17:LabelSettings"],
		["squad", "twin_squad", "24/34:Node2D"],
		["strictSquad", "twin_strict_squad", "24/34:Node2D"],
	]
	for row in rows:
		var ours := _prop(holder, row[0])
		var twin := _prop(self, row[1])
		_check(ours.get("hint_string", "") == row[2],
			"m %s hint=%s want=%s" % [row[0], str(ours.get("hint_string")), row[2]])
		_check(twin.get("hint_string", "") == row[2],
			"m twin %s hint=%s want=%s" % [row[1], str(twin.get("hint_string")), row[2]])
		_check(int(ours.get("type", -1)) == TYPE_ARRAY, "m %s type=%s" % [row[0], str(ours.get("type"))])
		_check(int(ours.get("hint", -1)) == PROPERTY_HINT_TYPE_STRING, "m %s hint=%s" % [row[0], str(ours.get("hint"))])
	print("NULL_SLOT_META looks=", _prop(holder, "looks").get("hint_string"),
		" strict=", _prop(holder, "strictLooks").get("hint_string"),
		" squad=", _prop(holder, "squad").get("hint_string"),
		" strictSquad=", _prop(holder, "strictSquad").get("hint_string"))

# --- nullable acceptance: the empty slot is kept and the array stays typed (the true Kotlin == C# parity cell) ----
func _nullable_accepts() -> void:
	var res := LabelSettings.new()
	res.font_size = 7
	holder.set("looks", [res, null])
	var back: Array = holder.get("looks")
	_check(back.size() == 2, "a looks size=%d" % back.size())
	_check(back[1] == null, "a looks[1] is not null")
	_check(holder.call("kotlin_looks") == "looks=7+-", "a looks read=%s" % holder.call("kotlin_looks"))
	var n := Node2D.new()
	n.name = "Slot"
	holder.add_child(n)
	holder.set("squad", [n, null])
	var sback: Array = holder.get("squad")
	_check(sback.size() == 2 and sback[1] == null, "a squad size=%d" % sback.size())
	_check(holder.call("kotlin_squad") == "squad=Slot+-", "a squad read=%s" % holder.call("kotlin_squad"))
	print("NULL_SLOT_NULLABLE looks=", holder.call("kotlin_looks"), " squad=", holder.call("kotlin_squad"),
		" looks_typed=", _typed(back), " squad_typed=", _typed(sback))
	holder.set("looks", [])
	holder.set("squad", [])

# --- non-null divergence: Kotlin refuses the whole write, C# keeps the slot; both stay typed (data, not a gate) ---
func _nonnull_divergence() -> void:
	var res := LabelSettings.new()
	res.font_size = 7
	holder.set("strictLooks", [res])
	holder.set("strictLooks", [res, null])
	var back: Array = holder.get("strictLooks")
	var lread: String = holder.call("kotlin_strict_looks")
	_check(lread.begins_with("strict="), "d strictLooks unreadable after the write: %s" % lread)
	print("NULL_SLOT_NONNULL looks_size=", back.size(), " null_kept=", back.size() == 2 and back[1] == null,
		" read=", lread, " typed=", _typed(back))
	var n := Node2D.new()
	n.name = "Strict"
	holder.add_child(n)
	holder.set("strictSquad", [n])
	holder.set("strictSquad", [n, null])
	var sback: Array = holder.get("strictSquad")
	var sread: String = holder.call("kotlin_strict_squad")
	_check(sread.begins_with("strictSquad="), "d strictSquad unreadable after the write: %s" % sread)
	print("NULL_SLOT_NONNULL squad_size=", sback.size(), " null_kept=", sback.size() == 2 and sback[1] == null,
		" read=", sread, " typed=", _typed(sback))
	holder.set("strictLooks", [])
	holder.set("strictSquad", [])

# --- replacement / read-back: the field names the new list and the element reads back as itself ------------------
func _replace_readback() -> void:
	var a := LabelSettings.new()
	a.font_size = 7
	var b := LabelSettings.new()
	b.font_size = 9
	holder.set("looks", [a])
	_check(holder.call("kotlin_looks") == "looks=7", "r first read=%s" % holder.call("kotlin_looks"))
	holder.set("looks", [b])
	_check(holder.call("kotlin_looks") == "looks=9", "r replaced read=%s" % holder.call("kotlin_looks"))
	var back: Array = holder.get("looks")
	_check(back.size() == 1 and back[0] == b, "r read-back is not the replacement")
	print("NULL_SLOT_REPLACE read=", holder.call("kotlin_looks"))
	holder.set("looks", [])

# --- ownership: the container holds the resource after the caller drops its reference ----------------------------
func _ownership() -> void:
	var res := LabelSettings.new()
	res.font_size = 7
	holder.set("looks", [res])
	var rid := res.get_instance_id()
	res = null
	var held: String = holder.call("kotlin_looks_held")
	_check(held.begins_with("held=true"), "o not held after the caller dropped its reference: %s" % held)
	_check(is_instance_id_valid(rid), "o the resource died while the container held it")
	print("NULL_SLOT_OWN ", held, " id_alive=", is_instance_id_valid(rid))
	# Clearing hands the claim back. Kotlin releases the lease deterministically; C# drops the managed reference and
	# the native object dies when GC collects the wrapper, so the after-clear liveness is a recorded difference.
	holder.set("looks", [])
	await get_tree().process_frame
	await get_tree().process_frame
	print("NULL_SLOT_CLEAR id_alive=", is_instance_id_valid(rid))