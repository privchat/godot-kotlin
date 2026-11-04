extends Node

# B3 — objects and containers as `@Export` properties.
#
# What this driver measures, in the order the review criteria ask for it:
#
#   ① `_object_hold`  — a `RefCounted` value written through `Object::set` is held by the property, not by the
#      caller: the caller drops its last reference and the object lives, and replace / null / host `free()` /
#      host re-`set_script` each hand the old reference back. A node property is the *ownership* question, so it
#      is proved in `_scene_roundtrip` instead — nodes have no reference count to hold.
#   ② `_refused_writes` — a refused write costs the property nothing (old value and old lease both survive), and
#      re-assigning the same resource N times leaves one lease, not N.
#   ③ `_scene_roundtrip` — the saved scene carries `NodePath`s, the original scene is destroyed, and the reopened
#      one resolves the reference into the *new* scene's node. Old ids are asserted dead first, so a same-process
#      id could not pass this.
#   ④ `_containers` — element rules, typed read-back, replacement cleanup, empty/null/illegal elements, defaults.
#   ⑤ `_metadata` and `_editor_contract` — one table feeds the runtime list, the revert channel and the
#      `Script`-level lists the Inspector and UndoRedo read; every shape is compared against a GDScript twin
#      declared in this same file.
#
# The engine side is not guessed: the shapes are what `modules/gdscript/gdscript_parser.cpp:4810-4831` and
# :4945-4955 produce, and the save/load behaviour is `scene/resources/packed_scene.cpp:964-1085` (pack, which
# turns a `PROPERTY_HINT_NODE_TYPE` object or a `24/34:` element into a `NodePath`) and :673-720 (instantiate,
# which only turns those paths back into nodes when the container it reads is genuinely typed).
#
# The connections case is in `_scene_roundtrip` too, because it is the same proof: `CONNECT_PERSIST` is saved,
# the original scene is destroyed, and the reopened node still fires. A flag bit read back from a live
# connection is not this claim, and the editor's Connections panel is still a separate GUI acceptance (#18).

const KT_PATH := "res://scripts/export_holder.kt"
const SAVED_BAG := "user://export_bag.tscn"

# The GDScript twins. Same names minus the prefix, same declared shapes, so the engine's own parser produces the
# metadata the generator claims to match.
@export var twin_label: String = "exportholder"
@export var twin_count: int = 4
@export var twin_ratio: float = 0.5
@export var twin_armed: bool = true
@export var twin_target: Node2D
@export var twin_anchor: Node
@export var twin_style: Resource
@export var twin_queue: Array[int] = []
@export var twin_rates: Dictionary[String, float] = {}
@export var twin_allies: Array[Node2D] = []
@export var twin_pack: Array[Resource] = []
@export var twin_buddies: Dictionary[String, Node] = {}
@export var twin_styles: Dictionary[String, Resource] = {}

# [kotlin name, twin name, our hint_string, our class_name, twin hint_string, twin class_name]
# Every column is a measurement, not a claim: the four metadata fields are pinned for both sides, so the three rows
# where our shape names `RefCounted` and GDScript can only name `Resource` show up as data instead of as a branch.
# 4.8-beta2 spells the property-list key `class_name`; the container rows have an empty class on both sides because
# an ARRAY or DICTIONARY property names its element class inside `hint_string`, never in `class_name`.
const PAIRS := [
	["label", "twin_label", "", "", "", ""],
	["count", "twin_count", "", "", "", ""],
	["ratio", "twin_ratio", "", "", "", ""],
	["armed", "twin_armed", "", "", "", ""],
	["target", "twin_target", "Node2D", "Node2D", "Node2D", "Node2D"],
	["anchor", "twin_anchor", "Node", "Node", "Node", "Node"],
	["style", "twin_style", "RefCounted", "RefCounted", "Resource", "Resource"],
	["queue", "twin_queue", "2:", "", "2:", ""],
	["rates", "twin_rates", "4:;3:", "", "4:;3:", ""],
	["allies", "twin_allies", "24/34:Node2D", "", "24/34:Node2D", ""],
	["pack", "twin_pack", "24/17:RefCounted", "", "24/17:Resource", ""],
	["buddies", "twin_buddies", "4:;24/34:Node", "", "4:;24/34:Node", ""],
	["styles", "twin_styles", "4:;24/17:RefCounted", "", "4:;24/17:Resource", ""],
]

var failures := 0
var loader = null
var loader_registered := false
var script_res = null
var holder = null
var slot_a = null
var slot_b = null
var begin := ""

func _ready() -> void:
	print("EXPORT_BEGIN godot=", Engine.get_version_info().get("string", "?"))
	begin = _script_probe()
	loader = KotlinFormatLoader.new()
	if loader != null:
		ResourceLoader.add_resource_format_loader(loader)
		loader_registered = true
	script_res = ResourceLoader.load(KT_PATH)
	_check(script_res != null and script_res.get_class() == "KotlinScript", "a",
		"the .kt did not load as a Script resource: %s" % str(script_res))
	if script_res == null:
		_finish()
		return
	holder = Node2D.new()
	holder.name = "Holder"
	holder.set_script(script_res)
	add_child(holder)
	slot_a = Node2D.new()
	slot_a.name = "SlotA"
	holder.add_child(slot_a)
	slot_b = Node2D.new()
	slot_b.name = "SlotB"
	holder.add_child(slot_b)

	_metadata()
	_revert()
	_object_hold()
	_refused_writes()
	_containers()
	_editor_contract()
	_scene_roundtrip()
	# P0-2 owns its own host and awaits frames for the argument wrappers to drain, so it is awaited like `_direct_field`.
	await _kotlin_ownership()
	# `_direct_field` awaits a frame to observe a deferred call, so it has to be awaited here rather than fired and
	# forgotten; the ledgers are read after it finishes.
	await _direct_field()
	# The deferred construction-reference hook drains on a later frame, so the ledgers have to be read after one
	# more process frame or a reference released this frame still looks live.
	await get_tree().process_frame
	await get_tree().process_frame
	_ledgers()
	_finish()

# --- ⑤ the published shape, against a GDScript twin --------------------------------------------------------

