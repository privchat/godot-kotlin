@tool
extends EditorPlugin

const SOURCE := "res://scene.gltf"
const SCORE_KEY := "author/score"
const HIDDEN_KEY := "author/hidden"
const ROUGHNESS_KEY := "author/roughness"
# Stock glTF sampling uses the default 30 fps import rate.
const STOCK_STEP_MS := 33

func _enter_tree() -> void:
	_probe.call_deferred()

func _frames(count := 6) -> void:
	for frame in count:
		await get_tree().process_frame

func _configure(score: Variant, hidden: Variant, amount: Variant, speed: Variant = null,
		step: Variant = null, configure_clip := true) -> bool:
	var config := ConfigFile.new()
	if config.load(SOURCE + ".import") != OK:
		return false
	var values := {}
	if score != null or hidden != null or speed != null:
		values["nodes"] = {}
		if score != null:
			values["nodes"]["PATH:Target"] = {SCORE_KEY: score}
		if hidden != null:
			values["nodes"]["PATH:MeshNode"] = {HIDDEN_KEY: hidden}
		if speed != null:
			values["nodes"]["PATH:AnimationPlayer"] = {"author/player_speed": speed}
	if amount != null:
		values["materials"] = {"TestMaterial": {ROUGHNESS_KEY: amount}}
	if configure_clip:
		values["animations"] = {"Move": {} if step == null else {"author/clip_step": step}}
	config.set_value("params", "_subresources", values)
	return config.save(SOURCE + ".import") == OK

func _reimport() -> void:
	EditorInterface.get_resource_filesystem().reimport_files(PackedStringArray([SOURCE]))
	await _frames()

func _contents() -> Array:
	var packed := ResourceLoader.load(SOURCE, "PackedScene", ResourceLoader.CACHE_MODE_IGNORE) as PackedScene
	if packed == null:
		return []
	var root := packed.instantiate()
	var target := root.get_node_or_null("Target") as Node3D
	var sibling := root.get_node_or_null("Sibling")
	var mesh := root.get_node_or_null("MeshNode") as MeshInstance3D
	var snapshot: Array = []
	if target != null and sibling != null and mesh != null:
		var material := mesh.get_active_material(0) as StandardMaterial3D
		if material != null and root.name == &"ImportRoot":
			snapshot = [target.get_meta(&"author_score", -1), sibling.get_meta(&"author_score", -1),
				mesh.visible, int(roundf(material.roughness * 100))]
	var player := root.get_node_or_null("AnimationPlayer") as AnimationPlayer
	if not snapshot.is_empty() and player != null and player.has_animation(&"Move") and player.has_animation(&"Spare"):
		var move_step := int(roundf(player.get_animation(&"Move").step * 1000))
		var spare_step := int(roundf(player.get_animation(&"Spare").step * 1000))
		add_child(root)
		player.play(&"Move")
		player.advance(0.25)
		snapshot.append_array([int(roundf(player.speed_scale * 100)), move_step, spare_step,
			int(roundf(target.position.x * 100))])
	root.free()
	return snapshot

func _matches(expected: Array, stage: String) -> bool:
	var actual := _contents()
	if actual != expected:
		print("SCENE_SUBRESOURCES_MISMATCH ", stage, " expected=", expected, " actual=", actual)
	return actual == expected

func _probe() -> void:
	var file_system := EditorInterface.get_resource_filesystem()
	for frame in 1800:
		if not file_system.is_scanning() and FileAccess.file_exists(SOURCE + ".import"):
			break
		await get_tree().process_frame
	var script := load("@SCRIPT@") as Script
	var stock := [-1, -1, true, 75, 100, STOCK_STEP_MS, STOCK_STEP_MS, 100]
	if script == null or not script.is_tool() or _contents() != stock:
		print("CSHARP_SCENE_SUBRESOURCES_RESULT failures=1 mount=false actual=", _contents())
		get_tree().quit(1)
		return

	var failures := 0
	for round in 2:
		var extension := EditorScenePostImportPlugin.new()
		extension.set_script(script)
		var extension_id := extension.get_instance_id()
		add_scene_post_import_plugin(extension)
		var written := _configure(null, null, null, null, null, false)
		await _reimport()
		var unconfigured := written and _matches([13, 13, true, 25, 125, STOCK_STEP_MS, STOCK_STEP_MS, 125], "unconfigured")
		written = _configure(null, null, null) and written
		await _reimport()
		var defaults := written and _matches([13, 13, true, 25, 125, 200, STOCK_STEP_MS, 125], "defaults")

		var exact_score := 9007199254740993 + round
		written = _configure(exact_score, true, 0.55, 0.75, 0.3) and written
		await _reimport()
		var edited := written and _matches([exact_score, 13, false, 55, 75, 300, STOCK_STEP_MS, 75], "edited")

		written = _configure("bad", 1, 1.5, 1, 2.0) and written
		await _reimport()
		var refused := written and _matches([-1, 13, true, 75, 100, STOCK_STEP_MS, STOCK_STEP_MS, 100], "refused")

		written = _configure(null, null, null) and written
		await _reimport()
		var reset := written and _matches([13, 13, true, 25, 125, 200, STOCK_STEP_MS, 125], "reset")

		remove_scene_post_import_plugin(extension)
		if "@SCRIPT@".ends_with(".cs"):
			extension.call("dispose_reference")
		extension = null
		await _reimport()
		var disabled := _contents() == stock
		var released := not is_instance_id_valid(extension_id)
		if not (unconfigured and defaults and edited and refused and reset and disabled and released):
			failures += 1
		print("CSHARP_SCENE_SUBRESOURCES_ROUND round=", round, " unconfigured=", unconfigured,
			" defaults=", defaults, " edited=", edited,
			" refused=", refused, " reset=", reset, " disabled=", disabled, " released=", released)
	print("CSHARP_SCENE_SUBRESOURCES_RESULT failures=", failures)
	get_tree().quit(failures)
