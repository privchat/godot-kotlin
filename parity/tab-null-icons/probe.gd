extends SceneTree

class LocalRelay:
	extends Node

	func clear_icons(bar: TabBar, container: TabContainer, index: int) -> void:
		bar.set_tab_icon(index, null)
		bar.set_tab_button_icon(index, null)
		container.set_tab_icon(index, null)
		container.set_tab_button_icon(index, null)

const TAB_ORDER := ["Gamma", "Alpha", "Beta"]

func _initialize() -> void:
	call_deferred("_run")

func _icon(width: int) -> PlaceholderTexture2D:
	var icon := PlaceholderTexture2D.new()
	icon.size = Vector2(width, 22)
	return icon

func _order_is_intact(bar: TabBar, container: TabContainer) -> bool:
	if bar.tab_count != 3 or container.get_tab_count() != 3:
		return false
	for index in range(TAB_ORDER.size()):
		if bar.get_tab_title(index) != TAB_ORDER[index] or container.get_tab_title(index) != TAB_ORDER[index]:
			return false
	return container.get_tab_control(2).name == &"Beta"

func _slots(bar: TabBar, container: TabContainer, index: int) -> Array[Texture2D]:
	return [bar.get_tab_icon(index), bar.get_tab_button_icon(index),
		container.get_tab_icon(index), container.get_tab_button_icon(index)]

func _save_and_load(scene_root: Control, extension: String) -> bool:
	var path := "user://tab-null-icons" + extension
	var scene := PackedScene.new()
	if scene.pack(scene_root) != OK or ResourceSaver.save(scene, path) != OK:
		return false
	var loaded := ResourceLoader.load(path, "PackedScene", ResourceLoader.CACHE_MODE_IGNORE) as PackedScene
	if loaded == null:
		DirAccess.remove_absolute(path)
		return false
	var instance := loaded.instantiate()
	root.add_child(instance)
	var bar: TabBar = instance.get_node("Bar")
	var container: TabContainer = instance.get_node("Container")
	# Godot serializes primary tab icons. The right-button slots are runtime state.
	var result := _order_is_intact(bar, container) and bar.get_tab_icon(2) == null and container.get_tab_icon(2) == null \
		and bar.get_tab_icon(0) != null and container.get_tab_icon(0) != null \
		and bar.get_tab_icon(0).get_size() == Vector2(36, 22) \
		and container.get_tab_icon(0).get_size() == Vector2(36, 22)
	instance.free()
	DirAccess.remove_absolute(path)
	return result

func _settle(relay: Node) -> void:
	if relay.has_method("settle_managed_references"):
		relay.call("settle_managed_references")

func _run() -> void:
	var relay: Node
	if "--stock" in OS.get_cmdline_user_args():
		relay = LocalRelay.new()
	else:
		var script := load("res://scripts/kotlin_tab_null_icons.kt")
		if script == null or not script.can_instantiate():
			quit(1)
			return
		relay = script.new()
	root.add_child(relay)

	var scene_root := Control.new()
	root.add_child(scene_root)
	var bar := TabBar.new()
	bar.name = &"Bar"
	var container := TabContainer.new()
	container.name = &"Container"
	scene_root.add_child(bar)
	scene_root.add_child(container)
	bar.owner = scene_root
	container.owner = scene_root
	for title in ["Alpha", "Beta", "Gamma"]:
		bar.add_tab(title)
		var panel := Control.new()
		panel.name = StringName(title)
		container.add_child(panel)
		panel.owner = scene_root

	bar.current_tab = 1
	container.current_tab = 1
	var siblings := _icon(36)
	var sibling_id := siblings.get_instance_id()
	bar.set_tab_icon(2, siblings)
	bar.set_tab_button_icon(2, siblings)
	container.set_tab_icon(2, siblings)
	container.set_tab_button_icon(2, siblings)
	var retired: Array[Texture2D] = [_icon(52), _icon(63), _icon(74), _icon(85)]
	var ids := retired.map(func(icon: Texture2D) -> int: return icon.get_instance_id())
	bar.set_tab_icon(1, retired[0])
	bar.set_tab_button_icon(1, retired[1])
	container.set_tab_icon(1, retired[2])
	container.set_tab_button_icon(1, retired[3])
	bar.move_tab(2, 0)
	container.move_child(container.get_tab_control(2), 0)

	var reordered := _order_is_intact(bar, container) and _slots(bar, container, 2) == retired
	var selected := bar.current_tab == 2 and container.current_tab == 2 and container.get_current_tab_control().name == &"Beta"
	var before := Vector2(bar.get_tab_rect(2).size.x, container.get_tab_bar().get_tab_rect(2).size.x)
	var rejected := true
	if relay.has_method("reject_overwide"):
		rejected = relay.call("reject_overwide", bar, container) and _slots(bar, container, 2) == retired
		print("TAB_NULL_ICONS_NATIVE rejected=", rejected)
	retired.clear()
	var owned := ids.all(func(id: int) -> bool: return is_instance_id_valid(id))
	relay.call("clear_icons", bar, container, 2)
	var cleared := _slots(bar, container, 2).all(func(icon: Texture2D) -> bool: return icon == null)
	var retained := _slots(bar, container, 0) == [siblings, siblings, siblings, siblings]
	var compacted := bar.get_tab_rect(2).size.x < before.x and container.get_tab_bar().get_tab_rect(2).size.x < before.y
	selected = selected and bar.current_tab == 2 and container.current_tab == 2 \
		and container.get_current_tab_control().name == &"Beta" and _order_is_intact(bar, container)
	_settle(relay)
	var released := owned and ids.all(func(id: int) -> bool: return not is_instance_id_valid(id))
	var text := _save_and_load(scene_root, ".tscn")
	var binary := _save_and_load(scene_root, ".scn")
	siblings = null
	scene_root.free()
	_settle(relay)
	released = released and not is_instance_id_valid(sibling_id)
	relay.free()
	print("TAB_NULL_ICONS reordered=", reordered, " selected=", selected, " cleared=", cleared,
		" retained=", retained, " compacted=", compacted, " text=", text, " binary=", binary, " released=", released)
	var ok := reordered and selected and cleared and retained and compacted and text and binary and released and rejected
	print("TAB_NULL_ICONS_RESULT failures=", 0 if ok else 1)
	quit(0 if ok else 1)