func _metadata() -> void:
	for pair in PAIRS:
		var ours = _prop(holder, pair[0])
		var twin = _prop(self, pair[1])
		_check(ours != null, "b", "get_property_list() has no %s entry" % pair[0])
		_check(twin != null, "b", "the twin has no %s entry" % pair[1])
		if ours == null or twin == null:
			continue
		_check(int(ours["type"]) == int(twin["type"]), "b",
			"%s is type %s, the twin is %s" % [pair[0], str(ours["type"]), str(twin["type"])])
		_check(int(ours["hint"]) == int(twin["hint"]), "b",
			"%s is hint %s, the twin is %s" % [pair[0], str(ours["hint"]), str(twin["hint"])])
		_check(int(ours["usage"]) == int(twin["usage"]), "b",
			"%s is usage %s, the twin is %s" % [pair[0], str(ours["usage"]), str(twin["usage"])])
		_check(int(ours["usage"]) & PROPERTY_USAGE_STORAGE != 0, "b", "%s is not saved" % pair[0])
		_check(int(ours["usage"]) & PROPERTY_USAGE_EDITOR != 0, "b", "%s is not in the Inspector" % pair[0])
		_check(int(ours["usage"]) & PROPERTY_USAGE_SCRIPT_VARIABLE != 0, "b",
			"%s does not say it is a script variable" % pair[0])
		_check(str(ours["hint_string"]) == pair[2], "b",
			"%s hint_string is %s, expected %s" % [pair[0], str(ours["hint_string"]), pair[2]])
		_check(str(ours["class_name"]) == pair[3], "b",
			"%s class is %s, expected %s" % [pair[0], str(ours["class_name"]), pair[3]])
		_check(str(twin["hint_string"]) == pair[4], "b",
			"%s twin hint_string is %s, expected %s" % [pair[1], str(twin["hint_string"]), pair[4]])
		_check(str(twin["class_name"]) == pair[5], "b",
			"%s twin class is %s, expected %s" % [pair[1], str(twin["class_name"]), pair[5]])
		if pair[3] != pair[5]:
			# The one documented deviation: our shape names the declared Kotlin class, and GDScript's parser accepts
			# only a Resource or a Node as an export class, so `RefCounted?` has no twin spelling at all.
			_check(pair[4].contains("Resource"), "b", "%s deviates without a Resource twin" % pair[0])
	var order = _index(holder, "target")
	_check(order > _index(holder, "armed"), "b", "target is not listed after the scalars")
	_check(_index(holder, "position") >= 0, "b", "the node's own ClassDB properties vanished from the list")
	_check(_index(holder, "script") < _index(holder, "label"), "b", "script is not listed before the exports")

	# One successful write per scalar, so the table-attribution cell in `_ledgers` can name all thirteen and the
	# Inspector's own path — `set`, then read the field back — is shown for each of them.
	holder.set("label", "checked")
	holder.set("count", 9)
	holder.set("armed", false)
	holder.set("anchor", slot_b)
	_check(holder.get("label") == "checked", "b", "the string write did not land: %s" % str(holder.get("label")))
	_check(holder.get("count") == 9, "b", "the int write did not land")
	_check(holder.get("armed") == false, "b", "the bool write did not land")
	_check(holder.call("kotlin_anchor_id") == slot_b.get_instance_id(), "b", "the node write did not land")
	var written = str(holder.call("kotlin_state"))
	_check(written.contains("label=checked count=9"), "b",
		"the fields did not follow the engine writes: %s" % written)

# --- ① the revert default, which is what the Inspector's revert button restores ---------------------------

func _revert() -> void:
	for pair in PAIRS:
		_check(holder.property_can_revert(pair[0]), "c", "%s cannot revert" % pair[0])
	_check(holder.property_get_revert("label") == "exportholder", "c",
		"the string default is %s" % str(holder.property_get_revert("label")))
	_check(holder.property_get_revert("count") == 4, "c",
		"the int default is %s" % str(holder.property_get_revert("count")))
	_check(holder.property_get_revert("armed") == true, "c",
		"the bool default is %s" % str(holder.property_get_revert("armed")))
	_check(holder.property_get_revert("target") == null, "c",
		"the node default is %s, expected null" % str(holder.property_get_revert("target")))
	_check(holder.property_get_revert("style") == null, "c", "the resource default is not null")
	holder.set("target", slot_a)
	holder.set("allies", [slot_a, slot_b])
	holder.set("buddies", {"lead": slot_a})
	_check(holder.property_get_revert("target") == null, "c", "revert answered the live node")
	var back = holder.property_get_revert("allies")
	_check(back is Array and back.size() == 0, "c", "the array default is %s" % str(back))
	_check(back.get_typed_builtin() == TYPE_OBJECT, "c", "the array default lost its element type")
	_check(str(back.get_typed_class_name()) == "Node2D", "c",
		"the array default class is %s" % str(back.get_typed_class_name()))
	var dback = holder.property_get_revert("buddies")
	_check(dback is Dictionary and dback.size() == 0, "c", "the dictionary default is %s" % str(dback))
	_check(dback.get_typed_value_builtin() == TYPE_OBJECT, "c", "the dictionary default lost its value type")
	_check(str(dback.get_typed_value_class_name()) == "Node", "c",
		"the dictionary default class is %s" % str(dback.get_typed_value_class_name()))
	holder.set("target", null)
	holder.set("allies", [])
	holder.set("buddies", {})

# --- ① the property holds the reference, and every hand-off gives it back ---------------------------------

func _object_hold() -> void:
	var before = _script_probe()
	var first = LabelSettings.new()
	var first_id = first.get_instance_id()
	holder.set("style", first)
	_check(holder.get("style") == first, "d1", "the property does not read back the resource it was given")
	var held = _refs(holder)
	_check(held == 2, "d1", "expected the caller plus the property lease (2), got %d" % held)
	first = null
	_check(is_instance_id_valid(first_id), "d1",
		"the property did not hold the resource once the caller dropped its last reference")
	_check(_refs(holder) == 1, "d1", "the lease is not the single reference left")
	_check(_value(_script_probe(), "owned_live=") == _value(before, "owned_live=") + 1.0, "d1",
		"the lease took a reference without registering one")

	var second = LabelSettings.new()
	var second_id = second.get_instance_id()
	holder.set("style", second)
	_check(not is_instance_id_valid(first_id), "d1", "replacing the value kept the old reference alive")
	_check(holder.call("kotlin_style_id") == second_id, "d1", "the replacement did not reach the field")
	second = null
	_check(is_instance_id_valid(second_id), "d1", "the caller's release outlived the replacement's lease")
	holder.set("style", null)
	_check(not is_instance_id_valid(second_id), "d1", "clearing the property kept the resource alive")
	_check(holder.get("style") == null, "d1", "a cleared resource still reads back as an object")
	_check(_value(_script_probe(), "owned_live=") == _value(before, "owned_live="), "d1",
		"the ledger still counts a lease the property gave back")

	var doomed = Node2D.new()
	doomed.set_script(script_res)
	var host_ref = LabelSettings.new()
	var host_ref_id = host_ref.get_instance_id()
	doomed.set("style", host_ref)
	host_ref = null
	_check(is_instance_id_valid(host_ref_id), "d1", "the host that was about to die did not hold its resource")
	doomed.free()
	_check(not is_instance_id_valid(host_ref_id), "d1",
		"the host was destroyed but its property lease was not given back")

	var swapped = Node2D.new()
	swapped.set_script(script_res)
	var swap_ref = LabelSettings.new()
	var swap_ref_id = swap_ref.get_instance_id()
	swapped.set("style", swap_ref)
	swap_ref = null
	_check(is_instance_id_valid(swap_ref_id), "d1", "the pre-swap host did not hold its resource")
	swapped.set_script(null)
	_check(not is_instance_id_valid(swap_ref_id), "d1",
		"re-scripting the host kept the old instance's lease")
	_check(swapped.get("style") == null, "d1", "the new instance inherited the old property value")
	swapped.set_script(script_res)
	_check(swapped.get("style") == null, "d1", "the re-attached instance is not back at its defaults")
	swapped.free()

# --- ② a refused write, and the same resource written twice -----------------------------------------------

