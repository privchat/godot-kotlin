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
	_null_slot_twin()
	_editor_contract()
	_scene_roundtrip()
	# P0-2 owns its own host and awaits frames for the argument wrappers to drain, so it is awaited like `_write_time`.
	await _kotlin_ownership()
	# The write-time group awaits a frame to observe a deferred call that raises, so it is awaited too.
	await _write_time()
	# `_direct_field` no longer awaits anything itself; it stays awaited so the group order — and therefore the ledger
	# reading below — cannot drift if a case is added back to it.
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

# --- 3.4 (P5-305): the null-slot divergence, GDScript twin vs Kotlin non-null, per cell ----------------------
#
# A typed OBJECT container admits NIL at the engine layer (core/variant/container_type_validate.h:59-62, array.cpp:235),
# so GDScript's `Array[Node2D]` / `Array[Resource]` keep a null element and stay typed. Kotlin's non-null
# `List<Node2D>` / `List<RefCounted>` refuse the whole write at the binding boundary: GodotContainers.kt:886 memberIds
# -> :806 ids -> scalars rejects a Nil that is not an Instance, readPropertyValue answers null and siSet counts
# prop_set_fail (KotlinScript.kt:1992). The nullable spelling accepts the same slot (nullableMemberIds, :896 Nil -> 0L).
# This is the language-contract difference C# spells `Array<T>` (allows null) vs a non-null `List<T>`; the generator
# strips the element `?` before publishing metadata (script-tables.gradle.kts:6113), so both Kotlin spellings name the
# identical `Array[W]` and nullability is enforced only where Kotlin runs. n1/n2 are the GDScript-accepts half, n3/n4
# the Kotlin-refuses half, over the same null element in the same driver.
func _null_slot_twin() -> void:
	# GDScript twin: a null element is accepted and retained, and the array keeps its element type.
	twin_allies = [slot_a, null]
	_check(twin_allies.size() == 2, "n1", "the GDScript Node2D twin dropped the null slot: %s" % str(twin_allies))
	_check(twin_allies[1] == null, "n1", "the GDScript Node2D twin did not retain null at [1]")
	_check(twin_allies.is_typed() and str(twin_allies.get_typed_class_name()) == "Node2D", "n1",
		"the GDScript Node2D twin lost its type after a null slot: %s" % str(twin_allies.get_typed_class_name()))
	var twin_res = LabelSettings.new()
	twin_pack = [twin_res, null]
	_check(twin_pack.size() == 2 and twin_pack[1] == null, "n2",
		"the GDScript Resource twin did not retain the null slot: %s" % str(twin_pack))
	_check(twin_pack.is_typed() and str(twin_pack.get_typed_class_name()) == "Resource", "n2",
		"the GDScript Resource twin lost its type after a null slot")
	twin_allies = []
	twin_pack = []
	twin_res = null

	# Kotlin non-null: the same null element refuses the whole write, and the stored list survives untouched.
	holder.set("allies", [slot_a, slot_b])
	var want = "%d-%d" % [slot_a.get_instance_id(), slot_b.get_instance_id()]
	var mark = _script_probe()
	holder.set("allies", [slot_a, null])
	var after = _script_probe()
	_check(_delta(mark, after, "prop_set_fail=") == 1.0, "n3", "a null element in a non-null Node2D list was accepted")
	_check(holder.call("kotlin_allies_text") == want, "n3", "the refused null replaced the stored node list")
	var res = LabelSettings.new()
	holder.set("pack", [res])
	var res_id = res.get_instance_id()
	mark = _script_probe()
	holder.set("pack", [res, null])
	after = _script_probe()
	_check(_delta(mark, after, "prop_set_fail=") == 1.0, "n4", "a null element in a non-null RefCounted list was accepted")
	res = null
	_check(holder.call("kotlin_pack_text") == "%d/1" % res_id, "n4", "the refused null replaced the stored resource list")
	holder.set("allies", [])
	holder.set("pack", [])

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

# --- P0-2: the Kotlin-side field write --------------------------------------------------------------------------
#
# The g group above measures what a Kotlin-side write costs the *reader*. This one measures what it costs the
# *owner*, and the shape of every case is the same three steps: let the engine's `set` install a reference the
# property holds on its own, drop every GDScript-side reference so the lease is the only thing keeping the resource
# alive, then change the field from Kotlin and assert the resource **dies there** — with the host alive throughout,
# because "the ledger zeroes out when the host dies" is precisely the answer this group exists to reject.
#
# What a driver can see from here is only the *after*: `call()` has already returned. That is enough to reject the
# host-lifetime answer and to pin the ledger, and it is not enough to tell a write-time lease from one taken when the
# dispatch unwound — which is what the w group below is for, whose methods do the looking themselves.
#
# Liveness is read through `is_instance_id_valid` rather than through a reference count: a count read from GDScript
# also carries the Variant that read it, which is the reason `_refs()` goes through the script's own field instead.
# The `prop_write_*` cells name the direction the write-time ledger moved and the `prop_reconcile_*` cells the
# boundary pass's, so a case that passes for the wrong reason — the defence line doing the work the accessor owes, a
# re-take instead of a kept ticket — fails on its own line. The `prop_container_*` cells are the third direction: a
# credential the *container* took or gave back at the instant its elements changed, which is the only thing that can
# own a mutation made through a reference the script kept to the backing list or map.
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
	_check(_delta(mark, after, "prop_write_release=") == 1.0, "k1",
		"the clear was not accounted as one returned lease: %s" % after)
	_check(_delta(mark, after, "prop_write_take=") == 0.0, "k1", "clearing to null took a reference: %s" % after)
	_check(_delta(mark, after, "prop_reconcile_drop=") == 0.0 and _delta(mark, after, "prop_reconcile_take=") == 0.0,
		"k1", "the boundary pass had to repair what the write-time accessor already did: %s" % after)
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
	_check(_delta(mark, after, "prop_write_take=") == 1.0, "k2", "B was not given a lease of its own: %s" % after)
	_check(_delta(mark, after, "prop_write_release=") == 1.0, "k2", "A's lease was not returned: %s" % after)
	_check(_delta(mark, after, "prop_reconcile_take=") == 0.0 and _delta(mark, after, "prop_reconcile_drop=") == 0.0,
		"k2", "the boundary pass had to repair what the write-time accessor already did: %s" % after)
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
	_check(_delta(mark, after, "prop_write_release=") == 1.0, "k2", "the clear was not accounted: %s" % after)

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
	_check(_delta(mark, after, "prop_write_release=") == 1.0, "k3", "the old element's lease was not returned: %s" % after)
	_check(_delta(mark, after, "prop_write_take=") == 2.0, "k3",
		"a list naming one resource twice did not take one reference per naming: %s" % after)
	_check(_delta(mark, after, "prop_reconcile_take=") == 0.0 and _delta(mark, after, "prop_reconcile_drop=") == 0.0,
		"k3", "the boundary pass had to repair what the write-time accessor already did: %s" % after)
	p2 = null
	await get_tree().process_frame
	await get_tree().process_frame
	_check(is_instance_id_valid(p2_id), "k3", "the two leases did not hold the element the caller dropped")
	mark = _script_probe()
	host.call("kotlin_set_pack", [])
	after = _script_probe()
	_check(not is_instance_id_valid(p2_id), "k3", "emptying the list from Kotlin kept its references")
	_check(_delta(mark, after, "prop_write_release=") == 2.0, "k3",
		"emptying the list did not return both leases: %s" % after)
	_check(_delta(mark, after, "prop_write_take=") == 0.0, "k3", "emptying the list took a reference: %s" % after)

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
	_check(_delta(mark, after, "prop_write_release=") == 1.0, "k4", "the old value's lease was not returned: %s" % after)
	_check(_delta(mark, after, "prop_write_take=") == 2.0, "k4",
		"a map naming one resource under two keys did not take one reference per naming: %s" % after)
	m2 = null
	await get_tree().process_frame
	await get_tree().process_frame
	_check(is_instance_id_valid(m2_id), "k4", "the leases did not hold the value the caller dropped")
	mark = _script_probe()
	host.call("kotlin_set_styles", {})
	after = _script_probe()
	_check(not is_instance_id_valid(m2_id), "k4", "emptying the map from Kotlin kept its references")
	_check(_delta(mark, after, "prop_write_release=") == 2.0, "k4",
		"emptying the map did not return both leases: %s" % after)

	# k5 — the harder half: the field keeps naming the *same* container object and the elements change underneath it,
	# through a reference the script retained. Nothing is assigned, so no setter can run — and nothing is read back
	# either, because each method below answers from the alias rather than from the property — so what owns the change is
	# the container itself: `godot.binding.OwnedContainers`, which the build-time rewrite puts in place of `mutableListOf`
	# and `mutableMapOf` in the compiled copy of the script. The cells are therefore `prop_container_*`, and both defence
	# lines (the getter's settle and the dispatch boundary's reconcile) must have nothing left to repair.
	mark = _script_probe()
	host.call("kotlin_pack_begin")
	host.call("kotlin_styles_begin")
	after = _script_probe()
	_check(_delta(mark, after, "prop_container_attach=") == 2.0, "k5",
		"installing the two aliases did not attach one claim each: %s" % after)
	_check(_delta(mark, after, "prop_container_raw=") == 0.0, "k5",
		"the container the property names is not the object the script holds, so an alias could bypass it: %s" % after)
	_check(_delta(mark, after, "prop_container_take=") == 0.0, "k5",
		"an empty container took a reference: %s" % after)
	var g1 = LabelSettings.new()
	var g1_id = g1.get_instance_id()
	var g2 = Gradient.new()
	var g2_id = g2.get_instance_id()
	mark = _script_probe()
	host.call("kotlin_pack_add", g1)
	host.call("kotlin_styles_put", "k0", g2)
	after = _script_probe()
	_check(_delta(mark, after, "prop_container_take=") == 2.0, "k5",
		"an element added through a retained alias took no reference at the change: %s" % after)
	_check(_delta(mark, after, "prop_container_release=") == 0.0, "k5",
		"an add returned a credential it should have kept: %s" % after)
	_check(_delta(mark, after, "prop_reconcile_take=") == 0.0 and _delta(mark, after, "prop_reconcile_drop=") == 0.0,
		"k5", "the boundary pass had to repair what the container already owned: %s" % after)
	_check(_delta(mark, after, "prop_settle_changed=") == 0.0, "k5",
		"a container read found the credentials out of agreement with the elements: %s" % after)
	_check(_delta(mark, after, "prop_write_take=") == 0.0 and _delta(mark, after, "prop_write_release=") == 0.0,
		"k5", "an alias mutation was counted as an assignment: %s" % after)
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
	_check(_delta(mark, after, "prop_container_release=") == 2.0, "k5",
		"the two removals through retained aliases were not accounted at the change: %s" % after)
	_check(_delta(mark, after, "prop_container_take=") == 0.0, "k5", "a removal took a reference: %s" % after)
	_check(_delta(mark, after, "prop_reconcile_drop=") == 0.0 and _delta(mark, after, "prop_reconcile_take=") == 0.0,
		"k5", "the boundary pass had to repair what the container already owned: %s" % after)
	_check(_delta(mark, after, "prop_settle_changed=") == 0.0, "k5",
		"a container read found the credentials out of agreement with the elements: %s" % after)
	_check(_delta(mark, after, "prop_container_unheld=") == 0.0, "k5",
		"a removal gave back a credential the property never held: %s" % after)

	# k6 — the second entry point into user code. A signal handler is not a `siCall`, so its write has to be owned by
	# the same accessor and not by something that only runs on the method channel's way out.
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
	_check(_delta(mark, after, "prop_write_release=") == 1.0, "k6",
		"the closure's write was not accounted: %s" % after)
	_check(_delta(mark, after, "prop_reconcile_drop=") == 0.0, "k6",
		"the closure's write waited for the boundary pass: %s" % after)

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

