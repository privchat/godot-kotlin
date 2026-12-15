extends SceneTree

func _initialize() -> void:
	var source := load("res://scripts/accessor_meta_store.kt")
	var passed := source != null
	for i in range(3):
		var actor := Node2D.new()
		actor.set_script(source)
		var id := actor.get_instance_id()
		passed = passed and actor.get("derived") == 20
		actor.set("hp", 20 + i)
		actor.set("derived", -1)
		passed = passed and actor.get("derived") == 2 * (20 + i)
		passed = passed and actor.get("hpWrites") == null and actor.get("doubledReads") == null
		passed = passed and not actor.property_can_revert("derived")
		for item in actor.get_property_list():
			passed = passed and item.name != "derived"
		actor.free()
		passed = passed and not is_instance_id_valid(id)
	print("NAMED_READ cycles=3 passed=", passed)
	quit(0 if passed else 1)
