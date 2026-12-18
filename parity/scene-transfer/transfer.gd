extends SceneTree

var failures := 0

func _initialize() -> void:
	_run.call_deferred()

func _check(ok: bool, label: String) -> void:
	if not ok:
		failures += 1
		print("TRANSFER_FAIL ", label)

func _add(parent: Node, label: String, script_path := "") -> Node2D:
	var child := Node2D.new()
	child.name = label
	if not script_path.is_empty():
		child.set_script(load(script_path))
	parent.add_child(child)
	child.owner = parent
	return child

func _checked_write(stats: Node2D) -> void:
	var guard = load(OS.get_cmdline_user_args()[3])
	for value in [-2147483648, 2147483647]:
		_check(guard.try_set(stats, &"lives", value) and stats.call("kotlin_lives") == str(value), "valid int32")
	for value in [-2147483649, 2147483648, 1 << 40, 1.5, null, true, "7"]:
		_check(not guard.try_set(stats, &"lives", value) and stats.call("kotlin_lives") == "2147483647", "unsafe int32")
	_check(not guard.try_set(stats, &"label", 42), "wrong type")
	_check(not guard.try_set(stats, &"missing", 42), "unknown field")
	_check(guard.try_set(stats, &"lives", 7) and stats.call("kotlin_lives") == "7", "recovery")
	print("INT32_GUARD limits=2 refused=9 recovered=7")

func _create(edge: bool) -> Node2D:
	var level := Node2D.new()
	level.name = "Level"
	root.add_child(level)
	var stats := _add(level, "Stats", "res://scripts/export_scalar_store.kt")
	var slots := _add(level, "Slots", "res://scripts/null_slot_store.kt")
	var a := _add(level, "Alpha")
	var b := _add(level, "Beta")
	var resource := LabelSettings.new()
	resource.font_size = 37
	stats.set("label", "地图/Ω")
	stats.set("count", 4294967301)
	_checked_write(stats)
	stats.set("stance", 2)
	slots.set("looks", [resource, null, resource])
	slots.set("squad", [a, null, b, a])
	slots.set("strictLooks", [resource])
	slots.set("strictSquad", [b])
	if edge:
		stats.set("lives", 1 << 40)
		stats.set("stance", -1)
		slots.set("strictLooks", [resource, null])
		slots.set("strictSquad", [b, null])
	return level

func _inspect(level: Node2D) -> void:
	var stats := level.get_node("Stats")
	var slots := level.get_node("Slots")
	_check(stats.call("kotlin_label") == "地图/Ω" and stats.call("kotlin_count") == "4294967301", "scalar")
	var looks: Array = slots.get("looks")
	var squad: Array = slots.get("squad")
	_check(looks.size() == 3 and looks[0] == looks[2] and looks[1] == null, "resource alias")
	var expected := [level.get_node("Alpha"), null, level.get_node("Beta"), level.get_node("Alpha")]
	print("TRANSFER_SLOTS ", squad.size(), " ", typeof(squad[1]), " ", squad[1] == null, " ", squad == expected)
	_check(squad.size() == expected.size(), "node count")
	for i in squad.size():
		_check(squad[i] == expected[i], "node slot " + str(i))
	print("TRANSFER_VALUES ", stats.get("lives"), " ", stats.get("stance"), " ", slots.call("kotlin_looks"), " ", slots.call("kotlin_squad"), " ", slots.call("kotlin_strict_looks"), " ", slots.call("kotlin_strict_squad"))

func _run() -> void:
	var args := OS.get_cmdline_user_args()
	var scene := PackedScene.new()
	var level: Node2D
	if args[0] == "write":
		level = _create(args[2] == "edge")
		_inspect(level)
		_check(scene.pack(level) == OK, "pack")
		_check(ResourceSaver.save(scene, args[1]) == OK, "save")
	else:
		scene = ResourceLoader.load(args[1], "PackedScene", ResourceLoader.CACHE_MODE_IGNORE)
		level = scene.instantiate()
		root.add_child(level)
		_inspect(level)
	var calls := Resource.new()
	calls.set_script(load("res://scripts/null_semantics_store.kt"))
	var slot = level.get_node("Slots").get("squad")[1]
	var invoke := func(): return calls.call("kotlin_take_node", slot)
	var answer = invoke.call()
	print("TRANSFER_CALL string=", calls.call("kotlin_maybe_string", null), " node=", answer, " recovered=", calls.call("kotlin_take_node", level))
	var id := level.get_instance_id()
	level.free()
	scene = null
	await process_frame
	_check(not is_instance_id_valid(id), "release")
	print("TRANSFER_RESULT failures=", failures)
	quit(int(failures != 0))
