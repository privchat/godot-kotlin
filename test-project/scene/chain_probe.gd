extends Node

# B5b/#50 acceptance: a script class deriving from another script class, across files.
#
# Until now the generator recognised only `: GodotScript()` and `: Node2D()`, and refused a chain *by name*
# because "which members does the subclass inherit?" is a question about more than one file. That question is what
# this scene measures, on a three-level chain (`ChainBase` → `ChainMiddle` → `ChainChild`) where every level is
# also mountable on its own:
#
#  * **A** each class mounts, and the snapshot read off it is *its own* body running on *its own* instance — the
#    string is three `super.kotlin_state()` calls deep on the leaf and still names the leaf's `greet`. Every body
#    labels itself (`script=ChainMiddle` before the text it inherited) because `scene/phase1l.gd` L-c mounts every
#    deployed `.kt` and refuses two files that resolve to one class name: a base of a chain has to be identifiable
#    standalone, not only through its leaf;
#  * **B** the leaf's table carries the union, and the merge is per class: `describe` is in the leaf's list and not
#    in the base's, `base_only` is in both, `child_method` is in the leaf alone;
#  * **C** an override answers with the leaf's body *through the base's entry* — including `base_tagged()`, a
#    method the leaf never mentions, whose inherited body virtually dispatches to the leaf's `greet`;
#  * **D** a class mounted standalone still answers everything its own chain gives it;
#  * **E** an inherited `@Export` is in the *subclass's* property list with the *same* metadata, default and
#    revert as the base's list — cell by cell — and a `val` inherited from the base is still read-only there;
#  * **F** an inherited `@Signal` is connectable on the subclass, emits once, and the base's counter moves;
#  * **G** the converse guard: the ancestor's `private fun chain_secret()` is in **no** list anywhere, so a
#    subclass can neither shadow it nor be reached through it;
#  * **H** an inherited **object** and **container** export: the write goes through the subclass's generated
#    accessor and takes the same reference lease the base's would (`RefCounted` count 1 → 2 → 1 as the caller's own
#    reference comes and goes), and a node list round-trips by id.
#
# The refusals are not here: a parent that is not in the file set, a parent that is not `open`, a cycle, an
# `override` of a final member, a re-declaration without `override` and a same-name/different-arity pair all have
# to fail at *generation*, so they are `dev.py verify-generator` cases.

const BASE_PATH := "res://scripts/chain_base.kt"
const MIDDLE_PATH := "res://scripts/chain_middle.kt"
const CHILD_PATH := "res://scripts/chain_child.kt"

var failures := 0
var base_res = null
var middle_res = null
var child_res = null
var base_node = null
var middle_node = null
var child_node = null
var pinged := []
var ping_count := 0

