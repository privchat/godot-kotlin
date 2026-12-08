extends Node

const VIRTUAL := "_get_child_by_name"
const SCRIPT := "res://scripts/kotlin_animation_node_walk.kt"
const ARITY := "res://scripts/kotlin_animation_node_walk_arity.kt"
const NAMELESS := "res://scripts/kotlin_animation_node_walk_nameless.kt"
# The two intermediates of `Walk/branch/leaf`, which is the path every cell above drives. P5-347d's shadowed-host
# cells have longer intermediates and pass their own keys, so the table is per-cell: `WalkTree` only answers what the
# cell names, and a cell that wants the engine to reach `ERR_FAIL_COND(playback.is_null())`
# (animation_node_state_machine.cpp:417) simply leaves the key out — which is what
# scene/animation_node_walk_host_probe.gd does, not this scene.
const ROOT_STUBS := ["parameters/Walk/playback", "parameters/Walk/branch/playback"]

var failures := 0


class WalkTree extends AnimationTree:
	# StateMachinePlayback asks for playback at every intermediate path after validating it. The
	# custom AnimationRootNode is not a StateMachine, so supply that fixture property without changing
	# its child table. It is used only for queuing _start_main, never for playing the custom nodes. The script instance
	# is consulted before the engine's own property lookup (core/object/object.cpp:274-281 vs :292/:334) and a null
	# `Variant` from `_get` counts as "not handled" (modules/gdscript/gdscript.cpp:1695-1708, the `!= Variant::NIL`
	# test at :1703), so `tree.get("parameters/playback")` still returns the live root playback while a stubbed key
	# returns this Ref.
	var intermediate := {}

	func _get(property: StringName) -> Variant:
		return intermediate.get(property)


class GdWalk extends AnimationRootNode:
	var answers: Dictionary = {}
	var names: PackedStringArray = []

	func _get_child_by_name(child_name: StringName) -> AnimationNode:
		names.append("'%s'" % child_name)
		return answers.get(child_name)

	func _process(_time: float, _seek: bool, _external: bool, _test_only: bool) -> float:
		return 0.0

	func kotlin_by_name_state() -> String:
		return "names=%s" % ";".join(names)


func _ready() -> void:
	var doomed := AnimationNode.new()
	var dead_id := doomed.get_instance_id()
	doomed = null
	_check(instance_from_id(dead_id) == null, "dead id setup")

	_positive(true)
	_positive(false)
	_bounded_answers(dead_id)
	_refused(NAMELESS, false)
	_refused(ARITY, true)
	_misroute()
	_blend_host()
	_blend_space(true)
	_blend_space(false)
	_grouped(true)
	_grouped(false)

	print("ANIMATION_NODE_WALK_RESULT failures=", failures)
	preload("res://scene/probe_result.gd").finish(get_tree(), "animation_node_walk_probe", failures)


func _positive(use_kotlin: bool) -> void:
	var label := "Kotlin" if use_kotlin else "GDScript"
	var walk: AnimationNode
	var branch: AnimationNode
	if use_kotlin:
		walk = _scripted(SCRIPT)
		branch = _scripted(SCRIPT)
		if walk == null or branch == null:
			return
		walk.call("kotlin_answers", {"branch": branch.get_instance_id()})
	else:
		walk = GdWalk.new()
		branch = GdWalk.new()
		(walk as GdWalk).answers[&"branch"] = branch

	var refs := branch.get_reference_count()
	var initial_misses := _miss()
	_drive(walk, &"Walk/branch/leaf")
	# _validate_path walks the complete path. _start_children walks Walk and Walk/branch
	# again. Thus the last hop is asked once on the object returned from the second hop.
	var path := _token(str(walk.call("kotlin_by_name_state")), "names=")
	var leaf := _token(str(branch.call("kotlin_by_name_state")), "names=")
	_check(path == "'branch';'branch'" and leaf == "'leaf'", "%s walked %s -> %s" % [label, path, leaf])
	_check(branch.get_reference_count() == refs, "%s branch reference count restored" % label)
	_check(_miss() == initial_misses, "%s dispatched the requested name" % label)
	print("ANIMATION_NODE_WALK_CHAIN channel=", label, " root=", path, " child=", leaf)


