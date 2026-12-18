extends SceneTree

const FIXTURE := "res://scripts/kotlin_graph_drag_targets.kt"

func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var native := DisplayServer.get_name() != "headless"
	if native:
		if OS.get_environment("GODOT_KOTLIN_PASSIVE_POINTER") != "1" or OS.get_environment("GODOT_KOTLIN_PASSIVE_WINDOW") != "1":
			quit(1)
			return
	else:
		root.size = Vector2i(480, 260)
	var harness := preload("res://drag.gd").new()
	harness.root = root
	harness.output = OS.get_environment("GRAPH_STOCK_LOGS")
	var fixture := (load(FIXTURE) as Script).new() as Node
	root.add_child(fixture)
	var graph := GraphEdit.new()
	graph.size = Vector2(468, 250)
	graph.show_grid = false
	graph.minimap_enabled = false
	graph.show_menu = false
	root.add_child(graph)
	var source := harness._add_node(graph, "Source", Vector2(24, 55))
	var target := harness._add_node(graph, "Target", Vector2(340, 55))
	var guarded := native or "--guard" in OS.get_cmdline_user_args()
	var guard := preload("res://drag_guard.gd").new()
	if guarded:
		graph.add_child(guard)
	fixture.call("watch_drag", graph)
	await harness._settle()
	var start := source.position + source.get_output_port_position(0)
	var end := target.position + target.get_input_port_position(0)
	var passed := true
	for step in ["valid", "removed", "disabled", "replaced", "recovered", "reverse", "reverse_removed", "remount_disabled", "detach", "final"]:
		var reverse: bool = step in ["reverse", "reverse_removed"]
		if guarded and step == "remount_disabled":
			graph.remove_child(guard)
			graph.add_child(guard)
		await harness._begin(fixture, end if reverse else start, start if reverse else end)
		if not harness.output.is_empty():
			passed = harness._capture(step + "-snap.png") and passed
		match step:
			"detach":
				if guarded:
					graph.remove_child(guard)
					graph.add_child(guard)
			"removed":
				graph.remove_child(target)
			"reverse_removed":
				graph.remove_child(source)
			"disabled", "remount_disabled":
				target.set_slot(0, false, 1, Color.BLUE, true, 1, Color.BLUE)
			"replaced":
				source.free()
				source = harness._add_node(graph, "Source", Vector2(24, 55))
		if step != "remount_disabled":
			await harness._settle()
			if not harness.output.is_empty():
				passed = harness._capture(step + "-held.png") and passed
		harness._mouse(start if reverse else end, "release")
		if not harness.output.is_empty():
			await harness._settle()
			passed = harness._capture(step + "-end.png") and passed
		var events := PackedStringArray(fixture.call("events"))
		print("GRAPH_STOCK ", step, " ", ",".join(events))
		var expected := PackedStringArray(["start:Target:0:false" if reverse else "start:Source:0:true"])
		if not guarded or step in ["valid", "recovered", "reverse", "final"]:
			expected.append("connect:Source:0→Target:0")
		expected.append("end")
		passed = passed and events == expected
		if step == "removed":
			graph.add_child(target)
		elif step == "reverse_removed":
			graph.add_child(source)
		elif step in ["disabled", "remount_disabled"]:
			target.set_slot(0, true, 1, Color.BLUE, true, 1, Color.BLUE)
		await harness._settle()
	var ids := [guard.get_instance_id(), graph.get_instance_id(), fixture.get_instance_id()]
	guard.free()
	graph.free()
	fixture.free()
	await process_frame
	var released := ids.all(func(id): return not is_instance_id_valid(id))
	passed = passed and released
	print("GRAPH_STOCK passed=", passed)
	if native:
		print("GRAPH_STOCK_RESULT passed=", passed, " released=", released)
	quit(0 if passed else 1)
