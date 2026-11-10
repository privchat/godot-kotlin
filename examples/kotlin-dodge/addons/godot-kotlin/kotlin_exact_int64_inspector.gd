@tool
extends EditorInspectorPlugin

const INT64_LIST_HINT := "godot_kotlin:nullable_int64_list"

func _can_handle(object: Object) -> bool:
	var script: Variant = object.get_script()
	return script != null and script.is_class("KotlinScript")

func _parse_begin(object: Object) -> void:
	for info in object.get_property_list():
		var usage: int = info.usage
		if (info.type == TYPE_ARRAY and info.hint_string == INT64_LIST_HINT
				and (usage & (PROPERTY_USAGE_STORAGE | PROPERTY_USAGE_EDITOR | PROPERTY_USAGE_READ_ONLY)) == PROPERTY_USAGE_STORAGE):
			add_property_editor(info.name, ExactIntegerList.new(), false, str(info.name).capitalize())

class ExactIntegerList extends EditorProperty:
	const MAX_ROWS := 256
	const MAX_TEXT := 8192
	const MIN_MAGNITUDE := "9223372036854775808"
	const MAX_MAGNITUDE := "9223372036854775807"

	var _field := LineEdit.new()
	var _status := Label.new()
	var _bounded := true

	func _init() -> void:
		var rows := VBoxContainer.new()
		_field.name = "KotlinExactInt64List"
		_field.placeholder_text = "0, null, -1"
		_field.tooltip_text = "Comma-separated signed 64-bit integers or null. Press Enter to apply."
		rows.add_child(_field)
		rows.add_child(_status)
		_status.hide()
		add_child(rows)
		set_bottom_editor(rows)
		add_focusable(_field)
		_field.text_submitted.connect(_submit)

	func _update_property() -> void:
		var values: Variant = get_edited_object().get(get_edited_property())
		_bounded = values is Array and values.size() <= MAX_ROWS
		_field.editable = _bounded and not is_read_only()
		if not _bounded:
			_field.text = ""
			_report("This field can edit at most %d entries." % MAX_ROWS)
			return
		var parts := PackedStringArray()
		for value in values:
			parts.append("null" if value == null else str(value))
		_field.text = ", ".join(parts)
		_report("")

	func _set_read_only(read_only: bool) -> void:
		_field.editable = _bounded and not read_only

	func _submit(text: String) -> void:
		if not _bounded or is_read_only():
			return
		if text.length() > MAX_TEXT:
			_report("The list exceeds %d characters." % MAX_TEXT)
			return
		var values := []
		var trimmed := text.strip_edges()
		if not trimmed.is_empty():
			var parts := trimmed.split(",", true, MAX_ROWS)
			if parts.size() > MAX_ROWS:
				_report("This field can edit at most %d entries." % MAX_ROWS)
				return
			for part in parts:
				var token := part.strip_edges()
				if token == "null":
					values.append(null)
					continue
				var number: Variant = _int64(token)
				if number == null:
					_report("Entry %d must be a signed 64-bit integer or null." % (values.size() + 1))
					return
				values.append(number)
		_report("")
		emit_changed(get_edited_property(), values)

	func _report(message: String) -> void:
		_status.text = message
		_status.visible = not message.is_empty()

	func _int64(token: String) -> Variant:
		var negative := token.begins_with("-")
		var digits := token.substr(1) if negative else token
		if digits.is_empty():
			return null
		for index in range(digits.length()):
			var code := digits.unicode_at(index)
			if code < 48 or code > 57:
				return null
		digits = digits.lstrip("0")
		if digits.is_empty():
			return 0
		var limit := MIN_MAGNITUDE if negative else MAX_MAGNITUDE
		if digits.length() > limit.length() or (digits.length() == limit.length() and digits > limit):
			return null
		return ("-" + digits if negative else digits).to_int()
