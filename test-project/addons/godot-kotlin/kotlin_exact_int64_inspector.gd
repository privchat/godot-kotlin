@tool
extends EditorInspectorPlugin

const ULONG_LIST_HINT := "godot_kotlin:nullable_ulong_list"
const ULONG_STRING_MAP_HINT := "godot_kotlin:nullable_ulong_string_map"
const ULONG_KEY_MAP_HINT := "godot_kotlin:nullable_ulong_key_map"
const ULONG_ROWS_HINT := "godot_kotlin:nonnull_ulong_rows"
const ULONG_STRING_ROW_MAP_HINT := "godot_kotlin:nonnull_ulong_string_row_map"
const ULONG_SIGNED_KEY_ROW_MAP_HINT := "godot_kotlin:nonnull_ulong_signed_key_row_map"
const NULLABLE_ULONG_SIGNED_KEY_ROW_MAP_HINT := "godot_kotlin:nullable_ulong_signed_key_row_map"
const ULONG_KEY_ROW_MAP_HINT := "godot_kotlin:nonnull_ulong_key_row_map"
const NULLABLE_ULONG_ROWS_HINT := "godot_kotlin:nullable_ulong_rows"
const NULLABLE_ULONG_STRING_ROW_MAP_HINT := "godot_kotlin:nullable_ulong_string_row_map"
const NULLABLE_ULONG_KEY_ROW_MAP_HINT := "godot_kotlin:nullable_ulong_key_row_map"
const INT64_LIST_HINT := "godot_kotlin:nullable_int64_list"
const INT64_NONNULL_LIST_HINT := "godot_kotlin:nonnull_int64_list"
const INT64_ROWS_HINT := "godot_kotlin:nullable_int64_rows"
const INT64_STRING_MAP_HINT := "godot_kotlin:nullable_int64_string_map"
const INT64_NONNULL_STRING_MAP_HINT := "godot_kotlin:nonnull_int64_string_map"
const INT64_KEY_MAP_HINT := "godot_kotlin:nullable_int64_key_map"
const INT64_NONNULL_KEY_MAP_HINT := "godot_kotlin:nonnull_int64_key_map"
# Each entry stores [integer_group_keys, nullable_cells, optional_inner_integer_range, optional_outer_integer_range].
const INT64_GROUP_MAP_HINTS := {
	"godot_kotlin:nullable_int64_group_map": [false, true],
	"godot_kotlin:nonnull_int64_group_map": [false, false],
	"godot_kotlin:nullable_int64_key_group_map": [true, true],
	"godot_kotlin:nonnull_int64_key_group_map": [true, false],
	"godot_kotlin:nullable_ulong_group_map": [false, true, IntegerCellRange.UINT64],
	"godot_kotlin:nonnull_ulong_group_map": [false, false, IntegerCellRange.UINT64],
	"godot_kotlin:nullable_ulong_signed_key_group_map": [true, true, IntegerCellRange.UINT64],
	"godot_kotlin:nonnull_ulong_signed_key_group_map": [true, false, IntegerCellRange.UINT64],
	"godot_kotlin:nullable_ulong_key_group_map": [true, true, IntegerCellRange.UINT64, IntegerCellRange.UINT64],
	"godot_kotlin:nonnull_ulong_key_group_map": [true, false, IntegerCellRange.UINT64, IntegerCellRange.UINT64],
}
const INT64_STRING_ROW_MAP_HINT := "godot_kotlin:nullable_int64_string_row_map"
const INT64_KEY_ROW_MAP_HINT := "godot_kotlin:nullable_int64_key_row_map"
const INT64_NONNULL_ROWS_HINT := "godot_kotlin:nonnull_int64_rows"
const INT64_NONNULL_STRING_ROW_MAP_HINT := "godot_kotlin:nonnull_int64_string_row_map"
const INT64_NONNULL_KEY_ROW_MAP_HINT := "godot_kotlin:nonnull_int64_key_row_map"
# Each entry stores [cell_type, nullable_cells].
const VALUE_ROWS_HINTS := {
	"godot_kotlin:nullable_boolean_rows": [TYPE_BOOL, true],
	"godot_kotlin:nullable_string_rows": [TYPE_STRING, true],
	"godot_kotlin:nonnull_boolean_rows": [TYPE_BOOL, false],
	"godot_kotlin:packed_string_rows": [TYPE_STRING, false],
	"godot_kotlin:nonnull_double_rows": [TYPE_FLOAT, false],
	"godot_kotlin:nullable_double_rows": [TYPE_FLOAT, true],
	"godot_kotlin:nonnull_float_rows": [TYPE_FLOAT, false, true],
	"godot_kotlin:nullable_float_rows": [TYPE_FLOAT, true, true],
}
enum IntegerCellRange { INT64, INT32, UINT32, INT16, UINT16, INT8, UINT8, UINT64 }

# Each entry stores [integer_keys, nullable_cells, cell_type, optional_integer_range].
const INTEGER_ROW_RANGES := {
	"int8": IntegerCellRange.INT8,
	"uint8": IntegerCellRange.UINT8,
	"int16": IntegerCellRange.INT16,
	"uint16": IntegerCellRange.UINT16,
	"int32": IntegerCellRange.INT32,
	"uint32": IntegerCellRange.UINT32,
}

func _flat_cell_width(hint: String) -> int:
	for width in INTEGER_ROW_RANGES:
		if hint == "godot_kotlin:nonnull_%s_key_map" % width or hint == "godot_kotlin:nullable_%s_key_map" % width:
			return INTEGER_ROW_RANGES[width]
	if hint in ["godot_kotlin:nonnull_uint64_key_map", "godot_kotlin:nullable_uint64_key_map"]:
		return IntegerCellRange.UINT64
	return -1

