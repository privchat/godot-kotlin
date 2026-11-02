extends Node

# A3/#44 acceptance: a container whose elements are engine objects.
#
# Six spellings cross here, in both directions — `List<Node>`, `List<Node2D>`, `List<RefCounted>` and the same
# three as the value type of `Map<String, …>` — and the cases are picked for what an object element cannot fake:
#
#  * G puts a **freed node** inside an array and hands it to a script. 4.8 keeps no list of the Variants that point
#    at an object, so that array carries a dangling pointer, and the pointer-shaped reader this boundary used to
#    have would have dereferenced it on the way to an instance id. The acceptance is that the call is *refused*
#    (`obj_gone`, `container_fail`, `err_invalid_argument`) and the process keeps running.
#  * J is the same object on the way out: a `List<Node>` built around a wrapper whose node is gone has to answer
#    nothing rather than half an array, because GDScript's own readers of such an element do dereference it.
#  * I measures the reference handover instead of asserting it: an owned `RefCounted` returned inside an array
#    reads `count + 1` while the array lives and `count` again once GDScript drops it — one reference per element,
#    held by the engine's container, not by the script's wrapper.
#  * F refuses five arguments on the element rule alone (a plain `Node` in a `List<Node2D>`, an INT among nodes, a
#    Resource among nodes, an int key, a scalar value), and `calls` proves none of them ran a method body.
#  * K publishes ARRAY/DICTIONARY for the new signatures, so the Connections panel and `callv()` see the type the
#    declaration says rather than a variant-less entry.

const LIST_PATH := "res://scripts/object_list_store.kt"

var failures := 0
var store = null
var store_script = null

var alpha = null
var beta = null
var gamma = null
var plain = null

