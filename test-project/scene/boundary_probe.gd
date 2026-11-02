extends Node

# A3 acceptance: the two declared boundary types the object channel lacked, plus the typed-element rule.
#
# `StringName` and `GodotObject` are the same kind of claim a script already made for `Node` or `Double` — a line in
# a signature the generator turns into a table entry — so every case below goes through a *call*, an *emission* or a
# *published type*, never through a binding-internal helper. What each case is picking at:
#
#  * **B/C** write a name out. `String` and `StringName` are the same contents in two Variant types, and the type is
#    what a GDScript caller that declared `StringName` checks. The UTF-8 pair is the reason the write goes through
#    `variant_construct(STRING_NAME, …, String)` instead of the Latin-1 interning the metadata path uses: a mangled
#    name still *compares* equal to nothing, so a driver has to compare the text, not just the kind.
#  * **E/F** carry an object with no class promised. A `Node2D` and a `LabelSettings` reach one signature, the
#    engine's own `get_class` answers inside the script, and a freed id comes back as `null` rather than as a
#    wrapper that would dereference `ObjData::obj`.
#  * **G/H/I** are the containers. `List<GodotObject>` asks only that `ObjectDB` answers for each element, while
#    `List<Node2D>` additionally runs the class test per element — measured against GDScript's *typed arrays*, the
#    spelling a game actually writes.
#  * **J** is the handover again, on the mixed container: a returned `List<GodotObject>` refs the resource element
#    and does not ref the node element, because that is what `Variant(Object *)` does per element, not what the
#    declared type says.
#  * **K/L/M** are the emission and the read-back of both kinds, on a Kotlin-declared signal (the typed write) and
#    on a GDScript-declared one (the walk on the receiving side).
#  * **M** asks a name getter for an INT. The refusal raises to the closure boundary rather than answering the empty
#    name, so `sig_arg_refused` and `boundary_sites` are the assertions, and the process is the second one.
#  * **N** is the metadata: the argument slot, the return slot and the published signal list now say STRING_NAME /
#    OBJECT / ARRAY / DICTIONARY, which is what the editor's Connections panel and a typed `callv()` read.

const STORE_PATH := "res://scripts/boundary_store.kt"

var failures := 0
var store = null
var store_script = null

var alpha = null
var beta = null
var plain = null
var settings = null
var shade = null

var renamed_fires := 0
var any_fires := 0
var renamed_kind := -1
var renamed_text := ""
var renamed_amount := -1
var any_id := -1
var any_kind := -1

signal gd_bad(value)
signal gd_containers(nodes, by_name)

func _on_renamed(what, amount) -> void:
	renamed_fires += 1
	renamed_kind = typeof(what)
	renamed_text = str(what)
	renamed_amount = int(amount)

func _on_any(what, amount) -> void:
	any_fires += 1
	any_kind = typeof(what)
	any_id = int(what.get_instance_id())