func _refused_writes() -> void:
	var keep = LabelSettings.new()
	var keep_id = keep.get_instance_id()
	holder.set("style", keep)
	keep = null
	_check(is_instance_id_valid(keep_id), "d2", "the setup lease did not take hold")

	var wrong = Node2D.new()
	var mark = _script_probe()
	holder.set("style", wrong)
	var after = _script_probe()
	_check(_delta(mark, after, "prop_set_fail=") == 1.0, "d2", "a Node written to a RefCounted export was accepted")
	_check(_delta(mark, after, "prop_set_ok=") == 0.0, "d2", "the refused set also counted as a success")
	_check(holder.call("kotlin_style_id") == keep_id, "d2", "the refused write replaced the stored resource")
	_check(_refs(holder) == 1, "d2", "the refused write lost the old reference")
	wrong.free()

	var notanode = LabelSettings.new()
	mark = _script_probe()
	holder.set("target", notanode)
	after = _script_probe()
	_check(_delta(mark, after, "prop_set_fail=") == 1.0, "d2", "a Resource written to a Node export was accepted")
	_check(holder.call("kotlin_target_id") == 0, "d2", "the refused node write changed the field")
	notanode = null

	mark = _script_probe()
	holder.set("target", 5)
	after = _script_probe()
	_check(_delta(mark, after, "prop_set_fail=") == 1.0, "d2", "an INT written to a node export was accepted")

	mark = _script_probe()
	var stored_count = holder.get("count")
	holder.set("count", "4")
	after = _script_probe()
	_check(_delta(mark, after, "prop_set_fail=") == 1.0, "d2", "a String written to an INT export was accepted")
	_check(holder.get("count") == stored_count, "d2",
		"the refused scalar write changed the field from %s to %s" % [str(stored_count), str(holder.get("count"))])

	mark = _script_probe()
	holder.set("ratio", 3)
	after = _script_probe()
	_check(_delta(mark, after, "prop_set_ok=") == 1.0, "d2", "the lossless INT -> FLOAT write was refused")
	_check(holder.get("ratio") == 3.0, "d2", "the widened write did not land")
	holder.set("ratio", 0.5)

	# The same resource, eight times: the count goes 1 -> 2 inside the take and back inside the swap, so it never
	# reaches zero and the property never holds more than the one lease it started with.
	var repeats = _script_probe()
	for i in 8:
		holder.set("style", holder.get("style"))
	var done = _script_probe()
	_check(_delta(repeats, done, "prop_set_ok=") == 8.0, "d2", "the repeated writes were not all accepted")
	_check(_refs(holder) == 1, "d2", "each identical write kept another lease")
	_check(_value(done, "owned_live=") == _value(repeats, "owned_live="), "d2",
		"the owned ledger grew with the repeats")
	_check(holder.call("kotlin_style_id") == keep_id, "d2", "re-assigning the same resource changed the value")
	holder.set("style", null)
	_check(not is_instance_id_valid(keep_id), "d2", "the final clear did not give the last lease back")

# --- ④ containers: element rules, typing, replacement cleanup ---------------------------------------------

