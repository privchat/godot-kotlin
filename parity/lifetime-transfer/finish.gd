extends RefCounted

static func alive(tracked: Array) -> int:
	var count := 0
	for item in tracked:
		var valid: bool = (item.get_ref() != null) if item is WeakRef else is_instance_id_valid(item)
		if valid:
			count += 1
	return count

# Only retain the identity across frame boundaries, never the weak target.
static func weakref_id(reference: WeakRef) -> int:
	var value = reference.get_ref()
	return value.get_instance_id() if value != null else 0

static func finish(tree: SceneTree, scene: String, failures: int) -> void:
	var tracked: Array = tree.get_meta("tracking", [])
	tree.remove_meta("tracking")
	var kept := LabelSettings.new()
	var control: WeakRef = weakref(kept)
	var node := tree.current_scene.get_instance_id()
	var collector = @COLLECTOR@
	var observe := "--natural" in OS.get_cmdline_user_args()
	var ids := []
	if observe:
		for item in tracked:
			ids.append(weakref_id(item) if item is WeakRef else item)
	await tree.process_frame
	tree.current_scene.free()
	if observe:
		var last := []
		last.resize(ids.size())
		last.fill(-1)
		var start := Time.get_ticks_usec()
		for frame in 301:
			if frame:
				await tree.process_frame
			for i in ids.size():
				if ids[i] and is_instance_id_valid(ids[i]):
					if last[i] != frame - 1:
						failures += 1
					last[i] = frame
			if frame in [0, 1, 4, 30, 60, 120, 180, 240, 300]:
				if is_instance_id_valid(node) or control.get_ref() != kept:
					failures += 1
				print("NATURAL ", scene, " frame=", frame, " elapsed_us=", Time.get_ticks_usec() - start,
					" last=", JSON.stringify(last), " gc=", collector.call("collections") if collector else "native")
	for i in 4:
		await tree.process_frame
	var before := alive(tracked)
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
