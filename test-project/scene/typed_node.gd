extends Node

var failures := 0
var damage := 0

func _on_damage(amount: int) -> void:
	damage = amount

func _ready() -> void:
	var actor := Node2D.new()
	var child := Node2D.new()
	actor.add_child(child)
	var enemy := Node2D.new()
	enemy.set_script(load("res://scripts/enemy.kt"))
	actor.add_child(enemy)
	child.name = "视觉"
	enemy.name = "Foe"
	var plain := Node.new()
	plain.name = "Plain"
	actor.add_child(plain)
	actor.position = Vector2(2, 3)
	child.position = Vector2(10, 20)
	actor.set_script(load("res://scripts/player.kt"))
	add_child(actor)
	actor.connect("kotlin_damaged", Callable(self, "_on_damage"))
	actor.call("kotlin_damaged", 9)
	_check(damage == 9, "source-declared typed Kotlin signal did not emit")
	_check(actor.get("title") == "Player" and actor.get("active") == true, "export defaults failed")
	actor.set("title", "勇者\n\"quoted\"")
	actor.set("active", false)
	_check(actor.get("title") == "勇者\n\"quoted\"" and actor.get("active") == false, "String/Boolean round-trip failed")
	actor.set("active", 1)
	_check(actor.get("active") == false, "INT silently coerced to Boolean")
	var packed := PackedScene.new()
	_check(packed.pack(actor) == OK, "typed property scene pack failed")
	_check(ResourceSaver.save(packed, "user://typed-properties.tscn") == OK, "typed property scene save failed")
	var saved = ResourceLoader.load("user://typed-properties.tscn", "", ResourceLoader.CACHE_MODE_IGNORE)
	if saved != null:
		var restored = saved.instantiate()
		_check(restored.get("title") == "勇者\n\"quoted\"" and restored.get("active") == false, "String/Boolean scene round-trip failed")
		restored.free()
	else:
		_check(false, "typed property scene reload failed")
	_check(is_equal_approx(actor.call("kotlin_move", 4.5), 6.5), "typed position return mismatch")
	_check(actor.position == Vector2(6.5, 3), "typed write did not update engine position")
	_check(is_equal_approx(actor.call("kotlin_move_child", 2.0), 12.0), "typed child access failed")
	_check(child.position == Vector2(12, 20), "typed child write did not reach engine")
	_check(actor.call("kotlin_attack_child") == "enemy attacks for 15", "typed Kotlin-to-Kotlin method call failed")
	_check(actor.call("kotlin_wrong_child_type") == true, "wrong script type was not rejected")
	_check(actor.call("kotlin_find_enemy", "Foe") == "enemy attacks for 15", "path-based typed script lookup failed")
	_check(actor.call("kotlin_find_enemy", "Unknown") == "missing", "missing path did not return null")
	_check(actor.call("kotlin_find_enemy", "视觉") == "missing", "wrong script at path was not rejected")
	_check(actor.call("kotlin_move_path", "视觉", 3.0) == 15.0 and child.position.x == 15.0, "Unicode path movement failed")
	_check(actor.call("kotlin_has_2d_path", ".") == true, "self path failed")
	_check(actor.call("kotlin_has_2d_path", "Foe/..") == true, "parent path failed")
	_check(actor.call("kotlin_has_2d_path", "Plain") == false, "wrong native type was not rejected")
	_check(actor.call("kotlin_has_2d_path", "Unknown") == false, "missing typed path was not rejected")
	child.free()
	_check(actor.call("kotlin_has_2d_path", "视觉") == false, "freed path still resolved")
	var before := actor.position.x
	actor.call("kotlin_motion", true)
	await get_tree().process_frame
	await get_tree().process_frame
	await get_tree().process_frame
	actor.call("kotlin_motion", false)
	_check(actor.position.x > before, "Godot did not call Kotlin override _process(delta)")
	actor.free()
	await get_tree().process_frame
	print("TYPED_NODE_RESULT failures=", failures)
	get_tree().quit(1 if failures else 0)

func _check(condition: bool, detail: String) -> void:
	if not condition:
		failures += 1
		print("TYPED_NODE_FAIL: ", detail)
