@tool
extends "res://addons/scalars/unique.gd"


func _run() -> void:
	await _frames()
	EditorInterface.open_scene_from_path("res://derived.tscn")
	await _frames()
	target = EditorInterface.get_edited_scene_root()
	peer = target.get_node("Unit")
	original = peer.get("icon")
	inspector = EditorInterface.get_inspector()
	EditorInterface.edit_node(target)
	await _frames()
	var manager := get_undo_redo()
	var id := manager.get_object_history_id(target)
	var history := manager.get_history_undo_redo(id)
	manager.clear_history(id)
	await _observe("loaded", original)
	await _action("Make Unique (Recursive)", true, true)
	await _observe("cancel", original)
	_check(not history.has_undo(), "no action on cancel")
	await _action("Make Unique (Recursive)", false, true)
	await _frames()
	var copy: GradientTexture2D = target.get("icon")
	_check(copy != original and copy.gradient == load("res://ramp.tres"), "outer copy shares external ramp")
	await _observe("copy", copy)
	copy.width = 64
	await _observe("resize", copy)
	copy.gradient.set_color(0, Color.RED)
	await _pixels("shared", Color.RED)
	copy.gradient.set_color(0, Color.BLACK)
	_check(history.undo(), "undo")
	await _observe("undo", original)
	await _pixels("undo", Color.BLACK, Color.BLACK)
	_check(history.redo(), "redo")
	await _observe("redo", copy)
	manager.clear_history(id)
	EditorInterface.save_scene_as("res://derived.tscn", DisplayServer.get_name() != "headless")
	await _observe("saved", copy)
	var old_target := target
	for isolated in [false, true]:
		var mode := ResourceLoader.CACHE_MODE_IGNORE_DEEP if isolated else ResourceLoader.CACHE_MODE_IGNORE
		var disk: PackedScene = ResourceLoader.load("res://derived.tscn", "PackedScene", mode)
		var saved := disk.instantiate()
		target = saved
		peer = saved.get_node("Unit")
		original = peer.get("icon")
		var reread: GradientTexture2D = saved.get("icon")
		_check(reread != original and reread.width == 64 and reread != copy, "reloaded local texture")
		_check((reread.gradient == copy.gradient) != isolated, "external cache mode")
		var step := "isolated" if isolated else "reloaded"
		await _observe(step, reread, isolated)
		reread.gradient.set_color(0, Color.GREEN)
		await _pixels(step, Color.BLACK if isolated else Color.GREEN, Color.GREEN)
		reread.gradient.set_color(0, Color.BLACK)
		target = old_target
		saved.free()
	await _frames()
	print("SCALAR_RESULT failures=", failures)
	get_tree().quit(0 if failures == 0 else 1)
