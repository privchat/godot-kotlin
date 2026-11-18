extends Node

const SCRIPT := "res://scripts/kotlin_label_bidi_parser.kt"
const TEXT := "ABC DEF"
# Label adds a zero-width separator before asking for paragraph ranges.
const PARAGRAPH := TEXT + "\u200b"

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
	print("LABEL_BIDI_REFERENCE_RESULT failures=", failures)
	preload("res://scene/probe_result.gd").finish(get_tree(), "label_bidi_reference_probe", failures)


func _bounds(label: Label) -> Array[Rect2]:
	# A headless CanvasItem need not receive a draw notification after option changes.
	# Request new shaping through the same public text change used by a live Label.
	label.text = ""
	label.text = TEXT
	return [label.get_character_bounds(0), label.get_character_bounds(4)]


func _valid(bounds: Array[Rect2]) -> bool:
	return bounds[0].has_area() and bounds[1].has_area()


func _report(group: String, values: Dictionary) -> void:
	var fields := PackedStringArray()
	for name: String in values:
		fields.append("%s=%s" % [name, str(values[name]).to_lower()])
		if not values[name]:
			failures += 1
	print("LABEL_BIDI_REFERENCE_", group, " ", " ".join(fields))