func _containers() -> void:
	holder.set("queue", [1, 2, 3])
	_check(holder.call("kotlin_queue_sum") == 6, "e1", "the list did not reach the field")
	_check(holder.call("kotlin_queue_size") == 3, "e1", "the list size is wrong")
	var typed = holder.get("queue")
	_check(typed.get_typed_builtin() == TYPE_INT, "e1", "the array the engine reads is not typed INT")
	var mark = _script_probe()
	holder.set("queue", [1, "x"])
	var after = _script_probe()
	_check(_delta(mark, after, "prop_set_fail=") == 1.0, "e1", "a String element in an INT list was accepted")
	_check(holder.call("kotlin_queue_sum") == 6, "e1", "the bad element replaced the stored list")
	mark = _script_probe()
	holder.set("queue", null)
	after = _script_probe()
	_check(_delta(mark, after, "prop_set_fail=") == 1.0, "e1", "null written to a list was accepted")
	_check(holder.call("kotlin_queue_size") == 3, "e1", "the null write cleared the list")
	holder.set("queue", [])
	_check(holder.call("kotlin_queue_size") == 0, "e1", "the empty list did not land")
	_check(holder.get("queue").get_typed_builtin() == TYPE_INT, "e1", "an empty list lost its element type")
	holder.set("queue", [4, 5])
	_check(holder.call("kotlin_queue_sum") == 9, "e1", "a replacement list did not land")

	holder.set("rates", {"a": 1.5, "b": 2.5})
	_check(holder.call("kotlin_rates_sum") == 4.0, "e2", "the map did not reach the field")
	var dict = holder.get("rates")
	_check(dict.get_typed_key_builtin() == TYPE_STRING, "e2", "the map keys are not typed STRING")
	_check(dict.get_typed_value_builtin() == TYPE_FLOAT, "e2", "the map values are not typed FLOAT")
	mark = _script_probe()
	holder.set("rates", {"a": "x"})
	after = _script_probe()
	_check(_delta(mark, after, "prop_set_fail=") == 1.0, "e2", "a String value in a FLOAT map was accepted")
	_check(holder.call("kotlin_rates_sum") == 4.0, "e2", "the bad value replaced the stored map")
	mark = _script_probe()
	holder.set("rates", {"c": 1})
	after = _script_probe()
	_check(_delta(mark, after, "prop_set_ok=") == 1.0, "e2", "the lossless INT value was refused")
	_check(holder.call("kotlin_rates_size") == 1, "e2", "the widened map did not replace the old one")
	holder.set("rates", {})
	_check(holder.call("kotlin_rates_size") == 0, "e2", "the empty map did not land")

	holder.set("allies", [slot_a, slot_b])
	var want = "%d-%d" % [slot_a.get_instance_id(), slot_b.get_instance_id()]
	_check(holder.call("kotlin_allies_text") == want, "e3", "the node list is %s, expected %s" % [
		str(holder.call("kotlin_allies_text")), want])
	var allies = holder.get("allies")
	_check(allies.get_typed_builtin() == TYPE_OBJECT, "e3", "the node array is not typed OBJECT")
	_check(str(allies.get_typed_class_name()) == "Node2D", "e3",
		"the node array class is %s" % str(allies.get_typed_class_name()))
	_check(allies[0] == slot_a and allies[1] == slot_b, "e3", "the node array read back the wrong nodes")
	var loose = LabelSettings.new()
	mark = _script_probe()
	holder.set("allies", [slot_a, loose])
	after = _script_probe()
	_check(_delta(mark, after, "prop_set_fail=") == 1.0, "e3", "a Resource element in a Node2D list was accepted")
	_check(holder.call("kotlin_allies_text") == want, "e3", "the bad element replaced the stored list")
	# A RefCounted has no `free()` — dropping the last reference is what ends it.
	loose = null

	holder.set("buddies", {"lead": slot_a, "rear": slot_b})
	var bpattern = "lead:%d-rear:%d" % [slot_a.get_instance_id(), slot_b.get_instance_id()]
	_check(holder.call("kotlin_buddies_text") == bpattern, "e4",
		"the node map is %s, expected %s" % [str(holder.call("kotlin_buddies_text")), bpattern])
	var buddies = holder.get("buddies")
	_check(buddies.get_typed_value_builtin() == TYPE_OBJECT, "e4", "the node map values are not typed OBJECT")
	_check(str(buddies.get_typed_value_class_name()) == "Node", "e4",
		"the node map value class is %s" % str(buddies.get_typed_value_class_name()))
	_check(buddies["lead"] == slot_a, "e4", "the map read back the wrong node")
	var bad_value = LabelSettings.new()
	mark = _script_probe()
	holder.set("buddies", {"lead": bad_value})
	after = _script_probe()
	_check(_delta(mark, after, "prop_set_fail=") == 1.0, "e4", "a Resource value in a Node map was accepted")
	_check(holder.call("kotlin_buddies_text") == bpattern, "e4", "the bad value replaced the stored map")
	bad_value = null

	# The resource containers: the property has to hold each element, and replacing the container has to drop the
	# elements it no longer names.
	var before = _script_probe()
	var one = LabelSettings.new()
	var two = LabelSettings.new()
	var one_id = one.get_instance_id()
	var two_id = two.get_instance_id()
	holder.set("pack", [one, two])
	one = null
	two = null
	_check(is_instance_id_valid(one_id) and is_instance_id_valid(two_id), "e5",
		"the list did not hold its elements after the caller dropped them")
	_check(holder.call("kotlin_pack_text") == "%d/1-%d/1" % [one_id, two_id], "e5",
		"the element counts are %s, expected one lease each" % str(holder.call("kotlin_pack_text")))
	_check(_value(_script_probe(), "owned_live=") == _value(before, "owned_live=") + 2.0, "e5",
		"a two-element list did not take two leases")
	var replacement = LabelSettings.new()
	var replacement_id = replacement.get_instance_id()
	mark = _script_probe()
	holder.set("pack", [replacement])
	after = _script_probe()
	_check(_delta(mark, after, "prop_set_ok=") == 1.0, "e5", "the replacement list was refused")
	_check(not is_instance_id_valid(one_id) and not is_instance_id_valid(two_id), "e5",
		"replacing the list kept both dropped elements alive")
	_check(is_instance_id_valid(replacement_id), "e5", "the replacement element died with the old ones")
	replacement = null
	_check(holder.call("kotlin_pack_text") == "%d/1" % replacement_id, "e5",
		"the replacement list is %s" % str(holder.call("kotlin_pack_text")))
	_check(_value(after, "owned_live=") == _value(before, "owned_live=") + 1.0, "e5",
		"the ledger still counts the replaced elements")
	var stray = Node2D.new()
	mark = _script_probe()
	holder.set("pack", [stray])
	after = _script_probe()
	_check(_delta(mark, after, "prop_set_fail=") == 1.0, "e5", "a node in a RefCounted list was accepted")
	_check(holder.call("kotlin_pack_text") == "%d/1" % replacement_id, "e5",
		"the refused element replaced the stored list")
	stray.free()
	_check(is_instance_id_valid(replacement_id), "e5", "the refused write also dropped the stored element")
	holder.set("pack", [])
	_check(not is_instance_id_valid(replacement_id), "e5", "emptying the list kept its last element alive")
	_check(_value(_script_probe(), "owned_live=") == _value(before, "owned_live="), "e5",
		"the ledger still counts an emptied list")

	var keyed = LabelSettings.new()
	var keyed_id = keyed.get_instance_id()
	holder.set("styles", {"k": keyed})
	keyed = null
	_check(is_instance_id_valid(keyed_id), "e6", "the map did not hold its value")
	_check(holder.call("kotlin_styles_text") == "k:%d/1" % keyed_id, "e6",
		"the map value is %s" % str(holder.call("kotlin_styles_text")))
	var second_keyed = LabelSettings.new()
	var second_keyed_id = second_keyed.get_instance_id()
	mark = _script_probe()
	holder.set("styles", {"k": second_keyed})
	after = _script_probe()
	_check(_delta(mark, after, "prop_set_ok=") == 1.0, "e6", "the replacement map value was refused")
	_check(not is_instance_id_valid(keyed_id), "e6", "replacing the map value kept the old one alive")
	second_keyed = null
	_check(holder.call("kotlin_styles_text") == "k:%d/1" % second_keyed_id, "e6",
		"the replacement map value is %s" % str(holder.call("kotlin_styles_text")))
	holder.set("styles", {})
	_check(not is_instance_id_valid(second_keyed_id), "e6", "emptying the map kept its last value alive")
	holder.set("allies", [])
	holder.set("buddies", {})
	holder.set("queue", [])
	holder.set("rates", {})

# --- ③ + connections: save, destroy the original, reopen, and prove the reference moved ---------------------

