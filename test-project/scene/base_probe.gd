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
	await _group_typed_exports()
	_group_nullable_values()
	_group_script_enums()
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

func _prop(object: Object, name: String) -> Dictionary:
	for property in object.get_property_list():
		if property["name"] == name:
			return property
	return {}

# F — exports typed as wrapper classes (P3-2d): metadata the Inspector filters on, class-checked writes, a resource
# lease taken and given back, Kotlin calls on the typed field, and a save → reload round trip.
func _group_typed_exports() -> void:
	var loadout := Node2D.new()
	loadout.set_script(load("res://scripts/loadout.kt"))
	loadout.name = "Loadout"
	add_child(loadout)
	var icon_info := _prop(loadout, "icon")
	var body_info := _prop(loadout, "body")
	_check(icon_info.get("hint") == PROPERTY_HINT_RESOURCE_TYPE and icon_info.get("hint_string") == "Texture2D"
			and icon_info.get("class_name") == &"Texture2D" and icon_info.get("type") == TYPE_OBJECT, "F", "icon metadata %s" % str(icon_info))
	_check(body_info.get("hint") == PROPERTY_HINT_NODE_TYPE and body_info.get("hint_string") == "CharacterBody2D", "F", "body metadata %s" % str(body_info))
	_check(_prop(loadout, "level").get("hint_string") == "PackedScene", "F", "level metadata %s" % str(_prop(loadout, "level")))
	var texture := PlaceholderTexture2D.new()
	texture.size = Vector2(48, 16)
	var before := texture.get_reference_count()
	loadout.set("icon", texture)
	# Counted before any `get()`: a Variant holding a RefCounted owns a reference of its own (see export_probe's _refs).
	var leased := texture.get_reference_count()
	_check(leased == before + 1 and loadout.get("icon") == texture, "F", "the icon lease: count %d → %d" % [before, leased])
	_check(int(loadout.call("kotlin_icon_width")) == 48, "F", "Kotlin read the icon width as %s" % loadout.call("kotlin_icon_width"))
	var settings := LabelSettings.new()
	loadout.set("icon", settings)
	var settings_refs := settings.get_reference_count()
	_check(settings_refs == 1 and loadout.get("icon") == texture, "F", "a LabelSettings was accepted as a Texture2D (%d refs)" % settings_refs)
	loadout.set("settings", settings)
	_check(loadout.get("settings") == settings, "F", "settings did not land")
	loadout.call("kotlin_set_icon", null)
	_check(loadout.get("icon") == null and texture.get_reference_count() == before, "F",
		"clearing the icon from Kotlin left %d references" % texture.get_reference_count())
	loadout.call("kotlin_set_icon", texture)
	_check(texture.get_reference_count() == before + 1, "F", "a Kotlin-side write did not take the lease")
	loadout.set("level", load("res://scene/room_a.tscn"))
	var children := int(loadout.call("kotlin_spawn"))
	_check(children == 1 and loadout.get_child_count() == 1, "F", "the PackedScene export did not instantiate: %d" % children)
	var body := CharacterBody2D.new()
	body.name = "Rider"
	add_child(body)
	var stray := Node2D.new()
	add_child(stray)
	loadout.set("body", stray)
	_check(loadout.get("body") == null, "F", "a Node2D was accepted as a CharacterBody2D")
	loadout.set("body", body)
	_check(loadout.call("kotlin_body_name") == "Rider", "F", "the body export reads %s" % loadout.call("kotlin_body_name"))
	# P5-13 — containers of a Node class as exports: typed metadata, set/get, per-element class check, empty slots.
	var riders_info := _prop(loadout, "riders")
	_check(riders_info.get("type") == TYPE_ARRAY and riders_info.get("hint") == PROPERTY_HINT_TYPE_STRING
			and riders_info.get("hint_string") == "24/34:CharacterBody2D", "F", "riders metadata %s" % str(riders_info))
	var zones_info := _prop(loadout, "zones")
	_check(zones_info.get("type") == TYPE_DICTIONARY and zones_info.get("hint") == PROPERTY_HINT_TYPE_STRING
			and zones_info.get("hint_string") == "4:;24/34:Area2D", "F", "zones metadata %s" % str(zones_info))
	body.velocity = Vector2(7, 0)
	loadout.set("riders", [body])
	_check(loadout.call("kotlin_riders") == "Rider:7", "F", "Kotlin read the riders as %s" % loadout.call("kotlin_riders"))
	var riders_back: Array = loadout.get("riders")
	_check(riders_back.size() == 1 and riders_back[0] == body and riders_back.is_typed()
			and riders_back.get_typed_class_name() == &"CharacterBody2D", "F", "the riders read back as %s" % str(riders_back))
	loadout.set("riders", [body, stray])
	_check(loadout.call("kotlin_riders") == "Rider:7", "F", "a Node2D was accepted into List<CharacterBody2D>: %s" % loadout.call("kotlin_riders"))
	# The same rule every object-container export has (List<Node> included): an empty slot is refused, not stored.
	loadout.set("riders", [body, null])
	_check(loadout.call("kotlin_riders") == "Rider:7", "F", "a null slot was accepted into List<CharacterBody2D>: %s" % loadout.call("kotlin_riders"))
	# P5-23 — declared nullable elements: the empty slot is kept as a Kotlin null, a wrong class is still refused.
	var squad_info := _prop(loadout, "squad")
	_check(squad_info.get("hint_string") == "24/34:CharacterBody2D", "F", "squad metadata %s" % str(squad_info))
	loadout.set("squad", [body, null])
	_check(loadout.call("kotlin_squad") == "Rider,<empty>", "F", "Kotlin read the squad as %s" % loadout.call("kotlin_squad"))
	var squad_back: Array = loadout.get("squad")
	_check(squad_back.size() == 2 and squad_back[0] == body and squad_back[1] == null and squad_back.is_typed(), "F",
		"the squad read back as %s" % str(squad_back))
	loadout.set("squad", [null, stray])
	_check(loadout.call("kotlin_squad") == "Rider,<empty>", "F", "a Node2D was accepted into List<CharacterBody2D?>: %s" % loadout.call("kotlin_squad"))
	loadout.set("posts", {"a": null, "b": stray})
	_check(loadout.call("kotlin_posts") == "a=<empty>,b=" + str(stray.name), "F", "Kotlin read the posts as %s" % loadout.call("kotlin_posts"))
	var zone := Area2D.new()
	zone.name = "Gate"
	add_child(zone)
	loadout.set("zones", {"gate": zone})
	_check(loadout.call("kotlin_zones") == "gate=Gate:true", "F", "Kotlin read the zones as %s" % loadout.call("kotlin_zones"))
	var zones_back: Dictionary = loadout.get("zones")
	_check(zones_back.size() == 1 and zones_back["gate"] == zone, "F", "the zones read back as %s" % str(zones_back))
	loadout.set("zones", {"gate": zone, "bad": body})
	_check(loadout.call("kotlin_zones") == "gate=Gate:true", "F", "a CharacterBody2D was accepted into Map<String, Area2D>: %s" % loadout.call("kotlin_zones"))
	# P3-2e — a script class as an export and as parameters/returns.
	var item_info := _prop(loadout, "item")
	_check(item_info.get("hint") == PROPERTY_HINT_RESOURCE_TYPE and item_info.get("hint_string") == "KotlinItem"
			and item_info.get("class_name") == &"KotlinItem", "F", "item metadata %s" % str(item_info))
	var item = load("res://scripts/kotlin_item.kt").new()
	item.set("title", "bow")
	item.set("power", 3)
	var item_before: int = item.get_reference_count()
	loadout.set("item", item)
	var item_leased: int = item.get_reference_count()
	_check(item_leased == item_before + 1, "F", "the item lease: %d → %d" % [item_before, item_leased])
	_check(loadout.call("kotlin_item_describe") == "bow:3", "F", "Kotlin called the item as %s" % loadout.call("kotlin_item_describe"))
	_check(loadout.call("kotlin_item_back") == item, "F", "the item did not come back as itself")
	var plain := Resource.new()
	loadout.set("item", plain)
	_check(loadout.call("kotlin_item_back") == item, "F", "a plain Resource was accepted as a KotlinItem")
	var refused_item = loadout.callv("kotlin_equip", [plain])
	_check(refused_item == null and loadout.call("kotlin_item_back") == item, "F", "kotlin_equip accepted a plain Resource")
	_check(loadout.call("kotlin_equip", null) == "none" and item.get_reference_count() == item_before, "F",
		"equipping null left %d references" % item.get_reference_count())
	# P5-8 — the same three kinds as signal arguments, emitted from Kotlin and received by GDScript as themselves.
	loadout.set("item", item)
	loadout.set("icon", texture)
	loadout.set("body", body)
	var announced := []
	loadout.connect("equipped", func(gear, picture, rider): announced.append([gear, picture, rider]))
	_check(loadout.call("kotlin_announce") == true, "F", "kotlin_announce had something unset")
	_check(announced.size() == 1 and announced[0][0] == item and announced[0][1] == texture and announced[0][2] == body,
		"F", "the equipped signal delivered %s" % str(announced))
	announced.clear()  # the array holds a reference to each delivered object; the count checks below are the property's
	var signal_args := []
	for info in loadout.get_signal_list():
		if info["name"] == "equipped":
			for arg in info["args"]:
				signal_args.append([arg["name"], arg["type"]])
	_check(signal_args == [["gear", TYPE_OBJECT], ["picture", TYPE_OBJECT], ["rider", TYPE_OBJECT]], "F",
		"equipped publishes %s" % str(signal_args))
	loadout.set("item", null)
	# P5-9 — containers of wrapper and script classes cross as method parameters and returns.
	var small := PlaceholderTexture2D.new()
	small.size = Vector2(8, 8)
	_check(loadout.call("kotlin_icon_widths", [texture, small]) == [48, 8], "F", "icon widths %s" % str(loadout.call("kotlin_icon_widths", [texture, small])))
	var reversed_icons = loadout.call("kotlin_icons_reversed", [texture, small])
	_check(reversed_icons is Array and reversed_icons.size() == 2 and reversed_icons[0] == small and reversed_icons[1] == texture,
		"F", "reversed icons %s" % str(reversed_icons))
	reversed_icons = null
	var refused_icons = loadout.callv("kotlin_icon_widths", [[texture, LabelSettings.new()]])
	_check(refused_icons == null, "F", "a LabelSettings inside List<Texture2D> was accepted: %s" % str(refused_icons))
	var second_body := CharacterBody2D.new()
	second_body.name = "Pillion"
	add_child(second_body)
	_check(loadout.call("kotlin_body_names", {"front": body, "back": second_body}) == "back=Pillion,front=Rider", "F",
		"body names %s" % loadout.call("kotlin_body_names", {"front": body, "back": second_body}))
	second_body.free()
	var bow = load("res://scripts/kotlin_item.kt").new()
	bow.set("title", "bow")
	bow.set("power", 3)
	var axe = load("res://scripts/kotlin_item.kt").new()
	axe.set("title", "axe")
	axe.set("power", 5)
	_check(loadout.call("kotlin_items_power", [bow, axe]) == 8, "F", "items power %s" % str(loadout.call("kotlin_items_power", [bow, axe])))
	var by_title = loadout.call("kotlin_items_by_title", [bow, axe])
	_check(by_title is Dictionary and by_title.get("bow") == bow and by_title.get("axe") == axe, "F", "items by title %s" % str(by_title))
	by_title = null
	var refused_items = loadout.callv("kotlin_items_power", [[bow, Resource.new()]])
	_check(refused_items == null, "F", "a plain Resource inside List<KotlinItem> was accepted: %s" % str(refused_items))
	var hero := CharacterBody2D.new()
	hero.set_script(load("res://scripts/hero_body.kt"))
	hero.set("speed", 33.0)
	_check(float(loadout.call("kotlin_hero_speed", hero)) == 33.0, "F", "a HeroBody argument read speed %s" % loadout.call("kotlin_hero_speed", hero))
	hero.free()
	# P5-12 — a Script export: metadata, a Kotlin read through the typed field, a refused non-script, and a lease.
	var behaviour_info := _prop(loadout, "behaviour")
	_check(behaviour_info.get("hint") == PROPERTY_HINT_RESOURCE_TYPE and behaviour_info.get("hint_string") == "Script", "F",
		"behaviour metadata %s" % str(behaviour_info))
	var player_script = load("res://scripts/player.kt")
	var script_refs: int = player_script.get_reference_count()
	loadout.set("behaviour", player_script)
	_check(player_script.get_reference_count() == script_refs + 1, "F", "the Script export took %d references" % (player_script.get_reference_count() - script_refs))
	_check(loadout.call("kotlin_behaviour") == "base=Node2D global= tool=false", "F", "behaviour answered %s" % loadout.call("kotlin_behaviour"))
	loadout.set("behaviour", load("res://scripts/syntax_store.kt"))
	_check(loadout.call("kotlin_behaviour") == "base=Object global=SyntaxStore tool=false", "F", "behaviour answered %s" % loadout.call("kotlin_behaviour"))
	loadout.set("behaviour", texture)
	_check(str(loadout.call("kotlin_behaviour")).ends_with("global=SyntaxStore tool=false"), "F", "a Texture2D was accepted as a Script")
	loadout.set("behaviour", null)
	_check(loadout.call("kotlin_behaviour") == "none" and player_script.get_reference_count() == script_refs, "F", "clearing the Script export")
	# Save → reload: the resource is embedded, the node reference is a NodePath, both come back typed.
	var root := Node2D.new()
	root.name = "Root"
	var copy := Node2D.new()
	copy.name = "Loadout"
	copy.set_script(load("res://scripts/loadout.kt"))
	root.add_child(copy)
	copy.owner = root
	var rider := CharacterBody2D.new()
	rider.name = "Rider"
	root.add_child(rider)
	rider.owner = root
	copy.set("icon", texture)
	copy.set("body", rider)
	var gate := Area2D.new()
	gate.name = "Gate"
	root.add_child(gate)
	gate.owner = root
	gate.monitoring = false
	copy.set("riders", [rider])
	copy.set("squad", [null, rider])
	copy.set("zones", {"gate": gate})
	var packed := PackedScene.new()
	_check(packed.pack(root) == OK, "F", "packing failed")
	_check(ResourceSaver.save(packed, "user://base_probe_loadout.tscn") == OK, "F", "saving failed")
	root.free()
	packed = null
	var reloaded = ResourceLoader.load("user://base_probe_loadout.tscn", "", ResourceLoader.CACHE_MODE_IGNORE).instantiate()
	add_child(reloaded)
	var again = reloaded.get_node("Loadout")
	print("BASE_F reloaded ", again.call("kotlin_state"))
	_check(again.get("icon") is Texture2D and int(again.call("kotlin_icon_width")) == 48, "F", "the icon did not reload")
	_check(again.call("kotlin_body_name") == "Rider" and again.get("body") == reloaded.get_node("Rider"), "F", "the body did not reload")
	_check(again.call("kotlin_squad") == "<empty>,Rider" and again.get("squad")[1] == reloaded.get_node("Rider"), "F",
		"the squad reloaded as %s" % again.call("kotlin_squad"))
	_check(again.call("kotlin_riders") == "Rider:0" and again.get("riders")[0] == reloaded.get_node("Rider"), "F",
		"the riders reloaded as %s" % again.call("kotlin_riders"))
	_check(again.call("kotlin_zones") == "gate=Gate:false" and again.get("zones")["gate"] == reloaded.get_node("Gate"), "F",
		"the zones reloaded as %s" % again.call("kotlin_zones"))
	reloaded.free()
	DirAccess.remove_absolute(ProjectSettings.globalize_path("user://base_probe_loadout.tscn"))
	print("BASE_F ", loadout.call("kotlin_state"))
	loadout.free()
	_check(texture.get_reference_count() == before, "F", "freeing the node left %d references on the icon" % texture.get_reference_count())
	body.free()
	stray.free()
	zone.free()

