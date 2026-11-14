extends Node2D

# P5-314 — matrix 3.3 (Inspector object/resource properties) parity, run in BOTH the Kotlin project and the official
# C# reference project by parity/csharp_reference.py, which swaps res://scripts/export_object_store.kt ->
# res://scripts/ExportObjectStore.cs and compares every EXPORT_OBJECT line. The engine's real property path
# (Object.set / get / get_property_list) is the channel for every cell; nothing here reads a language-private ledger.
# The GDScript twins are declared in this same file so the engine's own parser produces the metadata both scripts
# claim to match.
#
# Cells that must hold in BOTH languages increment `failures`: the declaration metadata (type OBJECT, hint
# RESOURCE_TYPE / NODE_TYPE, hint_string = class_name = the class, DEFAULT|SCRIPT_VARIABLE usage), the set/get
# round-trip to the same instance with a language-independent fingerprint, and null clearing. Two runtime facts are
# printed as data lines the harness records, never asserted as a shared pass/fail:
#   1. Wrong-class write — both sides keep the prior value, so the printed fingerprint matches; the divergence is that
#      C#'s marshalled setter throws InvalidCastException (the engine prints one ERROR line) where Kotlin refuses
#      silently (prop_set_fail, no ERROR line).
#   2. Reference lease — Kotlin takes one explicit lease per RefCounted export (released deterministically on
#      null/replace/free, refs_after_null drops to 1); C# relies on GC (refs_after_null stays 2).

@export var twin_icon: Texture2D
@export var twin_body: Node2D
@export var twin_settings: LabelSettings

var failures := 0
var holder = null
var tex = null
var body_node = null
var ls = null

func _check(condition: bool, detail: String) -> void:
	if not condition:
		failures += 1
		print("EXPORT_OBJECT_FAIL ", detail)

func _prop(node: Object, name: String) -> Dictionary:
	for entry in node.get_property_list():
		if entry.get("name") == name:
			return entry
	return {}

func _meta(node: Object, name: String) -> String:
	var p := _prop(node, name)
	return "%s:%s:%s:%s:%s" % [str(p.get("type")), str(p.get("hint")), str(p.get("hint_string")), str(p.get("class_name")), str(p.get("usage"))]

func _ready() -> void:
	print("EXPORT_OBJECT_BEGIN godot=", Engine.get_version_info().get("string", "?"))
	holder = Node2D.new()
	holder.name = "Holder"
	holder.set_script(load("res://scripts/export_object_store.kt"))
	add_child(holder)
	tex = ImageTexture.create_from_image(Image.create(8, 4, false, Image.FORMAT_RGBA8))
	body_node = Node2D.new()
	body_node.name = "Body"
	ls = LabelSettings.new()
	ls.font_size = 24
	_object_metadata()
	_roundtrip()
	_ownership()
	_wrong_class()
	_null_clear()
	print("EXPORT_OBJECT_RESULT failures=", failures)
	body_node.free()
	preload("res://scene/probe_result.gd").finish(get_tree(), "export_object_probe", failures)

