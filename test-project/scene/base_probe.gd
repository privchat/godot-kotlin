extends Node2D

# P3-2a — Kotlin scripts whose engine base is a wrapped engine class other than Object/Node2D: CharacterBody2D,
# Control, Node3D and a custom Resource. Each group asserts the base the script reports, that the engine object is of
# that class, and behaviour that only works because the script's `this` *is* that class (moveAndSlide on itself,
# its own layout size, its own rotation, being saved as a `.tres`).

var failures := 0
const ITEM_PATH := "user://base_probe_item.tres"

func _check(condition: bool, group: String, detail: String) -> void:
	if not condition:
		failures += 1
		print("BASE_FAIL ", group, ": ", detail)

func _state_field(state: String, key: String) -> String:
	var at := state.find(key)
	if at < 0:
		return ""
	var rest := state.substr(at + key.length())
	var space := rest.find(" ")
	return rest if space < 0 else rest.substr(0, space)

func _ready() -> void:
	print("BASE_BEGIN godot=", Engine.get_version_info().get("string", "?"))
	await _group_body()
	await _group_control()
	await _group_3d()
	_group_resource()
	_group_wrong_host()
	print("BASE_RESULT failures=", failures)
	preload("res://scene/probe_result.gd").finish(get_tree(), "base_probe", failures)

# A — CharacterBody2D: the script moves its own body through real physics frames.
func _group_body() -> void:
	var script = load("res://scripts/hero_body.kt")
	_check(script.get_instance_base_type() == "CharacterBody2D", "A", "base is %s" % script.get_instance_base_type())
	var body := CharacterBody2D.new()
	body.set_script(script)
	_check(body.get_script() == script, "A", "the script did not attach to a CharacterBody2D")
	body.set("speed", 60.0)
	add_child(body)
	var start := body.position.x
	for i in 10:
		await get_tree().physics_frame
	var state := str(body.call("kotlin_state"))
	print("BASE_A ", state, " x=", body.position.x)
	_check(_state_field(state, "ready=") == "1", "A", "_ready ran %s times" % _state_field(state, "ready="))
	_check(int(_state_field(state, "steps=")) >= 5, "A", "too few physics steps: %s" % state)
	_check(is_equal_approx(float(body.call("kotlin_velocity_x")), 60.0), "A", "velocity read through this is %s" % body.call("kotlin_velocity_x"))
	_check(body.velocity.x == 60.0 and body.position.x > start, "A", "the body did not move: %s → %s" % [start, body.position.x])
	body.free()

# B — Control created through `HudPanel.new()`; a Node export is legal on it, and its own layout member is set.
func _group_control() -> void:
	var script = load("res://scripts/hud_panel.kt")
	_check(script.get_instance_base_type() == "Control", "B", "base is %s" % script.get_instance_base_type())
	var panel = script.new()
	_check(panel is Control and panel.get_script() == script, "B", "new() gave %s" % str(panel))
	if not (panel is Control):
		return
	var marker := Node.new()
	marker.name = "Marker"
	add_child(marker)
	panel.set("target", marker)
	add_child(panel)
	await get_tree().process_frame
	var state := str(panel.call("kotlin_state"))
	print("BASE_B ", state)
	_check(state.contains("ready=1") and state.contains("target=Marker"), "B", state)
	_check(panel.custom_minimum_size == Vector2(64, 32) and float(panel.call("kotlin_min_width")) == 64.0, "B",
		"custom_minimum_size is %s" % str(panel.custom_minimum_size))
	# P3-2c — the engine calls the Kotlin `_gui_input(event: InputEvent)` for a click on this control, and `_draw`.
	panel.size = Vector2(64, 32)
	panel.position = Vector2(10, 10)
	panel.queue_redraw()
	await get_tree().process_frame
	for pressed in [true, false]:
		var click := InputEventMouseButton.new()
		click.button_index = MOUSE_BUTTON_RIGHT
		click.pressed = pressed
		click.position = Vector2(20, 20)
		click.global_position = Vector2(20, 20)
		get_viewport().push_input(click, true)
		await get_tree().process_frame
	var input := str(panel.call("kotlin_input"))
	print("BASE_B_INPUT ", input)
	_check(input.begins_with("clicks=1 button=%d" % MOUSE_BUTTON_RIGHT), "B", "the Kotlin _gui_input did not see the click: %s" % input)
	_check(int(input.get_slice("draws=", 1)) >= 1, "B", "the Kotlin _draw did not run: %s" % input)
	# Wrapper classes as plain parameters and returns: the right class, null, the wrong class, and a counted object
	# handed back (the caller's reference keeps it alive across the call).
	var probe_body := CharacterBody2D.new()
	probe_body.name = "ProbeBody"
	_check(panel.call("kotlin_body_name", probe_body) == "ProbeBody", "B", "a CharacterBody2D argument did not arrive")
	_check(panel.call("kotlin_body_name", null) == "none", "B", "a null CharacterBody2D? argument did not arrive as null")
	var wrong := Node2D.new()
	var refused = panel.callv("kotlin_body_name", [wrong])
	_check(refused == null, "B", "a Node2D was accepted as a CharacterBody2D: %s" % str(refused))
	wrong.free()
	probe_body.free()
	var texture := PlaceholderTexture2D.new()
	_check(panel.call("kotlin_echo_texture", texture) == texture, "B", "a Texture2D did not come back as itself")
	_check(texture.get_reference_count() == 1, "B", "the echoed texture keeps %d references" % texture.get_reference_count())
	var hint := -1
	for property in panel.get_property_list():
		if property["name"] == "target":
			hint = int(property["hint"])
	_check(hint == PROPERTY_HINT_NODE_TYPE, "B", "the Node export publishes hint %d" % hint)
	panel.free()
	marker.free()

