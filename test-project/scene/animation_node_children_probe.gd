extends Node

# P5-347b (matrix 1.5) — `AnimationNode._get_child_nodes`, handed back to the engine code that asks it. Like the
# parameter quartet of P5-347a, nothing here reads a script: every cell is an observation of an `AnimationTree` hub,
# because the hub's sweep is the only product caller of this virtual in the pinned 4.8-beta3 tree.
# `AnimationNode::get_child_nodes` (scene/animation/animation_tree.cpp:96-105) asks the script for a `Dictionary` with
# `GDVIRTUAL0RC` (animation_tree.h:192, bound at :578) and turns each pair into a `ChildNode`; the only caller of that
# method is `AnimationTree::_update_properties_for_node` (:857).
# What the answer changes is the *prefix*, not a value: the child path is `base + name + "/"` (:866) and the hub recurses
# through it (:865-867), so a script that names a child makes `parameters/custom/alpha/gain` a property of the hub — a
# path no other engine code can build for a script node. Four consequences, each a cell below:
#  * **order**: `for (const KeyValue<Variant, Variant> &kv : cn)` (:99-103) walks the Dictionary in insertion order and the
#    recursion follows it, so the order of the pairs is the order the hub lists the child parameters. The driver hands
#    the same table in two orders and the listing follows (NEST vs NEST_SWAPPED).
#  * **asking**: one rebuild asks a reached node for its child table once (:857) but for its parameter list *twice* —
#    once in the sweep that builds the paths (:840) and once in `_update_properties`' instance loop that binds the slots
#    (:903). Both counts are asserted per node. The instance loop asks `instance_map[path].resource`, so a node that
#    takes over another node's path gains that second ask and the displaced one loses it — which is exactly what the
#    empty-named cell measures, and the only reason `list=` is not simply twice `cn=`.
#  * **the pair is the whole record**: `child.name = kv.key` crosses `Variant::operator StringName()`
#    (core/variant/variant.cpp:1571-1579), which answers an **empty** StringName for every non-string type, and
#    `child.node = kv.value` crosses `Ref<T>::operator=(Variant)` (core/object/ref_counted.h:156-164), which answers a
#    **null** Ref for anything that is not an `AnimationNode`. Neither prints and neither errors, so an unusable answer
#    only shows up downstream as a trap: `ERR_FAIL_COND(p_node.is_null())` (:818), `CRASH_COND(!kv.value)` (:894),
#    `CRASH_COND(!pair)` (:908). That is what our writer refuses (godot/binding/AnimationNodeChildMarshalling.kt), and
#    why a refusal drops the *whole* table: a partial list is a different tree, not a smaller one.
#  * **the two passes disagree about an empty name**: pass 1 skips it (`ERR_CONTINUE(E.name.is_empty())`, :861) while
#    pass 2 recurses unconditionally (:865-867). Read together with `instance_map[p_base_path]` (:824), which the second
#    visit writes over, the skip is why a child named "" leaves the parent's `child_instances` untouched but hands the
#    parent's *own* path — and therefore the instance loop's ask — to the child.
# Modes 2-4 are the naming rules, and — as in P5-347a — they are not symmetric across the two channels on purpose.
# GDScript answers a `Dictionary`, so it *cannot* name one child twice: assigning the key again keeps the position and
# replaces the node, which is the only reading available to it, and the child the hub never reaches shows up in the
# counters (`cn=0`) rather than in the listing. Kotlin answers a *list* of pairs, which can express the doubled path the
# two passes then disagree about, so the writer refuses all three; the refusal's observable is that the node became a
# leaf while `cn=1` says the method ran and `container_fail=1` says the answer was dropped on the way out. Nothing else
# moves: the virtual is asked with no arguments, so `err_invalid_argument` / `err_invalid_method` / `dispatch_error` are
# buckets this call cannot reach, and `obj_gone` stays untouched because the class test runs before any Variant is built.
# The three *value* refusals (id `0`, a dead id, a live non-`AnimationNode`) are therefore Kotlin-only cells: on the
# GDScript channel there is no writer to stop them, and a null child reaches :818, which prints an engine ERROR into a
# run whose GDScript control already expects the single empty-name diagnostic. The blend tree's own naming rule is the same shape reached differently —
# `add_node` refuses a `/` in a *node* name with `ERR_FAIL_COND` (scene/animation/animation_blend_tree.cpp:1553), a
# print — and that contrast is documented here and deliberately not exercised.
# The last cell is the reason the answered fixture is an `AnimationNode` rather than a blend tree. Four C++ classes
# replace `get_child_nodes` *without* chaining to the base — AnimationNodeBlendTree animation_blend_tree.cpp:1584,
# AnimationNodeStateMachine animation_node_state_machine.cpp:1390, AnimationNodeBlendSpace1D
# animation_blend_space_1d.cpp:153, AnimationNodeBlendSpace2D animation_blend_space_2d.cpp:59 — so a script on one of
# those bases is never asked, even when it defines the virtual. The parameter quartet is not shadowed the same way: the
# state machine chains to the base (:1261, :1278, :1293) and the blend tree defines none of them, so the very same
# instance is asked for its list twice — which is what makes this a fact about one virtual and not about scripts on that
# class. On the Kotlin channel the same spelling is refused by the analyzer instead (binding/script-tables.gradle.kts,
# "AnimationNodeChildren requires AnimationNode._get_child_nodes()"), and that refusal is the dev.py negative case.
# The tree is never activated and `callback_mode_process` stays MANUAL, so no mixer runs and nothing validates; the map
# is rebuilt by `_set`/`_get`/`_get_property_list` themselves (:1093-1129) and cached until something dirties it
# (:871-873), which is what the rename cell watches: `set_root_animation_node` (:654) only marks, while
# `_animation_node_renamed` (:779-794 re-keys, :797-798 rebuilds) rewrites the keys in place *and* rebuilds from inside the signal.
# `AnimationTree::_set` answers the read-only guard with a plain `false` (:1072-1074), so a refused nested write prints
# nothing at any depth either — and `_get_property_list` pushes `properties` as built, so a path visited twice appears
# twice, which is what `counts=` reads.
#
# NEST / NEST_SWAPPED / NEST_DROPPED / FLAT_READINGS are the single expectation source: the same tables build the rigs,
# and every `dirs=`/`counts=`/`cn=`/`list=`/`kids=` below is walked out of them rather than restated.

