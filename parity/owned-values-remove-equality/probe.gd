extends SceneTree
func _initialize() -> void:
	_probe.call_deferred()
func _probe() -> void:
	var passed := true
	var arguments := OS.get_cmdline_user_args()
	var cases = range(9) if arguments.is_empty() else [int(arguments[0])]
	for mode in cases:
		var holder = load("res://scripts/export_holder.kt").new()
		var one := RefCounted.new()
		var two := RefCounted.new()
		var weak_one: WeakRef = weakref(one)
		var weak_two: WeakRef = weakref(two)
		var trace = holder.call("kotlin_values_remove_equality", one, two, mode)
		var completed: bool = trace != null
		if not completed:
			trace = "protocol=false contents=false balanced=false safe=false released=false mode=%d dispatch_failed=true" % mode
		var property_empty: bool = completed and (holder.get("styles") as Dictionary).is_empty()
		holder.free()
		var stable := one.get_reference_count() == 1 and two.get_reference_count() == 1
		one = null
		two = null
		var reclaimed := weak_one.get_ref() == null and weak_two.get_ref() == null
		print("OWNED_VALUES_REMOVE_EQUALITY ", trace, " property_empty=", property_empty, " after_owner=", stable, " reclaimed=", reclaimed)
		passed = passed and trace.contains("protocol=true") and trace.contains("contents=true") and trace.contains("balanced=true") and trace.contains("safe=true") and trace.contains("released=true") and property_empty and stable and reclaimed
	quit(0 if passed else 1)
