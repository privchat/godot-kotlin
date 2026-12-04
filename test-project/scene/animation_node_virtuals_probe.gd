extends Node

# P5-347a (matrix 1.5) — the four AnimationNode parameter virtuals, handed back to the engine code that asks them.
# Nothing here reads a script directly: every cell is an observation of an `AnimationTree` hub, because the hub is the
# only product caller of this family in the pinned tree.
#  * `_get_parameter_list` — asked at scene/animation/animation_tree.cpp:46 while the hub builds its parameter paths
#    (:841-852), and asked a *second* time per rebuild by `_update_properties`' instance loop (:898-917), which re-reads
#    the list of every instance to bind its slots. The engine then *always* appends `current_length`/
#    `current_position`/`current_delta` (:54-56), so a script's records are a prefix of `parameters/custom/…`, never the
#    whole of it. `class_name`, `hint` and `hint_string` are echoed by `PropertyInfo::from_dict`
#    (core/object/property_info.cpp:50-72) and read back out of `tree.get_property_list()`, which is what makes the
#    six-key round trip visible rather than assumed. The defaults and read-only virtuals do *not* double, because the
#    second pass finds `property_map.getptr(key)` already inserted (:845, :907) — the asymmetry the `asked_counts` cell
#    reads as `def=4 ro=8 list=2`.
#  * `_get_parameter_default_value` — asked at :67, after the engine has already answered `current_length`/
#    `current_position`/`current_delta` with `0.0` (:61-63) and `observer` with an empty `Ref<AnimationNodeObserver>()`
#    (:64-66). Both channels record the names they were asked about, and the expected log *omits* those four — the
#    omission is the finding, not a value to compare.
#  * `_is_parameter_read_only` — asked at :73 for **every** parameter, before the engine's own timing test (:77-79), and
#    only a `true` answer takes over (`&& ret`). So `observer` becomes unwritable because the script said so while
#    `current_position` stays unwritable because the engine said so and the script's `false` could not undo it. That
#    difference is only observable through `_set`'s guard, which additionally requires `is_inside_tree()` (:1072-1074),
#    so the same writes run twice: refused inside the tree, accepted outside it.
#  * `_has_filter` — :406-410 assigns the answer unconditionally, and `_validate_property` (:449-453) zeroes the usage of
#    `filter_enabled`/`filters` when it is false. A script that answers `false` and a script that answers nothing land in
#    the same place here — which is why the false twin is a mode of the answered class rather than a fourth twin, and why
#    the unbound twin carries *decoys* that answer `true` under other names: if routing were by shape instead of by name,
#    those two properties would stay visible on it.
# Modes 2-8 exercise malformed lists in Kotlin and the supported comparison cases in GDScript. Kotlin answers this
# virtual with `godot.scripting.AnimationNodeParameters`, whose writer refuses a duplicated name, a name carrying `/`,
# an empty name and an out-of-range `type` — see godot/binding/AnimationNodeParameterMarshalling.kt for why each of
# those is the engine's rule and not ours. GDScript answers with a plain `Array`, so on that channel the same answers
# reach the engine: three of them produce a hub path that is nonsense but harmless, and they are asserted as such. The
# fourth — `type` out of range — is never fed to GDScript, because `Variant::Type(int(p_dict["type"]))`
# (core/object/property_info.cpp:51) is an unchecked cast into arrays sized by `VARIANT_MAX`
# (core/variant/variant.h:273) and this round has no business provoking undefined behaviour to make a point; its cell is
# that the refusal happens *before* any Variant is built, counted in the ledger once per ask — so twice per rebuild,
# which is the same number `list=` carries — with the user's method having run.
# Modes 6–8 use each engine-owned timing name. The Kotlin writer must refuse these the same way it refuses a duplicate.
# The tree is never activated and `callback_mode_process` stays MANUAL: the hub's map is built by `_set`/`_get`/
# `_get_property_list` themselves (:1060-1116), so no mixer processing — and no parameter validation — has to run, which
# is also why this probe expects no engine error lines. A refused or unknown write prints nothing (`AnimationTree::_set`
# answers the guard with a plain `false` at :1073, and `Object::set` reports through `r_valid` only,
# core/object/object.cpp:198-269) and an unknown read falls out of `AnimationTree::_get` (:1093-1108) into `Object::get`,
# which returns an empty Variant without complaining (:271-347). The one ERROR-printing entry in the write path is
# `Animation::validate_type_match` (scene/resources/animation.cpp:5859-5871), reached from `_set` :1078-1082 — which is
# why every value in `WRITES` matches its slot's type: a wrong-typed write would print *and* be a no-op, so the cell
# could not tell a type refusal from a read-only one.
#
# ROWS is the single expectation source. The Kotlin fixture hard-codes the same five records (it has to — the engine asks
# the script, not the driver), and the GDScript twin is *handed* this table, so the cross-channel equality is about the
# binding rather than about two copies of a table.