var failures := 0

# The parameter quartet answers, identical to P5-347a's table so a nested path holds the same records at the same depth.
const ROWS := [
	{"name": "gain", "type": TYPE_FLOAT, "class": "", "hint": PROPERTY_HINT_RANGE, "hint_string": "0:1:0.05",
		"usage": PROPERTY_USAGE_DEFAULT, "default": 0.25, "ro": false},
	{"name": "step", "type": TYPE_INT, "class": "", "hint": PROPERTY_HINT_NONE, "hint_string": "",
		"usage": PROPERTY_USAGE_DEFAULT, "default": 7, "ro": true},
	{"name": "label", "type": TYPE_STRING, "class": "", "hint": PROPERTY_HINT_NONE, "hint_string": "",
		"usage": PROPERTY_USAGE_DEFAULT, "default": "ok", "ro": false},
	{"name": "missing", "type": TYPE_INT, "class": "", "hint": PROPERTY_HINT_NONE, "hint_string": "",
		"usage": PROPERTY_USAGE_DEFAULT, "default": null, "ro": false},
	{"name": "observer", "type": TYPE_OBJECT, "class": "AnimationNodeObserver", "hint": PROPERTY_HINT_NONE,
		"hint_string": "", "usage": PROPERTY_USAGE_DEFAULT, "default": 999, "ro": true},
]

# animation_tree.cpp:54-56 — appended whatever a script answered, so every directory holds `ROWS + TIMING`.
const TIMING := ["current_length", "current_position", "current_delta"]
const P_PREFIX := "parameters/" # Animation::PARAMETERS_BASE_PATH (scene/resources/animation.h:47)
# The blend-tree slot the scripted parent sits in, and the name it is renamed to (animation_blend_tree.cpp:1629) to show
# that the prefix follows the *slot* name while the child table follows the parent.
const SLOT := "custom"
const MOVER := "mover"

# [child name, that child's own table, the child-mode knob handed to *that* child's parent]. Every scripted node in the
# nest cells is constructed from this table, and the expected listing is walked out of it.
const NEST := [
	["alpha", [["grand", []]], 0],
	["bravo", [], 0],
]
const NEST_SWAPPED := [
	["bravo", [], 0],
	["alpha", [["grand", []]], 0],
]
# Here `alpha` carries the unusable answer, so the refusal has to drop `grand` and nothing else: the parent's own table
# is still fine, which is what makes this the cell that needs a knob per node rather than one knob per call.
const NEST_DROPPED := [
	["alpha", [["grand", []]], 3],
	["bravo", [], 0],
]

# The two scripted children of the flat rigs, in driver-table order — the order a `Dictionary` answer is walked in.
const KIDS := ["alpha", "bravo"]
# What the hub ends up holding, as pairs of (path segment, index into KIDS). `refused` is our writer's answer: an empty
# table, i.e. a leaf rather than a node with fewer children. `dup` is GDScript's only reading of "name alpha twice": the
# position is kept and the node is replaced, so alpha holds kid 1 and kid 0 is never reached.
const FLAT_READINGS := {
	"clean": [["alpha", 0], ["bravo", 1]],
	"dup": [["alpha", 1], ["bravo", 1]],
	"slash": [["alpha", 0], ["bravo", 1], ["a/b", 0]],
	"empty": [["alpha", 0], ["bravo", 1], ["", 0]],
	"refused": [],
}
# `kt` is the value of `kotlin_child_mode` — the pair our writer appends to the list — and `gd` the same knob on the
# GDScript twin. `-1` means the cell has no GDScript half, for the reason in the header. `bad` names the entry of KIDS
# whose *value* the driver spoils: 0 -> id zero, 1 -> a dead id, 2 -> this probe node.
const CELLS := [
	{"name": "dup", "kt": 2, "gd": 2},
	{"name": "slash", "kt": 3, "gd": 3},
	{"name": "empty", "kt": 4, "gd": 4},
	{"name": "zero", "kt": 0, "gd": -1, "bad": 0},
	{"name": "dead", "kt": 0, "gd": -1, "bad": 1},
	{"name": "class", "kt": 0, "gd": -1, "bad": 2},
]


