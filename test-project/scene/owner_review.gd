extends Node

# P5-301R top-level: a method-entry breakpoint reads the custom export getter through `mv`. The getter reads
# CollisionShape2D.shape, which needs an owner. Before the fix the debugger read mounted no owner, so the getter's
# own catch recorded "no script instance is running on this thread"; continuing the same call still answered
# direct:shape=owned because siCall mounts the owner after the stop. The criterion reads the member value, not the
# exit code (both runs exit 0).
func _ready() -> void:
	var store := Node2D.new()
	store.set_script(load("res://scripts/owner_boundary_store.kt"))
	add_child(store)
	var collider := CollisionShape2D.new()
	collider.shape = CircleShape2D.new()
	add_child(collider)
	store.call("kotlin_arm", collider.get_instance_id())
	print("REVIEW_RETURN ", store.call("kotlin_read_now"))
	print("REVIEW_STATE ", store.get_script().instance_state(store.get_instance_id()))
	get_tree().quit()