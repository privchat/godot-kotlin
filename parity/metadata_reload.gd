@tool
extends EditorPlugin

# Non-tool extension classes are editor placeholders. Main.tscn exercises hello() in-game.
func _enter_tree():
	call_deferred("exercise")

func inspect_table():
	var registered = ClassDB.class_has_method(&"NativeHello", &"hello")
	var owner_node = Node.new()
	owner_node.set_script(ResourceLoader.load("res://scripts/tool_store.kt", "", ResourceLoader.CACHE_MODE_IGNORE))
	var found = owner_node.has_method("kotlin_processed") and owner_node.get("label") == "tool"
	var methods = owner_node.get_method_list().any(func(m): return m.name == &"kotlin_processed")
	var properties = owner_node.get_property_list().any(func(p): return p.name == &"label")
	owner_node.free()
	if not registered or not found or not methods or not properties:
		return false
	var script = ResourceLoader.load("res://scripts/method_meta_store.kt", "", ResourceLoader.CACHE_MODE_IGNORE)
	if script == null:
		return false
	for row in script.get_script_method_list():
		if row.name == &"kotlin_default":
			print("TABLE_DEFAULT ", row.default_args)
			return row.default_args == [5]
	return false

# Exercise both the normal settled workflow and the original rapid shutdown race.
func settle():
	var fs = EditorInterface.get_resource_filesystem()
	await get_tree().create_timer(1.0).timeout
	while fs.is_scanning():
		await get_tree().process_frame
	await get_tree().process_frame

func exercise():
	var quick = OS.get_environment("GODOT_KOTLIN_QUICK_EXIT") == "1"
	if quick:
		for i in range(6):
			await get_tree().process_frame
	else:
		await settle()
	var passed = inspect_table()
	for cycle in range(2):
		var status = GDExtensionManager.reload_extension("res://addons/godot-kotlin/godot_kotlin.gdextension")
		print("TABLE_RELOAD ", cycle, " status=", status)
		if quick:
			await get_tree().process_frame
		else:
			await settle()
		passed = inspect_table() and status == GDExtensionManager.LOAD_STATUS_OK and passed
	if not quick:
		await settle()
	if DisplayServer.get_name() == "macOS":
		var method = RenderingServer.get_current_rendering_method()
		var drawn = Engine.get_frames_drawn()
		var focused = get_tree().root.has_focus()
		print("TABLE_WINDOW method=", method, " drawn=", drawn, " focused=", focused)
		passed = passed and drawn > 0 and not focused
	print("TABLE_RESULT passed=", passed)
	get_tree().quit(0 if passed else 1)