# The GDScript channel: P5-347a's parameter quartet plus the child table, answering from the table it is handed.
class GdChildNode:
	extends AnimationNode

	var rows := []
	var mode := 0
	var kids := {}
	var child_mode := 0
	var list_calls := 0
	var default_calls := 0
	var read_only_calls := 0
	var filter_calls := 0
	var child_calls := 0
	var asked_default := []
	var asked_read_only := []

	func setup(table: Array, wanted_mode: int) -> void:
		rows = table.duplicate(true)
		mode = wanted_mode

	func kotlin_mode(value: int) -> void:
		mode = value

	func kotlin_child_mode(value: int) -> void:
		child_mode = value

	# The driver hands this twin the same table it hands the Kotlin fixture; here the values are the nodes themselves,
	# because a GDScript Dictionary holds a reference where a Kotlin `Map<String, Long>` has to hold an instance id.
	func kotlin_children(children: Dictionary) -> void:
		kids = children.duplicate()

	func _get_parameter_list() -> Array:
		list_calls += 1
		var answer := []
		for row in rows:
			answer.push_back(_record(row))
		return answer

	func _get_parameter_default_value(parameter: StringName) -> Variant:
		default_calls += 1
		asked_default.push_back(str(parameter))
		for row in rows:
			if row["name"] == str(parameter):
				return row["default"]
		return null

	func _is_parameter_read_only(parameter: StringName) -> bool:
		read_only_calls += 1
		asked_read_only.push_back(str(parameter))
		for row in rows:
			if row["name"] == str(parameter):
				return row["ro"]
		return false

	func _has_filter() -> bool:
		filter_calls += 1
		return mode != 1

	func _get_child_nodes() -> Dictionary:
		child_calls += 1
		var answer := kids.duplicate()
		if answer.is_empty():
			return answer
		var first = answer.keys()[0]
		var values := answer.values()
		match child_mode:
			2:
				if values.size() > 1:
					answer[first] = values[1]
			3:
				answer["a/b"] = values[0]
			4:
				answer[""] = values[0]
		return answer

	func _record(row: Dictionary) -> Dictionary:
		return {
			"name": row["name"], "type": row["type"], "class_name": row["class"],
			"hint": row["hint"], "hint_string": row["hint_string"], "usage": row["usage"],
		}

	func kotlin_state() -> String:
		return "script=GdChildNode list=%d def=%d ro=%d hf=%d defs=%s ros=%s" % [
			list_calls, default_calls, read_only_calls, filter_calls,
			";".join(asked_default), ";".join(asked_read_only)]

	func kotlin_children_state() -> String:
		return "script=GdChildNode cn=%d kids=%s" % [child_calls, ";".join(kids.keys())]


# The shadowing control: a script whose base *is* one of the four classes that replace `get_child_nodes` without
# chaining. GDScript compiles this and the engine never asks it; the Kotlin analyzer refuses to let it be written at
# all, and that refusal is what the dev.py negative case carries.
class GdShadowBlendTree:
	extends AnimationNodeBlendTree

	var rows := []
	var names := []
	var child_calls := 0
	var list_calls := 0

	func setup(table: Array) -> void:
		rows = table.duplicate(true)

	func kotlin_children(children: Dictionary) -> void:
		names = children.keys()

	func _get_child_nodes() -> Dictionary:
		child_calls += 1
		var answer := {}
		for name in names:
			answer[name] = null
		return answer

	func _get_parameter_list() -> Array:
		list_calls += 1
		var answer := []
		for row in rows:
			answer.push_back({
				"name": row["name"], "type": row["type"], "class_name": row["class"],
				"hint": row["hint"], "hint_string": row["hint_string"], "usage": row["usage"],
			})
		return answer

	func kotlin_state() -> String:
		return "script=GdShadowBlendTree list=%d cn=%d" % [list_calls, child_calls]


func _ready() -> void:
	var nested := _nest_cells()
	var moved := _order_cells()
	# A child the hub can no longer resolve. The fixture spells children as instance ids, so the driver can hand one
	# that has died, and `NodeAccess.isClassOf` answers false for it exactly where the engine's own cast answers null. It
	# carries no script: nothing should keep it alive past the driver's own reference, and `dead_setup` below is the
	# guard that says so rather than a cell that silently tests a live id.
	var doomed = AnimationNode.new()
	var doomed_id := doomed.get_instance_id()
	doomed = null
	for frame in range(3):
		await get_tree().process_frame
	_check(instance_from_id(doomed_id) == null, "dead_setup",
		"the id handed as a dead child is still alive, so the refusal cell would prove nothing: %d" % doomed_id)
	var refused := _refusal_cells(doomed_id)
	var local := _local_drop_cell()
	var shadow := _shadow_cells()
	print("ANIMATION_NODE_CHILDREN_RESULT failures=", failures, " nested=", nested, " order=", moved,
		" refused=", refused, " local=", local, " shadow=", shadow)
	# Every rig this round builds hangs off a child of this node, so `finish()` closing the scene is what makes the
	# seven cleanup cells mean something — including for a nest, where four scripted resources are reachable only
	# through one blend-tree slot.
	preload("res://scene/probe_result.gd").finish(get_tree(), "animation_node_children_probe", failures)


