@tool
extends EditorPlugin

const NODE_SCRIPT := "res://scripts/kotlin_visual_shader_default_width.kt"

func _enter_tree() -> void:
	run.call_deferred()

func frames(count: int = 8) -> void:
	for step in range(count):
		await get_tree().process_frame

func find_item(item: TreeItem, label: String) -> TreeItem:
	while item != null:
		if item.get_text(0) == label:
			return item
		var found := find_item(item.get_first_child(), label)
		if found != null:
			return found
		item = item.get_next()
	return null

func create_node(shader: VisualShader) -> Vector2i:
	var before := {}
	for stage in range(VisualShader.TYPE_MAX):
		for id in shader.get_node_list(stage):
			before[Vector2i(stage, id)] = true
	var base := EditorInterface.get_base_control()
	for control in base.find_children("*", "ConfirmationDialog", true, false):
		var dialog := control as ConfirmationDialog
		if dialog == null or dialog.title != "Create Shader Node":
			continue
		for member in dialog.find_children("*", "Tree", true, false):
			var picked := find_item((member as Tree).get_root(), "KotlinWidthFixture")
			if picked == null:
				continue
			picked.select(0)
			dialog.confirmed.emit()
			await frames()
			for stage in range(VisualShader.TYPE_MAX):
				for id in shader.get_node_list(stage):
					var node := shader.get_node(stage, id) as VisualShaderNodeCustom
					var created := Vector2i(stage, id)
					if not before.has(created) and node != null and node.get_script() != null and node.get_script().resource_path == NODE_SCRIPT:
						return created
	return Vector2i(-1, -1)

func observe(shader: VisualShader, index: int, run_id: int) -> Array:
	OS.set_environment("GODOT_KOTLIN_SHADER_DEFAULT_INDEX", str(index))
	var location := await create_node(shader)
	if location.x < 0:
		return [-1, false, false]
	var node := shader.get_node(location.x, location.y) as VisualShaderNodeCustom
	var selected := node.get_option_index(0)
	var dispatched: bool = node.call("default_requested_once")
	var path := "user://shader_default_width_%d.tres" % run_id
	var saved := ResourceSaver.save(shader, path) == OK
	var loaded := ResourceLoader.load(path, "VisualShader", ResourceLoader.CACHE_MODE_IGNORE) as VisualShader if saved else null
	var loaded_node := loaded.get_node(location.x, location.y) as VisualShaderNodeCustom if loaded != null else null
	return [selected, dispatched, loaded_node != null and loaded_node.get_option_index(0) == selected]

func run() -> void:
	await frames()
	var filesystem := EditorInterface.get_resource_filesystem()
	if filesystem.is_scanning():
		await filesystem.filesystem_changed
	var shader := VisualShader.new()
	shader.mode = Shader.MODE_CANVAS_ITEM
	EditorInterface.edit_resource(shader)
	await frames()
	var inputs := [0, 1, 4294967297, -4294967295, 1]
	var expected := [[0, true, true], [1, true, true], [0, true, true], [0, true, true], [1, true, true]]
	var observations := []
	for run_id in inputs.size():
		observations.append(await observe(shader, inputs[run_id], run_id))
	var headless := DisplayServer.get_name() == "headless"
	print("VISUAL_SHADER_DEFAULT_WIDTH headless=", headless, " observations=", JSON.stringify(observations))
	var passed := headless and observations == expected
	print("VISUAL_SHADER_DEFAULT_WIDTH_RESULT failures=", 0 if passed else 1)
	get_tree().quit(0 if passed else 1)