# C — Node3D turning itself every frame.
func _group_3d() -> void:
	var script = load("res://scripts/spinner3d.kt")
	_check(script.get_instance_base_type() == "Node3D", "C", "base is %s" % script.get_instance_base_type())
	var spinner := Node3D.new()
	spinner.set_script(script)
	add_child(spinner)
	for i in 10:
		await get_tree().process_frame
	var yaw := float(spinner.call("kotlin_yaw"))
	print("BASE_C ", spinner.call("kotlin_state"), " yaw=", yaw)
	_check(yaw > 0.0 and is_equal_approx(yaw, spinner.rotation.y), "C", "yaw %s vs engine %s" % [yaw, spinner.rotation.y])
	spinner.free()

# D — a Kotlin custom Resource: new(), edit, save as .tres, reload uncached, read back through Kotlin, hand it to a
# resource export of another Kotlin script, and let it go.
func _group_resource() -> void:
	var script = load("res://scripts/kotlin_item.kt")
	_check(script.get_instance_base_type() == "Resource", "D", "base is %s" % script.get_instance_base_type())
	_check(script.get_global_name() == &"KotlinItem", "D", "global name is %s" % script.get_global_name())
	var item = script.new()
	_check(item is Resource and item.get_script() == script, "D", "new() gave %s" % str(item))
	if not (item is Resource):
		return
	item.set("title", "sword")
	item.set("power", 7)
	item.set("weight", 2.25)
	_check(ResourceSaver.save(item, ITEM_PATH) == OK, "D", "saving the item failed")
	var text := FileAccess.get_file_as_string(ITEM_PATH)
	_check(text.contains('path="res://scripts/kotlin_item.kt"') and text.contains('title = "sword"') and text.contains("power = 7"),
		"D", "the .tres does not carry the script and values:\n%s" % text)
	var tracker: WeakRef = weakref(item)
	item = null
	_check(tracker.get_ref() == null, "D", "the item outlived its last reference")
	var loaded = ResourceLoader.load(ITEM_PATH, "", ResourceLoader.CACHE_MODE_IGNORE)
	_check(loaded is Resource and loaded.get_script() == script, "D", "reloaded as %s" % str(loaded))
	if loaded == null:
		return
	_check(str(loaded.call("kotlin_describe")) == "sword:7", "D", "describe answered %s" % loaded.call("kotlin_describe"))
	_check(float(loaded.get("weight")) == 2.25, "D", "weight is %s" % loaded.get("weight"))
	print("BASE_D ", loaded.call("kotlin_state"))
	var holder := Node2D.new()
	holder.set_script(load("res://scripts/export_holder.kt"))
	add_child(holder)
	holder.set("style", loaded)
	_check(int(holder.call("kotlin_style_id")) == loaded.get_instance_id(), "D", "the holder's style is not the loaded item")
	holder.free()
	var loaded_tracker: WeakRef = weakref(loaded)
	loaded = null
	_check(loaded_tracker.get_ref() == null, "D", "the reloaded item outlived its references")
	DirAccess.remove_absolute(ProjectSettings.globalize_path(ITEM_PATH))

# E — a Control script refuses a Node2D host: the base is a contract, as it is for GDScript `extends Control`.
func _group_wrong_host() -> void:
	var host := Node2D.new()
	host.set_script(load("res://scripts/hud_panel.kt"))
	_check(host.get_script() == null, "E", "a Control script attached to a Node2D")
	host.free()