# ---- the nest ----------------------------------------------------------------------------------------------------------
# What the hub lists from a three-level child table, in both channels, plus what the nested paths hold.
func _nest_cells() -> String:
	var want := _derive_nest(NEST)
	var kt = _make(NEST, true, 0)
	var gd = _make(NEST, false, 0)
	var observed_kt := _observe(_rig(kt[0], true), P_PREFIX + SLOT + "/", kt)
	var observed_gd := _observe(_rig(gd[0], true), P_PREFIX + SLOT + "/", gd)
	_check(observed_kt == observed_gd, "channel_nest",
		"the hub listed two different child tables: gd=[%s] kt=[%s]" % [observed_gd, observed_kt])
	_check(observed_kt == want, "nest_listing", "[%s] vs want [%s]" % [observed_kt, want])
	# The deepest default is asked with the *bare* name: `get_parameter_default_value(pname)` at :848 receives `gain`
	# while the key it is stored under is built at :842 as `base + pname`. A script that answered only full paths would
	# return null for every nested parameter.
	for index in [1, 2]:
		var state := _tail(str(kt[index].call("kotlin_state")))
		_check(_token(state, "defs=") == ";".join(_asked_names()), "nest_bare_%d" % index,
			"a nested parameter is asked for by its own name, not by its path: %s" % state)
	# A tree that is not inside the scene lists the same nesting and answers the same writes, except for the guard
	# `_set` puts on read-only parameters, which is `is_inside_tree()`-qualified (:1072-1074) at every depth.
	var kt1 = _make(NEST, true, 0)
	var outside := _rig(kt1[0], false)
	var observed_outside := _observe(outside, P_PREFIX + SLOT + "/", kt1)
	outside.free()
	_check(_token(observed_outside, "ro=") == _ro_expect(_dirs_of(NEST), false), "nest_ro_outside",
		"a nested read-only write was still refused outside the tree: %s" % observed_outside)
	_check(_token(observed_outside, "dirs=") == _token(want, "dirs="), "nest_outside_dirs",
		"the listing changed when the hub left the scene: [%s] vs [%s]"
			% [_token(observed_outside, "dirs="), _token(want, "dirs=")])
	return observed_kt


# ---- order, caching and the prefix -------------------------------------------------------------------------------------
func _order_cells() -> String:
	# Order: the answer order *is* the listing order (:99-103 then :865-867), so swapping the driver's table swaps the dirs.
	var want_swapped := _derive_nest(NEST_SWAPPED)
	var swapped = _make(NEST_SWAPPED, true, 0)
	var observed_swapped := _observe(_rig(swapped[0], true), P_PREFIX + SLOT + "/", swapped)
	_check(observed_swapped == want_swapped, "order_swapped",
		"the hub re-ordered the child table: [%s] vs want [%s]" % [observed_swapped, want_swapped])
	_check(_token(observed_swapped, "dirs=") != _token(_derive_nest(NEST), "dirs="), "order_visible",
		"swapping the table changed nothing observable: %s" % observed_swapped)

	# Caching and the prefix: one sweep per dirty, and the sweep's prefix comes from the slot name (:866 concatenates
	# onto the base the blend tree's own table handed down), so renaming the slot moves the whole subtree. The rename
	# dirties twice, and the two are not the same kind of dirty: `animation_node_renamed` reaches
	# `_animation_node_renamed`, which rewrites the keys in place and rebuilds *from inside the signal* (:797-798), and
	# the `tree_changed` emitted right after it (:1653) finds the map clean again, so `_tree_changed` (:760-767) marks
	# it dirty once more and defers the work — which is why a driver that reads the list synchronously sees three
	# sweeps, not two, and why a rebuild is not automatically a synchronous event.
	var nest = _make(NEST, true, 0)
	var tree := _rig(nest[0], true)
	_observe(tree, P_PREFIX + SLOT + "/", nest)
	_observe(tree, P_PREFIX + SLOT + "/", nest)
	_check(_ask_strings(nest) == [1, 1, 1, 1], "order_cached",
		"reading the property list twice must not rebuild the map (animation_tree.cpp:871-873): %s"
			% ";".join(_strs(_ask_strings(nest))))
	var asked_before := _ask_strings(nest)
	# `tree_root` is typed `AnimationRootNode`, which is a *subclass* of `AnimationNode` (animation_tree.h:256) that
	# declares no `rename_node` of its own — that lives on AnimationNodeBlendTree (animation_blend_tree.h:478, bound
	# animation_blend_tree.cpp:1954) and AnimationNodeStateMachine (animation_node_state_machine.h:177, bound
	# animation_node_state_machine.cpp:1841), never on AnimationNode or AnimationRootNode — so the blend tree is
	# reached through an untyped local, as `animation_probe.gd:475` does it.
	var root = tree.tree_root
	root.rename_node(StringName(SLOT), StringName(MOVER))
	_check(asked_before == [1, 1, 1, 1], "order_asked_before",
		"a second read moved the ask count: %s" % ";".join(_strs(asked_before)))
	var want_moved := _derive_nest(NEST, MOVER, 3)
	var observed_moved := _observe(tree, P_PREFIX + MOVER + "/", nest)
	_check(observed_moved == want_moved, "rename_moves", "[%s] vs want [%s]" % [observed_moved, want_moved])
	_check(_token(observed_moved, "dirs=").find(SLOT) < 0, "rename_clears",
		"the old prefix is still listed: %s" % observed_moved)
	_check(_ask_strings(nest) == [3, 3, 3, 3], "rename_reasked",
		"one sweep asks each child table once, and the rename leaves a third rebuild deferred: %s"
			% ";".join(_strs(_ask_strings(nest))))
	_check(tree.get(P_PREFIX + SLOT + "/gain") == null, "rename_gone",
		"the hub still answers a path the rename removed")
	return "swapped=%s moved=%s" % [_token(observed_swapped, "dirs="), _token(observed_moved, "dirs=")]