func _bounded_answers(dead_id: int) -> void:
	# Successful dispatch with null or an unusable id leaves the last hop untouched.
	for mode in ["null", "absent", "zero", "dead", "wrong-class", "self"]:
		var walk := _scripted(SCRIPT)
		if walk == null:
			return
		match mode:
			"null":
				walk.call("kotlin_answers", {"branch": walk.get_instance_id()})
				walk.call("kotlin_answer_mode", 1)
			"zero":
				walk.call("kotlin_answers", {"branch": 0})
			"dead":
				walk.call("kotlin_answers", {"branch": dead_id})
			"wrong-class":
				walk.call("kotlin_answers", {"branch": get_instance_id()})
			"self":
				walk.call("kotlin_answer_mode", 3)
		var before := _miss()
		_drive(walk, &"Walk/branch/leaf")
		var actual := _token(str(walk.call("kotlin_by_name_state")), "names=")
		var expected := "'branch';'leaf';'branch'" if mode == "self" else "'branch';'branch'"
		_check(actual == expected, "%s expected %s, got %s" % [mode, expected, actual])
		_check(_miss() == before, "%s remained a method hit" % mode)


func _refused(path: String, wrong_arity: bool) -> void:
	var walk := _scripted(path)
	if walk == null:
		return
	var before := _probe()
	_drive(walk, &"Walk/branch/leaf")
	var after := _probe()
	var state := str(walk.call("kotlin_by_name_state"))
	_check(_token(state, "bnw=") == "0" and _token(state, "names=").is_empty(), path + " body not called")
	if wrong_arity:
		_check(_miss_at(after) == _miss_at(before), "arity refusal was not a name miss")
		_check(int(_token(after, "err_too_many=")) - int(_token(before, "err_too_many=")) == 2,
			"engine supplied one argument twice")
	else:
		_check(_miss_at(after) - _miss_at(before) == 2, "engine looked for the underscore spelling twice")
		_check(_token(state, "decoys=") == "0", "engine ignored the decoy")
		_check(walk.call("get_child_by_name", &"branch") == walk, "decoy remains callable by its exact spelling")


func _misroute() -> void:
	# Mode 2 answers the table's first entry whatever the asked name was, which is the only cell that shows the answer
	# is consumed as the *receiver* of the next hop rather than as a non-null check:
	# `AnimationNode::find_node_by_path` (scene/animation/animation_tree.cpp:461-471) loops `ret =
	# ret->get_child_by_name(split[i])` (:465) and stops at the first null (:466-468), so the name it asked next comes
	# from where the answer *points*. `Walk/other/leaf` therefore asks this node 'other' twice (once from
	# `_validate_path`'s hop 2, animation_node_state_machine.cpp:535, once from `_start_children`'s prefix at :412) and
	# the misrouted object once with the name the request actually carries at that level, 'leaf'.
	var walk := _scripted(SCRIPT)
	var branch := _scripted(SCRIPT)
	if walk == null or branch == null:
		return
	walk.call("kotlin_answer_mode", 2)
	walk.call("kotlin_answers", {"branch": branch.get_instance_id()})
	var before := _miss()
	_drive(walk, &"Walk/other/leaf", ["parameters/Walk/playback", "parameters/Walk/other/playback"])
	var hops := _token(str(walk.call("kotlin_by_name_state")), "names=")
	var landed := _token(str(branch.call("kotlin_by_name_state")), "names=")
	_check(hops == "'other';'other'", "misroute asked %s" % hops)
	_check(landed == "'leaf'", "misroute handed hop 2 to the answered object, which saw %s" % landed)
	_check(_miss() == before, "misroute stayed a method hit")
	print("ANIMATION_NODE_WALK_CELL misroute mode=2 asked=", hops, " landed=", landed)


# The three C++ classes below replace `get_child_by_name` with a lookup of their own that never chains to the virtual:
# `AnimationNodeBlendTree` (animation_blend_tree.cpp:1780-1782 → `get_node`), `AnimationNodeBlendSpace1D` (:57-63 →
# `find_blend_point_by_name`) and `AnimationNodeBlendSpace2D` (animation_blend_space_2d.cpp:838-843);
# `AnimationNodeStateMachine` does the same at animation_node_state_machine.cpp:1666-1668. A scripted node hanging
# under one of them is asked only for the component that follows *it* in the request, so the ask sequence stops
# being the path sequence: the two cells below both ask once where the bare-fixture `_positive` cell asks twice, and
# the intermediates named by `_start_children`'s prefixes are each answered in C++ (a blend tree or a point), so no
# further ask happens there. Nothing here prints: the point names exist, `output` exists, and no host is asked a name
# it lacks — which matters, because `AnimationNodeBlendTree::get_node` answers a miss with `ERR_FAIL_NULL_V` (:1570)
# and `AnimationNodeStateMachine::get_node` with `ERR_FAIL_COND_V_EDMSG` (:1375), both engine lines.
func _blend_host() -> void:
	var asked := _scripted(SCRIPT)
	if asked == null:
		return
	var host := AnimationNodeBlendTree.new()
	# `_initialize_node_tree` (:1978-1985) puts an `AnimationNodeOutput` named "output" in every fresh blend tree,
	# `add_node` refuses that name (:1552), and `_process` reads `nodes["output"]` with an unguarded HashMap
	# subscript (:1742): a processed blend tree always has one, so the scripted node must be reachable from it.
	host.add_node(&"branch", asked)
	host.connect_node(&"output", 0, &"branch")
	var before := _miss()
	_drive(host, &"Walk/branch/leaf", ROOT_STUBS)
	var state := str(asked.call("kotlin_by_name_state"))
	var names := _token(state, "names=")
	_check(names == "'leaf'", "blend tree host asked %s" % names)
	_check(int(_token(state, "proc")) > 0, "blend tree blended the scripted node")
	_check(_miss() == before, "blend tree host dispatched the requested name")
	print("ANIMATION_NODE_WALK_CELL blend host=BlendTree names=", names)