func _ready() -> void:
	print("CHAIN_BEGIN godot=", Engine.get_version_info().get("string", "?"))
	base_res = ResourceLoader.load(BASE_PATH)
	middle_res = ResourceLoader.load(MIDDLE_PATH)
	child_res = ResourceLoader.load(CHILD_PATH)
	_check(base_res != null and middle_res != null and child_res != null, "A",
		"the three chain files did not all load: %s / %s / %s"
		% [str(base_res), str(middle_res), str(child_res)])
	if base_res == null or middle_res == null or child_res == null:
		_finish()
		return
	_check(str(base_res.get_class()) == "KotlinScript" and str(child_res.get_class()) == "KotlinScript", "A",
		"a chain file is not a KotlinScript: %s / %s" % [str(base_res.get_class()), str(child_res.get_class())])

	var head := _value(_probe(), "instances_alive=")
	base_node = _mount(base_res, "ChainBaseNode")
	middle_node = _mount(middle_res, "ChainMiddleNode")
	child_node = _mount(child_res, "ChainChildNode")
	_check(base_node != null and middle_node != null and child_node != null, "A",
		"a chain class did not mount: %s / %s / %s" % [str(base_node), str(middle_node), str(child_node)])
	if base_node == null or middle_node == null or child_node == null:
		_finish()
		return
	_check(_value(_probe(), "instances_alive=") == head + 3.0, "A",
		"three mounts moved instances_alive from %d to %d" % [head, _value(_probe(), "instances_alive=")])

	_snapshots()
	_method_lists()
	_overrides()
	_standalone()
	_properties()
	_signal()
	_private_absent()
	_object_exports()

	var tail := _probe()
	print("CHAIN_TAIL=", tail)
	_check(_value(tail, "boundary=") == 0.0, "J", "a Kotlin exception escaped: %s" % tail)
	_check(_value(tail, "conn_open=") == 0.0, "J", "a connection stayed open: %s" % tail)
	_check(_value(tail, "owned_live=") == 0.0, "J", "a property lease is still live: %s" % tail)
	_check(_value(tail, "owned_open=") ==
		_value(tail, "owned_released=") + _value(tail, "owned_dropped_on_free="), "J",
		"the owned-reference ledger is unbalanced: %s" % tail)
	_check(_value(tail, "obj_gone=") == 0.0, "J", "a dead object was read through the boundary: %s" % tail)
	_check(_value(tail, "prop_lease_fail=") == 0.0, "J", "a property lease failed: %s" % tail)
	_finish()

func _mount(script, label: String):
	var node := Node2D.new()
	node.name = label
	node.set_script(script)
	add_child(node)
	return node

# A: three classes, three bodies, one chain.
func _snapshots() -> void:
	var base_state := str(base_node.call("kotlin_state"))
	var middle_state := str(middle_node.call("kotlin_state"))
	var child_state := str(child_node.call("kotlin_state"))
	print("CHAIN_SNAPSHOT base=", base_state)
	print("CHAIN_SNAPSHOT middle=", middle_state)
	print("CHAIN_SNAPSHOT child=", child_state)
	_check(base_state == "script=ChainBase tier=1 tag=base-tag greet=base allies=0 target=nil secret=secret", "A",
		"the root's own snapshot is %s" % base_state)
	_check(middle_state ==
		"script=ChainMiddle script=ChainBase tier=1 tag=base-tag greet=middle allies=0 target=nil " +
		"secret=secret note=middle hits=0", "A", "the middle's snapshot is %s" % middle_state)
	_check(child_state ==
		"script=ChainChild script=ChainMiddle script=ChainBase tier=1 tag=base-tag greet=child allies=0 " +
		"target=nil secret=secret note=middle hits=0 extra=0", "A", "the leaf's snapshot is %s" % child_state)

# B: what the leaf's table publishes, and what the other two must not.
func _method_lists() -> void:
	for name in ["greet", "describe", "child_method", "kotlin_state", "middle_only", "base_only",
			"base_tagged", "chain_pinged"]:
		_check(_method(child_res.get_script_method_list(), name) != null, "B",
			"%s is missing from ChainChild's method list: %s" % [name, str(child_res.get_script_method_list())])
		_check(child_node.has_method(name), "B", "ChainChild node does not answer has_method(%s)" % name)
	_check(_method(base_res.get_script_method_list(), "describe") == null, "B",
		"the root carries a method its subclasses declare")
	_check(_method(base_res.get_script_method_list(), "child_method") == null, "B",
		"the root carries the leaf's method")
	_check(_method(middle_res.get_script_method_list(), "child_method") == null, "B",
		"the middle carries the leaf's method")
	_check(_method(base_res.get_script_method_list(), "base_only") != null, "B",
		"the root lost its own declaration")
	var entry = _method(child_res.get_script_method_list(), "base_only")
	if entry != null:
		var args = entry["args"]
		_check(args.size() == 1 and str(args[0]["name"]) == "seed" and int(args[0]["type"]) == TYPE_INT, "B",
			"the inherited entry lost its argument metadata: %s" % str(args))
		_check(int(entry["return"]["type"]) == TYPE_INT, "B",
			"the inherited entry returns %s" % str(entry["return"]["type"]))
	var handle: Callable = Callable(child_node, "base_only")
	_check(handle.get_argument_count() == 1, "B", "the inherited handle reports %d arguments"
		% handle.get_argument_count())