func _scene_roundtrip() -> void:
	var bag = Node2D.new()
	bag.name = "Bag"
	bag.set_script(script_res)
	var a = Node2D.new()
	a.name = "A"
	bag.add_child(a)
	var b = Node2D.new()
	b.name = "B"
	bag.add_child(b)
	var c = Node2D.new()
	c.name = "C"
	bag.add_child(c)
	var helper = Node2D.new()
	helper.name = "Helper"
	helper.set_script(script_res)
	bag.add_child(helper)
	# SceneState::pack() only writes the root and the nodes whose owner points into the scene, so the children
	# have to be owned by the root before packing. Without this the saved scene is one node and every NodePath
	# below resolves against a scene that never had the nodes in it.
	a.owner = bag
	b.owner = bag
	c.owner = bag
	helper.owner = bag

	var style = LabelSettings.new()
	var pack_one = LabelSettings.new()
	var pack_two = LabelSettings.new()
	var map_one = LabelSettings.new()
	var style_id = style.get_instance_id()
	var pack_one_id = pack_one.get_instance_id()
	var pack_two_id = pack_two.get_instance_id()
	var map_one_id = map_one.get_instance_id()
	bag.set("label", "saved")
	bag.set("count", 21)
	bag.set("ratio", 0.25)
	bag.set("armed", false)
	bag.set("target", a)
	bag.set("anchor", b)
	bag.set("style", style)
	bag.set("queue", [7, 8])
	bag.set("rates", {"x": 1.5})
	bag.set("allies", [a, c])
	bag.set("pack", [pack_one, pack_two])
	bag.set("buddies", {"lead": a, "rear": c})
	bag.set("styles", {"k": map_one})
	style = null
	pack_one = null
	pack_two = null
	map_one = null

	bag.connect("joined", Callable(bag, "kotlin_hit"), Object.CONNECT_PERSIST)
	bag.connect("joined", Callable(helper, "kotlin_hit"))
	bag.emit_signal("joined", 2)
	_check(_cell(bag.call("kotlin_state"), "hits=") == 2, "f",
		"the pre-save emission reached only %s" % str(bag.call("kotlin_state")))
	_check(_cell(helper.call("kotlin_state"), "hits=") == 2, "f", "the persist emission missed the helper")

	var packed = PackedScene.new()
	var pack_error = packed.pack(bag)
	_check(pack_error == OK, "f", "PackedScene.pack() failed: %s" % error_string(pack_error))
	_check(ResourceSaver.save(packed, SAVED_BAG) == OK, "f", "ResourceSaver.save() failed")
	var text := ""
	var file = FileAccess.open(SAVED_BAG, FileAccess.READ)
	if file != null:
		text = file.get_as_text()
		file.close()
	print("EXPORT_SAVED_TEXT<<<")
	print(text)
	print("EXPORT_SAVED_TEXT>>>")
	for needle in ["label = \"saved\"", "count = 21", "ratio = 0.25", "armed = false",
		"target = NodePath(\"A\")", "anchor = NodePath(\"B\")", "NodePath(\"C\")", "[7, 8]",
		"export_holder.kt", "signal=\"joined\"", "method=\"kotlin_hit\""]:
		_check(text.contains(needle), "f", "the saved scene has no %s: %s" % [needle, text])
	_check(not text.contains(str(a.get_instance_id())), "f", "the saved scene carries a live node id")
	_check(text.count("signal=\"joined\"") == 1, "f",
		"the saved scene has %d joined connections, expected only the persist one" % text.count("signal=\"joined\""))
	_check(text.count("[sub_resource") == 4, "f",
		"the saved scene has %d sub-resources, expected the four resources" % text.count("[sub_resource"))

	# Destroy the whole original scene, then prove it is really gone. Everything below has to work from the file.
	# The packed PackedScene holds Ref<Resource> to the four sub-resources it packed, so it has to be dropped
	# first or the "destroyed" resource ids survive for the wrong reason.
	packed = null
	var bag_id = bag.get_instance_id()
	var a_id = a.get_instance_id()
	var helper_id = helper.get_instance_id()
	bag.free()
	for dead in [bag_id, a_id, helper_id, style_id, pack_one_id, pack_two_id, map_one_id]:
		_check(not is_instance_id_valid(dead), "f", "id %d survived the original scene being freed" % dead)

	var scene = load(SAVED_BAG)
	_check(scene != null, "f", "the saved scene would not load back")
	if scene == null:
		return
	var reopened = scene.instantiate()
	add_child(reopened)
	var new_a = reopened.get("target")
	_check(new_a != null and new_a is Node2D, "f", "the reopened node reference is %s" % str(new_a))
	if new_a != null:
		_check(new_a == reopened.get_node("A"), "f", "target does not point at the new scene's A")
		_check(new_a.get_instance_id() != a_id, "f", "target still points at the old scene's node")
		_check(new_a.is_inside_tree(), "f", "the reference is outside the tree")
		_check(str(new_a.get_path()).ends_with("/A"), "f", "the reference path is %s" % str(new_a.get_path()))
	if new_a == null:
		# Every remaining assertion in this section reaches through the reopened tree, so bail out here rather
		# than let one missing NodePath turn into a dozen Nil-call script errors and an untracked live instance.
		reopened.free()
		_check(false, "f", "the rest of the roundtrip needs the reopened target reference")
		return
	_check(reopened.get("anchor") == reopened.get_node("B"), "f", "anchor did not resolve into the new scene")
	_check(reopened.get("label") == "saved" and reopened.get("count") == 21, "f", "the scalars did not restore")
	var allies = reopened.get("allies")
	_check(allies.size() == 2, "f", "the reopened node list has %d entries" % allies.size())
	if allies.size() == 2:
		_check(allies[0] == reopened.get_node("A") and allies[1] == reopened.get_node("C"), "f",
			"the reopened node list is %s" % str(allies))
	_check(str(allies.get_typed_class_name()) == "Node2D", "f", "the reopened node list lost its element class")
	var buddies = reopened.get("buddies")
	_check(buddies.size() == 2 and buddies["lead"] == reopened.get_node("A"), "f",
		"the reopened node map is %s" % str(buddies))
	_check(str(buddies.get_typed_value_class_name()) == "Node", "f", "the reopened node map lost its value class")
	var state = str(reopened.call("kotlin_state"))
	print("EXPORT_REOPENED_STATE=", state)
	_check(state.contains("target=" + str(new_a.get_instance_id())), "f",
		"the Kotlin field did not get the new id: %s" % state)
	_check(state.contains("allies=" + str(reopened.get_node("A").get_instance_id())), "f",
		"the Kotlin list did not get the new ids: %s" % state)
	_check(reopened.get("style") != null and reopened.get("style").get_class() == "LabelSettings", "f",
		"the reopened resource is %s" % str(reopened.get("style")))
	_check(reopened.get("style").get_instance_id() != style_id, "f",
		"the reopened scene handed back the destroyed resource")
	_check(reopened.get("pack").size() == 2 and reopened.get("styles").size() == 1, "f",
		"the reopened resource containers are %s / %s" % [str(reopened.get("pack")), str(reopened.get("styles"))])
	_check(reopened.get("pack").get_typed_class_name() == "RefCounted", "f",
		"the reopened resource list lost its element class")

	var conns = reopened.get_signal_connection_list("joined")
	_check(conns.size() == 1, "f", "the reopened scene has %d connections, expected the one persist one" % conns.size())
	if conns.size() == 1:
		_check(str(conns[0].callable.get_method()) == "kotlin_hit", "f",
			"the surviving connection calls %s" % str(conns[0].callable.get_method()))
		_check(int(conns[0]["flags"]) & Object.CONNECT_PERSIST != 0, "f",
			"the surviving connection lost its persist flag: %s" % str(conns[0]))
		_check(conns[0].callable.get_object() == reopened, "f",
			"the surviving connection does not target the reopened root")
	_check(reopened.is_connected("joined", Callable(reopened, "kotlin_hit")), "f",
		"is_connected says the persisted connection is not there")
	_check(not reopened.is_connected("joined", Callable(reopened.get_node("Helper"), "kotlin_hit")),
		"f", "the unpersisted connection came back too")
	reopened.emit_signal("joined", 5)
	_check(_cell(reopened.call("kotlin_state"), "hits=") == 5, "f",
		"emitting after the reopen did not reach the handler: %s" % str(reopened.call("kotlin_state")))
	_check(_cell(reopened.get_node("Helper").call("kotlin_state"), "hits=") == 0, "f",
		"the unpersisted handler ran after the reopen")
	reopened.emit_signal("joined", 3)
	_check(_cell(reopened.call("kotlin_state"), "hits=") == 8, "f", "the connection stopped after one emission")
	reopened.free()

# --- P0-2: the Kotlin-side field write, which no `set()` callback announces ----------------------------------
#
# The g group above measures what a Kotlin-side write costs the *reader*. This one measures what it costs the
# *owner*, and the shape of every case is the same three steps: let the engine's `set` install a reference the
# property holds on its own, drop every GDScript-side reference so the lease is the only thing keeping the resource
# alive, then change the field from Kotlin and assert the resource **dies there** — with the host alive throughout,
# because "the ledger zeroes out when the host dies" is precisely the answer this group exists to reject.
#
# Liveness is read through `is_instance_id_valid` rather than through a reference count: a count read from GDScript
# also carries the Variant that read it, which is the reason `_refs()` goes through the script's own field instead.
# The `prop_reconcile_*` cells name the direction the ledger moved, so a case that passes for the wrong reason —
# a re-take instead of a kept ticket, a drop that never happened — fails on its own line.
#
# The two-frame waits are the *argument wrapper's* reference draining: a `RefCounted` handed to a Kotlin method
# arrives as a wrapper holding one, released by the deferred construction-reference hook on a later frame. The lease
# under measurement is taken inside the call, so it is already installed before the first wait.

