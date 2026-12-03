@tool
extends EditorPlugin

const EDITED_TIP := "warning: label is edited"

func _ready() -> void:
	_run.call_deferred()

func _run() -> void:
	var deadline := Time.get_ticks_msec() + 10000
	var row: TreeItem
	var node: Node
	while Time.get_ticks_msec() < deadline:
		var root := EditorInterface.get_edited_scene_root()
		if root != null:
			node = root.get_node_or_null("Tool")
			row = _find_row()
			if node != null and row != null:
				break
		await get_tree().process_frame
	if node == null or row == null or not node.has_method("kotlin_warning_asks") or node.get("label") != "from-scene":
		_finish(false, "edited scene, dock row or tool instance unavailable")
		return
	var initial_asks := int(node.call("kotlin_warning_asks"))
	if initial_asks < 1 or _shows_warning(row):
		_finish(false, "initial dock query did not handle the clean label")
		return
	print("CSHARP_EDITOR_WARN initial=clean callback=true")
	for label in ["edited", "from-scene", "edited", "from-scene"]:
		var before := int(node.call("kotlin_warning_asks"))
		node.set("label", label)
		node.update_configuration_warnings()
		var visible: bool = label == "edited"
		if not await _wait_for_warning(node, before, visible):
			_finish(false, "dock did not refresh after label changed to %s" % label)
			return
		print("CSHARP_EDITOR_WARN label=", label, " warning=", visible, " callback=true")
	node.set("label", "edited")
	var warnings: Variant = node.call("_get_configuration_warnings")
	var packed: bool = warnings is PackedStringArray and warnings.size() == 1 and str(warnings[0]).contains(EDITED_TIP)
	print("CSHARP_EDITOR_WARN native_packed=", packed)
	var typed := true
	if node.get_script().resource_path.ends_with(".kt"):
		typed = false
		for method in node.get_script().get_script_method_list():
			if method.name == &"_get_configuration_warnings":
				typed = method["return"].type == TYPE_PACKED_STRING_ARRAY
		print("KOTLIN_EDITOR_WARNING_METADATA packed=", typed)
	_finish(packed and typed, "expected a packed scene-tree warning and reflection return type")

func _wait_for_warning(node: Node, before: int, visible: bool) -> bool:
	var deadline := Time.get_ticks_msec() + 5000
	while Time.get_ticks_msec() < deadline:
		await get_tree().process_frame
		var row := _find_row()
		if row != null and int(node.call("kotlin_warning_asks")) > before and _shows_warning(row) == visible:
			return true
	return false

func _find_row() -> TreeItem:
	var dock := _find_class(EditorInterface.get_base_control(), &"SceneTreeEditor")
	if dock == null:
		return null
	var tree := _find_class(dock, &"Tree") as Tree
	if tree == null or tree.get_root() == null:
		return null
	return _find_item(tree.get_root())

func _find_class(root: Node, type: StringName) -> Node:
	if root.is_class(type):
		return root
	for child in root.get_children(true):
		var found := _find_class(child, type)
		if found != null:
			return found
	return null

func _find_item(item: TreeItem) -> TreeItem:
	if item.get_metadata(0) == ^"Tool":
		return item
	for child in item.get_children():
		var found := _find_item(child)
		if found != null:
			return found
	return null

func _shows_warning(item: TreeItem) -> bool:
	for index in item.get_button_count(0):
		if item.get_button_tooltip_text(0, index).contains(EDITED_TIP):
			return true
	return false

func _finish(passed: bool, reason: String) -> void:
	if not passed:
		print("CSHARP_EDITOR_WARNING_FAILURE ", reason)
	print("CSHARP_EDITOR_WARN_RESULT failures=", int(not passed))
	get_tree().quit(0 if passed else 1)
