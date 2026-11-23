@tool
extends EditorExportPlatformExtension

func _get_name() -> String:
	return "Publication Options"

func _get_os_name() -> String:
	return "PublicationOptions"

func _get_platform_features() -> PackedStringArray:
	return ["publication"]

func _get_preset_features(_preset: EditorExportPreset) -> PackedStringArray:
	return []
