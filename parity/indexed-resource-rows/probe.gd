extends SceneTree

const ITEM := 17
const LARGE := 9007199254740992
const INT_MIN := -2147483648
const INT_MAX := 2147483647
const SOURCE := "res://scripts/kotlin_indexed_resource_rows.kt"

func _initialize() -> void:
	_probe.call_deferred()

func _outer(values: Dictionary = {}) -> Dictionary:
	return Dictionary(values, TYPE_INT, "", null, TYPE_ARRAY, "", null)

func _row(values: Array = []) -> Array:
	return Array(values, TYPE_OBJECT, &"Mesh", null)

func _layout(value: Variant) -> bool:
	if not value is Dictionary or value.get_typed_key_builtin() != TYPE_INT or value.get_typed_value_builtin() != TYPE_ARRAY:
		return false
	for row in value.values():
		if not row is Array or row.get_typed_builtin() != TYPE_OBJECT or row.get_typed_class_name() != &"Mesh":
			return false
	return true

func _same(config: Resource, first: Mesh, second: Mesh) -> bool:
	var variants: Variant = config.get("alternatives")
	var required: Variant = config.get("requiredMeshes")
	return _layout(variants) and _layout(required) and variants.size() == 3 and required.size() == 1 \
		and variants.get(ITEM) == [first, null, second, first] and required.get(ITEM) == [second] \
		and variants.get(LARGE) == [first] and variants.get(LARGE + 1) == []

func _editor_values(config: Resource, first: Mesh, second: Mesh) -> bool:
	var editable: Variant = config.get("inspectorMeshes")
	var required: Variant = config.get("inspectorRequired")
	return _layout(editable) and _layout(required) and editable.size() == 2 and required.size() == 1 \
		and editable.get(INT_MIN) == [first, null] and editable.get(INT_MAX) == [] and required.get(INT_MAX) == [second]

func _refuses(config: Resource, first: Mesh, second: Mesh) -> bool:
	config.set("alternatives", _outer({ITEM: _row([first]), 20: [LabelSettings.new()]}))
	var wrong_class := Array([], TYPE_OBJECT, &"Material", null)
	config.set("alternatives", _outer({ITEM: _row([first]), 20: wrong_class}))
	var wrong_key := Dictionary({"17": _row([second])}, TYPE_STRING, "", null, TYPE_ARRAY, "", null)
	config.set("alternatives", wrong_key)
	config.set("requiredMeshes", _outer({ITEM: _row([first, null])}))
	var budget := _outer()
	for index in 257:
		budget[index] = _row()
	config.set("alternatives", budget)
	config.set("inspectorMeshes", _outer({INT_MIN: _row([first]), INT_MAX + 1: _row([second])}))
	config.set("inspectorRequired", _outer({INT_MIN - 1: _row([first]), INT_MAX: _row([null])}))
	return _same(config, first, second) and _editor_values(config, first, second)

func _roundtrip(config: Resource, extension: String) -> bool:
	var path := "res://indexed-resource-rows-%d.%s" % [OS.get_process_id(), extension]
	if ResourceSaver.save(config, path) != OK:
		return false
	var saved := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE)
	var removed := DirAccess.remove_absolute(path) == OK
	if saved == null or not removed:
		return false
	var variants: Variant = saved.get("alternatives")
	if not variants is Dictionary or not variants.has(ITEM):
		return false
	var first: Mesh = variants[ITEM][0]
	var second: Mesh = variants[ITEM][2]
	return first is BoxMesh and second is SphereMesh and first.resource_name == "Wall" \
		and second.resource_name == "Door" and _same(saved, first, second) and _editor_values(saved, first, second)