var failures := 0

const ROWS := [
	{"name": "gain", "type": TYPE_FLOAT, "class": "", "hint": PROPERTY_HINT_RANGE, "hint_string": "0:1:0.05",
		"usage": PROPERTY_USAGE_DEFAULT, "default": 0.25, "ro": false, "asked": true},
	{"name": "step", "type": TYPE_INT, "class": "", "hint": PROPERTY_HINT_NONE, "hint_string": "",
		"usage": PROPERTY_USAGE_DEFAULT, "default": 7, "ro": true, "asked": true},
	{"name": "label", "type": TYPE_STRING, "class": "", "hint": PROPERTY_HINT_NONE, "hint_string": "",
		"usage": PROPERTY_USAGE_DEFAULT, "default": "ok", "ro": false, "asked": true},
	{"name": "missing", "type": TYPE_INT, "class": "", "hint": PROPERTY_HINT_NONE, "hint_string": "",
		"usage": PROPERTY_USAGE_DEFAULT, "default": null, "ro": false, "asked": true},
	# `observer` is answered by both channels with something the engine never gets to use: it intercepts that name at
	# :64-66. `default` is what the script says, `asked` is whether the hub listens, and the two only ever agree in
	# `defaults=` because of that interception.
	{"name": "observer", "type": TYPE_OBJECT, "class": "AnimationNodeObserver", "hint": PROPERTY_HINT_NONE,
		"hint_string": "", "usage": PROPERTY_USAGE_DEFAULT, "default": 999, "ro": true, "asked": false},
]

# animation_tree.cpp:54-56 — the three records the engine appends whatever a script answered.
const TIMING := ["current_length", "current_position", "current_delta"]
# The prefix the hub gives a child named "custom": Animation::PARAMETERS_BASE_PATH (scene/resources/animation.h:47)
# plus the child name and a "/" (animation_tree.cpp:866).
const PREFIX := "parameters/custom/"
# The writes the read-only guard is tested with, and what the hub must hold afterwards inside the scene / outside it.
const WRITES := [
	{"name": "gain", "value": 0.75, "inside": "f0.75", "outside": "f0.75"},
	{"name": "step", "value": 8, "inside": "n7", "outside": "n8"},
	{"name": "label", "value": "later", "inside": "slater", "outside": "slater"},
	{"name": "missing", "value": 5, "inside": "n5", "outside": "n5"},
	{"name": "observer", "value": "observer", "inside": "-", "outside": "obj"},
	{"name": "current_position", "value": 1.0, "inside": "f0.0", "outside": "f1.0"},
]
# Refusal modes 2-4 in one word each: what the *unrefused* answer would have added to the hub. Mode 5 has no entry
# because it is not run on the GDScript channel (header).
const REFUSAL_EXTRA := {
	2: "gain", 3: "a/b", 4: "",
	6: "current_length", 7: "current_position", 8: "current_delta",
}


