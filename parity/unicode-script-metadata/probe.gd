extends SceneTree


func _initialize() -> void:
	_probe.call_deferred()


func _metadata_contains(entries: Array[Dictionary], member: StringName, argument: StringName = &"") -> bool:
	for entry in entries:
		if entry.name != member:
			continue
		var arguments: Array = entry.get("args", [])
		return argument.is_empty() or (arguments.size() == 1 and arguments[0].name == argument)
	return false


func _probe() -> void:
	var script := load("res://scripts/kotlin_unicode_metadata.kt") as Script
	var object := script.new() as Node
	var property := _metadata_contains(object.get_property_list(), &"得点")
	var method := _metadata_contains(object.get_method_list(), &"倍量", &"値")
	var signal_metadata := _metadata_contains(object.get_signal_list(), &"更新", &"値")
	var property_value: bool = object.get(&"得点") == 7
	object.set(&"得点", 19)
	property_value = property_value and object.get(&"得点") == 19
	var method_value: bool = object.has_method(&"倍量") and object.call(&"倍量", 42) == 84
	var values: Array[int] = []
	var original := Signal(object, &"更新")
	var roundtrip: Signal = object.call(&"kotlin_roundtrip_signal", original)
	var identity := roundtrip.get_name() == &"更新" and roundtrip.get_object_id() == object.get_instance_id()
	var connected := false
	if signal_metadata:
		connected = original.connect(func(value: int): values.append(value)) == OK
		object.call(&"kotlin_emit_unicode", 21)
		if identity:
			roundtrip.emit(34)
	var emitted := connected and values == [21, 34]
	var object_id := object.get_instance_id()
	object.free()
	var released := not is_instance_id_valid(object_id)
	print("UNICODE_METADATA names=", property and method and signal_metadata, " property=", property_value,
		" method=", method_value, " signal_identity=", identity, " emissions=", emitted, " release=", released)
	quit(0 if property and method and signal_metadata and property_value and method_value and identity and emitted and released else 1)
