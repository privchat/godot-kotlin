extends SceneTree

const NEXT_ONE := 1.0000000000000002
const MID := -9223372036854775807 - 1

func _initialize() -> void:
	_probe.call_deferred()

func _probe() -> void:
	var resource := Resource.new()
	resource.set_script(load("res://scripts/kotlin_double_row_maps.kt"))
	var initial: Variant = resource.get("unsignedDoubleRows")
	var defaults: bool = initial is Dictionary and initial == {-1: [NEXT_ONE], 0: []}
	var source := {-1: [NEXT_ONE, -16.5], MID: [0.25], 0: []}
	var answer: Variant = resource.call("kotlin_unsigned_double_rows", source)
	var exact: bool = answer is Dictionary and answer == {-1: [-16.5, NEXT_ONE], MID: [0.25], 0: []}
	var typed: bool = exact and answer.get_typed_key_builtin() == TYPE_INT and answer.get_typed_value_builtin() == TYPE_ARRAY \
		and answer[-1].get_typed_builtin() == TYPE_FLOAT and answer[-1][1] != 1.0
	source[-1][0] = 8.0
	var detached: bool = exact and answer[-1][1] == NEXT_ONE
	var filename := "user://unsigned-double-rows-%d.res" % OS.get_process_id()
	resource.set("unsignedDoubleRows", answer if exact else {})
	var lookup: bool = exact and resource.call("unsigned_double_lookup", -1) == [-16.5, NEXT_ONE] \
		and resource.call("unsigned_double_lookup", MID) == [0.25] and resource.call("unsigned_double_lookup", 0) == []
	var saved := ResourceSaver.save(resource, filename) == OK
	var loaded := ResourceLoader.load(filename, "", ResourceLoader.CACHE_MODE_IGNORE) if saved else null
	var binary: bool = loaded != null and exact and loaded.get("unsignedDoubleRows") == answer
	var removed := saved and DirAccess.remove_absolute(filename) == OK
	print("UNSIGNED_DOUBLE_ROWS_SHARED defaults=", defaults, " exact=", exact, " typed=", typed,
		" detached=", detached, " lookup=", lookup, " binary=", binary, " cleaned=", removed)
	quit(0 if defaults and exact and typed and detached and lookup and binary and removed else 1)
