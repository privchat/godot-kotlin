@tool
extends EditorPlugin

class ClipboardScriptResource extends Resource:
	pass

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

func composite_clipboard(source: MeshInstance3D) -> Dictionary:
	var group: Dictionary[StringName, Variant] = {
		&"mesh": source.mesh,
		&"packed": PackedByteArray([0, 128, 255]),
		&"label": &"原始值",
	}
	var groups: Array[Dictionary] = [group]
	var empty: Array[int] = []
	var resources: Array[Resource] = [source.mesh, null, source.mesh]
	var result: Dictionary[StringName, Variant] = {
		&"mesh": source.mesh, &"groups": groups, &"empty": empty, &"resources": resources, &"revision": 9007199254740993,
	}
	EditorInspector.set_property_clipboard(result)
	return result

func clear_composite_source(source: MeshInstance3D, values: Dictionary) -> void:
	var nested: Dictionary = values[&"groups"][0]
	nested[&"mesh"] = null
	nested[&"packed"] = PackedByteArray([9])
	nested[&"label"] = &"改写"
	values[&"resources"].clear()
	values.clear()
	EditorInspector.set_property_clipboard(null)
	source.mesh = null

func native_replay_matches(copy_id: int) -> bool:
	var root: Variant = EditorInspector.get_property_clipboard()
	if not root is Dictionary or root.get_typed_key_builtin() != TYPE_STRING_NAME:
		return false
	var groups: Variant = root.get(&"groups")
	var empty: Variant = root.get(&"empty")
	if not groups is Array or groups.get_typed_builtin() != TYPE_DICTIONARY or groups.size() != 1 \
		or not empty is Array or empty.get_typed_builtin() != TYPE_INT or not empty.is_empty():
		return false
	var nested: Variant = groups[0]
	if not nested is Dictionary or nested.get_typed_key_builtin() != TYPE_STRING_NAME:
		return false
	var mesh: Variant = root.get(&"mesh")
	var resources: Variant = root.get(&"resources")
	if not resources is Array or resources.get_typed_builtin() != TYPE_OBJECT \
		or resources.get_typed_class_name() != &"Resource" or resources.get_typed_script() != null \
		or resources.size() != 3 or resources[0] != mesh or resources[1] != null or resources[2] != mesh:
		return false
	return (mesh is Resource and mesh.get_instance_id() == copy_id and nested.get(&"mesh") == mesh
		and typeof(nested.get(&"label")) == TYPE_STRING_NAME and nested[&"label"] == &"原始值"
		and typeof(nested.get(&"packed")) == TYPE_PACKED_BYTE_ARRAY
		and nested[&"packed"] == PackedByteArray([0, 128, 255]) and root.get(&"revision") == 9007199254740993)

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

	var supported := owner.has_method("copy_composite")
	var copy_id := put_mesh(source, 321)
	var sample := composite_clipboard(source)
	var native_typed: bool = sample.get_typed_key_builtin() == TYPE_STRING_NAME and sample[&"groups"][0].get_typed_key_builtin() == TYPE_STRING_NAME
	var legacy_nested: bool = not owner.has_method("legacy_refused") or owner.call("legacy_refused") == true
	var composite_typed: bool = (supported and native_typed and owner.call("copy_composite") == copy_id
		and owner.call("composite_exact") == true)
	clear_composite_source(source, sample)
	await frames()
	var detached: bool = (composite_typed and is_instance_id_valid(copy_id) and owner.call("composite_exact") == true
		and owner.call("composite_tag") == 321)
	var replay_supported := owner.has_method("replay_composite")
	var replay_guarded := owner.has_method("generated_replay_refused") and owner.has_method("reject_released_replay")
	var replay_legacy: bool = not owner.has_method("generated_replay_refused") or owner.call("generated_replay_refused") == true
	var replay_exact: bool = (replay_supported and owner.call("replay_composite") == true and native_replay_matches(copy_id))
	var rejected: bool = not owner.has_method("reject_released_replay") or owner.call("reject_released_replay") == true
	var replay_preserved: bool = replay_exact and native_replay_matches(copy_id)
	if supported:
		owner.call("release_composite")
	await frames()
	var replay_retained: bool = replay_exact and is_instance_id_valid(copy_id)
	EditorInspector.set_property_clipboard(null)
	var composite_explicit := await released(copy_id)

	var numbers: Array[int] = [9007199254740993, -9223372036854775807 - 1]
	EditorInspector.set_property_clipboard(numbers)
	var typed_array: bool = owner.call("copy_typed_array") == true
	numbers.clear()
	EditorInspector.set_property_clipboard(null)
	typed_array = owner.call("replay_typed_array") == true and typed_array
	var array_value: Variant = EditorInspector.get_property_clipboard()
	typed_array = typed_array and array_value is Array and array_value.get_typed_builtin() == TYPE_INT \
		and array_value == [9007199254740993, -9223372036854775807 - 1]
	EditorInspector.set_property_clipboard(null)
	print("INSPECTOR_CLIPBOARD_TYPED_ARRAY top=", typed_array, " resources=", replay_exact)
	var script_schema_safe := true
	if owner.has_method("refuses_script_array"):
		var refused_id := put_mesh(source, 552)
		var valid_sibling: Array[Resource] = [source.mesh]
		var script_array: Array[ClipboardScriptResource] = []
		EditorInspector.set_property_clipboard([valid_sibling, script_array])
		var refused: bool = script_array.get_typed_script() != null and owner.call("refuses_script_array") == true
		valid_sibling.clear()
		source.mesh = null
		EditorInspector.set_property_clipboard(null)
		var sibling_released := await released(refused_id)
		script_schema_safe = refused and sibling_released
		print("INSPECTOR_CLIPBOARD_SCRIPT_ARRAY refused=", refused, " sibling_released=", sibling_released)

	var owner_id := put_mesh(source, 276)
	EditorInspector.set_property_clipboard(source.mesh)
	var held_on_exit: bool = owner.call("copy_value") == owner_id
	EditorInspector.set_property_clipboard(null)
	source.mesh = null
	EditorInterface.inspect_object(null)
	await frames(8)
	held_on_exit = held_on_exit and is_instance_id_valid(owner_id) and owner.call("copied_tag") == 276
	var composite_exit_id := put_mesh(source, 392)
	var final_sample := composite_clipboard(source)
	var held_composite: bool = supported and owner.call("copy_composite") == composite_exit_id
	clear_composite_source(source, final_sample)
	await frames()
	held_composite = held_composite and is_instance_id_valid(composite_exit_id) and owner.call("composite_tag") == 392
	owner.free()
	var owner_release := await released(owner_id)
	var composite_owner_exit := await released(composite_exit_id)
	composite_owner_exit = composite_owner_exit and held_composite
	EditorInterface.inspect_object(null)
	source.free()

	var passed: bool = clipboard and legacy and exact and retained and scalar and nil and node and ref and explicit and pasted and held_on_exit and owner_release
	print("CSHARP_INSPECTOR_CLIPBOARD_RESOURCE clipboard=", clipboard, " exact=", exact, " retained=", retained,
		" scalar=", scalar, " nil=", nil, " node=", node, " ref=", ref, " explicit=", explicit,
		" pasted=", pasted, " held_on_exit=", held_on_exit, " owner_release=", owner_release)
	print("INSPECTOR_CLIPBOARD_COMPOSITE typed=", composite_typed, " detached=", detached,
		" explicit=", composite_explicit, " owner_exit=", composite_owner_exit, " legacy=", legacy_nested)
	print("INSPECTOR_CLIPBOARD_REPLAY exact=", replay_exact, " retained=", replay_retained,
		" preserved=", replay_preserved, " cleared=", composite_explicit)
	if replay_guarded:
		print("INSPECTOR_CLIPBOARD_REPLAY_GUARD legacy=", replay_legacy, " released=", rejected)
	passed = (passed and composite_typed and detached and composite_explicit and composite_owner_exit and legacy_nested
		and replay_exact and replay_retained and replay_preserved and replay_legacy and rejected
		and typed_array and script_schema_safe)
	get_tree().quit(0 if passed else 1)
