extends SceneTree

class LocalRelay:
	extends Node

	func clear_curves(spring: SpringBoneSimulator3D, twist: BoneTwistDisperser3D, index: int) -> void:
		spring.set_radius_damping_curve(index, null)
		spring.set_stiffness_damping_curve(index, null)
		spring.set_drag_damping_curve(index, null)
		spring.set_gravity_damping_curve(index, null)
		twist.set_damping_curve(index, null)

const BASE := Vector4(0.4, 0.8, 0.6, 0.2)

func _initialize() -> void:
	call_deferred("_run")

func _curve(value: float) -> Curve:
	var curve := Curve.new()
	curve.add_point(Vector2(0, value))
	curve.add_point(Vector2(1, value))
	return curve

func _make_bones(skeleton: Skeleton3D, prefix: String) -> void:
	var start := skeleton.get_bone_count()
	for index in range(3):
		skeleton.add_bone(prefix + str(index))
		if index > 0:
			skeleton.set_bone_parent(start + index, start + index - 1)
			skeleton.set_bone_rest(start + index, Transform3D(Basis.IDENTITY, Vector3(0, 0.5, 0)))

func _set_curves(spring: SpringBoneSimulator3D, twist: BoneTwistDisperser3D, index: int, curves: Array[Curve]) -> void:
	spring.set_radius_damping_curve(index, curves[0])
	spring.set_stiffness_damping_curve(index, curves[1])
	spring.set_drag_damping_curve(index, curves[2])
	spring.set_gravity_damping_curve(index, curves[3])
	twist.set_damping_curve(index, curves[4])

func _get_curves(spring: SpringBoneSimulator3D, twist: BoneTwistDisperser3D, index: int) -> Array[Curve]:
	return [spring.get_radius_damping_curve(index), spring.get_stiffness_damping_curve(index),
		spring.get_drag_damping_curve(index), spring.get_gravity_damping_curve(index), twist.get_damping_curve(index)]

func _effective(spring: SpringBoneSimulator3D, index: int, joint: int) -> Vector4:
	return Vector4(spring.get_joint_radius(index, joint), spring.get_joint_stiffness(index, joint),
		spring.get_joint_drag(index, joint), spring.get_joint_gravity(index, joint))

func _has_chains(spring: SpringBoneSimulator3D, twist: BoneTwistDisperser3D) -> bool:
	return spring.get_joint_count(0) == 3 and spring.get_joint_count(1) == 3 \
		and twist.get_joint_count(0) == 3 and twist.get_joint_count(1) == 3

func _cleared(spring: SpringBoneSimulator3D, twist: BoneTwistDisperser3D) -> bool:
	return _get_curves(spring, twist, 0).all(func(curve: Curve) -> bool: return curve == null)

func _round_trip(skeleton: Skeleton3D, extension: String) -> bool:
	var path := "user://skeleton-damping-curves" + extension
	var packed := PackedScene.new()
	if packed.pack(skeleton) != OK or ResourceSaver.save(packed, path) != OK:
		return false
	var loaded := ResourceLoader.load(path, "PackedScene", ResourceLoader.CACHE_MODE_IGNORE) as PackedScene
	if loaded == null:
		DirAccess.remove_absolute(path)
		return false
	var restored := loaded.instantiate() as Skeleton3D
	root.add_child(restored)
	await process_frame
	var spring: SpringBoneSimulator3D = restored.get_node("Spring")
	var twist: BoneTwistDisperser3D = restored.get_node("Twist")
	var valid := _has_chains(spring, twist) and _cleared(spring, twist) \
		and _effective(spring, 0, 1).is_equal_approx(BASE) and _effective(spring, 1, 1).is_equal_approx(BASE * 0.75) \
		and is_equal_approx(twist.get_joint_twist_amount(0, 1), 0.25) \
		and is_equal_approx(twist.get_joint_twist_amount(1, 1), 0.75)
	restored.free()
	DirAccess.remove_absolute(path)
	return valid

func _edit_retired_curves(curves: Array[Curve]) -> void:
	for curve in curves:
		curve.set_point_value(0, 0.125)

