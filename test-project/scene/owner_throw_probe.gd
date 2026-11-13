extends Node

# P5-301R uncaught-accessor negatives: siGet, siSet and the closure-channel reconcile each run a user accessor that
# throws. Before the fix the throw crossed the C callback and ended the process; after it each channel reports by
# name, the process survives, and the refused write leaves the field unchanged. The idle reads/writes are the
# positive control (the accessors only throw once armed).
func _ready() -> void:
	var store := Node2D.new()
	store.set_script(load("res://scripts/owner_throw_store.kt"))
	add_child(store)
	print("THROW_GET_IDLE ", store.get("badge"))
	store.set("trigger", "warm")
	print("THROW_SET_IDLE ", store.get("trigger"))
	store.call("kotlin_arm")
	# siGet: property syntax reads the throwing getter.
	print("THROW_GET_ARMED ", store.get("badge"))
	# siSet: property syntax writes through the throwing setter; the field keeps "warm".
	store.set("trigger", "boom")
	print("THROW_SET_DONE ", store.get("trigger"))
	# Closure channel: the emission runs the closure, then reconcilePropertyLeases reads the throwing getter back
	# outside the closure's own boundary. Survival past this line is what proves that reconcile is contained.
	store.call("kotlin_listen")
	store.emit_signal("kotlin_ping", 5)
	print("THROW_CLOSURE_DONE")
	print("THROW_STATE ", store.get_script().instance_state(store.get_instance_id()))
	get_tree().quit()