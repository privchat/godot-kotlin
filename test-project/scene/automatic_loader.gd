extends Node

var failures := 0

func _ready() -> void:
	# Ordinary game code: no KotlinFormatLoader construction or ResourceLoader registration.
	var player_script = load("res://scripts/player.kt")
	var enemy_script = load("res://scripts/enemy.kt")
	_check(player_script != null and enemy_script != null, "automatic script loading failed")
	if player_script != null and enemy_script != null:
		var player := Node2D.new()
		var enemy := Node2D.new()
		player.set_script(player_script)
		enemy.set_script(enemy_script)
		add_child(player)
		add_child(enemy)
		_check(player.call("kotlin_ping") == "pong", "Player dispatch failed")
		_check(enemy.call("kotlin_attack") == "enemy attacks for 15", "Enemy dispatch failed")
		_check(not player.has_method("kotlin_attack"), "Player received Enemy's table")
		player.free()
		enemy.free()
	player_script = null
	enemy_script = null
	await get_tree().process_frame
	await get_tree().process_frame
	print("AUTOMATIC_LOADER_RESULT failures=", failures)
	get_tree().quit(1 if failures else 0)

func _check(condition: bool, detail: String) -> void:
	if not condition:
		failures += 1
		print("AUTOMATIC_LOADER_FAIL: ", detail)