# --- P0-2 write-time ownership: the observation happens inside the Kotlin method that writes -------------------
#
# The k group can only look after `call()` has answered, which is enough to reject "the host's lifetime is the
# answer" and not enough to reject "the lease is taken when the dispatch unwinds" — the two are indistinguishable
# from out here. Every method in this group therefore does the looking itself, between the assignment and the return,
# and hands the observation back as one line of space-separated cells that the same `_value`/`_text`/`_cell` helpers
# read. Reference counts are trustworthy in that text and not in a GDScript read: `referenceCount` is a ptrcall on
# the id and takes no reference of its own, while `get()` puts the resource in a Variant that holds one.

func _write_time() -> void:
	var group_mark = _script_probe()
	var host = Node2D.new()
	host.name = "WriteTime"
	host.set_script(script_res)
	add_child(host)

	# w1 — the engine's `set` holds A, the caller drops it, and the Kotlin clear kills A *inside the method*: the
	# count before the write is 1, so the property was the only holder, and the resource is already gone by the time
	# the next statement in the same body looks at it.
	var a = LabelSettings.new()
	var a_id = a.get_instance_id()
	host.set("style", a)
	a = null
	_check(is_instance_id_valid(a_id), "w1", "the engine channel did not hold A on its own")
	var mark = _script_probe()
	var seen = _observe("w1", str(host.call("kotlin_write_clear_observed")))
	var after = _script_probe()
	_check(_id(seen, "id=") == a_id, "w1", "the method observed a different resource: %s" % seen)
	_check(_cell(seen, "before=") == 1, "w1",
		"the property was not the single holder before the write: %s" % seen)
	_check(_text(seen, "alive=") == "false", "w1",
		"A was still alive after the field stopped naming it, inside the same method: %s" % seen)
	_check(_cell(seen, "after=") == -1, "w1", "a dead resource still answered a count: %s" % seen)
	_check(_id(seen, "field=") == 0, "w1", "the field was not null after the write: %s" % seen)
	_check(not is_instance_id_valid(a_id), "w1", "A came back between the method and the driver")
	_check(_delta(mark, after, "prop_write_release=") == 1.0, "w1",
		"the clear was not accounted as one write-time release: %s" % after)
	_check(_delta(mark, after, "prop_write_take=") == 0.0, "w1", "clearing to null took a reference: %s" % after)
	_check(_delta(mark, after, "prop_reconcile_take=") == 0.0 and _delta(mark, after, "prop_reconcile_drop=") == 0.0,
		"w1", "the boundary pass had to repair what the write-time accessor already did: %s" % after)
	_check(_value(after, "owned_live=") == _value(mark, "owned_live=") - 1.0, "w1",
		"the owned ledger still counts the lease the field gave back: %s" % after)

	# w2 — replace the field with a resource the method created, give the *creation* credential back there, and then
	# use the field: B is held by the property alone from inside the method, and it is still held after the return and
	# across frames, with nothing outside the property naming it.
	var displaced = LabelSettings.new()
	var displaced_id = displaced.get_instance_id()
	host.set("style", displaced)
	displaced = null
	_check(is_instance_id_valid(displaced_id), "w2", "the engine channel did not hold the value about to be replaced")
	mark = _script_probe()
	seen = _observe("w2", str(host.call("kotlin_write_swap_observed")))
	after = _script_probe()
	var b_id = _id(seen, "id=")
	_check(_cell(seen, "created=") == 1, "w2", "the creation credential was not one reference: %s" % seen)
	_check(_text(seen, "died=") == "false", "w2",
		"giving the creation credential back killed a resource the property had just taken: %s" % seen)
	_check(_text(seen, "alive=") == "true", "w2",
		"B died inside the write that was supposed to own it: %s" % seen)
	_check(_cell(seen, "refs=") == 1, "w2",
		"once the creation credential went, the property was not the single holder: %s" % seen)
	_check(_id(seen, "prev=") == displaced_id, "w2", "the method replaced a different resource: %s" % seen)
	_check(_text(seen, "prevAlive=") == "false", "w2",
		"the replaced resource survived the write that displaced it: %s" % seen)
	_check(not is_instance_id_valid(displaced_id), "w2", "the old value came back between the method and the driver")
	_check(is_instance_id_valid(b_id), "w2", "B did not survive the return to the driver")
	_check(_delta(mark, after, "prop_write_take=") == 1.0, "w2", "the write did not take B's lease: %s" % after)
	_check(_delta(mark, after, "prop_write_release=") == 1.0, "w2",
		"the write did not return the lease it replaced: %s" % after)
	_check(_value(after, "owned_live=") == _value(mark, "owned_live="), "w2",
		"the creation credential and the old lease did not both come back: %s" % after)
	await get_tree().process_frame
	await get_tree().process_frame
	_check(is_instance_id_valid(b_id), "w2", "B did not survive two frames on the property's lease alone")
	_check(host.get("style") != null and host.get("style").get_instance_id() == b_id, "w2",
		"B is not what the export channel reads back")
	# w2b — re-assign the field to the resource it already names, with the property the only holder. The count goes
	# 1→2 inside the take and back 2→1 inside the install, so the resource never reaches zero; a release-then-take
	# order kills it here, and the take that follows is a `prop_lease_fail` on an id ObjectDB has retired.
	mark = _script_probe()
	seen = _observe("w2-self", str(host.call("kotlin_write_self_assign")))
	after = _script_probe()
	_check(_id(seen, "id=") == b_id, "w2", "the self-assignment observed a different resource: %s" % seen)
	_check(_cell(seen, "before=") == 1, "w2", "the property was not the single holder: %s" % seen)
	_check(_text(seen, "alive=") == "true", "w2",
		"re-assigning the same resource dropped it to zero between the release and the take: %s" % seen)
	_check(_cell(seen, "refs=") == 1, "w2",
		"re-assigning the same resource left more than the one lease: %s" % seen)
	_check(_delta(mark, after, "prop_write_take=") == 1.0, "w2", "the self-assignment took no lease: %s" % after)
	_check(_delta(mark, after, "prop_write_release=") == 1.0, "w2",
		"the self-assignment did not return the lease it replaced: %s" % after)
	_check(_delta(mark, after, "prop_lease_fail=") == 0.0, "w2",
		"the self-assignment refused a reference on a live resource: %s" % after)
	_check(_value(after, "owned_live=") == _value(mark, "owned_live="), "w2",
		"the self-assignment changed how many leases the property holds: %s" % after)

	seen = _observe("w2-clear", str(host.call("kotlin_write_clear_observed")))
	_check(_id(seen, "id=") == b_id, "w2", "the clear observed a different resource: %s" % seen)
	_check(_text(seen, "alive=") == "false", "w2", "clearing the field did not give B's lease back: %s" % seen)
	_check(not is_instance_id_valid(b_id), "w2", "B survived its own clear")

	# w3 — the mutable-alias cycle end to end inside one call, with **no read of the exported property anywhere in it**:
	# both methods answer from the alias, which is the same storage the property names. The element is born and dies
	# between the two without the method ever returning, so the only thing that can hold it across the middle is the
	# container taking a reference of its own inside `add`. The previous shape of this case read `pack.size` after each
	# mutation, which made the *getter* settle the credentials and topped up the reference the case then measured — an
	# ordering the case could not fail on, and the reason this rewrite exists.
	host.call("kotlin_pack_begin")
	host.call("kotlin_styles_begin")
	mark = _script_probe()
	seen = _observe("w3-list", str(host.call("kotlin_write_pack_cycle")))
	after = _script_probe()
	var p_id = _id(seen, "id=")
	_check(_cell(seen, "created=") == 1, "w3", "the creation credential was not one reference: %s" % seen)
	_check(_cell(seen, "added=") == 2, "w3",
		"the aliased add did not take a reference of its own at the change: %s" % seen)
	_check(_text(seen, "died=") == "false", "w3",
		"giving the creation credential back killed an element the container was holding: %s" % seen)
	_check(_text(seen, "heldAlive=") == "true", "w3",
		"the element died when its creation credential went, with the container holding it: %s" % seen)
	_check(_cell(seen, "held=") == 1, "w3", "the container was not the single holder: %s" % seen)
	_check(_text(seen, "dead=") == "true", "w3",
		"the element survived the removal that stopped naming it: %s" % seen)
	_check(not is_instance_id_valid(p_id), "w3", "the element came back between the method and the driver")
	_check(_delta(mark, after, "prop_container_take=") == 1.0, "w3",
		"the aliased add was not accounted as one change-time take: %s" % after)
	_check(_delta(mark, after, "prop_container_release=") == 1.0, "w3",
		"the aliased removal was not accounted as one change-time release: %s" % after)
	_check(_delta(mark, after, "prop_settle_changed=") == 0.0, "w3",
		"a container read had to repair what the change already owned: %s" % after)
	_check(_delta(mark, after, "prop_reconcile_take=") == 0.0 and _delta(mark, after, "prop_reconcile_drop=") == 0.0,
		"w3", "the boundary pass had to repair what the change already owned: %s" % after)
	_check(_value(after, "owned_live=") == _value(mark, "owned_live="), "w3",
		"the list alias cycle left a lease behind: %s" % after)

	mark = _script_probe()
	seen = _observe("w3-map", str(host.call("kotlin_write_styles_cycle")))
	after = _script_probe()
	var m_id = _id(seen, "id=")
	_check(_cell(seen, "added=") == 2, "w3",
		"the aliased put did not take a reference of its own at the change: %s" % seen)
	_check(_text(seen, "heldAlive=") == "true", "w3",
		"the value died when its creation credential went, with the container holding it: %s" % seen)
	_check(_text(seen, "dead=") == "true", "w3",
		"the value survived the removal that stopped naming it: %s" % seen)
	_check(not is_instance_id_valid(m_id), "w3", "the map value came back between the method and the driver")
	_check(_delta(mark, after, "prop_container_take=") == 1.0, "w3",
		"the aliased put was not accounted as one change-time take: %s" % after)
	_check(_delta(mark, after, "prop_container_release=") == 1.0, "w3",
		"the aliased removal was not accounted as one change-time release: %s" % after)
	_check(_delta(mark, after, "prop_settle_changed=") == 0.0, "w3",
		"a container read had to repair what the change already owned: %s" % after)
	_check(_value(after, "owned_live=") == _value(mark, "owned_live="), "w3",
		"the map alias cycle left a lease behind: %s" % after)

	# w4 — a nested dispatch that writes. `joined` runs the closure k6 connected, which clears the field from inside
	# this method's own frame, so the inner write releases the lease the outer write took and the outer frame sees
	# that when it looks again instead of trusting what it installed.
	host.call("kotlin_connect_clear_style")
	mark = _script_probe()
	seen = _observe("w4", str(host.call("kotlin_write_nested")))
	after = _script_probe()
	var n_id = _id(seen, "id=")
	_check(_text(seen, "before=") == "true", "w4", "the outer write did not own the resource it installed: %s" % seen)
	_check(_text(seen, "after=") == "false", "w4",
		"the nested clear did not release the outer write's lease before the outer frame looked again: %s" % seen)
	_check(_id(seen, "field=") == 0, "w4", "the outer frame still saw a value after the nested clear: %s" % seen)
	_check(not is_instance_id_valid(n_id), "w4", "the nested write left the resource alive")
	_check(_delta(mark, after, "prop_write_take=") == 1.0, "w4",
		"the nesting was accounted as more than one write: %s" % after)
	_check(_delta(mark, after, "prop_write_release=") == 1.0, "w4",
		"the nested clear was not accounted: %s" % after)
	_check(_delta(mark, after, "prop_reconcile_take=") == 0.0 and _delta(mark, after, "prop_reconcile_drop=") == 0.0,
		"w4", "a boundary pass had to repair what two write-time accessors already did: %s" % after)
	_check(_value(after, "owned_live=") == _value(mark, "owned_live="), "w4",
		"the nested write left a lease behind: %s" % after)

	# w5 — the throwing path: the write is complete and the creation credential already given back when the body
	# raises, so the unwind out of user code must not lose the lease. Deferred, because the refusal this asks for is
	# reported by the engine and a GDScript error would abort the driver that has to keep measuring.
	mark = _script_probe()
	host.call_deferred("kotlin_write_then_fail")
	await get_tree().process_frame
	after = _script_probe()
	_check(_delta(mark, after, "boundary=") == 1.0, "w5", "the throw was not caught at the boundary: %s" % after)
	_check(_text(after, "boundary_sites=").contains("kotlin_write_then_fail"), "w5",
		"the refusal is not attributed to the method that raised: %s" % _text(after, "boundary_sites="))
	_check(_delta(mark, after, "prop_write_take=") == 1.0, "w5",
		"the write before the throw took no lease: %s" % after)
	_check(_delta(mark, after, "prop_write_release=") == 0.0, "w5",
		"the unwind released the lease the write had installed: %s" % after)
	var survived = host.get("style")
	var survived_id = 0
	if survived != null:
		survived_id = survived.get_instance_id()
	survived = null
	_check(survived_id != 0 and is_instance_id_valid(survived_id), "w5",
		"the resource the throwing method wrote did not survive the unwind")
	mark = _script_probe()
	host.set("style", null)
	after = _script_probe()
	_check(not is_instance_id_valid(survived_id), "w5", "clearing after the throw did not give the lease back")
	_check(_delta(mark, after, "prop_write_release=") == 1.0, "w5",
		"the engine channel's clear was not accounted: %s" % after)

	# w6 — a lease the *Kotlin* write took is given back by re-scripting the host and by the host's death, exactly
	# like one the engine channel took: the ticket belongs to the incarnation, not to the field.
	var remount = Node2D.new()
	remount.set_script(script_res)
	mark = _script_probe()
	seen = _observe("w6-remount", str(remount.call("kotlin_write_swap_observed")))
	after = _script_probe()
	var r_id = _id(seen, "id=")
	_check(_text(seen, "alive=") == "true", "w6", "the re-mounted host's write did not own its value: %s" % seen)
	_check(_delta(mark, after, "prop_write_detached=") == 0.0, "w6",
		"a mounted incarnation was answered as a detached one: %s" % after)
	remount.set_script(null)
	_check(not is_instance_id_valid(r_id), "w6", "re-scripting kept the lease the Kotlin write took")
	remount.free()
	remount = null

	var doomed = Node2D.new()
	doomed.set_script(script_res)
	seen = _observe("w6-doomed", str(doomed.call("kotlin_write_swap_observed")))
	var d_id = _id(seen, "id=")
	_check(_text(seen, "alive=") == "true", "w6", "the doomed host's write did not own its value: %s" % seen)
	doomed.free()
	doomed = null
	_check(not is_instance_id_valid(d_id), "w6", "the host died and kept the lease its Kotlin write took")

	# w7 — the ordering the reviewer named: add through the alias, give the creation credential back, and **return**.
	# Nothing else in the process holds the resource, so if the container did not take a reference at the `add` the element
	# is already dead before the method ends, and no later read of the property can bring it back. The driver then waits
	# two frames and asks ObjectDB, which is the only question that survives the return.
	host.call("kotlin_pack_begin")
	host.call("kotlin_styles_begin")
	mark = _script_probe()
	seen = _observe("w7-list", str(host.call("kotlin_write_alias_keep")))
	after = _script_probe()
	var k_id = _id(seen, "id=")
	_check(_cell(seen, "created=") == 1, "w7", "the creation credential was not one reference: %s" % seen)
	_check(_cell(seen, "added=") == 2, "w7", "the aliased add did not take a reference at the change: %s" % seen)
	_check(_text(seen, "died=") == "false", "w7",
		"giving the creation credential back killed the element the container holds: %s" % seen)
	_check(_text(seen, "alive=") == "true", "w7",
		"the element was already dead inside the method that added it: %s" % seen)
	_check(is_instance_id_valid(k_id), "w7", "the element did not survive the method's return")
	_check(_delta(mark, after, "prop_container_take=") == 1.0, "w7", "the aliased add was not accounted: %s" % after)
	_check(_delta(mark, after, "prop_container_release=") == 0.0, "w7", "the add gave a credential back: %s" % after)
	_check(_delta(mark, after, "prop_settle_changed=") == 0.0, "w7",
		"a container read had to repair what the change already owned: %s" % after)
	_check(_delta(mark, after, "prop_reconcile_take=") == 0.0 and _delta(mark, after, "prop_reconcile_drop=") == 0.0,
		"w7", "the boundary pass had to repair what the change already owned: %s" % after)
	await get_tree().process_frame
	await get_tree().process_frame
	_check(is_instance_id_valid(k_id), "w7",
		"the element added through the alias did not survive two frames with the driver holding nothing")

	mark = _script_probe()
	seen = _observe("w7-map", str(host.call("kotlin_write_alias_keep_map")))
	after = _script_probe()
	var k2_id = _id(seen, "id=")
	_check(_cell(seen, "added=") == 2, "w7", "the aliased put did not take a reference at the change: %s" % seen)
	_check(_text(seen, "died=") == "false", "w7",
		"giving the creation credential back killed the value the container holds: %s" % seen)
	_check(_text(seen, "alive=") == "true", "w7",
		"the value was already dead inside the method that put it: %s" % seen)
	_check(is_instance_id_valid(k2_id), "w7", "the value did not survive the method's return")
	_check(_delta(mark, after, "prop_container_take=") == 1.0, "w7", "the aliased put was not accounted: %s" % after)
	await get_tree().process_frame
	await get_tree().process_frame
	_check(is_instance_id_valid(k2_id), "w7",
		"the value put through the alias did not survive two frames with the driver holding nothing")
	# Both are still in their containers, so the group tail's `owned_live` balance depends on the two credentials being
	# given back — and giving them back through the aliases is the next measurement, not a cleanup step.
	mark = _script_probe()
	host.call("kotlin_pack_remove_last")
	host.call("kotlin_styles_remove", "k")
	after = _script_probe()
	_check(not is_instance_id_valid(k_id), "w7", "removing through the list alias kept the reference")
	_check(not is_instance_id_valid(k2_id), "w7", "removing through the map alias kept the reference")
	_check(_delta(mark, after, "prop_container_release=") == 2.0, "w7",
		"the two removals through retained aliases were not accounted: %s" % after)
	_check(_delta(mark, after, "prop_container_take=") == 0.0, "w7", "a removal took a reference: %s" % after)

	# w8 — `iterator().remove()`, the mutation the interface reaches without going through the list. The view shares its
	# parent's claims rather than getting its own, so the credential comes back at the removal.
	host.call("kotlin_pack_begin")
	mark = _script_probe()
	seen = _observe("w8", str(host.call("kotlin_write_alias_iterator")))
	after = _script_probe()
	var i_id = _id(seen, "id=")
	_check(_text(seen, "held=") == "true", "w8",
		"the element was not held after the add that preceded the iteration: %s" % seen)
	_check(_text(seen, "dead=") == "true", "w8",
		"an iterator removal kept the credential for the element it retired: %s" % seen)
	_check(not is_instance_id_valid(i_id), "w8", "the element came back between the method and the driver")
	_check(_delta(mark, after, "prop_container_take=") == 1.0, "w8", "the aliased add was not accounted: %s" % after)
	_check(_delta(mark, after, "prop_container_release=") == 1.0, "w8",
		"the iterator removal was not accounted: %s" % after)
	_check(_delta(mark, after, "prop_settle_changed=") == 0.0, "w8",
		"a container read had to repair what the iterator already owned: %s" % after)
	_check(_delta(mark, after, "prop_container_unheld=") == 0.0, "w8",
		"the iterator removal gave back a credential the property never held: %s" % after)

	# w9 — `subList(…).clear()`: a view of the list over the same storage and the same claims.
	host.call("kotlin_pack_begin")
	mark = _script_probe()
	seen = _observe("w9", str(host.call("kotlin_write_alias_sublist")))
	after = _script_probe()
	var s_id = _id(seen, "id=")
	_check(_text(seen, "held=") == "true", "w9", "the element was not held after the add: %s" % seen)
	_check(_text(seen, "dead=") == "true", "w9",
		"clearing a sublist kept the credential for the element it retired: %s" % seen)
	_check(not is_instance_id_valid(s_id), "w9", "the element came back between the method and the driver")
	_check(_delta(mark, after, "prop_container_take=") == 1.0, "w9", "the aliased add was not accounted: %s" % after)
	_check(_delta(mark, after, "prop_container_release=") == 1.0, "w9",
		"the sublist clear was not accounted: %s" % after)
	_check(_delta(mark, after, "prop_settle_changed=") == 0.0, "w9",
		"a container read had to repair what the sublist already owned: %s" % after)

	# w10 — `MutableEntry.setValue`, the one mutation `entries` exposes, and the ordering test on the map side: the new
	# value's credential is taken before the old one is given back, so a map holding only the old resource cannot spend a
	# moment with it unheld.
	host.call("kotlin_styles_begin")
	mark = _script_probe()
	seen = _observe("w10", str(host.call("kotlin_write_alias_entry")))
	after = _script_probe()
	var e_first = _id(seen, "first=")
	var e_second = _id(seen, "second=")
	_check(_text(seen, "firstHeld=") == "true", "w10",
		"the map did not hold the value whose creation credential went: %s" % seen)
	_check(_text(seen, "firstDead=") == "true", "w10",
		"`setValue` kept the credential for the value it replaced: %s" % seen)
	_check(_text(seen, "secondAlive=") == "true", "w10",
		"`setValue` gave the new value's credential back before taking it: %s" % seen)
	_check(_cell(seen, "secondBefore=") == 2, "w10",
		"the new value was not held by both the caller and the map at the change: %s" % seen)
	_check(_text(seen, "secondDied=") == "false", "w10",
		"the map's credential did not survive the caller's: %s" % seen)
	_check(_text(seen, "secondHeld=") == "true", "w10",
		"the map stopped holding the value `setValue` installed: %s" % seen)
	_check(_text(seen, "secondDead=") == "true", "w10",
		"removing the entry kept the credential for the value it retired: %s" % seen)
	_check(not is_instance_id_valid(e_first) and not is_instance_id_valid(e_second), "w10",
		"a value came back between the method and the driver")
	_check(_delta(mark, after, "prop_container_take=") == 2.0, "w10",
		"the put and the `setValue` were not accounted as two takes: %s" % after)
	_check(_delta(mark, after, "prop_container_release=") == 2.0, "w10",
		"the replaced value and the removed entry were not accounted: %s" % after)
	_check(_delta(mark, after, "prop_settle_changed=") == 0.0, "w10",
		"a container read had to repair what the entry already owned: %s" % after)
	_check(_delta(mark, after, "prop_lease_fail=") == 0.0, "w10",
		"a take was refused on a live resource: %s" % after)

	# w11 — the three map views as mutating surfaces: `putAll` takes a credential per incoming value and gives one back per
	# value it replaced, `keys.remove` gives back the mapping's value, `values.remove` gives back one occurrence.
	host.call("kotlin_styles_begin")
	mark = _script_probe()
	seen = _observe("w11", str(host.call("kotlin_write_alias_views")))
	after = _script_probe()
	var v_first = _id(seen, "first=")
	var v_second = _id(seen, "second=")
	_check(_text(seen, "bothHeld=") == "true", "w11",
		"`putAll` did not hold both values once their creation credentials went: %s" % seen)
	_check(_text(seen, "firstDead=") == "true", "w11",
		"removing a key kept the credential for the value it held: %s" % seen)
	_check(_text(seen, "secondAlive=") == "true", "w11",
		"removing one key gave back a credential another mapping owed: %s" % seen)
	_check(_text(seen, "secondDead=") == "true", "w11",
		"removing through `values` kept the credential for the element it retired: %s" % seen)
	_check(not is_instance_id_valid(v_first) and not is_instance_id_valid(v_second), "w11",
		"a value came back between the method and the driver")
	_check(_delta(mark, after, "prop_container_take=") == 2.0, "w11",
		"`putAll` was not accounted as one take per value: %s" % after)
	_check(_delta(mark, after, "prop_container_release=") == 2.0, "w11",
		"the two removals through the views were not accounted: %s" % after)
	_check(_delta(mark, after, "prop_settle_changed=") == 0.0, "w11",
		"a container read had to repair what the views already owned: %s" % after)
	_check(_delta(mark, after, "prop_container_unheld=") == 0.0, "w11",
		"a view gave back a credential the property never held: %s" % after)

	# w12 — the bulk list mutations. `set` is the ordering test on the list side, `addAll` owes one credential per element
	# of the incoming collection, and `clear` owes every credential the list still held, at the clear.
	host.call("kotlin_pack_begin")
	mark = _script_probe()
	seen = _observe("w12", str(host.call("kotlin_write_alias_bulk")))
	after = _script_probe()
	_check(_text(seen, "oneHeld=") == "true", "w12",
		"the list did not hold the element whose creation credential went: %s" % seen)
	_check(_text(seen, "oneDead=") == "true", "w12", "`set` kept the credential for the element it replaced: %s" % seen)
	_check(_text(seen, "twoHeld=") == "true", "w12", "`set` did not leave the incoming element held: %s" % seen)
	_check(_text(seen, "threeHeld=") == "true", "w12",
		"`addAll` did not take a credential for the element of the incoming collection: %s" % seen)
	_check(_text(seen, "twoDead=") == "true", "w12", "`clear` kept a credential: %s" % seen)
	_check(_text(seen, "threeDead=") == "true", "w12", "`clear` kept a credential: %s" % seen)
	_check(_delta(mark, after, "prop_container_take=") == 3.0, "w12",
		"the add, the set and the addAll were not accounted as three takes: %s" % after)
	_check(_delta(mark, after, "prop_container_release=") == 3.0, "w12",
		"the replaced element and the two the clear retired were not accounted: %s" % after)
	_check(_delta(mark, after, "prop_settle_changed=") == 0.0, "w12",
		"a container read had to repair what the bulk mutations already owned: %s" % after)
	_check(_delta(mark, after, "prop_lease_fail=") == 0.0, "w12",
		"a take was refused on a live resource: %s" % after)

	# w10b/w12b — a mutation that installs the element the container *already* holds, with the container the only holder.
	# This is what makes the take-then-give-back order inside a mutation load-bearing rather than a convention: the count
	# goes 1→2 inside the take and back 2→1 inside the give-back, so the element never reaches zero. A give-then-take order
	# takes it 1→0, the element dies under the mutation, and the take that follows is a `prop_lease_fail` on an id ObjectDB
	# has already retired — the container twin of w2b.
	host.call("kotlin_pack_begin")
	host.call("kotlin_styles_begin")
	mark = _script_probe()
	seen = _observe("w12b", str(host.call("kotlin_write_alias_self_set")))
	after = _script_probe()
	var q_id = _id(seen, "id=")
	_check(_cell(seen, "before=") == 1, "w12b", "the container was not the single holder before the set: %s" % seen)
	_check(_text(seen, "alive=") == "true", "w12b",
		"setting a slot to the element it already held dropped it to zero between the give-back and the take: %s" % seen)
	_check(_cell(seen, "refs=") == 1, "w12b",
		"setting a slot to the element it already held left more than the one credential: %s" % seen)
	_check(is_instance_id_valid(q_id), "w12b", "the element did not survive the method's return")
	_check(_delta(mark, after, "prop_container_take=") == 2.0, "w12b",
		"the add and the self-set were not accounted as two takes: %s" % after)
	_check(_delta(mark, after, "prop_container_release=") == 1.0, "w12b",
		"the self-set was not accounted as one give-back: %s" % after)
	_check(_delta(mark, after, "prop_lease_fail=") == 0.0, "w12b",
		"a take was refused on a live resource: %s" % after)
	_check(_delta(mark, after, "prop_container_unheld=") == 0.0, "w12b",
		"the self-set gave back a credential the property never held: %s" % after)
	host.call("kotlin_pack_remove_last")
	_check(not is_instance_id_valid(q_id), "w12b", "removing through the alias kept the reference")

	mark = _script_probe()
	seen = _observe("w10b", str(host.call("kotlin_write_alias_self_entry")))
	after = _script_probe()
	var q2_id = _id(seen, "id=")
	_check(_cell(seen, "before=") == 1, "w10b", "the map was not the single holder before the setValue: %s" % seen)
	_check(_text(seen, "alive=") == "true", "w10b",
		"setting an entry to the value it already held dropped it to zero between the give-back and the take: %s" % seen)
	_check(_cell(seen, "refs=") == 1, "w10b",
		"setting an entry to the value it already held left more than the one credential: %s" % seen)
	_check(is_instance_id_valid(q2_id), "w10b", "the value did not survive the method's return")
	_check(_delta(mark, after, "prop_container_take=") == 2.0, "w10b",
		"the put and the self-setValue were not accounted as two takes: %s" % after)
	_check(_delta(mark, after, "prop_container_release=") == 1.0, "w10b",
		"the self-setValue was not accounted as one give-back: %s" % after)
	_check(_delta(mark, after, "prop_lease_fail=") == 0.0, "w10b",
		"a take was refused on a live resource: %s" % after)
	host.call("kotlin_styles_remove", "s")
	_check(not is_instance_id_valid(q2_id), "w10b", "removing through the alias kept the reference")

	# w13 — the other half of the claim. `pack = listOf()` replaces the field with a list nobody else can hold, which
	# detaches this property's claim from the alias the method still holds, so the `add` that follows takes no credential
	# and the resource dies at `release()` — the correct answer, because nothing in the object graph names it any more.
	# Without the detach the alias would keep taking references for a property that no longer contains them, and nothing
	# could reclaim them until the instance died. The detach and the attach are two each, not one: the read-only *type*
	# `List` says nothing about the object behind it (`(pack as MutableList).add(…)` reaches it), so the interim value is
	# an owning container too — installed and attached on the way in, detached on the way out when the restore replaces
	# it. That is also why this method's `prop_container_raw` delta is now zero where it used to be one.
	host.call("kotlin_pack_begin")
	mark = _script_probe()
	seen = _observe("w13", str(host.call("kotlin_write_alias_detach")))
	after = _script_probe()
	var x_id = _id(seen, "id=")
	_check(_cell(seen, "added=") == 1, "w13",
		"a container the property stopped naming still took a reference for an element: %s" % seen)
	_check(_text(seen, "died=") == "true", "w13",
		"the detached container held a reference nothing could reclaim: %s" % seen)
	_check(_text(seen, "dead=") == "true", "w13",
		"the element survived its own release with nothing naming it: %s" % seen)
	_check(not is_instance_id_valid(x_id), "w13", "the element came back between the method and the driver")
	_check(_delta(mark, after, "prop_container_detach=") == 2.0, "w13",
		"replacing the field did not detach both the alias and the interim container: %s" % after)
	_check(_delta(mark, after, "prop_container_take=") == 0.0, "w13",
		"the detached container took a credential: %s" % after)
	_check(_delta(mark, after, "prop_container_attach=") == 2.0, "w13",
		"the interim container and the restore were not attached once each: %s" % after)
	_check(_delta(mark, after, "prop_container_raw=") == 0.0, "w13",
		"a read-only factory installed a raw container behind the property: %s" % after)

	# w15 — object identity, which is the assertion that separates "the property names the author's container" from "the
	# property names a wrapper over the author's storage". A wrapper passes every ledger cell in this group: it delegates
	# to the same list, so the contents agree and the reference arithmetic agrees. Only `===` can tell that a mutation
	# through the retained alias is now mutating something the property is not, which is why this case reads the identity
	# rather than another counter.
	mark = _script_probe()
	seen = _observe("w15", str(host.call("kotlin_alias_identity")))
	after = _script_probe()
	var w15_id = _id(seen, "id=")
	_check(_text(seen, "listSame=") == "true", "w15",
		"the list the property names is not the object the script holds: %s" % seen)
	_check(_text(seen, "mapSame=") == "true", "w15",
		"the map the property names is not the object the script holds: %s" % seen)
	_check(_text(seen, "againSame=") == "true", "w15",
		"re-assigning the same container replaced it with a different object: %s" % seen)
	_check(_cell(seen, "throughAlias=") == 1, "w15",
		"an element added through the alias is not in the property: %s" % seen)
	_check(_text(seen, "alive=") == "true", "w15",
		"the element did not survive its own release while the container named it: %s" % seen)
	_check(_delta(mark, after, "prop_container_raw=") == 0.0, "w15",
		"a covered factory did not produce the container the property installed: %s" % after)
	_check(_delta(mark, after, "prop_container_attach=") == 2.0, "w15",
		"the two aliases were not attached once each, so the second `pack = packAlias` attached twice: %s" % after)
	_check(_delta(mark, after, "prop_container_detach=") == 2.0, "w15",
		"the two values the properties stopped naming were not detached: %s" % after)
	_check(_delta(mark, after, "prop_container_take=") == 1.0, "w15",
		"the add through the alias was not accounted as one take: %s" % after)
	_check(_delta(mark, after, "prop_settle_changed=") == 0.0, "w15",
		"reading the property had to repair what the change already owned: %s" % after)
	_check(is_instance_id_valid(w15_id), "w15",
		"the element the property and the alias both name did not survive the method's return: %s" % seen)
	mark = _script_probe()
	host.call("kotlin_pack_remove_last")
	after = _script_probe()
	_check(not is_instance_id_valid(w15_id), "w15", "removing through the alias kept the reference")
	_check(_delta(mark, after, "prop_container_release=") == 1.0, "w15",
		"removing through the alias did not give the credential back: %s" % after)

	# w16/w17 — a freed `RefCounted` as an element. `NodeAccess.isRefCounted(id)` is `isClass(id, "RefCounted")`, which
	# answers false for a freed object, so the element's Kotlin type is the only thing that can tell "a scalar" from "a
	# resource that just died"; the old take answered null for both and added the dead id with no credential and no
	# counter. w16 is the container channel, which refuses by throwing (its only caller is user Kotlin inside a
	# dispatch); w17 is the accessor channel, which refuses by answering null, because 4.8 gives `Object::set` no
	# exception to carry it on. Both have to leave the state they found.
	mark = _script_probe()
	seen = _observe("w16", str(host.call("kotlin_alias_add_dead")))
	after = _script_probe()
	var w16_dead = _id(seen, "deadId=")
	var w16_live = _id(seen, "liveId=")
	_check(_text(seen, "deadDied=") == "true", "w16", "the second resource did not die at its own release: %s" % seen)
	_check(not is_instance_id_valid(w16_dead), "w16", "the freed resource is still in ObjectDB: %s" % seen)
	_check(_text(seen, "refused=") == "yes", "w16",
		"adding a freed RefCounted to an exported container was silently skipped instead of refused: %s" % seen)
	_check(_cell(seen, "size=") == 1, "w16",
		"the refused add changed the container: %s" % seen)
	_check(_text(seen, "liveAlive=") == "true", "w16",
		"the refused add dropped the element the container already held: %s" % seen)
	_check(_cell(seen, "liveRefs=") == 1, "w16",
		"the refused add changed the live element's credential count: %s" % seen)
	_check(_delta(mark, after, "prop_take_dead=") == 1.0, "w16",
		"the refusal was not counted: %s" % after)
	_check(_delta(mark, after, "prop_container_take=") == 1.0, "w16",
		"the live add was not accounted, or the dead one was: %s" % after)
	_check(_delta(mark, after, "prop_lease_fail=") == 0.0, "w16",
		"the refusal went out as a failed lease rather than as a dead element: %s" % after)
	_check(_delta(mark, after, "prop_container_unheld=") == 0.0, "w16",
		"the refusal left a credential no property held: %s" % after)
	host.call("kotlin_pack_remove_last")
	_check(not is_instance_id_valid(w16_live), "w16", "removing through the alias kept the live element's reference")

	mark = _script_probe()
	seen = _observe("w17", str(host.call("kotlin_write_dead_value")))
	after = _script_probe()
	var w17_dead = _id(seen, "deadId=")
	var w17_live = _id(seen, "liveId=")
	_check(_text(seen, "deadDied=") == "true", "w17", "the second resource did not die at its own release: %s" % seen)
	_check(not is_instance_id_valid(w17_dead), "w17", "the freed resource is still in ObjectDB: %s" % seen)
	_check(_cell(seen, "before=") == 1 and _cell(seen, "after=") == 1, "w17",
		"the refused write changed the field: %s" % seen)
	_check(_text(seen, "same=") == "true", "w17",
		"the refused write replaced the container the script holds: %s" % seen)
	_check(_text(seen, "liveAlive=") == "true", "w17",
		"the refused write dropped the element the field already named: %s" % seen)
	_check(_cell(seen, "liveRefs=") == 1, "w17",
		"the refused write changed the live element's credential count: %s" % seen)
	_check(_delta(mark, after, "prop_take_dead=") == 1.0, "w17",
		"the accessor's refusal was not counted: %s" % after)
	_check(_delta(mark, after, "prop_write_release=") == 0.0, "w17",
		"the refused write gave back the field's old credentials: %s" % after)
	_check(_delta(mark, after, "prop_container_detach=") == 1.0, "w17",
		"the refused write detached the container it left installed: %s" % after)
	_check(_delta(mark, after, "prop_settle_changed=") == 0.0, "w17",
		"the read after the refusal had to repair the field: %s" % after)
	host.call("kotlin_pack_remove_last")
	_check(not is_instance_id_valid(w17_live), "w17", "removing through the alias kept the live element's reference")

	# w18 — a **generic** helper mutates the container the property names. `tmpAppendGeneric`/`tmpPutGeneric` declare
	# `List<T>` and `Map<K, V>`, so no `RefCounted` appears at their declaration and the ownership pass leaves them
	# alone — a generic helper is ordinary Kotlin and must stay legal. They take the credential anyway, because the
	# object handed to them is an `OwnedList`/`OwnedMap`, which *is* a `MutableList`/`MutableMap`, so `as MutableList<T>`
	# reaches the hooks instead of escaping them. This is the control for the qualified-name hole: refusing a generic
	# helper that *creates* a raw container must not cost the author the generic helper that mutates an owning one.
	mark = _script_probe()
	seen = _observe("w18", str(host.call("kotlin_generic_alias_add")))
	after = _script_probe()
	var w18_id = _id(seen, "id=")
	var w18_map_id = _id(seen, "mapId=")
	# `died=false` is the assertion, not a weak one: the caller's own `release()` did *not* drop the element, because the
	# generic helper's mutation already took the container's credential. Had `as MutableList<T>` escaped the hooks, the
	# release would have been the last reference — `died=true` with a dangling id left in the property.
	_check(_text(seen, "died=") == "false", "w18",
		"the element died at the caller's release, so the add through a generic helper took no credential: %s" % seen)
	_check(_text(seen, "alive=") == "true", "w18",
		"an add through a generic helper did not keep the element alive: %s" % seen)
	_check(_text(seen, "mapDied=") == "false", "w18",
		"the map element died at the caller's release, so the put through a generic helper took no credential: %s" % seen)
	_check(_text(seen, "mapAlive=") == "true", "w18",
		"a put through a generic helper did not keep the element alive: %s" % seen)
	_check(_text(seen, "listSame=") == "true", "w18",
		"the property does not name the object the generic helper mutated: %s" % seen)
	_check(_text(seen, "mapSame=") == "true", "w18",
		"the map property does not name the object the generic helper mutated: %s" % seen)
	_check(_cell(seen, "size=") == 1, "w18",
		"the element the generic helper added is not in the property: %s" % seen)
	_check(_cell(seen, "mapSize=") == 1, "w18",
		"the entry the generic helper put is not in the property: %s" % seen)
	_check(_cell(seen, "refs=") == 1, "w18",
		"the container's credential is not the element's only remaining reference: %s" % seen)
	_check(_cell(seen, "mapRefs=") == 1, "w18",
		"the container's credential is not the map element's only remaining reference: %s" % seen)
	_check(_delta(mark, after, "prop_container_take=") == 2.0, "w18",
		"the two mutations through a generic helper were not accounted as one take each: %s" % after)
	_check(_delta(mark, after, "prop_container_raw=") == 0.0, "w18",
		"a generic helper installed a raw container behind a property: %s" % after)
	_check(_delta(mark, after, "prop_container_attach=") == 2.0, "w18",
		"the two aliases were not attached once each: %s" % after)
	_check(_delta(mark, after, "prop_container_detach=") == 2.0, "w18",
		"the two values the properties stopped naming were not detached: %s" % after)
	_check(_delta(mark, after, "prop_settle_changed=") == 0.0, "w18",
		"reading the property had to repair what the generic helper's mutation already owned: %s" % after)
	_check(is_instance_id_valid(w18_id), "w18",
		"the element a generic helper added did not survive the method's return: %s" % seen)
	_check(is_instance_id_valid(w18_map_id), "w18",
		"the element a generic helper put did not survive the method's return: %s" % seen)
	mark = _script_probe()
	host.call("kotlin_pack_remove_last")
	host.call("kotlin_styles_remove", "generic")
	after = _script_probe()
	_check(not is_instance_id_valid(w18_id), "w18", "removing through the alias kept the reference")
	_check(not is_instance_id_valid(w18_map_id), "w18", "removing the entry through the alias kept the reference")
	_check(_delta(mark, after, "prop_container_release=") == 2.0, "w18",
		"the two removals did not give their credentials back: %s" % after)

	# w19 — the whole expression, not the call it starts with. `pack = mutableListOf<RefCounted>() +
	# tmpRawTail<RefCounted>()` was accepted on its first call, and `plus` answered a fresh raw copy: the element added
	# afterwards took no credential and died at the caller's own `release()` (`alive=false`, `prop_container_take`
	# unmoved, `prop_container_raw` +1 — the red this round archived in
	# `logs/qoder-parity/c3-expression-tail-before.log`). Every write whose value is an operation is refused at its line
	# now, and the refusals are measured in `dev.py` (`refused-expression-tail-*`). What is *accepted* is the shape the
	# refusal's own remedy names — `.also { }`, which answers its receiver, written on a continuation line so the
	# expression crosses a newline. This is its runtime half: the object installed is the object the rewrite made owning,
	# so `first` is leased at the install and `second`, added through the generic helper afterwards, at the change.
	mark = _script_probe()
	seen = _observe("w19", str(host.call("kotlin_expression_also_add")))
	after = _script_probe()
	var w19_id = _id(seen, "id=")
	var w19_second_id = _id(seen, "secondId=")
	_check(_text(seen, "died=") == "false", "w19",
		"the caller's own release was the first element's last reference, so the install leased nothing: %s" % seen)
	_check(_text(seen, "secondDied=") == "false", "w19",
		"the caller's own release was the second element's last reference, so the add took no credential: %s" % seen)
	_check(_text(seen, "alive=") == "true", "w19",
		"the element the expression installed did not survive the method's return: %s" % seen)
	_check(_text(seen, "secondAlive=") == "true", "w19",
		"the element added after the install did not survive the method's return: %s" % seen)
	_check(_cell(seen, "size=") == 2, "w19",
		"the container the expression answered is not the one the property names: %s" % seen)
	_check(_cell(seen, "refs=") == 1, "w19",
		"the install's lease is not the first element's only remaining reference: %s" % seen)
	_check(_cell(seen, "secondRefs=") == 1, "w19",
		"the container's credential is not the second element's only remaining reference: %s" % seen)
	_check(is_instance_id_valid(w19_id), "w19", "the first element is no longer in ObjectDB: %s" % seen)
	_check(is_instance_id_valid(w19_second_id), "w19", "the second element is no longer in ObjectDB: %s" % seen)
	_check(_delta(mark, after, "prop_write_take=") == 1.0, "w19",
		"the install did not lease the element the expression carried: %s" % after)
	_check(_delta(mark, after, "prop_container_take=") == 1.0, "w19",
		"the add through the installed container was not accounted as one take: %s" % after)
	_check(_delta(mark, after, "prop_container_raw=") == 0.0, "w19",
		"an expression suffix installed a raw container behind a property: %s" % after)
	_check(_delta(mark, after, "prop_container_attach=") == 1.0, "w19",
		"the container the expression answered was not attached: %s" % after)
	_check(_delta(mark, after, "prop_container_detach=") == 1.0, "w19",
		"the value the property stopped naming was not detached: %s" % after)
	_check(_delta(mark, after, "prop_settle_changed=") == 0.0, "w19",
		"reading the property had to repair what the install and the add already owned: %s" % after)
	mark = _script_probe()
	host.call("kotlin_expression_also_clear")
	after = _script_probe()
	_check(not is_instance_id_valid(w19_id), "w19", "removing through the property kept the first element's reference")
	_check(not is_instance_id_valid(w19_second_id), "w19",
		"removing through the property kept the second element's reference")
	_check(_delta(mark, after, "prop_container_release=") == 2.0, "w19",
		"the two removals did not give their credentials back: %s" % after)

	# w20 — the container a **fresh** instance is seeded with. The generated state constructor assigns every writable
	# export its declared default, and it assigns it *through that property's own accessor*, so the seeding is a write
	# like any other — and seeding the declared `listOf()` used to install a raw `ArrayList` over the owning container
	# the source rewrite had already put in the field. Nothing owned the replacement, so the first change through the
	# property took no credential and the element died at its caller's own `release()`.
	# `logs/qoder-parity/c3-raw-site-attribution.log` attributes all 24 `prop_container_raw` counts of that run to this
	# one line and to nothing else. The seed is an owning container now, and this window builds its own host so the
	# seeding's own counters are inside the delta and `kotlin_seed_take` is the first thing that touches the field.
	var seed_mark = _script_probe()
	var seeded = Node2D.new()
	seeded.name = "Seeded"
	seeded.set_script(script_res)
	add_child(seeded)
	var seed_seen = _observe("w20", str(seeded.call("kotlin_seed_take")))
	var seed_after = _script_probe()
	var w20_id = _id(seed_seen, "id=")
	_check(_text(seed_seen, "died=") == "false", "w20",
		"the caller's own release was the element's last reference, so a change to the container a fresh instance was " +
		"seeded with took no credential: %s" % seed_seen)
	_check(_text(seed_seen, "alive=") == "true", "w20",
		"the element added to the seeded container did not survive the method's return: %s" % seed_seen)
	_check(_cell(seed_seen, "size=") == 1, "w20",
		"the seeded container the property names does not hold the element: %s" % seed_seen)
	_check(_cell(seed_seen, "refs=") == 1, "w20",
		"the seeded container's credential is not the element's only remaining reference: %s" % seed_seen)
	_check(is_instance_id_valid(w20_id), "w20", "the seeded element is no longer in ObjectDB: %s" % seed_seen)
	_check(_delta(seed_mark, seed_after, "prop_container_take=") == 1.0, "w20",
		"the add to the seeded container was not accounted as one take: %s" % seed_after)
	# The seeding's own two cells, and the asymmetry between them is the mechanism rather than a loose end: each
	# reference-bearing container export (`pack`, `styles`) is seeded through its accessor, so each seeded container
	# gets this property's claim attached — while `prop_container_detach` stays put because the value the seed replaced
	# was written to the field by the user class's own initializer and never went through the accessor, so it holds no
	# claim for this property and `claims.detach` answers false (`ExportedRefs.reattach:87-93`).
	_check(_delta(seed_mark, seed_after, "prop_container_attach=") == 2.0, "w20",
		"the two seeded reference-bearing containers were not attached to their property: %s" % seed_after)
	_check(_delta(seed_mark, seed_after, "prop_container_detach=") == 0.0, "w20",
		"the seeding detached a claim the initializer's container never held: %s" % seed_after)
	_check(_delta(seed_mark, seed_after, "prop_write_take=") == 0.0, "w20",
		"the seed carried an element it should not have: an @Export container default has to be empty: %s" % seed_after)
	_check(_delta(seed_mark, seed_after, "prop_container_raw=") == 0.0, "w20",
		"the state constructor seeded a raw container behind a reference-bearing property: %s" % seed_after)
	_check(_delta(seed_mark, seed_after, "prop_write_raw_refused=") == 0.0, "w20",
		"the setter had to refuse the seed, so the state constructor still builds a raw container: %s" % seed_after)
	_check(_delta(seed_mark, seed_after, "prop_settle_changed=") == 0.0, "w20",
		"reading the property had to repair what the seeded container's change already owned: %s" % seed_after)
	seed_mark = _script_probe()
	seeded.call("kotlin_seed_clear")
	seed_after = _script_probe()
	_check(not is_instance_id_valid(w20_id), "w20", "clearing the seeded container kept the element's reference")
	_check(_delta(seed_mark, seed_after, "prop_container_release=") == 1.0, "w20",
		"the removal did not give the seeded element's credential back: %s" % seed_after)
	seeded.free()
	seeded = null

	host.free()
	host = null
	var group_after = _script_probe()
	_check(_value(group_after, "owned_live=") == _value(group_mark, "owned_live="), "w6",
		"the group left a lease behind: %s" % group_after)
	_check(_delta(group_mark, group_after, "prop_lease_fail=") == 0.0, "w6",
		"a write could not take a reference it owed: %s" % group_after)
	_check(_delta(group_mark, group_after, "prop_reconcile_fail=") == 0.0, "w6",
		"a settle could not take a reference it owed: %s" % group_after)
	_check(_delta(group_mark, group_after, "prop_write_detached=") == 0.0, "w6",
		"a write was attributed to no incarnation: %s" % group_after)
	# The two defence lines are allowed to exist and are not allowed to have work to do: over the whole group a container
	# read must never find the credentials out of agreement with the elements, and a container must never give back one no
	# property held. Either cell moving means ownership is still happening at the read rather than at the change.
	_check(_delta(group_mark, group_after, "prop_settle_changed=") == 0.0, "w14",
		"a container read had to repair what a change already owned: %s" % group_after)
	_check(_delta(group_mark, group_after, "prop_container_unheld=") == 0.0, "w14",
		"a container gave back a credential no property held: %s" % group_after)