const VALUE_ROW_MAP_HINTS := {
	"godot_kotlin:nonnull_double_string_row_map": [false, false, TYPE_FLOAT],
	"godot_kotlin:nullable_double_string_row_map": [false, true, TYPE_FLOAT],
	"godot_kotlin:nonnull_double_key_row_map": [true, false, TYPE_FLOAT],
	"godot_kotlin:nullable_double_key_row_map": [true, true, TYPE_FLOAT],
	"godot_kotlin:nonnull_float_string_row_map": [false, false, TYPE_FLOAT, IntegerCellRange.INT64, true],
	"godot_kotlin:nullable_float_string_row_map": [false, true, TYPE_FLOAT, IntegerCellRange.INT64, true],
	"godot_kotlin:nonnull_float_key_row_map": [true, false, TYPE_FLOAT, IntegerCellRange.INT64, true],
	"godot_kotlin:nullable_float_key_row_map": [true, true, TYPE_FLOAT, IntegerCellRange.INT64, true],
	"godot_kotlin:nullable_int32_string_row_map": [false, true, TYPE_INT, IntegerCellRange.INT32],
	"godot_kotlin:nullable_int16_string_row_map": [false, true, TYPE_INT, IntegerCellRange.INT16],
	"godot_kotlin:nullable_int8_string_row_map": [false, true, TYPE_INT, IntegerCellRange.INT8],
	"godot_kotlin:nullable_uint32_string_row_map": [false, true, TYPE_INT, IntegerCellRange.UINT32],
	"godot_kotlin:nullable_uint16_string_row_map": [false, true, TYPE_INT, IntegerCellRange.UINT16],
	"godot_kotlin:nullable_uint8_string_row_map": [false, true, TYPE_INT, IntegerCellRange.UINT8],
	"godot_kotlin:nonnull_int32_string_row_map": [false, false, TYPE_INT, IntegerCellRange.INT32],
	"godot_kotlin:nonnull_int16_string_row_map": [false, false, TYPE_INT, IntegerCellRange.INT16],
	"godot_kotlin:nonnull_int8_string_row_map": [false, false, TYPE_INT, IntegerCellRange.INT8],
	"godot_kotlin:nonnull_uint32_string_row_map": [false, false, TYPE_INT, IntegerCellRange.UINT32],
	"godot_kotlin:nonnull_uint16_string_row_map": [false, false, TYPE_INT, IntegerCellRange.UINT16],
	"godot_kotlin:nonnull_uint8_string_row_map": [false, false, TYPE_INT, IntegerCellRange.UINT8],
	"godot_kotlin:nullable_int32_key_row_map": [true, true, TYPE_INT, IntegerCellRange.INT32],
	"godot_kotlin:nullable_int16_key_row_map": [true, true, TYPE_INT, IntegerCellRange.INT16],
	"godot_kotlin:nullable_int8_key_row_map": [true, true, TYPE_INT, IntegerCellRange.INT8],
	"godot_kotlin:nullable_uint32_key_row_map": [true, true, TYPE_INT, IntegerCellRange.UINT32],
	"godot_kotlin:nullable_uint16_key_row_map": [true, true, TYPE_INT, IntegerCellRange.UINT16],
	"godot_kotlin:nullable_uint8_key_row_map": [true, true, TYPE_INT, IntegerCellRange.UINT8],
	"godot_kotlin:nonnull_int32_key_row_map": [true, false, TYPE_INT, IntegerCellRange.INT32],
	"godot_kotlin:nonnull_int16_key_row_map": [true, false, TYPE_INT, IntegerCellRange.INT16],
	"godot_kotlin:nonnull_int8_key_row_map": [true, false, TYPE_INT, IntegerCellRange.INT8],
	"godot_kotlin:nonnull_uint32_key_row_map": [true, false, TYPE_INT, IntegerCellRange.UINT32],
	"godot_kotlin:nonnull_uint16_key_row_map": [true, false, TYPE_INT, IntegerCellRange.UINT16],
	"godot_kotlin:nonnull_uint8_key_row_map": [true, false, TYPE_INT, IntegerCellRange.UINT8],
	"godot_kotlin:nullable_boolean_string_row_map": [false, true, TYPE_BOOL],
	"godot_kotlin:nullable_string_string_row_map": [false, true, TYPE_STRING],
	"godot_kotlin:nonnull_boolean_string_row_map": [false, false, TYPE_BOOL],
	"godot_kotlin:nonnull_string_string_row_map": [false, false, TYPE_STRING],
	"godot_kotlin:nullable_boolean_key_row_map": [true, true, TYPE_BOOL],
	"godot_kotlin:nullable_string_key_row_map": [true, true, TYPE_STRING],
	"godot_kotlin:nonnull_boolean_key_row_map": [true, false, TYPE_BOOL],
	"godot_kotlin:nonnull_string_key_row_map": [true, false, TYPE_STRING],
}

func _can_handle(object: Object) -> bool:
	if not is_instance_valid(object):
		return false
	var script: Variant = object.get_script()
	return script != null and script.is_class("KotlinScript")

# Preserve native editors and undo history. Placeholders accept some values the runtime refuses.
func _parse_property(object: Object, type: Variant.Type, name: String, hint_type: PropertyHint,
		hint_string: String, usage_flags: int, _wide: bool) -> bool:
	if type != TYPE_INT and type != TYPE_ARRAY:
		return false
	if not (usage_flags & PROPERTY_USAGE_SCRIPT_VARIABLE):
		return false
	var script: Script = object.get_script()
	# Older deployed bindings don't have this query. Never guess from the type hint.
	if script == null:
		return false
	if type == TYPE_INT and script.has_method("kotlin_integer_constraint"):
		var domain: String = script.call("kotlin_integer_constraint", name)
		var bounds := domain.split(":")
		if bounds.size() == 2 and bounds[0].is_valid_int() and bounds[1].is_valid_int():
			add_custom_control(ExportWarning.new(object, name, [bounds[0].to_int(), bounds[1].to_int()]))
	elif type == TYPE_ARRAY and hint_type == PROPERTY_HINT_TYPE_STRING and hint_string.begins_with("24/"):
		if script.has_method("kotlin_requires_object_elements") and script.call("kotlin_requires_object_elements", name):
			add_custom_control(ExportWarning.new(object, name))
	return false


class ExportWarning extends Label:
	var _target: WeakRef
	var _inspector: EditorInspector
	var _key: String

	var _bounds: Array[int]

	func _init(target: Object, key: String, bounds: Array[int] = []) -> void:
		_bounds = bounds
		_target = weakref(target)
		_key = key
		name = ("KotlinRequiredSlots_" if bounds.is_empty() else "KotlinIntegerRange_") + key
		autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		mouse_filter = Control.MOUSE_FILTER_IGNORE
		visible = false

	func _enter_tree() -> void:
		add_theme_color_override("font_color", get_theme_color("warning_color", "Editor"))
		# The native inspector emits property_edited for both do and undo. Undoing
		# directly through a scene history need not notify the global manager.
		var parent := get_parent()
		while parent != null and not parent is EditorInspector:
			parent = parent.get_parent()
		_inspector = parent as EditorInspector
		if _inspector != null:
			_inspector.property_edited.connect(_edited, CONNECT_DEFERRED)
		EditorInterface.get_editor_undo_redo().version_changed.connect(_refresh, CONNECT_DEFERRED)
		_refresh()

	func _exit_tree() -> void:
		if is_instance_valid(_inspector):
			_inspector.property_edited.disconnect(_edited)
		_inspector = null
		EditorInterface.get_editor_undo_redo().version_changed.disconnect(_refresh)

	func _edited(property: String) -> void:
		if property == _key:
			_refresh()

	func _refresh() -> void:
		if not is_inside_tree():
			return
		var target: Object = _target.get_ref()
		var values: Variant = target.get(_key) if is_instance_valid(target) else null
		if not _bounds.is_empty():
			visible = values is int and (values < _bounds[0] or values > _bounds[1])
			text = ("Kotlin: %s = %d is outside %d..%d. The runtime rejects this value." % [_key, values, _bounds[0], _bounds[1]]) if visible else ""
			return
		var index: int = values.find(null) if values is Array else -1
		visible = index >= 0
		text = ("Kotlin: Fill or remove %s[%d]. The runtime rejects the entire list if any slot is empty." % [_key, index]) if visible else ""


