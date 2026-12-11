extends Node

# P5-347d (matrix 1.5) — the requests whose answer *is* a state machine, which is the only shape of
# `_get_child_by_name` (scene/animation/animation_tree.cpp:455-459, GDVIRTUAL1RC at animation_tree.h:194) that makes the
# engine refuse the request instead of merely failing to resolve it. Four engine classes replace `get_child_by_name`
# with a lookup of their own that never chains to the virtual, so an answer that is an `AnimationNodeStateMachine`
# arrives as one and is then *rejected* by the two child walkers of `AnimationNodeStateMachinePlayback`:
# `_start_children` (scene/animation/animation_node_state_machine.cpp:412-415) and `_travel_children` (:444-447) each
# call `find_node_by_path` on the request's growing prefix and, when the prefix resolves to a machine that is not
# GROUPED, print and abandon the request. This scene drives one arm of each pair plus the stub that moves the start
# arm's refusal from the null-playback line to the Root/Nested one, and the gate's `error_lines` is exactly that — 3.
#
# Which of the two refusals a cell reaches is decided by the prefix at issue, not by the answer:
#  * the first prefix is the request's own first component (`concatenated` at :409-411 starts at i = 1), so it resolves
#    to the node registered as that state. If that node is *scripted*, the `Ref<AnimationNodeStateMachine>` cast
#    (`Object::cast_to`, core/object/ref_counted.h:147-150) yields an invalid `Ref`, the Root/Nested branch is skipped,
#    and the refusal comes from the playback lookup on the next line instead — :417 for a start, :449 for a travel.
#    That is `start` and `travel`, which is why those two run on a plain `AnimationTree`: a scripted node whose
#    `_get_parameter_list` (animation_tree.h:186, read at animation_tree.cpp:857) says nothing contributes no
#    `parameters/Walk/playback`, so that lookup genuinely returns null.
#  * the second prefix is `<first>/<second>`, one hop *through* the scripted answer, and that is where the machine
#    appears. Reaching it needs the first prefix to survive its own playback lookup, which needs the stub — so
#    `start_stub` is the only cell that prints :414, and its ask sequence is one longer than `start`'s.
#
# The exclusions this scene does not attempt, with the reason:
#  * a *stubbed travel* over a scripted node reaches :454-455 with `anodesm` invalid, where
#    `playback->_start(p_process_state, anodesm.ptr())` at :455 hands a null machine to
#    `AnimationNodeStateMachinePlayback::_set_current`, whose first act is `p_state_machine->find_node_by_path(current)`
#    at :208 — a null dereference, not a refusal. The travel arm is therefore only driven unstubbed, where the request
#    dies at :449 before reaching that line.
#  * the GROUPED twins of these cells (the same two walks, answered with a GROUPED machine) print nothing at all and
#    are covered error-free by `_grouped` in scene/animation_node_walk_probe.gd.
#  * `_set_current`'s grouped-consistency block (:232-255, four `WARN_PRINT_ED` and two `ERR_PRINT_ED`) is
#    unreachable from here: `current` is the single component "Walk", the `Ref<AnimationNodeStateMachine>` read at :208
#    is invalid, and :209-213 returns after `_signal_state_change` before any of it runs. They are `_ED` variants, so
#    even a reachable one would not be a release-build line.

const SCRIPT := "res://scripts/kotlin_animation_node_walk.kt"
const VIRTUAL := "_get_child_by_name"
const LONG_PATH := &"Walk/branch/leaf"

var failures := 0


class StubTree extends AnimationTree:
	# The `WalkTree` trick from scene/animation_node_walk_probe.gd for one key. `Object::get`
	# (core/object/object.cpp:271-347) asks the script instance at :274-281 before the built-in getter (:292) and
	# before `_getv` (:334, where `AnimationTree::_get` answers), and `GDScriptInstance::get`
	# (modules/gdscript/gdscript.cpp:1632) reaches the script's own `_get` at :1695-1708 only after members, constants,
	# statics, signals, methods and subclasses miss — with :1703 requiring `ret.get_type() != Variant::NIL`, so a null
	# answer means "not handled" and the property keeps falling through. `parameters/Walk/playback` can therefore be
	# handed out without the scripted node's own parameter table admitting the machine behind it exists, while
	# `parameters/playback` still resolves to the live root playback.
	var intermediate := {}

	func _get(property: StringName) -> Variant:
		return intermediate.get(property)


func _ready() -> void:
	_nested("start")
	_nested("start_stub")
	_nested("travel")

	print("ANIMATION_NODE_WALK_HOST_RESULT failures=", failures)
	preload("res://scene/probe_result.gd").finish(get_tree(), "animation_node_walk_host_probe", failures)


