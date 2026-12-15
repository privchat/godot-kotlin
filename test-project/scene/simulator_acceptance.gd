extends Node

var failures := 0
var damage := 0

func _on_damage(amount: int) -> void:
	damage = amount

func _ready() -> void:
	var requested := preload("res://scene/probe_result.gd").requested()
	# Any probe scene the runner names, so a new desktop probe is measurable on iOS without editing this list.
	if requested.ends_with("_probe") and ResourceLoader.exists("res://scene/" + requested + ".tscn"):
		add_child(load("res://scene/" + requested + ".tscn").instantiate())
		return
	var preview = load("res://scene/preview.tscn").instantiate()
	add_child(preview)
	var player = preview.get_node("Player")
	var enemy = preview.get_node("Enemy")
	_check(player.call("kotlin_ping") == "pong", "Player dispatch")
	_check(enemy.call("kotlin_attack") == "enemy attacks for 15", "Enemy dispatch")
	_check(player.call("kotlin_find_enemy", "../Enemy") == "enemy attacks for 15", "named path Kotlin-to-Kotlin call")
	_check(player.call("kotlin_find_enemy", "Missing") == "missing", "missing node path")
	_check(player.call("kotlin_has_2d_path", "../UI/Start") == false, "native path type check")
	player.connect("kotlin_damaged", Callable(self, "_on_damage"))
	player.call("kotlin_damaged", 17)
	_check(damage == 17, "Kotlin source signal emission")
	var nested_enemy := Node2D.new()
	nested_enemy.set_script(load("res://scripts/enemy.kt"))
	player.add_child(nested_enemy)
	_check(player.call("kotlin_attack_child") == "enemy attacks for 15", "typed Kotlin-to-Kotlin call")
	nested_enemy.free()
	player.set("title", "Simulator")
	player.set("active", false)
	player.set("speed", 100)
	_check(player.get("title") == "Simulator" and player.get("active") == false and player.get("speed") == 100.0, "exported scalar properties")
	var before: Vector2 = player.position
	preview.get_node("UI/Start").pressed.emit()
	await get_tree().process_frame
	await get_tree().process_frame
	await get_tree().process_frame
	_check(player.position.x > before.x, "Button signal to Kotlin _process")
	preview.get_node("UI/Reset").pressed.emit()
	_check(player.position == Vector2(100, 200), "reset signal")
	var packed := PackedScene.new()
	# Shape belongs to preview in the live scene. Pack it under the subtree root,
	# then restore the live ownership before returning to the simulator.
	var shape := player.get_node("Shape") as Polygon2D
	var previous_owner := shape.owner
	shape.owner = player
	var packed_status := packed.pack(player)
	shape.owner = previous_owner
	_check(packed_status == OK and shape.owner == preview, "pack subtree and restore ownership")
	_check(ResourceSaver.save(packed, "user://simulator-player.tscn") == OK, "save Kotlin scene")
	var saved = ResourceLoader.load("user://simulator-player.tscn", "", ResourceLoader.CACHE_MODE_IGNORE)
	if saved != null:
		var restored = saved.instantiate()
		_check(restored.get("title") == "Simulator" and restored.get("active") == false and restored.get("speed") == 100.0, "reload exported properties")
		var saved_shape := restored.get_node_or_null("Shape") as Polygon2D
		_check(saved_shape != null and saved_shape.owner == restored and saved_shape.polygon == shape.polygon, "reload owned player geometry")
		restored.free()
	else:
		_check(false, "reload Kotlin scene")
	var result_file := FileAccess.open("user://simulator-result.json", FileAccess.WRITE)
	_check(result_file != null, "write simulator result")
	if result_file != null:
		result_file.store_string(JSON.stringify({"failures": failures, "platform": OS.get_name(), "arm64": OS.has_feature("arm64")}))
		result_file.close()
	print("SIMULATOR_RESULT failures=", failures)
	if failures > 0 or OS.get_cmdline_user_args().has("--acceptance-exit") or OS.get_environment("GODOT_KOTLIN_ACCEPTANCE_EXIT") == "1":
		preview.free()
		await get_tree().process_frame
		get_tree().quit(1 if failures else 0)

func _check(condition: bool, detail: String) -> void:
	if not condition:
		failures += 1
		print("SIMULATOR_FAIL: ", detail)
