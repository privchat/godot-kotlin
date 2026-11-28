extends Node

const SCRIPT := "res://scripts/kotlin_label_bidi_parser.kt"
const TEXT := "ABC DEF"
# Label adds a zero-width separator before asking for paragraph ranges.
const PARAGRAPH := TEXT + "\u200b"
const UNICODE := "abc 😀 אבג"
const UNICODE_PARAGRAPH := UNICODE + "\u200b"

var failures := 0


func _ready() -> void:
	var label := Label.new()
	label.custom_minimum_size = Vector2(160, 40)
	label.text = TEXT
	add_child(label)

	var base := _bounds(label)
	_report("BASE", {"left_to_right": _valid(base) and base[0].position.x < base[1].position.x})
	label.set_script(load(SCRIPT))
	label.structured_text_bidi_override = TextServer.STRUCTURED_TEXT_CUSTOM
	label.structured_text_bidi_override_options = [0]
	var ordinary := _bounds(label)
	var ordinary_calls := int(label.call("kotlin_calls"))
	_report("CUSTOM", {
		"callback": ordinary_calls > 0 and label.call("kotlin_received") == PARAGRAPH + ":false",
		"left_to_right": _valid(ordinary) and ordinary[0].position.x < ordinary[1].position.x,
	})

	label.structured_text_bidi_override_options = [1]
	var reordered := _bounds(label)
	var reordered_calls := int(label.call("kotlin_calls"))
	_report("REORDERED", {
		"options": reordered_calls > ordinary_calls and label.call("kotlin_received") == PARAGRAPH + ":true",
		"geometry": _valid(reordered) and reordered[1].position.x < reordered[0].position.x,
	})

	label.structured_text_bidi_override = TextServer.STRUCTURED_TEXT_DEFAULT
	var restored := _bounds(label)
	_report("DEFAULT", {
		"no_callback": int(label.call("kotlin_calls")) == reordered_calls,
		"geometry": _valid(restored) and restored[0].position.x < restored[1].position.x,
	})

	label.set_script(null)
	label.structured_text_bidi_override = TextServer.STRUCTURED_TEXT_CUSTOM
	var detached := _bounds(label)
	_report("DETACHED", {"no_script": label.get_script() == null,
		"geometry": _valid(detached) and detached[0].position.x < detached[1].position.x})
	var label_id := label.get_instance_id()
	label.free()
	_report("FREED", {"id_released": not is_instance_id_valid(label_id)})
	_test_unicode()
	print("LABEL_BIDI_REFERENCE_RESULT failures=", failures)
	preload("res://scene/probe_result.gd").finish(get_tree(), "label_bidi_reference_probe", failures)


func _test_unicode() -> void:
	var label := Label.new()
	label.custom_minimum_size = Vector2(160, 40)
	label.text_direction = Control.TEXT_DIRECTION_LTR
	add_child(label)
	var end := UNICODE.length() - 1
	var base := _bounds(label, UNICODE, end)
	label.set_script(load(SCRIPT))
	label.structured_text_bidi_override = TextServer.STRUCTURED_TEXT_CUSTOM
	label.structured_text_bidi_override_options = [1]
	var reordered := _bounds(label, UNICODE, end)
	var result: Variant = label.call("_structured_text_parser", [1], UNICODE_PARAGRAPH)
	_report("UNICODE", {
		"codepoints": result is Array and result.is_typed() and result.get_typed_builtin() == TYPE_VECTOR3I
			and result.size() == 1 and result[0] == Vector3i(0, UNICODE_PARAGRAPH.length(), TextServer.DIRECTION_RTL),
		"callback": label.call("kotlin_received") == UNICODE_PARAGRAPH + ":true",
		"reorders": _valid(base) and _valid(reordered) and base[0].position.x < base[1].position.x
			and reordered[0].position.x > reordered[1].position.x,
	})

	if label.has_method("kotlin_set_bidi_invalid"):
		var refused := 0
		for mode in range(1, 7):
			label.call("kotlin_set_bidi_invalid", mode)
			var geometry := _bounds(label, UNICODE, end)
			result = label.call("_structured_text_parser", [1], UNICODE_PARAGRAPH)
			if geometry == base and result is Array and result.get_typed_builtin() == TYPE_VECTOR3I and result.is_empty():
				refused += 1
		label.call("kotlin_set_bidi_invalid", 7)
		var empty := _bounds(label, UNICODE, end) == base
		label.call("kotlin_set_bidi_invalid", 0)
		var recovered := _bounds(label, UNICODE, end) == reordered
		print("LABEL_BIDI_NATIVE_RANGES refused=", refused, " empty_default=", empty, " recovered=", recovered)
		if refused != 6 or not empty or not recovered:
			failures += 1
	label.free()


func _bounds(label: Label, text: String = TEXT, other: int = 4) -> Array[Rect2]:
	# A headless CanvasItem need not receive a draw notification after option changes.
	# Request new shaping through the same public text change used by a live Label.
	label.text = ""
	label.text = text
	return [label.get_character_bounds(0), label.get_character_bounds(other)]


func _valid(bounds: Array[Rect2]) -> bool:
	return bounds[0].has_area() and bounds[1].has_area()


func _report(group: String, values: Dictionary) -> void:
	var fields := PackedStringArray()
	for name: String in values:
		fields.append("%s=%s" % [name, str(values[name]).to_lower()])
		if not values[name]:
			failures += 1
	print("LABEL_BIDI_REFERENCE_", group, " ", " ".join(fields))