func _nested(arm: String) -> void:
	var walk := _scripted()
	if walk == null:
		return
	var nested := AnimationNodeStateMachine.new()
	# NESTED, not GROUPED, is what the refusal tests: both child walkers compare against
	# `STATE_MACHINE_TYPE_GROUPED` (:413, :445) before printing, and a GROUPED answer takes the rewrite route instead.
	nested.state_machine_type = AnimationNodeStateMachine.STATE_MACHINE_TYPE_NESTED
	# Path validation visits the terminal state before the child walker reaches the host refusal.
	# Give validation a real leaf so the probe isolates the three intended refusal diagnostics.
	nested.add_node(&"leaf", AnimationNodeAnimation.new())
	walk.call("kotlin_answers", {"branch": nested.get_instance_id()})
	# Only the stubbed cell hands out a playback, and only for the first prefix: `Walk/branch` must stay absent so the
	# loop ends at the refusal rather than queueing another `_start_main`.
	var stubs: Array = ["parameters/Walk/playback"] if arm == "start_stub" else []
	var before := _miss()
	var rig := _rig(walk, stubs)
	if rig.is_empty():
		return
	var tree: AnimationTree = rig["tree"]
	var playback: AnimationNodeStateMachinePlayback = rig["playback"]
	# One idle tick before any request, as in the walk probe: the instance map is built and nothing is pending, so the
	# tick that follows is the one whose refusals are counted.
	tree.advance(0.125)
	if arm == "travel":
		# Park on the scripted state first. A one-component request asks nothing (hop 1 is
		# `AnimationNodeStateMachine::get_child_by_name`, answered in C++ at :1666-1668) and skips the child loop
		# entirely (:406), so the state becomes current with no engine line and no ask: that tick is not counted.
		playback.start(&"Walk")
		tree.advance(0.125)
		_check(playback.get_current_node() == &"Walk", "travel cell parked on %s" % playback.get_current_node())
		# `travel_request` is rewritten to the request's first component at :786-787, so `_make_travel_path` takes its
		# `current == travel` early return at :559-560 — `p_is_allow_transition_to_self` is forced false by the
		# 3-component path at :790, which makes that return `true` — and the arm that prints is `_travel_children` at
		# :793, which abandons the request at :449. Failing there, `can_travel` is false and the teleport branch's guard
		# at :806, `current != temp_travel_request || reset_request_on_teleport`, is false on both halves: the parked
		# node *is* `temp_travel_request`, and the flag is false because `travel()`'s second argument defaults to false
		# (:289) and every request tick clears it again (`process()` :717, `h:286`). So nothing is re-set and no second
		# line prints. One line for this cell.
		playback.travel(LONG_PATH)
	else:
		# Both start cells ask `_validate_path` (:767) to walk `Walk/branch/leaf` into the machine and then let
		# `_start_children` (:771) walk the prefixes; the request itself is left as its first component (:769), which
		# `states.has` accepts (:774), so the `ERR_FAIL_V_MSG("No such node: …")` at :778 stays silent too.
		playback.start(LONG_PATH)
	tree.advance(0.125)
	var names := _token(str(walk.call("kotlin_by_name_state")), "names=")
	# `start` and `travel` ask once — hop 2 of `_validate_path` (:535) — and `start_stub` twice, that ask plus hop 2 of
	# the second prefix's walk at :412. Hop 1 of every walk is the top machine's own `states` lookup, which never
	# reaches the script.
	var expected := "'branch';'branch'" if arm == "start_stub" else "'branch'"
	_check(names == expected, "%s asked %s, expected %s" % [arm, names, expected])
	_check(playback.get_current_node() == &"Walk", "%s stayed on the first component: %s" % [arm, playback.get_current_node()])
	_check(_miss() == before, "%s dispatched the requested name" % arm)
	print("ANIMATION_NODE_WALK_HOST_CELL arm=", arm, " names=", names, " current=", playback.get_current_node())
	tree.active = false
	rig["rig"].free()


func _scripted() -> AnimationNode:
	var script := load(SCRIPT) as Script
	if script == null:
		_check(false, "could not load " + SCRIPT)
		return null
	# `AnimationRootNode` because `State::node` is a `Ref<AnimationRootNode>`
	# (scene/animation/animation_node_state_machine.h:125) while `add_node`'s parameter is a `Ref<AnimationNode>`
	# (:173): a bare `AnimationNode` survives the call but is stored as null, and the walk would stop one level early.
	var result := AnimationRootNode.new()
	result.set_script(script)
	if not result.has_method(&"kotlin_by_name_state"):
		_check(false, "could not attach " + SCRIPT)
		return null
	return result


# The machine-over-player shape of scene/animation_node_walk_probe.gd. Returns an empty Dictionary (having freed the
# rig) when the rig itself is at fault.
func _rig(walk: AnimationNode, stubs: Array) -> Dictionary:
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
		return {}
	var tree: AnimationTree
	if stubs.is_empty():
		tree = AnimationTree.new()
	else:
		var stub := StubTree.new()
		for key in stubs:
			stub.intermediate[StringName(key)] = AnimationNodeStateMachinePlayback.new()
		tree = stub
	tree.active = false
	tree.callback_mode_process = AnimationMixer.ANIMATION_CALLBACK_MODE_PROCESS_MANUAL
	tree.tree_root = machine
	tree.anim_player = NodePath("../Player")
	rig.add_child(tree)
	var playback := tree.get("parameters/playback") as AnimationNodeStateMachinePlayback
	if playback == null:
		_check(false, "root playback is available")
		rig.free()
		return {}
	tree.active = true
	return {"rig": rig, "tree": tree, "playback": playback}


func _probe() -> String:
	return KotlinScript.new().probe_state()


func _miss() -> int:
	for pair in _token(_probe(), "miss_names=").split(","):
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
		print("ANIMATION_NODE_WALK_HOST_FAIL ", detail)
