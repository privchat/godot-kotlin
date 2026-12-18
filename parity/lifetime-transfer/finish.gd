extends RefCounted

static func alive(tracked: Array) -> int:
	var count := 0
	for item in tracked:
		var valid: bool = (item.get_ref() != null) if item is WeakRef else is_instance_id_valid(item)
		if valid:
			count += 1
	return count

static func finish(tree: SceneTree, scene: String, failures: int) -> void:
	var tracked: Array = tree.get_meta("tracking", [])
	tree.remove_meta("tracking")
	var kept := LabelSettings.new()
	var control: WeakRef = weakref(kept)
	var node := tree.current_scene.get_instance_id()
	await tree.process_frame
	tree.current_scene.free()
	for i in 4:
		await tree.process_frame
	var before := alive(tracked)
	var collector = @COLLECTOR@
	for i in 3:
		if collector:
			collector.call("drain")
		for frame in 4:
			await tree.process_frame
	if alive([control]) != 1 or control.get_ref() != kept:
		failures += 1
	var remaining := alive(tracked)
	print("LIFETIME ", scene, " tracked=", tracked.size(), " before=", before, " remaining=", remaining,
		" scene_freed=", not is_instance_id_valid(node), " barriers=", 3 if collector else 0, " failures=", failures)
	tree.quit(int(failures != 0 or remaining != 0 or is_instance_id_valid(node)))
