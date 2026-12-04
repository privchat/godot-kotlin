extends SceneTree

class LocalRelay:
	extends Node

	func set_icons(list: ItemList, menu: PopupMenu, item: TreeItem, texture: Texture2D) -> void:
		list.set_item_icon(-1, texture)
		menu.set_item_icon(-1, texture)
		item.set_icon(1, texture)
		item.set_icon_overlay(1, texture)

func _initialize() -> void:
	call_deferred("_run")

func _texture(extents: Vector2) -> PlaceholderTexture2D:
	var texture := PlaceholderTexture2D.new()
	texture.size = extents
	return texture

func _connected_to(texture: Texture2D, target: Object) -> bool:
	for entry in texture.changed.get_connections():
		var redraw: Callable = entry["callable"]
		if redraw.get_object_id() == target.get_instance_id():
			return true
	return false

func _matches(list: ItemList, menu: PopupMenu, item: TreeItem, texture: Texture2D) -> bool:
	return list.get_item_icon(1) == texture and menu.get_item_icon(1) == texture \
		and item.get_icon(1) == texture and item.get_icon_overlay(1) == texture

func _run() -> void:
	var relay: Node
	if "--stock" in OS.get_cmdline_user_args():
		relay = LocalRelay.new()
	else:
		var script := load("res://scripts/kotlin_ui_item_icon_clear.kt")
		if script == null or not script.can_instantiate():
			quit(1)
			return
		relay = script.new()
	root.add_child(relay)
	var list := ItemList.new()
	var menu := PopupMenu.new()
	menu.hide()
	var tree := Tree.new()
	tree.columns = 2
	tree.hide_root = true
	root.add_child(list)
	root.add_child(menu)
	root.add_child(tree)

	var peer := _texture(Vector2(3, 3))
	var first := _texture(Vector2(5, 7))
	var second := _texture(Vector2(11, 9))
	var ids := [first.get_instance_id(), second.get_instance_id()]
	list.add_item("Unchanged", peer)
	list.add_item("Target")
	list.set_item_metadata(1, "target-id")
	list.select(1)
	menu.add_icon_item(peer, "Unchanged", 41)
	menu.add_check_item("Target", 52)
	menu.set_item_checked(1, true)
	var tree_root := tree.create_item()
	var item := tree.create_item(tree_root)
	item.set_text(0, "Unchanged")
	item.set_text(1, "Target")
	item.set_icon(0, peer)
	item.select(1)
	var changes := [0]
	menu.menu_changed.connect(func() -> void: changes[0] += 1)

	relay.call("set_icons", list, menu, item, first)
	var assigned := _matches(list, menu, item, first) and _connected_to(first, list)
	relay.call("set_icons", list, menu, item, second)
	var replaced := _matches(list, menu, item, second) and _connected_to(second, list) and not _connected_to(first, list)
	var bounds := true
	if relay.has_method("reject_overwide"):
		var refused: bool = relay.call("reject_overwide", list, menu, item)
		var intact: bool = _matches(list, menu, item, second) and changes[0] == 2
		bounds = refused and intact
		print("UI_ITEM_ICON_CLEAR_NATIVE refused=", refused, " intact=", intact)
	relay.call("set_icons", list, menu, item, null)
	var cleared := _matches(list, menu, item, null) and not _connected_to(second, list)
	var peers := list.get_item_icon(0) == peer and menu.get_item_icon(0) == peer and item.get_icon(0) == peer
	var preserved: bool = list.item_count == 2 and list.get_item_text(1) == "Target" and list.is_selected(1) \
		and list.get_item_metadata(1) == "target-id" and menu.item_count == 2 and menu.get_item_id(1) == 52 \
		and menu.is_item_checked(1) and tree.get_selected() == item and tree.get_selected_column() == 1 \
		and item.get_text(1) == "Target" and not menu.visible
	var signaled: bool = changes[0] == 3
	first = null
	second = null
	if relay.has_method("settle_managed_references"):
		relay.call("settle_managed_references")
	var released := false
	for _frame in range(8):
		await process_frame
		released = not is_instance_id_valid(ids[0]) and not is_instance_id_valid(ids[1])
		if released:
			break
	var failures := 0 if assigned and replaced and cleared and bounds and peers and preserved and signaled and released else 1
	print("UI_ITEM_ICON_CLEAR assigned=", assigned, " replaced=", replaced, " cleared=", cleared, " peers=", peers,
		" preserved=", preserved, " signaled=", signaled, " released=", released)
	print("UI_ITEM_ICON_CLEAR_RESULT failures=", failures)
	quit(failures)
