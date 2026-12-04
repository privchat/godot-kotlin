@tool
extends EditorPlugin

func _enter_tree() -> void:
	verify.call_deferred()

func frames(count: int = 4) -> void:
	for frame in count:
		await get_tree().process_frame

func mesh_row(target: MeshInstance3D) -> EditorProperty:
	EditorInterface.inspect_object(target, "mesh", true)
	var inspector := EditorInterface.get_inspector()
	for frame in 240:
		if inspector.get_edited_object() == target:
			for row: EditorProperty in inspector.find_children("*", "EditorProperty", true, false):
				if row.get_edited_property() == &"mesh" and row.is_visible_in_tree() and row.size.y > 1:
					return row
		await get_tree().process_frame
	return null

func put_mesh(target: MeshInstance3D, tag: int) -> int:
	var mesh := BoxMesh.new()
	mesh.set_meta(&"clip_tag", tag)
	target.mesh = mesh
	return mesh.get_instance_id()

func same_mesh(target: MeshInstance3D, expected: int) -> bool:
	var mesh := target.mesh
	return mesh != null and mesh.get_instance_id() == expected

func released(id: int) -> bool:
	for frame in 30:
		if not is_instance_id_valid(id):
			return true
		await get_tree().process_frame
	return not is_instance_id_valid(id)

func verify() -> void:
	var filesystem := EditorInterface.get_resource_filesystem()
	for frame in 300:
		if not filesystem.is_scanning() and EditorInterface.get_inspector().is_visible_in_tree():
			break
		await get_tree().process_frame

	var script := load("@SCRIPT@") as Script
	if script == null or not script.can_instantiate():
		print("CSHARP_INSPECTOR_CLIPBOARD_RESOURCE mount=false")
		get_tree().quit(1)
		return
	var owner := Node.new()
	owner.set_script(script)
	add_child(owner)
	var source := MeshInstance3D.new()
	var destination := MeshInstance3D.new()
	add_child(source)
	add_child(destination)

	var source_id := put_mesh(source, 83)
	EditorInspector.set_property_clipboard(source.mesh)
	var clipboard: bool = EditorInspector.get_property_clipboard() == source.mesh
	var legacy: bool = not owner.has_method("legacy_refused") or owner.call("legacy_refused") == true
	if owner.has_method("legacy_refused"):
		print("INSPECTOR_CLIPBOARD_LEGACY resource_refused=", legacy)
	var exact: bool = clipboard and owner.call("copy_value") == source_id and owner.call("copied_tag") == 83
	EditorInspector.set_property_clipboard(123)
	source.mesh = null
	EditorInterface.inspect_object(null)
	await frames(8)
	var retained: bool = exact and is_instance_id_valid(source_id) and owner.call("copied_tag") == 83
	var scalar: bool = owner.call("refuses_non_resource") == true and EditorInspector.get_property_clipboard() == 123
	EditorInspector.set_property_clipboard(null)
	var nil: bool = owner.call("refuses_non_resource") == true
	EditorInspector.set_property_clipboard(destination)
	var node: bool = owner.call("refuses_non_resource") == true and is_instance_valid(destination)
	var non_resource_ref := RefCounted.new()
	EditorInspector.set_property_clipboard(non_resource_ref)
	var ref: bool = owner.call("refuses_non_resource") == true
	EditorInspector.set_property_clipboard(null)
	non_resource_ref = null
	owner.call("release_value")
	var explicit := await released(source_id)

	var paste_id := put_mesh(source, 125)
	EditorInspector.set_property_clipboard(source.mesh)
	var recopy: bool = owner.call("copy_value") == paste_id
	EditorInspector.set_property_clipboard(null)
	source.mesh = null
	var destination_row := await mesh_row(destination)
	var pasted: bool = recopy and destination_row != null and owner.call("paste_value", destination_row) == true
	await frames()
	pasted = pasted and same_mesh(destination, paste_id)
	destination.mesh = null
	get_undo_redo().clear_history()
	EditorInterface.inspect_object(null)
	EditorInterface.get_inspector().edit(null)
	destination.free()
	owner.call("release_value")
	await frames()
	print("INSPECTOR_PASTE_ENGINE_REFERENCE live_after_cleanup=", is_instance_id_valid(paste_id))

	var owner_id := put_mesh(source, 276)
	EditorInspector.set_property_clipboard(source.mesh)
	var held_on_exit: bool = owner.call("copy_value") == owner_id
	EditorInspector.set_property_clipboard(null)
	source.mesh = null
	EditorInterface.inspect_object(null)
	await frames(8)
	held_on_exit = held_on_exit and is_instance_id_valid(owner_id) and owner.call("copied_tag") == 276
	owner.free()
	var owner_release := await released(owner_id)
	EditorInterface.inspect_object(null)
	source.free()

	var passed: bool = clipboard and legacy and exact and retained and scalar and nil and node and ref and explicit and pasted and held_on_exit and owner_release
	print("CSHARP_INSPECTOR_CLIPBOARD_RESOURCE clipboard=", clipboard, " exact=", exact, " retained=", retained,
		" scalar=", scalar, " nil=", nil, " node=", node, " ref=", ref, " explicit=", explicit,
		" pasted=", pasted, " held_on_exit=", held_on_exit, " owner_release=", owner_release)
	get_tree().quit(0 if passed else 1)
