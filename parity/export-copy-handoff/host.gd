@tool
extends EditorPlugin

const SCRIPT := "@SCRIPT@"
var exporter: EditorExportPlugin
var factory: Node

func _enter_tree() -> void:
	var script := load(SCRIPT) as Script
	if script == null or not script.can_instantiate() or not script.is_tool():
		push_error("EXPORT_COPY missing tool script")
		return
	if SCRIPT.ends_with(".cs"):
		factory = Node.new()
		factory.set_script(script)
		add_child(factory)
		exporter = factory.call(&"CreateExporter") as EditorExportPlugin
	else:
		exporter = EditorExportPlugin.new()
		exporter.set_script(script)
	if exporter == null:
		push_error("EXPORT_COPY missing exporter")
		return
	add_export_plugin(exporter)
	get_tree().set_meta(&"customization_exporter_id", exporter.get_instance_id())
	print("EXPORT_COPY_REGISTERED")

func _exit_tree() -> void:
	if exporter != null:
		remove_export_plugin(exporter)
		exporter = null
	if factory != null:
		factory.free()
		factory = null
