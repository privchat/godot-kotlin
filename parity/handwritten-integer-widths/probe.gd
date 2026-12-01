extends SceneTree


func _initialize() -> void:
	_check.call_deferred()


func _check() -> void:
	var script := load("res://scripts/kotlin_handwritten_integer_widths.kt") as Script
	var fixture := script.new() as Resource if script and script.can_instantiate() else null
	if fixture == null:
		print("HANDWRITTEN_INTEGER_WIDTHS fixture=false")
		quit(1)
		return
	var parent := Node2D.new()
	var front := Node2D.new()
	var regular := Node2D.new()
	var back := Node2D.new()
	front.name = "Front"
	regular.name = "Regular"
	back.name = "Back"
	parent.add_child(regular)
	parent.add_child(front, false, Node.INTERNAL_MODE_FRONT)
	parent.add_child(back, false, Node.INTERNAL_MODE_BACK)
	root.add_child(parent)
	var shape := BoxShape3D.new()
	var library := MeshLibrary.new()
	library.create_item(11)
	library.set_item_shapes(11, [shape, Transform3D(Basis.IDENTITY, Vector3(0.125, 0.25, 0.5))])
	var exact: bool = fixture.call("handwritten_integer_widths", parent, library, shape)
	var ids := [parent.get_instance_id(), front.get_instance_id(), regular.get_instance_id(), back.get_instance_id()]
	parent.free()
	var released := ids.all(func(id: int) -> bool: return not is_instance_id_valid(id))
	print("HANDWRITTEN_INTEGER_WIDTHS exact_and_refused=", exact, " released=", released)
	quit(0 if exact and released else 1)
