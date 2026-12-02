extends SceneTree

const SOURCE := "res://scripts/kotlin_named_flat_packed_strings.kt"
const MESSAGE := &"Rune 🎮"
const PLURAL := &"Runes 🎮"
const INVENTORY := &"inventory"
const QUEST := &"quest"
const EMPTY := &"empty"
const KEY_BUILTIN := TYPE_STRING_NAME
const VALUE_BUILTIN := TYPE_PACKED_STRING_ARRAY


func _initialize() -> void:
	_probe.call_deferred()


func _map(data: Dictionary) -> Dictionary:
	return Dictionary(data, KEY_BUILTIN, "", null, VALUE_BUILTIN, "", null)


func _matches(value: Variant, expected: Dictionary) -> bool:
	if not value is Dictionary or value.get_typed_key_builtin() != KEY_BUILTIN \
			or value.get_typed_value_builtin() != VALUE_BUILTIN or value.size() != expected.size():
		return false
	for key in value:
		if typeof(key) != KEY_BUILTIN or not expected.has(key) or typeof(value[key]) != VALUE_BUILTIN \
				or value[key] != expected[key]:
			return false
	return true


func _roundtrip(resource: Resource, expected: Dictionary, format: String) -> bool:
	var path := "res://named-flat-packed-strings-%s.%s" % [OS.get_process_id(), format]
	if ResourceSaver.save(resource, path) != OK:
		return false
	var restored := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE)
	var removed := DirAccess.remove_absolute(path) == OK
	return restored != null and removed and _matches(restored.get(&"plurals"), expected)


func _rejects_invalid(resource: Resource, expected: Dictionary) -> bool:
	var over_keys: Dictionary = {}
	for index in 257:
		over_keys[StringName(str(index))] = PackedStringArray()
	var cell := "🎮".repeat(1024)
	var half := PackedStringArray()
	for index in 32:
		half.append(cell)
	var over_half := half.duplicate()
	over_half.append("x")
	var blanks := PackedStringArray()
	blanks.resize(4096)
	var valid := true
	for invalid in [
		null, {"Rune 🎮": expected[MESSAGE]}, {MESSAGE: expected[MESSAGE], &"wrong": ["plain array"]},
		{MESSAGE: expected[MESSAGE], &"wrong": PackedByteArray([0])}, {MESSAGE: expected[MESSAGE], &"nil": null},
		over_keys, {StringName("🎮".repeat(257)): expected[MESSAGE]},
		{MESSAGE: PackedStringArray([cell + "a"])}, {&"a": half, &"b": over_half},
		{&"a": blanks, &"b": PackedStringArray([""])},
		Dictionary({}, TYPE_STRING, "", null, VALUE_BUILTIN, "", null),
		Dictionary({}, KEY_BUILTIN, "", null, TYPE_ARRAY, "", null),
	]:
		resource.set(&"plurals", invalid)
		valid = _matches(resource.get(&"plurals"), expected) and valid

	var maximum_text := {StringName("🎮".repeat(256)): half, &"other": half}
	var maximum_cells := {&"blanks": blanks}
	valid = _matches(resource.call("echo_plurals", maximum_text), maximum_text) and valid
	valid = _matches(resource.call("echo_plurals", maximum_cells), maximum_cells) and valid
	return valid and resource.call("invalid_plurals") == null


func _forms(lookup: Callable, context: StringName, expected: PackedStringArray) -> bool:
	for count in [1, 2, 5, 21, 22, 25]:
		var row := 0 if count % 10 == 1 else (1 if count % 10 == 2 else 2)
		if lookup.call(MESSAGE, PLURAL, count, context) != StringName(expected[row]):
			return false
	return true


func _collect_wrappers() -> void:
	var path := "res://scripts/BuildProfileLifetime.cs"
	if ResourceLoader.exists(path):
		var helper := Node.new()
		helper.set_script(load(path))
		for _frame in 3:
			helper.call("CollectWrappers")
			await process_frame
		helper.free()
	await process_frame


func _probe() -> void:
	var script := load(SOURCE) as Script
	var resource := script.new() as Resource if script and script.can_instantiate() else null
	if resource == null:
		print("NAMED_FLAT_PACKED_STRINGS_RESULT failures=1")
		quit(1)
		return
	var first := PackedStringArray(["руна ✨", "руны ✨", "рун ✨"])
	var second := PackedStringArray(["новая руна 🌐", "новые руны 🌐", "новых рун 🌐"])
	var initial := {MESSAGE: first, &"obsolete": first}
	var input := _map(initial)
	var defaults := _matches(resource.get(&"plurals"), {})
	var methods := _matches(resource.call("echo_plurals", input), initial)
	resource.set(&"plurals", input)
	input[MESSAGE] = PackedStringArray()
	var output: Dictionary = resource.get(&"plurals")
	output[MESSAGE] = PackedStringArray()
	var detached := _matches(resource.get(&"plurals"), initial)

	var target := Translation.new()
	target.locale = "ru"
	var installed: bool = resource.call("apply_plural", target, MESSAGE, INVENTORY) == true
	var expected := {
		MESSAGE: second, EMPTY: PackedStringArray(), &"rune 🎮": PackedStringArray(["é", "e\u0301", "a\nb"]),
	}
	resource.set(&"plurals", _map(expected))
	var replaced := _matches(resource.get(&"plurals"), expected)
	installed = (resource.call("apply_plural", target, MESSAGE, QUEST) == true) and installed
	var contextual: bool = installed and _forms(target.get_plural_message, INVENTORY, first) \
		and _forms(target.get_plural_message, QUEST, second) \
		and resource.call("apply_plural", target, &"missing", QUEST) == false \
		and resource.call("apply_plural", target, EMPTY, QUEST) == false \
		and _forms(target.get_plural_message, QUEST, second)

	var previous_locale := TranslationServer.get_locale()
	TranslationServer.set_locale("ru")
	var fallback := TranslationServer.translate_plural(MESSAGE, PLURAL, 2, QUEST)
	TranslationServer.add_translation(target)
	var registered := fallback != StringName(second[1]) \
		and _forms(TranslationServer.translate_plural, INVENTORY, first) \
		and _forms(TranslationServer.translate_plural, QUEST, second)
	TranslationServer.remove_translation(target)
	var unregistered := TranslationServer.translate_plural(MESSAGE, PLURAL, 2, QUEST) == fallback
	TranslationServer.set_locale(previous_locale)

	var text := _roundtrip(resource, expected, "tres")
	var binary := _roundtrip(resource, expected, "res")
	var strict := true
	if not OS.get_cmdline_user_args().has("--shared"):
		strict = _rejects_invalid(resource, expected)
		print("NAMED_FLAT_PACKED_STRINGS_KOTLIN malformed_atomic=", strict)
	resource.set(&"plurals", _map({}))
	var cleared := _matches(resource.get(&"plurals"), {}) and _roundtrip(resource, {}, "res")

	var refs := [weakref(resource), weakref(target)]
	resource = null
	target = null
	await _collect_wrappers()
	var cleanup := refs.all(func(ref: WeakRef): return ref.get_ref() == null)
	var passed := defaults and methods and detached and replaced and contextual and registered \
		and unregistered and text and binary and strict and cleared and cleanup
	print("NAMED_FLAT_PACKED_STRINGS_SHARED defaults=", defaults, " methods=", methods,
		" detached=", detached, " replaced=", replaced, " contextual=", contextual,
		" registered=", registered, " unregistered=", unregistered, " text=", text, " binary=", binary,
		" cleared=", cleared, " cleanup=", cleanup)
	print("NAMED_FLAT_PACKED_STRINGS_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)
