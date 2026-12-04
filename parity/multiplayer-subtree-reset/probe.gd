extends SceneTree

func _initialize() -> void:
	call_deferred("_probe")

func _add_node(parent: Node, node_name: String) -> Node:
	var child := Node.new()
	child.name = node_name
	parent.add_child(child)
	return child

func _probe() -> void:
	var language := OS.get_environment("GODOT_MULTIPLAYER_RESET_LANGUAGE")
	var scripts := {
		"native": "native_reset.gd",
		"csharp": "MultiplayerSubtreeReset.cs",
		"kotlin": "kotlin_multiplayer_subtree_reset.kt",
	}
	var script := load("res://scripts/" + scripts[language]) as Script
	if script == null:
		push_error("Multiplayer reset script did not load")
		quit(1)
		return
	var bridge: Node = script.new()
	var method := &"Assign" if language == "csharp" else &"assign"
	var left := _add_node(root, "Left")
	var right := _add_node(root, "Right")
	var neighbor := _add_node(root, "LeftNeighbor")
	var left_child := _add_node(left, "Leaf")
	var right_child := _add_node(right, "Leaf")
	var left_path := left.get_path()
	var right_path := right.get_path()
	var stock := get_multiplayer()
	var initial := left_child.multiplayer == stock and right_child.multiplayer == stock and neighbor.multiplayer == stock

	var first := SceneMultiplayer.new()
	var first_ref: WeakRef = weakref(first)
	bridge.call(method, self, left_path, first)
	var installed := get_multiplayer(left_path) == first and left_child.multiplayer == first and first.root_path == left_path
	first = null

	var second := SceneMultiplayer.new()
	var second_ref: WeakRef = weakref(second)
	bridge.call(method, self, left_path, second)
	if language == "csharp":
		bridge.call(&"CollectDetached")
		await process_frame
	var replaced := first_ref.get_ref() == null and left_child.multiplayer == second and second.root_path == left_path
	second = null

	var sibling := SceneMultiplayer.new()
	var sibling_ref: WeakRef = weakref(sibling)
	bridge.call(method, self, right_path, sibling)
	var isolated := right_child.multiplayer == sibling and neighbor.multiplayer == stock
	sibling = null

	bridge.call(method, self, left_path, null)
	var restored := left.multiplayer == stock and left_child.multiplayer == stock and get_multiplayer(left_path) == stock
	if language == "csharp":
		bridge.call(&"CollectDetached")
		await process_frame
	var released := second_ref.get_ref() == null
	var surviving_sibling: bool = right_child.multiplayer == sibling_ref.get_ref() and sibling_ref.get_ref() != null

	bridge.call(method, self, left_path, null)
	var repeat: bool = left_child.multiplayer == stock and right_child.multiplayer == sibling_ref.get_ref()
	var third := SceneMultiplayer.new()
	var third_ref: WeakRef = weakref(third)
	bridge.call(method, self, left_path, third)
	var rebound := left_child.multiplayer == third and third.root_path == left_path
	third = null

	# The same method may not clear the SceneTree's default multiplayer.
	bridge.call(method, self, NodePath(""), null)
	var root_refused: bool = get_multiplayer() == stock and left_child.multiplayer == third_ref.get_ref()
	root_refused = root_refused and right_child.multiplayer == sibling_ref.get_ref()

	bridge.call(method, self, right_path, null)
	bridge.call(method, self, left_path, null)
	if language == "csharp":
		bridge.call(&"CollectDetached")
		await process_frame
	var disposed: bool = sibling_ref.get_ref() == null and third_ref.get_ref() == null
	disposed = disposed and left_child.multiplayer == stock and right_child.multiplayer == stock

	bridge.free()
	left.free()
	right.free()
	neighbor.free()
	print("MULTIPLAYER_SUBTREE_RESET initial=", initial, " installed=", installed, " replaced=", replaced,
		" isolated=", isolated, " restored=", restored, " released=", released, " surviving_sibling=", surviving_sibling,
		" repeat=", repeat, " rebound=", rebound, " root_refused=", root_refused, " disposed=", disposed)
	var passed := initial and installed and replaced and isolated and restored and released
	passed = passed and surviving_sibling and repeat and rebound and root_refused and disposed
	quit(0 if passed else 1)
