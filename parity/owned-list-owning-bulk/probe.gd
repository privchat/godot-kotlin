extends SceneTree
func _initialize() -> void:
	_probe.call_deferred()
func _probe() -> void:
	var passed := true
	var arguments := OS.get_cmdline_user_args()
	var aliased := "--aliased" in arguments
	if aliased:
		arguments.remove_at(arguments.find("--aliased"))
	var method := "kotlin_list_alias_comparing_bulk" if aliased else "kotlin_list_owning_bulk"
	var cases = range(8 if aliased else 10) if arguments.is_empty() else [int(arguments[0])]
	for mode in cases:
		var holder = load("res://scripts/export_holder.kt").new()
		var one := RefCounted.new()
		var two := RefCounted.new()
		var weak_one: WeakRef = weakref(one)
		var weak_two: WeakRef = weakref(two)
		var trace = holder.call(method, one, two, mode)
		var completed: bool = trace != null
		if not completed:
			trace = "protocol=false contents=false balanced=false safe=false released=false mode=%d dispatch_failed=true" % mode
		var property_empty: bool = completed and (holder.get("pack") as Array).is_empty()
		holder.free()
		var stable := one.get_reference_count() == 1 and two.get_reference_count() == 1
		one = null
		two = null
		var reclaimed := weak_one.get_ref() == null and weak_two.get_ref() == null
		print("OWNED_LIST_OWNING_BULK ", trace, " property_empty=", property_empty, " after_owner=", stable, " reclaimed=", reclaimed)
		passed = passed and trace.contains("protocol=true") and trace.contains("contents=true") and trace.contains("balanced=true") and trace.contains("safe=true") and trace.contains("released=true") and property_empty and stable and reclaimed
	quit(0 if passed else 1)
