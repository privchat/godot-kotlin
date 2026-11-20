@tool
extends EditorPlugin

var exporter: EditorExportPlugin
var source_resource: Resource
var source_scene: PackedScene

func _enter_tree() -> void:
	source_resource = load("res://customization/payload.tres")
	source_scene = load("res://customization/payload.tscn")
	exporter = EditorExportPlugin.new()
	exporter.set_script(load("res://scripts/kotlin_export_customization.kt"))
	add_export_plugin(exporter)

func _exit_tree() -> void:
	var node := source_scene.instantiate()
	var cached: bool = source_resource.resource_name == "AuthorResource" \
		and node.get_meta(&"customized") == "AuthorScene" \
		and node.get_meta(&"payload").resource_name == "AuthorResource"
	node.free()
	var path := OS.get_environment("GODOT_KOTLIN_PIPELINE_LOG")
	var file := FileAccess.open(path, FileAccess.READ_WRITE if FileAccess.file_exists(path) else FileAccess.WRITE_READ)
	if file != null:
		file.seek_end()
		file.store_line("customize:source_cache:original=" + str(cached))
	remove_export_plugin(exporter)
	exporter = null
	source_resource = null
	source_scene = null