# --- the Kotlin-side field write, which is not the export channel ------------------------------------------
#
# g1 was this suite's dangling-wrapper negative: `style = fresh` reached no callback, `fresh.release()` took the only
# reference away, and the field was left naming an id ObjectDB no longer had — a stale export read (`prop_get_dead`), a
# Kotlin read that raised at the boundary, and a `set("style", null)` to heal it. Write-time ownership removes the
# dangling state rather than guarding it, so the case is a positive now and the guard moves to g2, which has one
# honest subject left: a **Node** export. A node has no reference count, so nothing can hold it, and freeing it from
# the driver leaves the field naming a dead id exactly the way the old g1 did — the engine nulls its own freed Object
# properties, and `prop_get_dead` is this binding doing the same.

func _direct_field() -> void:
	var before = _script_probe()
	var mark = _script_probe()
	var held_id = holder.call("kotlin_hold_style_direct")
	var after = _script_probe()
	_check(is_instance_id_valid(held_id), "g",
		"the Kotlin-side write did not hold the resource whose creation credential it released")
	_check(_refs(holder) == 1, "g",
		"the property's own lease is not the single reference left: refs=%d" % _refs(holder))
	_check(holder.get("style") != null and holder.get("style").get_instance_id() == held_id, "g",
		"the export channel does not read back what the Kotlin write installed")
	_check(_delta(mark, after, "prop_write_take=") == 1.0, "g",
		"the Kotlin-side write did not take a lease of its own: %s" % after)
	_check(_delta(mark, after, "prop_write_detached=") == 0.0, "g",
		"a mounted host's write was answered as a detached one: %s" % after)
	_check(_delta(mark, after, "prop_reconcile_take=") == 0.0, "g",
		"the boundary pass took a lease the write-time accessor had already taken: %s" % after)
	var state = str(holder.call("kotlin_state"))
	_check(state.contains("style=%d refs=1" % held_id), "g",
		"the field does not read back as a held resource inside Kotlin: %s" % state)
	_check(holder.call("kotlin_style_refs_safe") == 1, "g",
		"the isAlive guard did not report a held resource: %s" % str(holder.call("kotlin_style_refs_safe")))
	mark = _script_probe()
	holder.set("style", null)
	after = _script_probe()
	_check(not is_instance_id_valid(held_id), "g", "clearing through the engine channel did not give the lease back")
	_check(_delta(mark, after, "prop_write_release=") == 1.0, "g",
		"the engine channel's clear was not accounted as a write-time release: %s" % after)
	state = str(holder.call("kotlin_state"))
	_check(state.contains("style=0 refs=-1"), "g", "the field is not back at its null default: %s" % state)
	_check(holder.call("kotlin_style_refs_safe") == -1, "g", "a null field does not answer -1")
	_check(_value(after, "owned_live=") == _value(before, "owned_live="), "g",
		"the direct write left a lease behind: %s" % after)

	# g2 — the read-side guard's remaining subject. The refusal is issued through a plain `get()` here rather than a
	# deferred call: `prop_get_dead` *answers* NIL instead of raising, which is what keeps an Inspector refresh of a
	# freed reference from becoming an error, so the driver survives it and reads the counters directly.
	var victim = Node2D.new()
	var victim_id = victim.get_instance_id()
	holder.set("target", victim)
	_check(holder.call("kotlin_target_id") == victim_id, "g", "the node export did not reach the field")
	victim.free()
	victim = null
	mark = _script_probe()
	var got = holder.get("target")
	after = _script_probe()
	_check(got == null, "g", "the freed node still reads back as an object")
	_check(_delta(mark, after, "prop_get_dead=") == 1.0, "g",
		"reading the stale node field did not report prop_get_dead: %s" % after)
	_check(_delta(mark, after, "prop_get_fail=") == 0.0, "g",
		"a freed reference was reported as a failed read instead of a null one: %s" % after)
	_check(holder.get("label") == "checked", "g", "the host itself stopped answering reads")
	state = str(holder.call("kotlin_state"))
	_check(state.contains("target=%d" % victim_id), "g",
		"the Kotlin field does not still name the freed node: %s" % state)
	holder.set("target", null)
	_check(holder.call("kotlin_target_id") == 0, "g", "the healed node field does not answer 0")
	_check(holder.get("target") == null, "g", "the export channel still answers for the healed node field")

	# The same write, but with the host-owned creation reference kept: the resource outlives the local and dies with
	# the host. `Godot.instantiateRef(name, owner)` already registers that one reference, so nothing is retained here.
	#
	# Two references and `owned_live` +2 — the creation credential and the property's own lease — which is what the
	# write-time accessor produces at the instant of the assignment rather than at the end of the dispatch; the
	# `prop_reconcile_take` cell below is the assertion that the boundary pass had nothing left to do. The host still
	# gives both back when it dies.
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
	_check(_delta(kept_mark, kept_after, "prop_write_take=") == 1.0, "g",
		"the Kotlin-side write did not take a lease at the write: %s" % kept_after)
	_check(_delta(kept_mark, kept_after, "prop_reconcile_take=") == 0.0, "g",
		"the boundary pass re-took a lease the accessor already held: %s" % kept_after)
	holder.free()
	_check(not is_instance_id_valid(kept_id), "g",
		"the host died and left the reference its script retained")
	_check(_value(_script_probe(), "owned_live=") == _value(kept_mark, "owned_live="), "g",
		"the host died without giving its retained reference back")
	holder = null