# --- 3.3 declaration metadata: type OBJECT, hint RESOURCE_TYPE/NODE_TYPE, hint_string = class_name, twin usage ------
func _object_metadata() -> void:
	var rows := [
		["icon", "twin_icon", PROPERTY_HINT_RESOURCE_TYPE, "Texture2D"],
		["body", "twin_body", PROPERTY_HINT_NODE_TYPE, "Node2D"],
		["settings", "twin_settings", PROPERTY_HINT_RESOURCE_TYPE, "LabelSettings"],
	]
	for row in rows:
		var ours := _prop(holder, row[0])
		var twin := _prop(self, row[1])
		_check(int(ours.get("type", -1)) == TYPE_OBJECT, "m %s type=%s want=%s" % [row[0], str(ours.get("type")), str(TYPE_OBJECT)])
		_check(int(ours.get("type", -1)) == int(twin.get("type", -2)), "m %s type differs from the twin" % row[0])
		_check(int(ours.get("hint", -1)) == row[2], "m %s hint=%s want=%s" % [row[0], str(ours.get("hint")), str(row[2])])
		_check(int(ours.get("hint", -1)) == int(twin.get("hint", -2)), "m %s hint differs from the twin" % row[0])
		_check(ours.get("hint_string", "x") == row[3], "m %s hint_string=%s want=%s" % [row[0], str(ours.get("hint_string")), row[3]])
		_check(ours.get("hint_string", "x") == twin.get("hint_string", "y"), "m %s hint_string differs from the twin" % row[0])
		_check(ours.get("class_name", "x") == row[3], "m %s class_name=%s want=%s" % [row[0], str(ours.get("class_name")), row[3]])
		_check(int(ours.get("usage", -1)) == int(twin.get("usage", -2)),
			"m %s usage=%s twin=%s" % [row[0], str(ours.get("usage")), str(twin.get("usage"))])
	print("EXPORT_OBJECT_META icon=", _meta(holder, "icon"), " body=", _meta(holder, "body"),
		" settings=", _meta(holder, "settings"), " twin_icon=", _meta(self, "twin_icon"),
		" twin_body=", _meta(self, "twin_body"), " twin_settings=", _meta(self, "twin_settings"))

# --- 3.3 set/get round-trip: the engine write reaches the field, the same instance reads back, fingerprint matches ---
func _roundtrip() -> void:
	holder.set("icon", tex)
	_check(holder.get("icon") == tex and holder.call("kotlin_icon") == "8x4", "r icon=%s" % holder.call("kotlin_icon"))
	holder.set("body", body_node)
	_check(holder.get("body") == body_node and holder.call("kotlin_body") == "Body", "r body=%s" % holder.call("kotlin_body"))
	holder.set("settings", ls)
	_check(holder.get("settings") == ls and holder.call("kotlin_settings") == "24", "r settings=%s" % holder.call("kotlin_settings"))
	print("EXPORT_OBJECT_ROUNDTRIP icon=", holder.call("kotlin_icon"), " body=", holder.call("kotlin_body"),
		" settings=", holder.call("kotlin_settings"), " icon_same=", holder.get("icon") == tex,
		" body_same=", holder.get("body") == body_node, " settings_same=", holder.get("settings") == ls)

# --- reference lease: a recorded difference. Kotlin takes one explicit lease; C# relies on GC -----------------------
func _ownership() -> void:
	var after_set: int = tex.get_reference_count()
	holder.set("icon", null)
	var after_null: int = tex.get_reference_count()
	holder.set("icon", tex)
	print("EXPORT_OBJECT_OWNERSHIP refs_after_set=", after_set, " refs_after_null=", after_null,
		" read=", holder.call("kotlin_icon"))

# --- wrong-class write: both keep the prior value (same fingerprint); C# throws InvalidCastException (1 ERROR line) ---
func _wrong_class() -> void:
	var wrong := LabelSettings.new()
	holder.set("icon", tex)
	holder.set("icon", wrong)
	print("EXPORT_OBJECT_WRONG_CLASS icon_after=", holder.call("kotlin_icon"), " same=", holder.get("icon") == tex)
	holder.set("icon", tex)

# --- 3.3 null clearing: every slot clears to null and the reader answers "none" on both sides ----------------------
func _null_clear() -> void:
	holder.set("icon", null)
	_check(holder.get("icon") == null and holder.call("kotlin_icon") == "none", "n icon=%s" % holder.call("kotlin_icon"))
	holder.set("body", null)
	_check(holder.get("body") == null and holder.call("kotlin_body") == "none", "n body=%s" % holder.call("kotlin_body"))
	holder.set("settings", null)
	_check(holder.get("settings") == null and holder.call("kotlin_settings") == "none", "n settings=%s" % holder.call("kotlin_settings"))
	print("EXPORT_OBJECT_NULL icon=", holder.call("kotlin_icon"), " body=", holder.call("kotlin_body"),
		" settings=", holder.call("kotlin_settings"))