# ---- the refusal half --------------------------------------------------------------------------------------------------
func _refusal_cells(doomed_id: int) -> String:
	var parts := ["clean=%s" % _flat_cell("clean", 0, 0, doomed_id)]
	for cell in CELLS:
		var bad := -1 if not cell.has("bad") else int(cell["bad"])
		parts.push_back("%s=%s" % [cell["name"],
			_flat_cell(str(cell["name"]), int(cell["kt"]), int(cell["gd"]), doomed_id, bad)])
	return " ".join(parts)


func _flat_cell(name: String, kt_mode: int, gd_mode: int, doomed_id: int, bad := -1) -> String:
	var kt_reading := "clean" if name == "clean" else "refused"
	var want_kt := _derive_flat(FLAT_READINGS[kt_reading])
	var before := _probe()
	var kt = _flat_rig(true, kt_mode, doomed_id, bad)
	var observed_kt := _observe(_rig(kt[0], true), P_PREFIX + SLOT + "/", kt)
	var after := _probe()
	_check(observed_kt == want_kt, "kt_%s" % name, "[%s] vs want [%s]" % [observed_kt, want_kt])
	# An answer-boundary refusal counts `container_fail` and nothing else. `_get_child_nodes` is `GDVIRTUAL0RC`, so
	# `err_invalid_argument` (the argument reader's bucket, KotlinScriptMethods.kt), `err_invalid_method`
	# (`invalidMethod`, KotlinScript.kt) and `dispatch_error` have no route here; and because the class test runs before
	# the container is built, `obj_gone` — which `CValue.Instance` raises for a dead element
	# (GodotContainers.kt:210-216) — stays where it was. That last one is the whole argument for testing the id *before*
	# writing the Dictionary.
	var refusals := 0 if name == "clean" else 1
	var moved_by := _delta(before, after, "container_fail=")
	_check(moved_by == refusals, "ledger_%s" % name,
		"%s moved container_fail by %d, expected %d: %s -> %s" % [name, moved_by, refusals, before, after])
	# Script fallback first observes inherited Object calls, then Godot executes its native method.
	# Attribute those misses separately from the virtual whose return value this cell exercises.
	var native_fallbacks := 0
	for native_method in ["call", "get_instance_id"]:
		native_fallbacks += _method_misses(after, native_method) - _method_misses(before, native_method)
	for key in ["err_invalid_argument=", "err_invalid_method=", "dispatch_error=", "obj_gone="]:
		var expected := native_fallbacks if key in ["err_invalid_method=", "dispatch_error="] else 0
		_check(_delta(before, after, key) == expected, "ledger_%s_%s" % [name, key.trim_suffix("=")],
			"unexpected dispatch delta for %s: want %d, got %d" % [key, expected, _delta(before, after, key)])
	var ran := _tail(str(kt[0].call("kotlin_children_state")))
	_check(_value(ran, "cn=") == 1, "ran_%s" % name,
		"the refusal is at the answer boundary, so the user's method still ran: %s" % ran)
	if gd_mode < 0:
		return "%d/none" % _paths_of_flat(FLAT_READINGS[kt_reading]).size()
	var gd_reading := "clean" if name == "clean" else name
	var want_gd := _derive_flat(FLAT_READINGS[gd_reading])
	var gd = _flat_rig(false, gd_mode, doomed_id, bad)
	var observed_gd := _observe(_rig(gd[0], true), P_PREFIX + SLOT + "/", gd)
	_check(observed_gd == want_gd, "gd_%s" % name,
		"GDScript has no writer to refuse it, so its hub must hold the folded answer: [%s] vs want [%s]"
			% [observed_gd, want_gd])
	if name == "clean":
		_check(observed_kt == observed_gd, "channel_flat", "[%s] vs [%s]" % [observed_kt, observed_gd])
	return "%d/%d" % [_paths_of_flat(FLAT_READINGS[kt_reading]).size(),
		_paths_of_flat(FLAT_READINGS[gd_reading]).size()]


