@tool
extends EditorPlugin

const NATIVE_HINT := "Fill:1,Expand:2,Shrink Center:4,Shrink End:8,Maximize:16"

var failures := 0

func _enter_tree() -> void:
	_run.call_deferred()

func _frames(count: int) -> void:
	for frame in count:
		await get_tree().process_frame

func _check(ok: bool, detail: String) -> void:
	if not ok:
		failures += 1
		print("CSHARP_SIZEFLAGS_FAIL ", detail)

func _property_hints(control: Control) -> Dictionary:
	var result := {}
	for property in control.get_property_list():
		if property.name in [&"size_flags_horizontal", &"size_flags_vertical"]:
			result[property.name] = [
				property.hint_string, bool(property.usage & PROPERTY_USAGE_READ_ONLY),
			]
	return result

func _match_hints(actual: Dictionary, horizontal: String, vertical: String, vertical_readonly: bool) -> bool:
	return actual.get(&"size_flags_horizontal") == [horizontal, false] \
		and actual.get(&"size_flags_vertical") == [vertical, vertical_readonly]

func _run() -> void:
	await _frames(12)
	var script := load("@SCRIPT@") as Script
	_check(script != null and script.is_tool(), "expected tool script")
	if script != null:
		for round in 2:
			var container := Container.new()
			var child := Button.new()
			container.set_script(script)
			container.add_child(child)
			add_child(container)
			var inspector := get_editor_interface()
			inspector.inspect_object(child, "", true)
			await _frames(4)
			var initial := _match_hints(_property_hints(child), "Fill:1,Shrink Center:4", "", true)
			var horizontal := int(container.call("kotlin_horizontal_asks"))
			var vertical := int(container.call("kotlin_vertical_asks"))
			container.call("kotlin_configure")
			child.notify_property_list_changed()
			await get_tree().process_frame
			var updated := _match_hints(_property_hints(child), "Expand:2,Shrink End:8", "Fill:1,Maximize:16", false)
			var callbacks := horizontal > 0 and vertical > 0 \
				and int(container.call("kotlin_horizontal_asks")) > horizontal \
				and int(container.call("kotlin_vertical_asks")) > vertical
			var inspected := inspector.get_inspector().get_edited_object() == child
			container.set_script(null)
			child.notify_property_list_changed()
			var fallback := _match_hints(_property_hints(child), NATIVE_HINT, NATIVE_HINT, false)
			var ids := [container.get_instance_id(), child.get_instance_id()]
			inspector.inspect_object(null, "", true)
			await _frames(4)
			container.free()
			await get_tree().process_frame
			var cleaned := not is_instance_id_valid(ids[0]) and not is_instance_id_valid(ids[1])
			_check(initial and updated and callbacks and inspected and fallback and cleaned, "container round %d" % round)
			print("CSHARP_SIZEFLAGS_ROUND round=", round, " initial=", initial, " updated=", updated,
				" callbacks=", callbacks, " inspector=", inspected, " fallback=", fallback, " cleaned=", cleaned)
	print("CSHARP_SIZEFLAGS_RESULT failures=", failures)
	get_tree().quit(failures)
