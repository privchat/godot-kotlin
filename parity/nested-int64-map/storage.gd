extends SceneTree

func _initialize() -> void:
	call_deferred("_probe")

func _probe() -> void:
	var resource := Resource.new()
	resource.set_script(load("res://scripts/kotlin_resource_lifecycle.kt"))
	var id := resource.get_instance_id()
	var name := &"exactIntegerGroups"
	var wide: int = 9007199254740993
	var minimum: int = -9223372036854775807 - 1
	var maximum: int = 9223372036854775807
	var initial: Variant = resource.get(name)
	var defaults: bool = initial == {"wide": {wide: -maximum, -7: null}, "empty": {}}
	resource.set(name, {"valid": {1: 2}, "bad": {-1: 1.25}})
	var refused: bool = resource.get(name) == initial
	var desired := {"row": {wide: minimum, wide - 1: maximum, -1: null}, "empty": {}}
	var expected := desired.duplicate(true)
	resource.set(name, desired)
	var returned: Variant = resource.get(name)
	var exact: bool = returned == expected and returned.get_typed_key_builtin() == TYPE_STRING 		and returned.get_typed_value_builtin() == TYPE_DICTIONARY and returned["row"].get_typed_key_builtin() == TYPE_INT
	desired["row"][wide] = 5
	returned["row"][wide - 1] = 6
	var detached: bool = resource.get(name) == expected
	var path := "user://nested-int64-storage-%d.tres" % OS.get_process_id()
	var saved := ResourceSaver.save(resource, path) == OK
	var reloaded := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE) if saved else null
	var persisted: bool = reloaded != null and reloaded.get(name) == expected
	resource.set(name, {})
	var cleared: bool = resource.get(name).is_empty()
	var deleted := saved and DirAccess.remove_absolute(path) == OK
	resource = null
	reloaded = null
	var released := not is_instance_id_valid(id)
	print("NESTED_INT64_STORAGE defaults=", defaults, " exact=", exact, " refused=", refused,
		" detached=", detached, " persisted=", persisted, " cleared=", cleared, " cleaned=", deleted and released)
	quit(0 if defaults and exact and refused and detached and persisted and cleared and deleted and released else 1)
