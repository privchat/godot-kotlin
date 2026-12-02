extends Node

const PrefabContent = preload("res://scene/scene_state_prefab_content.gd")
const PREFAB := "user://scene-state-prefab.tscn"

var failures := 0
var csharp := OS.get_environment("GODOT_KOTLIN_SCENE_STATE_CSHARP") == "1"

func check(value: bool, reason: String) -> void:
	if not value:
		failures += 1
		print("SCENE_STATE_FAIL ", reason)

func property_index(state: SceneState, node: int, name: StringName) -> int:
	for index in state.get_node_property_count(node):
		if state.get_node_property_name(node, index) == name:
			return index
	return -1

func prefab() -> PackedScene:
	var root := PrefabContent.new()
	root.name = "Prefab"
	var child := Node2D.new()
	child.name = "Actor"
	root.add_child(child)
	child.owner = root
	var shared := Gradient.new()
	shared.resource_name = "prefab-shared"
	var bound := Gradient.new()
	bound.resource_name = "prefab-binds"
	var packet := PackedByteArray([6, 0, 255])
	root.single = shared
	root.compound = {"route": NodePath("Actor:position"), "shared": [shared, shared],
		"packets": [packet, PackedInt32Array([9, -2])]}
	root.scalar = 41
	check(root.advance.connect(root.record_advance.bind(shared, packet, {"resource": bound, "offset": 5}),
		Object.CONNECT_PERSIST) == OK, "create persistent signal with bound variants")
	var result := PackedScene.new()
	check(result.pack(root) == OK, "pack prefab")
	root.free()
	return result

func object_ids(state: SceneState, single: int) -> Array[int]:
	return [state.get_node_property_value(0, single).get_instance_id(),
		state.get_connection_binds(0)[2]["resource"].get_instance_id()]

func live(ids: Array[int], expected: bool) -> bool:
	return ids.all(func(id): return is_instance_id_valid(id) == expected)

func verify_refusal(adapter: Object) -> int:
	var root := PrefabContent.new()
	var resource := Gradient.new()
	var nested: Array = [7]
	for _depth in range(32):
		nested = [nested]
	root.unsupported = [resource, nested]
	var connected := root.advance.connect(root.record_advance.bind(resource, nested), Object.CONNECT_PERSIST)
	var packed := PackedScene.new()
	check(connected == OK and packed.pack(root) == OK, "pack deliberately unsupported bounded input")
	root.free()
	var state := packed.get_state()
	var property := property_index(state, 0, &"unsupported")
	check(property >= 0 and adapter.call("reject_unsupported", state, property, resource),
		"reject oversized nesting in both paths with no retained reference")
	var id := resource.get_instance_id()
	resource = null
	state = null
	packed = null
	return id

func _ready() -> void:
	var adapter := load("res://scripts/" + ("SceneSnapshotOwner.cs" if csharp else "kotlin_scene_state_snapshot_owner.kt")) as Script
	var first: Node = adapter.new()
	var second: Node = adapter.new()
	var packed := prefab()
	check(ResourceSaver.save(packed, PREFAB) == OK, "save prefab as a real scene file")
	packed = null
	var loaded := ResourceLoader.load(PREFAB, "PackedScene", ResourceLoader.CACHE_MODE_IGNORE) as PackedScene
	var state := loaded.get_state()
	check(state.get_node_count() == 2 and state.get_node_name(0) == &"Prefab" and state.get_node_name(1) == &"Actor",
		"read packed root and child")
	var single := property_index(state, 0, &"single")
	var compound := property_index(state, 0, &"compound")
	var scalar := property_index(state, 0, &"scalar")
	check(single >= 0 and compound >= 0 and scalar >= 0, "locate authored property indices")
	check(state.get_connection_count() == 1 and state.get_connection_source(0) == NodePath(".")
		and state.get_connection_target(0) == NodePath(".") and state.get_connection_signal(0) == &"advance"
		and state.get_connection_method(0) == &"record_advance"
		and state.get_connection_flags(0) & Object.CONNECT_PERSIST != 0, "read persistent connection metadata")
	var ids := object_ids(state, single)
	var old_path: bool = first.call("legacy_path", state, 0, single, 0)
	check(old_path, "unchanged public read contract")
	print("SCENE_STATE_LEGACY mode=", "csharp-native" if csharp else "kotlin-owner-required", " verified=", old_path)
	check(first.call("capture", state, 0, single, compound, scalar, 0), "capture properties and bind payload")
	check(second.call("capture", state, 0, single, compound, scalar, 0), "capture same values under second owner")
	var rejected_indices := false
	var rejected_nesting := false
	if not csharp:
		rejected_indices = first.call("reject_indices", state, 0, single, 0)
		check(rejected_indices, "refuse invalid owners and indices before retaining")
		var previous_failures := failures
		var rejected_id := verify_refusal(first)
		check(not is_instance_id_valid(rejected_id), "unsupported payload did not leak")
		rejected_nesting = failures == previous_failures

	var instance: PrefabContent = loaded.instantiate()
	check(instance.get_node("Actor") is Node2D and instance.scalar == 41, "instantiate saved prefab")
	instance.advance.emit(37)
	check(instance.observed == [42, "prefab-shared", PackedByteArray([6, 0, 255]), "prefab-binds"],
		"emit signal and execute its saved binding")
	instance.free()
	state = null
	loaded = null
	check(DirAccess.remove_absolute(ProjectSettings.globalize_path(PREFAB)) == OK, "remove fixture")
	check(first.call("still_readable") and second.call("still_readable"), "both snapshots survive scene release")
	if not csharp:
		check(live(ids, true), "resources live under Kotlin owners")
	check(first.call("release_all") and second.call("still_readable"), "one owner releases only its own snapshots")
	first.free()
	if not csharp:
		check(live(ids, true), "second owner keeps resources live")
	second.free()
	if not csharp:
		var final_release := live(ids, false)
		check(final_release, "last owner teardown releases both resources")
		print("SCENE_STATE_KOTLIN_REJECTIONS owner_indices=", rejected_indices,
			" unsupported_nesting=", rejected_nesting, " final_release=", final_release)
	print("SCENE_STATE_RESULT packed_scene=true compound=true persistent_signal=true independent_owners=true failures=", failures)
	get_tree().quit(int(failures != 0))
