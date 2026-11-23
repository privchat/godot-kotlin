@tool
extends EditorPlugin

const SOURCE := "res://scene.gltf"
const SCORE_KEY := "author/score"
const HIDDEN_KEY := "author/hidden"
const ROUGHNESS_KEY := "author/roughness"

func _enter_tree() -> void:
	_probe.call_deferred()

func _frames(count := 6) -> void:
	for frame in count:
		await get_tree().process_frame

func _configure(score: Variant, hidden: Variant, amount: Variant) -> bool:
	var config := ConfigFile.new()
	if config.load(SOURCE + ".import") != OK:
		return false
	var values := {}
	if score != null or hidden != null:
		values["nodes"] = {}
		if score != null:
			values["nodes"]["PATH:Target"] = {SCORE_KEY: score}
		if hidden != null:
			values["nodes"]["PATH:MeshNode"] = {HIDDEN_KEY: hidden}
	if amount != null:
		values["materials"] = {"TestMaterial": {ROUGHNESS_KEY: amount}}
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
	var target := root.get_node_or_null("Target")
	var sibling := root.get_node_or_null("Sibling")
	var mesh := root.get_node_or_null("MeshNode") as MeshInstance3D
	var snapshot: Array = []
	if target != null and sibling != null and mesh != null:
		var material := mesh.get_active_material(0) as StandardMaterial3D
		if material != null and root.name == &"ImportRoot":
			snapshot = [target.get_meta(&"author_score", -1), sibling.get_meta(&"author_score", -1),
				mesh.visible, int(roundf(material.roughness * 100))]
	root.free()
	return snapshot

func _probe() -> void:
	var file_system := EditorInterface.get_resource_filesystem()
	for frame in 1800:
		if not file_system.is_scanning() and FileAccess.file_exists(SOURCE + ".import"):
			break
		await get_tree().process_frame
	var script := load("@SCRIPT@") as Script
	var stock := [-1, -1, true, 75]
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
		var written := _configure(null, null, null)
		await _reimport()
		var defaults := written and _contents() == [13, 13, true, 25]

		var exact_score := 9007199254740993 + round
		written = _configure(exact_score, true, 0.55) and written
		await _reimport()
		var edited := written and _contents() == [exact_score, 13, false, 55]

		written = _configure("bad", 1, 1.5) and written
		await _reimport()
		var refused := written and _contents() == [-1, 13, true, 75]

		written = _configure(null, null, null) and written
		await _reimport()
		var reset := written and _contents() == [13, 13, true, 25]

		remove_scene_post_import_plugin(extension)
		if "@SCRIPT@".ends_with(".cs"):
			extension.call("dispose_reference")
		extension = null
		await _reimport()
		var disabled := _contents() == stock
		var released := not is_instance_id_valid(extension_id)
		if not (defaults and edited and refused and reset and disabled and released):
			failures += 1
		print("CSHARP_SCENE_SUBRESOURCES_ROUND round=", round, " defaults=", defaults, " edited=", edited,
			" refused=", refused, " reset=", reset, " disabled=", disabled, " released=", released)
	print("CSHARP_SCENE_SUBRESOURCES_RESULT failures=", failures)
	get_tree().quit(failures)
