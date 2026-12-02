extends SceneTree


func _initialize() -> void:
	var first := OS.get_environment("GODOT_KOTLIN_ARCHIVE_READ") == "embedded"
	var archive := "embedded.bin" if first else "base.pck"
	var path := ProjectSettings.globalize_path("res://archives/" + archive)
	var mounted := ProjectSettings.load_resource_pack(path, true)
	var prior := FileAccess.get_file_as_string("res://fixture/changed.probe")
	var stable := FileAccess.get_file_as_string("res://fixture/stable.probe") == "r149-stable"
	var patch := true
	if not first:
		patch = ProjectSettings.load_resource_pack(ProjectSettings.globalize_path("res://archives/patch.pck"), true) \
			and FileAccess.get_file_as_string("res://fixture/changed.probe") == "r149-new" \
			and FileAccess.get_file_as_string("res://fixture/stable.probe") == "r149-stable"
	var good := mounted and prior == "r149-old" and stable and patch
	print("CSHARP_EDITOR_EXPORT_ARCHIVES_READ archive=%s mounted=%s old=%s stable=%s patch=%s" % [archive, mounted, prior == "r149-old", stable, patch])
	quit(0 if good else 1)