func _run() -> void:
	var relay: Node
	if "--stock" in OS.get_cmdline_user_args():
		relay = LocalRelay.new()
	else:
		var script := load("res://scripts/kotlin_skeleton_damping_curves.kt")
		if script == null or not script.can_instantiate():
			quit(1)
			return
		relay = script.new()
	root.add_child(relay)
	var skeleton := Skeleton3D.new()
	_make_bones(skeleton, "A")
	_make_bones(skeleton, "B")
	root.add_child(skeleton)
	var spring := SpringBoneSimulator3D.new()
	spring.name = &"Spring"
	spring.active = false
	skeleton.add_child(spring)
	spring.owner = skeleton
	var twist := BoneTwistDisperser3D.new()
	twist.name = &"Twist"
	twist.active = false
	skeleton.add_child(twist)
	twist.owner = skeleton
	spring.set_setting_count(2)
	twist.set_setting_count(2)
	for index in range(2):
		var prefix := "A" if index == 0 else "B"
		spring.set_root_bone_name(index, prefix + "0")
		spring.set_end_bone_name(index, prefix + "2")
		spring.set_radius(index, BASE.x)
		spring.set_stiffness(index, BASE.y)
		spring.set_drag(index, BASE.z)
		spring.set_gravity(index, BASE.w)
		twist.set_root_bone_name(index, prefix + "0")
		twist.set_end_bone_name(index, prefix + "2")
		twist.set_disperse_mode(index, BoneTwistDisperser3D.DISPERSE_MODE_CUSTOM)
	var retired: Array[Curve] = [_curve(0.5), _curve(0.5), _curve(0.5), _curve(0.5), _curve(0.5)]
	var siblings: Array[Curve] = [_curve(0.75), _curve(0.75), _curve(0.75), _curve(0.75), _curve(0.75)]
	var ids := retired.map(func(curve: Curve) -> int: return curve.get_instance_id())
	_set_curves(spring, twist, 0, retired)
	_set_curves(spring, twist, 1, siblings)
	await process_frame
	var chains := _has_chains(spring, twist)
	var sampled := chains and _effective(spring, 0, 1).is_equal_approx(BASE * 0.5) \
		and is_equal_approx(twist.get_joint_twist_amount(0, 1), 0.5)
	var rejected := true
	if relay.has_method("reject_overwide"):
		rejected = relay.call("reject_overwide", spring, twist) and _get_curves(spring, twist, 0) == retired
		print("SKELETON_DAMPING_CURVES_NATIVE rejected=", rejected)
	var connected := retired.all(func(curve: Curve) -> bool: return not curve.get_signal_connection_list("changed").is_empty())
	relay.call("clear_curves", spring, twist, 0)
	await process_frame
	var detached := connected and retired.all(func(curve: Curve) -> bool: return curve.get_signal_connection_list("changed").is_empty())
	_edit_retired_curves(retired)
	twist.set_joint_twist_amount(0, 1, 0.25)
	await process_frame
	var defaults := chains and _cleared(spring, twist) and _effective(spring, 0, 1).is_equal_approx(BASE) \
		and is_equal_approx(twist.get_joint_twist_amount(0, 1), 0.25)
	var preserved := chains and _get_curves(spring, twist, 1) == siblings \
		and _effective(spring, 1, 1).is_equal_approx(BASE * 0.75) \
		and is_equal_approx(twist.get_joint_twist_amount(1, 1), 0.75)
	retired.clear()
	var released := ids.all(func(id: int) -> bool: return not is_instance_id_valid(id))
	var text := await _round_trip(skeleton, ".tscn")
	var binary := await _round_trip(skeleton, ".scn")
	skeleton.free()
	relay.free()
	print("SKELETON_DAMPING_CURVES sampled=", sampled, " defaults=", defaults, " preserved=", preserved,
		" detached=", detached, " text=", text, " binary=", binary, " released=", released)
	var ok := rejected and sampled and defaults and preserved and detached and text and binary and released
	print("SKELETON_DAMPING_CURVES_RESULT failures=", 0 if ok else 1)
	quit(0 if ok else 1)