func _ready() -> void:
	print("BOUNDARY_BEGIN godot=", Engine.get_version_info().get("string", "?"))
	store_script = ResourceLoader.load(STORE_PATH)
	_check(store_script != null and store_script.get_class() == "KotlinScript", "A",
		"boundary_store.kt loaded as %s" % ("null" if store_script == null else store_script.get_class()))
	if store_script == null:
		_finish()
		return

	store = Resource.new()
	store.set_script(store_script)
	var head := _probe()
	print("BOUNDARY_HEAD_STATE=", head)
	_check(_value(head, "instances_alive=") == 1.0, "A", "the scripted resource has no instance: %s" % head)
	_check(_value(head, "name_fail=") == 0.0, "A", "a name failed before the first case: %s" % head)
	_check(_value(head, "sig_arg_refused=") == 0.0, "A", "a getter refused before the first case: %s" % head)
	_check(_value(head, "boundary=") == 0.0, "A", "a boundary fault happened before the test started: %s" % head)

	alpha = Node2D.new()
	alpha.name = "alpha"
	add_child(alpha)
	beta = Node2D.new()
	beta.name = "beta"
	add_child(beta)
	plain = Node.new()
	plain.name = "plain"
	add_child(plain)
	settings = LabelSettings.new()
	shade = Gradient.new()

	# B: a name in and a name out, in both spellings GDScript can hand over.
	var before_b := _probe()
	var track: Variant = store.call("kotlin_track", &"run")
	_check(track != null and typeof(track) == TYPE_STRING_NAME, "B",
		"kotlin_track answered %s (%s)" % [typeof(track), str(track)])
	_check(str(track) == "run", "B", "the name came back as %s" % str(track))
	_check(track == &"run", "B", "the returned name does not compare equal to the one sent: %s" % str(track))
	# The text channel is a different writer, and it has to stay text.
	var as_text: Variant = store.call("kotlin_text", &"run")
	_check(as_text == "run" and typeof(as_text) == TYPE_STRING, "B", "kotlin_text answered %s" % str(as_text))
	# A String argument reaches a StringName parameter, because the reader is the tolerant one.
	_check(str(store.call("kotlin_track", "hero")) == "hero", "B", "a String was refused by a StringName parameter")
	var after_b := _probe()
	print("BOUNDARY_NAME_STATE=", after_b)
	_check(_delta(before_b, after_b, "arg_reads=") == 3.0, "B", "three name arguments were sent: %s" % after_b)
	_check(_delta(before_b, after_b, "name_fail=") == 0.0, "B", "a name write was refused: %s" % after_b)
	_check(_field(str(store.call("kotlin_state")), "name=").contains("hero"), "B",
		"the script recorded a different name: %s" % str(store.call("kotlin_state")))

	# C: the UTF-8 case, from GDScript's own name and from text built inside the script.
	var native: Variant = store.call("kotlin_track", &"玩家")
	_check(typeof(native) == TYPE_STRING_NAME and str(native) == "玩家", "C",
		"a non-Latin1 name round-tripped as %s (%s)" % [str(native), typeof(native)])
	var composed: Variant = store.call("kotlin_compose", "动画", "run")
	_check(typeof(composed) == TYPE_STRING_NAME and str(composed) == "动画-run", "C",
		"kotlin_compose answered %s (%s)" % [str(composed), typeof(composed)])

	# D: an INT where the declaration says StringName — refused, and the body never ran.
	var calls_before := _field(str(store.call("kotlin_state")), "calls=")
	var before_d := _probe()
	_check(_call1(store, "kotlin_track", 5) == null, "D", "an INT was accepted as a StringName")
	var after_d := _probe()
	print("BOUNDARY_NAME_REFUSAL=", after_d)
	_check(_delta(before_d, after_d, "err_invalid_argument=") == 1.0, "D", "the name refusal was not counted")
	_check(_delta(before_d, after_d, "arg_reads=") == 0.0, "D", "a refused name was counted as an argument read")
	_check(_field(str(store.call("kotlin_state")), "calls=") == calls_before, "D", "a refused name ran the method body")
	_check(str(store.call("kotlin_text", "still here")) == "still here", "D", "the dispatcher stopped after the refusal")

	# E: one signature, two families of object.
	var node_answer := str(store.call("kotlin_object_class", alpha))
	print("BOUNDARY_OBJECT_NODE=", node_answer)
	_check(node_answer == "class=Node2D alive=true id=%d" % alpha.get_instance_id(), "E",
		"a Node2D crossed as GodotObject as %s" % node_answer)
	var ref_answer := str(store.call("kotlin_object_class", settings))
	print("BOUNDARY_OBJECT_REF=", ref_answer)
	_check(ref_answer == "class=LabelSettings alive=true id=%d" % settings.get_instance_id(), "E",
		"a LabelSettings crossed as GodotObject as %s" % ref_answer)
	# The class question is the script's to ask, and the answer is the engine's cast.
	var shape_node := str(store.call("kotlin_object_shape", alpha))
	print("BOUNDARY_SHAPE_NODE=", shape_node)
	_check(shape_node == "node=alpha ref=no refcount=-1", "E", "a Node2D shaped as %s" % shape_node)
	var shape_ref := str(store.call("kotlin_object_shape", settings))
	print("BOUNDARY_SHAPE_REF=", shape_ref)
	_check(shape_ref.contains("node=no") and shape_ref.contains("ref=LabelSettings"), "E",
		"a LabelSettings shaped as %s" % shape_ref)

	# F: an object by id, alive and gone — the wrapper answers one way, GDScript the other.
	var looked: Variant = store.call("kotlin_object_of", alpha.get_instance_id())
	print("BOUNDARY_LOOKED=", looked)
	_check(looked != null and typeof(looked) == TYPE_OBJECT and looked == alpha, "F",
		"GodotObject.of(%d) answered %s" % [alpha.get_instance_id(), str(looked)])
	var doomed := Node2D.new()
	doomed.name = "doomed"
	add_child(doomed)
	var doomed_id := doomed.get_instance_id()
	store.call("kotlin_keep", doomed, 0)
	doomed.free()
	var before_f := _probe()
	var dead: Variant = store.call("kotlin_object_of", doomed_id)
	var after_f := _probe()
	print("BOUNDARY_DEAD_STATE=", after_f)
	_check(dead == null, "F", "a freed id came back as an object: %s" % str(dead))
	_check(_delta(before_f, after_f, "obj_gone=") == 0.0, "F", "a null object return was counted as a gone argument")
	var kept_state := str(store.call("kotlin_kept_state"))
	print("BOUNDARY_KEPT=", kept_state)
	_check(kept_state == "kept=%d alive=false cast=true" % doomed_id, "F",
		"the kept borrow did not report its own death: %s" % kept_state)
	_check(str(store.call("kotlin_object_class", beta)).contains("class=Node2D"), "F",
		"the dispatcher stopped after the freed id")

	# G: the unclassed containers in, in the emitters' own order.
	var mixed := str(store.call("kotlin_mixed", [alpha, settings, plain]))
	print("BOUNDARY_MIXED=", mixed)
	_check(mixed == "size=3 classes=Node2D,LabelSettings,Node", "G", "a List<GodotObject> read as %s" % mixed)
	var one := str(store.call("kotlin_mixed_map", {"only": alpha}))
	_check(one == "size=1 values=only=Node2D", "G", "a Map<String, GodotObject> read as %s" % one)
	var pair := str(store.call("kotlin_mixed_map", {"a": alpha, "b": shade}))
	_check(pair.contains("size=2") and pair.contains("a=Node2D") and pair.contains("b=Gradient"), "G",
		"a two-value mixed dictionary read as %s" % pair)

	# H: the element rules that still refuse. `calls` must not move for any of them — which is why every bad call
	# below is a *refusal* rather than an accepted-but-empty container: an empty array is legal and would run the body.
	var calls_gone := _field(str(store.call("kotlin_state")), "calls=")
	var before_h := _probe()
	_check(_call1(store, "kotlin_mixed", [alpha, 5]) == null, "H", "an INT was accepted as an object element")
	_check(_call1(store, "kotlin_mixed_map", {1: alpha}) == null, "H", "a non-text key was accepted as String")
	_check(_call1(store, "kotlin_mixed_map", {"a": 5}) == null, "H", "an INT value was accepted as an object")
	var after_h := _probe()
	print("BOUNDARY_MIXED_REFUSAL=", after_h)
	_check(_delta(before_h, after_h, "err_invalid_argument=") == 3.0, "H",
		"%d arguments were refused, not 3: %s" % [_delta(before_h, after_h, "err_invalid_argument="), after_h])
	_check(_field(str(store.call("kotlin_state")), "calls=") == calls_gone, "H", "a refused element ran the method body")

	# I: the *class'd* element rule, read off GDScript's own typed arrays.
	_check(str(store.call("kotlin_typed_nodes", [alpha, beta])) == "size=2 names=alpha,beta", "I",
		"an untyped array of Node2D read as %s" % str(store.call("kotlin_typed_nodes", [alpha, beta])))
	var typed: Array[Node2D] = [beta, alpha]
	_check(str(store.call("kotlin_typed_nodes", typed)) == "size=2 names=beta,alpha", "I",
		"an Array[Node2D] read as %s" % str(store.call("kotlin_typed_nodes", typed)))
	var empties: Array[Node2D] = []
	_check(str(store.call("kotlin_typed_nodes", empties)) == "size=0 names=", "I",
		"an empty typed array read as %s" % str(store.call("kotlin_typed_nodes", empties)))
	var before_i := _probe()
	var calls_i := _field(str(store.call("kotlin_state")), "calls=")
	var plain_typed: Array[Node] = [plain]
	var resource_typed: Array[Resource] = [settings]
	_check(_call1(store, "kotlin_typed_nodes", plain_typed) == null, "I", "an Array[Node] was accepted as Array[Node2D]")
	_check(_call1(store, "kotlin_typed_nodes", resource_typed) == null, "I", "an Array[Resource] was accepted")
	_check(_call1(store, "kotlin_typed_nodes", [alpha, plain]) == null, "I", "a plain Node passed a Node2D element test")
	var after_i := _probe()
	print("BOUNDARY_TYPED_REFUSAL=", after_i)
	_check(_delta(before_i, after_i, "err_invalid_argument=") == 3.0, "I",
		"%d typed arrays were refused, not 3: %s" % [_delta(before_i, after_i, "err_invalid_argument="), after_i])
	_check(_delta(before_i, after_i, "obj_gone=") == 0.0, "I", "a live element was counted as gone")
	_check(_field(str(store.call("kotlin_state")), "calls=") == calls_i, "I", "a refused typed array ran the body")

	# J: the mixed container on the way out, with the per-element reference arithmetic read in the middle.
	store.call("kotlin_keep", alpha, 0)
	store.call("kotlin_keep", settings, 1)
	var base := int(settings.get_reference_count())
	var out: Array = store.call("kotlin_mixed_out")
	_check(out.size() == 2, "J", "kotlin_mixed_out answered %s" % str(out))
	if out.size() == 2:
		_check(out[0] == alpha and out[1] == settings, "J", "the returned array lost identity: %s" % str(out))
		_check(int(settings.get_reference_count()) == base + 1, "J",
			"the array took no reference on its resource element: %d over %d" % [int(settings.get_reference_count()), base])
	out = []
	_check(int(settings.get_reference_count()) == base, "J",
			"a returned mixed array kept its reference alive: %d over %d" % [int(settings.get_reference_count()), base])
	var mapped: Dictionary = store.call("kotlin_mixed_map_out")
	_check(mapped.size() == 2 and int(settings.get_reference_count()) == base + 1, "J",
		"a returned mixed dictionary did not carry one reference per value: %s" % str(mapped))
	mapped = {}
	_check(int(settings.get_reference_count()) == base, "J", "the dictionary's reference outlived the dictionary")

	# K: an emission of each new type, heard by a GDScript listener and by a Kotlin one.
	store.connect("kotlin_renamed", Callable(self, "_on_renamed"))
	store.connect("kotlin_any", Callable(self, "_on_any"))
	# Connected before the emissions, so both `kotlin_renamed` emissions reach the Kotlin closure too: the read
	# ledger is the proof that a Kotlin-declared signal on a *scripted Resource* is reachable from Kotlin, the
	# same way C# reaches it with `GodotObject.Connect`.
	var listen := str(store.call("kotlin_listen", store, "kotlin_renamed"))
	print("BOUNDARY_LISTEN=", listen)
	var before_k := _probe()
	store.call("kotlin_renamed", &"待机", 4)
	_check(renamed_fires == 1, "K", "the name emission reached %d listeners" % renamed_fires)
	_check(renamed_kind == TYPE_STRING_NAME, "K", "GDScript received kind %d for the emitted name" % renamed_kind)
	_check(renamed_text == "待机" and renamed_amount == 4, "K",
		"the emission carried %s / %d" % [renamed_text, renamed_amount])
	store.call("kotlin_any", settings, 9)
	_check(any_fires == 1 and any_id == int(settings.get_instance_id()), "K",
		"the object emission reached %d listeners with id %d" % [any_fires, any_id])
	_check(any_kind == TYPE_OBJECT, "K", "GDScript received kind %d for the emitted object" % any_kind)
	store.call("kotlin_renamed", &"idle", 6)
	var recall := str(store.call("kotlin_recall"))
	print("BOUNDARY_RECALL=", recall)
	_check(recall.contains("kinds=STRING_NAME|INT"), "K", "the Kotlin handler saw %s" % recall)
	_check(recall.contains("values=idle|6"), "K", "the Kotlin handler read %s" % recall)
	var after_k := _probe()
	print("BOUNDARY_EMIT_STATE=", after_k)
	_check(_delta(before_k, after_k, "sig_emits=") == 3.0, "K",
		"%d emissions were heard, not 3: %s" % [_delta(before_k, after_k, "sig_emits="), after_k])
	_check(_delta(before_k, after_k, "sig_reads=") == 4.0, "K",
		"the two arguments of the typed emission were not both read: %s" % after_k)

	# L: an emission of the two object containers, read back through the getters with no class rule.
	var conn_l := str(store.call("kotlin_listen_containers", self, "gd_containers"))
	print("BOUNDARY_CONTAINERS=", conn_l)
	emit_signal("gd_containers", [alpha, settings], {"a": beta})
	var containers := str(store.call("kotlin_state"))
	print("BOUNDARY_CONTAINER_STATE=", containers)
	_check(_field(containers, "mixed=").contains("Node2D:true,LabelSettings:true|a=Node2D"), "L",
		"the container emission read back as %s" % _field(containers, "mixed="))

	# M: a name getter asked for an INT. The refusal belongs to the boundary, not to the handler's own try.
	var before_m := _probe()
	var conn_m := str(store.call("kotlin_listen_refuse", self, "gd_bad"))
	print("BOUNDARY_REFUSE_CONN=", conn_m)
	emit_signal("gd_bad", 5)
	var after_m := _probe()
	print("BOUNDARY_REFUSE_STATE=", after_m)
	_check(_delta(before_m, after_m, "sig_arg_refused=") == 1.0, "M", "the wrong-shape read was not counted: %s" % after_m)
	_check(_delta(before_m, after_m, "boundary=") == 1.0, "M", "the refusal did not reach the boundary: %s" % after_m)
	_check(_field(after_m, "boundary_sites=").contains("Callable.gd_bad:1"), "M",
		"the refusal was not attributed to the signal: %s" % _field(after_m, "boundary_sites="))
	_check(str(store.call("kotlin_text", "after refusal")) == "after refusal", "M",
		"the dispatcher stopped after the handler refusal")

	# N: the published metadata for every signature this file declares.
	var listed: Array = store.get_method_list()
	var track_entry: Variant = _method(listed, "kotlin_track")
	_check(track_entry != null, "N", "kotlin_track is missing from get_method_list()")
	if track_entry != null and track_entry["args"].size() == 1:
		_check(int(track_entry["args"][0]["type"]) == TYPE_STRING_NAME, "N",
			"the StringName parameter publishes as %s" % str(track_entry["args"][0]))
		_check(int(track_entry["return"]["type"]) == TYPE_STRING_NAME, "N",
			"the StringName return publishes as %s" % str(track_entry["return"]))
	var object_entry: Variant = _method(listed, "kotlin_object_class")
	_check(object_entry != null and int(object_entry["args"][0]["type"]) == TYPE_OBJECT, "N",
		"the GodotObject parameter does not publish OBJECT: %s" % str(object_entry))
	var mixed_entry: Variant = _method(listed, "kotlin_mixed")
	_check(mixed_entry != null and int(mixed_entry["args"][0]["type"]) == TYPE_ARRAY, "N",
		"the List<GodotObject> parameter does not publish ARRAY: %s" % str(mixed_entry))
	var mixed_out_entry: Variant = _method(listed, "kotlin_mixed_out")
	_check(mixed_out_entry != null and int(mixed_out_entry["return"]["type"]) == TYPE_ARRAY, "N",
		"the List<GodotObject> return does not publish ARRAY: %s" % str(mixed_out_entry))
	var signals: Array = store.get_signal_list()
	var renamed_entry: Variant = _signal(signals, "kotlin_renamed")
	_check(renamed_entry != null, "N", "kotlin_renamed is missing from get_signal_list(): %s" % str(signals))
	if renamed_entry != null and renamed_entry["args"].size() == 2:
		_check(int(renamed_entry["args"][0]["type"]) == TYPE_STRING_NAME, "N",
			"the emitted name publishes as %s" % str(renamed_entry["args"][0]))
		_check(int(renamed_entry["args"][1]["type"]) == TYPE_INT, "N",
			"the emitted amount publishes as %s" % str(renamed_entry["args"][1]))
	var any_entry: Variant = _signal(signals, "kotlin_any")
	_check(any_entry != null and int(any_entry["args"][0]["type"]) == TYPE_OBJECT, "N",
		"the emitted object does not publish OBJECT: %s" % str(any_entry))

	# O: close every connection this driver opened, then read the tail.
	var conn_id := int(_field(listen, "conn=").split(" ")[0])
	_check(str(store.call("kotlin_release", conn_id)).contains("disconnected=true"), "O",
		"the typed listener's connection did not close")
	var conn_l_id := int(_field(conn_l, "conn=").split(" ")[0])
	_check(str(store.call("kotlin_release", conn_l_id)).contains("disconnected=true"), "O",
		"the container listener's connection did not close")
	var conn_m_id := int(_field(conn_m, "conn=").split(" ")[0])
	_check(str(store.call("kotlin_release", conn_m_id)).contains("disconnected=true"), "O",
		"the refusing listener's connection did not close")
	store = null
	store_script = null
	await get_tree().process_frame
	await get_tree().process_frame
	var tail := _probe()
	print("BOUNDARY_TAIL_STATE=", tail)
	_check(_value(tail, "instances_alive=") == 0.0, "O", "script instances outlived their owners: %s" % tail)
	_check(_value(tail, "script_refs_held=") == 0.0, "O", "a Script reference was left held: %s" % tail)
	_check(_value(tail, "name_fail=") == 0.0, "O", "a name this binding was asked to write was refused: %s" % tail)
	_check(_value(tail, "boundary=") == 1.0, "O", "%d boundary faults, expected exactly the one M asked for: %s" %
		[_value(tail, "boundary="), tail])
	_check(_value(tail, "sig_arg_refused=") == 1.0, "O", "the getter refusals did not add up: %s" % tail)
	# Two objects went out of this world inside the driver: the kept doomed node (F) and nothing else — every
	# refusal above is a *type* miss, and a wrong type must never look like a dead object in the ledger.
	_check(_value(tail, "obj_gone=") == 0.0, "O", "a live object was named gone: %s" % tail)
	_check(_value(tail, "conn_live=") == _value(tail, "conn_handout_live="), "O",
		"a connection outlived the scene: %s" % tail)
	_check(_value(tail, "conn_open=") == _value(tail, "conn_disconnected="), "O",
		"a connection was opened and never closed: %s" % tail)
	_check(_value(tail, "owned_open=") == _value(tail, "owned_released=") + _value(tail, "owned_dropped_on_free="),
		"O", "the reference ledger does not balance: %s" % tail)
	_finish()

