extends Node

const MODERN := "res://scripts/kotlin_custom_skeleton_modifier.kt"
const LEGACY := "res://scripts/kotlin_custom_skeleton_modifier_legacy.kt"
const BASE_X := 2.0

var failures := 0


func _ready() -> void:
	var rig := _skeleton()
	var alternate := _skeleton()
	var plain := Node3D.new()
	add_child(plain)
	var modified := _modifier(MODERN)
	var signals := {"processed": 0, "updated": 0, "pose_x": 0.0}
	modified.modification_processed.connect(func():
		signals["processed"] += 1
		signals["pose_x"] = modified.get_skeleton().get_bone_pose_position(0).x
	)
	rig.skeleton_updated.connect(func(): signals["updated"] += 1)
	modified.call("kotlin_offset", 5.0)
	rig.add_child(modified)
	var initial := _state(modified)
	var first_pair := "%d>%d" % [0, rig.get_instance_id()]
	_report("PARENT", {
		"callback_order": initial.get("asked") == "c;v",
		"nullable_old": initial.get("changes") == first_pair,
		"validated": initial.get("val") == "1",
	})

	await get_tree().process_frame
	var first := _state(modified)
	_report("FIRST_PASS", {
		"zero_delta": first.get("deltas") == "0.0",
		"modern_only": first.get("dlt") == "1" and first.get("lgc") == "0",
		"signals": signals["processed"] == 1 and signals["updated"] == 1,
		"pose": is_equal_approx(signals["pose_x"], 5.0) and _base_pose(rig),
	})

	rig.advance(0.25)
	rig.advance(0.25)
	await get_tree().process_frame
	var accumulated := _state(modified)
	modified.call("kotlin_write", 0)
	rig.advance(0.125)
	await get_tree().process_frame
	var unwritten := _state(modified)
	_report("MANUAL", {
		"accumulated": accumulated.get("deltas") == "0.0;0.5" and accumulated.get("dlt") == "2",
		"consumed": unwritten.get("deltas") == "0.0;0.5;0.125" and unwritten.get("dlt") == "3",
		"unwritten_signals": signals["processed"] == 3 and signals["updated"] == 2 and _base_pose(rig),
	})

	rig.remove_child(modified)
	alternate.add_child(modified)
	var reparented := _state(modified)
	alternate.remove_child(modified)
	alternate.add_child(modified)
	var same := _state(modified)
	alternate.remove_child(modified)
	plain.add_child(modified)
	var detached := _state(modified)
	var second_pair := "%d>%d" % [rig.get_instance_id(), alternate.get_instance_id()]
	var last_pair := "%d>%d" % [alternate.get_instance_id(), 0]
	_report("REPARENT", {
		"both_live": reparented.get("changes") == first_pair + ";" + second_pair and reparented.get("val") == "2",
		"same_rig": same.get("chg") == "2" and same.get("val") == "3",
		"nullable_new": detached.get("changes") == first_pair + ";" + second_pair + ";" + last_pair and detached.get("val") == "3",
	})
	var modified_id := modified.get_instance_id()
	modified.free()
	rig.advance(0.25)
	alternate.advance(0.25)
	await get_tree().process_frame
	_report("REMOVED", {"id_freed": not is_instance_id_valid(modified_id), "no_callback": signals["processed"] == 3})

	var legacy := _modifier(LEGACY)
	var legacy_poses: Array[float] = []
	legacy.modification_processed.connect(func(): legacy_poses.append(alternate.get_bone_pose_position(0).x))
	alternate.add_child(legacy)
	await get_tree().process_frame
	alternate.advance(0.25)
	await get_tree().process_frame
	var legacy_state := _state(legacy)
	_report("LEGACY", {
		"fallback": legacy_state.get("lgc") == "2" and legacy_state.get("dlt") == "0",
		"poses": legacy_poses == [9.0, 9.0] and _base_pose(alternate),
	})
	var legacy_id := legacy.get_instance_id()
	legacy.free()
	alternate.advance(0.25)
	await get_tree().process_frame
	_report("LEGACY_REMOVED", {"id_freed": not is_instance_id_valid(legacy_id), "no_callback": legacy_poses.size() == 2})

	print("SKELETON_REFERENCE_RESULT failures=", failures)
	preload("res://scene/probe_result.gd").finish(get_tree(), "skeleton_modifier_reference_probe", failures)


func _skeleton() -> Skeleton3D:
	var skeleton := Skeleton3D.new()
	skeleton.modifier_callback_mode_process = Skeleton3D.MODIFIER_CALLBACK_MODE_PROCESS_MANUAL
	add_child(skeleton)
	var bone := skeleton.add_bone("root")
	var pose := Transform3D(Basis(), Vector3(BASE_X, 0, 0))
	skeleton.set_bone_rest(bone, pose)
	skeleton.set_bone_pose(bone, pose)
	return skeleton


func _modifier(script_path: String) -> SkeletonModifier3D:
	var modifier := SkeletonModifier3D.new()
	modifier.set_script(load(script_path))
	return modifier


func _state(modifier: SkeletonModifier3D) -> Dictionary:
	var fields := {}
	for token in str(modifier.call("kotlin_state")).split(" ", false):
		var pair := token.split("=", true, 1)
		if pair.size() == 2:
			fields[pair[0]] = pair[1]
	return fields


func _base_pose(skeleton: Skeleton3D) -> bool:
	return is_equal_approx(skeleton.get_bone_pose_position(0).x, BASE_X)


func _report(group: String, outcomes: Dictionary) -> void:
	var fields := PackedStringArray()
	for name: String in outcomes:
		fields.append("%s=%s" % [name, str(outcomes[name]).to_lower()])
		if not outcomes[name]:
			failures += 1
	print("SKELETON_REFERENCE_", group, " ", " ".join(fields))
