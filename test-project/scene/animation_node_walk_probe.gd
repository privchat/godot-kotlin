extends Node

const VIRTUAL := "_get_child_by_name"
const SCRIPT := "res://scripts/kotlin_animation_node_walk.kt"
const ARITY := "res://scripts/kotlin_animation_node_walk_arity.kt"
const NAMELESS := "res://scripts/kotlin_animation_node_walk_nameless.kt"

var failures := 0


class WalkTree extends AnimationTree:
	# StateMachinePlayback asks for playback at every intermediate path after validating it. The
	# custom AnimationRootNode is not a StateMachine, so supply that fixture property without changing
	# its child table. It is used only for queuing _start_main, never for playing the custom nodes.
	var intermediate := {
		&"parameters/Walk/playback": AnimationNodeStateMachinePlayback.new(),
		&"parameters/Walk/branch/playback": AnimationNodeStateMachinePlayback.new(),
	}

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


func _drive(walk: AnimationNode, path: StringName) -> void:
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
	machine.add_node(&"Walk", walk)
	if machine.get_node(&"Walk") != walk:
		_check(false, "state machine did not retain walk resource")
		rig.free()
		return
	var tree := WalkTree.new()
	tree.active = false
	tree.callback_mode_process = AnimationMixer.ANIMATION_CALLBACK_MODE_PROCESS_MANUAL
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
