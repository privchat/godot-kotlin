extends SceneTree
func _initialize() -> void:
	_probe.call_deferred()
func _probe() -> void:
	var passed := true
	for mode in range(12):
		var holder = load("res://scripts/export_holder.kt").new()
		var one := RefCounted.new()
		var two := RefCounted.new()
		var weak_one: WeakRef = weakref(one)
		var weak_two: WeakRef = weakref(two)
		var trace: String = holder.call("kotlin_map_view_current_value", one, two, mode)
		var property_empty: bool = (holder.get("styles") as Dictionary).is_empty()
		holder.free()
		var stable := one.get_reference_count() == 1 and two.get_reference_count() == 1
		one = null
		two = null
		var reclaimed := weak_one.get_ref() == null and weak_two.get_ref() == null
		print("OWNED_MAP_VIEW_CURRENT ", trace, " property_empty=", property_empty, " after_owner=", stable, " reclaimed=", reclaimed)
		passed = passed and trace.begins_with("balanced=true released=true refused=true") and property_empty and stable and reclaimed
	quit(0 if passed else 1)
