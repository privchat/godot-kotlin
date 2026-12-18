extends SceneTree

func _initialize() -> void:
	_run.call_deferred()

func _run() -> void:
	var scene := load(OS.get_cmdline_user_args()[0]) as PackedScene
	var level := scene.instantiate()
	root.add_child(level)
	var ids := []
	for side in ["Left", "Right"]:
		var branch := level.get_node(side)
		var stats := branch.get_node("Stats")
		var slots := branch.get_node("Slots")
		var squad: Array = slots.get("squad")
		var looks: Array = slots.get("looks")
		var local_refs: bool = squad.size() == 4 and squad[0] == branch.get_node("Alpha") and squad[1] == null and squad[2] == branch.get_node("Beta") and squad[3] == squad[0]
		var shared: bool = looks.size() == 3 and looks[0] == looks[2] and looks[1] == null
		print("COMPOSED ", side, " lives=", stats.call("kotlin_lives"), " stance=", stats.get("stance"),
			" refs=", local_refs, " alias=", shared, " ", slots.call("kotlin_strict_looks"), " ", slots.call("kotlin_strict_squad"))
		for item in [branch, stats, slots, squad[0], squad[2]]:
			ids.append(item.get_instance_id())
	level.free()
	await process_frame
	print("COMPOSED released=", ids.all(func(id): return not is_instance_id_valid(id)))
	quit()
