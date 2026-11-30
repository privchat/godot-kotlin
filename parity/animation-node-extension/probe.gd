extends SceneTree

const SOURCE := "res://scripts/kotlin_animation_extension.kt"


func _initialize() -> void:
	_probe.call_deferred()


func _mount(blend: AnimationNodeBlendTree) -> int:
	var script := load(SOURCE) as Script
	if script == null or not script.can_instantiate():
		return 0
	var extension := script.new() as AnimationNodeExtension
	if extension == null:
		return 0
	blend.add_node(&"custom", extension)
	blend.connect_node(&"output", 0, &"custom")
	return extension.get_instance_id()


func _inputs_survived(extension: AnimationNodeExtension) -> bool:
	var singles := PackedFloat32Array([-0.5, 0.125, 1.25])
	var doubles := PackedFloat64Array([-0.5, 0.125, 1.000000000000001])
	var observed32: Variant = extension.call("kotlin_echo_float32", singles)
	var observed64: Variant = extension.call("kotlin_echo_float64", doubles)
	return typeof(observed32) == TYPE_PACKED_FLOAT32_ARRAY and observed32 == singles \
		and typeof(observed64) == TYPE_PACKED_FLOAT64_ARRAY and observed64 == doubles


func _collect_wrappers() -> void:
	var fixture := "res://scripts/BuildProfileLifetime.cs"
	if ResourceLoader.exists(fixture):
		var helper := Node.new()
		helper.set_script(load(fixture))
		for _frame in range(3):
			helper.call("CollectWrappers")
			await process_frame
		helper.free()
	await process_frame


func _probe() -> void:
	var machine := AnimationNodeStateMachine.new()
	var blend := AnimationNodeBlendTree.new()
	var extension_id := _mount(blend)
	if extension_id == 0:
		print("ANIMATION_NODE_EXTENSION_RESULT failures=1")
		quit(1)
		return
	machine.add_node(&"playback", blend)
	var player := AnimationPlayer.new()
	root.add_child(player)
	var player_id := player.get_instance_id()
	var tree := AnimationTree.new()
	var tree_id := tree.get_instance_id()
	tree.callback_mode_process = AnimationMixer.ANIMATION_CALLBACK_MODE_PROCESS_MANUAL
	root.add_child(tree)
	tree.anim_player = tree.get_path_to(player)
	tree.tree_root = machine
	tree.active = true
	var playback: AnimationNodeStateMachinePlayback = tree.get("parameters/playback")
	playback.start(&"playback")
	tree.advance(0.125)
	tree.advance(0.125)
	var dispatched := str(blend.get_node(&"custom").call("kotlin_state")).ends_with("playback=true")
	var timing := playback.get_current_length() == 3.5 and playback.get_current_play_position() == 1.25
	var widths := _inputs_survived(blend.get_node(&"custom"))
	tree.active = false
	tree.tree_root = null
	blend.remove_node(&"custom")
	playback = null
	tree.free()
	player.free()
	await _collect_wrappers()
	var cleaned := not is_instance_id_valid(extension_id) and not is_instance_id_valid(tree_id) \
		and not is_instance_id_valid(player_id) and not blend.has_node(&"custom")
	var passed := dispatched and timing and widths and cleaned
	print("ANIMATION_NODE_EXTENSION_SHARED dispatched=", dispatched, " timing=", timing,
		" packed_widths=", widths, " cleanup=", cleaned)
	print("ANIMATION_NODE_EXTENSION_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)