func _finish() -> void:
	print("BOUNDARY_RESULT failures=", failures)
	preload("res://scene/probe_result.gd").finish(get_tree(), "boundary_probe", failures)

func _probe() -> String:
	var probe = KotlinScript.new()
	return probe.probe_state()

func _value(state: String, key: String) -> float:
	var index := state.find(key)
	if index < 0:
		return -1.0
	return float(state.substr(index + key.length()).split(" ")[0])

func _delta(before: String, after: String, key: String) -> float:
	return _value(after, key) - _value(before, key)

func _field(text: String, key: String) -> String:
	var index := text.find(key)
	if index < 0:
		return "-1"
	var rest := text.substr(index + key.length())
	var stop := rest.find(" ")
	return rest if stop < 0 else rest.substr(0, stop)

func _method(list: Array, name: String) -> Variant:
	for entry in list:
		if str(entry["name"]) == name:
			return entry
	return null

func _signal(list: Array, name: String) -> Variant:
	for entry in list:
		if str(entry["name"]) == name:
			return entry
	return null

# A refused argument is a script error, and a script error exits the function that raised it, so each bad call
# goes through its own one-call frame.
func _call1(node, method: String, argument) -> Variant:
	return node.call(method, argument)

func _check(condition: bool, case: String, detail: String) -> void:
	if not condition:
		failures += 1
		print("BOUNDARY_FAIL ", case, ": ", detail)