# C: the leaf's body answers through the base's entry — including inside an inherited body.
func _overrides() -> void:
	var child_tagged := str(child_node.call("base_tagged"))
	var base_tagged := str(base_node.call("base_tagged"))
	_check(child_tagged == "tier=1/child", "C",
		"an inherited body did not dispatch to the leaf's override: %s" % child_tagged)
	_check(base_tagged == "tier=1/base", "C", "the root's own answer changed: %s" % base_tagged)
	_check(str(child_node.call("describe", 3)) == "child:6", "C",
		"the leaf's override of the middle's open method answered %s" % str(child_node.call("describe", 3)))
	_check(str(middle_node.call("describe", 3)) == "middle:3", "C",
		"the middle's own body answered %s" % str(middle_node.call("describe", 3)))
	_check(str(child_node.call("child_method", "x")) == "x/child/child:6", "C",
		"the leaf's own method mixing inherited and overridden calls answered %s"
		% str(child_node.call("child_method", "x")))
	_check(str(child_node.call("middle_only")) == "middle-only", "C",
		"the grandparent-adjacent entry is not reachable: %s" % str(child_node.call("middle_only")))

# D: a class mounted on its own keeps exactly its own flat table.
func _standalone() -> void:
	_check(int(base_node.call("base_only", 21)) == 42, "D", "base_only on the root answered %s"
		% str(base_node.call("base_only", 21)))
	_check(int(child_node.call("base_only", 21)) == 42, "D", "the same inherited entry on the leaf answered %s"
		% str(child_node.call("base_only", 21)))
	_check(not middle_node.has_method("child_method"), "D", "the middle answers a method below it")

# E: the inherited exports, cell by cell against the base's own list.
func _properties() -> void:
	var child_list: Array = child_res.get_script_property_list()
	var base_list: Array = base_res.get_script_property_list()
	for name in ["tier", "tag", "target", "allies", "badge"]:
		var mine = _prop(child_list, name)
		var theirs = _prop(base_list, name)
		_check(mine != null, "E", "%s is missing from ChainChild's property list: %s" % [name, str(child_list)])
		_check(theirs != null, "E", "%s is missing from ChainBase's property list" % name)
		if mine == null or theirs == null:
			continue
		for key in ["type", "hint", "hint_string", "class_name", "usage"]:
			_check(str(mine[key]) == str(theirs[key]), "E",
				"%s publishes %s=%s in the leaf and %s in the root" % [name, key, str(mine[key]), str(theirs[key])])
	_check(_prop(child_list, "note") != null, "E", "the middle's export is missing from the leaf")
	_check(_prop(child_list, "extra") != null, "E", "the leaf lost its own export")
	_check(_prop(base_list, "extra") == null, "E", "the root carries the leaf's export")

	_check(int(child_node.get("tier")) == 1, "E", "the inherited default is %s" % str(child_node.get("tier")))
	_check(child_node.property_get_revert("tier") == 1, "E",
		"the inherited revert is %s" % str(child_node.property_get_revert("tier")))
	child_node.set("tier", 5)
	_check(int(child_node.get("tier")) == 5, "E", "a write through the inherited accessor did not land")
	_check(child_node.property_get_revert("tier") == 1, "E", "the revert followed the live value")
	_check(int(base_node.get("tier")) == 1, "E", "writing the leaf moved the root's instance")
	child_node.set("tier", 1)

	# `@Export val tag` — declared once, in the root, and still read-only on the leaf.
	_check(str(child_node.get("tag")) == "base-tag", "E", "the inherited read-only default is %s"
		% str(child_node.get("tag")))
	var before := _value(_probe(), "prop_set_fail=")
	child_node.set("tag", "rewritten")
	var after := _value(_probe(), "prop_set_fail=")
	# `Object::set` does answer **false** here, but GDScript cannot read that back ("Trying to get a return value of a
	# method that returns void"), so the ledger delta is the assertion. The value check below is the other half: a
	# refusal that also dropped the old value would pass a count alone.
	_check(after == before + 1.0, "E",
		"the refusal did not reach the ledger (prop_set_fail %d → %d)" % [before, after])
	_check(str(child_node.get("tag")) == "base-tag", "E", "the refused write moved the field: %s"
		% str(child_node.get("tag")))