# The GDScript channel: the same four virtuals, answering from the table it is handed.
class GdCustomNode:
	extends AnimationNode

	var rows := []
	var mode := 0
	var list_calls := 0
	var default_calls := 0
	var read_only_calls := 0
	var filter_calls := 0
	var asked_default := []
	var asked_read_only := []

	func setup(table: Array, wanted_mode: int) -> void:
		rows = table.duplicate(true)
		mode = wanted_mode

	func kotlin_mode(value: int) -> void:
		mode = value

	func _get_parameter_list() -> Array:
		list_calls += 1
		var answer := []
		for row in rows:
			answer.push_back(_record(row))
		match mode:
			2:
				answer.push_back(_record(rows[0]))
			3, 4, 6, 7, 8:
				answer.push_back(_record({"name": REFUSAL_EXTRA[mode], "type": TYPE_INT, "class": "", "hint": PROPERTY_HINT_NONE,
					"hint_string": "", "usage": PROPERTY_USAGE_DEFAULT}))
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

	# Only the six keys the engine's reader looks at, in the order property_info.cpp:50-72 reads them.
	func _record(row: Dictionary) -> Dictionary:
		return {
			"name": row["name"], "type": row["type"], "class_name": row["class"],
			"hint": row["hint"], "hint_string": row["hint_string"], "usage": row["usage"],
		}

	func kotlin_state() -> String:
		return "script=GdCustomNode list=%d def=%d ro=%d hf=%d defs=%s ros=%s" % [
			list_calls, default_calls, read_only_calls, filter_calls,
			";".join(asked_default), ";".join(asked_read_only)]


# The name-negative GDScript twin: the three answers the hub wants, under names the hub never calls. The answered half of
# the state string is a literal zero because this class implements none of the four virtuals — there is nothing that
# could increment it, which is the point.
class GdUnboundNode:
	extends AnimationNode

	var decoys := 0

	func default_value_for(parameter: StringName) -> Variant:
		decoys += 1
		return null

	func read_only_for(parameter: StringName) -> bool:
		decoys += 1
		return true

	func filter_enabled_for() -> bool:
		decoys += 1
		return true

	func kotlin_state() -> String:
		return "script=GdUnboundNode list=0 def=0 ro=0 hf=0 defs= ros= decoys=%d" % decoys


func _ready() -> void:
	var answered := _answered_cells()
	var negatives := _negative_cells()
	var refusals := _refusal_cells()
	var asked := _asked_cells()
	print("ANIMATION_NODE_VIRTUALS_RESULT failures=", failures, " ", answered, " ", negatives, " ", refusals, " ", asked)
	# Every rig this round builds is a child of this node or a RefCounted the cells handed to one, so closing the scene
	# before the ledger is read is what makes the seven cleanup cells mean something here — the scripted nodes reach the
	# hub as children of a blend tree, and `finish()` frees them through the tree they hang on.
	preload("res://scene/probe_result.gd").finish(get_tree(), "animation_node_virtuals_probe", failures)


# ---- the answered twins ------------------------------------------------------------------------------------------------
func _answered_cells() -> String:
	var kt = _kotlin_node(0)
	var gd = _gd_node(0)
	var observed_gd := _observe(_rig(gd, true), gd, true)
	var observed_kt := _observe(_rig(kt, true), kt, true)
	_check(observed_gd == observed_kt, "channel_answered",
		"the hub saw two different AnimationNode answers: gd=[%s] kt=[%s]" % [observed_gd, observed_kt])
	_check(_token(observed_gd, "listed=") == ",".join(_want_names()), "listed_names",
		"the hub listed [%s], expected [%s]" % [_token(observed_gd, "listed="), _want_names()])
	_check(_token(observed_gd, "types=") == ",".join(_want_types()), "listed_types",
		"the records' `type` did not survive PropertyInfo::from_dict: [%s]" % _token(observed_gd, "types="))
	_check(_token(observed_gd, "classes=") == ",".join(_want_classes()), "listed_classes",
		"`class_name` was not echoed for the object parameter: [%s]" % _token(observed_gd, "classes="))
	_check(_token(observed_gd, "hints=") == ",".join(_want_hints()), "listed_hints",
		"`hint`/`hint_string` were not echoed: [%s]" % _token(observed_gd, "hints="))
	_check(_token(observed_gd, "defaults=") == ";".join(_want_defaults()), "defaults",
		"_get_parameter_default_value answered [%s], expected [%s]"
			% [_token(observed_gd, "defaults="), _want_defaults()])
	_check(_token(observed_gd, "written=") == _want_written(true), "written_inside",
		"a write inside the tree moved the wrong parameters: [%s]" % _token(observed_gd, "written="))
	_check(_token(observed_gd, "filter=") == "1_1", "filter_answered",
		"_has_filter() == true did not keep filter_enabled/filters usable: %s" % observed_gd)

	# The same six records on a hub that is not inside the scene: `_set`'s guard is `is_inside_tree() && read_only`
	# (:1072-1074), so every write — the script-read-only ones included — is accepted.
	var kt1 = _kotlin_node(0)
	var outside := _rig(kt1, false)
	var observed_outside := _observe(outside, kt1, true)
	outside.free()
	_check(_token(observed_outside, "written=") == _want_written(false), "written_outside",
		"a write outside the tree was still refused: [%s]" % _token(observed_outside, "written="))

	# Mode 1 answers `_has_filter()` false, and must look exactly like the answered twin apart from the filter cell.
	var gd1 = _gd_node(1)
	var kt2 = _kotlin_node(1)
	var observed_false := _observe(_rig(gd1, true), gd1, true)
	var observed_false_kt := _observe(_rig(kt2, true), kt2, true)
	_check(_token(observed_false, "filter=") == "0_0", "filter_false",
		"_has_filter() == false did not zero the usage of filter_enabled/filters: %s" % observed_false)
	_check(observed_false == observed_false_kt, "channel_filter_false",
		"the two languages answered _has_filter() differently: [%s] vs [%s]" % [observed_false, observed_false_kt])
	_check(observed_false != observed_gd, "filter_visible",
		"answering _has_filter() false changed nothing observable: %s" % observed_false)
	return "answered=" + observed_gd