# The same mode one level down: `alpha`'s answer is the unusable one, so `grand` disappears and nothing above it moves.
func _local_drop_cell() -> String:
	var want := _derive_nest(NEST_DROPPED)
	var before := _probe()
	var kt = _make(NEST_DROPPED, true, 0)
	var observed := _observe(_rig(kt[0], true), P_PREFIX + SLOT + "/", kt)
	var after := _probe()
	_check(observed == want, "local_drop", "[%s] vs want [%s]" % [observed, want])
	_check(_token(observed, "dirs=").find("grand") < 0, "local_drop_gone",
		"the dropped subtree is still listed: %s" % observed)
	_check(_token(observed, "dirs=").find(SLOT) >= 0, "local_drop_parent",
		"the parent's own records went down with its child's answer: %s" % observed)
	_check(_delta(before, after, "container_fail=") == 1, "local_drop_ledger",
		"one unusable answer raises the ledger by exactly one: %s -> %s" % [before, after])
	_check(_ask_strings(kt) == [1, 1, 0, 1], "local_drop_asks",
		"alpha ran and was refused, so the hub never reached grand: %s" % ";".join(_strs(_ask_strings(kt))))
	return "%d_from_%d_dirs" % [_dirs_of(NEST_DROPPED).size(), _dirs_of(NEST).size()]


# ---- the shadowing control ---------------------------------------------------------------------------------------------
func _shadow_cells() -> String:
	var shadow := GdShadowBlendTree.new()
	shadow.setup(ROWS)
	var leaf := AnimationNode.new()
	shadow.add_node(&"slot", leaf)
	shadow.connect_node(&"output", 0, &"slot")
	# What the script would have answered, had it been asked: a child named `inner`, which must not appear anywhere.
	shadow.call("kotlin_children", {"inner": null})
	var tree := AnimationTree.new()
	tree.callback_mode_process = AnimationMixer.ANIMATION_CALLBACK_MODE_PROCESS_MANUAL
	tree.tree_root = shadow
	add_child(tree)
	var own := 0
	var nested := 0
	for info in tree.get_property_list():
		var path := str(info["name"])
		if path.find("inner") >= 0:
			nested += 1
		if path.begins_with(P_PREFIX) and path.substr(P_PREFIX.length()).find("/") < 0:
			own += 1
	_check(nested == 0, "shadow_never_asked",
		"AnimationNodeBlendTree replaces get_child_nodes at animation_blend_tree.cpp:1584 without chaining to the base, "
			+ "so a script on that class must not have its table walked: %d paths carry `inner`" % nested)
	var state := _tail(str(shadow.call("kotlin_state")))
	_check(_value(state, "cn=") == 0, "shadow_counter",
		"the child virtual ran on a class that shadows it: %s" % state)
	# The other half of the finding: the same class does *not* shadow the parameter list, so this instance is asked for
	# it — once in the sweep (:840) and once from the instance loop (:903). A script is not simply ignored on a shadowed
	# base; one virtual is.
	_check(own == _per_dir(), "shadow_records",
		"the script's own parameters are missing from the root path: %d listed, want %d" % [own, _per_dir()])
	_check(_value(state, "list=") == 2, "shadow_list_asked",
		"AnimationNodeBlendTree defines no get_parameter_list, so the base asks the script: %s" % state)
	return "list=2,cn=0"


# ---- construction, from the tables -------------------------------------------------------------------------------------
func _make(spec: Array, use_ids: bool, parent_child_mode: int) -> Array:
	var node = _scripted(use_ids)
	var made = [node]
	var kids := {}
	for entry in spec:
		var group := _make(entry[1], use_ids, _mode_of(entry))
		kids[String(entry[0])] = group[0].get_instance_id() if use_ids else group[0]
		made.append_array(group)
	node.call("kotlin_children", kids)
	node.call("kotlin_child_mode", parent_child_mode)
	return made


# The parent and its two scripted children, with the flat driver table. `bad`, when >= 0, spoils that entry's *value*:
# 0 -> id zero, 1 -> the dead id handed down by `_ready`, 2 -> this probe node, which is alive and is not an
# `AnimationNode`. Those cells have no GDScript half, so a spoiled value only ever crosses as an id.
func _flat_rig(use_ids: bool, child_mode: int, doomed_id: int, bad: int) -> Array:
	var parent = _scripted(use_ids)
	var first = _scripted(use_ids)
	var second = _scripted(use_ids)
	var values = [first, second]
	var kids := {}
	for index in KIDS.size():
		if index == 0 and bad >= 0:
			kids[KIDS[index]] = 0 if bad == 0 else (doomed_id if bad == 1 else get_instance_id())
		else:
			var value = values[index]
			kids[KIDS[index]] = value.get_instance_id() if use_ids else value
	parent.call("kotlin_children", kids)
	parent.call("kotlin_child_mode", child_mode)
	return [parent, first, second]


# The rigs hold these as untyped locals on purpose: `AnimationNodeBlendTree::add_node` takes an `AnimationNode`, and a
# Variant argument is what the sibling probes use so the compiler has nothing to warn about on either channel.
func _scripted(use_ids: bool):
	return _kotlin_node() if use_ids else _gd_node()


