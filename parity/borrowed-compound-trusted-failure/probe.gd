extends SceneTree

const FIXTURE_POSITION := Vector3(19, -21, 33)


func _initialize() -> void:
	_probe.call_deferred()


func _probe() -> void:
	var args := OS.get_cmdline_user_args()
	if args.size() != 1 or not args[0].is_absolute_path() or FileAccess.file_exists(args[0]):
		quit(2)
		return
	var authored := Node3D.new()
	authored.position = FIXTURE_POSITION
	var payload := var_to_bytes_with_objects({[authored]: "complete sibling value"})
	authored.free()
	# Shorten the last value while preserving the complete object inside the Array key.
	var interrupted := payload.slice(0, payload.size() - 1)
	var baseline := Node.get_orphan_node_ids()

	var complete := bytes_to_var_with_objects(payload) as Dictionary
	var key := complete.keys().front() as Array if not complete.is_empty() else []
	var restored := key.front() as Node3D if not key.is_empty() else null
	var complete_ok: bool = restored != null and restored.position == FIXTURE_POSITION \
			and complete.get([restored]) == "complete sibling value"
	complete.clear()
	if restored != null:
		restored.free()

	var writer := FileAccess.open(args[0], FileAccess.WRITE)
	if writer == null:
		quit(2)
		return
	writer.store_32(interrupted.size())
	writer.store_buffer(interrupted)
	writer.close()

	var reader := FileAccess.open(args[0], FileAccess.READ)
	if reader == null:
		DirAccess.remove_absolute(args[0])
		quit(2)
		return
	var refused: bool = reader.get_var(true) == null
	reader.close()
	var removed := DirAccess.remove_absolute(args[0]) == OK

	var unreachable := 0
	var unexpected := 0
	for id in Node.get_orphan_node_ids():
		if baseline.has(id):
			continue
		var node := instance_from_id(id) as Node3D
		if node != null and node.position == FIXTURE_POSITION:
			unreachable += 1
			node.free()
		else:
			unexpected += 1
	var clean := unexpected == 0 and Node.get_orphan_node_ids() == baseline and removed
	print("TRUSTED_COMPOUND_DECODE valid=", complete_ok, " refused=", refused,
		" unreachable_objects=", unreachable, " fixture_cleanup=", clean)
	# Both leak-free and leaking decoder behavior are valid observations. The report records the count.
	quit(0 if complete_ok and refused and clean and unreachable <= 1 else 1)
