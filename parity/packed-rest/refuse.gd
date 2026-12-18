extends SceneTree

var store: Object
var failures := 0

func reject(label: String, invoke: Callable) -> void:
	var result = invoke.call()
	if result != null:
		failures += 1
	print("REST_REJECT ", label, " nil=", result == null)

func _initialize() -> void:
	store = load("res://scripts/arity_store.kt").new()
	reject("wrong_width", func(): return store.call("arity_only_vararg", PackedInt32Array([1])))
	reject("mixed_first", func(): return store.call("arity_only_vararg", PackedInt64Array([2]), 3))
	reject("mixed_last", func(): return store.call("arity_only_vararg", 3, PackedInt64Array([2])))
	reject("fixed_default", func(): return store.call("arity_rest", 1, PackedInt64Array([2])))
	reject("signed_byte", func(): return store.call("arity_debug_rest_byte", PackedByteArray([255])))
	reject("wrong_vector", func(): return store.call("arity_debug_rest_vector2", PackedVector3Array([Vector3.ONE])))
	reject("nil", func(): return store.call("arity_only_vararg", null))
	var recovered = store.call("arity_only_vararg", PackedInt64Array([20, 22]))
	if recovered != 42:
		failures += 1
	store.free()
	print("REST_RECOVERY value=", recovered, " failures=", failures)
	quit(int(failures != 0))