func _kotlin_ownership() -> void:
	var group_mark = _script_probe()
	var host = Node2D.new()
	host.name = "Ownership"
	host.set_script(script_res)
	add_child(host)

	# k1 — the engine's `set` holds A, Kotlin clears the field, and A comes back before the call returns.
	var a = LabelSettings.new()
	var a_id = a.get_instance_id()
	host.set("style", a)
	a = null
	_check(is_instance_id_valid(a_id), "k1", "the engine channel did not hold A on its own")
	var mark = _script_probe()
	host.call("kotlin_clear_style")
	var after = _script_probe()
	_check(not is_instance_id_valid(a_id), "k1",
		"a Kotlin-side clear left the property's reference on a resource the field no longer names")
	_check(_delta(mark, after, "prop_reconcile_drop=") == 1.0, "k1",
		"the clear was not accounted as one returned lease: %s" % after)
	_check(_delta(mark, after, "prop_reconcile_take=") == 0.0, "k1", "clearing to null took a reference: %s" % after)
	_check(_value(after, "owned_live=") == _value(mark, "owned_live=") - 1.0, "k1",
		"the owned ledger still counts the lease the field gave back: %s" % after)

	# k2 — Kotlin replaces A with B: A comes back at once, B is held by the property alone across frames once every
	# caller-side reference is gone, and clearing the field gives B back too.
	var a2 = LabelSettings.new()
	var a2_id = a2.get_instance_id()
	host.set("style", a2)
	a2 = null
	_check(is_instance_id_valid(a2_id), "k2", "the engine channel did not hold A")
	var b = LabelSettings.new()
	var b_id = b.get_instance_id()
	mark = _script_probe()
	var replaced = host.call("kotlin_swap_style", b)
	after = _script_probe()
	_check(replaced == a2_id, "k2", "the swap did not report the id it replaced: %s" % str(replaced))
	_check(not is_instance_id_valid(a2_id), "k2", "the replaced resource was still held after the call returned")
	_check(_delta(mark, after, "prop_reconcile_take=") == 1.0, "k2", "B was not given a lease of its own: %s" % after)
	_check(_delta(mark, after, "prop_reconcile_drop=") == 1.0, "k2", "A's lease was not returned: %s" % after)
	b = null
	await get_tree().process_frame
	await get_tree().process_frame
	_check(is_instance_id_valid(b_id), "k2",
		"the property did not hold B once the caller's local and its argument wrapper were both gone")
	_check(host.get("style") != null and host.get("style").get_instance_id() == b_id, "k2",
		"B is not what the export channel reads back")
	await get_tree().process_frame
	_check(is_instance_id_valid(b_id), "k2", "B did not survive a further frame on the property's lease alone")
	mark = _script_probe()
	host.call("kotlin_clear_style")
	after = _script_probe()
	_check(not is_instance_id_valid(b_id), "k2", "clearing the field did not give B's lease back")
	_check(_delta(mark, after, "prop_reconcile_drop=") == 1.0, "k2", "the clear was not accounted: %s" % after)

	# k3 — the whole `List<RefCounted>` replaced from Kotlin, including one resource named twice, which owes two
	# references exactly as the engine channel's `take` does.
	var p1 = LabelSettings.new()
	var p1_id = p1.get_instance_id()
	host.set("pack", [p1])
	p1 = null
	_check(is_instance_id_valid(p1_id), "k3", "the engine channel did not hold the list element")
	var p2 = Gradient.new()
	var p2_id = p2.get_instance_id()
	mark = _script_probe()
	host.call("kotlin_set_pack", [p2, p2])
	after = _script_probe()
	_check(not is_instance_id_valid(p1_id), "k3", "replacing the list from Kotlin kept the old element's reference")
	_check(_delta(mark, after, "prop_reconcile_drop=") == 1.0, "k3", "the old element's lease was not returned: %s" % after)
	_check(_delta(mark, after, "prop_reconcile_take=") == 2.0, "k3",
		"a list naming one resource twice did not take one reference per naming: %s" % after)
	p2 = null
	await get_tree().process_frame
	await get_tree().process_frame
	_check(is_instance_id_valid(p2_id), "k3", "the two leases did not hold the element the caller dropped")
	mark = _script_probe()
	host.call("kotlin_set_pack", [])
	after = _script_probe()
	_check(not is_instance_id_valid(p2_id), "k3", "emptying the list from Kotlin kept its references")
	_check(_delta(mark, after, "prop_reconcile_drop=") == 2.0, "k3",
		"emptying the list did not return both leases: %s" % after)
	_check(_delta(mark, after, "prop_reconcile_take=") == 0.0, "k3", "emptying the list took a reference: %s" % after)

	# k4 — the whole `Map<String, RefCounted>` replaced from Kotlin: same arithmetic over the values, and the keys
	# are strings, which owe nothing.
	var m1 = LabelSettings.new()
	var m1_id = m1.get_instance_id()
	host.set("styles", {"k0": m1})
	m1 = null
	_check(is_instance_id_valid(m1_id), "k4", "the engine channel did not hold the map value")
	var m2 = Gradient.new()
	var m2_id = m2.get_instance_id()
	mark = _script_probe()
	host.call("kotlin_set_styles", {"k1": m2, "k2": m2})
	after = _script_probe()
	_check(not is_instance_id_valid(m1_id), "k4", "replacing the map from Kotlin kept the old value's reference")
	_check(_delta(mark, after, "prop_reconcile_drop=") == 1.0, "k4", "the old value's lease was not returned: %s" % after)
	_check(_delta(mark, after, "prop_reconcile_take=") == 2.0, "k4",
		"a map naming one resource under two keys did not take one reference per naming: %s" % after)
	m2 = null
	await get_tree().process_frame
	await get_tree().process_frame
	_check(is_instance_id_valid(m2_id), "k4", "the leases did not hold the value the caller dropped")
	mark = _script_probe()
	host.call("kotlin_set_styles", {})
	after = _script_probe()
	_check(not is_instance_id_valid(m2_id), "k4", "emptying the map from Kotlin kept its references")
	_check(_delta(mark, after, "prop_reconcile_drop=") == 2.0, "k4",
		"emptying the map did not return both leases: %s" % after)

	# k5 — the harder half: the field keeps naming the *same* container object and the elements change underneath it,
	# through a reference the script retained. Nothing is reassigned, so no write channel could ever announce it and
	# only a read-back at the dispatch boundary can.
	host.call("kotlin_pack_begin")
	host.call("kotlin_styles_begin")
	var g1 = LabelSettings.new()
	var g1_id = g1.get_instance_id()
	var g2 = Gradient.new()
	var g2_id = g2.get_instance_id()
	mark = _script_probe()
	host.call("kotlin_pack_add", g1)
	host.call("kotlin_styles_put", "k0", g2)
	after = _script_probe()
	_check(_delta(mark, after, "prop_reconcile_take=") == 2.0, "k5",
		"an element added through a retained alias took no reference: %s" % after)
	_check(_delta(mark, after, "prop_reconcile_drop=") == 0.0, "k5",
		"an add returned a lease it should have kept: %s" % after)
	g1 = null
	g2 = null
	await get_tree().process_frame
	await get_tree().process_frame
	_check(is_instance_id_valid(g1_id), "k5", "the element added through the list alias was not held")
	_check(is_instance_id_valid(g2_id), "k5", "the value added through the map alias was not held")
	var pack_text = str(host.call("kotlin_pack_text"))
	_check(pack_text.contains(str(g1_id)), "k5", "the list lost the element added through its alias: %s" % pack_text)
	mark = _script_probe()
	host.call("kotlin_pack_remove_last")
	host.call("kotlin_styles_remove", "k0")
	after = _script_probe()
	_check(not is_instance_id_valid(g1_id), "k5", "removing through the list alias kept the reference")
	_check(not is_instance_id_valid(g2_id), "k5", "removing through the map alias kept the reference")
	_check(_delta(mark, after, "prop_reconcile_drop=") == 2.0, "k5",
		"the two removals through retained aliases were not accounted: %s" % after)
	_check(_delta(mark, after, "prop_reconcile_take=") == 0.0, "k5", "a removal took a reference: %s" % after)

	# k6 — the second entry point into user code. A signal handler is not a `siCall`, so a write it makes has to be
	# reconciled on the callable channel's own way out, or it waits for the next method call to happen to arrive.
	var c1 = LabelSettings.new()
	var c1_id = c1.get_instance_id()
	host.set("style", c1)
	c1 = null
	_check(is_instance_id_valid(c1_id), "k6", "the engine channel did not hold the resource")
	host.call("kotlin_connect_clear_style")
	mark = _script_probe()
	host.emit_signal("joined", 7)
	after = _script_probe()
	_check(not is_instance_id_valid(c1_id), "k6",
		"a closure that cleared the field left the lease behind until some later method call")
	_check(_delta(mark, after, "prop_reconcile_drop=") == 1.0, "k6",
		"the closure's write was not accounted: %s" % after)

	# The other half of the same rule: a handler that does *not* write must keep the ticket it already holds. A
	# release-everything-and-take-again reconcile would pass the cases above and fail this one, and it would also
	# spend a moment with the resource at one reference fewer than the property owes it.
	var c2 = LabelSettings.new()
	var c2_id = c2.get_instance_id()
	host.set("style", c2)
	c2 = null
	mark = _script_probe()
	host.emit_signal("joined", 0)
	after = _script_probe()
	_check(is_instance_id_valid(c2_id), "k6", "a closure that left the field alone lost its lease anyway")
	_check(_delta(mark, after, "prop_reconcile_drop=") == 0.0, "k6",
		"an unchanged field was reconciled as a removal: %s" % after)
	_check(_delta(mark, after, "prop_reconcile_take=") == 0.0, "k6",
		"an unchanged field was re-taken instead of keeping its ticket: %s" % after)

	host.free()
	var group_after = _script_probe()
	_check(_value(group_after, "owned_live=") == _value(group_mark, "owned_live="), "k6",
		"the group left a lease behind: %s" % group_after)
	_check(_delta(group_mark, group_after, "prop_reconcile_fail=") == 0.0, "k6",
		"a reconcile could not take a reference it owed: %s" % group_after)
	_check(_delta(group_mark, group_after, "prop_reconcile_skip=") == 0.0, "k6",
		"a reference-bearing property had no accessor to read back: %s" % group_after)
	host = null