# ---- the unbound twins -------------------------------------------------------------------------------------------------
func _negative_cells() -> String:
	var gd = GdUnboundNode.new()
	var kt = _kotlin_node(0, "res://scripts/kotlin_custom_animation_node_unbound.kt")
	var observed_gd := _observe(_rig(gd, true), gd, true)
	var observed_kt := _observe(_rig(kt, true), kt, true)
	_check(observed_gd == observed_kt, "channel_unbound",
		"a Kotlin script that answers nothing is not the same engine as a GDScript one that answers nothing: %s vs %s"
			% [observed_gd, observed_kt])
	_check(_token(observed_gd, "listed=") == ",".join(TIMING), "unbound_listed",
		"nothing was answered, so only the engine's own three timing parameters may be listed: %s" % observed_gd)
	_check(_token(observed_gd, "defaults=") == ";".join(["f0.0", "f0.0", "f0.0"]), "unbound_defaults",
		"animation_tree.cpp:61-63 gives the timing trio 0.0 without asking a script: %s" % observed_gd)
	_check(_token(observed_gd, "written=") == "-;-;-;-;-;f0.0", "unbound_written",
		"an unbound hub must refuse every write: the five script paths do not exist and the timing trio is the "
			+ "engine's own read-only: %s" % observed_gd)
	_check(_token(observed_gd, "filter=") == "0_0", "unbound_filter",
		"the decoy virtuals answer true under other names; routing is by name, so filter_enabled/filters stay dead: %s"
			% observed_gd)
	# The state tails are the second half of the name-routing proof: the four answered virtuals never ran on either
	# channel, and the three decoys were never reached from the engine either.
	var state_gd := _tail(str(gd.call("kotlin_state")))
	var state_kt := _tail(str(kt.call("kotlin_state")))
	state_kt = state_kt.replace("ros=decoys=", "ros= decoys=")
	_check(state_gd == state_kt, "unbound_state", "[%s] vs [%s]" % [state_gd, state_kt])
	_check(state_kt == "list=0 def=0 ro=0 hf=0 defs= ros= decoys=0", "unbound_decoys",
		"the hub called something on the unbound twin: %s" % state_kt)
	return "unbound=" + observed_gd


