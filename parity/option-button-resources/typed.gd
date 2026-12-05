extends SceneTree

const SOURCE := "res://scripts/kotlin_option_button_resources.kt"

func _initialize() -> void:
	verify.call_deferred()

func install(source: OptionButton, index: int, revision: int) -> int:
	var asset := Gradient.new()
	var detail: Dictionary[int, Variant] = {-4: PackedByteArray([0, 128, 255]), 9: asset}
	var value: Dictionary[StringName, Variant] = {&"revision": revision, &"asset": asset, &"detail": detail}
	source.set_item_metadata(index, value)
	return asset.get_instance_id()

func matches(widget: OptionButton, index: int, id: int, revision: int) -> bool:
	var value: Variant = widget.get_item_metadata(index)
	if not value is Dictionary or value.get_typed_key_builtin() != TYPE_STRING_NAME:
		return false
	var detail: Variant = value.get(&"detail")
	var asset: Variant = value.get(&"asset")
	return (detail is Dictionary and detail.get_typed_key_builtin() == TYPE_INT
		and asset is Gradient and asset.get_instance_id() == id and detail.get(9) == asset
		and typeof(detail.get(-4)) == TYPE_PACKED_BYTE_ARRAY and detail[-4] == PackedByteArray([0, 128, 255])
		and value.get(&"revision") == revision)

func verify() -> void:
	var script := load(SOURCE) as Script
	var owner: Node = script.new() as Node if script and script.can_instantiate() else null
	if owner == null:
		quit(1)
		return
	var source := OptionButton.new()
	var widget := OptionButton.new()
	root.add_child(widget)
	for button: OptionButton in [source, widget]:
		button.add_item("A", 31)
		button.add_item("B", 37)
	var first_id := install(source, 0, 9007199254740993)
	var second_id := install(source, 1, 9007199254740995)
	var supported := owner.has_method("install_payloads")
	var authored: bool = (supported and owner.call("install_payloads", source, widget) == true
		and matches(widget, 0, first_id, 9007199254740993) and matches(widget, 1, second_id, 9007199254740995))
	var has_guard := owner.has_method("reject_payloads")
	var guarded: bool = not has_guard or (owner.call("reject_payloads", source, widget) == true
		and matches(widget, 0, first_id, 9007199254740993) and matches(widget, 1, second_id, 9007199254740995))
	source.free()

	var events: Array[int] = []
	widget.item_selected.connect(func(index: int) -> void: events.append(index))
	var event := InputEventKey.new()
	event.keycode = KEY_F8
	event.pressed = true
	var shortcut := Shortcut.new()
	shortcut.events = [event]
	var popup := widget.get_popup()
	popup.set_item_shortcut(1, shortcut)
	var selected := popup.activate_item_by_event(event) and events == [1] and widget.get_selected_id() == 37
	var payload: bool = (authored and selected and is_instance_id_valid(first_id) and is_instance_id_valid(second_id)
		and owner.call("selected_payload", widget, 9007199254740995) == true)
	if supported:
		owner.call("clear_payloads", widget)
	var cleared := (widget.get_selected_metadata() == null and popup.get_item_metadata(0) == null
		and popup.get_item_metadata(1) == null and widget.get_selected_id() == 37 and events == [1])
	for frame in 4:
		if owner.has_method("settle_managed_references"):
			owner.call("settle_managed_references")
		await process_frame
	var released := not is_instance_id_valid(first_id) and not is_instance_id_valid(second_id)
	widget.free()
	owner.free()
	print("OPTION_METADATA_SNAPSHOT authored=", authored, " selected=", selected, " payload=", payload,
		" cleared=", cleared, " released=", released)
	if has_guard:
		print("OPTION_METADATA_SNAPSHOT_GUARD rejected=", guarded)
	quit(0 if authored and selected and payload and cleared and released and guarded else 1)
