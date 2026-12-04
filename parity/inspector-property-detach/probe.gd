@tool
extends EditorPlugin

func _enter_tree() -> void:
	verify.call_deferred()

func frames(count: int) -> void:
	for frame in count:
		await get_tree().process_frame

func mount_target(adapter: Node, row: EditorProperty) -> int:
	var mesh := BoxMesh.new()
	adapter.call("bind_target", row, mesh, &"size")
	var id := mesh.get_instance_id()
	if row.get_edited_object() != mesh or row.get_edited_property() != &"size":
		return 0
	adapter.call("clear_target", row)
	return id

func verify() -> void:
	await frames(120)
	var script := load("@SCRIPT@") as Script
	if script == null or not script.is_tool() or not script.can_instantiate():
		print("CSHARP_INSPECTOR_PROPERTY_DETACH mount=false")
		get_tree().quit(1)
		return

	var adapter := Node.new()
	adapter.set_script(script)
	add_child(adapter)
	var row := EditorProperty.new()
	row.set_label("Custom resource property")
	add_child(row)
	await frames(1)
	var baseline := row.get_minimum_size()
	var first_id := mount_target(adapter, row)
	var cleared := row.get_edited_object() == null and row.get_edited_property().is_empty()
	var target_released := first_id != 0 and not is_instance_id_valid(first_id)

	var child := Control.new()
	child.custom_minimum_size = Vector2(200, 90)
	row.add_child(child)
	var child_id := child.get_instance_id()
	adapter.call("bind_layout", row, child)
	var height_expanded := row.get_minimum_size().y >= baseline.y + 90
	adapter.call("clear_layout", row)
	row.remove_child(child)
	child.free()
	var height_restored := row.get_minimum_size().y == baseline.y
	var control_released := not is_instance_id_valid(child_id)
	await frames(1)

	var replacement := BoxMesh.new()
	adapter.call("bind_target", row, replacement, &"subdivide_width")
	var rebound := row.get_edited_object() == replacement and row.get_edited_property() == &"subdivide_width"
	adapter.call("clear_target", row)
	row.free()
	adapter.free()
	print("CSHARP_INSPECTOR_PROPERTY_DETACH cleared=", cleared, " target_released=", target_released,
		" height_expanded=", height_expanded, " height_restored=", height_restored,
		" control_released=", control_released, " rebound=", rebound)
	await frames(60)
	get_tree().quit(0 if cleared and target_released and height_expanded and height_restored and control_released and rebound else 1)
