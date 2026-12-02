@tool
extends EditorPlugin

const INPUTS := ["accepted", "declined", "unchanged", "recovered"]
const PREFIX := "postreplacement_"
const SCRIPT_PATH := "@SCRIPT@"

func _enter_tree() -> void:
	verify.call_deferred()

func frames(count: int) -> void:
	for frame in count:
		await get_tree().process_frame

func key(field: String) -> StringName:
	return StringName(PREFIX + field)

func reset_metadata() -> void:
	for field in ["source_file", "source_id", "copy_id"]:
		Engine.remove_meta(key(field))

func artifact(source: String, label: String, replaced: bool) -> bool:
	var packed := ResourceLoader.load(source, "PackedScene", ResourceLoader.CACHE_MODE_IGNORE) as PackedScene
	if packed == null:
		return false
	var root := packed.instantiate()
	if root == null:
		return false
	var child := root.get_node_or_null("ChildA")
	var marker := root.get_node_or_null("Replacement_" + label)
	var owned := child != null and child.owner == root
	owned = owned and (marker != null and marker.owner == root if replaced else marker == null)
	var correct := root is Node3D and root.name == "EscnRoot" and root.get_child_count() == (2 if replaced else 1)
	root.free()
	return owned and correct

# The baseline intentionally observes outstanding fixture temporaries before releasing them.
# Do not touch any live node that belongs to the editor or a packed instance.
func free_baseline_temporary(id: int) -> void:
	if id == 0 or not is_instance_id_valid(id):
		return
	var temporary := instance_from_id(id) as Node3D
	if temporary != null and temporary.name == "EscnRoot" and not temporary.is_inside_tree() and temporary.get_parent() == null:
		temporary.free()

func verify() -> void:
	var filesystem := EditorInterface.get_resource_filesystem()
	for frame in 300:
		if not filesystem.is_scanning() and FileAccess.file_exists("res://escn/recovered.escn.import"):
			break
		await get_tree().process_frame

	var failures := 0
	for label in INPUTS:
		reset_metadata()
		var source := "res://escn/%s.escn" % label
		var config := ConfigFile.new()
		if config.load(source + ".import") != OK:
			failures += 1
			continue
		config.set_value("params", "import_script/path", SCRIPT_PATH)
		if config.save(source + ".import") != OK:
			failures += 1
			continue
		filesystem.reimport_files(PackedStringArray([source]))
		await frames(8)
		var source_id: int = Engine.get_meta(key("source_id"), 0)
		var copy_id: int = Engine.get_meta(key("copy_id"), 0)
		var called: bool = Engine.get_meta(key("source_file"), "") == source and source_id != 0
		var replaced: bool = label == "accepted" or label == "recovered"
		var correct := artifact(source, label, replaced)
		var source_released := source_id != 0 and not is_instance_id_valid(source_id)
		var copy_released := copy_id == 0 if label == "unchanged" else copy_id != 0 and not is_instance_id_valid(copy_id)
		var distinct := copy_id == 0 if label == "unchanged" else copy_id != 0 and copy_id != source_id
		failures += int(not (called and correct and source_released and copy_released and distinct))
		print("CSHARP_EDITOR_POSTIMPORT_REPLACE_CASE ", label, " called=", called, " artifact=", correct,
			" source_released=", source_released, " copy_released=", copy_released, " distinct=", distinct)
		free_baseline_temporary(source_id)
		free_baseline_temporary(copy_id)

	reset_metadata()
	print("CSHARP_EDITOR_POSTIMPORT_REPLACE_RESULT failures=", failures)
	get_tree().quit(1 if failures else 0)