# ---- the refusal half --------------------------------------------------------------------------------------------------
# Each refusal mode exercises a malformed parameter list. Kotlin: the whole answer is dropped,
# counted twice in the ledger (once per ask, and one rebuild asks twice), answered to the engine as an invalid call, and
# the hub is left with the engine's own three
# records — while the user's method *did* run. GDScript has no writer, so its hub carries the bad record; mode 5 is
# Kotlin-only for the reason in the header.
func _refusal_cells() -> String:
	var parts := []
	for mode in [2, 3, 4, 6, 7, 8]:
		var kt = _kotlin_node(mode)
		var gd = _gd_node(mode)
		var before := _probe()
		var kotlin_tree := _rig(kt, true)
		var observed_kt := _observe(kotlin_tree, kt, true)
		var after := _probe()
		var gd_tree := _rig(gd, true)
		var observed_gd := _observe(gd_tree, gd, true)
		var only_timing := _token(observed_kt, "listed=") == ",".join(TIMING)
		# One rebuild asks a reached node for its list twice — once in the sweep that keys the paths (:840) and once in
		# `_update_properties`' instance loop that binds the slots (:903) — so the answer is built, and refused, twice.
		_check(only_timing and _delta(before, after, "container_fail=") == 2, "refused_%d" % mode,
			"mode %d did not refuse the whole answer: %s delta=%d"
				% [mode, observed_kt, _delta(before, after, "container_fail=")])
		# Building the rejected answer cannot fail argument conversion or routing. The surrounding property-list
		# observation reaches the inherited Object method through script fallback before Godot handles it natively.
		var fallback_misses := _method_misses(after, "get_property_list") - _method_misses(before, "get_property_list")
		for key in ["err_invalid_argument=", "err_invalid_method=", "dispatch_error="]:
			var expected := 0 if key == "err_invalid_argument=" else fallback_misses
			_check(_delta(before, after, key) == expected, "refused_%d_dispatch_%s" % [mode, key.trim_suffix("=")],
				"unexpected dispatch delta for %s: want %d, got %d" % [key, expected, _delta(before, after, key)])
		_check(_value(_tail(str(kt.call("kotlin_state"))), "list=") == 2, "refused_%d_ran" % mode,
			"the refusal is at the answer boundary, so the user's method still ran, twice per rebuild: %s"
				% _tail(str(kt.call("kotlin_state"))))
		# The bad record is appended to the script's own array, so the hub lists it after the answered names and before
		# the three the engine appends (:54-56) — not at the end of the list.
		var want_gd := ",".join(_want_script_names() + [REFUSAL_EXTRA[mode]] + TIMING)
		_check(_token(observed_gd, "listed=") == want_gd, "refused_%d_gdscript" % mode,
			"GDScript has no writer to refuse it, so its hub must carry the bad record: got [%s] want [%s]"
				% [_token(observed_gd, "listed="), want_gd])
		if mode >= 6:
			var timing_path: String = PREFIX + REFUSAL_EXTRA[mode]
			var kotlin_rows := _parameter_descriptors(kotlin_tree, timing_path)
			var gd_rows := _parameter_descriptors(gd_tree, timing_path)
			var default: Variant = kotlin_tree.get(timing_path)
			_check(kotlin_rows == [[TYPE_FLOAT, true]] and typeof(default) == TYPE_FLOAT and default == 0.0,
				"refused_%d_timing_fallback" % mode, "expected one read-only Float descriptor and 0.0: %s" % [kotlin_rows])
			_check(gd_rows == [[TYPE_INT, false], [TYPE_FLOAT, true]],
				"refused_%d_gdscript_timing_collision" % mode, "stock hub appended conflicting descriptors: %s" % [gd_rows])
		parts.push_back("m%d=%s" % [mode, _token(observed_kt, "listed=")])
	# Mode 5: `type` out of range, and the reason the refusal exists at all.
	var wide = _kotlin_node(5)
	var before_wide := _probe()
	var observed_wide := _observe(_rig(wide, true), wide, true)
	var after_wide := _probe()
	_check(_token(observed_wide, "listed=") == ",".join(TIMING)
		and _delta(before_wide, after_wide, "container_fail=") == 2, "refused_5_type",
		"an out-of-range `type` has to be refused before a Variant is built: %s delta=%d"
			% [observed_wide, _delta(before_wide, after_wide, "container_fail=")])
	parts.push_back("m5=%s" % _token(observed_wide, "listed="))
	return "refused=" + " ".join(parts)