# EditorPropertyFlags narrows the whole mask to uint32_t on each click.
# Edit the declared bits against the current Int64, including unknown bits.
class ExactFlagMask extends EditorProperty:
	var _boxes: Array[CheckBox] = []
	var _masks: Array[int] = []

	func _init(options: String) -> void:
		var rows := VBoxContainer.new()
		add_child(rows)
		for entry in options.split(",", false):
			var pair := entry.split(":", true, 1)
			if pair.size() != 2 or not pair[1].is_valid_int():
				continue
			var mask := pair[1].to_int()
			if mask == 0:
				continue
			var box := CheckBox.new()
			box.text = pair[0]
			box.clip_text = true
			box.pressed.connect(_toggle.bind(box, mask))
			rows.add_child(box)
			add_focusable(box)
			_boxes.append(box)
			_masks.append(mask)

	func _toggle(box: CheckBox, mask: int) -> void:
		var target := get_edited_object()
		if is_read_only() or not is_instance_valid(target):
			return
		var key := get_edited_property()
		var value: Variant = target.get(key)
		if typeof(value) == TYPE_INT:
			emit_changed(key, (value | mask) if box.button_pressed else (value & ~mask))

	func _update_property() -> void:
		var target := get_edited_object()
		if not is_instance_valid(target):
			return
		var value: Variant = target.get(get_edited_property())
		for i in _boxes.size():
			_boxes[i].set_pressed_no_signal(typeof(value) == TYPE_INT and (value & _masks[i]) == _masks[i])

	func _set_read_only(read_only: bool) -> void:
		for box in _boxes:
			box.disabled = read_only


func _parse_begin(object: Object) -> void:
	for info in object.get_property_list():
		var usage: int = info.usage
		if (usage & (PROPERTY_USAGE_STORAGE | PROPERTY_USAGE_EDITOR | PROPERTY_USAGE_READ_ONLY)) != PROPERTY_USAGE_STORAGE:
			continue
		var label := str(info.name).capitalize()
		var hint: String = info.hint_string
		if info.type == TYPE_INT and (usage & PROPERTY_USAGE_CLASS_IS_BITFIELD) != 0 and hint.begins_with("godot_kotlin:flags64:"):
			add_property_editor(info.name, ExactFlagMask.new(hint.trim_prefix("godot_kotlin:flags64:")), false, label)
			continue
		var key_range := IntegerCellRange.INT64
		const ROW_KEY_RANGE_PREFIXES := {
			"godot_kotlin:int8_keys:": IntegerCellRange.INT8,
			"godot_kotlin:uint8_keys:": IntegerCellRange.UINT8,
			"godot_kotlin:int16_keys:": IntegerCellRange.INT16,
			"godot_kotlin:uint16_keys:": IntegerCellRange.UINT16,
			"godot_kotlin:int32_keys:": IntegerCellRange.INT32,
			"godot_kotlin:uint32_keys:": IntegerCellRange.UINT32,
			"godot_kotlin:uint64_keys:": IntegerCellRange.UINT64,
		}
		if info.type == TYPE_DICTIONARY:
			for prefix in ROW_KEY_RANGE_PREFIXES:
				if hint.begins_with(prefix):
					hint = "godot_kotlin:" + hint.trim_prefix(prefix)
					key_range = ROW_KEY_RANGE_PREFIXES[prefix]
					break
			if key_range != IntegerCellRange.INT64 and _flat_cell_width(hint) < 0 and hint not in [INT64_KEY_MAP_HINT, INT64_NONNULL_KEY_MAP_HINT, INT64_KEY_ROW_MAP_HINT, INT64_NONNULL_KEY_ROW_MAP_HINT,
				ULONG_SIGNED_KEY_ROW_MAP_HINT, NULLABLE_ULONG_SIGNED_KEY_ROW_MAP_HINT] and (
				not VALUE_ROW_MAP_HINTS.has(hint) or not VALUE_ROW_MAP_HINTS[hint][0]
			):
				continue
		if info.type == TYPE_ARRAY and hint in [INT64_LIST_HINT, ULONG_LIST_HINT]:
			add_property_editor(info.name, ExactIntegerList.new(hint == ULONG_LIST_HINT), false, label)
		elif info.type == TYPE_ARRAY and hint == INT64_NONNULL_LIST_HINT:
			add_property_editor(info.name, ExactIntegerList.new(false, false), false, label)
		elif info.type == TYPE_ARRAY and hint == INT64_ROWS_HINT:
			add_property_editor(info.name, ExactIntegerRows.new(), false, label)
		elif info.type == TYPE_ARRAY and hint in [ULONG_ROWS_HINT, NULLABLE_ULONG_ROWS_HINT]:
			add_property_editor(info.name, ExactIntegerRows.new(hint == NULLABLE_ULONG_ROWS_HINT, IntegerCellRange.UINT64), false, label)
		elif info.type == TYPE_ARRAY and hint == INT64_NONNULL_ROWS_HINT:
			add_property_editor(info.name, ExactIntegerRows.new(false), false, label)
		elif info.type == TYPE_ARRAY and hint.ends_with("_rows") and (
			hint.begins_with("godot_kotlin:nullable_") or hint.begins_with("godot_kotlin:nonnull_")
		) and INTEGER_ROW_RANGES.has(hint.get_slice("_", 2)):
			var width: int = INTEGER_ROW_RANGES[hint.get_slice("_", 2)]
			add_property_editor(info.name, ExactIntegerRows.new(hint.begins_with("godot_kotlin:nullable"), width), false, label)
		elif info.type == TYPE_ARRAY and VALUE_ROWS_HINTS.has(hint):
			var shape: Array = VALUE_ROWS_HINTS[hint]
			var single_precision: bool = shape[2] if shape.size() > 2 else false
			add_property_editor(info.name, ValueRows.new(shape[0], shape[1], single_precision), false, label)
		elif info.type == TYPE_DICTIONARY and hint in [INT64_STRING_MAP_HINT, ULONG_STRING_MAP_HINT]:
			add_property_editor(info.name, ExactIntegerMap.new(false, false, true, TYPE_INT, hint == ULONG_STRING_MAP_HINT), false, label)
		elif info.type == TYPE_DICTIONARY and _flat_cell_width(hint) >= 0:
			add_property_editor(info.name, ExactIntegerMap.new(true, false, hint.begins_with("godot_kotlin:nullable_"),
				TYPE_INT, false, false, _flat_cell_width(hint), key_range), false, label)
		elif info.type == TYPE_DICTIONARY and hint in [INT64_KEY_MAP_HINT, ULONG_KEY_MAP_HINT]:
			add_property_editor(info.name, ExactIntegerMap.new(true, false, true, TYPE_INT, hint == ULONG_KEY_MAP_HINT, false, IntegerCellRange.INT64, key_range), false, label)
		elif info.type == TYPE_DICTIONARY and hint in [INT64_NONNULL_KEY_MAP_HINT, INT64_NONNULL_STRING_MAP_HINT]:
			add_property_editor(info.name, ExactIntegerMap.new(hint == INT64_NONNULL_KEY_MAP_HINT, false, false, TYPE_INT, false, false, IntegerCellRange.INT64, key_range), false, label)
		elif info.type == TYPE_DICTIONARY and hint in [INT64_STRING_ROW_MAP_HINT, INT64_KEY_ROW_MAP_HINT]:
			add_property_editor(info.name, ExactIntegerMap.new(hint == INT64_KEY_ROW_MAP_HINT, true, true, TYPE_INT, false, false, IntegerCellRange.INT64, key_range), false, label)
		elif info.type == TYPE_DICTIONARY and hint in [INT64_NONNULL_STRING_ROW_MAP_HINT, INT64_NONNULL_KEY_ROW_MAP_HINT]:
			add_property_editor(info.name, ExactIntegerMap.new(hint == INT64_NONNULL_KEY_ROW_MAP_HINT, true, false, TYPE_INT, false, false, IntegerCellRange.INT64, key_range), false, label)
		elif info.type == TYPE_DICTIONARY and hint in [ULONG_STRING_ROW_MAP_HINT, NULLABLE_ULONG_STRING_ROW_MAP_HINT]:
			add_property_editor(info.name, ExactIntegerMap.new(false, true, hint == NULLABLE_ULONG_STRING_ROW_MAP_HINT,
				TYPE_INT, false, false, IntegerCellRange.UINT64), false, label)
		elif info.type == TYPE_DICTIONARY and hint in [ULONG_SIGNED_KEY_ROW_MAP_HINT, NULLABLE_ULONG_SIGNED_KEY_ROW_MAP_HINT]:
			add_property_editor(info.name, ExactIntegerMap.new(true, true, hint == NULLABLE_ULONG_SIGNED_KEY_ROW_MAP_HINT,
				TYPE_INT, false, false, IntegerCellRange.UINT64, key_range), false, label)
		elif info.type == TYPE_DICTIONARY and hint in [ULONG_KEY_ROW_MAP_HINT, NULLABLE_ULONG_KEY_ROW_MAP_HINT]:
			add_property_editor(info.name, ExactIntegerMap.new(true, true, hint == NULLABLE_ULONG_KEY_ROW_MAP_HINT,
				TYPE_INT, false, false, IntegerCellRange.UINT64, IntegerCellRange.UINT64), false, label)
		elif info.type == TYPE_DICTIONARY and hint.begins_with("godot_kotlin:group_"):
			var shape := hint.trim_prefix("godot_kotlin:group_").split("_")
			if shape.size() == 4 and shape[0] in ["string", "stringname", "long", "ulong"] and shape[1] in ["long", "ulong"] \
				and shape[2] in ["long", "ulong", "double", "int32"] and shape[3] in ["nullable", "nonnull"]:
				var outer_width := IntegerCellRange.UINT64 if shape[0] == "ulong" else IntegerCellRange.INT64
				var key_width := IntegerCellRange.UINT64 if shape[1] == "ulong" else IntegerCellRange.INT64
				var cell_width := IntegerCellRange.UINT64 if shape[2] == "ulong" else IntegerCellRange.INT64
				if shape[2] == "int32":
					cell_width = IntegerCellRange.INT32
				var cell_type := TYPE_FLOAT if shape[2] == "double" else TYPE_INT
				add_property_editor(info.name, ExactIntegerMap.new(shape[0] in ["long", "ulong"], false, shape[3] == "nullable",
					cell_type, false, true, cell_width, outer_width, false, key_width, shape[0] == "stringname"), false, label)
		elif info.type == TYPE_DICTIONARY and INT64_GROUP_MAP_HINTS.has(hint):
			var group_shape: Array = INT64_GROUP_MAP_HINTS[hint]
			var group_range: int = group_shape[2] if group_shape.size() > 2 else IntegerCellRange.INT64
			var group_key_range: int = group_shape[3] if group_shape.size() > 3 else IntegerCellRange.INT64
			add_property_editor(info.name, ExactIntegerMap.new(group_shape[0], false, group_shape[1], TYPE_INT,
				false, true, group_range, group_key_range), false, label)
		elif info.type == TYPE_DICTIONARY and VALUE_ROW_MAP_HINTS.has(hint):
			var map_shape: Array = VALUE_ROW_MAP_HINTS[hint]
			var cell_range: int = map_shape[3] if map_shape.size() > 3 else IntegerCellRange.INT64
			var single_precision: bool = map_shape[4] if map_shape.size() > 4 else false
			var widget := ExactIntegerMap.new(map_shape[0], true, map_shape[1], map_shape[2], false, false, cell_range,
				key_range, single_precision)
			add_property_editor(info.name, widget, false, label)

