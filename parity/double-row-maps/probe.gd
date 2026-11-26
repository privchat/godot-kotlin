extends SceneTree

const NEXT_ONE := 1.0000000000000002
const LARGE_KEY := 9007199254740993

func _initialize() -> void:
	_probe.call_deferred()

func _probe() -> void:
	var resource := Resource.new()
	resource.set_script(load("res://scripts/kotlin_double_row_maps.kt"))
	var profiles: Array = [
		["named", "雪🎮", "", TYPE_STRING],
		["indexed", LARGE_KEY, 0, TYPE_INT],
		["enum", ERR_BUSY, ERR_UNAVAILABLE, TYPE_INT],
		["flags", 1, 2, TYPE_INT],
		["unsigned", -1, -9223372036854775807 - 1, TYPE_INT],
	]
	var exact := true
	var rejected := true
	var defaults := true
	var detached := true
	var staged := {}
	for profile in profiles:
		for nullable in [false, true]:
			var property: String = profile[0] + ("NullableDoubleRows" if nullable else "DoubleRows")
			var method: String = "kotlin_" + profile[0] + ("_nullable_double_rows" if nullable else "_double_rows")
			var key: Variant = profile[1]
			var empty_key: Variant = profile[2]
			var key_type: int = profile[3]
			var row := [NEXT_ONE, null, -16.5] if nullable else [NEXT_ONE, -16.5]
			var reverse := row.duplicate()
			reverse.reverse()
			var source := {key: row.duplicate(), empty_key: []}
			var old: Variant = resource.get(property)
			defaults = defaults and old is Dictionary and not old.is_empty() and old == resource.property_get_revert(property)
			var answer: Variant = resource.call(method, source)
			if not (answer is Dictionary and answer == {key: reverse, empty_key: []}):
				exact = false
				continue
			exact = exact and answer.get_typed_key_builtin() == key_type and answer.get_typed_value_builtin() == TYPE_ARRAY \
				and answer[key].get_typed_builtin() == (TYPE_NIL if nullable else TYPE_FLOAT)
			resource.set(property, source)
			var expected := source.duplicate(true)
			source[key][0] = 7.0
			answer[key][0] = 17.5
			detached = detached and resource.get(property) == expected
			var oversized := []
			oversized.resize(257)
			oversized.fill(1.25)
			var wrong_rows: Array = [[1], [INF], [NAN], PackedFloat64Array([0.125]), oversized]
			if not nullable:
				wrong_rows.append([null])
			for malformed_row in wrong_rows:
				var malformed := {key: [0.25], empty_key: malformed_row}
				rejected = resource.callv(method, [malformed]) == null and rejected
				resource.set(property, malformed)
				rejected = rejected and resource.get(property) == expected
			staged[property] = expected
	var refused_return := resource.call("kotlin_nonfinite_double_rows") == null
	var filename := "user://double-row-maps-%d.tres" % OS.get_process_id()
	var saved := ResourceSaver.save(resource, filename) == OK
	var loaded := ResourceLoader.load(filename, "", ResourceLoader.CACHE_MODE_IGNORE) if saved else null
	var persisted := loaded != null and staged.size() == 10
	var cleared := true
	for property in staged:
		persisted = persisted and loaded.get(property) == staged[property]
		resource.set(property, {})
		var empty: Variant = resource.get(property)
		cleared = cleared and empty is Dictionary and empty.is_empty() and empty.get_typed_value_builtin() == TYPE_ARRAY
		var revert: Variant = resource.property_get_revert(property)
		resource.set(property, revert)
		defaults = defaults and resource.get(property) == revert
	var resource_ref: WeakRef = weakref(resource)
	var loaded_ref: WeakRef = weakref(loaded)
	resource = null
	loaded = null
	var cleaned := saved and DirAccess.remove_absolute(filename) == OK and resource_ref.get_ref() == null and loaded_ref.get_ref() == null
	print("DOUBLE_ROW_MAPS exact=", exact, " rejected=", rejected, " refused_return=", refused_return, " defaults=", defaults,
		" detached=", detached, " persisted=", persisted, " cleared=", cleared, " cleaned=", cleaned)
	quit(0 if exact and rejected and refused_return and defaults and detached and persisted and cleared and cleaned else 1)
