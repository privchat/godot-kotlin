extends SceneTree

func _initialize() -> void:
	var target := Resource.new()
	var original := Callable(target, &"get_instance_id")
	var called: bool = original.is_valid() and original.call() == target.get_instance_id()
	var encoded: Variant = bytes_to_var(var_to_bytes(original))
	var erased: bool = typeof(encoded) == TYPE_CALLABLE and encoded.is_null()
	var source: Signal = target.changed
	var restored: Variant = bytes_to_var(var_to_bytes(source))
	var copied: bool = typeof(restored) == TYPE_SIGNAL and restored.get_name() == &"changed" \
		and restored.get_object_id() == target.get_instance_id()
	print("DEBUGGER_VARIANT_WIRE callable_valid=", called, " callable_target_erased=", erased, " signal_identity=", copied)
	quit(0 if called and erased and copied else 1)