class ExactIntegerProperty extends EditorProperty:
	const MAX_ROWS := 256
	const MAX_TEXT := 8192
	const MIN_MAGNITUDE := "9223372036854775808"
	const MAX_MAGNITUDE := "9223372036854775807"
	const UINT64_MAX_MAGNITUDE := "18446744073709551615"
	const INT64_MIN := -9223372036854775807 - 1
	const UINT64_DECIMAL_CHUNK := 1000000000000000000

	var _status := Label.new()
	var _bounded := true
	var _nonnegative := false

	func _value_description() -> String:
		return "an integer from 0 to " + MAX_MAGNITUDE + " or null" if _nonnegative else "a signed 64-bit integer or null"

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


	func _uint64_bits(token: String) -> Variant:
		if token.is_empty():
			return null
		for index in range(token.length()):
			var code := token.unicode_at(index)
			if code < 48 or code > 57:
				return null
		var digits := token.lstrip("0")
		if digits.length() > UINT64_MAX_MAGNITUDE.length() or (
				digits.length() == UINT64_MAX_MAGNITUDE.length() and digits > UINT64_MAX_MAGNITUDE):
			return null
		if digits.length() < MAX_MAGNITUDE.length() or (
				digits.length() == MAX_MAGNITUDE.length() and digits <= MAX_MAGNITUDE):
			return digits.to_int()
		# Subtract 2^63 in decimal chunks. Each chunk and the signed result fit an int.
		var split_at := digits.length() - 18
		var high_delta := digits.left(split_at).to_int() - 9
		var low_delta := digits.substr(split_at).to_int() - 223372036854775808
		return INT64_MIN + high_delta * UINT64_DECIMAL_CHUNK + low_delta

	func _parse_cells(text: String, label: String, nullable_cells: bool = true,
			cell_range: int = IntegerCellRange.INT64) -> Variant:
		var values := []
		var trimmed := text.strip_edges()
		if trimmed.is_empty():
			return values
		var parts := trimmed.split(",", true, MAX_ROWS)
		if parts.size() > MAX_ROWS:
			_report("%s can contain at most %d entries." % [label, MAX_ROWS])
			return null
		for part in parts:
			var token := part.strip_edges()
			var number: Variant = null
			if token != "null":
				number = _uint64_bits(token) if cell_range == IntegerCellRange.UINT64 else _int64(token)
			if (number == null and (token != "null" or not nullable_cells)) or (_nonnegative and token.begins_with("-")):
				var expected := _value_description() if nullable_cells else "a signed 64-bit integer"
				if cell_range == IntegerCellRange.UINT64:
					expected = "an integer from 0 to " + UINT64_MAX_MAGNITUDE
				_report("%s entry %d must be %s." % [label, values.size() + 1, expected])
				return null
			values.append(number)
		return values


	func _format_integer_row(row: Variant, nullable_cells: bool, cell_range: int = IntegerCellRange.INT64) -> String:
		if not row is Array or row.size() > MAX_ROWS:
			return ""
		var cells := PackedStringArray()
		for cell in row:
			if typeof(cell) != TYPE_INT and (cell != null or not nullable_cells):
				return ""
			if cell != null and not _within_cell_range(cell, cell_range):
				return ""
			cells.append("null" if cell == null else (
				String.num_uint64(cell) if cell_range == IntegerCellRange.UINT64 else str(cell)))
		return "[" + ", ".join(cells) + "]"

	func _parse_integer_row(row: String, label: String, nullable_cells: bool, cell_range: int = IntegerCellRange.INT64) -> Variant:
		if not row.begins_with("[") or not row.ends_with("]"):
			_report("%s must use one bracketed row." % label)
			return null
		var values: Variant = _parse_cells(row.substr(1, row.length() - 2), label, nullable_cells, cell_range)
		if values == null:
			return null
		if values.any(func(number): return number != null and not _within_cell_range(number, cell_range)):
			_report("%s needs %s integer values." % [label, _range_description(cell_range)])
			return null
		if nullable_cells:
			return values
		var typed: Array[int] = []
		typed.assign(values)
		return typed

	func _within_cell_range(value: int, cell_range: int) -> bool:
		match cell_range:
			IntegerCellRange.INT8:
				return value >= -128 and value <= 127
			IntegerCellRange.UINT8:
				return value >= 0 and value <= 255
			IntegerCellRange.INT16:
				return value >= -32768 and value <= 32767
			IntegerCellRange.UINT16:
				return value >= 0 and value <= 65535
			IntegerCellRange.INT32:
				return value >= -2147483648 and value <= 2147483647
			IntegerCellRange.UINT32:
				return value >= 0 and value <= 4294967295
			_:
				return true

	func _range_description(cell_range: int) -> String:
		match cell_range:
			IntegerCellRange.INT8:
				return "signed 8-bit"
			IntegerCellRange.UINT8:
				return "unsigned 8-bit"
			IntegerCellRange.INT16:
				return "signed 16-bit"
			IntegerCellRange.UINT16:
				return "unsigned 16-bit"
			IntegerCellRange.INT32:
				return "signed 32-bit"
			IntegerCellRange.UINT32:
				return "unsigned 32-bit"
			IntegerCellRange.UINT64:
				return "unsigned 64-bit"
			_:
				return "signed 64-bit"

	func _value_cell_description(boolean_cells: bool, nullable_cells: bool) -> String:
		var cell := "a boolean" if boolean_cells else "a string without NUL"
		return "null or " + cell if nullable_cells else cell

	func _valid_value_cells(row: Variant, boolean_cells: bool, nullable_cells: bool) -> bool:
		if not row is Array or row.size() > MAX_ROWS:
			return false
		for cell in row:
			if cell == null and nullable_cells:
				continue
			if typeof(cell) != (TYPE_BOOL if boolean_cells else TYPE_STRING):
				return false
			if not boolean_cells and cell.to_utf8_buffer().has(0):
				return false
		return true

	# Godot JSON replaces a NUL escape with U+FFFD. Inspect escapes before parsing so this editor never silently
	# changes a supplied string; an escaped backslash followed by the literal text "u0000" remains valid.
	func _has_nul_escape(text: String) -> bool:
		var escaped := false
		for index in range(text.length()):
			if escaped:
				if text.substr(index, 5).to_lower() == "u0000":
					return true
				escaped = false
			elif text.substr(index, 1) == "\\":
				escaped = true
		return false

	func _format_double_row(row: Variant, nullable_cells: bool) -> String:
		if not row is Array or row.size() > MAX_ROWS:
			return ""
		var cells := PackedStringArray()
		for cell in row:
			if cell == null and nullable_cells:
				cells.append("null")
				continue
			if typeof(cell) != TYPE_FLOAT or not is_finite(cell):
				return ""
			if cell == 0.0:
				# Godot's JSON writer normalizes the sign of zero. Keep the sign in Inspector text.
				var bytes := PackedByteArray()
				bytes.resize(8)
				bytes.encode_double(0, cell)
				cells.append("-0.0" if bytes[7] & 0x80 else "0.0")
			else:
				cells.append(JSON.stringify(cell, "", true, true))
		return "[" + ",".join(cells) + "]"

	func _parse_double_row(row: String, label: String, nullable_cells: bool, single_precision: bool = false) -> Variant:
		if not row.begins_with("[") or not row.ends_with("]"):
			_report("%s must use one bracketed row." % label)
			return null
		var body := row.substr(1, row.length() - 2).strip_edges()
		var values: Array = []
		if not body.is_empty():
			var parts := body.split(",", true, MAX_ROWS)
			if parts.size() > MAX_ROWS:
				_report("%s can contain at most %d cells." % [label, MAX_ROWS])
				return null
			for part in parts:
				var token := part.strip_edges()
				if token == "null" and nullable_cells:
					values.append(null)
					continue
				if not token.is_valid_float() or not (token.contains(".") or token.to_lower().contains("e")):
					_report("%s needs finite decimal cells%s." % [label, " or null" if nullable_cells else ""])
					return null
				var cell := token.to_float()
				if not is_finite(cell):
					_report("%s contains a nonfinite decimal." % label)
					return null
				if cell == 0.0:
					# The engine parser may silently underflow nonzero decimal text to zero.
					var mantissa := token.to_lower().get_slice("e", 0)
					for character in mantissa:
						if character >= "1" and character <= "9":
							_report("%s contains a nonzero decimal that underflows to zero." % label)
							return null
				if single_precision:
					var narrowed: float = PackedFloat32Array([cell])[0]
					if not is_finite(narrowed) or (cell != 0.0 and narrowed == 0.0):
						_report("%s contains a decimal outside the finite Float32 range." % label)
						return null
					cell = narrowed
				values.append(cell)
		if nullable_cells:
			return values
		var typed: Array[float] = []
		typed.assign(values)
		return typed

	func _format_json_row(row: Variant, boolean_cells: bool, nullable_cells: bool) -> String:
		if not _valid_value_cells(row, boolean_cells, nullable_cells):
			return ""
		return JSON.stringify(row)

	func _parse_json_row(row: String, label: String, boolean_cells: bool, nullable_cells: bool) -> Variant:
		if not row.begins_with("[") or not row.ends_with("]"):
			_report("%s must use one bracketed row." % label)
			return null
		var json := JSON.new()
		if _has_nul_escape(row) or json.parse(row) != OK or not _valid_value_cells(json.data, boolean_cells, nullable_cells):
			_report("%s must be a JSON array with at most %d cells. Each cell must be %s." %
				[label, MAX_ROWS, _value_cell_description(boolean_cells, nullable_cells)])
			return null
		if nullable_cells:
			return json.data
		if boolean_cells:
			var booleans: Array[bool] = []
			booleans.assign(json.data)
			return booleans
		var strings: Array[String] = []
		strings.assign(json.data)
		return strings


