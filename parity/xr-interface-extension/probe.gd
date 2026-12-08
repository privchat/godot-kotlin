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


func _haptic_routes(interface: XRInterfaceExtension) -> Dictionary:
	var previous: XRInterface = XRServer.primary_interface
	var controller := XRController3D.new()
	var tracker := &"fixture/hand/右"
	controller.set_tracker(tracker)

	XRServer.primary_interface = null
	controller.trigger_haptic_pulse("unrouted", 60.0, 0.5, 0.125, 0.0)
	var initially_unrouted: bool = interface.call("kotlin_haptic_matches", 0, "", &"", PackedFloat64Array())

	var direct := PackedFloat64Array([90.00000000000001, 0.5000000000000001, 0.12500000000000003, 0.06250000000000001])
	interface.trigger_haptic_pulse("pulse/直", &"fixture/direct", direct[0], direct[1], direct[2], direct[3])
	var direct_ok: bool = interface.call("kotlin_haptic_matches", 1, "pulse/直", &"fixture/direct", direct)

	var bound := PackedFloat64Array([100.00000000000001, 0.25000000000000006, 0.37500000000000006, 0.18750000000000003])
	interface.call("kotlin_emit_haptic", "pulse/绑定", &"fixture/bound", bound[0], bound[1], bound[2], bound[3])
	var bound_ok: bool = interface.call("kotlin_haptic_matches", 2, "pulse/绑定", &"fixture/bound", bound)

	XRServer.primary_interface = interface
	var routed := PackedFloat64Array([120.00000000000001, 0.7500000000000001, 0.6250000000000001, 0.31250000000000006])
	controller.trigger_haptic_pulse("pulse/路由", routed[0], routed[1], routed[2], routed[3])
	var routed_ok: bool = interface.call("kotlin_haptic_matches", 3, "pulse/路由", tracker, routed)

	XRServer.primary_interface = null
	controller.trigger_haptic_pulse("unrouted-after", 60.0, 0.5, 0.125, 0.0)
	var finally_unrouted: bool = interface.call("kotlin_haptic_matches", 3, "pulse/路由", tracker, routed)
	controller.free()
	XRServer.primary_interface = previous
	return {"direct": direct_ok, "bound": bound_ok, "routed": routed_ok,
		"unrouted": initially_unrouted and finally_unrouted, "restored": XRServer.primary_interface == previous}


func _head_pose(interface: XRInterfaceExtension) -> Dictionary:
	var previous: XRInterface = XRServer.primary_interface
	var baseline := XRServer.get_reference_frame()
	var result := {"query": false, "full_reset": false, "keep_height": false, "unrouted": false, "restored": false}
	if baseline != Transform3D.IDENTITY:
		return result

	var pose := Transform3D(Vector3(0, 0, -1), Vector3.UP, Vector3.RIGHT, Vector3(4, 7, -3))
	interface.call("kotlin_set_camera_transform", pose)
	var origin_changes: Array[Transform3D] = []
	var changed := func(): origin_changes.append(XRServer.get_reference_frame())
	XRServer.reference_frame_changed.connect(changed)
	XRServer.primary_interface = interface

	result.query = XRServer.get_hmd_transform() == pose and interface.call("kotlin_camera_transform_reads") == 1
	XRServer.center_on_hmd(XRServer.RESET_FULL_ROTATION, false)
	var full_reference := pose.inverse()
	result.full_reset = XRServer.get_reference_frame() == full_reference \
		and origin_changes == [full_reference] and interface.call("kotlin_camera_transform_reads") == 2
	XRServer.center_on_hmd(XRServer.DONT_RESET_ROTATION, true)
	var horizontal_reference := Transform3D(Basis.IDENTITY, Vector3(-4, 0, 3))
	result.keep_height = XRServer.get_reference_frame() == horizontal_reference \
		and origin_changes == [full_reference, horizontal_reference] and interface.call("kotlin_camera_transform_reads") == 3

	XRServer.primary_interface = null
	XRServer.center_on_hmd(XRServer.RESET_FULL_ROTATION, false)
	result.unrouted = XRServer.get_hmd_transform() == Transform3D.IDENTITY \
		and XRServer.get_reference_frame() == horizontal_reference and origin_changes.size() == 2 \
		and interface.call("kotlin_camera_transform_reads") == 3
	XRServer.clear_reference_frame()
	XRServer.reference_frame_changed.disconnect(changed)
	XRServer.primary_interface = previous
	result.restored = XRServer.get_reference_frame() == baseline and XRServer.primary_interface == previous \
		and origin_changes == [full_reference, horizontal_reference, baseline]
	return result


