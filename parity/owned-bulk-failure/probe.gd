extends SceneTree
func _initialize() -> void:
	_probe.call_deferred()
func _probe() -> void:
	var passed := true
	for retain in [false, true]:
		var holder = load("res://scripts/export_holder.kt").new()
		var one := RefCounted.new()
		var two := RefCounted.new()
		var weak_one: WeakRef = weakref(one)
		var weak_two: WeakRef = weakref(two)
		var trace: String = holder.call("kotlin_bulk_throwing_filter", one, two, retain)
		var property_empty: bool = (holder.get("pack") as Array).is_empty()
		holder.free()
		var stable := one.get_reference_count() == 1 and two.get_reference_count() == 1
		one = null
		two = null
		var reclaimed := weak_one.get_ref() == null and weak_two.get_ref() == null
		print("OWNED_BULK_FAILURE retain=", retain, " ", trace, " property_empty=", property_empty, " after_owner=", stable, " reclaimed=", reclaimed)
		passed = passed and trace.begins_with("caught=true balanced=true released=true checks=3") and property_empty and stable and reclaimed
	if OS.get_environment("OWNED_BULK_INCLUDE_REENTRANT") == "1":
		for retain in [false, true]:
			for use_self in [false, true]:
				var holder = load("res://scripts/export_holder.kt").new()
				var one := RefCounted.new()
				var two := RefCounted.new()
				var weak_one: WeakRef = weakref(one)
				var weak_two: WeakRef = weakref(two)
				var trace: String = holder.call("kotlin_bulk_alias_filter", one, two, retain, use_self)
				var property_empty: bool = (holder.get("pack") as Array).is_empty()
				holder.free()
				var stable := one.get_reference_count() == 1 and two.get_reference_count() == 1
				one = null
				two = null
				var reclaimed := weak_one.get_ref() == null and weak_two.get_ref() == null
				print("OWNED_BULK_ALIAS retain=", retain, " self=", use_self, " ", trace, " property_empty=", property_empty, " after_owner=", stable, " reclaimed=", reclaimed)
				passed = passed and trace.begins_with("balanced=true released=true") and property_empty and stable and reclaimed
		for retain in [false, true]:
			var holder = load("res://scripts/export_holder.kt").new()
			var one := RefCounted.new()
			var two := RefCounted.new()
			var weak_one: WeakRef = weakref(one)
			var weak_two: WeakRef = weakref(two)
			var trace: String = holder.call("kotlin_bulk_throwing_filter", one, two, retain, true)
			var property_empty: bool = (holder.get("pack") as Array).is_empty()
			holder.free()
			var stable := one.get_reference_count() == 1 and two.get_reference_count() == 1
			one = null
			two = null
			var reclaimed := weak_one.get_ref() == null and weak_two.get_ref() == null
			print("OWNED_BULK_REENTRANT retain=", retain, " ", trace, " property_empty=", property_empty, " after_owner=", stable, " reclaimed=", reclaimed)
			passed = passed and trace.begins_with("caught=true balanced=true released=true checks=1") and property_empty and stable and reclaimed
	if OS.get_environment("OWNED_BULK_INCLUDE_REPLACEMENT") == "1":
		for retain in [false, true]:
			var holder = load("res://scripts/export_holder.kt").new()
			var one := RefCounted.new()
			var two := RefCounted.new()
			var weak_one: WeakRef = weakref(one)
			var weak_two: WeakRef = weakref(two)
			var trace: String = holder.call("kotlin_bulk_replacing_filter", one, two, retain)
			holder.free()
			var stable := one.get_reference_count() == 1 and two.get_reference_count() == 1
			one = null
			two = null
			var reclaimed := weak_one.get_ref() == null and weak_two.get_ref() == null
			print("OWNED_BULK_REPLACEMENT retain=", retain, " ", trace, " after_owner=", stable, " reclaimed=", reclaimed)
			passed = passed and trace == "balanced=true released=true empty=true checks=2" and stable and reclaimed
	if OS.get_environment("OWNED_BULK_INCLUDE_ITERATOR") == "1":
		for mode in range(6):
			var holder = load("res://scripts/export_holder.kt").new()
			var one := RefCounted.new()
			var two := RefCounted.new()
			var weak_one: WeakRef = weakref(one)
			var weak_two: WeakRef = weakref(two)
			var trace: String = holder.call("kotlin_iterator_current_slot", one, two, mode)
			var property_empty: bool = (holder.get("pack") as Array).is_empty()
			holder.free()
			var stable := one.get_reference_count() == 1 and two.get_reference_count() == 1
			one = null
			two = null
			var reclaimed := weak_one.get_ref() == null and weak_two.get_ref() == null
			print("OWNED_ITERATOR_CURRENT ", trace, " property_empty=", property_empty, " after_owner=", stable, " reclaimed=", reclaimed)
			passed = passed and trace.begins_with("balanced=true released=true fail_fast=true") and property_empty and stable and reclaimed
	quit(0 if passed else 1)
