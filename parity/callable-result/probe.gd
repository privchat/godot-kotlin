extends SceneTree

const SOURCE := "res://scripts/kotlin_callable_result.kt"

class Fixture extends Node:
	func compute(value: int) -> Dictionary:
		var typed: Dictionary[int, String] = {-7: "payload"}
		return {"computed": value * 3, "packed": PackedByteArray([0, 255]), "typed": typed}

	func nil_result() -> Variant:
		return null

	func resource_result() -> Gradient:
		return Gradient.new()

	func action_result() -> Callable:
		return Callable(self, &"apply_action")

	func apply_action(label: String) -> int:
		name = label
		return 37

func _initialize() -> void:
	_probe.call_deferred()

func _collect() -> void:
	if ResourceLoader.exists("res://scripts/BuildProfileLifetime.cs"):
		var gc := Node.new()
		gc.set_script(load("res://scripts/BuildProfileLifetime.cs"))
		for _frame in range(3):
			gc.call("CollectWrappers")
			await process_frame
		gc.free()
	await process_frame

func _probe() -> void:
	var script := load(SOURCE) as Script
	var owner := script.new() as Node if script and script.can_instantiate() else null
	if owner == null:
		print("CALLABLE_RESULT_VALUE_RESULT failures=1 mount=false")
		quit(1)
		return
	var target := Fixture.new()
	target.name = "Original"
	var compute := Callable(target, &"compute")
	var nil := Callable(target, &"nil_result")
	var resource_factory := Callable(target, &"resource_result")
	var action_factory := Callable(target, &"action_result")
	var read: bool = owner.call("read_results", compute, nil, resource_factory, action_factory) == true
	var id: int = owner.call("resource_id")
	var survived := id != 0 and is_instance_id_valid(id)
	var invoked: bool = owner.call("invoke_returned") and target.name == &"ReturnedAction"
	var expired := true
	if not "--shared" in OS.get_cmdline_user_args():
		expired = owner.call("reject_expired") == true
		print("CALLABLE_RESULT_VALUE_KOTLIN expired_refused=", expired)
	var early: bool = owner.call("release_results")
	await _collect()
	var released := early and not is_instance_id_valid(id)

	var reacquired: bool = owner.call("read_results", compute, nil, resource_factory, action_factory) == true
	var second: int = owner.call("resource_id")
	owner.free()
	owner = null
	await _collect()
	var dropped := reacquired and second != 0 and not is_instance_id_valid(second)
	target.free()
	print("CALLABLE_RESULT_VALUE_SHARED read=", read, " survived=", survived, " invoked=", invoked,
		" released=", released, " owner_drop=", dropped)
	var passed := read and survived and invoked and released and dropped and expired
	print("CALLABLE_RESULT_VALUE_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)
