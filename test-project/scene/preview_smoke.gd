extends Node

var failures := 0

func _ready() -> void:
	var scene = load("res://scene/preview.tscn").instantiate()
	add_child(scene)
	var player = scene.get_node("Player")
	var enemy = scene.get_node("Enemy")
	_check(player.has_method("kotlin_start") and enemy.has_method("kotlin_attack"), "scene attached wrong scripts")
	var before: Vector2 = player.position
	scene.get_node("UI/Start").pressed.emit()
	await get_tree().process_frame
	await get_tree().process_frame
	await get_tree().process_frame
	_check(player.position.x > before.x, "Button.pressed did not start Kotlin motion")
	scene.get_node("UI/Pause").pressed.emit()
	var paused: Vector2 = player.position
	await get_tree().process_frame
	await get_tree().process_frame
	_check(player.position == paused, "Pause did not stop motion")
	scene.get_node("UI/Reset").pressed.emit()
	_check(player.position == Vector2(100, 200), "Reset did not call Kotlin")
	scene.free()
	await get_tree().process_frame
	print("PREVIEW_RESULT failures=", failures)
	get_tree().quit(1 if failures else 0)

func _check(condition: bool, detail: String) -> void:
	if not condition:
		failures += 1
		print("PREVIEW_FAIL: ", detail)