class ExactIntegerList extends ExactIntegerProperty:
	var _field := LineEdit.new()
	var _nullable: bool

	func _init(nonnegative: bool = false, nullable: bool = true) -> void:
		_nonnegative = nonnegative
		_nullable = nullable
		var rows := VBoxContainer.new()
		_field.name = "KotlinExactInt64List" if _nullable else "KotlinExactInt64NonNullList"
		_field.placeholder_text = ("0, null, " if _nullable else "0, ") + (MAX_MAGNITUDE if _nonnegative else "-1")
		var value_kind := _value_description() if _nullable else "a signed 64-bit integer"
		_field.tooltip_text = "Enter comma-separated values, each " + value_kind + ". Press Enter to apply."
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
		var values: Variant = _parse_cells(text, "The list", _nullable)
		if values == null:
			return
		if not _nullable:
			var typed: Array[int] = []
			typed.assign(values)
			values = typed
		_report("")
		emit_changed(get_edited_property(), values)


class ExactIntegerMultiline extends ExactIntegerProperty:
	var _field := TextEdit.new()
	var _apply := Button.new()

	func _configure(kind: String, placeholder: String, tooltip: String, prefix: String = "KotlinExactInt64") -> void:
		var rows := VBoxContainer.new()
		_field.name = prefix + kind
		_field.custom_minimum_size.y = 96
		_field.placeholder_text = placeholder
		_field.tooltip_text = tooltip
		_apply.name = prefix.replace("Kotlin", "KotlinApply") + kind
		_apply.text = "Apply"
		rows.add_child(_field)
		rows.add_child(_apply)
		rows.add_child(_status)
		_status.hide()
		add_child(rows)
		set_bottom_editor(rows)
		add_focusable(_field)
		add_focusable(_apply)
		_apply.pressed.connect(_submit)

	func _set_read_only(read_only: bool) -> void:
		_field.editable = _bounded and not read_only
		_apply.disabled = not _field.editable

	func _submit() -> void:
		pass