# H — a script enum class (P5-14): INT on the engine side, the entry's ordinal; the export is the Inspector's enum
# drop-down; an ordinal the enum lacks is refused as an argument and as a write.
func _group_script_enums() -> void:
	var loadout := Node2D.new()
	loadout.set_script(load("res://scripts/loadout.kt"))
	add_child(loadout)
	var info := _prop(loadout, "stance")
	_check(info.get("type") == TYPE_INT and info.get("hint") == PROPERTY_HINT_ENUM
			and info.get("hint_string") == "IDLE:0,GUARD:1,CHARGE:2", "H", "stance metadata %s" % str(info))
	_check(loadout.get("stance") == 1 and loadout.call("kotlin_stance") == "GUARD", "H", "the default reads %s" % str(loadout.get("stance")))
	_check(loadout.property_get_revert("stance") == 1, "H", "the revert is %s" % str(loadout.property_get_revert("stance")))
	loadout.set("stance", 2)
	_check(loadout.call("kotlin_stance") == "CHARGE" and loadout.get("stance") == 2, "H", "set 2 reads %s" % loadout.call("kotlin_stance"))
	loadout.set("stance", 3)
	loadout.set("stance", -1)
	loadout.set("stance", "GUARD")
	_check(loadout.call("kotlin_stance") == "CHARGE", "H", "an ordinal the enum lacks was written: %s" % loadout.call("kotlin_stance"))
	_check(loadout.call("kotlin_next_stance", 0) == 1 and loadout.call("kotlin_next_stance", 2) == 0
			and loadout.call("kotlin_next_stance", 1, 2) == 0, "H", "kotlin_next_stance answered %s" % str(loadout.call("kotlin_next_stance", 0)))
	_check(typeof(loadout.call("kotlin_next_stance", 0)) == TYPE_INT, "H", "the return is not an int")
	# Matrix 1.12 (P5-99) — the enum as GDScript publishes one: a script constant `Stance = {IDLE: 0, …}`, and
	# `CLASS_IS_ENUM` + `Loadout.Stance` on the export, the parameter and the return, on both method-list channels.
	var loadout_script = load("res://scripts/loadout.kt")
	var constants: Dictionary = loadout_script.get_script_constant_map()
	_check(constants.get("Stance") == {"IDLE": 0, "GUARD": 1, "CHARGE": 2}, "H", "the script constants are %s" % str(constants))
	var stance_info := _prop(loadout, "stance")
	_check((stance_info.get("usage", 0) & PROPERTY_USAGE_CLASS_IS_ENUM) != 0 and stance_info.get("class_name") == &"Loadout.Stance"
		and stance_info.get("hint") == PROPERTY_HINT_ENUM, "H", "the stance export metadata is %s" % str(stance_info))
	var enum_channels := 0
	for channel in [loadout.get_method_list(), loadout_script.get_script_method_list()]:
		for entry in channel:
			if entry["name"] == "kotlin_next_stance":
				enum_channels += 1
				var arg: Dictionary = entry["args"][0]
				var ret: Dictionary = entry["return"]
				_check((arg["usage"] & PROPERTY_USAGE_CLASS_IS_ENUM) != 0 and arg["class_name"] == &"Loadout.Stance"
					and (ret["usage"] & PROPERTY_USAGE_CLASS_IS_ENUM) != 0 and ret["class_name"] == &"Loadout.Stance"
					and (entry["args"][1]["usage"] & PROPERTY_USAGE_CLASS_IS_ENUM) == 0, "H",
					"kotlin_next_stance enum metadata %s" % str(entry))
	_check(enum_channels == 2, "H", "kotlin_next_stance was found on %d method-list channels, expected 2" % enum_channels)
	# Matrix 2.9 (P5-103) — reference exports with author accessors: the setter body runs (and may veto), and the
	# property owns exactly what the field ends up holding — one reference, given back on replace/clear, none taken
	# for a vetoed value — whether the write came from the engine's `set` or from Kotlin.
	var look := LabelSettings.new()
	look.font_size = 12
	var look_refs: int = look.get_reference_count()
	loadout.set("theme", look)
	_check(look.get_reference_count() == look_refs + 1 and loadout.get("theme") == look, "H",
		"the counting setter did not leave one owned reference: %d -> %d" % [look_refs, look.get_reference_count()])
	var huge := LabelSettings.new()
	huge.font_size = 200
	var huge_refs: int = huge.get_reference_count()
	loadout.set("plate", huge)
	_check(huge.get_reference_count() == huge_refs and loadout.get("plate") == null, "H",
		"a vetoed value was stored or leased: refs %d -> %d plate=%s" % [huge_refs, huge.get_reference_count(), str(loadout.get("plate"))])
	loadout.set("plate", look)
	_check(look.get_reference_count() == look_refs + 2, "H", "the vetoing setter did not lease the accepted value: %d" % look.get_reference_count())
	loadout.call("kotlin_set_theme", null)
	loadout.set("plate", null)
	_check(look.get_reference_count() == look_refs, "H", "clearing through Kotlin and set did not give the references back: %d" % look.get_reference_count())
	var token := RefCounted.new()
	var token_refs: int = token.get_reference_count()
	loadout.set("badge", token)
	_check(token.get_reference_count() == token_refs + 1 and loadout.get("badge") == token, "H",
		"the getter-only reference export did not own its value: %d" % token.get_reference_count())
	var kept := LabelSettings.new()
	kept.font_size = 33
	var weak_kept: WeakRef = weakref(kept)
	loadout.call("kotlin_set_theme", kept)
	kept = null
	_check(weak_kept.get_ref() != null and loadout.call("kotlin_accessor_state") == "themeSets=3 vetoed=1 theme=33 plate=null badge=true", "H",
		"the accessor exports answered %s (kept alive: %s)" % [loadout.call("kotlin_accessor_state"), weak_kept.get_ref() != null])
	loadout.set("badge", null)
	_check(token.get_reference_count() == token_refs, "H", "clearing the getter-only export kept a reference: %d" % token.get_reference_count())
	# Matrix 1.12 (P5-100) — a nested enum (`Loadout.Gait`) and one with a constructor (`Grade(val cost)`): ENUM
	# exports, ordinal parameters/returns, refused out-of-range ordinals, and both in the constant map.
	_check(constants.get("Gait") == {"WALK": 0, "RUN": 1} and constants.get("Grade") == {"BRONZE": 0, "SILVER": 1, "GOLD": 2}, "H",
		"the nested/constructor enums are not constants: %s" % str(constants))
	var gait_info := _prop(loadout, "gait")
	var grade_info := _prop(loadout, "grade")
	_check(gait_info.get("hint_string") == "WALK:0,RUN:1" and gait_info.get("class_name") == &"Loadout.Gait"
		and grade_info.get("hint_string") == "BRONZE:0,SILVER:1,GOLD:2" and grade_info.get("class_name") == &"Loadout.Grade", "H",
		"the nested/constructor enum exports are %s / %s" % [str(gait_info), str(grade_info)])
	_check(loadout.get("gait") == 1 and loadout.get("grade") == 1, "H", "the enum defaults read %s / %s" % [loadout.get("gait"), loadout.get("grade")])
	loadout.set("gait", 0)
	loadout.set("grade", 2)
	loadout.set("grade", 3)
	_check(loadout.call("kotlin_grades") == "gait=WALK grade=GOLD:20", "H", "the enum writes left %s" % loadout.call("kotlin_grades"))
	_check(loadout.call("kotlin_faster", 0) == 1 and loadout.call("kotlin_grade_cost", 2) == 20 and loadout.call("kotlin_next_grade") == 1
		and loadout.call("kotlin_next_grade", 2) == 0, "H", "the enum calls answered %s / %s / %s" % [
			loadout.call("kotlin_faster", 0), loadout.call("kotlin_grade_cost", 2), loadout.call("kotlin_next_grade")])
	_check(loadout.call("kotlin_stance_or") == "CHARGE" and loadout.call("kotlin_stance_or", 0) == "IDLE", "H",
		"kotlin_stance_or answered %s" % loadout.call("kotlin_stance_or"))
	var refused = loadout.callv("kotlin_next_stance", [7])
	_check(refused == null, "H", "an ordinal the enum lacks reached the body: %s" % str(refused))
	var method := {}
	for entry in loadout.get_method_list():
		if entry["name"] == "kotlin_stance_or":
			method = entry
	_check(method.get("default_args", []) == [2] and method["args"][0]["type"] == TYPE_INT and method["return"]["type"] == TYPE_STRING,
		"H", "kotlin_stance_or metadata %s" % str(method))
	# P5-27 — a StringName export: STRING_NAME metadata with no hint (GDScript's own), either text spelling written,
	# a real StringName read back, anything else refused.
	var tag_info := _prop(loadout, "tag")
	_check(tag_info.get("type") == TYPE_STRING_NAME and tag_info.get("hint") == PROPERTY_HINT_NONE, "H", "tag metadata %s" % str(tag_info))
	_check(typeof(loadout.get("tag")) == TYPE_STRING_NAME and loadout.get("tag") == &"idle", "H", "the default tag reads %s" % str(loadout.get("tag")))
	_check(loadout.property_get_revert("tag") == &"idle", "H", "the tag revert is %s" % str(loadout.property_get_revert("tag")))
	loadout.set("tag", "run")
	_check(loadout.call("kotlin_tag") == "tag=run" and typeof(loadout.get("tag")) == TYPE_STRING_NAME, "H", "a String write read back as %s" % str(loadout.get("tag")))
	loadout.set("tag", &"walk")
	loadout.set("tag", 5)
	_check(loadout.call("kotlin_tag") == "tag=walk", "H", "the tag is %s after a StringName and an int write" % loadout.call("kotlin_tag"))
	# P5-28 — StringName containers: typed metadata, either spelling written, real StringNames read and returned.
	_check(_prop(loadout, "moods").get("hint_string") == "21:" and _prop(loadout, "nicknames").get("hint_string") == "4:;21:", "H",
		"StringName container metadata %s / %s" % [_prop(loadout, "moods"), _prop(loadout, "nicknames")])
	loadout.set("moods", ["calm", &"angry"])
	loadout.set("nicknames", {"b": "bob", "a": &"amy"})
	_check(loadout.call("kotlin_moods") == "calm,angry|a=amy,b=bob", "H", "Kotlin read the names as %s" % loadout.call("kotlin_moods"))
	var moods_back: Array = loadout.get("moods")
	_check(moods_back.is_typed() and moods_back.get_typed_builtin() == TYPE_STRING_NAME and typeof(moods_back[1]) == TYPE_STRING_NAME,
		"H", "the moods read back as %s" % str(moods_back))
	loadout.set("moods", [1])
	_check(loadout.call("kotlin_moods").begins_with("calm,angry|"), "H", "an int was accepted into List<StringName>")
	var reversed: Array = loadout.call("kotlin_reverse_names", ["x", &"y"])
	_check(reversed == [&"y", &"x"] and typeof(reversed[0]) == TYPE_STRING_NAME, "H", "kotlin_reverse_names answered %s" % str(reversed))
	var upper: Dictionary = loadout.call("kotlin_name_map", {"k": "v"})
	_check(upper.get("k") == &"V" and typeof(upper.get("k")) == TYPE_STRING_NAME, "H", "kotlin_name_map answered %s" % str(upper))
	# P5-30 — Int and Float: INT/FLOAT on the engine side, an out-of-range INT refused, a FLOAT narrowed.
	_check(_prop(loadout, "lives").get("type") == TYPE_INT and _prop(loadout, "pace").get("type") == TYPE_FLOAT, "H",
		"Int/Float metadata %s / %s" % [_prop(loadout, "lives"), _prop(loadout, "pace")])
	_check(loadout.get("lives") == 3 and loadout.get("pace") == 1.5, "H", "the Int/Float defaults read %s / %s" % [loadout.get("lives"), loadout.get("pace")])
	loadout.set("lives", 7)
	loadout.set("lives", 1 << 40)
	_check(loadout.get("lives") == 7, "H", "an INT outside Int's range was written: %s" % str(loadout.get("lives")))
	loadout.set("pace", 0.1)
	_check(loadout.get("pace") != 0.1 and is_equal_approx(loadout.get("pace"), 0.1), "H", "the Float was not narrowed: %s" % str(loadout.get("pace")))
	_check(loadout.call("kotlin_int_math", 6) == 24 and loadout.call("kotlin_int_math", 6, 5) == 30, "H",
		"kotlin_int_math answered %s / %s" % [loadout.call("kotlin_int_math", 6), loadout.call("kotlin_int_math", 6, 5)])
	var too_big = loadout.callv("kotlin_int_math", [1 << 40])
	_check(too_big == null, "H", "an INT outside Int's range reached the body: %s" % str(too_big))
	_check(loadout.call("kotlin_float_half", 3.0) == 1.5 and typeof(loadout.call("kotlin_float_half", 3.0)) == TYPE_FLOAT, "H",
		"kotlin_float_half answered %s" % str(loadout.call("kotlin_float_half", 3.0)))
	for entry in loadout.get_method_list():
		if entry["name"] == "kotlin_int_math":
			_check(entry["default_args"] == [4] and entry["args"][0]["type"] == TYPE_INT and entry["return"]["type"] == TYPE_INT, "H",
				"kotlin_int_math metadata %s" % str(entry))
	# Matrix 2.6 — Short and Byte: INT metadata, defaults, an out-of-range INT refused on the property and the call.
	_check(_prop(loadout, "tier").get("type") == TYPE_INT and _prop(loadout, "flags").get("type") == TYPE_INT, "H",
		"Short/Byte metadata %s / %s" % [_prop(loadout, "tier"), _prop(loadout, "flags")])
	_check(loadout.get("tier") == 2 and loadout.get("flags") == -3, "H", "the Short/Byte defaults read %s / %s" % [loadout.get("tier"), loadout.get("flags")])
	loadout.set("tier", 32767)
	loadout.set("tier", 32768)
	loadout.set("flags", -128)
	loadout.set("flags", 128)
	_check(loadout.get("tier") == 32767 and loadout.get("flags") == -128, "H",
		"Short/Byte edges or out-of-range writes left %s / %s" % [loadout.get("tier"), loadout.get("flags")])
	_check(loadout.call("kotlin_narrow").ends_with("tier=32767 flags=-128"), "H", "Kotlin read %s" % loadout.call("kotlin_narrow"))
	_check(loadout.call("kotlin_short_sum", 5) == 105 and loadout.call("kotlin_short_sum", 5, -10) == -5, "H",
		"kotlin_short_sum answered %s / %s" % [loadout.call("kotlin_short_sum", 5), loadout.call("kotlin_short_sum", 5, -10)])
	_check(loadout.callv("kotlin_short_sum", [40000]) == null, "H", "an INT outside Short's range reached the body")
	var byte_refused = loadout.callv("kotlin_byte_negate", [200])
	_check(loadout.call("kotlin_byte_negate", 7) == -7 and byte_refused == null, "H",
		"kotlin_byte_negate answered %s / %s" % [loadout.call("kotlin_byte_negate", 7), str(byte_refused)])
	for entry in loadout.get_method_list():
		if entry["name"] == "kotlin_short_sum":
			_check(entry["default_args"] == [100] and entry["args"][0]["type"] == TYPE_INT and entry["return"]["type"] == TYPE_INT, "H",
				"kotlin_short_sum metadata %s" % str(entry))
	# Matrix 2.6 — List/Map of Int, Short, Byte, Float on the method channel: values in, values out, one
	# out-of-range element refusing the whole container.
	_check(loadout.call("kotlin_int_list_sum", [1, 2, 3]) == 6, "H", "kotlin_int_list_sum answered %s" % str(loadout.call("kotlin_int_list_sum", [1, 2, 3])))
	var int_list_refused = loadout.callv("kotlin_int_list_sum", [[1, 1 << 40]])
	_check(int_list_refused == null, "H", "an out-of-range Int element reached the body: %s" % str(int_list_refused))
	var doubled = loadout.call("kotlin_byte_list_double", [1, -3, 60])
	_check(doubled == [2, -6, 120] and typeof(doubled[0]) == TYPE_INT, "H", "kotlin_byte_list_double answered %s" % str(doubled))
	var byte_list_refused = loadout.callv("kotlin_byte_list_double", [[1, 200]])
	_check(byte_list_refused == null, "H", "an out-of-range Byte element reached the body: %s" % str(byte_list_refused))
	var bumped = loadout.call("kotlin_short_map_bump", {"a": 1, "b": -2})
	_check(bumped == {"a": 2, "b": -1}, "H", "kotlin_short_map_bump answered %s" % str(bumped))
	var short_map_refused = loadout.callv("kotlin_short_map_bump", [{"a": 40000}])
	_check(short_map_refused == null, "H", "an out-of-range Short value reached the body: %s" % str(short_map_refused))
	var halves = loadout.call("kotlin_float_list_half", [3.0, 1])
	_check(halves == [1.5, 0.5] and typeof(halves[1]) == TYPE_FLOAT, "H", "kotlin_float_list_half answered %s" % str(halves))
	_check(loadout.call("kotlin_int_map_total", {"x": 4, "y": 5}) == 9, "H", "kotlin_int_map_total answered %s" % str(loadout.call("kotlin_int_map_total", {"x": 4, "y": 5})))
	var echoed = loadout.call("kotlin_float_map_echo", {"p": 0.1})
	_check(echoed is Dictionary and echoed["p"] != 0.1 and is_equal_approx(echoed["p"], 0.1), "H", "the Float map was not narrowed: %s" % str(echoed))
	for entry in loadout.get_method_list():
		if entry["name"] == "kotlin_byte_list_double":
			_check(entry["args"][0]["type"] == TYPE_ARRAY and entry["return"]["type"] == TYPE_ARRAY, "H", "kotlin_byte_list_double metadata %s" % str(entry))
	# Matrix 2.6 — nullable Int/Float/List<Byte>: null both ways, a value by the non-null rule, published as Variant.
	_check(loadout.call("kotlin_maybe_int", null) == null and loadout.call("kotlin_maybe_int", 4) == 5, "H",
		"kotlin_maybe_int answered %s / %s" % [str(loadout.call("kotlin_maybe_int", null)), str(loadout.call("kotlin_maybe_int", 4))])
	var maybe_refused = loadout.callv("kotlin_maybe_int", [1 << 40])
	_check(maybe_refused == null, "H", "an out-of-range Int? reached the body: %s" % str(maybe_refused))
	_check(loadout.call("kotlin_maybe_bytes", null) == -1 and loadout.call("kotlin_maybe_bytes", [1, 2]) == 2, "H",
		"kotlin_maybe_bytes answered %s / %s" % [loadout.call("kotlin_maybe_bytes", null), loadout.call("kotlin_maybe_bytes", [1, 2])])
	_check(loadout.call("kotlin_maybe_float") == "none" and loadout.call("kotlin_maybe_float", 0.5) == "0.5", "H",
		"kotlin_maybe_float answered %s / %s" % [loadout.call("kotlin_maybe_float"), loadout.call("kotlin_maybe_float", 0.5)])
	for entry in loadout.get_method_list():
		if entry["name"] == "kotlin_maybe_int":
			_check(entry["args"][0]["type"] == TYPE_NIL and entry["return"]["type"] == TYPE_NIL, "H", "kotlin_maybe_int metadata %s" % str(entry))
	# Matrix 1.13 — a Signal value both ways: read in Kotlin, built in Kotlin, emitted and connected through it.
	var pinger := Node.new()
	pinger.add_user_signal("probe_ping", [{"name": "value", "type": TYPE_INT}])
	add_child(pinger)
	var ping := Signal(pinger, "probe_ping")
	_check(loadout.call("kotlin_signal_info", ping) == "probe_ping@Node null=false", "H", "kotlin_signal_info answered %s" % loadout.call("kotlin_signal_info", ping))
	_check(loadout.call("kotlin_signal_info", Signal()) == "@none null=true", "H", "an empty Signal read as %s" % loadout.call("kotlin_signal_info", Signal()))
	var built = loadout.call("kotlin_signal_of", pinger)
	_check(built is Signal and built.get_name() == &"renamed" and built.get_object() == pinger, "H", "kotlin_signal_of answered %s" % str(built))
	var pinged := []
	ping.connect(func(value): pinged.append(value))
	loadout.call("kotlin_signal_emit", ping, 7)
	_check(pinged == [7], "H", "the Kotlin emission through the Signal value arrived as %s" % str(pinged))
	var connection = loadout.call("kotlin_signal_listen", ping)
	pinger.emit_signal("probe_ping", 5)
	_check(connection is int and connection > 0 and loadout.call("kotlin_heard") == 5, "H",
		"kotlin_signal_listen answered %s and Kotlin heard %s" % [str(connection), str(loadout.call("kotlin_heard"))])
	var signal_refused = loadout.callv("kotlin_signal_info", [Callable()])
	_check(signal_refused == null, "H", "a Callable reached a GodotSignal parameter: %s" % str(signal_refused))
	pinger.queue_free()
	# Matrix 2.14 (P5-70) — Any? (Variant) in and out: each Variant arrives as its Kotlin value, and comes back equal.
	var samples := [null, 7, 2.5, true, "text", &"name", Vector2(1, -2), [1, 2, 3], {"a": 1}, loadout]
	var kinds := []
	for sample in samples:
		kinds.append(loadout.call("kotlin_variant_kind", sample))
	_check(kinds == ["null", "Long:7", "Double:2.5", "Boolean:true", "String:text", "StringName:name", "Vector2:1.0,-2.0",
			"List:3", "Map:1", "Object:Node2D"], "H", "the Any? parameter read %s" % str(kinds))
	for sample in samples:
		var back = loadout.call("kotlin_variant_echo", sample)
		_check(typeof(back) == typeof(sample) and back == sample, "H", "Any? echo of %s came back as %s" % [str(sample), str(back)])
	for entry in loadout.get_method_list():
		if entry["name"] == "kotlin_variant_echo":
			_check(entry["args"][0]["type"] == TYPE_NIL and entry["return"]["type"] == TYPE_NIL, "H", "kotlin_variant_echo metadata %s" % str(entry))
	# Matrix 2.14 (P5-71) — a script's own _get/_set answer the names it does not declare.
	var dynamic := Node2D.new()
	dynamic.set_script(load("res://scripts/dynamic_store.kt"))
	add_child(dynamic)
	_check(dynamic.get("dyn_speed") == "unset", "H", "_get answered %s before any _set" % str(dynamic.get("dyn_speed")))
	dynamic.set("dyn_speed", 12)
	dynamic.set("dyn_where", Vector2(3, 4))
	_check(dynamic.get("dyn_speed") == 12 and dynamic.get("dyn_where") == Vector2(3, 4), "H",
		"_set/_get round trip read %s / %s" % [str(dynamic.get("dyn_speed")), str(dynamic.get("dyn_where"))])
	dynamic.set("other", 5)
	_check(dynamic.get("other") == null and dynamic.call("kotlin_bag") == "dyn_speed=12,dyn_where=Vector2(x=3.0, y=4.0)", "H",
		"a declined name was stored: %s / %s" % [str(dynamic.get("other")), dynamic.call("kotlin_bag")])
	dynamic.set("real", 3)
	_check(dynamic.get("real") == 3, "H", "the declared export stopped working beside _get/_set: %s" % str(dynamic.get("real")))
	_check(dynamic.get("kotlin_bag") is Callable, "H", "a method name no longer answers its handle before _get")
	dynamic.queue_free()
	# Matrix 2.6 (P5-86) — UInt/UByte/ULong: INT metadata, defaults, bounds on writes and calls, a default argument.
	_check(_prop(loadout, "mask").get("type") == TYPE_INT and loadout.get("mask") == 7 and loadout.get("big") == 5, "H",
		"unsigned exports read %s / %s" % [str(loadout.get("mask")), str(loadout.get("big"))])
	loadout.set("mask", 4294967295)
	loadout.set("mask", -1)
	loadout.set("mask", 4294967296)
	loadout.set("big", 9000000000000000000)
	loadout.set("big", -5)
	_check(loadout.call("kotlin_unsigned") == "mask=4294967295 big=9000000000000000000", "H", "unsigned bounds left %s" % loadout.call("kotlin_unsigned"))
	_check(loadout.call("kotlin_uint_add", 5) == 15 and loadout.call("kotlin_uint_add", 5, 6) == 11, "H",
		"kotlin_uint_add answered %s / %s" % [loadout.call("kotlin_uint_add", 5), loadout.call("kotlin_uint_add", 5, 6)])
	var uint_refused = loadout.callv("kotlin_uint_add", [-1])
	var ubyte_refused = loadout.callv("kotlin_ubyte_next", [256])
	var ulong_refused = loadout.callv("kotlin_ulong_half", [-2])
	_check(uint_refused == null and ubyte_refused == null and ulong_refused == null, "H",
		"a negative or too-large INT reached an unsigned parameter: %s / %s / %s" % [str(uint_refused), str(ubyte_refused), str(ulong_refused)])
	_check(loadout.call("kotlin_ubyte_next", 255) == 0 and loadout.call("kotlin_ulong_half", 9000000000000000000) == 4500000000000000000, "H",
		"unsigned arithmetic answered %s / %s" % [loadout.call("kotlin_ubyte_next", 255), loadout.call("kotlin_ulong_half", 9000000000000000000)])
	# Matrix 2.6 (P5-97) — unsigned container elements: `2:` metadata, bounds on every element of a write or a call,
	# Map values, returns, and a ULong element above Long.MAX refusing the return.
	_check(_prop(loadout, "masks").get("hint_string") == "2:" and _prop(loadout, "ports").get("hint_string") == "4:;2:", "H",
		"unsigned container metadata %s / %s" % [str(_prop(loadout, "masks")), str(_prop(loadout, "ports"))])
	loadout.set("masks", [0, 4294967295])
	loadout.set("ports", {"http": 80, "max": 65535})
	loadout.set("masks", [1, -1])
	loadout.set("masks", [4294967296])
	loadout.set("ports", {"x": 65536})
	_check(loadout.call("kotlin_unsigned_containers") == "masks=0+4294967295 ports=http:80,max:65535", "H",
		"unsigned containers left %s" % loadout.call("kotlin_unsigned_containers"))
	_check(loadout.call("kotlin_ubyte_list_next", [0, 254]) == [1, 255] and loadout.call("kotlin_ulong_map_half", {"a": 9000000000000000000}) == {"a": 4500000000000000000}, "H",
		"unsigned container calls answered %s / %s" % [str(loadout.call("kotlin_ubyte_list_next", [0, 254])), str(loadout.call("kotlin_ulong_map_half", {"a": 9000000000000000000}))])
	var ubytes_refused = loadout.callv("kotlin_ubyte_list_next", [[1, 256]])
	var ulongs_refused = loadout.callv("kotlin_ulong_map_half", [{"a": -2}])
	var overflow_refused = loadout.callv("kotlin_ulong_list_overflow", [])
	_check(ubytes_refused == null and ulongs_refused == null and overflow_refused == null, "H",
		"an out-of-range unsigned element was not refused: %s / %s / %s" % [str(ubytes_refused), str(ulongs_refused), str(overflow_refused)])
	for entry in loadout.get_method_list():
		if entry["name"] == "kotlin_uint_add":
			_check(entry["default_args"] == [10] and entry["args"][0]["type"] == TYPE_INT, "H", "kotlin_uint_add metadata %s" % str(entry))
	# P5-32 — nullable signal arguments: the published types, and both a full and an all-null emission.
	var heard := []
	loadout.connect("found", func(target, count): heard.append([target, count]))
	loadout.call("kotlin_emit_found", true)
	loadout.call("kotlin_emit_found", false)
	_check(heard.size() == 2 and heard[0][0] == loadout and heard[0][1] == 3 and heard[1][0] == null and heard[1][1] == null, "H",
		"the found emissions arrived as %s" % str(heard))
	var found_info := {}
	for entry in loadout.get_signal_list():
		if entry["name"] == "found":
			found_info = entry
	_check(found_info.has("args") and found_info["args"][0]["type"] == TYPE_OBJECT and found_info["args"][1]["type"] == TYPE_NIL, "H",
		"the found signal metadata %s" % str(found_info))
	# P5-39 — a Vector2 parameter default: substituted when omitted, published in the method metadata.
	_check(loadout.call("kotlin_offset") == "1.5,-2.0" and loadout.call("kotlin_offset", Vector2(3, 4)) == "3.0,4.0", "H",
		"kotlin_offset answered %s / %s" % [loadout.call("kotlin_offset"), loadout.call("kotlin_offset", Vector2(3, 4))])
	for entry in loadout.get_method_list():
		if entry["name"] == "kotlin_offset":
			_check(entry["default_args"] == [Vector2(1.5, -2.0)] and entry["args"][0]["type"] == TYPE_VECTOR2, "H",
				"kotlin_offset metadata %s" % str(entry))
	# Save → reload: the scene file stores the ordinal.
	var root := Node2D.new()
	var copy := Node2D.new()
	copy.name = "Loadout"
	copy.set_script(load("res://scripts/loadout.kt"))
	root.add_child(copy)
	copy.owner = root
	copy.set("stance", 0)
	copy.set("tag", &"saved")
	copy.set("moods", [&"kept"])
	var packed := PackedScene.new()
	_check(packed.pack(root) == OK and ResourceSaver.save(packed, "user://base_probe_stance.tscn") == OK, "H", "saving failed")
	root.free()
	var reloaded = ResourceLoader.load("user://base_probe_stance.tscn", "", ResourceLoader.CACHE_MODE_IGNORE).instantiate()
	_check(reloaded.get_node("Loadout").call("kotlin_moods").begins_with("kept|"), "H", "the moods reloaded as %s" % reloaded.get_node("Loadout").call("kotlin_moods"))
	_check(reloaded.get_node("Loadout").call("kotlin_tag") == "tag=saved" and typeof(reloaded.get_node("Loadout").get("tag")) == TYPE_STRING_NAME,
		"H", "the tag reloaded as %s" % reloaded.get_node("Loadout").call("kotlin_tag"))
	_check(reloaded.get_node("Loadout").call("kotlin_stance") == "IDLE", "H", "the stance reloaded as %s" % reloaded.get_node("Loadout").call("kotlin_stance"))
	reloaded.free()
	DirAccess.remove_absolute(ProjectSettings.globalize_path("user://base_probe_stance.tscn"))
	loadout.free()

