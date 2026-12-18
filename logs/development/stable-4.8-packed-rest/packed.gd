extends SceneTree
func _initialize():
	var store = load("res://scripts/method_meta_store.kt").new()
	var result = (func(): return store.call("kotlin_vararg", PackedInt64Array([1,2,3]))).call()
	print("PACKED_SUM ", result)
	store.free()
	quit(0 if result == 6 else 1)
