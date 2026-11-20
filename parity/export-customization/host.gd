@tool
extends EditorPlugin

var exporter: EditorExportPlugin
var source_resource: Resource
var source_scene: PackedScene
var managed_factory: Node
var registered := false

func note(value: String) -> void:
	var path := OS.get_environment("GODOT_KOTLIN_PIPELINE_LOG")
	var file := FileAccess.open(path, FileAccess.READ_WRITE if FileAccess.file_exists(path) else FileAccess.WRITE_READ)
	if file != null:
		file.seek_end()
		file.store_line("customize:" + value)

func _enter_tree() -> void:
	source_resource = load("res://customization/payload.tres")
	source_scene = load("res://customization/payload.tscn")
	var script := load("res://scripts/kotlin_export_customization.kt") as Script
	if script == null:
		push_error("EXPORT_CUSTOMIZATION_ACTIVATION missing tool script")
		return
	if script.resource_path.ends_with(".cs"):
		print("EXPORT_CUSTOMIZATION_ACTIVATION script=", script.resource_path,
			" base=", script.get_instance_base_type(), " tool=", script.is_tool(),
			" instantiable=", script.can_instantiate())
		if script.get_instance_base_type() != &"Node" or not script.is_tool() or not script.can_instantiate():
			push_error("EXPORT_CUSTOMIZATION_ACTIVATION C# factory script is unavailable")
			return
		managed_factory = Node.new()
		managed_factory.set_script(script)
		add_child(managed_factory)
		if not managed_factory.has_method(&"ManagedSentinel"):
			push_error("EXPORT_CUSTOMIZATION_ACTIVATION managed factory method did not attach")
			return
		var sentinel := str(managed_factory.call(&"ManagedSentinel"))
		note("factory:sentinel:" + sentinel)
		if sentinel != "ExportCustomizationFactory:v1":
			push_error("EXPORT_CUSTOMIZATION_ACTIVATION wrong managed assembly or factory")
			return
		exporter = managed_factory.call(&"CreateExporter") as EditorExportPlugin
		if exporter == null or exporter.get_meta(&"managed_factory", "") != sentinel:
			push_error("EXPORT_CUSTOMIZATION_ACTIVATION managed exporter construction failed")
			return
		var name := str(managed_factory.call(&"ManagedExporterName", exporter))
		note("factory:exporter:" + name)
		if name != "KotlinExportCustomization":
			push_error("EXPORT_CUSTOMIZATION_ACTIVATION wrong managed exporter type")
			return
	else:
		exporter = EditorExportPlugin.new()
		exporter.set_script(script)
	get_tree().set_meta(&"customization_exporter_id", exporter.get_instance_id())
	add_export_plugin(exporter)
	registered = true
	print("EXPORT_CUSTOMIZATION_ACTIVATION registered=true")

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
	if registered:
		remove_export_plugin(exporter)
	registered = false
	exporter = null
	if managed_factory != null:
		managed_factory.free()
		managed_factory = null
	source_resource = null
	source_scene = null
