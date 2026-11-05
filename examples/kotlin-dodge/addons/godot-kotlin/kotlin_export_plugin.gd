@tool
extends EditorExportPlugin

# Counts what it skipped so the export log says so; `dev.py` asserts both this line and that no `.kt` was stored.
var _skipped := 0

func _get_name() -> String:
	return "GodotKotlin"

func _export_begin(_features: PackedStringArray, _is_debug: bool, _path: String, _flags: int) -> void:
	_skipped = 0

func _export_file(path: String, _type: String, _features: PackedStringArray) -> void:
	if path.get_extension() == "kt":
		_skipped += 1
		skip()

func _export_end() -> void:
	print("GODOT_KOTLIN_EXPORT skipped_kt_sources=", _skipped)
