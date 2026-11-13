extends Node

# P5-301R debugger member read of a throwing getter: break on kotlin_pause while armed, then `mv` reads badge through
# the getter that throws. The debug read must contain the throw and answer the member as an error value rather than
# unwinding into the C callback. Before the fix this crashed; after it the run exits 0 and the member shows the
# exception type.
func _ready() -> void:
	var store := Node2D.new()
	store.set_script(load("res://scripts/owner_throw_store.kt"))
	add_child(store)
	store.call("kotlin_arm")
	print("THROW_DEBUG_RETURN ", store.call("kotlin_pause"))
	get_tree().quit()