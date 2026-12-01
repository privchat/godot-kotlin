extends SceneTree
func _initialize() -> void:
	_probe.call_deferred()
func _probe() -> void:
	var passed := true
	for mode in range(13):
		var holder = load("res://scripts/export_holder.kt").new()
		var one := RefCounted.new()
		var two := RefCounted.new()
		var weak_one: WeakRef = weakref(one)
		var weak_two: WeakRef = weakref(two)
		var trace: String = holder.call("kotlin_map_putall_producer", one, two, mode)
		var property_empty: bool = (holder.get("styles") as Dictionary).is_empty()
		holder.free()
		var stable := one.get_reference_count() == 1 and two.get_reference_count() == 1
		one = null
		two = null
		var reclaimed := weak_one.get_ref() == null and weak_two.get_ref() == null
		print("OWNED_MAP_PUTALL_PRODUCER ", trace, " property_empty=", property_empty, " after_owner=", stable, " reclaimed=", reclaimed)
		passed = passed and trace.contains("protocol=true") and trace.contains("contents=true") and trace.contains("balanced=true") and trace.contains("safe=true") and trace.contains("released=true") and property_empty and stable and reclaimed
	quit(0 if passed else 1)
