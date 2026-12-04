extends SceneTree

class LocalRelay:
	extends Node

	func add_blank(button: OptionButton) -> void:
		button.add_icon_item(null, "Silent", 41)

	func clear_icon(button: OptionButton, index: int) -> void:
		button.set_item_icon(index, null)

	func metadata_cycle(button: OptionButton, asset_id: int, fallback_id: int) -> bool:
		var selected: Dictionary = button.get_selected_metadata()
		var fallback: Resource = button.get_item_metadata(1)
		button.set_item_metadata(button.selected, null)
		button.set_item_metadata(1, null)
		return selected.asset.get_instance_id() == asset_id and selected.asset == selected.repeat \
			and fallback.get_instance_id() == fallback_id and selected.levels == PackedInt32Array([3, 9]) \
			and button.get_selected_metadata() == null and button.get_item_metadata(1) == null

func _initialize() -> void:
	call_deferred("_run")

func _icon(width: int) -> PlaceholderTexture2D:
	var icon := PlaceholderTexture2D.new()
	icon.size = Vector2(width, 20)
	return icon

func _preserved(button: OptionButton) -> bool:
	return button.item_count == 3 and button.get_item_id(0) == 31 and button.get_item_id(1) == 39 \
		and button.get_item_id(2) == 41 and button.get_item_text(2) == "Silent" \
		and button.is_item_disabled(1) and button.get_item_icon(1) != null

func _round_trip(button: OptionButton, extension: String) -> bool:
	var path := "user://option-button-resources" + extension
	var packed := PackedScene.new()
	if packed.pack(button) != OK or ResourceSaver.save(packed, path) != OK:
		return false
	var loaded := ResourceLoader.load(path, "PackedScene", ResourceLoader.CACHE_MODE_IGNORE) as PackedScene
	if loaded == null:
		DirAccess.remove_absolute(path)
		return false
	var instance := loaded.instantiate() as OptionButton
	root.add_child(instance)
	var valid := _preserved(instance) and instance.selected == 2 and instance.get_selected_id() == 41 \
		and instance.icon == null and instance.get_item_icon(0) == null and instance.get_item_icon(2) == null
	instance.free()
	DirAccess.remove_absolute(path)
	return valid

func _settle(relay: Node) -> void:
	if relay.has_method("settle_managed_references"):
		relay.call("settle_managed_references")

func _run() -> void:
	var relay: Node
	if "--stock" in OS.get_cmdline_user_args():
		relay = LocalRelay.new()
	else:
		var script := load("res://scripts/kotlin_option_button_resources.kt")
		if script == null or not script.can_instantiate():
			quit(1)
			return
		relay = script.new()
	root.add_child(relay)
	var button := OptionButton.new()
	root.add_child(button)
	var icon := _icon(31)
	var sibling := _icon(39)
	var asset := _icon(51)
	var fallback := _icon(59)
	var ids := [icon.get_instance_id(), sibling.get_instance_id(), asset.get_instance_id(), fallback.get_instance_id()]
	button.add_icon_item(icon, "Active", 31)
	button.add_icon_item(sibling, "Disabled", 39)
	button.set_item_disabled(1, true)
	button.set_item_metadata(0, {"asset": asset, "repeat": asset, "levels": PackedInt32Array([3, 9])})
	button.set_item_metadata(1, fallback)
	var signals: Array[int] = []
	button.item_selected.connect(func(index: int) -> void: signals.append(index))
	var rejected := true
	if relay.has_method("reject_invalid"):
		rejected = relay.call("reject_invalid", button) and button.item_count == 2 and button.icon == icon
		print("OPTION_BUTTON_RESOURCES_NATIVE rejected=", rejected)
	relay.call("add_blank", button)
	var inserted := button.selected == 0 and _preserved(button) and button.get_item_icon(2) == null
	icon = null
	asset = null
	fallback = null
	relay.call("clear_icon", button, 0)
	var cleared := button.selected == 0 and button.text == "Active" and button.icon == null \
		and button.get_popup().get_item_icon(0) == null and signals.is_empty()
	var snapshot: bool = relay.call("metadata_cycle", button, ids[2], ids[3])

	# Dispatch an event to the real popup shortcut handler without moving the pointer or opening the popup.
	var event := InputEventKey.new()
	event.keycode = KEY_F8
	event.pressed = true
	var shortcut := Shortcut.new()
	shortcut.events = [event]
	button.get_popup().set_item_shortcut(2, shortcut)
	var activated := button.get_popup().activate_item_by_event(event) and signals == [2] \
		and button.selected == 2 and button.get_selected_id() == 41 and button.icon == null
	var text := _round_trip(button, ".tscn")
	var binary := _round_trip(button, ".scn")
	_settle(relay)
	var released := not is_instance_id_valid(ids[0]) and not is_instance_id_valid(ids[2]) and not is_instance_id_valid(ids[3])
	sibling = null
	button.free()
	_settle(relay)
	released = released and not is_instance_id_valid(ids[1])
	relay.free()
	print("OPTION_BUTTON_RESOURCES inserted=", inserted, " cleared=", cleared, " snapshot=", snapshot,
		" activated=", activated, " text=", text, " binary=", binary, " released=", released)
	var ok := rejected and inserted and cleared and snapshot and activated and text and binary and released
	print("OPTION_BUTTON_RESOURCES_RESULT failures=", 0 if ok else 1)
	quit(0 if ok else 1)
