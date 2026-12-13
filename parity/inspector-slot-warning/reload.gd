extends SceneTree

func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var ok := true
	for invalid in [true, false]:
		var path := "res://incomplete.tscn" if invalid else "res://filled.tscn"
		var packed := ResourceLoader.load(path, "PackedScene", ResourceLoader.CACHE_MODE_IGNORE) as PackedScene
		if packed == null:
			quit(1)
			return
		var target := packed.instantiate()
		root.add_child(target)
		var native: bool = target.get_script().is_class("KotlinScript")
		var rejected: bool = invalid and native
		for key in ["looks", "strictLooks", "squad", "strictSquad"]:
			var data: Array = target.get(key)
			var strict: bool = key.begins_with("strict")
			var expect_empty: bool = rejected and strict
			var valid := data.size() == (0 if expect_empty else 3)
			if valid and not expect_empty:
				var item: Object = data[0]
				valid = (item is LabelSettings if key.to_lower().ends_with("looks") else item == target.get_node("Child"))
				valid = valid and data[1] == (null if invalid else item) and data[2] == item
			print("SLOTS_RELOAD invalid=", invalid, " key=", key, " size=", data.size(), " ok=", valid)
			ok = ok and valid
		target.free()
	await process_frame
	print("SLOTS_RELOAD_RESULT passed=", ok)
	quit(0 if ok else 1)
