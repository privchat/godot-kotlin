extends SceneTree

const SOURCE := "res://scripts/kotlin_owned_metadata.kt"

func _initialize() -> void:
	verify.call_deferred()

func install(source: Node) -> int:
	var resource := Gradient.new()
	var child: Dictionary[StringName, Variant] = {&"resource": resource, &"bytes": PackedByteArray([0, 128, 255])}
	var value: Dictionary[StringName, Variant] = {&"resource": resource, &"children": [child], &"count": 9007199254740993}
	source.set_meta(&"typed", value)
	return resource.get_instance_id()

func erase_source(source: Node) -> void:
	var value: Dictionary = source.get_meta(&"typed")
	var child: Dictionary = value[&"children"][0]
	child[&"bytes"] = PackedByteArray([9])
	child.clear()
	value.clear()
	source.remove_meta(&"typed")

func matches(target: Node, id: int) -> bool:
	if not target.has_meta(&"typed"):
		return false
	var value: Variant = target.get_meta(&"typed")
	if not value is Dictionary or value.get_typed_key_builtin() != TYPE_STRING_NAME:
		return false
	var children: Variant = value.get(&"children")
	if not children is Array or children.size() != 1:
		return false
	var child: Variant = children[0]
	var resource: Variant = value.get(&"resource")
	return (child is Dictionary and child.get_typed_key_builtin() == TYPE_STRING_NAME and resource is Resource
		and resource.get_instance_id() == id and child.get(&"resource") == resource
		and typeof(child.get(&"bytes")) == TYPE_PACKED_BYTE_ARRAY and child[&"bytes"] == PackedByteArray([0, 128, 255])
		and value.get(&"count") == 9007199254740993)

func released(id: int) -> bool:
	for frame in 10:
		if not is_instance_id_valid(id):
			return true
		await process_frame
	return not is_instance_id_valid(id)

func verify() -> void:
	var script := load(SOURCE) as Script
	var owner: Node = script.new() as Node if script and script.can_instantiate() else null
	if owner == null:
		quit(1)
		return
	root.add_child(owner)
	var source := Node.new()
	var target := Node.new()
	var id := install(source)
	var supported := owner.has_method("capture_typed")
	var snapshot: bool = supported and owner.call("capture_typed", source) == true
	var legacy: bool = not owner.has_method("typed_old_refused") or owner.call("typed_old_refused", source, target) == true
	erase_source(source)
	var detached := snapshot and is_instance_id_valid(id)
	var replay: bool = supported and owner.call("replay_typed", target) == true and matches(target, id)
	var guarded := owner.has_method("reject_released_typed")
	var rejection: bool = not guarded or (owner.call("reject_released_typed", target) == true and matches(target, id))
	if supported:
		owner.call("release_typed")
	var retained := replay and is_instance_id_valid(id) and matches(target, id)
	if supported:
		owner.call("clear_typed", target)
	var cleared := not target.has_meta(&"typed") and await released(id)

	var exit_id := install(source)
	var exit_held: bool = supported and owner.call("capture_typed", source) == true
	erase_source(source)
	exit_held = exit_held and is_instance_id_valid(exit_id)
	owner.free()
	var owner_exit := exit_held and await released(exit_id)
	source.free()
	target.free()

	print("TYPED_METADATA snapshot=", snapshot, " detached=", detached, " replay=", replay,
		" retained=", retained, " cleared=", cleared, " owner_exit=", owner_exit)
	if guarded:
		print("TYPED_METADATA_GUARD legacy=", legacy, " released=", rejection)
	quit(0 if snapshot and detached and replay and retained and cleared and owner_exit and legacy and rejection else 1)