func _kotlin_node():
	var node = AnimationNode.new()
	node.set_script(load("res://scripts/kotlin_custom_animation_node.kt"))
	return node


func _gd_node():
	var node := GdChildNode.new()
	node.setup(ROWS, 0)
	return node


func _rig(node, inside_scene: bool) -> AnimationTree:
	var blend := AnimationNodeBlendTree.new()
	blend.add_node(StringName(SLOT), node)
	blend.connect_node(&"output", 0, StringName(SLOT))
	var tree := AnimationTree.new()
	tree.callback_mode_process = AnimationMixer.ANIMATION_CALLBACK_MODE_PROCESS_MANUAL
	tree.tree_root = blend
	if inside_scene:
		add_child(tree)
	return tree


# Everything a hub can tell about one child table: the prefixes it built, how many records each holds, what each slot
# actually stores, and how many times each scripted node was asked by each of the two passes.
func _observe(tree: AnimationTree, base: String, nodes: Array) -> String:
	var dirs := []
	var counts := {}
	for info in tree.get_property_list():
		var path := str(info["name"])
		if not path.begins_with(base):
			continue
		var rest := path.substr(P_PREFIX.length())
		var cut := rest.rfind("/")
		var dir := rest.substr(0, cut + 1)
		if not dirs.has(dir):
			dirs.push_back(dir)
			counts[dir] = 0
		counts[dir] += 1
	var gains := []
	var steps := []
	for index in dirs.size():
		# One distinct value per directory: two nested paths sharing a slot would read back the last write every time.
		var dir: String = dirs[index]
		var gain_path := P_PREFIX + dir + "gain"
		tree.set(gain_path, 0.25 * (index + 1))
		gains.push_back(_render(tree.get(gain_path)))
		var step_path := P_PREFIX + dir + "step"
		tree.set(step_path, 9)
		steps.push_back(_render(tree.get(step_path)))
	return "dirs=%s counts=%s wv=%s ro=%s cn=%s list=%s kids=%s" % [
		";".join(dirs), ",".join(_strs(_count_values(dirs, counts))), ";".join(gains), ";".join(steps),
		",".join(_strs(_ask_strings(nodes))), ",".join(_strs(_list_strings(nodes))),
		"|".join(_kid_names(nodes)),
	]


# ---- expectations, walked out of the tables ----------------------------------------------------------------------------
# The sweep visits nodes in table order and the instance loop then walks `instance_map` by path, asking whichever node
# last wrote that path. Two nodes on one path therefore do not share the second ask: the winner takes it (:824, :903).
# `rebuilds` scales both ask counts, because a driver that reads the list across a rename sees more than one sweep while
# the table it walks stays the same.
func _derive_nest(spec: Array, slot := SLOT, rebuilds := 1) -> String:
	var base := slot + "/"
	var dirs := [base]
	var counts := {base: _per_dir()}
	var reach := [1]
	var owned := {base: 0}
	_walk(spec, base, true, dirs, reach, counts, owned)
	return _expect(dirs, counts, _scaled(reach, rebuilds), _scaled(_lists(reach, owned), rebuilds),
		_nest_kid_tables(spec))


func _walk(spec: Array, base: String, reachable: bool, dirs: Array, reach: Array, counts: Dictionary,
		owned: Dictionary) -> void:
	for entry in spec:
		reach.push_back(1 if reachable else 0)
		var dir := base + String(entry[0]) + "/"
		if reachable:
			dirs.push_back(dir)
			counts[dir] = _per_dir()
			owned[dir] = reach.size() - 1
		# A refused child table makes this node a leaf for the hub (:96-105 answers nothing), so its own subtree is
		# never visited — but the node itself was still asked, which is what `reach` counts.
		_walk(entry[1], dir, reachable and _mode_of(entry) == 0, dirs, reach, counts, owned)


func _derive_flat(answer: Array) -> String:
	var base := SLOT + "/"
	var dirs := [base]
	var counts := {base: 0}
	var reach := [1, 0, 0]
	var owned := {base: 0}
	counts[base] = _per_dir()
	for entry in answer:
		var dir := base + String(entry[0]) + "/"
		var node := int(entry[1]) + 1
		if not dirs.has(dir):
			dirs.push_back(dir)
			counts[dir] = 0
		counts[dir] += _per_dir()
		reach[node] += 1
		owned[dir] = node
	return _expect(dirs, counts, reach, _lists(reach, owned), _flat_kid_tables())


func _lists(reach: Array, owned: Dictionary) -> Array:
	var out := reach.duplicate()
	for node in owned.values():
		out[node] += 1
	return out


func _expect(dirs: Array, counts: Dictionary, cn: Array, lists: Array, kid_tables: Array) -> String:
	return "dirs=%s counts=%s wv=%s ro=%s cn=%s list=%s kids=%s" % [
		";".join(dirs), ",".join(_strs(_count_values(dirs, counts))), _gain_expect(dirs.size()),
		_ro_expect(dirs, true), ",".join(_strs(cn)), ",".join(_strs(lists)), "|".join(kid_tables),
	]