# G — nullable values (P5-10): NIL arrives as Kotlin null, a value arrives as itself, a wrong type is still refused,
# a null return answers NIL, and the published types are Variant.
func _group_nullable_values() -> void:
	var loadout := Node2D.new()
	loadout.set_script(load("res://scripts/loadout.kt"))
	add_child(loadout)
	_check(loadout.call("kotlin_maybe_count", null) == "count=none" and loadout.call("kotlin_maybe_count", 4) == "count=4", "G",
		"Long? answered %s / %s" % [loadout.call("kotlin_maybe_count", null), loadout.call("kotlin_maybe_count", 4)])
	_check(loadout.call("kotlin_maybe_name", null) == "anonymous" and loadout.call("kotlin_maybe_name", "ada") == "ada", "G", "String?")
	_check(loadout.call("kotlin_maybe_spot", null) == "spot=none" and loadout.call("kotlin_maybe_spot", Vector2(1.5, 2)) == "spot=1.5,2.0", "G",
		"Vector2? answered %s" % loadout.call("kotlin_maybe_spot", Vector2(1.5, 2)))
	_check(loadout.call("kotlin_maybe_rows", null) == -1 and loadout.call("kotlin_maybe_rows", [1, 2, 3]) == 6, "G", "List<Long>?")
	var refused = loadout.callv("kotlin_maybe_count", ["four"])
	_check(refused == null, "G", "a String was accepted as Long?: %s" % str(refused))
	var even = loadout.call("kotlin_first_even", [3, 5, 8])
	var none = loadout.call("kotlin_first_even", [3, 5])
	_check(typeof(even) == TYPE_INT and even == 8 and typeof(none) == TYPE_NIL, "G", "Long? return %s / %s" % [str(even), str(none)])
	_check(loadout.call("kotlin_lookup", {"a": "x"}, "a") == "x" and typeof(loadout.call("kotlin_lookup", {"a": "x"}, "b")) == TYPE_NIL, "G", "String? return")
	var published := {}
	for method in loadout.get_script().get_script_method_list():
		if method["name"] in ["kotlin_maybe_count", "kotlin_first_even"]:
			published[method["name"]] = [method["args"][0]["type"], method["return"]["type"]]
	_check(published.get("kotlin_maybe_count") == [TYPE_NIL, TYPE_STRING] and published.get("kotlin_first_even") == [TYPE_ARRAY, TYPE_NIL],
		"G", "published %s" % str(published))
	# P5-11 — vararg with object elements.
	var first := Node.new()
	first.name = "One"
	var second := Node2D.new()
	second.name = "Two"
	add_child(first)
	add_child(second)
	_check(loadout.call("kotlin_names") == "" and loadout.call("kotlin_names", first, second) == "One,Two", "G",
		"vararg Node answered %s" % loadout.call("kotlin_names", first, second))
	var wide := PlaceholderTexture2D.new()
	wide.size = Vector2(30, 4)
	var narrow := PlaceholderTexture2D.new()
	narrow.size = Vector2(12, 4)
	_check(loadout.call("kotlin_total_width", wide, narrow, wide) == 72, "G", "vararg Texture2D answered %s" % str(loadout.call("kotlin_total_width", wide, narrow, wide)))
	var sword = load("res://scripts/kotlin_item.kt").new()
	sword.set("title", "sword")
	var shield = load("res://scripts/kotlin_item.kt").new()
	shield.set("title", "shield")
	_check(loadout.call("kotlin_titles", "kit:", sword, shield) == "kit:sword+shield", "G", "vararg KotlinItem answered %s" % loadout.call("kotlin_titles", "kit:", sword, shield))
	var refused_vararg = loadout.callv("kotlin_total_width", [wide, LabelSettings.new()])
	_check(refused_vararg == null, "G", "a LabelSettings element was accepted by vararg Texture2D: %s" % str(refused_vararg))
	var listed := []
	for method in loadout.get_script().get_script_method_list():
		if method["name"] == "kotlin_titles":
			listed = [method["args"].size(), int(method["flags"]) & METHOD_FLAG_VARARG]
	_check(listed == [1, METHOD_FLAG_VARARG], "G", "kotlin_titles publishes %s" % str(listed))
	first.free()
	second.free()
	loadout.free()