func _frame_pose_matches(tracker: XRPositionalTracker, frame: int) -> bool:
	var pose := tracker.get_pose(&"fixture/grip")
	return pose != null and pose.has_tracking_data \
		and pose.transform == Transform3D(Basis.IDENTITY, Vector3(frame, 2, -3)) \
		and pose.linear_velocity == Vector3(0.25, -0.5, 0.75) \
		and pose.angular_velocity == Vector3(-1, 0.5, 0.125) \
		and pose.tracking_confidence == XRPose.XR_TRACKING_CONFIDENCE_HIGH


func _tracking_transitions(interface: XRInterfaceExtension, tracker: XRPositionalTracker, tracker_name: StringName) -> bool:
	var grip := &"fixture/grip"
	var controller := XRController3D.new()
	controller.set_tracker(tracker_name)
	controller.set_pose_name(grip)
	var events: Array[bool] = []
	var on_tracking_changed := func(tracked: bool): events.append(tracked)
	controller.tracking_changed.connect(on_tracking_changed)

	interface.call("kotlin_publish_frame_pose", tracker, 11)
	var pose := tracker.get_pose(grip)
	var found := pose != null and controller.get_has_tracking_data() and controller.get_pose() == pose \
		and events == [true] and _frame_pose_matches(tracker, 11)
	var held_transform := controller.transform
	interface.call("kotlin_invalidate_frame_pose", tracker, &"fixture/unpublished")
	var absent := tracker.get_pose(&"fixture/unpublished") == null and controller.get_has_tracking_data() \
		and events == [true]
	interface.call("kotlin_invalidate_frame_pose", tracker, grip)
	var lost := pose != null and tracker.get_pose(grip) == pose and not pose.has_tracking_data \
		and not controller.get_has_tracking_data() and controller.transform == held_transform \
		and pose.transform == Transform3D(Basis.IDENTITY, Vector3(11, 2, -3)) \
		and pose.linear_velocity == Vector3(0.25, -0.5, 0.75) and pose.angular_velocity == Vector3(-1, 0.5, 0.125) \
		and pose.tracking_confidence == XRPose.XR_TRACKING_CONFIDENCE_HIGH and events == [true, false]
	interface.call("kotlin_publish_frame_pose", tracker, 12)
	var recovered := pose != null and controller.get_pose() == pose and controller.get_has_tracking_data() \
		and controller.transform != held_transform and _frame_pose_matches(tracker, 12) and events == [true, false, true]

	interface.call("kotlin_unregister_frame_tracker", tracker)
	var detached := XRServer.get_tracker(tracker_name) == null and not controller.get_has_tracking_data() \
		and controller.get_pose() == null and events == [true, false, true, false]
	interface.call("kotlin_publish_frame_pose", tracker, 13)
	var still_detached := _frame_pose_matches(tracker, 13) and not controller.get_has_tracking_data() \
		and controller.get_pose() == null and events == [true, false, true, false]

	var replacement := XRPositionalTracker.new()
	replacement.name = tracker_name
	replacement.type = XRServer.TRACKER_CONTROLLER
	interface.call("kotlin_publish_frame_pose", replacement, 23)
	interface.call("kotlin_register_frame_tracker", replacement)
	var replaced := XRServer.get_tracker(tracker_name) == replacement and controller.get_has_tracking_data() \
		and controller.get_pose() == replacement.get_pose(grip) and controller.get_pose() != pose \
		and _frame_pose_matches(replacement, 23) and events == [true, false, true, false, true]
	interface.call("kotlin_unregister_frame_tracker", replacement)
	var cleaned := XRServer.get_tracker(tracker_name) == null and controller.get_pose() == null \
		and not controller.get_has_tracking_data() and events == [true, false, true, false, true, false]
	controller.tracking_changed.disconnect(on_tracking_changed)
	controller.free()
	print("XR_INTERFACE_EXTENSION_TRACKING_TRANSITIONS found=", found, " absent=", absent, " lost=", lost,
		" recovered=", recovered, " detached=", detached and still_detached, " replaced=", replaced, " cleanup=", cleaned)
	return found and absent and lost and recovered and detached and still_detached and replaced and cleaned


