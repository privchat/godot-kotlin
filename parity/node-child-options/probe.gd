extends SceneTree

func _initialize() -> void:
	_verify.call_deferred()

func _verify() -> void:
	var managed := OS.get_cmdline_user_args().has("--csharp")
	var path := "res://scripts/NodeChildOptionsReference.cs" if managed else "res://scripts/kotlin_node_child_options.kt"
	var script := load(path) as Script
	var fixture := script.new() as Resource if script != null and script.can_instantiate() else null
	if fixture == null:
		print("NODE_CHILD_OPTIONS_RESULT failures=1")
		quit(1)
		return

	var parent := Node2D.new()
	var front := Node2D.new()
	var original := Node2D.new()
	var duplicate := Node2D.new()
	var back := Node2D.new()
	front.name = "InternalFront"
	original.name = "Actor"
	duplicate.name = "Actor"
	back.name = "InternalBack"
	root.add_child(parent)

	var readback: bool = fixture.call("configure", parent, front, original, duplicate, back) == true
	var regular := parent.get_children() == [original, duplicate]
	var all := parent.get_children(true) == [front, original, duplicate, back]
	var readable := String(duplicate.name).begins_with("Actor") and duplicate.name != original.name
	var resolved := parent.get_node_or_null("InternalFront") == front and parent.get_node_or_null("InternalBack") == back
	var refused := true
	if not managed:
		var invalid := Node2D.new()
		refused = fixture.call("refuse_invalid", parent, invalid) == true
		invalid.free()
		print("NODE_CHILD_OPTIONS_NATIVE invalid_mode_refused=", refused)

	var ids := [front.get_instance_id(), original.get_instance_id(), duplicate.get_instance_id(), back.get_instance_id()]
	parent.free()
	var freed := ids.all(func(id): return not is_instance_id_valid(id))
	print("NODE_CHILD_OPTIONS_SHARED readback=", readback, " regular=", regular, " all=", all,
		" readable=", readable, " resolved=", resolved, " freed=", freed)
	var passed := readback and regular and all and readable and resolved and freed and refused
	print("NODE_CHILD_OPTIONS_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)
