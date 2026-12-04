@tool
extends EditorPlugin

const ADAPTER := "@SCRIPT@"

func _enter_tree() -> void:
	verify.call_deferred()

func frames(count: int) -> void:
	for frame in count:
		await get_tree().process_frame

func install(adapter: EditorPlugin, item: TreeItem, column: int) -> Array[int]:
	var font := FontVariation.new()
	font.base_font = ThemeDB.get_fallback_font()
	var style := StyleBoxFlat.new()
	style.content_margin_left = 14.0 + column
	if adapter == null:
		item.set_custom_font(column, font)
		item.set_custom_stylebox(column, style)
	else:
		adapter.call("install_theme", item, column, font, style)
	return [font.get_instance_id(), style.get_instance_id()]

func clear(adapter: EditorPlugin, item: TreeItem, column: int) -> void:
	if adapter == null:
		item.set_custom_font(column, null)
		item.set_custom_stylebox(column, null)
	else:
		adapter.call("clear_theme", item, column)

func matches(item: TreeItem, column: int, ids: Array[int]) -> bool:
	var font := item.get_custom_font(column)
	var style := item.get_custom_stylebox(column)
	return font != null and style != null and font.get_instance_id() == ids[0] and style.get_instance_id() == ids[1]

func empty(item: TreeItem, column: int) -> bool:
	return item.get_custom_font(column) == null and item.get_custom_stylebox(column) == null

func released(ids: Array[int]) -> bool:
	return not is_instance_id_valid(ids[0]) and not is_instance_id_valid(ids[1])

func verify() -> void:
	await frames(120)
	var adapter: EditorPlugin
	if not ADAPTER.is_empty():
		var script := load(ADAPTER) as Script
		if script == null or not script.is_tool() or not script.can_instantiate():
			print("CSHARP_TREE_CELL_THEME adapter=false")
			get_tree().quit(1)
			return
		adapter = EditorPlugin.new()
		adapter.set_script(script)
		add_child(adapter)
	var tree := Tree.new()
	tree.name = "KotlinParityTreeCellTheme"
	tree.columns = 2
	add_control_to_container(CONTAINER_INSPECTOR_BOTTOM, tree)
	var item := tree.create_item()
	item.set_text(0, "Left")
	item.set_text(1, "Right")
	var fallback := empty(item, 0) and empty(item, 1)
	var first := install(adapter, item, 0)
	var second := install(adapter, item, 1)
	await frames(2)
	var installed := matches(item, 0, first) and matches(item, 1, second)
	clear(adapter, item, 0)
	clear(adapter, item, 0)
	await frames(2)
	var cleared := empty(item, 0) and released(first)
	var isolated := matches(item, 1, second)
	var replacement := install(adapter, item, 0)
	await frames(2)
	var rebound := matches(item, 0, replacement) and replacement != first and matches(item, 1, second)
	var item_id := item.get_instance_id()
	var tree_id := tree.get_instance_id()
	remove_control_from_container(CONTAINER_INSPECTOR_BOTTOM, tree)
	tree.free()
	if adapter != null:
		adapter.free()
	await frames(2)
	var removed := not is_instance_id_valid(tree_id) and not is_instance_id_valid(item_id)
	var disposal := released(second) and released(replacement)
	print("CSHARP_TREE_CELL_THEME fallback=", fallback, " installed=", installed, " cleared=", cleared,
		" isolated=", isolated, " rebound=", rebound, " removed=", removed, " disposal=", disposal)
	get_tree().quit(0 if fallback and installed and cleared and isolated and rebound and removed and disposal else 1)