# --- the Kotlin-side field write, which is not the export channel ------------------------------------------

func _direct_field() -> void:
	var before = _script_probe()
	var lost_id = holder.call("kotlin_hold_style_direct")
	_check(not is_instance_id_valid(lost_id), "g",
		"a direct field write held the resource, which no lease asked it to do")
	var mark = _script_probe()
	var got = holder.get("style")
	var after = _script_probe()
	_check(got == null, "g", "the field still names an id ObjectDB no longer has")
	_check(_delta(mark, after, "prop_get_dead=") == 1.0, "g",
		"reading the stale field did not report prop_get_dead: %s" % after)
	# The Kotlin field still names the dead id, so a script method that reads through that wrapper raises inside the
	# call boundary rather than answering. The refusal is issued deferred on purpose: a GDScript runtime error aborts
	# the function that raises it, and this driver has to keep going, so the proof comes from the counters a frame
	# later instead of a return value.
	var poisoned_mark = _script_probe()
	holder.call_deferred("kotlin_state")
	await get_tree().process_frame
	var poisoned_after = _script_probe()
	_check(_delta(poisoned_mark, poisoned_after, "boundary=") == 1.0, "g",
		"the read through the dangling wrapper was not refused: %s" % poisoned_after)
	_check(_text(poisoned_after, "boundary_sites=").contains("kotlin_state"), "g",
		"the refusal is not attributed to the method that read it: %s" % _text(poisoned_after, "boundary_sites="))
	_check(_delta(poisoned_mark, poisoned_after, "prop_get_dead=") == 0.0, "g",
		"a Kotlin-side field read was counted as an export read: %s" % poisoned_after)
	_check(holder.get("label") == "checked", "g", "the host itself stopped answering reads")

	# The same question through the guard the script API offers, which answers instead of raising.
	_check(holder.call("kotlin_style_refs_safe") == 0, "g",
		"isAlive did not report the dangling wrapper: %s" % str(holder.call("kotlin_style_refs_safe")))

	# Healing it takes the supported channel: writing null through `set()` replaces the wrapper, and the same method
	# answers again. `Object.set()` is void in 4.x, so the proof is the read back, not a return value.
	holder.set("style", null)
	var state = str(holder.call("kotlin_state"))
	_check(state.contains("style=0 refs=-1"), "g", "the field is not back at its null default: %s" % state)
	_check(holder.get("style") == null, "g", "the export channel still answers for the healed field")
	_check(holder.call("kotlin_style_refs_safe") == -1, "g", "a null field does not answer -1")

	# The same write, but with the host-owned creation reference kept: the resource outlives the local and dies with
	# the host. `Godot.instantiateRef(name, owner)` already registers that one reference, so nothing is retained here.
	#
	# P0-2 changed two numbers in this block, and both changes *are* the fix. Before it, the field write was invisible
	# to the ownership ledger, so the creation reference was the only one left (count 1, `owned_live` +1) and the
	# property held a borrowed pointer. Now the reconcile at the end of the dispatch gives the property a reference of
	# its own, exactly as `set()` would have: count 2, `owned_live` +2. The host still gives both back when it dies.
	var kept_mark = _script_probe()
	var kept_id = holder.call("kotlin_keep_style_direct")
	_check(is_instance_id_valid(kept_id), "g", "the script-side reference did not hold")
	_check(_refs(holder) == 2, "g",
		"the property did not take a reference of its own for the Kotlin-side write: refs=%d" % _refs(holder))
	_check(holder.get("style") != null and holder.get("style").get_instance_id() == kept_id, "g",
		"the retained resource is not what reads back")
	var kept_after = _script_probe()
	_check(_value(kept_after, "owned_live=") == _value(kept_mark, "owned_live=") + 2.0, "g",
		"the creation reference and the property lease are not both in the owned ledger: %s" % kept_after)
	_check(_delta(kept_mark, kept_after, "prop_reconcile_take=") == 1.0, "g",
		"the Kotlin-side write did not reconcile a lease: %s" % kept_after)
	holder.free()
	_check(not is_instance_id_valid(kept_id), "g",
		"the host died and left the reference its script retained")
	_check(_value(_script_probe(), "owned_live=") == _value(kept_mark, "owned_live="), "g",
		"the host died without giving its retained reference back")
	holder = null