# F: the inherited signal is the subclass's signal.
func _signal() -> void:
	var declared = _signal_entry(child_node.get_signal_list(), "chain_pinged")
	_check(declared != null, "F", "chain_pinged is not in ChainChild's signal list: %s"
		% str(child_node.get_signal_list()))
	if declared != null:
		var args = declared["args"]
		_check(args.size() == 1 and str(args[0]["name"]) == "amount" and int(args[0]["type"]) == TYPE_INT, "F",
			"the inherited signal published %s" % str(args))
	var error = child_node.connect("chain_pinged", Callable(self, "_on_pinged"))
	_check(error == OK, "F", "connecting the inherited signal answered %s" % str(error))
	child_node.call("chain_pinged", 7)
	_check(ping_count == 1, "F", "one emission reached %d handler calls" % ping_count)
	if ping_count == 1:
		_check(int(pinged[0]) == 7, "F", "the handler received %s" % str(pinged))
	var state := str(child_node.call("kotlin_state"))
	_check(state.contains("hits=1"), "F", "the base's counter did not move on the leaf: %s" % state)
	child_node.disconnect("chain_pinged", Callable(self, "_on_pinged"))
	child_node.call("chain_pinged", 8)
	_check(ping_count == 1, "F", "the handler still ran after disconnect: %d calls" % ping_count)
	_check(str(child_node.call("kotlin_state")).contains("hits=2"), "F",
		"the signal body stopped counting after disconnect: %s" % str(child_node.call("kotlin_state")))

# G: what the merge must not carry.
func _private_absent() -> void:
	for node in [base_node, middle_node, child_node]:
		_check(not node.has_method("chain_secret"), "G", "an ancestor's private helper became an engine method")
		_check(_method(node.get_method_list(), "chain_secret") == null, "G",
			"Object.get_method_list() carries the private helper")
	for resource in [base_res, middle_res, child_res]:
		_check(_method(resource.get_script_method_list(), "chain_secret") == null, "G",
			"the Script method list carries the private helper")

# H: the object and container exports an inherited table writes.
func _object_exports() -> void:
	# The lease is read from the **Kotlin field**, not through `get()`: a Variant GDScript receives from a property
	# read carries a reference of its own, so counting from the caller's side measures the test, not the binding.
	var texture = LabelSettings.new()
	_check(int(child_node.call("badge_count")) == -1, "H", "an absent export is not `-1`: %s"
		% str(child_node.call("badge_count")))
	_check(int(texture.get_reference_count()) == 1, "H", "a fresh LabelSettings is not alone: %d"
		% texture.get_reference_count())
	child_node.set("badge", texture)
	_check(int(child_node.call("badge_count")) == 2, "H",
		"the inherited object export took no lease: %d" % int(child_node.call("badge_count")))
	texture = null
	_check(int(child_node.call("badge_count")) == 1, "H",
		"the property's lease is not the only reference left: %d" % int(child_node.call("badge_count")))
	var kept = child_node.get("badge")
	_check(kept != null and kept is LabelSettings, "H", "the inherited export lost what was written")
	kept = null
	child_node.set("badge", null)
	_check(child_node.get("badge") == null, "H", "clearing the inherited export left an object behind")
	_check(int(child_node.call("badge_count")) == -1, "H", "the cleared export still names an object")

	child_node.set("target", middle_node)
	_check(int(child_node.get("target").get_instance_id()) == int(middle_node.get_instance_id()), "H",
		"the inherited node export lost its target")
	child_node.set("allies", [base_node, middle_node])
	var allies = child_node.get("allies")
	_check(allies.size() == 2, "H", "the inherited container holds %d elements" % allies.size())
	_check(int(allies[0].get_instance_id()) == int(base_node.get_instance_id()), "H",
		"the inherited container lost the element order")
	_check(str(child_node.call("kotlin_state")).contains("allies=2"), "H",
		"the Kotlin field the container export writes did not follow: %s" % str(child_node.call("kotlin_state")))
	child_node.set("allies", [])
	child_node.set("target", null)
	_check(str(child_node.call("kotlin_state")).contains("allies=0"), "H",
		"an empty write left elements behind")

