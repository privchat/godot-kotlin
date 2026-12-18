extends SceneTree

func _initialize() -> void:
	_run.call_deferred()

func _run() -> void:
	for file in ["level", "reverted"]:
		var level: Node = load("res://" + file + ".tscn").instantiate()
		root.add_child(level)
		var stats := level.get_node("Stats")
		var fields := []
		for key in ["lives", "count", "ratio", "pace", "armed", "speed", "stance", "label", "tag"]:
			fields.append(stats.get(key))
		print("RELOAD ", file, " hp=", level.call("kotlin_hp"), " title=", var_to_str(level.call("kotlin_title")),
			" doubled=", level.call("kotlin_doubled"), " stats=", fields)
		level.free()
		await process_frame
	quit()
