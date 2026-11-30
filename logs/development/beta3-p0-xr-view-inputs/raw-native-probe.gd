extends SceneTree

class Probe extends XRInterfaceExtension:
	var incoming: int = -1

	func _get_projection_for_view(view: int, _aspect: float, _near: float, _far: float) -> PackedFloat64Array:
		incoming = view
		return PackedFloat64Array([1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0])

func _initialize() -> void:
	var interface := Probe.new()
	interface.get_projection_for_view(-1, 1.0, 0.1, 10.0)
	var negative := interface.incoming
	interface.get_projection_for_view(4294967296, 1.0, 0.1, 10.0)
	var overflow := interface.incoming
	print("XR_RAW_NATIVE uint32_negative_input=", negative, " uint32_overflow_input=", overflow)
	quit(0 if negative == 4294967295 and overflow == 0 else 1)
