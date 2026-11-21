extends SceneTree

const LOW := -2147483648
const HIGH := 2147483647

func _initialize() -> void:
	_probe.call_deferred()

func _probe() -> void:
	var resource := Resource.new()
	resource.set_script(load("res://scripts/kotlin_resource_lifecycle.kt"))
	var fixtures := [
		[&"int32KeyLongRows", &"kotlin_int32_key_long_rows", [9007199254740993, -9223372036854775807 - 1], TYPE_INT],
		[&"int32KeyTextRows", &"kotlin_int32_key_text_rows", ["雪🎮", null, ""], TYPE_NIL],
		[&"int32KeyUInt8Rows", &"kotlin_int32_key_uint8_rows", [255, 0], TYPE_INT],
		[&"int32KeyEnumRows", &"kotlin_int32_key_enum_rows", [ERR_INVALID_DATA, null], TYPE_NIL],
	]
	var exact := true
	var detached := true
	var refused := true
	var reverted := true
	var staged := {}
	for fixture in fixtures:
		var property: StringName = fixture[0]
		var method: StringName = fixture[1]
		var row: Array = fixture[2]
		var initial: Variant = resource.get(property)
		var revert: Variant = resource.property_get_revert(property)
		reverted = reverted and resource.property_can_revert(property) and initial == revert
		var reverse := row.duplicate()
		reverse.reverse()
		var source := {LOW: row.duplicate(), HIGH: []}
		var expected := source.duplicate(true)
		var answer: Variant = resource.call(method, source)
		if not (answer is Dictionary and answer == {LOW: reverse, HIGH: []}):
			exact = false
			continue
		exact = exact and _typed_map(answer) and answer[LOW].get_typed_builtin() == fixture[3]
		resource.set(property, source)
		source[LOW][0] = null
		answer[LOW].clear()
		detached = detached and resource.get(property) == expected
		# Each overflow aliases the legal endpoint if converted to Int before checking.
		for invalid in [LOW - 1, HIGH + 1, "0"]:
			var sibling: int = LOW if invalid is int and invalid > HIGH else HIGH
			var malformed := {sibling: row, invalid: []}
			refused = resource.callv(method, [malformed]) == null and refused
			resource.set(property, malformed)
			refused = refused and resource.get(property) == expected
		staged[property] = expected
	var filename := "user://int32-row-keys-%d.tres" % OS.get_process_id()
	var saved := ResourceSaver.save(resource, filename) == OK
	var loaded := ResourceLoader.load(filename, "", ResourceLoader.CACHE_MODE_IGNORE) if saved else null
	var persisted := loaded != null and staged.size() == fixtures.size()
	var cleared := true
	for property in staged:
		persisted = persisted and loaded.get(property) == staged[property] and _typed_map(loaded.get(property))
		resource.set(property, {})
		var empty: Variant = resource.get(property)
		cleared = cleared and _typed_map(empty) and empty.is_empty()
	var original_ref: WeakRef = weakref(resource)
	var loaded_ref: WeakRef = weakref(loaded)
	resource = null
	loaded = null
	var cleaned := saved and DirAccess.remove_absolute(filename) == OK and original_ref.get_ref() == null \
		and loaded_ref.get_ref() == null
	print("INT32_ROW_KEYS exact=", exact, " detached=", detached, " refused=", refused, " reverted=", reverted,
		" persisted=", persisted, " cleared=", cleared, " cleaned=", cleaned)
	quit(0 if exact and detached and refused and reverted and persisted and cleared and cleaned else 1)

func _typed_map(value: Variant) -> bool:
	return value is Dictionary and value.get_typed_key_builtin() == TYPE_INT \
		and value.get_typed_value_builtin() == TYPE_ARRAY