# --- ⑤ the contract the Inspector and UndoRedo read, which is the same table ------------------------------

func _editor_contract() -> void:
	var all_listed = script_res.get_script_property_list()
	# P5-64 — like GDScript's, the Script-level list opens with the script's own section header (a
	# PROPERTY_USAGE_CATEGORY entry naming the file); the properties follow it.
	_check(all_listed.size() > 0 and int(all_listed[0]["usage"]) & PROPERTY_USAGE_CATEGORY
			and str(all_listed[0]["hint_string"]) == script_res.resource_path, "h",
		"the Script-level list does not open with its section header: %s" % str(all_listed.slice(0, 1)))
	var listed = all_listed.filter(func(entry): return not (int(entry["usage"]) & PROPERTY_USAGE_CATEGORY))
	_check(listed.size() == PAIRS.size(), "h",
		"the Script-level list has %d properties, expected %d" % [listed.size(), PAIRS.size()])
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
	# P0-2's process-wide invariants. `prop_reconcile_fail` means a field named a `RefCounted` the boundary pass could
	# not take a reference on, `prop_reconcile_skip` that a reference-bearing property had no accessor to read back,
	# and `prop_write_detached` that a write was answered by no incarnation — each one is a lease that silently never
	# comes back, which is the failure mode this whole group exists to close.
	_check(_value(after, "prop_reconcile_fail=") == 0.0, "j", "a reconcile could not take a reference it owed")
	_check(_value(after, "prop_reconcile_skip=") == 0.0, "j", "a reference-bearing property had no accessor")
	_check(_value(after, "prop_write_detached=") == 0.0, "j", "a write was attributed to no incarnation")
	_check(_value(after, "prop_container_unheld=") == 0.0, "j",
		"a container gave back a credential no property held")
	# Two cells that have to stay at zero **absolutely**, not only inside a window's delta: every channel that can reach
	# a reference-bearing property — a script write, the engine's `set`, the state constructor's seeding and an
	# engine-marshalled `List<RefCounted>`/`Map<String, RefCounted>` argument — builds an owning container, so a raw one
	# arriving at all is the defect. `prop_container_raw` is the second line counting one that got installed anyway, and
	# `prop_write_raw_refused` is the first line refusing it before anything is taken, assigned or detached; either
	# moving means some channel still builds a container nothing owns. A cell that is not in the probe state at all reads
	# as -1 here and fails the same way, which is the point: the counter is part of the contract.
	_check(_value(after, "prop_container_raw=") == 0.0, "j",
		"a raw container was installed behind a reference-bearing property: %s" % after)
	_check(_value(after, "prop_write_raw_refused=") == 0.0, "j",
		"the setter had to refuse a raw container, so a channel still builds one: %s" % after)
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
	# Exactly one dead read, and it is g2's freed **node**: a `RefCounted` export can no longer produce one, because
	# the write-time accessor holds the resource for as long as the field names it. A second one means a field was
	# left naming something nothing held.
	_check(_value(after, "prop_get_dead=") == _value(begin, "prop_get_dead=") + 1.0, "j",
		"the freed node export was not the only dead read")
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
	# The shared tail, so this scene can run in the products and the simulator like every other probe: it frees the
	# scene, waits for the locals to unwind, then reads the seven-cell cleanup ledger and writes probe-result.json.
	# The loader is unregistered above it because a format loader outliving the scene is this scene's own residue,
	# not something the shared tail knows about.
	preload("res://scene/probe_result.gd").finish(get_tree(), "export_probe", failures)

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

# An instance id is 64 bits and negative for a resource, so it must not travel through `_value`: that parses a float,
# which rounds the low bits away, and `is_instance_id_valid` is then handed an id ObjectDB never issued — which the
# engine reports for itself (`slot >= slot_max`, core/object/object.h:920) on top of failing the case.
# The w group's evidence: the observation a Kotlin method made *inside itself*, printed verbatim so the archived log
# carries the numbers the assertions were derived from rather than only their pass/fail.
func _observe(tag: String, text: String) -> String:
	print("EXPORT_OBSERVE ", tag, " ", text)
	return text

func _id(state: String, key: String) -> int:
	var index := state.find(key)
	if index < 0:
		return 0
	return int(state.substr(index + key.length()).split(" ")[0])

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
