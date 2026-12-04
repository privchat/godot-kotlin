extends SceneTree

class LocalRelay:
	extends Node

	func clear_icon(editor: CodeEdit, line: int, gutter: int) -> void:
		editor.set_line_gutter_icon(line, gutter, null)

	func metadata_cycle(editor: CodeEdit, line: int, gutter: int, diagnostic_id: int) -> bool:
		var snapshot: Dictionary = editor.get_line_gutter_metadata(line, gutter)
		editor.set_line_gutter_metadata(line, gutter, null)
		return snapshot.detail.get_instance_id() == diagnostic_id and snapshot.detail == snapshot.repeat \
			and snapshot.range == PackedInt32Array([2, 8]) and editor.get_line_gutter_metadata(line, gutter) == null

const DOCUMENT := "preamble\nval observed = 2\nend"

func _initialize() -> void:
	call_deferred("_run")

func _icon(width: int) -> PlaceholderTexture2D:
	var result := PlaceholderTexture2D.new()
	result.size = Vector2(width, 15)
	return result

func _round_trip(editor: CodeEdit, extension: String) -> bool:
	var path := "user://codeedit-gutter-resources" + extension
	var packed := PackedScene.new()
	if packed.pack(editor) != OK or ResourceSaver.save(packed, path) != OK:
		return false
	var loaded := ResourceLoader.load(path, "PackedScene", ResourceLoader.CACHE_MODE_IGNORE) as PackedScene
	if loaded == null:
		DirAccess.remove_absolute(path)
		return false
	var instance := loaded.instantiate() as CodeEdit
	var valid := instance.text == DOCUMENT and instance.get_gutter_count() < editor.get_gutter_count()
	instance.free()
	DirAccess.remove_absolute(path)
	return valid

func _settle(relay: Node) -> void:
	if relay.has_method("settle_managed_references"):
		relay.call("settle_managed_references")

func _run() -> void:
	var relay: Node
	if "--stock" in OS.get_cmdline_user_args():
		relay = LocalRelay.new()
	else:
		var script := load("res://scripts/kotlin_codeedit_gutter_resources.kt")
		if script == null or not script.can_instantiate():
			quit(1)
			return
		relay = script.new()
	root.add_child(relay)
	var editor := CodeEdit.new()
	root.add_child(editor)
	editor.text = DOCUMENT
	var diagnostic_gutter := editor.get_gutter_count()
	editor.add_gutter()
	editor.set_gutter_type(diagnostic_gutter, TextEdit.GUTTER_TYPE_ICON)
	editor.add_gutter()
	var sibling_gutter := diagnostic_gutter + 1
	editor.set_gutter_type(sibling_gutter, TextEdit.GUTTER_TYPE_ICON)
	var retired := _icon(22)
	var diagnostic := _icon(44)
	var sibling := _icon(66)
	var retired_id := retired.get_instance_id()
	var diagnostic_id := diagnostic.get_instance_id()
	var sibling_id := sibling.get_instance_id()
	editor.set_line_gutter_icon(1, diagnostic_gutter, retired)
	editor.set_line_gutter_metadata(1, diagnostic_gutter, {
		"detail": diagnostic, "repeat": diagnostic, "range": PackedInt32Array([2, 8]),
	})
	editor.set_line_gutter_icon(1, sibling_gutter, sibling)
	editor.set_line_gutter_metadata(1, sibling_gutter, "other-diagnostic")
	editor.set_line_gutter_icon(2, diagnostic_gutter, sibling)
	editor.set_line_gutter_metadata(2, diagnostic_gutter, "other-line")
	editor.select(1, 0, 1, 3)
	editor.insert_line_at(0, "added line")
	var shifted := editor.get_line(2) == "val observed = 2" and editor.get_line_gutter_icon(2, diagnostic_gutter) == retired \
		and editor.get_line_gutter_icon(3, diagnostic_gutter) == sibling and editor.get_selected_text() == "val"
	var rejection := true
	if relay.has_method("reject_invalid"):
		rejection = relay.call("reject_invalid", editor, 2, diagnostic_gutter) \
			and editor.get_line_gutter_icon(2, diagnostic_gutter) == retired
		print("CODEEDIT_GUTTER_RESOURCES_NATIVE rejected=", rejection)
	retired = null
	diagnostic = null
	relay.call("clear_icon", editor, 2, diagnostic_gutter)
	var snapshot: bool = relay.call("metadata_cycle", editor, 2, diagnostic_gutter, diagnostic_id)
	var cleared: bool = editor.get_line_gutter_icon(2, diagnostic_gutter) == null \
		and editor.get_line_gutter_metadata(2, diagnostic_gutter) == null
	editor.remove_line_at(0)
	var preserved: bool = editor.text == DOCUMENT and editor.get_selected_text() == "val" \
		and editor.get_line_gutter_icon(1, sibling_gutter) == sibling \
		and editor.get_line_gutter_metadata(1, sibling_gutter) == "other-diagnostic" \
		and editor.get_line_gutter_icon(2, diagnostic_gutter) == sibling \
		and editor.get_line_gutter_metadata(2, diagnostic_gutter) == "other-line" \
		and editor.get_line_gutter_icon(1, diagnostic_gutter) == null
	_settle(relay)
	var released := not is_instance_id_valid(retired_id) and not is_instance_id_valid(diagnostic_id)
	var text := _round_trip(editor, ".tscn")
	var binary := _round_trip(editor, ".scn")
	sibling = null
	editor.free()
	_settle(relay)
	released = released and not is_instance_id_valid(sibling_id)
	relay.free()
	print("CODEEDIT_GUTTER_RESOURCES shifted=", shifted, " snapshot=", snapshot, " cleared=", cleared,
		" preserved=", preserved, " text=", text, " binary=", binary, " released=", released)
	var ok: bool = rejection and shifted and snapshot and cleared and preserved and text and binary and released
	print("CODEEDIT_GUTTER_RESOURCES_RESULT failures=", 0 if ok else 1)
	quit(0 if ok else 1)
