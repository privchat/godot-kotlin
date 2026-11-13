extends Node

# P5-301R nested: two distinct instances form a Kotlin stack — outer kotlin_ping (frame 1) calls inner
# kotlin_read_now (frame 0) through a GDScript signal closure. The breakpoint is on the inner entry. `fr 1` then `mv`
# must read the OUTER instance's members, `fr 0` the INNER's; the labels distinguish them. The shape lease the inner
# getter takes at the stop must be charged to the INNER instance, so freeing the inner instance drops it and the
# WeakRef dies then — not only after the outer is freed. Before the fix the stop mounted the outer owner, so the
# lease survived inner.free() (REVIEW_AFTER_INNER true).
func _store(label: String) -> Node2D:
	var store := Node2D.new()
	store.set_script(load("res://scripts/owner_boundary_store.kt"))
	add_child(store)
	store.set("label", label)
	return store

func _ready() -> void:
	var outer := _store("outer-instance")
	var inner := _store("inner-instance")
	var collider := CollisionShape2D.new()
	add_child(collider)
	inner.call("kotlin_arm", collider.get_instance_id())
	collider.shape = CircleShape2D.new()
	var witness: WeakRef = weakref(collider.shape)
	outer.connect("kotlin_ping", func(_value): inner.call("kotlin_read_now"))
	outer.call("kotlin_ping", 7)
	collider.shape = null
	inner.free()
	print("REVIEW_AFTER_INNER ", is_instance_valid(witness.get_ref()))
	outer.free()
	print("REVIEW_AFTER_OUTER ", is_instance_valid(witness.get_ref()))
	get_tree().quit()