func _scaled(values: Array, factor: int) -> Array:
	var out := []
	for value in values:
		out.push_back(value * factor)
	return out


# The child table each node was *handed*, in the order `_make` creates them: the parent's own table first, then each
# child's in recursion order. The mode's appended pair is not in here on either channel — it is computed inside the
# virtual — so this token says what the driver asked for, which is what the listing has to be read against.
func _nest_kid_tables(spec: Array) -> Array:
	var out := [";".join(_entry_names(spec))]
	_tables(spec, out)
	return out


func _tables(spec: Array, out: Array) -> void:
	for entry in spec:
		out.push_back(";".join(_entry_names(entry[1])))
		_tables(entry[1], out)


func _flat_kid_tables() -> Array:
	return [";".join(KIDS), "", ""]


func _entry_names(spec: Array) -> Array:
	var names := []
	for entry in spec:
		names.push_back(String(entry[0]))
	return names


func _mode_of(entry: Array) -> int:
	return int(entry[2]) if entry.size() > 2 else 0


func _dirs_of(spec: Array, slot := SLOT) -> Array:
	var dirs := [slot + "/"]
	_collect_dirs(spec, slot + "/", true, dirs)
	return dirs


func _collect_dirs(spec: Array, base: String, reachable: bool, dirs: Array) -> void:
	if not reachable:
		return
	for entry in spec:
		var dir := base + String(entry[0]) + "/"
		dirs.push_back(dir)
		_collect_dirs(entry[1], dir, _mode_of(entry) == 0, dirs)


func _paths_of_flat(answer: Array) -> Array:
	var dirs := [SLOT + "/"]
	for entry in answer:
		var dir := SLOT + "/" + String(entry[0]) + "/"
		if not dirs.has(dir):
			dirs.push_back(dir)
	return dirs


func _per_dir() -> int:
	return _want_names().size()


func _want_names() -> Array:
	var names := []
	for row in ROWS:
		names.push_back(row["name"])
	return names + TIMING


func _asked_names() -> Array:
	# `observer` is answered by the engine before the virtual is reached (:64-66), the timing trio likewise (:61-63).
	var names := []
	for row in ROWS:
		if row["name"] != "observer":
			names.push_back(row["name"])
	return names


func _gain_expect(count: int) -> String:
	var parts := []
	for index in count:
		parts.push_back(_render(0.25 * (index + 1)))
	return ";".join(parts)


func _ro_expect(dirs: Array, inside_scene: bool) -> String:
	var parts := []
	for index in dirs.size():
		parts.push_back(_render(9 if not inside_scene else ROWS[1]["default"]))
	return ";".join(parts)


func _count_values(dirs: Array, counts: Dictionary) -> Array:
	var values := []
	for dir in dirs:
		values.push_back(counts[dir])
	return values


func _strs(values: Array) -> Array:
	var out := []
	for value in values:
		out.push_back(str(value))
	return out


func _ask_strings(nodes: Array) -> Array:
	var asks := []
	for node in nodes:
		asks.push_back(_value(_tail(str(node.call("kotlin_children_state"))), "cn="))
	return asks


func _list_strings(nodes: Array) -> Array:
	var asks := []
	for node in nodes:
		asks.push_back(_value(_tail(str(node.call("kotlin_state"))), "list="))
	return asks


func _kid_names(nodes: Array) -> Array:
	var names := []
	for node in nodes:
		names.push_back(_token(_tail(str(node.call("kotlin_children_state"))), "kids="))
	return names


# ---- helpers -----------------------------------------------------------------------------------------------------------
# INT/STRING/FLOAT/NIL are printed type-tagged, as in P5-347a, so a nested slot cannot pass a Float off as an Int.
func _render(value) -> String:
	match typeof(value):
		TYPE_NIL:
			return "-"
		TYPE_BOOL:
			return "b" + ("1" if value else "0")
		TYPE_INT:
			return "n" + str(value)
		TYPE_FLOAT:
			return "f" + str(value)
		TYPE_STRING:
			return "s" + str(value)
		TYPE_OBJECT:
			return "obj" if value != null else "-"
		_:
			return "?" + str(typeof(value))


func _probe() -> String:
	var probe = KotlinScript.new()
	return probe.probe_state()


func _delta(before: String, after: String, key: String) -> int:
	return _value(after, key) - _value(before, key)


func _value(text: String, key: String) -> int:
	for token in text.split(" "):
		if token.begins_with(key):
			return int(token.substr(key.length()))
	return -999


func _method_misses(state: String, method: String) -> int:
	var prefix := method + ":"
	for entry in _token(state, "miss_names=").split(","):
		if entry.begins_with(prefix):
			return int(entry.substr(prefix.length()))
	return 0


func _token(text: String, key: String) -> String:
	for token in text.split(" "):
		if token.begins_with(key):
			return token.substr(key.length())
	return ""


func _tail(state: String) -> String:
	var index := state.find(" ")
	return "" if index < 0 else state.substr(index + 1)


func _check(passed: bool, label: String, detail := "") -> void:
	if passed:
		return
	failures += 1
	print("ANIMATION_NODE_CHILDREN_FAILURE %s %s" % [label, detail])