func _parameter_descriptors(tree: AnimationTree, property_path: String) -> Array:
	var results := []
	for info in tree.get_property_list():
		if info["name"] == property_path:
			results.push_back([info["type"], (info["usage"] & PROPERTY_USAGE_READ_ONLY) != 0])
	return results


# ---- the asked-name asymmetry, in both channels ------------------------------------------------------------------------
# `defs=` holds the four script-named parameters whose defaults the hub actually asked about; `ros=` holds all eight
# names the hub walked in list order. The two sets differ by exactly `observer` (answered before the virtual, :64-66) and
# the timing trio (:61-63) — which is the whole difference between where the two virtuals sit in the engine's own code.
func _asked_cells() -> String:
	var kt = _kotlin_node(0)
	var gd = _gd_node(0)
	var listed_kt := _token(_observe(_rig(kt, true), kt, false), "listed=")
	var listed_gd := _token(_observe(_rig(gd, true), gd, false), "listed=")
	_check(listed_kt == listed_gd, "asked_channel", "[%s] vs [%s]" % [listed_kt, listed_gd])
	var state_kt := _tail(str(kt.call("kotlin_state")))
	var state_gd := _tail(str(gd.call("kotlin_state")))
	_check(state_kt == state_gd, "asked_state", "[%s] vs [%s]" % [state_kt, state_gd])
	_check(_token(state_kt, "defs=") == ";".join(_want_asked_default()), "asked_defaults",
		"_get_parameter_default_value was asked about [%s], expected [%s]"
			% [_token(state_kt, "defs="), _want_asked_default()])
	_check(_token(state_kt, "ros=") == ";".join(_want_names()), "asked_read_only",
		"_is_parameter_read_only is asked about every listed parameter, in listed order: %s" % state_kt)
	_check(_value(state_kt, "def=") == 4 and _value(state_kt, "ro=") == 8, "asked_counts",
		"one virtual is asked per default the hub does not already have, the other per parameter it lists: %s"
			% state_kt)
	_check(_value(state_kt, "list=") == 2, "asked_once",
		"the hub caches its map until something dirties it, so one rebuild asks for the list exactly twice: once in "
			+ "_update_properties_for_node (animation_tree.cpp:840) and once in _update_properties' instance loop (:903): "
			+ "%s" % state_kt)
	return "asked=%s" % state_kt


# ---- observation, in one place -----------------------------------------------------------------------------------------
# Everything a hub can tell about a node's parameter virtuals, rendered with tokens both languages print identically:
# names, engine type numbers, hint numbers and type-tagged scalars.
func _observe(tree: AnimationTree, node, writable: bool) -> String:
	var names := []
	var types := []
	var classes := []
	var hints := []
	var defaults := []
	for info in tree.get_property_list():
		var path := str(info["name"])
		if not path.begins_with(PREFIX):
			continue
		names.push_back(path.substr(PREFIX.length()))
		types.push_back(str(info["type"]))
		classes.push_back(str(info["class_name"]))
		hints.push_back("%d:%s" % [info["hint"], info["hint_string"]])
		defaults.push_back(_render(tree.get(path)))
	var written := []
	if writable:
		for row in WRITES:
			var value = AnimationNodeObserverOneShot.new() if row["value"] is String and row["value"] == "observer" else row["value"]
			tree.set(PREFIX + String(row["name"]), value)
			written.push_back(_render(tree.get(PREFIX + String(row["name"]))))
	return "listed=%s types=%s classes=%s hints=%s defaults=%s written=%s filter=%s" % [
		",".join(names), ",".join(types), ",".join(classes), ",".join(hints),
		";".join(defaults), ";".join(written), _filter_flags(node)]


# `_validate_property` (animation_tree.cpp:449-453) hides the two filter properties by zeroing their *usage*, which
# `get_property_list()` still reports as an entry — so visibility is read from the usage bits, not from presence.
func _filter_flags(node) -> String:
	var enabled := 0
	var filters := 0
	for info in node.get_property_list():
		match str(info["name"]):
			"filter_enabled":
				enabled = 1 if int(info["usage"]) != 0 else 0
			"filters":
				filters = 1 if int(info["usage"]) != 0 else 0
	return "%d_%d" % [enabled, filters]


