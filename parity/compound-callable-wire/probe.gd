extends SceneTree

class Producer extends Node:
	signal emitted
	func run() -> int:
		return 42

func _initialize() -> void:
	var owner := Producer.new()
	var callable := Callable(owner, &"run")
	var signal_value: Signal = owner.emitted
	var source := {{callable: signal_value}: "inner"}
	var encoded := var_to_bytes(source)
	var decoded := bytes_to_var(encoded) as Dictionary
	var inner := decoded.find_key("inner") as Dictionary
	var decoded_callable := inner.keys().front() as Callable
	var decoded_signal := inner.values().front() as Signal
	var lost_callable_target := callable.is_valid() and not decoded_callable.is_valid()
	var signal_identity := signal_value == decoded_signal and decoded_signal.get_object_id() == owner.get_instance_id()
	var callable_collision := var_to_bytes(callable) == var_to_bytes(Callable())
	var stable := var_to_bytes(decoded) == encoded
	print("CALLABLE_SIGNAL_WIRE callable_target_lost=", lost_callable_target, " callable_wire_collision=", callable_collision,
		" signal_identity=", signal_identity, " encoded_bytes_stable=", stable)
	owner.free()
	quit(0 if lost_callable_target and callable_collision and signal_identity and stable else 1)
