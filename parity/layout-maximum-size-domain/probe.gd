extends SceneTree

const SCRIPT := "@SCRIPT@"

func _initialize() -> void:
	run.call_deferred()

func run() -> void:
	var child := Control.new()
	child.set_script(load(SCRIPT))
	var finite := child.get_maximum_size() == Vector2(48, 32)
	child.call(&"configure", 35.0, -1.0)
	var sentinel := child.get_maximum_size() == Vector2(35, -1)
	var refusals := 0
	var preserve_axis := true
	for invalid in [INF, -INF, NAN, 3.5e38]:
		child.call(&"configure", invalid, 24.0)
		var horizontal := child.get_maximum_size()
		refusals += int(horizontal.x == -1.0)
		preserve_axis = preserve_axis and horizontal.y == 24.0
		child.call(&"configure", 36.0, invalid)
		var vertical := child.get_maximum_size()
		refusals += int(vertical.y == -1.0)
		preserve_axis = preserve_axis and vertical.x == 36.0

	# Keep invalid stock results outside the scene tree. In the corrected and managed
	# runs, pass the safe unbounded axis into the actual container.
	child.call(&"configure", NAN, 24.0)
	var safe := child.get_maximum_size() == Vector2(-1, 24)
	if not safe:
		child.call(&"configure", -1.0, 24.0)
	var panel := MarginContainer.new()
	panel.size = Vector2(96, 72)
	panel.add_child(child)
	root.add_child(panel)
	panel.queue_sort()
	await frames(8)
	var native_layout := safe and child.size == Vector2(96, 24)
	child.call(&"configure", 34.0, 18.0)
	child.update_maximum_size()
	panel.queue_sort()
	await frames(8)
	var recovered := child.get_maximum_size() == Vector2(34, 18) and child.size == Vector2(34, 18)
	var panel_id := panel.get_instance_id()
	var child_id := child.get_instance_id()
	panel.free()
	await frames(3)
	var cleanup := not is_instance_id_valid(panel_id) and not is_instance_id_valid(child_id)
	var passed := finite and sentinel and refusals == 8 and preserve_axis and native_layout and recovered and cleanup
	print("LAYOUT_MAXIMUM_SIZE_CASE finite=", finite, " sentinel=", sentinel, " refused=", refusals,
		" preserve_axis=", preserve_axis, " native_layout=", native_layout, " recovered=", recovered, " cleanup=", cleanup)
	print("LAYOUT_MAXIMUM_SIZE_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)

func frames(count: int) -> void:
	for frame in count:
		await process_frame