func _frame_lifecycle(interface: XRInterfaceExtension) -> Dictionary:
	var tracker := XRPositionalTracker.new()
	var tracker_name := &"/user/godot-kotlin-frame-fixture"
	tracker.name = tracker_name
	tracker.type = XRServer.TRACKER_CONTROLLER
	XRServer.add_tracker(tracker)
	var registered := XRServer.get_tracker(tracker_name) == tracker
	interface.call("kotlin_set_frame_tracker", tracker)
	var previous: XRInterface = XRServer.primary_interface
	XRServer.primary_interface = null

	await process_frame
	await process_frame
	var idle: int = interface.call("kotlin_xr_frame_count")
	var no_ticks := idle == 0 and tracker.get_pose(&"fixture/grip") == null
	var initialized := interface.initialize()
	await process_frame
	await process_frame
	var active: int = interface.call("kotlin_xr_frame_count")
	var dispatched := initialized and active > idle and _frame_pose_matches(tracker, active)

	interface.uninitialize()
	await process_frame
	await process_frame
	var stopped: bool = interface.call("kotlin_xr_frame_count") == active and _frame_pose_matches(tracker, active)
	var reinitialized := interface.initialize()
	await process_frame
	await process_frame
	var resumed: int = interface.call("kotlin_xr_frame_count")
	var restarted := reinitialized and resumed > active and _frame_pose_matches(tracker, resumed)

	XRServer.remove_interface(interface)
	await process_frame
	await process_frame
	var unregistered: bool = interface.is_initialized() and interface.call("kotlin_xr_frame_count") == resumed \
		and _frame_pose_matches(tracker, resumed)
	interface.uninitialize()
	interface.call("kotlin_set_frame_tracker", null)
	var transitions := _tracking_transitions(interface, tracker, tracker_name)
	XRServer.primary_interface = previous
	var cleaned := XRServer.get_tracker(tracker_name) == null and XRServer.primary_interface == previous
	return {"registered": registered, "idle": no_ticks, "dispatched": dispatched, "stopped": stopped,
		"restarted": restarted, "unregistered": unregistered, "cleaned": cleaned, "transitions": transitions}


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
	var identity := interface.get_name() == &"Kotlin XR test interface" and XRServer.find_interface("Kotlin XR test interface") == interface
	var limits := interface.get_capabilities() == 26 and interface.get_view_count() == 2 \
		and interface.get_camera_feed_id() == 7 and interface.get_render_target_size() == Vector2(640, 480)
	var tracking := interface.get_tracking_status() == XRInterface.XR_NORMAL_TRACKING
	var play_mode := interface.get_play_area_mode() == XRInterface.XR_PLAY_AREA_SITTING \
		and interface.supports_play_area_mode(XRInterface.XR_PLAY_AREA_ROOMSCALE) \
		and interface.set_play_area_mode(XRInterface.XR_PLAY_AREA_ROOMSCALE) \
		and not interface.set_play_area_mode(XRInterface.XR_PLAY_AREA_STAGE) \
		and interface.get_play_area_mode() == XRInterface.XR_PLAY_AREA_ROOMSCALE
	interface.set_anchor_detection_is_enabled(true)
	var anchors := interface.get_anchor_detection_is_enabled()
	var numeric := _check_numeric_bounds(interface)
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
	var camera := Transform3D(Basis.IDENTITY, Vector3(2, 3, 4))
	var transform := interface.get_transform_for_view(2, camera) == Transform3D(Basis.IDENTITY, Vector3(2.25, 3.5, 5))
	var view_edges: bool = interface.call("kotlin_view_uint32_inputs")
	var rejected := true
	if interface.has_method("kotlin_refuse_xr_view_inputs"):
		rejected = interface.call("kotlin_refuse_xr_view_inputs")
		print("XR_VIEW_INPUTS_KOTLIN rejected_before_dispatch=", rejected)
	var snapshots := _packed_values(interface)
	var views := _camera_views()
	var haptics := _haptic_routes(interface)
	var head_pose := _head_pose(interface)
	interface.uninitialize()
	var head_pose_reset: bool = interface.call("kotlin_camera_transform_reads") == 0
	var previous: XRInterface = XRServer.primary_interface
	XRServer.primary_interface = interface
	head_pose_reset = head_pose_reset and XRServer.get_hmd_transform() == Transform3D.IDENTITY
	XRServer.primary_interface = previous
	previous = null
	var haptic_reset: bool = interface.call("kotlin_haptic_matches", 0, "", &"", PackedFloat64Array())
	var stopped := not interface.is_initialized() and interface.get_system_info().is_empty()
	var reset := not interface.get_anchor_detection_is_enabled() and interface.get_view_count() == 1 \
		and interface.get_camera_feed_id() == 0 and interface.get_render_target_size() == Vector2.ZERO \
		and interface.get_tracking_status() == XRInterface.XR_NOT_TRACKING \
		and interface.get_play_area_mode() == XRInterface.XR_PLAY_AREA_UNKNOWN
	var reopened := interface.initialize() and interface.get_system_info() == expected \
		and interface.get_play_area_mode() == XRInterface.XR_PLAY_AREA_SITTING
	interface.uninitialize()
	var frames: Dictionary = await _frame_lifecycle(interface)
	interface = null
	await _collect_wrappers()
	var cleaned := XRServer.get_interface_count() == count and not is_instance_id_valid(id)
	var passed := registered and area and matrix and snapshots and views and cleaned
	print("XR_INTERFACE_EXTENSION_SHARED registration=", registered, " area=", area,
		" projection=", matrix, " packed_snapshots=", snapshots, " camera_views=", views, " cleanup=", cleaned)
	passed = passed and empty and initialized and exact and generated and detached and stopped and reopened
	print("XR_INTERFACE_EXTENSION_SYSTEM_INFO empty=", empty, " initialized=", initialized, " exact=", exact,
		" generated=", generated, " detached=", detached, " stopped=", stopped, " reopened=", reopened)
	passed = passed and identity and limits and tracking and play_mode and anchors and reset and numeric
	print("XR_INTERFACE_EXTENSION_STATE identity=", identity, " limits=", limits, " tracking=", tracking,
		" play_mode=", play_mode, " anchors=", anchors, " reset=", reset)
	passed = passed and transform and view_edges and rejected
	print("XR_INTERFACE_EXTENSION_VIEW_INPUTS transform=", transform, " edges=", view_edges)
	passed = passed and haptics.direct and haptics.bound and haptics.routed and haptics.unrouted and haptics.restored and haptic_reset
	print("XR_INTERFACE_EXTENSION_HAPTICS direct=", haptics.direct, " bound=", haptics.bound, " routed=", haptics.routed,
		" unrouted=", haptics.unrouted, " restored=", haptics.restored, " reset=", haptic_reset)
	passed = passed and head_pose.query and head_pose.full_reset and head_pose.keep_height \
		and head_pose.unrouted and head_pose.restored and head_pose_reset
	print("XR_INTERFACE_EXTENSION_HEAD_POSE query=", head_pose.query, " full_reset=", head_pose.full_reset,
		" keep_height=", head_pose.keep_height, " unrouted=", head_pose.unrouted,
		" restored=", head_pose.restored, " reset=", head_pose_reset)
	passed = passed and frames.registered and frames.idle and frames.dispatched and frames.stopped \
		and frames.restarted and frames.unregistered and frames.cleaned and frames.transitions
	print("XR_INTERFACE_EXTENSION_FRAME_TRACKING registration=", frames.registered, " idle=", frames.idle,
		" pose=", frames.dispatched, " stopped=", frames.stopped, " restarted=", frames.restarted,
		" removed=", frames.unregistered, " cleanup=", frames.cleaned)
	print("XR_INTERFACE_EXTENSION_RESULT failures=", 0 if passed else 1)
	quit(0 if passed else 1)


func _check_numeric_bounds(interface: XRInterfaceExtension) -> bool:
	if not interface.has_method("kotlin_xr_numeric_mode"):
		return true
	interface.call("kotlin_xr_numeric_mode", 1)
	var high := interface.get_capabilities() == 0 and interface.get_view_count() == 1 and interface.get_camera_feed_id() == 0
	interface.call("kotlin_xr_numeric_mode", 2)
	var low := interface.get_capabilities() == 0 and interface.get_view_count() == 1 and interface.get_camera_feed_id() == 0
	interface.call("kotlin_xr_numeric_mode", 3)
	var max_ok := interface.get_capabilities() == 4294967295 and interface.get_camera_feed_id() == 2147483647
	interface.call("kotlin_xr_numeric_mode", 0)
	print("XR_NUMERIC_KOTLIN high_refused=", high, " low_refused=", low, " exact_max=", max_ok)
	return high and low and max_ok