# The rig the hub needs: `AnimationNode : Resource` and `AnimationRootNode : AnimationNode`
# (scene/animation/animation_tree.h:66, :256), so a script node can only reach the parameter walk as a *child* of a
# root node — a blend tree whose `output` is wired, hung on an AnimationTree.
func _rig(node, inside_scene: bool) -> AnimationTree:
	var blend := AnimationNodeBlendTree.new()
	blend.add_node(&"custom", node)
	blend.connect_node(&"output", 0, &"custom")
	var tree := AnimationTree.new()
	tree.callback_mode_process = AnimationMixer.ANIMATION_CALLBACK_MODE_PROCESS_MANUAL
	tree.tree_root = blend
	if inside_scene:
		add_child(tree)
	return tree


func _kotlin_node(mode: int, path := "res://scripts/kotlin_custom_animation_node.kt"):
	var node = _scripted(path)
	# The unbound twin deliberately has no `kotlin_mode`: it answers nothing under the hub's names, so it has no modes.
	if node.has_method("kotlin_mode"):
		node.call("kotlin_mode", mode)
	return node


func _gd_node(mode: int):
	var node = GdCustomNode.new()
	node.setup(ROWS, mode)
	return node


func _scripted(path: String):
	var script = load(path)
	_check(script != null, "setup", "%s did not load" % path)
	return _attach(script)


# The `AnimationNode.new()` + `set_script` shape is the one the P5-346a audio driver already proved for a scripted
# Resource: the script's native base is AnimationNode, so the hub sees an AnimationNode with a script on it.
func _attach(script):
	var node := AnimationNode.new()
	node.set_script(script)
	return node


# ---- expectations, derived from ROWS -----------------------------------------------------------------------------------
func _want_script_names() -> Array:
	var names := []
	for row in ROWS:
		names.push_back(row["name"])
	return names


func _want_names() -> Array:
	return _want_script_names() + TIMING


func _want_types() -> Array:
	var types := []
	for row in ROWS:
		types.push_back(str(row["type"]))
	return types + [str(TYPE_FLOAT), str(TYPE_FLOAT), str(TYPE_FLOAT)]


func _want_classes() -> Array:
	var classes := []
	for row in ROWS:
		classes.push_back(row["class"])
	return classes + ["", "", ""]


func _want_hints() -> Array:
	var hints := []
	for row in ROWS:
		hints.push_back("%d:%s" % [row["hint"], row["hint_string"]])
	return hints + ["%d:" % PROPERTY_HINT_NONE, "%d:" % PROPERTY_HINT_NONE, "%d:" % PROPERTY_HINT_NONE]


func _want_defaults() -> Array:
	var defaults := []
	for row in ROWS:
		# An unasked row keeps the engine's own answer: `observer` holds the empty Ref from :64-66, which renders like
		# a nil — the same token as `missing`, whose nil came out of the script instead.
		defaults.push_back(_render(row["default"] if row["asked"] else null))
	return defaults + ["f0.0", "f0.0", "f0.0"]


func _want_written(inside_scene: bool) -> String:
	var parts := []
	for row in WRITES:
		parts.push_back(row["inside"] if inside_scene else row["outside"])
	return ";".join(parts)


func _want_asked_default() -> Array:
	var names := []
	for row in ROWS:
		if row["asked"]:
			names.push_back(row["name"])
	return names


# ---- helpers -----------------------------------------------------------------------------------------------------------
# INT/STRING/FLOAT/NIL are printed type-tagged so that a `7` answered as an Int cannot pass for a `7` stored as a Float,
# and so both channels render the same Variant the same way.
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
	# Whole-token match, key including the '=': "ro=" must not answer a query for "ros=".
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


# Drop the leading `script=<class>` token: the two channels are allowed to name themselves differently.
func _tail(state: String) -> String:
	var index := state.find(" ")
	return "" if index < 0 else state.substr(index + 1)


func _check(passed: bool, label: String, detail := "") -> void:
	if passed:
		return
	failures += 1
	print("ANIMATION_NODE_FAILURE %s %s" % [label, detail])
