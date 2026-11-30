extends SceneTree


func _initialize() -> void:
	_check.call_deferred()


func _check() -> void:
	var script := load("res://scripts/kotlin_rendering_integer_widths.kt") as Script
	var fixture := script.new() as Resource if script and script.can_instantiate() else null
	if fixture == null:
		print("RENDERING_INTEGER_WIDTHS fixture=false")
		quit(1)
		return
	var parent := Node.new()
	var canvas := Node2D.new()
	var camera := Camera3D.new()
	var visual := MeshInstance3D.new()
	var light2 := PointLight2D.new()
	var light3 := OmniLight3D.new()
	var viewport := SubViewport.new()
	viewport.render_target_update_mode = SubViewport.UPDATE_DISABLED
	var nodes: Array[Node] = [canvas, camera, visual, light2, light3, viewport]
	var ids: Array[int] = []
	for node in nodes:
		parent.add_child(node)
		ids.append(node.get_instance_id())
	root.add_child(parent)
	var exact: bool = fixture.call("rendering_integer_widths", canvas, camera, visual, light2, light3, viewport)
	parent.free()
	var released := ids.all(func(id: int) -> bool: return not is_instance_id_valid(id))
	print("RENDERING_INTEGER_WIDTHS exact_and_refused=", exact, " released=", released)
	quit(0 if exact and released else 1)
