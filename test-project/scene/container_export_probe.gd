extends Node2D

# P5-18 — matrix 3.4: the eight remaining container export spellings, each checked on the metadata the Inspector
# reads, a write the Kotlin field then holds, a refused write of the wrong element type (field unchanged), and a
# save → reload round trip through a `.tscn` (node elements come back as the new scene's nodes).

var failures := 0

func _check(condition: bool, detail: String) -> void:
	if not condition:
		failures += 1
		print("CONTAINER_EXPORT_FAIL ", detail)

func _prop(object: Object, name: String) -> Dictionary:
	for property in object.get_property_list():
		if property["name"] == name:
			return property
	return {}

func _literal_defaults_match(holder: Node, defaults: Dictionary, initial: bool) -> bool:
	for name in defaults:
		var sample: Array = defaults[name]
		var value: Variant = holder.property_get_revert(name)
		if value != sample[0] or not value.is_typed():
			return false
		if value is Array:
			if value.get_typed_builtin() != sample[1]:
				return false
		elif value.get_typed_key_builtin() != TYPE_STRING or value.get_typed_value_builtin() != sample[1]:
			return false
		if initial and holder.get(name) != value:
			return false
		value.clear()
		if holder.property_get_revert(name) != sample[0]:
			return false
	return true

func _ready() -> void:
	var root := Node2D.new()
	root.name = "Root"
	var holder := Node2D.new()
	holder.name = "Holder"
	holder.set_script(load("res://scripts/container_exports.kt"))
	root.add_child(holder)
	holder.owner = root
	var a := Node2D.new()
	a.name = "A"
	root.add_child(a)
	a.owner = root
	var b := Node.new()
	b.name = "B"
	root.add_child(b)
	b.owner = root
	add_child(root)
	var literal_defaults := {
		"ratios": [[-0.25, 0.5], TYPE_FLOAT], "flags": [[false, true], TYPE_BOOL],
		"words": [["a", "b"], TYPE_STRING], "counts": [{"positive": 4, "negative": -2}, TYPE_INT],
		"octets": [[-128, 127], TYPE_INT], "weights": [{"base": 0.5}, TYPE_FLOAT],
		"waypoints": [[Vector2(2, -3)], TYPE_VECTOR2], "anchorsAt": [{"start": Vector2(4, 0)}, TYPE_VECTOR2],
	}
	var literal_initial := _literal_defaults_match(holder, literal_defaults, true)
	var extra_defaults := {
		"unsignedValues": [[0, 4294967295], TYPE_INT],
		"unsignedLimits": [{"engine": 9223372036854775807}, TYPE_INT],
		"namedSlots": [[&"dock", &""], TYPE_STRING_NAME],
		"namedRoles": [{"lead": &"pilot"}, TYPE_STRING_NAME],
	}
	var extra_seeded := _literal_defaults_match(holder, extra_defaults, true)
	holder.set("unsignedLimits", {"keep": 9223372036854775806})
	holder.set("unsignedLimits", {"wrong": -1})
	holder.set("unsignedValues", [4294967296])
	holder.set("namedRoles", {"lead": &"navigator"})
	holder.set("namedRoles", {"lead": false})
	var extra_rejected: bool = holder.get("unsignedLimits") == {"keep": 9223372036854775806} \
		and holder.get("unsignedValues") == [0, 4294967295] and holder.get("namedRoles") == {"lead": &"navigator"}
	var expected := {
		"ratios": [TYPE_ARRAY, "3:"], "flags": [TYPE_ARRAY, "1:"], "words": [TYPE_ARRAY, "4:"],
		"members": [TYPE_ARRAY, "24/34:Node"], "counts": [TYPE_DICTIONARY, "4:;2:"],
		"switches": [TYPE_DICTIONARY, "4:;1:"], "labels": [TYPE_DICTIONARY, "4:;4:"],
		"anchors": [TYPE_DICTIONARY, "4:;24/34:Node2D"],
	}
	for name in expected:
		var info := _prop(holder, name)
		_check(info.get("type") == expected[name][0] and info.get("hint") == PROPERTY_HINT_TYPE_STRING
				and info.get("hint_string") == expected[name][1], "%s metadata %s" % [name, str(info)])
	holder.set("ratios", [0.5, 1.25])
	holder.set("flags", [true, false, true])
	holder.set("words", ["red", "green"])
	holder.set("members", [a, b])
	holder.set("counts", {"x": 2, "y": 5})
	holder.set("switches", {"on": true, "off": false})
	holder.set("labels", {"k": "v"})
	holder.set("anchors", {"home": a})
	var summary := "ratios=1.75 flags=2/3 words=red+green members=A+B counts=x:2,y:5 switches=off:false,on:true labels=k:v anchors=home:A"
	_check(holder.call("kotlin_summary") == summary, "Kotlin read %s" % holder.call("kotlin_summary"))
	_check(holder.get("words") == ["red", "green"] and holder.get("members") == [a, b] and holder.get("counts") == {"x": 2, "y": 5},
		"the reads back are %s / %s / %s" % [holder.get("words"), holder.get("members"), holder.get("counts")])
	# Wrong element types: each refused, every field unchanged.
	holder.set("ratios", ["x"])
	holder.set("flags", [1])
	holder.set("words", [3])
	holder.set("members", [Resource.new()])
	holder.set("counts", {"x": "two"})
	holder.set("switches", {"on": 1})
	holder.set("labels", {"k": 9})
	holder.set("anchors", {"home": b})
	_check(holder.call("kotlin_summary") == summary, "a wrong element type was written: %s" % holder.call("kotlin_summary"))
	# Matrix 2.6 — List<Int>/List<Byte>/Map<String, Short>/Map<String, Float>: INT/FLOAT element metadata, a write the
	# Kotlin field holds at its declared width, an out-of-range or wrong-typed element refusing the whole write.
	var narrow := {"tallies": [TYPE_ARRAY, "2:"], "octets": [TYPE_ARRAY, "2:"], "levels": [TYPE_DICTIONARY, "4:;2:"],
		"weights": [TYPE_DICTIONARY, "4:;3:"]}
	for name in narrow:
		var info := _prop(holder, name)
		_check(info.get("type") == narrow[name][0] and info.get("hint") == PROPERTY_HINT_TYPE_STRING
				and info.get("hint_string") == narrow[name][1], "%s metadata %s" % [name, str(info)])
	holder.set("tallies", [1, 2, 40])
	holder.set("octets", [-128, 127])
	holder.set("levels", {"a": 300, "b": -2})
	holder.set("weights", {"w": 0.1})
	var narrow_summary := "tallies=43 octets=-128+127 levels=a:300,b:-2 weights=w:0.1"
	_check(holder.call("kotlin_narrow_summary") == narrow_summary, "Kotlin read the narrow containers as %s" % holder.call("kotlin_narrow_summary"))
	var tallies_back: Array = holder.get("tallies")
	_check(tallies_back == [1, 2, 40] and tallies_back.is_typed() and tallies_back.get_typed_builtin() == TYPE_INT, "tallies read back as %s" % str(tallies_back))
	_check(holder.get("weights")["w"] != 0.1 and is_equal_approx(holder.get("weights")["w"], 0.1), "weights were not narrowed: %s" % str(holder.get("weights")))
	holder.set("tallies", [1, 1 << 40])
	holder.set("octets", [128])
	holder.set("levels", {"a": 40000})
	holder.set("weights", {"w": "heavy"})
	_check(holder.call("kotlin_narrow_summary") == narrow_summary, "an out-of-range or wrong element was written: %s" % holder.call("kotlin_narrow_summary"))
	# Matrix 1.4 — List<Vector2>/List<Vector3>/List<Color> exports: typed element metadata, writes Kotlin holds, a
	# wrong-kind element (a Vector2i in a Vector2 list) refusing the whole write, and the reload below.
	var math := {"waypoints": [TYPE_ARRAY, "5:"], "corners": [TYPE_ARRAY, "9:"], "palette": [TYPE_ARRAY, "20:"]}
	for name in math:
		var info := _prop(holder, name)
		_check(info.get("type") == math[name][0] and info.get("hint") == PROPERTY_HINT_TYPE_STRING
				and info.get("hint_string") == math[name][1], "%s metadata %s" % [name, str(info)])
	holder.set("waypoints", [Vector2(1, 2), Vector2(3.5, -4)])
	holder.set("corners", [Vector3(1, 2, 3)])
	holder.set("palette", [Color(1, 0, 0, 1), Color(0, 0.5, 1, 0.25)])
	var math_summary := "waypoints=1.0,2.0+3.5,-4.0 corners=1.0,2.0,3.0 palette=1.0,0.0,0.0,1.0+0.0,0.5,1.0,0.25"
	_check(holder.call("kotlin_math_summary") == math_summary, "Kotlin read the math lists as %s" % holder.call("kotlin_math_summary"))
	var waypoints_back: Array = holder.get("waypoints")
	_check(waypoints_back == [Vector2(1, 2), Vector2(3.5, -4)] and waypoints_back.is_typed() and waypoints_back.get_typed_builtin() == TYPE_VECTOR2,
		"waypoints read back as %s" % str(waypoints_back))
	holder.set("waypoints", [Vector2(1, 2), Vector2i(3, 4)])
	holder.set("corners", ["x"])
	holder.set("palette", [Vector3(1, 1, 1)])
	_check(holder.call("kotlin_math_summary") == math_summary, "a wrong-kind math element was written: %s" % holder.call("kotlin_math_summary"))
	# Matrix 1.4 (P5-80) — the other math structs as list elements.
	var more := {"cells": "6:", "areas": "7:", "frames": "11:"}
	for name in more:
		var info := _prop(holder, name)
		_check(info.get("hint") == PROPERTY_HINT_TYPE_STRING and info.get("hint_string") == more[name], "%s metadata %s" % [name, str(info)])
	holder.set("cells", [Vector2i(1, 2), Vector2i(-3, 4)])
	holder.set("areas", [Rect2(1, 2, 3, 4)])
	holder.set("frames", [Transform2D(0.0, Vector2(5, 6))])
	var more_summary := "cells=1,2+-3,4 areas=1.0,2.0,3.0,4.0 frames=5.0,6.0"
	_check(holder.call("kotlin_more_math") == more_summary, "Kotlin read the other math lists as %s" % holder.call("kotlin_more_math"))
	var cells_back: Array = holder.get("cells")
	_check(cells_back == [Vector2i(1, 2), Vector2i(-3, 4)] and cells_back.get_typed_builtin() == TYPE_VECTOR2I, "cells read back as %s" % str(cells_back))
	holder.set("cells", [Vector2(1, 2)])
	_check(holder.call("kotlin_more_math") == more_summary, "a Vector2 entered a List<Vector2i>: %s" % holder.call("kotlin_more_math"))
	_check(holder.call("kotlin_cells_total", [Vector2i(1, 2), Vector2i(10, 20)]) == "11,22", "kotlin_cells_total answered %s" % holder.call("kotlin_cells_total", [Vector2i(1, 2), Vector2i(10, 20)]))
	var turns: Array = holder.call("kotlin_turns", 2)
	_check(turns == [Quaternion(0, 0, 0, 1), Quaternion(0, 0, 1, 1)], "kotlin_turns answered %s" % str(turns))
	# Matrix 1.4 (P5-85) — math structs as dictionary values.
	var maps := {"anchorsAt": "4:;5:", "tints": "4:;20:"}
	for name in maps:
		var info := _prop(holder, name)
		_check(info.get("type") == TYPE_DICTIONARY and info.get("hint_string") == maps[name], "%s metadata %s" % [name, str(info)])
	holder.set("anchorsAt", {"home": Vector2(1, 2), "away": Vector2(-3, 4)})
	holder.set("tints", {"red": Color(1, 0, 0, 1)})
	var maps_summary := "anchorsAt=away:-3.0,4.0,home:1.0,2.0 tints=red:1.0,0.0,0.0,1.0"
	_check(holder.call("kotlin_math_maps") == maps_summary, "Kotlin read the math maps as %s" % holder.call("kotlin_math_maps"))
	holder.set("anchorsAt", {"home": Vector2i(1, 2)})
	holder.set("tints", {"red": "crimson"})
	_check(holder.call("kotlin_math_maps") == maps_summary, "a wrong-kind map value was written: %s" % holder.call("kotlin_math_maps"))
	_check(holder.call("kotlin_cell_span", {"a": Vector2i(2, 3), "b": Vector2i(4, 5)}) == "a=6,b=20",
		"kotlin_cell_span answered %s" % holder.call("kotlin_cell_span", {"a": Vector2i(2, 3), "b": Vector2i(4, 5)}))
	var boxes: Dictionary = holder.call("kotlin_boxes")
	_check(boxes == {"a": Rect2(1, 2, 3, 4)}, "kotlin_boxes answered %s" % str(boxes))
	# P5-93 (matrix 3.4) — Resource-class containers: typed metadata, writes Kotlin holds as wrappers, one engine
	# reference per element owned by the property (the resource outlives GDScript dropping it), a wrong class or a
	# null in the non-nullable list refusing the whole write, an empty slot in `List<Texture2D?>`, a `List<Texture2D>`
	# argument assigned to the export, the references given back on clear, and the reload below.
	var res := {"skins": [TYPE_ARRAY, "24/17:Texture2D"], "looks": [TYPE_DICTIONARY, "4:;24/17:LabelSettings"],
		"slots": [TYPE_ARRAY, "24/17:Texture2D"]}
	for name in res:
		var info := _prop(holder, name)
		_check(info.get("type") == res[name][0] and info.get("hint") == PROPERTY_HINT_TYPE_STRING
				and info.get("hint_string") == res[name][1], "%s metadata %s" % [name, str(info)])
	var t1 := PlaceholderTexture2D.new()
	t1.resource_name = "t1"
	var t2 := GradientTexture2D.new()
	t2.resource_name = "t2"
	var look := LabelSettings.new()
	look.font_size = 31
	var weak_t1: WeakRef = weakref(t1)
	var t1_refs := t1.get_reference_count()
	holder.set("skins", [t1, t2])
	holder.set("looks", {"title": look})
	holder.set("slots", [t2, null])
	var res_summary := "skins=t1+t2 looks=title:31 slots=t2+-"
	_check(holder.call("kotlin_resource_summary") == res_summary, "Kotlin read the resource containers as %s" % holder.call("kotlin_resource_summary"))
	_check(t1.get_reference_count() == t1_refs + 1, "the skins export did not take one reference on t1: %d -> %d" % [t1_refs, t1.get_reference_count()])
	var skins_back: Array = holder.get("skins")
	_check(skins_back == [t1, t2] and skins_back.is_typed() and skins_back.get_typed_class_name() == &"Texture2D", "skins read back as %s" % str(skins_back))
	skins_back = []
	holder.set("skins", [t1, look])
	holder.set("skins", [t1, null])
	holder.set("looks", {"title": t1})
	_check(holder.call("kotlin_resource_summary") == res_summary, "a wrong-class or null element was written: %s" % holder.call("kotlin_resource_summary"))
	_check(holder.call("kotlin_set_skins", [t2]) == 1 and holder.call("kotlin_resource_summary").begins_with("skins=t2 "),
		"a List<Texture2D> argument did not become the export: %s" % holder.call("kotlin_resource_summary"))
	_check(t1.get_reference_count() == t1_refs, "replacing skins did not give t1's reference back: %d" % t1.get_reference_count())
	holder.set("skins", [t1, t2])
	t1 = null
	_check(weak_t1.get_ref() != null, "the property did not keep t1 alive after GDScript dropped it")
	var res_kept: String = holder.call("kotlin_resource_summary")
	_check(res_kept == res_summary, "after GDScript dropped t1 Kotlin read %s" % res_kept)
	# P5-94 (matrix 3.4) — script-class containers: `List<KotlinItem>` / `Map<String, KotlinItem?>`. The hint names the
	# global class, the typed array is the engine base, an element without the script (a plain Resource) or a null in the
	# non-nullable list refuses the whole write, and Kotlin reads each element as its own script object.
	var gear_meta := {"gear": [TYPE_ARRAY, "24/17:KotlinItem"], "stash": [TYPE_DICTIONARY, "4:;24/17:KotlinItem"]}
	for name in gear_meta:
		var info := _prop(holder, name)
		_check(info.get("type") == gear_meta[name][0] and info.get("hint") == PROPERTY_HINT_TYPE_STRING
				and info.get("hint_string") == gear_meta[name][1], "%s metadata %s" % [name, str(info)])
	var item_script = load("res://scripts/kotlin_item.kt")
	var sword = item_script.new()
	sword.set("title", "sword")
	sword.set("power", 3)
	var shield = item_script.new()
	shield.set("title", "shield")
	shield.set("power", 2)
	var sword_refs: int = sword.get_reference_count()
	holder.set("gear", [sword, shield])
	holder.set("stash", {"a": sword, "b": null})
	var gear_summary := "gear=sword:3+shield:2 stash=a:sword,b:-"
	_check(holder.call("kotlin_gear_summary") == gear_summary, "Kotlin read the script containers as %s" % holder.call("kotlin_gear_summary"))
	_check(sword.get_reference_count() == sword_refs + 2, "gear+stash did not take one reference each on sword: %d -> %d" % [sword_refs, sword.get_reference_count()])
	var gear_back: Array = holder.get("gear")
	_check(gear_back == [sword, shield] and gear_back.get_typed_builtin() == TYPE_OBJECT and gear_back.get_typed_class_name() == &"Resource",
		"gear read back as %s typed %s" % [str(gear_back), gear_back.get_typed_class_name()])
	gear_back = []
	holder.set("gear", [sword, Resource.new()])
	holder.set("gear", [sword, null])
	holder.set("stash", {"a": LabelSettings.new()})
	_check(holder.call("kotlin_gear_summary") == gear_summary, "a plain Resource or a null entered the script containers: %s" % holder.call("kotlin_gear_summary"))
	var packed := PackedScene.new()
	_check(packed.pack(root) == OK and ResourceSaver.save(packed, "user://container_exports.tscn") == OK, "saving failed")
	root.free()
	var again = ResourceLoader.load("user://container_exports.tscn", "", ResourceLoader.CACHE_MODE_IGNORE).instantiate()
	add_child(again)
	var reloaded = again.get_node("Holder")
	var literal_restored := _literal_defaults_match(reloaded, literal_defaults, false)
	var extra_restored := _literal_defaults_match(reloaded, extra_defaults, false)
	var extra_persisted: bool = reloaded.get("unsignedLimits") == {"keep": 9223372036854775806} \
		and reloaded.get("namedRoles") == {"lead": &"navigator"}
	print("CONTAINER_UNSIGNED_NAME_DEFAULTS seeded=", extra_seeded, " rejected=", extra_rejected,
		" restored=", extra_restored, " persisted=", extra_persisted)
	_check(extra_seeded and extra_rejected and extra_restored and extra_persisted,
		"unsigned or StringName container defaults failed initialization, rejection, revert or reload")
	print("CONTAINER_LITERAL_DEFAULTS seeded=", literal_initial, " restored=", literal_restored)
	_check(literal_initial and literal_restored, "typed literal container defaults or detached revert values differed")
	_check(reloaded.call("kotlin_summary") == summary, "after reload Kotlin read %s" % reloaded.call("kotlin_summary"))
	_check(reloaded.call("kotlin_math_maps") == maps_summary, "after reload Kotlin read the math maps as %s" % reloaded.call("kotlin_math_maps"))
	_check(reloaded.call("kotlin_more_math") == more_summary, "after reload Kotlin read the other math lists as %s" % reloaded.call("kotlin_more_math"))
	_check(reloaded.call("kotlin_math_summary") == math_summary, "after reload Kotlin read the math lists as %s" % reloaded.call("kotlin_math_summary"))
	_check(reloaded.call("kotlin_narrow_summary") == narrow_summary, "after reload Kotlin read the narrow containers as %s" % reloaded.call("kotlin_narrow_summary"))
	_check(reloaded.get("members")[0] == again.get_node("A") and reloaded.get("anchors")["home"] == again.get_node("A"),
		"the node elements did not resolve into the reloaded scene")
	# Script resources are saved inline with their script, so the reloaded elements are KotlinItem instances again.
	_check(reloaded.call("kotlin_gear_summary") == gear_summary, "after reload Kotlin read the script containers as %s" % reloaded.call("kotlin_gear_summary"))
	var res_again: String = reloaded.call("kotlin_resource_summary")
	# Built-in resources are saved inline in the scene (names included), so the reloaded copies read the same.
	_check(res_again == res_summary, "after reload Kotlin read the resource containers as %s" % res_again)
	# The reloaded t1 copy is referenced only by the `skins` property: clearing it from Kotlin frees the resource.
	var weak_again: WeakRef = weakref(reloaded.get("skins")[0])
	_check(reloaded.call("kotlin_clear_resources") == "cleared" and weak_again.get_ref() == null,
		"clearing the export did not give the last reference back: %s" % str(weak_again.get_ref()))
	again.free()
	DirAccess.remove_absolute(ProjectSettings.globalize_path("user://container_exports.tscn"))
	print("CONTAINER_EXPORT_RESULT failures=", failures)
	preload("res://scene/probe_result.gd").finish(get_tree(), "container_export_probe", failures)
