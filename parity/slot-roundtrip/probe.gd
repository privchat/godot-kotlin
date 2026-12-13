extends SceneTree

const STORE := "res://scripts/null_slot_store.kt"
var board := Control.new()
var released := true


func _initialize() -> void:
	_run.call_deferred()


func _setup() -> Node2D:
	var holder := Node2D.new()
	holder.name = "Slots"
	holder.set_script(load(STORE))
	root.add_child(holder)
	var nodes: Array[Node2D] = []
	var styles: Array[LabelSettings] = []
	for i in range(2):
		var n := Node2D.new()
		n.name = "A" if i == 0 else "B"
		n.modulate = Color.BLUE if i == 0 else Color.YELLOW
		holder.add_child(n)
		n.owner = holder
		nodes.append(n)
		var style := LabelSettings.new()
		style.font_size = 16 if i == 0 else 24
		style.font_color = Color.GREEN if i == 0 else Color.RED
		styles.append(style)
	holder.set("looks", [null, styles[0], null, styles[1], styles[0], null])
	holder.set("squad", [null, nodes[0], null, nodes[1], nodes[0], null])
	return holder


func _dispose(holder: Node2D) -> void:
	var ids := [holder.get_instance_id(), holder.get_node("A").get_instance_id(), holder.get_node("B").get_instance_id()]
	holder.free()
	released = released and ids.all(func(id): return not is_instance_id_valid(id))


func _reload(holder: Node2D, suffix: String) -> Node2D:
	var path := "user://slot-" + str(OS.get_process_id()) + suffix
	var scene := PackedScene.new()
	var error := scene.pack(holder)
	if error == OK:
		error = ResourceSaver.save(scene, path)
	scene = null
	_dispose(holder)
	if error != OK:
		push_error("Save failed: ", error)
		return null
	var restored := ResourceLoader.load(path, "PackedScene", ResourceLoader.CACHE_MODE_IGNORE_DEEP) as PackedScene
	if DirAccess.remove_absolute(ProjectSettings.globalize_path(path)) != OK or restored == null:
		return null
	var fresh := restored.instantiate() as Node2D
	if fresh:
		root.add_child(fresh)
	return fresh


func _verify(holder: Node2D, stage: String, row: int, order: String) -> bool:
	var looks: Array = holder.get("looks")
	var squad: Array = holder.get("squad")
	var valid := looks.size() == order.length() and squad.size() == order.length()
	var ids := {}
	for i in range(order.length()):
		if not valid:
			break
		var key := order[i]
		var style: LabelSettings = looks[i]
		var actor: Node2D = squad[i]
		if key == "-":
			valid = style == null and actor == null
		else:
			valid = style != null and actor == holder.get_node(key) and actor.owner == holder
			if valid:
				valid = style.font_size == (16 if key == "A" else 24) and ids.get(key, style) == style
				ids[key] = style
		if not valid:
			break
		var cell := ColorRect.new()
		cell.position = Vector2(12 + i * 76, 8 + row * 50)
		cell.size = Vector2(68, 40)
		cell.color = actor.modulate if actor else Color.BLACK
		board.add_child(cell)
		if style:
			var label := Label.new()
			label.text = key
			label.position = Vector2(12, 1)
			label.label_settings = style
			cell.add_child(label)
	var look_text: String = holder.call("kotlin_looks")
	var squad_text: String = holder.call("kotlin_squad")
	print("SLOT_UI step=", stage, " ", look_text, " ", squad_text, " identity=", valid)
	if not valid or DisplayServer.get_name() == "headless":
		return valid
	await process_frame
	await RenderingServer.frame_post_draw
	await process_frame
	await RenderingServer.frame_post_draw
	var image := root.get_texture().get_image()
	return image != null and image.save_png(OS.get_environment("SLOT_UI_LOGS").path_join(stage + ".png")) == OK


func _move(holder: Node2D) -> void:
	var looks: Array = holder.get("looks")
	var squad: Array = holder.get("squad")
	holder.set("looks", [looks[3], null, looks[1], null, looks[3], null])
	holder.set("squad", [squad[3], null, squad[1], null, squad[3], null])


func _run() -> void:
	root.add_child(board)
	var holder := _setup()
	var ok := await _verify(holder, "live", 0, "-A-BA-")
	if ok:
		holder = _reload(holder, ".tscn")
		ok = holder != null and await _verify(holder, "text", 1, "-A-BA-")
	if ok:
		_move(holder)
		ok = await _verify(holder, "moved", 2, "B-A-B-")
	if ok:
		holder = _reload(holder, ".scn")
		ok = holder != null and await _verify(holder, "binary", 3, "B-A-B-")
	if ok:
		holder.set("squad", [null, null, null])
		holder.set("looks", [null, null, null])
		holder = _reload(holder, ".tscn")
		ok = holder != null and await _verify(holder, "cleared", 4, "---")
	if holder:
		_dispose(holder)
	board.free()
	await process_frame
	print("SLOT_UI_RESULT passed=", ok, " released=", released)
	quit(0 if ok and released else 1)