func _blend_space(two_d: bool) -> void:
	var label := "1D" if two_d else "2D"
	var asked := _scripted(SCRIPT)
	if asked == null:
		return
	# A blend space point holds a `Ref<AnimationRootNode>` (animation_blend_space_1d.h:62), so the scripted node sits
	# one level below it inside a blend tree and the request names the point: `Walk/p0/branch/leaf`. The point is
	# named because `get_child_by_name` resolves it through `find_blend_point_by_name` and returns an empty `Ref`
	# for an unknown one (animation_blend_space_1d.cpp:57-63, animation_blend_space_2d.cpp:838-843), and because
	# `add_blend_point` takes the deprecated unnamed path with a `WARN_PRINT_ED` when the name is empty (:169, :75).
	# The space has to be a real state of the machine rather than a bare answer: its `blend_position`/`closest`
	# parameters (:37-42, :39-44) are what bind the instance slots that `_process` reads through
	# `*parameter_ptrs_by_slot[SLOT_CLOSEST]` (animation_tree.h:383-388, used at :456 and :629), and an unbound slot
	# is a null dereference, not a refusal.
	var inner := AnimationNodeBlendTree.new()
	inner.add_node(&"branch", asked)
	inner.connect_node(&"output", 0, &"branch")
	var stubs := ["parameters/Walk/playback", "parameters/Walk/p0/playback", "parameters/Walk/p0/branch/playback"]
	var before := _miss()
	if two_d:
		var space := AnimationNodeBlendSpace2D.new()
		space.add_blend_point(inner, Vector2.ONE, -1, &"p0")
		_drive(space, &"Walk/p0/branch/leaf", stubs)
	else:
		var space := AnimationNodeBlendSpace1D.new()
		space.add_blend_point(inner, 0.0, -1, &"p0")
		_drive(space, &"Walk/p0/branch/leaf", stubs)
	var state := str(asked.call("kotlin_by_name_state"))
	var names := _token(state, "names=")
	_check(names == "'leaf'", "blend space %s asked %s" % [label, names])
	_check(_miss() == before, "blend space %s dispatched the requested name" % label)
	if two_d:
		# With one point there is no triangle to blend inside: `_process` (:609) asks `_update_triangles`, which
		# returns at :497 for `blend_points_used < 3`, and the `triangles.is_empty()` guard at :649 leaves before any
		# input is blended. So the scripted node is walked through but never processed.
		_check(int(_token(state, "proc")) == 0, "blend space 2D skipped blending with no triangle")
	else:
		# `blend_points_used == 1` takes the single-point fast path (:448-452), which blends the point's node, so the
		# scripted node is processed as well as walked through.
		_check(int(_token(state, "proc")) > 0, "blend space 1D blended its only point")
	print("ANIMATION_NODE_WALK_CELL space", label, " names=", names, " proc=", _token(state, "proc"))


