extends Node

const SCRIPT := "res://scripts/kotlin_skeleton_modification_2d.kt"
const PROCESS := 0
const PHYSICS := 1

var failures := 0


func _ready() -> void:
	var skeleton := Skeleton2D.new()
	skeleton.process_mode = Node.PROCESS_MODE_DISABLED
	var bone := Bone2D.new()
	bone.set_autocalculate_length_and_angle(false)
	bone.position = Vector2(2, 0)
	bone.rest = bone.transform
	skeleton.add_child(bone)
	add_child(skeleton)
	await get_tree().process_frame
	if skeleton.get_bone_count() != 1:
		print("SKELETON_2D_REFERENCE_RESULT failures=1")
		get_tree().quit(1)
		return

	var stack := SkeletonModificationStack2D.new()
	var modification := SkeletonModification2D.new()
	modification.set_script(load(SCRIPT))
	modification.execution_mode = PROCESS
	skeleton.set_modification_stack(stack)
	stack.add_modification(modification)
	stack.enabled = true
	var setup := _snapshot(modification)
	_report("SETUP", {
		"called": setup[0] == "1" and setup[1] == "0",
		"stack": int(setup[2]) == stack.get_instance_id() and stack.get_skeleton() == skeleton,
	})

	skeleton.execute_modifications(0.25, PHYSICS)
	var skipped := _snapshot(modification) == setup
	skeleton.execute_modifications(0.5, PROCESS)
	var process := _snapshot(modification)
	_report("PROCESS", {
		"physics_skipped": skipped,
		"delta": process[1] == "1" and is_equal_approx(float(process[3]), 0.5),
		"bone_applied": bone.position.is_equal_approx(Vector2(4, 0)),
	})

	stack.enabled = false
	skeleton.execute_modifications(0.75, PROCESS)
	_report("DISABLED", {
		"no_callback": _snapshot(modification) == process,
		"bone_restored": bone.position.is_equal_approx(Vector2(2, 0)),
	})

	var replacement := SkeletonModificationStack2D.new()
	skeleton.set_modification_stack(replacement)
	stack.delete_modification(0)
	replacement.add_modification(modification)
	replacement.enabled = true
	skeleton.execute_modifications(0.75, PROCESS)
	var replaced := _snapshot(modification)
	_report("REPLACED", {
		"old_detached": stack.get_skeleton() == null and stack.get_modification_count() == 0,
		"new_callback": replaced[0] == "2" and replaced[1] == "2" and int(replaced[2]) == replacement.get_instance_id(),
		"bone_applied": bone.position.is_equal_approx(Vector2(6, 0)),
	})

	replacement.delete_modification(0)
	skeleton.execute_modifications(1.0, PROCESS)
	_report("REMOVED", {
		"no_callback": _snapshot(modification) == replaced,
		"bone_restored": bone.position.is_equal_approx(Vector2(2, 0)),
	})
	skeleton.set_modification_stack(null)
	assert(replacement.get_skeleton() == null)
	modification = null
	stack = null
	replacement = null
	print("SKELETON_2D_REFERENCE_RESULT failures=", failures)
	preload("res://scene/probe_result.gd").finish(get_tree(), "skeleton_modification_2d_reference_probe", failures)


func _snapshot(modification: SkeletonModification2D) -> PackedStringArray:
	var fields := str(modification.call("kotlin_snapshot")).split(",", true)
	return fields if fields.size() == 4 else PackedStringArray(["", "", "", ""])


func _report(group: String, outcomes: Dictionary) -> void:
	var fields := PackedStringArray()
	for name: String in outcomes:
		fields.append("%s=%s" % [name, str(outcomes[name]).to_lower()])
		if not outcomes[name]:
			failures += 1
	print("SKELETON_2D_REFERENCE_", group, " ", " ".join(fields))