func _ready() -> void:
	print("OBJLIST_BEGIN godot=", Engine.get_version_info().get("string", "?"))
	store_script = ResourceLoader.load(LIST_PATH)
	_check(store_script != null and store_script.get_class() == "KotlinScript", "A",
		"object_list_store.kt loaded as %s" % ("null" if store_script == null else store_script.get_class()))
	if store_script == null:
		_finish()
		return

	store = Resource.new()
	store.set_script(store_script)
	_check(store.get_script() == store_script, "A", "the scripted resource lost its script")
	var state_head: String = str(store.call("kotlin_state"))
	print("OBJLIST_STATE_HEAD=", state_head)
	_check(state_head.contains("script=ObjectListStore"), "A", "the path registry mounted %s" % state_head)
	var head: String = _probe()
	print("OBJLIST_HEAD_STATE=", head)
	_check(_value(head, "instances_alive=") == 1.0, "A", "a Resource owner did not get a script instance: %s" % head)
	_check(_value(head, "obj_gone=") == 0.0, "A", "an object was already named gone: %s" % head)
	_check(_value(head, "container_fail=") == 0.0, "A", "a container failed before the first case: %s" % head)

	alpha = Node2D.new()
	alpha.name = "alpha"
	add_child(alpha)
	beta = Node2D.new()
	beta.name = "beta"
	add_child(beta)
	gamma = Node2D.new()
	gamma.name = "gamma"
	add_child(gamma)
	plain = Node.new()
	plain.name = "plain"
	add_child(plain)

	# B: three nodes in, the same three ids out, in the array's own order.
	var ids: String = str(store.call("kotlin_ids", [alpha, beta, gamma]))
	var wanted_ids := "size=3 ids=%d,%d,%d" % [alpha.get_instance_id(), beta.get_instance_id(), gamma.get_instance_id()]
	print("OBJLIST_IDS=", ids)
	_check(ids == wanted_ids, "B", "a List<Node> read as %s, expected %s" % [ids, wanted_ids])
	_check(_delta(head, _probe(), "arg_reads=") == 1.0, "B", "one array argument should be one argument read")

	# C: the read is a snapshot. `last_size` is the script's own record from that call; the driver then grows the
	# array it passed, and a second call proves the first record did not move.
	var grown := [alpha, beta, gamma, plain]
	_check(_field(str(store.call("kotlin_state")), "last_size=") == "3", "C",
		"a grown array aliased into the script: %s" % str(store.call("kotlin_state")))
	_check(str(store.call("kotlin_ids", grown)).contains("size=4"), "C", "a four-element array did not read as four")

	# D: a `List<Node2D>` read by name — an answer only the right class can give.
	var names: String = str(store.call("kotlin_names", [alpha, beta]))
	print("OBJLIST_NAMES=", names)
	_check(names == "size=2 names=alpha,beta", "D", "a List<Node2D> read as %s" % names)

	# E: a `List<RefCounted>` argument. Each resource is held once by its own local and once by the array, so the
	# count the handler sees is two — and it has to still be two after the walk, which is what the tail checks.
	var settings := LabelSettings.new()
	var shade := Gradient.new()
	var refs: Array = [settings, shade]
	var refs_answer: String = str(store.call("kotlin_refs", refs))
	print("OBJLIST_REFS=", refs_answer)
	_check(refs_answer == "size=2 refs=LabelSettings:2,Gradient:2", "E",
		"a List<RefCounted> read as %s" % refs_answer)
	_check(int(settings.get_reference_count()) == 2, "E",
		"the walk left a reference behind: %d" % int(settings.get_reference_count()))

	# F: five refusals on the element rule alone. `calls` must not move — a refused argument never runs a body.
	var before_fails: String = _probe()
	var calls_before := _field(str(store.call("kotlin_state")), "calls=")
	_check(_call1(store, "kotlin_names", [alpha, plain]) == null, "F", "a plain Node was accepted as a Node2D element")
	_check(_call1(store, "kotlin_ids", [alpha, 5]) == null, "F", "an INT was accepted as a Node element")
	_check(_call1(store, "kotlin_ids", [settings]) == null, "F", "a Resource was accepted as a Node element")
	_check(_call1(store, "kotlin_node_map", {1: alpha}) == null, "F", "a non-text key was accepted as String")
	_check(_call1(store, "kotlin_node_map", {"a": alpha, "b": 5}) == null, "F", "an INT value was accepted as a Node")
	var after_fails: String = _probe()
	print("OBJLIST_STATE_AFTER_F=", after_fails)
	_check(_delta(before_fails, after_fails, "err_invalid_argument=") == 5.0, "F",
		"%d arguments were refused, not 5: %s" % [_delta(before_fails, after_fails, "err_invalid_argument="), after_fails])
	_check(_delta(before_fails, after_fails, "container_fail=") == 1.0, "F",
		"only the int key is outside the carried set, not %d: %s" %
		[_delta(before_fails, after_fails, "container_fail="), after_fails])
	_check(_delta(before_fails, after_fails, "obj_gone=") == 0.0, "F", "a live element was counted as gone")
	_check(_field(str(store.call("kotlin_state")), "calls=") == calls_before, "F",
		"a refused element argument still ran the method body")

	# G: the case this task exists for — an array that still holds a freed node.
	var doomed := Node2D.new()
	doomed.name = "doomed"
	add_child(doomed)
	var stale: Array = [alpha, doomed]
	doomed.free()
	var before_gone: String = _probe()
	_check(_call1(store, "kotlin_ids", stale) == null, "G", "a freed node was read through an array")
	var after_gone: String = _probe()
	print("OBJLIST_GONE_STATE=", after_gone)
	_check(_delta(before_gone, after_gone, "obj_gone=") == 1.0, "G",
		"the freed element was not attributed: %s" % after_gone)
	_check(_delta(before_gone, after_gone, "container_fail=") == 1.0, "G",
		"the walk did not refuse the whole array: %s" % after_gone)
	_check(_delta(before_gone, after_gone, "err_invalid_argument=") == 1.0, "G",
		"the call did not answer INVALID_ARGUMENT")
	_check(_field(str(store.call("kotlin_state")), "calls=") == calls_before, "G",
		"a container with a dead element ran the method body")
	_check(str(store.call("kotlin_ids", [alpha])) == "size=1 ids=%d" % alpha.get_instance_id(), "G",
		"the dispatcher stopped after the refusal")
	stale = []

	# H: objects out. The wrappers GDScript receives name the same two nodes the driver kept in the script.
	store.call("kotlin_keep", alpha, 1)
	store.call("kotlin_keep", beta, 2)
	var nodes_out: Array = store.call("kotlin_nodes")
	print("OBJLIST_NODES_OUT=", str(nodes_out))
	_check(nodes_out.size() == 2, "H", "a List<Node> answer came back as %s" % str(nodes_out))
	if nodes_out.size() == 2:
		_check(int(nodes_out[0].get_instance_id()) == int(alpha.get_instance_id()), "H",
			"element 0 is %s, expected alpha" % str(nodes_out[0]))
		_check(int(nodes_out[1].get_instance_id()) == int(beta.get_instance_id()), "H",
			"element 1 is %s, expected beta" % str(nodes_out[1]))
	var pair_out: Array = store.call("kotlin_pair")
	_check(pair_out.size() == 2 and str(pair_out[0].name) == "alpha", "H",
		"a List<Node2D> answer came back as %s" % str(pair_out))
	var map_out: Dictionary = store.call("kotlin_map_nodes")
	print("OBJLIST_MAP_OUT=", str(map_out))
	_check(map_out.size() == 2 and int(map_out["a"].get_instance_id()) == int(alpha.get_instance_id()), "H",
		"a Map<String, Node> answer came back as %s" % str(map_out))
	var map2d_out: Dictionary = store.call("kotlin_map_node2d")
	_check(map2d_out.size() == 2 and str(map2d_out["b"].name) == "beta", "H",
		"a Map<String, Node2D> answer came back as %s" % str(map2d_out))
	var round_map: String = str(store.call("kotlin_node_map", {"x": alpha, "y": gamma}))
	print("OBJLIST_ROUND_MAP=", round_map)
	_check(round_map.contains("keys=x,y"), "H", "a Map<String, Node> argument read as %s" % round_map)
	var round_names: String = str(store.call("kotlin_node2d_map", {"x": alpha, "y": gamma}))
	_check(round_names.contains("keys=x=alpha,y=gamma"), "H",
		"a Map<String, Node2D> argument read as %s" % round_names)

	# I: the reference-counted handover, measured rather than asserted.
	var own_a: String = str(store.call("kotlin_own", "LabelSettings"))
	var own_b: String = str(store.call("kotlin_own", "Gradient"))
	print("OBJLIST_OWN=", own_a, " ", own_b)
	var base := int(_field(own_a, "count="))
	_check(_field(own_a, "class=") == "LabelSettings", "I", "the owned element is %s" % own_a)
	_check(_field(own_b, "class=") == "Gradient", "I", "the second owned element is %s" % own_b)
	# The honest arithmetic is the one the *walk* reports: the script's own reference plus whatever the container
	# holds, with no GDScript temporary in the way. A driver-side read cannot say that — `given[0]` returns a copy
	# of the element Variant, so it adds a reference of its own, which the next check measures separately.
	var given: Array = store.call("kotlin_refs_out")
	_check(given.size() == 2, "I", "kotlin_refs_out answered %s" % str(given))
	if given.size() == 2:
		var walked := str(store.call("kotlin_refs", given))
		print("OBJLIST_HANDOVER=base=", base, " walked=", walked)
		_check(walked == "size=2 refs=LabelSettings:%d,Gradient:%d" % [base + 1, base + 1], "I",
			"a returned List<RefCounted> did not carry exactly one reference per element: %s" % walked)
		_check(int(given[0].get_reference_count()) == base + 2, "I",
			"the container's reference plus the element read's own copy is not %d: %d" %
			[base + 2, int(given[0].get_reference_count())])
		_check(str(store.call("kotlin_ref_counts")).contains(":%d:true" % (base + 1)), "I",
			"the script's own wrapper did not see the array's reference: %s" % str(store.call("kotlin_ref_counts")))
	given = []
	var map_refs: Dictionary = store.call("kotlin_map_refs")
	_check(map_refs.size() == 2, "I", "kotlin_map_refs answered %s" % str(map_refs))
	if map_refs.size() == 2:
		var mapped := str(store.call("kotlin_ref_map", map_refs))
		print("OBJLIST_MAP_HANDOVER=", mapped)
		_check(mapped == "size=2 values=k0:LabelSettings:%d,k1:Gradient:%d" % [base + 1, base + 1], "I",
			"a returned Map<String, RefCounted> did not carry one reference per value: %s" % mapped)
	map_refs = {}
	_check(str(store.call("kotlin_ref_counts")).contains(":%d:true" % base), "I",
		"the containers' references outlived the containers: %s" % str(store.call("kotlin_ref_counts")))
	var ref_argument: Array = store.call("kotlin_refs_out")
	_check(str(store.call("kotlin_refs", ref_argument)) == "size=2 refs=LabelSettings:%d,Gradient:%d" % [base + 1, base + 1], "I",
		"a returned array handed back as an argument read as %s" % str(store.call("kotlin_refs", ref_argument)))
	ref_argument = []
	var released: String = str(store.call("kotlin_release_owned"))
	print("OBJLIST_RELEASED=", released)
	_check(released.contains("released=2 left=0"), "I", "the owned references did not close: %s" % released)

	# J: a returned list whose only element is gone — nothing comes back, and the process is still there.
	var temp := Node2D.new()
	temp.name = "temp"
	add_child(temp)
	store.call("kotlin_keep_gone", temp)
	temp.free()
	var before_dead: String = _probe()
	var gone: Variant = store.call("kotlin_gone")
	var after_dead: String = _probe()
	print("OBJLIST_DEAD_STATE=", after_dead)
	_check(gone == null, "J", "a freed node came back inside a returned list: %s" % str(gone))
	_check(_delta(before_dead, after_dead, "obj_gone=") == 1.0, "J",
		"the dead return element was not attributed: %s" % after_dead)
	_check(_delta(before_dead, after_dead, "container_fail=") == 1.0, "J",
		"the refused return was not counted once: %s" % after_dead)
	_check(str(store.call("kotlin_state")).contains("label=objliststore"), "J",
		"the dispatcher stopped after the refused return")

	# K: the metadata a script's method publishes for the object containers.
	var listed: Array = store.get_method_list()
	var ids_entry = _method(listed, "kotlin_ids")
	_check(ids_entry != null, "K", "kotlin_ids is missing from get_method_list()")
	if ids_entry != null and ids_entry["args"].size() == 1:
		_check(int(ids_entry["args"][0]["type"]) == TYPE_ARRAY, "K",
			"the List<Node> parameter publishes as %s" % str(ids_entry["args"][0]))
	if ids_entry != null:
		_check(int(ids_entry["return"]["type"]) == TYPE_STRING, "K",
			"kotlin_ids does not return STRING: %s" % str(ids_entry["return"]))
	var nodes_entry = _method(listed, "kotlin_nodes")
	_check(nodes_entry != null and int(nodes_entry["return"]["type"]) == TYPE_ARRAY, "K",
		"kotlin_nodes does not publish an ARRAY answer: %s" % str(nodes_entry))
	var map_entry = _method(listed, "kotlin_map_refs")
	_check(map_entry != null and int(map_entry["return"]["type"]) == TYPE_DICTIONARY, "K",
		"kotlin_map_refs does not publish a DICTIONARY answer: %s" % str(map_entry))
	var map_arg = _method(listed, "kotlin_ref_map")
	_check(map_arg != null and int(map_arg["args"][0]["type"]) == TYPE_DICTIONARY, "K",
		"the Map<String, RefCounted> parameter does not publish as DICTIONARY: %s" % str(map_arg))

	# L: everything the driver created is gone, and the ledger says so.
	var state_before_finish: String = str(store.call("kotlin_state"))
	_check(state_before_finish.contains("label=objliststore"), "L", "the dispatcher stopped: %s" % state_before_finish)
	store = null
	store_script = null
	await get_tree().process_frame
	await get_tree().process_frame
	var tail: String = _probe()
	print("OBJLIST_TAIL_STATE=", tail)
	_check(_value(tail, "instances_alive=") == 0.0, "L", "script instances outlived their owners: %s" % tail)
	_check(_value(tail, "script_refs_held=") == 0.0, "L", "a Script reference was left held: %s" % tail)
	_check(_value(tail, "pending_release=") == 0.0, "L", "the deferred release queue did not drain: %s" % tail)
	_check(_value(tail, "boundary=") == 0.0, "L", "a guarded boundary caught a Kotlin exception: %s" % tail)
	_check(_value(tail, "owned_open=") == _value(tail, "owned_released=") + _value(tail, "owned_dropped_on_free="),
		"L", "the reference ledger does not balance: %s" % tail)
	_check(_value(tail, "conn_open=") == _value(tail, "conn_disconnected="), "L",
		"a connection was opened and never closed: %s" % tail)
	_check(_value(tail, "cb_held_live=") == 0.0, "L", "a retained callable outlived the scene: %s" % tail)
	# The whole-driver totals, not just the deltas: one int key (F), one dead element (G) and one dead return
	# element (J) are the three container failures, and the two `obj_gone` cells are exactly the two dead objects.
	_check(_value(tail, "container_fail=") == 3.0, "L",
		"%s container elements failed, not 3: %s" % [_value(tail, "container_fail="), tail])
	_check(_value(tail, "obj_gone=") == 2.0, "L",
		"%d objects were named gone, not 2: %s" % [_value(tail, "obj_gone="), tail])
	_check(_value(tail, "err_invalid_argument=") == 6.0, "L",
		"%d arguments were refused, not 6: %s" % [_value(tail, "err_invalid_argument="), tail])
	_check(_value(tail, "arg_reads=") >= 12.0, "L", "the container reads were not counted as argument reads: %s" % tail)

	_finish()

func _finish() -> void:
	print("OBJLIST_RESULT failures=", failures)
	preload("res://scene/probe_result.gd").finish(get_tree(), "object_list_probe", failures)

func _probe() -> String:
	# The probe is a KotlinScript object of its own and it dies here, so the counters L reads stay exact.
	var probe = KotlinScript.new()
	return probe.probe_state()

func _value(state: String, key: String) -> float:
	var index := state.find(key)
	if index < 0:
		return -1.0
	var rest := state.substr(index + key.length())
	return float(rest.split(" ")[0])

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

# A refused element argument is a script error, and a script error exits the function that raised it, so each bad
# call goes through its own one-call frame (the rule phase1h H-b and fault_probe both measure).
func _call1(node, method: String, argument) -> Variant:
	return node.call(method, argument)

func _check(condition: bool, case: String, detail: String) -> void:
	if not condition:
		failures += 1
		print("OBJLIST_FAIL ", case, ": ", detail)
