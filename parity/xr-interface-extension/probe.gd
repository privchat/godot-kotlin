extends SceneTree

const SOURCE := "res://scripts/kotlin_xr_area.kt"


func _initialize() -> void:
	_probe.call_deferred()


func _packed_values(interface: XRInterfaceExtension) -> bool:
	var area := PackedVector3Array([Vector3(-2, 0, 1), Vector3(3, 0, -1)])
	var vector4 := PackedVector4Array([Vector4(1, -2, 3, -4)])
	var integers := PackedInt64Array([-9223372036854775807 - 1, 1 << 49, 9223372036854775807])
	var colors := PackedColorArray([Color(0.75, 0.5, 0.25, 0)])
	var empty: Variant = interface.call("kotlin_echo_vector3", PackedVector3Array())
	var copy3: Variant = interface.call("kotlin_echo_vector3", area)
	var copy4: Variant = interface.call("kotlin_echo_vector4", vector4)
	var copy64: Variant = interface.call("kotlin_echo_int64", integers)
	var copy_color: Variant = interface.call("kotlin_echo_color", colors)
	return typeof(empty) == TYPE_PACKED_VECTOR3_ARRAY and empty.is_empty() \
		and typeof(copy3) == TYPE_PACKED_VECTOR3_ARRAY and copy3 == area \
		and typeof(copy4) == TYPE_PACKED_VECTOR4_ARRAY and copy4 == vector4 \
		and typeof(copy64) == TYPE_PACKED_INT64_ARRAY and copy64 == integers \
		and typeof(copy_color) == TYPE_PACKED_COLOR_ARRAY \
		and copy_color == PackedColorArray([colors[0], Color(0.25, 0.5, 1.0, 0.125)])


func _camera_views() -> bool:
	var offsets := XRServer.get_camera_offsets(&"fixture/stereo")
	var projections := XRServer.get_camera_projections(&"fixture/stereo", 1.5, 0.125, 8.0)
	var expected_offsets := [
		Transform3D(Basis.IDENTITY, Vector3(-0.125, 0.25, 0.5)),
		Transform3D(Basis.IDENTITY, Vector3(0.125, 0.25, 0.5)),
	]
	var expected_projections := [
		Projection(Vector4(2, 0, 0, 0), Vector4(0, 1.5, 0, 0), Vector4(0, 0, 0.125, 0), Vector4(-0.125, 0, 0, 8.0)),
		Projection(Vector4(3, 0, 0, 0), Vector4(0, 1.5, 0, 0), Vector4(0, 0, 0.125, 0), Vector4(0.125, 0, 0, 8.0)),
	]
	var absent_offsets := XRServer.get_camera_offsets(&"fixture/not-supplied")
	var absent_projections := XRServer.get_camera_projections(&"fixture/not-supplied", 1.5, 0.125, 8.0)
	return offsets.get_typed_builtin() == TYPE_TRANSFORM3D and offsets == expected_offsets \
		and projections.get_typed_builtin() == TYPE_PROJECTION and projections == expected_projections \
		and absent_offsets.get_typed_builtin() == TYPE_TRANSFORM3D and absent_offsets.is_empty() \
		and absent_projections.get_typed_builtin() == TYPE_PROJECTION and absent_projections.is_empty()


func _collect_wrappers() -> void:
	var path := "res://scripts/BuildProfileLifetime.cs"
	if ResourceLoader.exists(path):
		var helper := Node.new()
		helper.set_script(load(path))
		for _frame in range(3):
			helper.call("CollectWrappers")
			await process_frame
		helper.free()
	await process_frame


func _probe() -> void:
	var script := load(SOURCE) as Script
	var interface := script.new() as XRInterfaceExtension if script and script.can_instantiate() else null
	if interface == null:
		print("XR_INTERFACE_EXTENSION_RESULT failures=1")
		quit(1)
		return
	var id := interface.get_instance_id()
	var count := XRServer.get_interface_count()
	XRServer.add_interface(interface)
	var registered := XRServer.get_interface_count() == count + 1 and XRServer.get_interface(count) == interface
	var empty := not interface.is_initialized() and interface.get_system_info().is_empty()
	var initialized := interface.initialize() and interface.is_initialized()
	var expected := {&"XRRuntimeName": "Fixture XR 🧪", &"XRRuntimeVersion": "4.8", &"OpenXRVendorID": 4294967295,
		&"PredictedFramesPerSecond": 89.5, &"Stereo": true}
	var info := interface.get_system_info()
	var exact := info == expected and info.keys().all(func(name): return name is StringName)
	var generated: bool = interface.call("kotlin_xr_info_matches")
	info.clear()
	var detached := interface.get_system_info() == expected
	var area := interface.get_play_area() == PackedVector3Array([Vector3(-2, 0, 1), Vector3(3, 0, -1)])
	var projection := interface.get_projection_for_view(2, 1.5, 0.125, 8.0)
	var matrix := projection == Projection(Vector4(2, 0, 0, 0), Vector4(0, 1.5, 0, 0),
		Vector4(0, 0, 0.125, 0), Vector4(0, 0, 0, 8))
	var snapshots := _packed_values(interface)
	var views := _camera_views()
	interface.uninitialize()
	var stopped := not interface.is_initialized() and interface.get_system_info().is_empty()
	var reopened := interface.initialize() and interface.get_system_info() == expected
	interface.uninitialize()
	XRServer.remove_interface(interface)
	interface = null
	await _collect_wrappers()
	var cleaned := XRServer.get_interface_count() == count and not is_instance_id_valid(id)
	var passed := registered and area and matrix and snapshots and views and cleaned
	print("XR_INTERFACE_EXTENSION_SHARED registration=", registered, " area=", area,
		" projection=", matrix, " packed_snapshots=", snapshots, " camera_views=", views, " cleanup=", cleaned)
	passed = passed and empty and initialized and exact and generated and detached and stopped and reopened
	print("XR_INTERFACE_EXTENSION_SYSTEM_INFO empty=", empty, " initialized=", initialized, " exact=", exact,
		" generated=", generated, " detached=", detached, " stopped=", stopped, " reopened=", reopened)
	print("XR_INTERFACE_EXTENSION_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)