# --- ⑤ the contract the Inspector and UndoRedo read, which is the same table ------------------------------

func _editor_contract() -> void:
	var listed = script_res.get_script_property_list()
	_check(listed.size() == PAIRS.size(), "h",
		"the Script-level list has %d entries, expected %d" % [listed.size(), PAIRS.size()])
	for pair in PAIRS:
		var ours = _prop(holder, pair[0])
		var from_script = null
		for entry in listed:
			if str(entry["name"]) == pair[0]:
				from_script = entry
		_check(from_script != null, "h", "the Script list has no %s entry" % pair[0])
		if from_script == null or ours == null:
			continue
		_check(int(from_script["type"]) == int(ours["type"]), "h",
			"%s is %s on the Script and %s on the instance" % [pair[0], str(from_script["type"]), str(ours["type"])])
		_check(int(from_script["hint"]) == int(ours["hint"]), "h", "%s hints differ" % pair[0])
		_check(int(from_script["usage"]) == int(ours["usage"]), "h", "%s usage differs" % pair[0])
		_check(str(from_script["hint_string"]) == str(ours["hint_string"]), "h", "%s hint_strings differ" % pair[0])
		_check(str(from_script["class_name"]) == str(ours["class_name"]), "h", "%s classes differ" % pair[0])
	var methods = script_res.get_script_method_list()
	_check(_has_member(methods, "kotlin_hit", 1, TYPE_INT), "h", "the Script method list does not describe kotlin_hit")
	_check(_has_member(methods, "kotlin_state", 0, TYPE_NIL), "h", "the Script method list lost kotlin_state")
	var signals = script_res.get_script_signal_list()
	_check(_has_member(signals, "joined", 1, TYPE_INT), "h", "the Script signal list does not describe joined")
	var instance_signals = holder.get_signal_list()
	_check(_has_member(instance_signals, "joined", 1, TYPE_INT), "h",
		"the instance signal list differs from the Script's")

func _has_member(list: Array, name: String, arity: int, arg_type: int) -> bool:
	for entry in list:
		if str(entry["name"]) != name:
			continue
		var args = entry["args"]
		if args.size() != arity:
			return false
		if arity > 0 and int(args[0]["type"]) != arg_type:
			return false
		return true
	return false

# --- the ledgers --------------------------------------------------------------------------------------------

func _ledgers() -> void:
	var after = _script_probe()
	print("EXPORT_PROBE_BEGIN=", begin)
	print("EXPORT_PROBE_END=", after)
	_check(_value(after, "prop_get_fail=") == 0.0, "j", "a declared property failed to read")
	_check(_value(after, "container_fail=") == 0.0, "j", "a container was built and rolled back")
	_check(_value(after, "typed_array_fail=") == 0.0, "j", "a typed array constructor was refused")
	_check(_value(after, "typed_dict_fail=") == 0.0, "j", "a typed dictionary constructor was refused")
	_check(_value(after, "prop_lease_fail=") == 0.0, "j", "a property lease was refused mid-write")
	# P0-2's two process-wide invariants. `fail` means a field named a `RefCounted` the reconcile could not take a
	# reference on, and `skip` means a reference-bearing property had no accessor to read back — either one is a
	# lease that silently never comes back, which is the failure mode this whole group exists to close.
	_check(_value(after, "prop_reconcile_fail=") == 0.0, "j", "a reconcile could not take a reference it owed")
	_check(_value(after, "prop_reconcile_skip=") == 0.0, "j", "a reference-bearing property had no accessor")
	_check(_value(after, "ref_take_fail=") == 0.0, "j", "a reference call was refused")
	_check(_value(after, "pending_release=") == 0.0, "j", "a deferred reference never drained")
	_check(_value(after, "owned_live=") == _value(begin, "owned_live="), "j", "a property lease outlived its host")
	# `owned_dropped_on_free` is not an error counter here: this scene deliberately destroys hosts that still have
	# property leases (the doomed host, the saved scene, the reopened one), and giving those references back on the
	# host's death is criterion 1. What must close is the arithmetic: every lease opened was either released
	# explicitly or reclaimed exactly once when its owner died.
	_check(_value(after, "owned_gone=") == 0.0, "j", "a lease was claimed by something other than its owner")
	_check(_delta(begin, after, "owned_open=")
			== _delta(begin, after, "owned_released=") + _delta(begin, after, "owned_dropped_on_free="), "j",
		"the owned ledger does not close: %s" % after)
	_check(_value(after, "conn_live=") == _value(begin, "conn_live="), "j", "a callable outlived its scene")
	_check(_value(after, "script_refs_held=") == _value(begin, "script_refs_held="), "j",
		"a script reference outlived the driver")
	_check(_value(after, "instances_alive=") == 0.0, "j", "the instances this scene made are still alive")
	_check(_value(after, "prop_get_dead=") == _value(begin, "prop_get_dead=") + 1.0, "j",
		"the stale field read was not the only dead read")
	var consumed = str(_text(after, "props="))
	for pair in PAIRS:
		_check(consumed.contains(pair[0] + ":"), "j",
			"%s was never consumed through the generated table: %s" % [pair[0], consumed])

func _finish() -> void:
	if loader != null and loader_registered:
		ResourceLoader.remove_resource_format_loader(loader)
		loader_registered = false
	print("EXPORT_RESULT failures=", failures)
	if failures == 0:
		print("EXPORT_OK")
	get_tree().quit(1 if failures > 0 else 0)

# --- helpers -----------------------------------------------------------------------------------------------

func _script_probe() -> String:
	var probe = KotlinScript.new()
	return str(probe.probe_state())

func _prop(node, name: String) -> Variant:
	for entry in node.get_property_list():
		if str(entry["name"]) == name:
			return entry
	return null

func _index(node, name: String) -> int:
	var list = node.get_property_list()
	for i in list.size():
		if str(list[i]["name"]) == name:
			return i
	return -1

func _value(state: String, key: String) -> float:
	var index := state.find(key)
	if index < 0:
		return -1.0
	return float(state.substr(index + key.length()).split(" ")[0])

func _delta(before: String, after: String, key: String) -> float:
	return _value(after, key) - _value(before, key)

func _text(state: String, key: String) -> String:
	var index := state.find(key)
	if index < 0:
		return ""
	return state.substr(index + key.length()).split(" ")[0]

func _cell(state: String, key: String) -> int:
	return int(_value(state, key))

# The reference count read through the script's own field, not through a GDScript `get()`. Reading a RefCounted out
# of a property puts it in a Variant, and a Variant holding a RefCounted owns a reference of its own, so
# `obj.get("style").get_reference_count()` counts that temporary too. The Kotlin wrapper is a borrow, so this is the
# only instrument that shows the caller and the lease and nothing else.
func _refs(node) -> int:
	return _cell(node.call("kotlin_state"), "refs=")

func _check(condition: bool, case: String, detail: String) -> void:
	if not condition:
		failures += 1
		print("EXPORT_FAIL ", case, ": ", detail)