class ExactIntegerRows extends ExactIntegerMultiline:
	var _nullable_cells: bool
	var _cell_range: int

	func _init(nullable_cells: bool = true, cell_range: int = IntegerCellRange.INT64) -> void:
		_nullable_cells = nullable_cells
		_cell_range = cell_range
		var kind := "Rows" if _nullable_cells else "NonNullRows"
		var example := "[0, null]\n[]" if _nullable_cells else "[0, -1]\n[]"
		if _cell_range == IntegerCellRange.UINT64:
			kind = "NullableULongRows" if _nullable_cells else "ULongRows"
			example = "[null, 18446744073709551615]\n[]" if _nullable_cells else "[0, 18446744073709551615]\n[]"
		var cell_kind := _range_description(_cell_range) + (" integers or null" if _nullable_cells else " integers")
		_configure(kind, example, "Enter one bracketed row of %s per line." % cell_kind)

	func _update_property() -> void:
		var values: Variant = get_edited_object().get(get_edited_property())
		_bounded = values is Array and values.size() <= MAX_ROWS
		var lines := PackedStringArray()
		var length := 0
		if _bounded:
			for row in values:
				var text := _format_integer_row(row, _nullable_cells, _cell_range)
				if text.is_empty():
					_bounded = false
					break
				length += text.length() + (0 if lines.is_empty() else 1)
				if length > MAX_TEXT:
					_bounded = false
					break
				lines.append(text)
		_field.text = "\n".join(lines) if _bounded else ""
		_set_read_only(is_read_only())
		_report("" if _bounded else "This field can edit at most %d rows, %d cells per row and %d characters." %
			[MAX_ROWS, MAX_ROWS, MAX_TEXT])

	func _submit() -> void:
		if not _bounded or is_read_only():
			return
		var text := _field.text
		if text.length() > MAX_TEXT:
			_report("The rows exceed %d characters." % MAX_TEXT)
			return
		var values: Array[Array] = []
		var trimmed := text.strip_edges()
		if not trimmed.is_empty():
			var lines := trimmed.split("\n", true, MAX_ROWS)
			if lines.size() > MAX_ROWS:
				_report("This field can edit at most %d rows." % MAX_ROWS)
				return
			for index in range(lines.size()):
				var row := lines[index].strip_edges()
				var cells: Variant = _parse_integer_row(row, "Row %d" % (index + 1), _nullable_cells, _cell_range)
				if cells == null:
					return
				values.append(cells)
		_report("")
		emit_changed(get_edited_property(), values)


# Boolean and string rows use JSON. Double rows use the same finite decimal parser as row maps.
class ValueRows extends ExactIntegerMultiline:
	var _cell_type: int
	var _nullable: bool
	var _packed: bool
	var _single_precision: bool

	func _init(cell_type: int, nullable_cells: bool, single_precision: bool = false) -> void:
		_single_precision = single_precision
		_cell_type = cell_type
		_nullable = nullable_cells
		_packed = _cell_type == TYPE_STRING and not _nullable
		var kind := "BooleanRows" if _cell_type == TYPE_BOOL else "StringRows"
		if not _nullable:
			kind = "NonNullBooleanRows" if _cell_type == TYPE_BOOL else "PackedStringRows"
		var cell := "true" if _cell_type == TYPE_BOOL else '"text"'
		if _cell_type == TYPE_FLOAT:
			var name := "FloatRows" if _single_precision else "DoubleRows"
			kind = name if _nullable else "NonNull" + name
			cell = "0.5"
		var example := "[" + cell + (", null" if _nullable else "") + "]\n[]"
		_configure(kind, example, "One row per line. Each cell must be " + _cell_description() + ".", "KotlinValue")

	func _cell_description() -> String:
		if _cell_type == TYPE_FLOAT:
			var description := "a finite Float32 decimal" if _single_precision else "a finite decimal"
			return description + " or null" if _nullable else description
		return _value_cell_description(_cell_type == TYPE_BOOL, _nullable)

	func _update_property() -> void:
		var values: Variant = get_edited_object().get(get_edited_property())
		_bounded = values is Array and values.size() <= MAX_ROWS
		var lines := PackedStringArray()
		var length := 0
		if _bounded:
			for row in values:
				if _packed and not row is PackedStringArray:
					_bounded = false
					break
				var cells: Variant = Array(row) if _packed else row
				var text := _format_double_row(cells, _nullable) if _cell_type == TYPE_FLOAT \
					else _format_json_row(cells, _cell_type == TYPE_BOOL, _nullable)
				if text.is_empty():
					_bounded = false
					break
				length += text.length() + (0 if lines.is_empty() else 1)
				if length > MAX_TEXT:
					_bounded = false
					break
				lines.append(text)
		_field.text = "\n".join(lines) if _bounded else ""
		_set_read_only(is_read_only())
		_report("" if _bounded else "This editor accepts at most %d rows, %d typed cells per row and %d characters." % [MAX_ROWS, MAX_ROWS, MAX_TEXT])

	func _submit() -> void:
		if not _bounded or is_read_only():
			return
		if _field.text.length() > MAX_TEXT:
			_report("The rows exceed %d characters." % MAX_TEXT)
			return
		var values: Array[Array] = []
		var packed_values: Array[PackedStringArray] = []
		var text := _field.text.strip_edges()
		if not text.is_empty():
			var lines := text.split("\n", true, MAX_ROWS)
			if lines.size() > MAX_ROWS:
				_report("This editor accepts at most %d rows." % MAX_ROWS)
				return
			for index in range(lines.size()):
				var label := "Row %d" % (index + 1)
				var line := lines[index].strip_edges()
				var row: Variant = _parse_double_row(line, label, _nullable, _single_precision) if _cell_type == TYPE_FLOAT \
					else _parse_json_row(line, label, _cell_type == TYPE_BOOL, _nullable)
				if row == null:
					return
				if _packed:
					packed_values.append(PackedStringArray(row))
				else:
					values.append(row)
		_report("")
		emit_changed(get_edited_property(), packed_values if _packed else values)


