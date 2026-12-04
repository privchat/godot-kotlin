extends SceneTree

func _initialize() -> void:
	call_deferred("_probe")

func _make_texture(width: int) -> GradientTexture1D:
	var texture := GradientTexture1D.new()
	texture.gradient = Gradient.new()
	texture.width = width
	return texture

func _serialization_kept_empty_slot(profile: SkeletonProfile) -> bool:
	for format in ["tres", "res"]:
		var path := "res://skeleton-profile-clear." + String(format)
		if ResourceSaver.save(profile, path) != OK:
			return false
		var copy := ResourceLoader.load(path, "SkeletonProfile", ResourceLoader.CACHE_MODE_IGNORE) as SkeletonProfile
		if copy == null or copy.group_size != 2 or copy.get_group_name(0) != &"Body" or copy.get_group_name(1) != &"Hands":
			return false
		var adjacent := copy.get_texture(1) as GradientTexture1D
		if copy.get_texture(0) != null or adjacent == null or adjacent.width != 62:
			return false
	return true

func _flush_refs(bridge: Node, language: String) -> void:
	if language == "csharp":
		bridge.call(&"CollectDetached")
	await process_frame
	await process_frame

func _probe() -> void:
	var language := OS.get_environment("GODOT_SKELETON_PROFILE_CLEAR_LANGUAGE")
	var scripts := {
		"native": "native_texture.gd",
		"csharp": "SkeletonProfileGroupClear.cs",
		"kotlin": "kotlin_skeleton_profile_group_clear.kt",
	}
	var script := load("res://scripts/" + scripts[language]) as Script
	if script == null:
		push_error("Skeleton profile bridge did not load")
		quit(1)
		return
	var bridge: Node = script.new()
	var method := &"Assign" if language == "csharp" else &"assign"

	var profile := SkeletonProfile.new()
	profile.group_size = 2
	profile.set_group_name(0, &"Body")
	profile.set_group_name(1, &"Hands")
	profile.bone_size = 1
	profile.set_bone_name(0, &"Hips")
	var map := BoneMap.new()
	map.profile = profile
	map.set_skeleton_bone_name(&"Hips", &"hips_joint")
	var events := [0, 0]
	profile.profile_updated.connect(func() -> void: events[0] += 1)
	map.profile_updated.connect(func() -> void: events[1] += 1)
	var descriptor := false
	for property in profile.get_property_list():
		if property.name == &"groups/0/texture":
			descriptor = property.type == TYPE_OBJECT and property.hint == PROPERTY_HINT_RESOURCE_TYPE
			descriptor = descriptor and property.hint_string == "Texture2D"
			descriptor = descriptor and (property.usage & PROPERTY_USAGE_EDITOR) != 0
	var initial := descriptor and profile.get(&"groups/0/texture") == null and profile.get_texture(1) == null

	var old := _make_texture(27)
	var old_ref: WeakRef = weakref(old)
	var sibling := _make_texture(62)
	var sibling_ref: WeakRef = weakref(sibling)
	bridge.call(method, profile, 0, old)
	bridge.call(method, profile, 1, sibling)
	var installed: bool = profile.get_texture(0) == old and profile.get(&"groups/0/texture") == old
	old = null
	sibling = null
	await _flush_refs(bridge, language)
	var retained := old_ref.get_ref() != null and sibling_ref.get_ref() != null

	var next := _make_texture(53)
	var next_ref: WeakRef = weakref(next)
	bridge.call(method, profile, 0, next)
	await _flush_refs(bridge, language)
	var replaced := old_ref.get_ref() == null and profile.get_texture(0) == next and events == [3, 3]

	# Invalid index is rejected by the actual native setter on all three paths.
	bridge.call(method, profile, 2, null)
	var rejected := profile.get_texture(0) == next and events == [3, 3]
	next = null
	bridge.call(method, profile, 0, null)
	await _flush_refs(bridge, language)
	var cleared := profile.get_texture(0) == null and profile.get(&"groups/0/texture") == null
	var released: bool = next_ref.get_ref() == null and profile.get_texture(1) == sibling_ref.get_ref()
	var serialized := _serialization_kept_empty_slot(profile)
	bridge.call(method, profile, 0, null)
	var repeat := profile.get_texture(0) == null and events == [5, 5]
	var rebound_texture := _make_texture(91)
	var rebound_ref: WeakRef = weakref(rebound_texture)
	bridge.call(method, profile, 0, rebound_texture)
	var rebound: bool = profile.get(&"groups/0/texture") == rebound_texture
	rebound_texture = null
	var propagated := events == [6, 6] and map.get_skeleton_bone_name(&"Hips") == &"hips_joint"

	var fixed := SkeletonProfileHumanoid.new()
	var initial_group := fixed.get_group_name(0)
	var initial_texture := fixed.get_texture(0)
	var fixed_events := [0]
	fixed.profile_updated.connect(func() -> void: fixed_events[0] += 1)
	bridge.call(method, fixed, 0, profile.get_texture(1))
	bridge.call(method, fixed, 0, null)
	var readonly: bool = fixed_events[0] == 0 and fixed.get_group_name(0) == initial_group
	readonly = readonly and fixed.get_texture(0) == initial_texture

	map.profile = null
	bridge.call(method, profile, 0, null)
	bridge.call(method, profile, 1, null)
	await _flush_refs(bridge, language)
	var disposed := events == [8, 7] and rebound_ref.get_ref() == null and sibling_ref.get_ref() == null
	bridge.free()
	var checks := {
		"initial": initial, "installed": installed, "retained": retained, "replaced": replaced,
		"rejected": rejected, "cleared": cleared, "released": released, "serialized": serialized,
		"repeat": repeat, "rebound": rebound, "propagated": propagated, "readonly": readonly, "disposed": disposed,
	}
	var fields := PackedStringArray()
	var passed := true
	for check in checks:
		fields.append("%s=%s" % [check, checks[check]])
		passed = passed and checks[check]
	print("SKELETON_PROFILE_GROUP_CLEAR ", " ".join(fields))
	quit(0 if passed else 1)