func _on_pinged(amount) -> void:
	ping_count += 1
	pinged = [amount]

func _finish() -> void:
	# P5-41 — `get_base_script()` names the parent *script* (GDScript's `extends` script), not the engine base:
	# child → middle → base → null, each the very resource `load()` answers.
	var child_script = load("res://scripts/chain_child.kt")
	var middle_script = load("res://scripts/chain_middle.kt")
	var base_script = load("res://scripts/chain_base.kt")
	_check(child_script.get_base_script() == middle_script and middle_script.get_base_script() == base_script
			and base_script.get_base_script() == null, "P",
		"base scripts: child→%s middle→%s base→%s" % [child_script.get_base_script(), middle_script.get_base_script(),
			base_script.get_base_script()])
	# Matrix 2.4 (P5-64) — the property list carries a section header per declaring script, as GDScript's does: the
	# middle's header right before `note`, the base's right before `tier` (the leaf's own header is the engine's to
	# add, and only on a tools build, so it is not required here).
	var listed := []
	for property in child_node.get_property_list():
		if property["usage"] & PROPERTY_USAGE_CATEGORY or property["usage"] & PROPERTY_USAGE_SCRIPT_VARIABLE:
			listed.append(property["name"] if not (property["usage"] & PROPERTY_USAGE_CATEGORY) else "#" + property["hint_string"])
	var note_at := listed.find("note")
	var tier_at := listed.find("tier")
	print("CHAIN_PROPERTY_LIST ", listed)
	_check(note_at > 0 and listed[note_at - 1] == "#res://scripts/chain_middle.kt" and tier_at > 0
			and listed[tier_at - 1] == "#res://scripts/chain_base.kt" and listed.find("extra") < note_at and note_at < tier_at,
		"Q", "the per-script sections are %s" % str(listed))
	print("CHAIN_RESULT failures=", failures)
	# The shared finisher is what makes this scene iOS-visible: it frees the driver (and with it the three mounted
	# nodes), waits out the frames the loader's construction reference needs, and writes `user://probe-result.json`.
	preload("res://scene/probe_result.gd").finish(get_tree(), "chain_probe", failures)

func _probe() -> String:
	var probe = KotlinScript.new()
	return probe.probe_state()

func _method(list: Array, name: String) -> Variant:
	for entry in list:
		if str(entry["name"]) == name:
			return entry
	return null

func _signal_entry(list: Array, name: String) -> Variant:
	for entry in list:
		if str(entry["name"]) == name:
			return entry
	return null

func _prop(list: Array, name: String) -> Variant:
	for entry in list:
		if str(entry["name"]) == name:
			return entry
	return null

func _value(state: String, key: String) -> float:
	var index := state.find(key)
	if index < 0:
		return -1.0
	var rest := state.substr(index + key.length())
	return float(rest.split(" ")[0])

func _check(condition: bool, case: String, detail: String) -> void:
	if not condition:
		failures += 1
		print("CHAIN_FAIL ", case, ": ", detail)