func _apply(config: Resource, first: Mesh, second: Mesh) -> bool:
	var library := MeshLibrary.new()
	library.create_item(ITEM)
	library.set_item_mesh(ITEM, first)
	var grid := GridMap.new()
	grid.mesh_library = library
	root.add_child(grid)
	grid.set_cell_item(Vector3i.ZERO, ITEM)
	var changed: bool = config.call("apply_variant", library, ITEM, 2)
	var meshes := grid.get_meshes()
	var applied: bool = changed and meshes.size() == 2 and meshes[1] == second and library.get_item_mesh(ITEM) == second
	var refused: bool = not config.call("apply_variant", library, ITEM, 1) \
		and not config.call("apply_variant", library, LARGE, 0) \
		and not config.call("apply_variant", library, 40, 0) and library.get_item_mesh(ITEM) == second
	grid.free()
	library.remove_item(ITEM)
	return applied and refused

func _probe() -> void:
	var script := load(SOURCE) as Script
	var config := Resource.new()
	if script == null or not script.can_instantiate():
		quit(1)
		return
	config.set_script(script)
	var first := BoxMesh.new()
	first.resource_name = "Wall"
	var second := SphereMesh.new()
	second.resource_name = "Door"
	var first_id := first.get_instance_id()
	var second_id := second.get_instance_id()
	var seed := _outer({ITEM: _row([first, null, second, first]), LARGE: _row([first]), LARGE + 1: _row()})
	var required := _outer({ITEM: _row([second])})
	var editor_input := _outer({INT_MIN: _row([first, null]), INT_MAX: _row()})
	var editor_echo: Variant = config.call("echo_inspector", editor_input)
	var echo: Variant = config.call("echo_alternatives", seed)
	var echoed_required: Variant = config.call("echo_required", required)
	var methods: bool = _layout(echo) and _layout(echoed_required) and echo == seed and echoed_required == required \
		and _layout(editor_echo) and editor_echo == editor_input
	config.call("replace_alternatives", seed)
	config.set("requiredMeshes", required)
	config.set("inspectorMeshes", editor_input)
	config.set("inspectorRequired", _outer({INT_MAX: _row([second])}))
	seed[ITEM].clear()
	echo[ITEM].clear()
	echo = null
	echoed_required = null
	seed.clear()
	required.clear()
	editor_input[INT_MIN].clear()
	editor_input.clear()
	editor_echo = null
	var detached := _same(config, first, second) and _editor_values(config, first, second)
	var malformed := true
	if not "--shared" in OS.get_cmdline_user_args():
		malformed = _refuses(config, first, second)
		print("INDEXED_RESOURCE_ROWS_KOTLIN malformed_atomic=", malformed)
	var applied: bool = _apply(config, first, second)
	var text := _roundtrip(config, "tres")
	var binary := _roundtrip(config, "res")
	first = null
	second = null
	var retained := is_instance_id_valid(first_id) and is_instance_id_valid(second_id)
	config.set("alternatives", _outer())
	config.set("requiredMeshes", _outer())
	config.set("inspectorMeshes", _outer())
	config.set("inspectorRequired", _outer())
	var cleared: bool = _layout(config.get("alternatives")) and config.get("alternatives").is_empty() \
		and _layout(config.get("requiredMeshes")) and config.get("requiredMeshes").is_empty() \
		and _layout(config.get("inspectorMeshes")) and config.get("inspectorMeshes").is_empty() \
		and _layout(config.get("inspectorRequired")) and config.get("inspectorRequired").is_empty()
	config = null
	if ResourceLoader.exists("res://scripts/BuildProfileLifetime.cs"):
		var lifetime := Node.new()
		lifetime.set_script(load("res://scripts/BuildProfileLifetime.cs"))
		for _i in range(3):
			lifetime.call("CollectWrappers")
			await process_frame
		lifetime.free()
	var released := not is_instance_id_valid(first_id) and not is_instance_id_valid(second_id)
	var passed: bool = methods and detached and malformed and applied and text and binary and cleared and retained and released
	print("INDEXED_RESOURCE_ROWS_SHARED methods=", methods, " detached=", detached, " applied=", applied,
		" text=", text, " binary=", binary, " cleared=", cleared, " retained=", retained, " released=", released)
	print("INDEXED_RESOURCE_ROWS_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)
