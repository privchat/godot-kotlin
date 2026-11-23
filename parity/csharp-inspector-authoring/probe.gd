@tool
extends EditorPlugin

const MARK := &"authored_inspector_target"
const SCORE := &"score"
const FROZEN := &"frozen"

func _enter_tree() -> void:
	_probe.call_deferred()

func _frames(count := 8) -> void:
	for frame in count:
		await get_tree().process_frame

func _score_row(inspector: EditorInspector, key: StringName) -> EditorProperty:
	for candidate in inspector.find_children("*", "EditorProperty", true, false):
		if candidate.get_edited_property() == key:
			return candidate
	return null

func _widget(row: EditorProperty) -> SpinBox:
	return row.find_child("AuthoredValue", true, false) as SpinBox if row != null else null

func _probe() -> void:
	await _frames(12)
	var extension_script := load("@SCRIPT@") as Script
	var target_script := load("res://authored_inspector_target.gd") as Script
	if extension_script == null or target_script == null or not extension_script.is_tool():
		print("CSHARP_INSPECTOR_AUTHORING_RESULT failures=1 mount=false")
		get_tree().quit(1)
		return
	var inspector := EditorInterface.get_inspector()
	var passes := 0
	for round in 2:
		var target := Node.new()
		target.set_script(target_script)
		target.set_meta(MARK, true)
		add_child(target)
		var extension := EditorInspectorPlugin.new()
		extension.set_script(extension_script)
		var extension_id := extension.get_instance_id()
		add_inspector_plugin(extension)
		EditorInterface.inspect_object(target, "", true)
		await _frames()

		var score := _score_row(inspector, SCORE)
		var frozen := _score_row(inspector, FROZEN)
		var score_widget := _widget(score)
		var frozen_widget := _widget(frozen)
		var category := inspector.find_child("AuthoredNodeCategory", true, false) as Label
		var group := inspector.find_child("AuthoredGroup", true, false) as Label
		var layout := (category != null and group != null and category.text == "Category: Node"
			and group.text == "Group: Authored Values" and inspector.get_edited_object() == target)
		var initial := (score_widget != null and frozen_widget != null
			and score_widget.value == 7 and score_widget.editable and frozen_widget.value == 11 and not frozen_widget.editable)

		var changed := false
		var readonly := false
		var undone := false
		var redone := false
		var refreshed := false
		var history_manager := get_undo_redo()
		var history := history_manager.get_history_undo_redo(history_manager.get_object_history_id(target))
		if initial:
			if history != null:
				history.clear_history()
			score.set_read_only(true)
			score_widget.value = 95
			var dynamic_gate: bool = not score_widget.editable and score_widget.value == 7 and target.get(SCORE) == 7
			score.set_read_only(false)
			dynamic_gate = dynamic_gate and score_widget.editable
			score_widget.value = 42 + round
			frozen_widget.value = 99
			await _frames()
			changed = target.get(SCORE) == 42 + round and score_widget.value == 42 + round
			readonly = dynamic_gate and target.get(FROZEN) == 11 and frozen_widget.value == 11
			if history != null and history.has_undo():
				history.undo()
				await _frames()
				undone = target.get(SCORE) == 7 and score_widget.value == 7
				if history.has_redo():
					history.redo()
					await _frames()
					redone = target.get(SCORE) == 42 + round and score_widget.value == 42 + round
			target.set(SCORE, 77)
			score.update_property()
			refreshed = score_widget.value == 77 and target.get(SCORE) == 77

		var removed_ids := [target.get_instance_id()]
		for node in [score, frozen, score_widget, frozen_widget, category, group]:
			if node != null:
				removed_ids.append(node.get_instance_id())
		remove_inspector_plugin(extension)
		EditorInterface.inspect_object(null, "", true)
		await _frames()
		EditorInterface.inspect_object(target, "", true)
		await _frames()
		var native_score := _score_row(inspector, SCORE)
		var fallback := (native_score != null and _widget(native_score) == null
			and inspector.find_child("AuthoredGroup", true, false) == null)
		EditorInterface.inspect_object(null, "", true)
		await _frames()
		target.free()
		if "@SCRIPT@".ends_with(".cs"):
			extension.call("dispose_reference")
		extension = null
		await _frames()
		var released := not is_instance_id_valid(extension_id)
		for id in removed_ids:
			released = released and not is_instance_id_valid(id)
		if layout and initial and changed and readonly and undone and redone and refreshed and fallback and released:
			passes += 1
		print("CSHARP_INSPECTOR_AUTHORING_ROUND round=", round, " layout=", layout, " initial=", initial,
			" changed=", changed, " readonly=", readonly, " undone=", undone, " redone=", redone,
			" refreshed=", refreshed, " fallback=", fallback, " released=", released)
	print("CSHARP_INSPECTOR_AUTHORING_RESULT failures=", 2 - passes)
	get_tree().quit(2 - passes)