class ExactIntegerMap extends ExactIntegerMultiline:
	var _integer_keys: bool
	var _row_values: bool
	var _nullable_cells: bool
	var _cell_type: int
	var _nested_groups: bool
	var _cell_range: int
	var _key_range: int
	var _group_key_range: int
	var _single_precision: bool
	var _name_keys: bool

	func _flat_value_description() -> String:
		if _nonnegative:
			return _value_description()
		return "a %s integer%s" % [_range_description(_cell_range), " or null" if _nullable_cells else ""]

	func _init(integer_keys: bool, row_values: bool = false, nullable_cells: bool = true, cell_type: int = TYPE_INT,
			nonnegative: bool = false, nested_groups: bool = false, cell_range: int = IntegerCellRange.INT64,
			key_range: int = IntegerCellRange.INT64, single_precision: bool = false, group_key_range: int = -1,
			name_keys: bool = false) -> void:
		_name_keys = name_keys
		_single_precision = single_precision
		_nonnegative = nonnegative
		_integer_keys = integer_keys
		_row_values = row_values
		_nullable_cells = nullable_cells
		_cell_type = cell_type
		_nested_groups = nested_groups
		_cell_range = cell_range
		_key_range = key_range
		_group_key_range = cell_range if group_key_range < 0 else group_key_range
		var kind := "KeyMap" if integer_keys else "StringMap"
		var placeholder := "1: 0\n2: null" if integer_keys else '"name": 0\n"unset": null'
		var key_description := "a %s integer" % _range_description(_key_range) if integer_keys else "a quoted string"
		if _name_keys:
			key_description = "a quoted StringName"
		var tooltip := "Enter %s key and %s per line." % [key_description, _flat_value_description()]
		if _nested_groups:
			kind = ("" if _nullable_cells else "NonNull") + ("NameGroupMap" if _name_keys else "KeyGroupMap" if _integer_keys else "GroupMap")
			var first_key := "1" if _integer_keys else '"name"'
			var second_key := "2" if _integer_keys else '"unset"'
			placeholder = "%s: {1: 0, 2: %s}\n%s: {}" % [first_key, "null" if _nullable_cells else "-1", second_key]
			var value_kind := _range_description(_cell_range) + (" integers or null" if _nullable_cells else " integers")
			if _cell_type == TYPE_FLOAT:
				placeholder = '%s: {1: 0.25, 2: %s}\n%s: {}' % [first_key, "null" if _nullable_cells else "1.5", second_key]
				value_kind = "finite decimals" + (" or null" if _nullable_cells else "")
			tooltip = "Enter %s group key and a map of %s integer keys to %s per line." % [key_description, _range_description(_group_key_range), value_kind]
		elif _row_values:
			kind = "KeyRowMap" if _integer_keys else "StringRowMap"
			var cell_kind := "signed 64-bit integers or null" if _nullable_cells else "signed 64-bit integers"
			var first_example := "0"
			var second_example := "-1"
			if _cell_range != IntegerCellRange.INT64:
				match _cell_range:
					IntegerCellRange.INT8:
						kind = "Int8" + kind
					IntegerCellRange.UINT8:
						kind = "UInt8" + kind
						second_example = "255"
					IntegerCellRange.INT16:
						kind = "Int16" + kind
					IntegerCellRange.UINT16:
						kind = "UInt16" + kind
						second_example = "65535"
					IntegerCellRange.INT32:
						kind = "Int32" + kind
					IntegerCellRange.UINT32:
						kind = "UInt32" + kind
						second_example = "4294967295"
					IntegerCellRange.UINT64:
						kind = "ULong" + kind
						second_example = UINT64_MAX_MAGNITUDE
				cell_kind = _range_description(_cell_range) + " integers"
				if _nullable_cells:
					cell_kind += " or null"
			elif _cell_type == TYPE_BOOL:
				kind = "Boolean" + kind
				cell_kind = _value_cell_description(true, _nullable_cells)
				first_example = "true"
				second_example = "false"
			elif _cell_type == TYPE_FLOAT:
				kind = ("Float" if _single_precision else "Double") + kind
				cell_kind = "finite Float32 decimals" if _single_precision else "finite decimals"
				if _nullable_cells:
					cell_kind += " or null"
				first_example = "0.5"
				second_example = "-1.125"
			elif _cell_type == TYPE_STRING:
				kind = "Text" + kind
				cell_kind = _value_cell_description(false, _nullable_cells)
				first_example = '"text"'
				second_example = '""'
			if not _nullable_cells:
				kind = "NonNull" + kind
			placeholder = ("%s: [%s, %s]\n%s: []" % [
				"1" if _integer_keys else '"name"', first_example, "null" if _nullable_cells else second_example,
				"2" if _integer_keys else '"unset"'])
			tooltip = "Enter %s key and a bracketed %srow of %s per line." % [key_description, "JSON " if _cell_type in [TYPE_BOOL, TYPE_STRING] else "", cell_kind]
		elif not _nullable_cells:
			kind = "NonNull" + kind
			placeholder = placeholder.replace("null", "1")
			tooltip = "Enter %s key and %s per line." % [key_description, _flat_value_description()]
		_configure(kind, placeholder, tooltip, "KotlinValue" if _cell_type != TYPE_INT else "KotlinExactInt64")

	func _update_property() -> void:
		var values: Variant = get_edited_object().get(get_edited_property())
		_bounded = values is Dictionary and values.size() <= MAX_ROWS
		var lines := PackedStringArray()
		var length := 0
		if _bounded:
			for key in values:
				if _integer_keys and (typeof(key) != TYPE_INT or not _within_cell_range(key, _key_range)):
					_bounded = false
					break
				var value: Variant = values[key]
				var key_text: String
				if _integer_keys:
					key_text = String.num_uint64(key) if _key_range == IntegerCellRange.UINT64 else str(key)
				else:
					key_text = JSON.stringify(str(key) if _name_keys else key)
				var value_text: String
				if _nested_groups:
					value_text = _format_group(value)
				elif _cell_type == TYPE_FLOAT:
					value_text = _format_double_row(value, _nullable_cells)
				elif _cell_type != TYPE_INT:
					value_text = _format_json_row(value, _cell_type == TYPE_BOOL, _nullable_cells)
				elif _row_values:
					value_text = _format_integer_row(value, _nullable_cells, _cell_range)
				else:
					value_text = "null" if value == null else (String.num_uint64(value) if _cell_range == IntegerCellRange.UINT64 else str(value))
				if (_row_values or _nested_groups) and value_text.is_empty():
					_bounded = false
					break
				var row := "%s: %s" % [key_text, value_text]
				length += row.length() + (0 if lines.is_empty() else 1)
				if length > MAX_TEXT:
					_bounded = false
					break
				lines.append(row)
		_field.text = "\n".join(lines) if _bounded else ""
		_set_read_only(is_read_only())
		var limit := ("This field can edit at most %d entries, %d cells per row and %d characters." % [MAX_ROWS, MAX_ROWS, MAX_TEXT]
			if _row_values or _nested_groups else "This field can edit at most %d entries and %d characters." % [MAX_ROWS, MAX_TEXT])
		_report("" if _bounded else limit)

	func _submit() -> void:
		if not _bounded or is_read_only():
			return
		var text := _field.text
		if text.length() > MAX_TEXT:
			_report("The map exceeds %d characters." % MAX_TEXT)
			return
		var values := _empty_values()
		var trimmed := text.strip_edges()
		if not trimmed.is_empty():
			var lines := trimmed.split("\n", true, MAX_ROWS)
			if lines.size() > MAX_ROWS:
				_report("This field can edit at most %d entries." % MAX_ROWS)
				return
			var json := JSON.new()
			for index in range(lines.size()):
				var line := lines[index].strip_edges()
				var key: Variant
				var token: String
				if _integer_keys:
					var colon := line.find(":")
					var key_token := line.substr(0, colon).strip_edges() if colon >= 0 else ""
					key = _uint64_bits(key_token) if _key_range == IntegerCellRange.UINT64 else _int64(key_token)
					if key == null or not _within_cell_range(key, _key_range):
						_report("Line %d must use a %s integer key followed by a colon." % [index + 1, _range_description(_key_range)])
						return
					token = line.substr(colon + 1).strip_edges()
				else:
					var closing := _closing_quote(line)
					var tail := line.substr(closing + 1).strip_edges()
					if closing < 0 or not tail.begins_with(":") or json.parse(line.substr(0, closing + 1)) != OK:
						_report("Line %d must use a quoted string key followed by a colon." % (index + 1))
						return
					key = json.data
					if _name_keys:
						if key.length() > 256:
							_report("Line %d exceeds 256 characters in the StringName key." % (index + 1))
							return
						for offset in range(key.length()):
							if key.unicode_at(offset) == 0:
								_report("Line %d contains a null character in the StringName key." % (index + 1))
								return
						key = StringName(key)
					token = tail.substr(1).strip_edges()
				if values.has(key):
					_report("Line %d repeats a key." % (index + 1))
					return
				if _nested_groups:
					var group: Variant = _parse_group(token, index + 1)
					if group == null:
						return
					values[key] = group
				elif _row_values:
					var label := "Row %d" % (index + 1)
					var row: Variant
					match _cell_type:
						TYPE_INT:
							row = _parse_integer_row(token, label, _nullable_cells, _cell_range)
						TYPE_FLOAT:
							row = _parse_double_row(token, label, _nullable_cells, _single_precision)
						_:
							row = _parse_json_row(token, label, _cell_type == TYPE_BOOL, _nullable_cells)
					if row == null:
						return
					values[key] = row
				else:
					var number: Variant = (_uint64_bits(token) if _cell_range == IntegerCellRange.UINT64 else _int64(token)) if token != "null" else null
					if (number == null and (token != "null" or not _nullable_cells)) or (_nonnegative and token.begins_with("-")) or (number != null and not _within_cell_range(number, _cell_range)):
						var expected := _flat_value_description()
						_report("Line %d must use %s." % [index + 1, expected])
						return
					values[key] = number
		_report("")
		emit_changed(get_edited_property(), values)

	func _format_group(value: Variant) -> String:
		if not value is Dictionary or value.size() > MAX_ROWS:
			return ""
		var entries := PackedStringArray()
		for key in value:
			var cell: Variant = value[key]
			if typeof(key) != TYPE_INT or (typeof(cell) != _cell_type and (cell != null or not _nullable_cells)):
				return ""
			var key_text := String.num_uint64(key) if _group_key_range == IntegerCellRange.UINT64 else str(key)
			var cell_text := "null"
			if cell != null:
				if _cell_type == TYPE_FLOAT:
					var row := _format_double_row([cell], false)
					if row.is_empty():
						return ""
					cell_text = row.substr(1, row.length() - 2)
				else:
					cell_text = String.num_uint64(cell) if _cell_range == IntegerCellRange.UINT64 else str(cell)
			entries.append("%s: %s" % [key_text, cell_text])
		return "{" + ", ".join(entries) + "}"

	func _parse_group(text: String, line: int) -> Variant:
		if not text.begins_with("{") or not text.ends_with("}"):
			_report("Line %d must use a group enclosed in braces." % line)
			return null
		var nullable_values: Dictionary[int, Variant] = {}
		var integer_values: Dictionary[int, int] = {}
		var float_values: Dictionary[int, float] = {}
		var result: Dictionary = nullable_values if _nullable_cells else (float_values if _cell_type == TYPE_FLOAT else integer_values)
		var body := text.substr(1, text.length() - 2).strip_edges()
		if body.is_empty():
			return result
		var parts := body.split(",", true, MAX_ROWS)
		if parts.size() > MAX_ROWS:
			_report("Line %d can contain at most %d entries." % [line, MAX_ROWS])
			return null
		for entry in parts:
			var colon := entry.find(":")
			var unsigned := _cell_range == IntegerCellRange.UINT64
			var key: Variant = null
			if colon >= 0:
				var spelling := entry.substr(0, colon).strip_edges()
				key = _uint64_bits(spelling) if _group_key_range == IntegerCellRange.UINT64 else _int64(spelling)
			if key == null or not _within_cell_range(key, _group_key_range) or result.has(key):
				_report("Line %d needs distinct %s integer keys." % [line, _range_description(_group_key_range)])
				return null
			var token := entry.substr(colon + 1).strip_edges()
			var value: Variant = null
			if _cell_type == TYPE_FLOAT:
				var row: Variant = _parse_double_row("[" + token + "]", "Line %d" % line, _nullable_cells)
				if row == null or row.size() != 1:
					return null
				result[key] = row[0]
				continue
			if token != "null":
				value = _uint64_bits(token) if unsigned else _int64(token)
			if (value == null and (token != "null" or not _nullable_cells)) or (value != null and not _within_cell_range(value, _cell_range)):
				var expected := "a %s integer" % _range_description(_cell_range)
				if _nullable_cells:
					expected += " or null"
				_report("Line %d needs %s for each value." % [line, expected])
				return null
			result[key] = value
		return result

	func _empty_values() -> Dictionary:
		if _nested_groups:
			if _name_keys:
				var name_groups: Dictionary[StringName, Dictionary] = {}
				return name_groups
			var string_groups: Dictionary[String, Dictionary] = {}
			var integer_groups: Dictionary[int, Dictionary] = {}
			return integer_groups if _integer_keys else string_groups
		if _row_values:
			var int_rows: Dictionary[int, Array] = {}
			var string_rows: Dictionary[String, Array] = {}
			return int_rows if _integer_keys else string_rows
		if not _nullable_cells:
			var integer_keys: Dictionary[int, int] = {}
			var string_keys: Dictionary[String, int] = {}
			return integer_keys if _integer_keys else string_keys
		var int_values: Dictionary[int, Variant] = {}
		var string_values: Dictionary[String, Variant] = {}
		return int_values if _integer_keys else string_values

	func _closing_quote(text: String) -> int:
		if not text.begins_with('"'):
			return -1
		var escaped := false
		for index in range(1, text.length()):
			var character := text[index]
			if text.unicode_at(index) < 32:
				return -1
			if escaped:
				if character == "u" and text.substr(index + 1, 4) == "0000":
					return -1
				escaped = false
			elif character == "\\":
				escaped = true
			elif character == '"':
				return index
		return -1
