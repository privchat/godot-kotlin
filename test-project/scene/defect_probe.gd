extends Node

const SCRIPT_PATH := "res://scripts/defect_probe_store.kt"
var failures := 0
var assertions := 0
var cases := 0

func _store() -> Node2D:
	var result := Node2D.new()
	result.set_script(load(SCRIPT_PATH))
	_check(result.has_method("hold"), "compiled defect script attached")
	return result

func _ready() -> void:
	var target := Resource.new()
	var observer := _store()
	var owner := _store()
	# A: an owning wrapper really escapes into another live Kotlin instance.
	_check(owner.call("hold", target) == 2, "one retained reference")
	observer.call("capture", owner)
	_check(observer.call("escaped_owns") == true, "escape initially owns its lease")
	owner.free()
	_check(target.get_reference_count() == 1, "host destruction returns its lease")
	_check(observer.call("escaped_owns") == false, "escaped lease is invalidated")
	_check(observer.call("release_escaped") == false, "stale release is refused")
	_check(target.get_reference_count() == 1, "stale release cannot decrement another reference")
	_check(observer.call("release_escaped") == false, "repeated stale release is harmless")
	cases += 1

	# B: replacing a script on the SAME node cannot let an old wrapper steal a new lease.
	owner = _store()
	owner.call("hold", target)
	observer.call("capture", owner)
	owner.set_script(null)
	_check(target.get_reference_count() == 1, "unmount returns old lease")
	_check(str(observer.call("try_retain_stale", target)).begins_with("ERROR:"), "detached script cannot retain")
	_check(str(observer.call("try_create_stale")).begins_with("ERROR:"), "detached script cannot create an owned reference")
	_check(target.get_reference_count() == 1, "detached refusal does not take a reference")
	_check(str(observer.call("try_callable_stale")).begins_with("ERROR:"), "detached script cannot own a Callable")
	_check(str(observer.call("try_callable_retain_stale", Callable(self, "_unused"))).begins_with("ERROR:"), "detached script cannot retain a Callable")
	owner.set_script(load(SCRIPT_PATH))
	_check(owner.call("hold", target) == 2, "replacement owns a new lease")
	_check(str(observer.call("try_retain_stale", target)).begins_with("ERROR:"), "old incarnation rejected while new script is live")
	_check(str(observer.call("try_create_stale")).begins_with("ERROR:"), "old incarnation cannot create for replacement")
	_check(str(observer.call("try_callable_stale")).begins_with("ERROR:"), "old incarnation cannot own a new Callable")
	_check(str(observer.call("try_callable_retain_stale", Callable(self, "_unused"))).begins_with("ERROR:"), "old incarnation cannot retain a Callable")
	_check(observer.call("release_escaped") == false, "old ticket cannot claim replacement lease")
	_check(target.get_reference_count() == 2, "replacement reference remains intact")
	owner.free()
	_check(target.get_reference_count() == 1, "replacement teardown returns exactly one reference")
	cases += 1

	# C: identical resource/owner pairs still have independent tickets.
	owner = _store()
	owner.call("hold", target)
	observer.call("capture", owner)
	_check(owner.call("hold", target) == 3, "two leases on the same resource")
	_check(observer.call("release_escaped") == false, "releasing first lease does not destroy resource")
	_check(target.get_reference_count() == 2, "first ticket consumes exactly one reference")
	observer.call("release_escaped")
	_check(target.get_reference_count() == 2, "first ticket cannot consume second ticket")
	owner.free()
	_check(target.get_reference_count() == 1, "remaining ticket returned on teardown")
	cases += 1

	# D: a never-mounted Kotlin object must be refused before taking any reference.
	_check(str(observer.call("try_unbound", target)).begins_with("ERROR:"), "id-zero owner rejected")
	_check(str(observer.call("try_create_stale")).begins_with("ERROR:"), "id-zero create rejected")
	_check(target.get_reference_count() == 1, "id-zero rejection leaves count unchanged")
	cases += 1

	# E: both directions of factory mismatch, including a RefCounted still held by its return Variant.
	for kind in range(4):
		_check(str(observer.call("try_wrong_factory", kind)).begins_with("ERROR:"), "factory mismatch refused %d" % kind)
	var orphans := Node.get_orphan_node_ids()
	var count := Performance.get_monitor(Performance.OBJECT_COUNT)
	for round_index in range(100):
		for kind in range(4):
			_check(str(observer.call("try_wrong_factory", kind)).begins_with("ERROR:"), "factory rollback %d/%d" % [round_index, kind])
	_check(Node.get_orphan_node_ids() == orphans, "factory refusals leave no orphan Node or Node2D")
	_check(Performance.get_monitor(Performance.OBJECT_COUNT) == count, "factory refusals leave no Object or Resource")
	cases += 1
	observer.free()
	target = null
	for frame in range(8):
		await get_tree().process_frame
	var probe = KotlinScript.new()
	var tail: String = probe.probe_state()
	_check(_field(tail, "owned_live=") == 0, "all reference leases closed")
	_check(_field(tail, "instances_alive=") == 0, "all script instances released")
	_check(_field(tail, "boundary=") == 0, "all deliberate errors caught inside test methods")
	_check(cases == 5 and assertions >= 430, "all cases and assertions ran")
	print("DEFECT_TAIL=", tail)
	print("DEFECT_RESULT failures=", failures, " cases=", cases, " assertions=", assertions)
	preload("res://scene/probe_result.gd").finish(get_tree(), "defect_probe", failures)

func _field(text: String, key: String) -> int:
	var start := text.find(key)
	return -1 if start < 0 else int(text.substr(start + key.length()).split(" ")[0])

func _check(condition: bool, detail: String) -> void:
	assertions += 1
	if not condition:
		failures += 1
		print("DEFECT_FAIL: ", detail)

func _unused(value: int) -> void:
	pass