func _grouped(rewrite: bool) -> void:
	# The one answer shape that changes the request: `_validate_path` (animation_node_state_machine.cpp:530-545)
	# re-runs `find_node_by_path` for every GROUPED machine the walk lands on, appending the state its Start
	# transitions to (:537-539, then re-walking at :543) and asking the levels it passed again — so the scripted node
	# answers 'branch' three times for a two-component request (twice here, once more from `_start_children`'s :412
	# prefix), and because the answer is GROUPED the `Root/Nested ... can't have path` refusals at :414 and :446 stay
	# silent. Without the Start transition the loop breaks at :541, the request stands as asked, and the node answers
	# once.
	var walk := _scripted(SCRIPT)
	if walk == null:
		return
	var group := AnimationNodeStateMachine.new()
	group.state_machine_type = AnimationNodeStateMachine.STATE_MACHINE_TYPE_GROUPED
	# `State::node` is a `Ref<AnimationRootNode>` (animation_node_state_machine.h:125) even though `add_node` takes a
	# `Ref<AnimationNode>` (:173), and the assignment goes through `Ref::operator=(Ref<Other>)` → `Object::cast_to`
	# (core/object/ref_counted.h:147-150), so an `AnimationNode.new()` would be stored as a null state and the second
	# rewrite hop would find nothing to name.
	var leaf := AnimationRootNode.new()
	group.add_node(&"leaf", leaf)
	var asks := 1
	if rewrite:
		group.add_transition(&"Start", &"leaf", AnimationNodeStateMachineTransition.new())
		asks = 3
	walk.call("kotlin_answers", {"branch": group.get_instance_id()})
	var parts: PackedStringArray = []
	for i in asks:
		parts.append("'branch'")
	var expected := ";".join(parts)
	var before := _miss()
	_drive(walk, &"Walk/branch", ROOT_STUBS)
	var names := _token(str(walk.call("kotlin_by_name_state")), "names=")
	_check(names == expected, "%s rewrite asked %s, expected %s" % ["grouped" if rewrite else "startless", names, expected])
	_check(_miss() == before, "grouped answer stayed a method hit")
	print("ANIMATION_NODE_WALK_CELL grouped rewrite=", rewrite, " names=", names)


func _scripted(path: String) -> AnimationNode:
	var script := load(path) as Script
	if script == null:
		_check(false, "could not load " + path)
		return null
	# StateMachine stores Ref<AnimationRootNode>; using bare AnimationNode leaves a null slot.
	var result := AnimationRootNode.new()
	result.set_script(script)
	if not result.has_method(&"kotlin_by_name_state"):
		_check(false, "could not attach " + path)
		return null
	return result


func _drive(root: AnimationNode, path: StringName, stubs: Array = ROOT_STUBS) -> void:
	var rig := Node.new()
	add_child(rig)
	var player := AnimationPlayer.new()
	player.name = "Player"
	player.callback_mode_process = AnimationMixer.ANIMATION_CALLBACK_MODE_PROCESS_MANUAL
	rig.add_child(player)
	var library := AnimationLibrary.new()
	var animation := Animation.new()
	var track := animation.add_track(Animation.TYPE_VALUE)
	var target := Node2D.new()
	target.name = "Target"
	rig.add_child(target)
	animation.track_set_path(track, NodePath("Target:position"))
	animation.track_insert_key(track, 0.0, Vector2.ZERO)
	library.add_animation(&"fixture", animation)
	player.add_animation_library(&"", library)

	var machine := AnimationNodeStateMachine.new()
	machine.add_node(&"Walk", root)
	if machine.get_node(&"Walk") != root:
		_check(false, "state machine did not retain walk resource")
		rig.free()
		return
	var tree := WalkTree.new()
	tree.active = false
	tree.callback_mode_process = AnimationMixer.ANIMATION_CALLBACK_MODE_PROCESS_MANUAL
	# One live playback per intermediate the cell named, so `_start_children` queues `_start_main` on each of them
	# and stops nowhere: the asks the cell counts are the walks at :412 and :535, not a refusal.
	for key in stubs:
		tree.intermediate[StringName(key)] = AnimationNodeStateMachinePlayback.new()
	tree.tree_root = machine
	tree.anim_player = NodePath("../Player")
	rig.add_child(tree)
	var playback := tree.get("parameters/playback") as AnimationNodeStateMachinePlayback
	if playback == null:
		_check(false, "root playback is available")
	else:
		tree.active = true
		# The first tick seeks to zero and consumes a pending start before validating its path.
		tree.advance(0.125)
		playback.start(path)
		tree.advance(0.125)
		_check(playback.get_current_node() == &"Walk", "engine started the probe state: %s" % playback.get_current_node())
		tree.active = false
	rig.free()


func _probe() -> String:
	return KotlinScript.new().probe_state()


func _miss() -> int:
	return _miss_at(_probe())


func _miss_at(state: String) -> int:
	for pair in _token(state, "miss_names=").split(","):
		if pair.begins_with(VIRTUAL + ":"):
			return int(pair.substr(VIRTUAL.length() + 1))
	return 0


func _token(state: String, key: String) -> String:
	for part in state.split(" "):
		if part.begins_with(key):
			return part.substr(key.length())
	return ""


func _check(condition: bool, detail: String) -> void:
	if not condition:
		failures += 1
		print("ANIMATION_NODE_WALK_FAIL ", detail)
