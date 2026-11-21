extends Node

# P5-159 — matrix 1.15: ClassDB extension points the earlier probes did not reach, each through its engine caller:
# a Kotlin StyleBox drawn by Panel and sized by PanelContainer (with the native test_mask asking it), a
# Kotlin RichTextEffect called per glyph while RichTextLabel draws, Control._get_cursor_shape asked by the viewport on
# a pointer move, SubViewportContainer._propagate_input_event gating a SubViewport's input, and a Kotlin
# AnimationRootNode processed by an AnimationTree. Each compares with the engine's own answer or with an unscripted
# twin (the negative), and everything is freed at the end.

const ROUTE_START := 1 << 40

var failures := 0

func _check(condition: bool, detail: String) -> void:
	if not condition:
		failures += 1
		print("EXTENSION_FAIL ", detail)

func _frames(n: int) -> void:
	for i in n:
		await get_tree().process_frame

func _push(event: InputEvent) -> void:
	get_viewport().push_input(event, true)
	await get_tree().process_frame

func _populate_route_graph(graph: AStar2D) -> void:
	var positions := [Vector2.ZERO, Vector2(1, 0), Vector2(0, 2), Vector2(2, 0)]
	for i in positions.size():
		graph.add_point(ROUTE_START + i, positions[i])
	for midpoint in [ROUTE_START + 1, ROUTE_START + 2]:
		graph.connect_points(ROUTE_START, midpoint, false)
		graph.connect_points(midpoint, ROUTE_START + 3, false)

func _prepare_route_grid(grid: AStarGrid2D) -> void:
	grid.region = Rect2i(-2, -1, 3, 3)
	grid.diagonal_mode = AStarGrid2D.DIAGONAL_MODE_NEVER
	grid.update()

func _astar_routes() -> void:
	var graph := AStar2D.new()
	graph.set_script(load("res://scripts/kotlin_astar2d.kt"))
	var control := AStar2D.new()
	for candidate in [graph, control]:
		_populate_route_graph(candidate)
	var direct := PackedInt64Array([ROUTE_START, ROUTE_START + 1, ROUTE_START + 3])
	var detour := PackedInt64Array([ROUTE_START, ROUTE_START + 2, ROUTE_START + 3])
	var weighted := graph.get_id_path(ROUTE_START, ROUTE_START + 3)
	var stock := control.get_id_path(ROUTE_START, ROUTE_START + 3)
	var before := str(graph.call("kotlin_astar_state"))
	graph.neighbor_filter_enabled = true
	var filtered := graph.get_id_path(ROUTE_START, ROUTE_START + 3)
	var after := str(graph.call("kotlin_astar_state"))
	graph.neighbor_filter_enabled = false
	var restored := graph.get_id_path(ROUTE_START, ROUTE_START + 3)
	print("EXTENSION_ASTAR stock=", stock, " weighted=", weighted, " filtered=", filtered, " restored=", restored, " ", after)
	_check(stock == direct and weighted == detour and filtered == direct and restored == detour
		and before == "estimated=true penalized=true rejected=false" and after == "estimated=true penalized=true rejected=true",
		"AStar2D did not apply Kotlin costs and neighbor filtering to the large point IDs")

	var grid := AStarGrid2D.new()
	grid.set_script(load("res://scripts/kotlin_astar_grid2d.kt"))
	var stock_grid := AStarGrid2D.new()
	for candidate in [grid, stock_grid]:
		_prepare_route_grid(candidate)
	var start := Vector2i(-2, 0)
	var goal := Vector2i(0, 0)
	var stock_path := stock_grid.get_id_path(start, goal)
	var grid_path := grid.get_id_path(start, goal)
	var grid_state := str(grid.call("kotlin_astar_state"))
	print("EXTENSION_ASTAR_GRID stock=", stock_path, " weighted=", grid_path, " ", grid_state)
	_check(stock_path == [start, Vector2i(-1, 0), goal] and grid_path.size() == 5
		and grid_path.front() == start and grid_path.back() == goal and Vector2i(-1, 0) not in grid_path
		and grid_state == "estimated=true penalized=true",
		"AStarGrid2D did not use Kotlin cost hooks with signed Vector2i coordinates")

func _invalid_argument_count() -> int:
	var counters := KotlinScript.new().probe_state()
	return int(counters.get_slice("err_invalid_argument=", 1).get_slice(" ", 0))

func _packed_virtuals() -> void:
	var peer := MultiplayerPeerExtension.new()
	peer.set_script(load("res://scripts/kotlin_packet_peer.kt"))
	var packet := PackedByteArray([0, 1, 128, 255])
	var sent := peer.put_packet(packet)
	var received := peer.get_packet()
	var echoed_packet: Variant = peer.call("kotlin_echo_packet", PackedByteArray())
	var packets_ok := sent == OK and peer.get_packet_error() == OK and received == PackedByteArray([255, 128, 1, 0])
	_check(packets_ok and typeof(echoed_packet) == TYPE_PACKED_BYTE_ARRAY and echoed_packet.is_empty(),
		"PacketPeer did not apply the Kotlin byte callbacks or preserve the empty packed result")

	var before_refusal := _invalid_argument_count()
	var invalid: Variant = peer.callv("kotlin_echo_packet", [PackedInt32Array([1])])
	var refused := invalid == null and _invalid_argument_count() == before_refusal + 1
	_check(refused, "a PackedInt32Array reached the PackedByteArray argument")

	var api := MultiplayerAPIExtension.new()
	api.set_script(load("res://scripts/kotlin_multiplayer_api.kt"))
	var ids := api.get_peers()
	var signed_ids := PackedInt32Array([-2147483648, 0, 2147483647])
	var echoed_ids: Variant = api.call("kotlin_echo_peer_ids", signed_ids)
	_check(ids == PackedInt32Array([1, 2147483647]) and typeof(echoed_ids) == TYPE_PACKED_INT32_ARRAY
		and echoed_ids == signed_ids, "MultiplayerAPI did not apply the Kotlin peer IDs callback")

	var graph := GraphEdit.new()
	graph.set_script(load("res://scripts/kotlin_graph_lines.kt"))
	var start := Vector2(-10, 2)
	var finish := Vector2(7, 13)
	var path := graph.get_connection_line(start, finish)
	var echoed_path: Variant = graph.call("kotlin_echo_line", path)
	var geometry_ok := path == PackedVector2Array([start, Vector2(-10, 13), finish])
	_check(geometry_ok and typeof(echoed_path) == TYPE_PACKED_VECTOR2_ARRAY and echoed_path == path,
		"GraphEdit did not use the Kotlin PackedVector2Array path")
	print("EXTENSION_PACKED packets=", packets_ok, " bytes=", received, " ids=", ids, " refused=", refused, " geometry=", geometry_ok, " path=", path)
	graph.free()

func _graph_port_node(name: String, position: Vector2, input: bool) -> GraphNode:
	var node := GraphNode.new()
	node.name = name
	node.position_offset = position
	node.size = Vector2(100, 70)
	var control := Label.new()
	control.text = "Value"
	node.add_child(control)
	node.set_slot(0, input, 9, Color.WHITE, not input, 9, Color.WHITE)
	return node

func _graph_port_button(viewport: SubViewport, position: Vector2, pressed: bool) -> void:
	var event := InputEventMouseButton.new()
	event.button_index = MOUSE_BUTTON_LEFT
	event.button_mask = MOUSE_BUTTON_MASK_LEFT if pressed else 0
	event.pressed = pressed
	event.position = position
	viewport.push_input(event, true)
	await _frames(1)

func _graph_port_drag(viewport: SubViewport, target: Vector2) -> void:
	var event := InputEventMouseMotion.new()
	event.button_mask = MOUSE_BUTTON_MASK_LEFT
	event.position = target
	viewport.push_input(event, true)
	await _frames(1)

func _graph_ports() -> void:
	var viewport := SubViewport.new()
	viewport.size = Vector2i(560, 300)
	add_child(viewport)
	viewport.notify_mouse_entered()
	var graph := GraphEdit.new()
	graph.set_script(load("res://scripts/kotlin_graph_lines.kt"))
	graph.size = Vector2(560, 300)
	viewport.add_child(graph)
	var source := _graph_port_node("Source", Vector2(70, 90), false)
	var target := _graph_port_node("Target", Vector2(300, 90), true)
	graph.add_child(source)
	graph.add_child(target)
	for i in range(5):
		await _frames(1)
	var start := source.position + source.get_output_port_position(0)
	var finish := target.position + target.get_input_port_position(0)
	graph.call("kotlin_set_port_anchors", start, finish, source.get_instance_id(), target.get_instance_id())
	graph.call("kotlin_set_hover_allowed", true)
	var connections: Array[String] = []
	graph.connection_request.connect(func(a, b, c, d): connections.append("%s:%d:%s:%d" % [a,b,c,d]))
	await _graph_port_button(viewport, start, true)
	await _graph_port_drag(viewport, finish)
	await _graph_port_button(viewport, finish, false)
	var accepted := connections == ["Source:0:Target:0"]
	graph.call("kotlin_set_hover_allowed", false)
	await _graph_port_button(viewport, start, true)
	await _graph_port_drag(viewport, finish)
	await _graph_port_button(viewport, finish, false)
	var refused := connections == ["Source:0:Target:0"]
	var callbacks := str(graph.call("kotlin_port_state")) == "input=true output=true accepted=true rejected=true"
	var graph_id := graph.get_instance_id()
	viewport.queue_free()
	await _frames(2)
	var cleaned := not is_instance_id_valid(graph_id)
	print("EXTENSION_GRAPH_PORTS accepted=", accepted, " refused=", refused, " callbacks=", callbacks, " cleaned=", cleaned)
	_check(accepted and refused and callbacks and cleaned, "GraphEdit did not honor authored port hotzones and hover choices")

func _flag_metadata(methods: Array[Dictionary]) -> bool:
	for method in methods:
		if method["name"] != &"kotlin_echo_flags":
			continue
		var argument: Dictionary = method["args"][0]
		var result: Dictionary = method["return"]
		for property in [argument, result]:
			if property["type"] != TYPE_INT or property["class_name"] != &"ImageFormatLoader.LoaderFlags" \
					or (int(property["usage"]) & PROPERTY_USAGE_CLASS_IS_BITFIELD) == 0 \
					or (int(property["usage"]) & PROPERTY_USAGE_CLASS_IS_ENUM) != 0:
				return false
		return true
	return false

func _error_enum_metadata(methods: Array[Dictionary], method_name: StringName) -> bool:
	for method in methods:
		if method["name"] == method_name:
			var result: Dictionary = method["return"]
			return result["type"] == TYPE_INT and result["class_name"] == &"Error" \
				and (int(result["usage"]) & PROPERTY_USAGE_CLASS_IS_ENUM) != 0
	return false

func _enum_defaults_metadata(methods: Array[Dictionary]) -> bool:
	var found := {}
	var combined := ImageFormatLoader.FLAG_CONVERT_COLORS | ImageFormatLoader.FLAG_FORCE_LINEAR
	for method in methods:
		var name: StringName = method["name"]
		if name == &"kotlin_default_error":
			found[name] = method["default_args"] == [ERR_BUSY]
		elif name == &"kotlin_default_flags":
			found[name] = method["default_args"] == [combined]
		elif name == &"kotlin_optional_flags" or name == &"kotlin_nullable_default_flags":
			var expected: Variant = null if name == &"kotlin_optional_flags" else combined
			var valid: bool = method["default_args"] == [expected]
			for property in [method["args"][0], method["return"]]:
				var usage := int(property["usage"])
				valid = valid and property["type"] == TYPE_NIL and property["class_name"] == &"" \
					and (usage & PROPERTY_USAGE_NIL_IS_VARIANT) != 0 \
					and (usage & (PROPERTY_USAGE_CLASS_IS_ENUM | PROPERTY_USAGE_CLASS_IS_BITFIELD)) == 0
			found[name] = valid
	return found.size() == 4 and not found.values().has(false)

func _enum_defaults(loader: ImageFormatLoaderExtension) -> void:
	var from_script := _enum_defaults_metadata(loader.get_script().get_script_method_list())
	var from_object := _enum_defaults_metadata(loader.get_method_list())
	var default_error: Variant = loader.call("kotlin_default_error")
	var explicit_error: Variant = loader.call("kotlin_default_error", ERR_UNAVAILABLE)
	var default_flags: Variant = loader.call("kotlin_default_flags")
	var flag_mask := -(1 << 43) | ImageFormatLoader.FLAG_FORCE_LINEAR
	var combined := ImageFormatLoader.FLAG_CONVERT_COLORS | ImageFormatLoader.FLAG_FORCE_LINEAR
	var explicit_flags: Variant = loader.call("kotlin_default_flags", flag_mask)
	var defaults_ok: bool = default_error == ERR_BUSY and explicit_error == ERR_UNAVAILABLE \
		and default_flags == combined and explicit_flags == flag_mask
	var omitted: Variant = loader.call("kotlin_optional_flags")
	var explicit_nil: Variant = loader.call("kotlin_optional_flags", null)
	var zero: Variant = loader.call("kotlin_optional_flags", 0)
	var wide: Variant = loader.call("kotlin_optional_flags", flag_mask)
	var nullable_ok: bool = omitted == null and explicit_nil == null and typeof(zero) == TYPE_INT \
		and zero == 0 and wide == flag_mask
	var invalid_before := _invalid_argument_count()
	var wrong: Variant = loader.callv("kotlin_optional_flags", ["3"])
	var refused: bool = wrong == null and _invalid_argument_count() == invalid_before + 1
	var nullable_default: Variant = loader.call("kotlin_nullable_default_flags")
	var nullable_override: Variant = loader.call("kotlin_nullable_default_flags", flag_mask)
	var nullable_clear: Variant = loader.call("kotlin_nullable_default_flags", null)
	var wrong_combined: Variant = loader.callv("kotlin_nullable_default_flags", ["3"])
	var combined_refused: bool = wrong_combined == null and _invalid_argument_count() == invalid_before + 2
	var combined_ok: bool = typeof(nullable_default) == TYPE_INT and nullable_default == combined \
		and nullable_override == flag_mask and nullable_clear == null
	print("EXTENSION_BITFIELD_METHOD_DEFAULTS combined=", combined_ok and defaults_ok, " explicit_nil=", nullable_clear == null,
		" rejected=", combined_refused, " script_meta=", from_script, " object_meta=", from_object)
	_check(combined_ok and combined_refused, "named bitfield method defaults did not distinguish omission from explicit NIL")
	print("EXTENSION_ENUM_DEFAULTS defaults=", defaults_ok, " nullable=", nullable_ok,
		" rejected=", refused, " script_meta=", from_script, " object_meta=", from_object)
	_check(defaults_ok and nullable_ok and refused and from_script and from_object,
		"typed enum/bitfield defaults or nullable Variant metadata diverged from engine calls")

func _image_loader() -> void:
	var valid_path := "user://p5-231-pixel-%d.kpix" % OS.get_process_id()
	var bad_path := "user://p5-231-bad-%d.kpix" % OS.get_process_id()
	var wrote := FileAccess.open(valid_path, FileAccess.WRITE)
	var bad := FileAccess.open(bad_path, FileAccess.WRITE)
	if wrote == null or bad == null:
		wrote = null
		bad = null
		DirAccess.remove_absolute(valid_path)
		DirAccess.remove_absolute(bad_path)
		_check(false, "could not create the image loader fixtures")
		return
	wrote.store_buffer(PackedByteArray([75, 80, 49, 17, 34, 51, 255]))
	bad.store_buffer(PackedByteArray([75, 80, 48, 17, 34, 51, 255]))
	wrote.close()
	bad.close()

	var loader := ImageFormatLoaderExtension.new()
	loader.set_script(load("res://scripts/kotlin_image_format_loader.kt"))
	var flag_metadata := _flag_metadata(loader.get_method_list()) and _flag_metadata(loader.get_script().get_script_method_list())
	var error_metadata := _error_enum_metadata(loader.get_script().get_script_method_list(), &"_load_image")
	var high_flags := (1 << 42) | 3
	var echoed_flags: Variant = loader.call("kotlin_echo_flags", high_flags)
	var flags_ok: bool = typeof(echoed_flags) == TYPE_INT and echoed_flags == high_flags
	var invalid_before := _invalid_argument_count()
	var wrong_flags: Variant = loader.callv("kotlin_echo_flags", [3.5])
	var flags_refused: bool = wrong_flags == null and _invalid_argument_count() == invalid_before + 1
	print("EXTENSION_ENGINE_ENUMS flags=", flags_ok, " refused=", flags_refused,
		" flag_metadata=", flag_metadata, " error_metadata=", error_metadata)
	_check(flags_ok and flags_refused and flag_metadata and error_metadata,
		"typed Godot enums/bitfields lost their value, refusal, or reflected signature")
	_enum_defaults(loader)
	var loader_id := loader.get_instance_id()
	var baseline := loader.get_reference_count()
	var valid := Image.new()
	var image_refs := valid.get_reference_count()
	var unavailable := valid.load(valid_path) == ERR_FILE_UNRECOGNIZED
	loader.call("install")
	loader.call("install")
	var held := loader.get_reference_count() == baseline + 1
	var decoded := valid.load(valid_path) == OK and valid.get_size() == Vector2i.ONE \
		and valid.get_pixel(0, 0).is_equal_approx(Color8(17, 34, 51))
	var malformed := Image.new()
	var rejected := malformed.load(bad_path) == ERR_FILE_CORRUPT and malformed.is_empty()
	var borrowed := valid.get_reference_count() == image_refs
	loader.call("uninstall")
	loader.call("uninstall")
	var removed := loader.get_reference_count() == baseline and Image.new().load(valid_path) == ERR_FILE_UNRECOGNIZED
	loader.call("install")
	var reinstalled := Image.new().load(valid_path) == OK
	loader.call("uninstall")
	var counted := str(loader.call("kotlin_state")) == "script=KotlinImageFormatLoader installed=false recognized=true loaded=2 rejected=1"
	loader = null
	var freed := not is_instance_id_valid(loader_id)
	var fixtures_removed := DirAccess.remove_absolute(valid_path) == OK
	fixtures_removed = DirAccess.remove_absolute(bad_path) == OK and fixtures_removed
	print("EXTENSION_IMAGE_LOADER unavailable=", unavailable, " held=", held, " decoded=", decoded,
		" rejected=", rejected, " borrowed=", borrowed, " removed=", removed,
		" reinstalled=", reinstalled, " counted=", counted, " freed=", freed, " fixtures_removed=", fixtures_removed)
	_check(unavailable and held and decoded and rejected and borrowed and removed and reinstalled and counted and freed and fixtures_removed,
		"registered Kotlin ImageFormatLoaderExtension lost data, rejection, registration state, or ownership")

func _multiplayer_dispatch() -> void:
	var api := MultiplayerAPIExtension.new()
	api.set_script(load("res://scripts/kotlin_multiplayer_api.kt"))
	var target := Node.new()
	var poll_ok := api.poll() == ERR_BUSY and api.get_unique_id() == 42 and api.get_remote_sender_id() == 314
	var added := api.object_configuration_add(target, {"mode": "local"}) == OK
	var payload := ["payload", 1 << 41, null]
	var rpc_ok := api.rpc(7, target, &"receive", payload) == OK \
		and api.rpc(7, target, &"wrong", payload) == ERR_INVALID_PARAMETER
	var removed := api.object_configuration_remove(target, null) == OK \
		and api.rpc(7, target, &"receive", payload) == ERR_INVALID_PARAMETER
	target.free()

	var first := OfflineMultiplayerPeer.new()
	var first_id := first.get_instance_id()
	api.multiplayer_peer = first
	api.multiplayer_peer = first
	first = null
	var current := api.multiplayer_peer
	var held := is_instance_id_valid(first_id) and current != null and current.get_instance_id() == first_id
	current = null
	var second := OfflineMultiplayerPeer.new()
	var second_id := second.get_instance_id()
	api.multiplayer_peer = second
	second = null
	current = api.multiplayer_peer
	var replaced := not is_instance_id_valid(first_id) and current != null and current.get_instance_id() == second_id
	current = null
	api.multiplayer_peer = null
	var cleared := api.multiplayer_peer == null and not is_instance_id_valid(second_id)
	var last := OfflineMultiplayerPeer.new()
	var last_id := last.get_instance_id()
	api.multiplayer_peer = last
	last = null
	api = null
	var owner_released := not is_instance_id_valid(last_id)
	print("EXTENSION_MULTIPLAYER poll=", poll_ok, " config=", added and removed, " rpc=", rpc_ok,
		" held=", held, " replaced=", replaced, " cleared=", cleared, " owner_released=", owner_released)
	_check(poll_ok and added and removed and rpc_ok and held and replaced and cleared and owner_released,
		"MultiplayerAPI virtual dispatch or peer ownership differed from the Kotlin implementation")

func _audio_stream_parameters() -> void:
	var stream := AudioStream.new()
	stream.set_script(load("res://scripts/kotlin_audio_parameters.kt"))
	var stream_id := stream.get_instance_id()
	var player := AudioStreamPlayer.new()
	var player_id := player.get_instance_id()
	player.stream = stream
	var raw: Variant = stream.call("_get_parameter_list")
	var defaults: bool = (raw is Array and raw.get_typed_builtin() == TYPE_DICTIONARY and raw.size() == 4
		and typeof(player.get("parameters/enabled")) == TYPE_BOOL and player.get("parameters/enabled") == false
		and typeof(player.get("parameters/counter")) == TYPE_INT and player.get("parameters/counter") == 9223372036854775807
		and typeof(player.get("parameters/gain")) == TYPE_FLOAT and player.get("parameters/gain") == 0.125
		and typeof(player.get("parameters/label")) == TYPE_STRING and player.get("parameters/label") == "行🎮")
	var listed: bool = (_audio_parameter_type(player, &"parameters/enabled") == TYPE_BOOL
		and _audio_parameter_type(player, &"parameters/counter") == TYPE_INT
		and _audio_parameter_type(player, &"parameters/gain") == TYPE_FLOAT
		and _audio_parameter_type(player, &"parameters/label") == TYPE_STRING)
	player.set("parameters/counter", -9223372036854775807 - 1)
	var edited: bool = player.get("parameters/counter") == -9223372036854775807 - 1
	player.stream = null
	var removed := _audio_parameter_type(player, &"parameters/counter") == TYPE_NIL
	var refused := true
	for mode in range(1, 6):
		stream.call("kotlin_mode", mode)
		player.stream = stream
		var invalid: Variant = stream.call("_get_parameter_list")
		refused = (refused and invalid is Array and invalid.is_empty()
			and invalid.get_typed_builtin() == TYPE_DICTIONARY and _audio_parameter_type(player, &"parameters/enabled") == TYPE_NIL)
		player.stream = null
	stream.call("kotlin_mode", 6)
	player.stream = stream
	var maximum: Variant = stream.call("_get_parameter_list")
	var limits: bool = (maximum is Array and maximum.size() == 64
		and player.get("parameters/text") == "x".repeat(4096) and player.get("parameters/value_62") == 62)
	var dispatched: bool = stream.call("kotlin_parameter_calls") >= 20 and not player.playing
	player.free()
	stream = null
	var cleaned := not is_instance_id_valid(stream_id) and not is_instance_id_valid(player_id)
	print("EXTENSION_AUDIO_STREAM_PARAMETERS defaults=", defaults, " listed=", listed, " edited=", edited,
		" removed=", removed, " refused=", refused, " limits=", limits, " dispatched=", dispatched, " cleaned=", cleaned)
	_check(defaults and listed and edited and removed and refused and limits and dispatched and cleaned,
		"AudioStream parameter virtual lost typed defaults, metadata, atomic refusal or cleanup")

func _audio_parameter_type(player: AudioStreamPlayer, path: StringName) -> int:
	for info in player.get_property_list():
		if info.name == path:
			return info.type
	return TYPE_NIL

func _packed_animation_and_xr() -> void:
	var extension := AnimationNodeExtension.new()
	extension.set_script(load("res://scripts/kotlin_animation_extension.kt"))
	var machine := AnimationNodeStateMachine.new()
	var blend := AnimationNodeBlendTree.new()
	blend.add_node(&"custom", extension)
	blend.connect_node(&"output", 0, &"custom")
	machine.add_node(&"playback", blend)
	var player := AnimationPlayer.new()
	add_child(player)
	var tree := AnimationTree.new()
	tree.callback_mode_process = AnimationMixer.ANIMATION_CALLBACK_MODE_PROCESS_MANUAL
	tree.tree_root = machine
	add_child(tree)
	tree.anim_player = tree.get_path_to(player)
	tree.active = true
	var playback: AnimationNodeStateMachinePlayback = tree.get("parameters/playback")
	playback.start(&"playback")
	tree.advance(0.125)
	tree.advance(0.125)
	var input_ok := str(extension.call("kotlin_state")).ends_with("playback=true")
	var timing_ok := playback.get_current_length() == 3.5 and playback.get_current_play_position() == 1.25
	_check(input_ok and timing_ok, "AnimationTree did not consume the Kotlin packed timing result")
	var float32 := PackedFloat32Array([-0.5, 0.125, 1.25])
	var float64 := PackedFloat64Array([-0.5, 0.125, 1.000000000000001])
	var float32_result: Variant = extension.call("kotlin_echo_float32", float32)
	var float64_result: Variant = extension.call("kotlin_echo_float64", float64)
	var before := _invalid_argument_count()
	var wrong: Variant = extension.callv("kotlin_echo_float64", [float32])
	var refused := wrong == null and _invalid_argument_count() == before + 1
	_check(typeof(float32_result) == TYPE_PACKED_FLOAT32_ARRAY and float32_result == float32
		and typeof(float64_result) == TYPE_PACKED_FLOAT64_ARRAY and float64_result == float64 and refused,
		"Packed float snapshots lost their width or accepted the wrong Variant kind")
	tree.free()
	player.free()

	var xr := XRInterfaceExtension.new()
	xr.set_script(load("res://scripts/kotlin_xr_area.kt"))
	var area := xr.get_play_area()
	var projection := xr.get_projection_for_view(1, 1.5, 0.125, 8.0)
	var area_ok := area == PackedVector3Array([Vector3(-2, 0, 1), Vector3(3, 0, -1)])
	var projection_ok := projection == Projection(Vector4(1, 0, 0, 0), Vector4(0, 1.5, 0, 0),
		Vector4(0, 0, 0.125, 0), Vector4(0, 0, 0, 8))
	var vector4 := PackedVector4Array([Vector4(1, -2, 3, -4)])
	var wide_ints := PackedInt64Array([-9223372036854775807 - 1, 1 << 49, 9223372036854775807])
	var colors := PackedColorArray([Color(0.75, 0.5, 0.25, 0)])
	var empty: Variant = xr.call("kotlin_echo_vector3", PackedVector3Array())
	var area_result: Variant = xr.call("kotlin_echo_vector3", area)
	var vector4_result: Variant = xr.call("kotlin_echo_vector4", vector4)
	var ints_result: Variant = xr.call("kotlin_echo_int64", wide_ints)
	var colors_result: Variant = xr.call("kotlin_echo_color", colors)
	var roundtrip: bool = typeof(empty) == TYPE_PACKED_VECTOR3_ARRAY and empty.is_empty() \
		and typeof(area_result) == TYPE_PACKED_VECTOR3_ARRAY and area_result == area \
		and typeof(vector4_result) == TYPE_PACKED_VECTOR4_ARRAY and vector4_result == vector4 \
		and typeof(ints_result) == TYPE_PACKED_INT64_ARRAY and ints_result == wide_ints \
		and typeof(colors_result) == TYPE_PACKED_COLOR_ARRAY and colors_result == PackedColorArray([colors[0], Color(0.25, 0.5, 1.0, 0.125)])
	_check(area_ok and projection_ok and roundtrip, "XR geometry or the packed snapshot round trip disagreed with Godot")
	print("EXTENSION_PACKED_WIDE playback=", input_ok, " timing=", timing_ok, " refused=", refused,
		" area=", area_ok, " projection=", projection_ok, " snapshots=", roundtrip)

func _typed_enum_collections(resource: Resource, expected_errors: Array, expected_flags: Dictionary) -> bool:
	var errors: Array = resource.get("loadErrors")
	var flags: Dictionary = resource.get("imageFlagSets")
	return errors.is_typed() and errors.get_typed_builtin() == TYPE_INT and errors == expected_errors \
		and flags.is_typed() and flags.get_typed_key_builtin() == TYPE_STRING \
		and flags.get_typed_value_builtin() == TYPE_INT and flags == expected_flags

func _nullable_enum_collections(resource: Resource, negative: int, large: int) -> void:
	var errors := [ERR_BUSY, null, large, negative]
	var flags := {"negative": negative, "unset": null, "wide": large}
	var reversed: Variant = resource.call("kotlin_reverse_nullable_errors", errors)
	var copied: Variant = resource.call("kotlin_echo_nullable_flag_map", flags)
	var roundtrip: bool = reversed == [negative, large, null, ERR_BUSY] and copied == flags \
		and copied.has("unset") and not reversed.is_typed() and not copied.is_typed()
	var detached := false
	if reversed is Array and copied is Dictionary:
		reversed.clear()
		copied.clear()
		detached = errors.size() == 4 and flags.size() == 3
	var empty: bool = resource.call("kotlin_reverse_nullable_errors", []) == [] \
		and resource.call("kotlin_echo_nullable_flag_map", {}) == {}
	var target := Resource.new()
	var target_id := target.get_instance_id()
	var before := _invalid_argument_count()
	var calls: int = resource.call("kotlin_nullable_enum_calls")
	var wrong_object: Variant = resource.callv("kotlin_reverse_nullable_errors", [[ERR_BUSY, null, target]])
	var wrong_nested: Variant = resource.callv("kotlin_echo_nullable_flag_map", [{"valid": null, "wrong": [large]}])
	var wrong_key: Variant = resource.callv("kotlin_echo_nullable_flag_map", [{"valid": null, 1: large}])
	var rejected: bool = wrong_object == null and wrong_nested == null and wrong_key == null \
		and _invalid_argument_count() == before + 3 and resource.call("kotlin_nullable_enum_calls") == calls and calls == 4
	target = null
	var released := not is_instance_id_valid(target_id)
	print("EXTENSION_NULLABLE_ENUM_ELEMENTS roundtrip=", roundtrip, " detached=", detached, " empty=", empty,
		" rejected=", rejected, " released=", released)
	_check(roundtrip and detached and empty and rejected and released,
		"nullable enum elements lost their NIL holes, refused call atomicity, or value snapshot")

func _int_key_flag_collection(resource: Resource) -> void:
	var low := -9223372036854775807 - 1
	var high := 9223372036854775807
	var flags: Dictionary[int, int] = {low: high, high: low, 0: ImageFormatLoader.FLAG_FORCE_LINEAR}
	var copied: Variant = resource.call("kotlin_int_key_flags", flags)
	var empty: Variant = resource.call("kotlin_int_key_flags", {})
	var typed: bool = copied is Dictionary and empty is Dictionary \
		and copied.get_typed_key_builtin() == TYPE_INT and copied.get_typed_value_builtin() == TYPE_INT \
		and empty.get_typed_key_builtin() == TYPE_INT and empty.get_typed_value_builtin() == TYPE_INT
	var roundtrip: bool = typed and copied == flags and empty.is_empty()
	var detached := false
	if copied is Dictionary:
		copied.clear()
		detached = flags.size() == 3 and flags[low] == high and flags[high] == low
	var target := Resource.new()
	var target_id := target.get_instance_id()
	var before := _invalid_argument_count()
	var calls: int = resource.call("kotlin_int_key_flag_calls")
	var wrong_text: Variant = resource.callv("kotlin_int_key_flags", [{low: high, "0": low}])
	var wrong_float: Variant = resource.callv("kotlin_int_key_flags", [{low: high, 1.5: low}])
	var wrong_value: Variant = resource.callv("kotlin_int_key_flags", [{low: high, high: target}])
	var rejected: bool = wrong_text == null and wrong_float == null and wrong_value == null \
		and _invalid_argument_count() == before + 3 and resource.call("kotlin_int_key_flag_calls") == calls and calls == 2
	target = null
	var released := not is_instance_id_valid(target_id)
	print("EXTENSION_INT_KEY_ENUM_MAP typed=", typed, " roundtrip=", roundtrip, " detached=", detached,
		" rejected=", rejected, " released=", released)
	_check(typed and roundtrip and detached and rejected and released,
		"integer-keyed enum map lost key/value width, typed return or atomic refusal")

func _int_key_nullable_flag_collection(resource: Resource) -> void:
	var low := -9223372036854775807 - 1
	var high := 9223372036854775807
	var flags: Dictionary[int, Variant] = {low: null, high: low, 0: high}
	var initial_calls: int = resource.call("kotlin_int_key_flag_calls")
	var copied: Variant = resource.call("kotlin_int_key_nullable_flags", flags)
	var empty: Variant = resource.call("kotlin_int_key_nullable_flags", {})
	var typed: bool = copied is Dictionary and empty is Dictionary \
		and copied.get_typed_key_builtin() == TYPE_INT and not copied.is_typed_value() \
		and empty.get_typed_key_builtin() == TYPE_INT and not empty.is_typed_value()
	var roundtrip: bool = typed and copied == flags and copied.has(low) and copied[low] == null and empty.is_empty()
	var detached := false
	if typed:
		copied[low] = high
		copied.erase(0)
		detached = flags.has(low) and flags[low] == null and flags[0] == high
	var target := Resource.new()
	var target_id := target.get_instance_id()
	var before := _invalid_argument_count()
	var calls: int = resource.call("kotlin_int_key_flag_calls")
	var wrong_key: Variant = resource.callv("kotlin_int_key_nullable_flags", [{low: null, 1.5: low}])
	var wrong_value: Variant = resource.callv("kotlin_int_key_nullable_flags", [{low: null, high: false}])
	var wrong_object: Variant = resource.callv("kotlin_int_key_nullable_flags", [{low: null, high: target}])
	var rejected: bool = wrong_key == null and wrong_value == null and wrong_object == null \
		and _invalid_argument_count() == before + 3 and resource.call("kotlin_int_key_flag_calls") == calls \
		and calls == initial_calls + 2
	target = null
	var released := not is_instance_id_valid(target_id)
	print("EXTENSION_INT_KEY_NULLABLE_ENUM_MAP typed_keys=", typed, " roundtrip=", roundtrip, " detached=", detached,
		" rejected=", rejected, " released=", released)
	_check(typed and roundtrip and detached and rejected and released,
		"integer-keyed nullable enum map lost NIL presence, key typing, strict refusal or cleanup")

func _int_key_enum_exports() -> void:
	var resource := Resource.new()
	resource.set_script(load("res://scripts/kotlin_resource_lifecycle.kt"))
	var combined := ImageFormatLoader.FLAG_CONVERT_COLORS | ImageFormatLoader.FLAG_FORCE_LINEAR
	var expected: Dictionary[int, int] = {-7: combined, 0: ImageFormatLoader.FLAG_CONVERT_COLORS}
	var seeded: Dictionary = resource.get("indexedFlags")
	var empty: Dictionary = resource.get("indexedErrors")
	var revert: Dictionary = resource.property_get_revert("indexedFlags")
	var defaults := seeded == expected and revert == expected and empty.is_empty()
	for item in [seeded, empty, revert, resource.property_get_revert("indexedErrors")]:
		defaults = defaults and item.get_typed_key_builtin() == TYPE_INT and item.get_typed_value_builtin() == TYPE_INT
	seeded.clear()
	revert.clear()
	var detached: bool = resource.get("indexedFlags") == expected and resource.property_get_revert("indexedFlags") == expected
	var low := -9223372036854775807 - 1
	var high := 9223372036854775807
	var overrides: Dictionary[int, int] = {low: high, high: low}
	var errors: Dictionary[int, int] = {high: ERR_BUSY}
	var nullable_expected: Dictionary[int, Variant] = {-7: null, 0: combined}
	var nullable_flags: Dictionary = resource.get("nullableIndexedFlags")
	var nullable_empty: Dictionary = resource.get("nullableIndexedErrors")
	var nullable_revert: Dictionary = resource.property_get_revert("nullableIndexedFlags")
	var nullable_defaults: bool = nullable_flags == nullable_expected and nullable_flags.has(-7) \
		and nullable_empty.is_empty() and nullable_revert == nullable_expected
	for item in [nullable_flags, nullable_empty, nullable_revert, resource.property_get_revert("nullableIndexedErrors")]:
		nullable_defaults = nullable_defaults and item.get_typed_key_builtin() == TYPE_INT and not item.is_typed_value()
	nullable_flags.erase(-7)
	nullable_revert.clear()
	var nullable_detached: bool = resource.get("nullableIndexedFlags") == nullable_expected \
		and resource.property_get_revert("nullableIndexedFlags") == nullable_expected
	var nullable_override: Dictionary[int, Variant] = {low: null, high: low, 0: high}
	var nullable_errors: Dictionary[int, Variant] = {low: ERR_BUSY, high: null}
	resource.set("indexedFlags", overrides)
	resource.set("indexedErrors", errors)
	resource.set("nullableIndexedFlags", nullable_override)
	resource.set("nullableIndexedErrors", nullable_errors)
	var target := Resource.new()
	var target_id := target.get_instance_id()
	resource.set("indexedFlags", {low: high, 1.5: low})
	resource.set("indexedFlags", {low: high, high: target})
	resource.set("indexedErrors", {high: ERR_BUSY, "0": ERR_UNAVAILABLE})
	resource.set("nullableIndexedFlags", {low: null, 1.5: low})
	resource.set("nullableIndexedFlags", {low: null, high: target})
	resource.set("nullableIndexedErrors", {low: null, high: false})
	var rejected: bool = resource.get("indexedFlags") == overrides and resource.get("indexedErrors") == errors
	var nullable_rejected: bool = resource.get("nullableIndexedFlags") == nullable_override \
		and resource.get("nullableIndexedErrors") == nullable_errors
	var method: bool = resource.call("kotlin_int_key_flags", resource.get("indexedFlags")) == overrides
	var nullable_method: bool = resource.call("kotlin_int_key_nullable_flags", resource.get("nullableIndexedFlags")) == nullable_override
	target = null
	var released := not is_instance_id_valid(target_id)
	var path := "user://p5-246-int-key-enum-runtime-%d.tres" % OS.get_process_id()
	var saved := ResourceSaver.save(resource, path) == OK
	var restored := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE) if saved else null
	var persisted: bool = restored != null and restored.get("indexedFlags") == overrides \
		and restored.get("indexedErrors") == errors and restored.property_get_revert("indexedFlags") == expected
	var nullable_persisted: bool = restored != null and restored.get("nullableIndexedFlags") == nullable_override \
		and restored.get("nullableIndexedErrors") == nullable_errors \
		and restored.property_get_revert("nullableIndexedFlags") == nullable_expected
	var cleaned := DirAccess.remove_absolute(path) == OK
	print("EXTENSION_INT_KEY_ENUM_EXPORT defaults=", defaults, " detached=", detached, " rejected=", rejected,
		" method=", method, " released=", released, " persisted=", persisted, " cleaned=", cleaned)
	_check(defaults and detached and rejected and method and released and persisted and cleaned,
		"integer-keyed enum export lost typed defaults, strict writes or persistence")
	print("EXTENSION_INT_KEY_NULLABLE_ENUM_EXPORT defaults=", nullable_defaults, " detached=", nullable_detached,
		" rejected=", nullable_rejected, " method=", nullable_method, " released=", released,
		" persisted=", nullable_persisted, " cleaned=", cleaned)
	_check(nullable_defaults and nullable_detached and nullable_rejected and nullable_method and released and nullable_persisted and cleaned,
		"integer-keyed nullable enum export lost a NIL entry, strict writes or persistence")

func _string_key_nullable_enum_export() -> void:
	var resource := Resource.new()
	resource.set_script(load("res://scripts/kotlin_resource_lifecycle.kt"))
	var combined := ImageFormatLoader.FLAG_FORCE_LINEAR | ImageFormatLoader.FLAG_CONVERT_COLORS
	var expected: Dictionary[String, Variant] = {"unset": null, "ready": combined}
	var seeded: Dictionary = resource.get("nullableNamedFlags")
	var empty: Dictionary = resource.get("nullableNamedErrors")
	var revert: Dictionary = resource.property_get_revert("nullableNamedFlags")
	var defaults := seeded == expected and seeded.has("unset") and empty.is_empty() and revert == expected
	for item in [seeded, empty, revert, resource.property_get_revert("nullableNamedErrors")]:
		defaults = defaults and item.get_typed_key_builtin() == TYPE_STRING and not item.is_typed_value()
	seeded.erase("unset")
	revert.clear()
	var detached: bool = resource.get("nullableNamedFlags") == expected \
		and resource.property_get_revert("nullableNamedFlags") == expected
	var low := -9223372036854775807 - 1
	var high := 9223372036854775807
	var named_override: Dictionary[String, Variant] = {"unset": null, "low": low, "high": high}
	var errors: Dictionary[String, Variant] = {"busy": ERR_BUSY, "unset": null}
	resource.set("nullableNamedFlags", named_override)
	resource.set("nullableNamedErrors", errors)
	var target := Resource.new()
	var target_id := target.get_instance_id()
	resource.set("nullableNamedFlags", {"unset": null, 1: low})
	resource.set("nullableNamedFlags", {"unset": null, "wrong": target})
	resource.set("nullableNamedErrors", {"unset": null, "wrong": 1.5})
	var rejected: bool = resource.get("nullableNamedFlags") == named_override and resource.get("nullableNamedErrors") == errors
	var method: bool = resource.call("kotlin_echo_nullable_flag_map", resource.get("nullableNamedFlags")) == named_override
	target = null
	var released := not is_instance_id_valid(target_id)
	var path := "user://p5-248-string-key-enum-runtime-%d.tres" % OS.get_process_id()
	var saved := ResourceSaver.save(resource, path) == OK
	var restored := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE) if saved else null
	var persisted: bool = restored != null and restored.get("nullableNamedFlags") == named_override \
		and restored.get("nullableNamedErrors") == errors and restored.property_get_revert("nullableNamedFlags") == expected
	var cleaned := DirAccess.remove_absolute(path) == OK
	print("EXTENSION_STRING_KEY_NULLABLE_ENUM_EXPORT defaults=", defaults, " detached=", detached,
		" rejected=", rejected, " method=", method, " released=", released, " persisted=", persisted, " cleaned=", cleaned)
	_check(defaults and detached and rejected and method and released and persisted and cleaned,
		"string-keyed nullable enum export lost NIL presence, atomic writes or persistence")

func _nullable_enum_list_export() -> void:
	var resource := Resource.new()
	resource.set_script(load("res://scripts/kotlin_resource_lifecycle.kt"))
	var combined := ImageFormatLoader.FLAG_FORCE_LINEAR | ImageFormatLoader.FLAG_CONVERT_COLORS
	var expected: Array[Variant] = [null, combined, null]
	var seeded: Array = resource.get("nullableFlagList")
	var empty: Array = resource.get("nullableErrorList")
	var revert: Array = resource.property_get_revert("nullableFlagList")
	var defaults := seeded == expected and revert == expected and empty.is_empty()
	for item in [seeded, empty, revert, resource.property_get_revert("nullableErrorList")]:
		defaults = defaults and not item.is_typed()
	seeded.remove_at(0)
	revert.clear()
	var detached: bool = resource.get("nullableFlagList") == expected \
		and resource.property_get_revert("nullableFlagList") == expected
	var low := -9223372036854775807 - 1
	var high := 9223372036854775807
	var masks: Array[Variant] = [null, low, high, null, 0]
	var errors: Array[Variant] = [ERR_BUSY, null, ERR_UNAVAILABLE]
	resource.set("nullableFlagList", masks)
	resource.set("nullableErrorList", errors)
	var target := Resource.new()
	var target_id := target.get_instance_id()
	resource.set("nullableFlagList", [null, low, target])
	resource.set("nullableErrorList", [ERR_BUSY, null, 1.5])
	var rejected: bool = resource.get("nullableFlagList") == masks and resource.get("nullableErrorList") == errors
	var method: bool = resource.call("kotlin_reverse_nullable_errors", resource.get("nullableErrorList")) \
		== [ERR_UNAVAILABLE, null, ERR_BUSY]
	target = null
	var released := not is_instance_id_valid(target_id)
	var path := "user://p5-249-nullable-enum-list-runtime-%d.tres" % OS.get_process_id()
	var saved := ResourceSaver.save(resource, path) == OK
	var restored := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE) if saved else null
	var persisted: bool = restored != null and restored.get("nullableFlagList") == masks \
		and restored.get("nullableErrorList") == errors and restored.property_get_revert("nullableFlagList") == expected
	var cleaned := DirAccess.remove_absolute(path) == OK
	print("EXTENSION_NULLABLE_ENUM_LIST_EXPORT defaults=", defaults, " detached=", detached,
		" rejected=", rejected, " method=", method, " released=", released, " persisted=", persisted, " cleaned=", cleaned)
	_check(defaults and detached and rejected and method and released and persisted and cleaned,
		"nullable enum list export lost NIL positions, exact values, atomic writes or persistence")

func _exact_int64_export_runtime() -> void:
	var resource := Resource.new()
	resource.set_script(load("res://scripts/kotlin_resource_lifecycle.kt"))
	var name := &"exactIntegerList"
	var storage := false
	for info in resource.get_property_list():
		if info.name == name:
			storage = (info.hint_string == "godot_kotlin:nullable_int64_list"
				and (int(info.usage) & (PROPERTY_USAGE_STORAGE | PROPERTY_USAGE_EDITOR)) == PROPERTY_USAGE_STORAGE)
	var values := [9007199254740993, -9223372036854775807 - 1, null, 9223372036854775807]
	var default_ok: bool = resource.get(name) == [9007199254740992, null]
	resource.set(name, values)
	var exact: bool = resource.get(name) == values
	print("EXTENSION_EXACT_INT64_LIST storage_only=", storage, " defaults=", default_ok, " exact=", exact)
	_check(storage and default_ok and exact, "opt-in Inspector field changed the runtime Int64 storage contract")

func _exact_int64_map_export_runtime() -> void:
	var resource := Resource.new()
	resource.set_script(load("res://scripts/kotlin_resource_lifecycle.kt"))
	var name := &"exactIntegerMap"
	var storage := false
	for info in resource.get_property_list():
		if info.name == name:
			storage = (info.hint_string == "godot_kotlin:nullable_int64_string_map"
				and (int(info.usage) & (PROPERTY_USAGE_STORAGE | PROPERTY_USAGE_EDITOR)) == PROPERTY_USAGE_STORAGE)
	var values := {"wide": 9007199254740993, "行🎮:,\"\\\nsecond": -9223372036854775807 - 1, "": null, "max": 9223372036854775807}
	var default_ok: bool = resource.get(name) == {"wide": 9007199254740992, "unset": null}
	resource.set(name, values)
	var edited: Variant = resource.get(name)
	var exact: bool = (edited is Dictionary and edited == values and edited.get_typed_key_builtin() == TYPE_STRING
		and edited.get_typed_value_builtin() == TYPE_NIL)
	print("EXTENSION_EXACT_INT64_STRING_MAP storage_only=", storage, " defaults=", default_ok, " exact=", exact)
	_check(storage and default_ok and exact, "opt-in Inspector field changed the runtime Int64 map storage contract")

func _exact_int64_key_map_export_runtime() -> void:
	var resource := Resource.new()
	resource.set_script(load("res://scripts/kotlin_resource_lifecycle.kt"))
	var name := &"exactIntegerKeyMap"
	var storage := false
	for info in resource.get_property_list():
		if info.name == name:
			storage = (info.hint_string == "godot_kotlin:nullable_int64_key_map"
				and (int(info.usage) & (PROPERTY_USAGE_STORAGE | PROPERTY_USAGE_EDITOR)) == PROPERTY_USAGE_STORAGE)
	var adjacent := 9007199254740992
	var low := -9223372036854775807 - 1
	var high := 9223372036854775807
	var values := {adjacent: high, adjacent + 1: low, low: null, high: adjacent + 1}
	var default_ok: bool = resource.get(name) == {adjacent: adjacent + 1, 0: null}
	resource.set(name, values)
	var edited: Variant = resource.get(name)
	var exact: bool = (edited is Dictionary and edited == values and edited.get_typed_key_builtin() == TYPE_INT
		and edited.get_typed_value_builtin() == TYPE_NIL)
	print("EXTENSION_EXACT_INT64_KEY_MAP storage_only=", storage, " defaults=", default_ok, " exact=", exact)
	_check(storage and default_ok and exact, "opt-in Inspector field changed the runtime Int64 map storage contract")

func _exact_nonnull_int64_key_map_runtime() -> void:
	var resource := Resource.new()
	resource.set_script(load("res://scripts/kotlin_resource_lifecycle.kt"))
	var low := -9223372036854775807 - 1
	var high := 9223372036854775807
	var adjacent := 9007199254740992
	var values := {adjacent: high, adjacent + 1: low, low: -7}
	var names := [&"exactNonnullIntegerKeyMap", &"exactNonnullEnumKeyMap"]
	var defaults := [{adjacent: adjacent + 1, 0: -1}, {0: ERR_BUSY}]
	for index in names.size():
		var name: StringName = names[index]
		var metadata := resource.get_property_list().filter(func(item): return item.name == name)
		var storage: bool = (metadata.size() == 1
			and metadata[0].hint_string == "godot_kotlin:nonnull_int64_key_map"
			and (int(metadata[0].usage) & (PROPERTY_USAGE_STORAGE | PROPERTY_USAGE_EDITOR)) == PROPERTY_USAGE_STORAGE)
		var initial: Variant = resource.get(name)
		var default_ok: bool = initial == defaults[index] and resource.get_script().get_property_default_value(name) == initial
		resource.set(name, values)
		var edited: Variant = resource.get(name)
		var typed: bool = (edited is Dictionary and edited == values
			and edited.get_typed_key_builtin() == TYPE_INT and edited.get_typed_value_builtin() == TYPE_INT)
		var refused := true
		for invalid in [{1: 2, 3: null}, {1: 2, "3": 4}, {1: 2, 3: 4.5}]:
			resource.set(name, invalid)
			refused = refused and resource.get(name) == values
		resource.set(name, {})
		var empty: Variant = resource.get(name)
		var cleared: bool = empty.is_empty() and empty.get_typed_key_builtin() == TYPE_INT and empty.get_typed_value_builtin() == TYPE_INT
		_check(storage and default_ok and typed and refused and cleared, "strict integer map property " + str(name))
	var returned: Variant = resource.call("kotlin_echo_nonnull_int64_key_map", values)
	var method: bool = (returned is Dictionary and returned == values
		and returned.get_typed_key_builtin() == TYPE_INT and returned.get_typed_value_builtin() == TYPE_INT)
	print("EXTENSION_EXACT_NONNULL_INT64_KEY_MAP properties=2 method=", method)
	_check(method, "strict integer map method changed or erased the dictionary")

func _exact_nonnull_lists_and_string_maps_runtime() -> void:
	var resource := Resource.new()
	resource.set_script(load("res://scripts/kotlin_resource_lifecycle.kt"))
	var high := 9223372036854775807
	var low := -9223372036854775807 - 1
	var cases := [
		[&"exactNonnullIntegerList", [high, low], [1, null], []],
		[&"exactNonnullEnumList", [high, low], [1, 2.5], []],
		[&"exactNonnullIntegerStringMap", {"": high, "猫": low}, {"valid": 3, "invalid": null}, {}],
		[&"exactNonnullEnumStringMap", {"": high, "猫": low}, {"valid": 3, 4: 5}, {}],
	]
	var passed := true
	for shape in cases:
		var name: StringName = shape[0]
		resource.set(name, shape[1])
		var stored: Variant = resource.get(name)
		var typed: bool = (stored.get_typed_builtin() == TYPE_INT if stored is Array else
			stored is Dictionary and stored.get_typed_key_builtin() == TYPE_STRING and stored.get_typed_value_builtin() == TYPE_INT)
		resource.set(name, shape[2])
		var refused: bool = resource.get(name) == stored
		resource.set(name, shape[3])
		var cleared: bool = resource.get(name) == shape[3]
		passed = passed and typed and stored == shape[1] and refused and cleared
	_check(passed, "strict list and string-key dictionary export storage or atomic refusal")
	print("EXTENSION_EXACT_NONNULL_CONTAINERS properties=4 strict=", passed)

func _exact_int64_rows_export_runtime() -> void:
	var resource := Resource.new()
	resource.set_script(load("res://scripts/kotlin_resource_lifecycle.kt"))
	var name := &"exactIntegerRows"
	var storage := false
	for info in resource.get_property_list():
		if info.name == name:
			storage = (info.hint_string == "godot_kotlin:nullable_int64_rows"
				and (int(info.usage) & (PROPERTY_USAGE_STORAGE | PROPERTY_USAGE_EDITOR)) == PROPERTY_USAGE_STORAGE)
	var adjacent := 9007199254740992
	var low := -9223372036854775807 - 1
	var high := 9223372036854775807
	var values := [[adjacent, adjacent + 1], [], [null, low, high]]
	var default_ok: bool = resource.get(name) == [[adjacent, null], [], [null]]
	resource.set(name, values)
	var edited: Variant = resource.get(name)
	var exact: bool = (edited is Array and edited == values and edited.get_typed_builtin() == TYPE_ARRAY
		and edited[0].get_typed_builtin() == TYPE_NIL and typeof(edited[2][0]) == TYPE_NIL)
	print("EXTENSION_EXACT_INT64_ROWS storage_only=", storage, " defaults=", default_ok, " exact=", exact)
	_check(storage and default_ok and exact, "opt-in Inspector field changed runtime Int64 row storage")

func _exact_int64_enum_export_runtime() -> void:
	var resource := Resource.new()
	resource.set_script(load("res://scripts/kotlin_resource_lifecycle.kt"))
	var mask := ImageFormatLoader.FLAG_CONVERT_COLORS | ImageFormatLoader.FLAG_FORCE_LINEAR
	var low := -9223372036854775807 - 1
	var high := 9223372036854775807
	var marked := 0
	for info in resource.get_property_list():
		if info.name in [&"exactEnumList", &"exactFlagList"] and info.hint_string == "godot_kotlin:nullable_int64_list" \
				and (int(info.usage) & (PROPERTY_USAGE_STORAGE | PROPERTY_USAGE_EDITOR)) == PROPERTY_USAGE_STORAGE:
			marked += 1
	var storage := marked == 2
	var defaults: bool = resource.get("exactEnumList") == [null, ERR_BUSY] and resource.get("exactFlagList") == [mask, null]
	resource.set("exactEnumList", [ERR_UNAVAILABLE, null, high])
	resource.set("exactFlagList", [low, null, mask])
	var typed: bool = resource.call("kotlin_exact_enum_lists") == "%d,null,%d;%d,null,%d" % [ERR_UNAVAILABLE, high, low, mask]
	var exact: bool = resource.get("exactEnumList") == [ERR_UNAVAILABLE, null, high] \
		and resource.get("exactFlagList") == [low, null, mask]
	print("EXTENSION_EXACT_INT64_ENUM_LISTS storage_only=", storage, " defaults=", defaults, " exact=", exact, " typed=", typed)
	_check(storage and defaults and exact and typed, "opt-in Inspector changed generated enum list type or exact storage")

func _exact_int64_enum_map_export_runtime() -> void:
	var resource := Resource.new()
	resource.set_script(load("res://scripts/kotlin_resource_lifecycle.kt"))
	var mask := ImageFormatLoader.FLAG_CONVERT_COLORS | ImageFormatLoader.FLAG_FORCE_LINEAR
	var low := -9223372036854775807 - 1
	var high := 9223372036854775807
	var special := "行🎮:,\"\\\nsecond"
	var marked := 0
	for info in resource.get_property_list():
		if info.name in [&"exactEnumMap", &"exactFlagMap"] and info.hint_string == "godot_kotlin:nullable_int64_string_map" \
				and (int(info.usage) & (PROPERTY_USAGE_STORAGE | PROPERTY_USAGE_EDITOR)) == PROPERTY_USAGE_STORAGE:
			marked += 1
	var storage := marked == 2
	var defaults: bool = (resource.get("exactEnumMap") == {"known": ERR_BUSY, "unset": null}
		and resource.get("exactFlagMap") == {"known": mask, "unset": null})
	var errors := {"known": ERR_UNAVAILABLE, special: high, "": null}
	var flags := {"known": mask, special: low, "": null}
	resource.set("exactEnumMap", errors)
	resource.set("exactFlagMap", flags)
	var typed: bool = resource.call("kotlin_exact_enum_maps", special) == "%d,%d;%d,%d" % [ERR_UNAVAILABLE, high, mask, low]
	var exact: bool = resource.get("exactEnumMap") == errors and resource.get("exactFlagMap") == flags
	resource.set("exactEnumMap", {"known": ERR_UNAVAILABLE, "bad": 1.25})
	resource.set("exactFlagMap", {"known": mask, "bad": false})
	var refused: bool = resource.get("exactEnumMap") == errors and resource.get("exactFlagMap") == flags
	print("EXTENSION_EXACT_INT64_ENUM_MAPS storage_only=", storage, " defaults=", defaults, " exact=", exact,
		" typed=", typed, " refused=", refused)
	_check(storage and defaults and exact and typed and refused, "opt-in Inspector changed generated enum map type or exact storage")

func _nullable_value_rows_export_runtime() -> void:
	var resource := Resource.new()
	resource.set_script(load("res://scripts/kotlin_resource_lifecycle.kt"))
	var defaults: bool = resource.get("editableBooleanRows") == [[true, null, false], []] and resource.get("editableStringRows") == [["行🎮", null, ""], []]
	var storage := true
	for name in [&"editableBooleanRows", &"editableStringRows"]:
		var found := false
		for info in resource.get_property_list():
			if info.name == name:
				found = info.hint_string == "godot_kotlin:nullable_" + ("boolean" if name == &"editableBooleanRows" else "string") + "_rows" and (int(info.usage) & (PROPERTY_USAGE_STORAGE | PROPERTY_USAGE_EDITOR)) == PROPERTY_USAGE_STORAGE
		storage = storage and found
	var booleans := [[false, null, true], [], [null]]
	var strings := [["猫,🎮", "quote\"\nnext", null, ""], [], ["\\unicode", "\\u0000"]]
	resource.set("editableBooleanRows", booleans)
	resource.set("editableStringRows", strings)
	var exact: bool = resource.get("editableBooleanRows") == booleans and resource.get("editableStringRows") == strings
	var methods: bool = resource.call("kotlin_nullable_boolean_rows", booleans) == [[null], [], booleans[0]] and resource.call("kotlin_nullable_string_rows", strings) == [strings[2], [], strings[0]]
	var snapshot: Variant = resource.get("editableStringRows")
	snapshot[0][0] = "changed"
	var detached: bool = resource.get("editableStringRows") == strings
	resource.set("editableBooleanRows", [[true], [1]])
	resource.set("editableStringRows", [["ok"], [true]])
	var refused: bool = resource.get("editableBooleanRows") == booleans and resource.get("editableStringRows") == strings
	print("EXTENSION_NULLABLE_VALUE_ROWS storage_only=", storage, " defaults=", defaults, " exact=", exact, " methods=", methods, " detached=", detached, " refused=", refused)
	_check(storage and defaults and exact and methods and detached and refused, "nullable scalar rows opt-in changed native contract")

func _exact_int64_enum_rows_export_runtime() -> void:
	var resource := Resource.new()
	resource.set_script(load("res://scripts/kotlin_resource_lifecycle.kt"))
	var mask := ImageFormatLoader.FLAG_CONVERT_COLORS | ImageFormatLoader.FLAG_FORCE_LINEAR
	var low := -9223372036854775807 - 1
	var high := 9223372036854775807
	var adjacent := 9007199254740992
	var storage := true
	for name in [&"exactEnumRows", &"exactFlagRows"]:
		var found := false
		for info in resource.get_property_list():
			if info.name == name:
				found = (info.hint_string == "godot_kotlin:nullable_int64_rows"
					and (int(info.usage) & (PROPERTY_USAGE_STORAGE | PROPERTY_USAGE_EDITOR)) == PROPERTY_USAGE_STORAGE)
		storage = storage and found
	var defaults: bool = (resource.get("exactEnumRows") == [[ERR_BUSY, null], [], [null]]
		and resource.get("exactFlagRows") == [[mask, null], [], [null]]
		and resource.get("emptyEnumRows") == [] and resource.property_get_revert("emptyEnumRows") == [])
	var errors := [[ERR_UNAVAILABLE, high], [], [null, low, adjacent + 1]]
	var flags := [[mask, low], [], [null, high, adjacent]]
	resource.set("exactEnumRows", errors)
	resource.set("exactFlagRows", flags)
	var edited: Variant = resource.get("exactEnumRows")
	var exact: bool = (edited is Array and edited == errors and edited.get_typed_builtin() == TYPE_ARRAY
		and edited[0].get_typed_builtin() == TYPE_NIL and resource.get("exactFlagRows") == flags)
	var typed: bool = resource.call("kotlin_exact_enum_rows") == "%d,%d;%d,%d" % [ERR_UNAVAILABLE, high, mask, low]
	var echoed: Variant = resource.call("kotlin_echo_enum_rows", errors)
	var methods: bool = echoed == errors and resource.call("kotlin_echo_flag_rows", flags) == flags
	if echoed is Array:
		echoed[0][0] = 0
	var revert: Variant = resource.property_get_revert("exactEnumRows")
	if revert is Array:
		revert[0][0] = 0
	var detached: bool = (resource.get("exactEnumRows") == errors
		and resource.property_get_revert("exactEnumRows") == [[ERR_BUSY, null], [], [null]])
	for bad in [[[ERR_BUSY], [false]], [null], [[1.0]], [["1"]], [[[1]]]]:
		resource.set("exactEnumRows", bad)
		resource.set("exactFlagRows", bad)
	var huge := []
	huge.resize(257)
	huge.fill([])
	resource.set("exactEnumRows", huge)
	var refused: bool = resource.get("exactEnumRows") == errors and resource.get("exactFlagRows") == flags
	print("EXTENSION_EXACT_INT64_ENUM_ROWS storage_only=", storage, " defaults=", defaults, " exact=", exact, " typed=", typed,
		" methods=", methods, " detached=", detached, " refused=", refused)
	_check(storage and defaults and exact and typed and methods and detached and refused, "nested generated enum row contract failed")

func _nonnull_enum_rows_export_runtime() -> void:
	var resource := Resource.new()
	resource.set_script(load("res://scripts/kotlin_resource_lifecycle.kt"))
	var name := &"editableNonnullEnumRows"
	var high := 9223372036854775807
	var low := -9223372036854775807 - 1
	var storage := false
	for info in resource.get_property_list():
		if info.name == name:
			storage = (info.hint_string == "godot_kotlin:nonnull_int64_rows"
				and (int(info.usage) & (PROPERTY_USAGE_STORAGE | PROPERTY_USAGE_EDITOR)) == PROPERTY_USAGE_STORAGE)
	var initial: Array = resource.property_get_revert(name)
	var empty: Array = resource.property_get_revert("emptyNonnullEnumRows")
	var defaults: bool = (initial == [[ERR_BUSY], []] and initial.get_typed_builtin() == TYPE_ARRAY
		and initial.all(func(row): return row.get_typed_builtin() == TYPE_INT)
		and empty.is_empty() and empty.get_typed_builtin() == TYPE_ARRAY)
	var shared := [ERR_UNAVAILABLE, high]
	var input := [shared, shared, [low]]
	var expected := [[ERR_UNAVAILABLE, high], [ERR_UNAVAILABLE, high], [low]]
	var echoed: Array = resource.call("kotlin_echo_nonnull_enum_rows", input)
	var methods: bool = (echoed == [[low], expected[0], expected[1]] and echoed.get_typed_builtin() == TYPE_ARRAY
		and echoed.all(func(row): return row.get_typed_builtin() == TYPE_INT))
	echoed[1][1] = 7
	resource.set(name, input)
	shared[1] = 0
	var stored: Array = resource.get(name)
	var exact: bool = (stored == expected and stored.get_typed_builtin() == TYPE_ARRAY
		and stored.all(func(row): return row.get_typed_builtin() == TYPE_INT))
	stored[0][1] = 42
	var detached: bool = echoed[2][1] == high and stored[1][1] == high and resource.get(name) == expected
	var before := _invalid_argument_count()
	var refused: bool = (resource.callv("kotlin_echo_nonnull_enum_rows", [[[null]]]) == null
		and _invalid_argument_count() == before + 1)
	var oversized := []
	oversized.resize(257)
	oversized.fill([ERR_BUSY])
	for bad in [[[null]], [[true]], [[1.0]], [null], oversized]:
		resource.set(name, bad)
		refused = refused and resource.get(name) == expected
	var path := "user://p5-293-nonnull-enum-rows-%d.tres" % OS.get_process_id()
	var saved := ResourceSaver.save(resource, path) == OK
	var loaded := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE) if saved else null
	var persisted: bool = (loaded != null and loaded.get(name) == expected
		and loaded.get(name).all(func(row): return row.get_typed_builtin() == TYPE_INT))
	var cleaned := saved and DirAccess.remove_absolute(path) == OK
	print("EXTENSION_NONNULL_ENUM_ROWS storage_only=", storage, " defaults=", defaults, " exact=", exact,
		" methods=", methods, " detached=", detached, " refused=", refused, " persisted=", persisted, " cleaned=", cleaned)
	_check(storage and defaults and exact and methods and detached and refused and persisted and cleaned,
		"nonnullable generated enum rows lost type, method data, detached storage or persistence")

func _generated_enum_and_flag_rows_runtime() -> void:
	var resource := Resource.new()
	resource.set_script(load("res://scripts/kotlin_resource_lifecycle.kt"))
	var flags := &"flagKeyedLongs"
	var enum_rows := &"errorKeyedLongRows"
	var flag_rows := &"flagKeyedErrorRows"
	var mask := ImageFormatLoader.FLAG_CONVERT_COLORS | ImageFormatLoader.FLAG_FORCE_LINEAR
	var adjacent := 9007199254740992
	var low := -9223372036854775807 - 1
	var high := 9223372036854775807
	var defaults := {flags: {mask: adjacent + 1}, enum_rows: {ERR_BUSY: [-17, high], OK: []},
		flag_rows: {mask: [ERR_BUSY, null], ImageFormatLoader.FLAG_CONVERT_COLORS: []}}
	var values := {flags: {adjacent: high, adjacent + 1: null},
		enum_rows: {adjacent: [low, high], adjacent + 1: [adjacent + 1], high: []},
		flag_rows: {low: [null, high, low], adjacent: [], adjacent + 1: [adjacent + 1, null]}}
	var initial := true
	var exact := true
	for name in defaults:
		initial = initial and resource.get(name) == defaults[name] \
			and resource.property_get_revert(name) == defaults[name]
		resource.set(name, values[name])
		var stored: Dictionary = resource.get(name)
		var inner := TYPE_INT if name == enum_rows else TYPE_NIL
		exact = exact and stored == values[name] and stored.get_typed_key_builtin() == TYPE_INT
		if name != flags:
			exact = exact and stored.get_typed_value_builtin() == TYPE_ARRAY \
				and stored.values().all(func(row): return row.get_typed_builtin() == inner)
	var methods: bool = resource.call("kotlin_echo_flag_keys", values[flags]) == values[flags] \
		and resource.call("kotlin_echo_enum_keyed_rows", values[enum_rows]) == values[enum_rows] \
		and resource.call("kotlin_echo_flag_keyed_rows", values[flag_rows]) == values[flag_rows]
	var detached: Dictionary = resource.get(enum_rows)
	detached[adjacent][0] = 0
	var independent: bool = resource.get(enum_rows) == values[enum_rows]
	var oversized := []
	oversized.resize(257)
	oversized.fill(ERR_BUSY)
	for bad in [{true: []}, {0: null}, {0: [[1]]}, {0: oversized}]:
		resource.set(enum_rows, bad)
		resource.set(flag_rows, bad)
	resource.set(enum_rows, {0: [null]})
	resource.set(flag_rows, {0: [1.5]})
	resource.set(flags, {"bad": 0})
	var refused: bool = values.keys().all(func(name): return resource.get(name) == values[name])
	var path := "user://enum-flag-key-rows-%d.tres" % OS.get_process_id()
	var saved := ResourceSaver.save(resource, path) == OK
	var loaded := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE) if saved else null
	var persisted := loaded != null and values.keys().all(func(name): return loaded.get(name) == values[name])
	var cleaned := saved and DirAccess.remove_absolute(path) == OK
	print("EXTENSION_GENERATED_KEY_ROWS defaults=", initial, " exact=", exact, " methods=", methods,
		" detached=", independent, " refused=", refused, " persisted=", persisted, " cleaned=", cleaned)
	_check(initial and exact and methods and independent and refused and persisted and cleaned,
		"generated enum or bitfield key rows lost values, types, bounds or persistence")

func _generated_enum_keys_runtime() -> void:
	var resource := Resource.new()
	resource.set_script(load("res://scripts/kotlin_resource_lifecycle.kt"))
	var fixed_name := &"errorKeyedLongs"
	var optional_name := &"errorKeyedOptionalLongs"
	var errors_name := &"errorKeyedErrors"
	var flags_name := &"errorKeyedFlags"
	var mask := ImageFormatLoader.FLAG_CONVERT_COLORS
	var initial_flags := {ERR_UNAVAILABLE: null, ERR_BUSY: mask}
	var high := 9223372036854775807
	var adjacent := 9007199254740992
	var initial := {ERR_BUSY: adjacent + 1}
	var initial_optional := {ERR_UNAVAILABLE: null, ERR_BUSY: -1}
	var fixed: Dictionary = resource.get(fixed_name)
	var optional: Dictionary = resource.get(optional_name)
	var defaults: bool = fixed == initial and optional == initial_optional \
		and resource.property_get_revert(fixed_name) == initial and resource.property_get_revert(optional_name) == initial_optional \
		and fixed.get_typed_key_builtin() == TYPE_INT and fixed.get_typed_value_builtin() == TYPE_INT \
		and optional.get_typed_key_builtin() == TYPE_INT and not optional.is_typed_value() \
		and resource.property_get_revert(errors_name) == {ERR_BUSY: ERR_UNAVAILABLE} \
		and resource.property_get_revert(flags_name) == initial_flags
	var values := {ERR_BUSY: 3, adjacent: high, adjacent + 1: -high}
	var optional_values := {ERR_UNAVAILABLE: null, adjacent: -high, adjacent + 1: high}
	resource.set(fixed_name, values)
	resource.set(optional_name, optional_values)
	resource.set(errors_name, values)
	resource.set(flags_name, optional_values)
	var exact: bool = resource.get(fixed_name) == values and resource.get(optional_name) == optional_values \
		and resource.call("kotlin_read_error_keys", adjacent) == "%d;%d" % [high, -high] \
		and resource.get(errors_name) == values and resource.get(flags_name) == optional_values \
		and resource.call("kotlin_read_error_keyed_values", adjacent + 1) == "%d;%d" % [-high, high]
	var methods: bool = resource.call("kotlin_echo_error_keys", values) == values \
		and resource.call("kotlin_echo_optional_error_keys", optional_values) == optional_values \
		and resource.call("kotlin_echo_error_keyed_flags", optional_values) == optional_values
	fixed.clear()
	optional.clear()
	for bad in [{ERR_BUSY: null}, {"bad": high}, {ERR_BUSY: 2.5}]:
		resource.set(fixed_name, bad)
		resource.set(errors_name, bad)
	for bad in [{"bad": null}, {ERR_BUSY: 2.5}]:
		resource.set(optional_name, bad)
		resource.set(flags_name, bad)
	var refused: bool = resource.get(fixed_name) == values and resource.get(optional_name) == optional_values \
		and resource.get(errors_name) == values and resource.get(flags_name) == optional_values
	var path := "user://generated-enum-keys-%d.tres" % OS.get_process_id()
	var saved := ResourceSaver.save(resource, path) == OK
	var loaded := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE) if saved else null
	var persisted: bool = loaded != null and loaded.get(fixed_name) == values and loaded.get(optional_name) == optional_values \
		and loaded.get(errors_name) == values and loaded.get(flags_name) == optional_values
	var cleaned := saved and DirAccess.remove_absolute(path) == OK
	print("EXTENSION_GENERATED_ENUM_KEYS defaults=", defaults, " exact=", exact, " methods=", methods,
		" refused=", refused, " persisted=", persisted, " cleaned=", cleaned)
	_check(defaults and exact and methods and refused and persisted and cleaned,
		"generated enum key dictionary lost types, exact values, rejection or persistence")

func _exact_int64_enum_key_map_export_runtime() -> void:
	var resource := Resource.new()
	resource.set_script(load("res://scripts/kotlin_resource_lifecycle.kt"))
	var mask := ImageFormatLoader.FLAG_CONVERT_COLORS | ImageFormatLoader.FLAG_FORCE_LINEAR
	var low := -9223372036854775807 - 1
	var high := 9223372036854775807
	var adjacent := 9007199254740992
	var marked := 0
	for info in resource.get_property_list():
		if info.name in [&"exactEnumKeyMap", &"exactFlagKeyMap"] and info.hint_string == "godot_kotlin:nullable_int64_key_map" \
				and (int(info.usage) & (PROPERTY_USAGE_STORAGE | PROPERTY_USAGE_EDITOR)) == PROPERTY_USAGE_STORAGE:
			marked += 1
	var storage := marked == 2
	var defaults: bool = (resource.get("exactEnumKeyMap") == {0: ERR_BUSY, adjacent: null}
		and resource.get("exactFlagKeyMap") == {0: mask, adjacent: null})
	var errors := {0: ERR_UNAVAILABLE, adjacent: high, adjacent + 1: low, low: null, high: adjacent + 1}
	var flags := {0: mask, adjacent: low, adjacent + 1: high, low: null, high: adjacent}
	resource.set("exactEnumKeyMap", errors)
	resource.set("exactFlagKeyMap", flags)
	var typed: bool = resource.call("kotlin_exact_enum_key_maps", adjacent) == "%d,%d;%d,%d" % [ERR_UNAVAILABLE, high, mask, low]
	var exact: bool = resource.get("exactEnumKeyMap") == errors and resource.get("exactFlagKeyMap") == flags
	resource.set("exactEnumKeyMap", {0: ERR_UNAVAILABLE, "bad": high})
	resource.set("exactFlagKeyMap", {0: mask, adjacent: false})
	var refused: bool = resource.get("exactEnumKeyMap") == errors and resource.get("exactFlagKeyMap") == flags
	print("EXTENSION_EXACT_INT64_ENUM_KEY_MAPS storage_only=", storage, " defaults=", defaults, " exact=", exact,
		" typed=", typed, " refused=", refused)
	_check(storage and defaults and exact and typed and refused, "opt-in Inspector changed generated enum key map type or exact storage")

func _nullable_integer_collections() -> void:
	var resource := Resource.new()
	resource.set_script(load("res://scripts/kotlin_resource_lifecycle.kt"))
	var expected_list: Array[Variant] = [null, -13, 0]
	var expected_names: Dictionary[String, Variant] = {"missing": null, "value": -13}
	var expected_indices: Dictionary[int, Variant] = {}
	var initial_list: Array = resource.get("optionalLongs")
	var initial_names: Dictionary = resource.get("optionalNamedLongs")
	var initial_indices: Dictionary = resource.get("optionalIndexedLongs")
	var defaults: bool = initial_list == expected_list and not initial_list.is_typed() \
		and initial_names == expected_names and initial_names.get_typed_key_builtin() == TYPE_STRING \
		and not initial_names.is_typed_value() and initial_indices == expected_indices \
		and initial_indices.get_typed_key_builtin() == TYPE_INT and not initial_indices.is_typed_value()
	var revert: Dictionary = resource.property_get_revert("optionalNamedLongs")
	var reverted: bool = revert == expected_names and resource.property_get_revert("optionalLongs") == expected_list \
		and resource.property_get_revert("optionalIndexedLongs") == expected_indices
	revert.clear()
	initial_list.clear()
	initial_names.clear()
	var detached: bool = resource.get("optionalLongs") == expected_list and resource.get("optionalNamedLongs") == expected_names \
		and resource.property_get_revert("optionalNamedLongs") == expected_names
	var low := -9223372036854775807 - 1
	var high := 9223372036854775807
	var values: Array[Variant] = [null, low, high, null]
	var names: Dictionary[String, Variant] = {"missing": null, "min": low, "max": high}
	var indices: Dictionary[int, Variant] = {low: null, high: low, 0: high}
	resource.set("optionalLongs", values)
	resource.set("optionalNamedLongs", names)
	resource.set("optionalIndexedLongs", indices)
	var indexed_answer: Variant = resource.call("kotlin_nullable_long_indices", resource.get("optionalIndexedLongs"))
	var methods: bool = resource.call("kotlin_nullable_longs", resource.get("optionalLongs")) == [null, high, low, null] \
		and resource.call("kotlin_nullable_long_names", resource.get("optionalNamedLongs")) == names \
		and indexed_answer == indices and indexed_answer.get_typed_key_builtin() == TYPE_INT and not indexed_answer.is_typed_value()
	var target := Resource.new()
	var target_id := target.get_instance_id()
	var before := _invalid_argument_count()
	var wrong_list: Variant = resource.callv("kotlin_nullable_longs", [[low, null, false]])
	var wrong_named: Variant = resource.callv("kotlin_nullable_long_names", [{"missing": null, 1: high}])
	var wrong_indexed: Variant = resource.callv("kotlin_nullable_long_indices", [{low: null, high: target}])
	resource.set("optionalLongs", [low, null, false])
	resource.set("optionalNamedLongs", {"missing": null, 1: high})
	resource.set("optionalIndexedLongs", {low: null, high: target})
	var rejected: bool = wrong_list == null and wrong_named == null and wrong_indexed == null \
		and _invalid_argument_count() == before + 3 and resource.get("optionalLongs") == values \
		and resource.get("optionalNamedLongs") == names and resource.get("optionalIndexedLongs") == indices
	target = null
	var released := not is_instance_id_valid(target_id)
	var path := "user://p5-250-nullable-long-collections-%d.tres" % OS.get_process_id()
	var saved := ResourceSaver.save(resource, path) == OK
	var restored := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE) if saved else null
	var persisted: bool = restored != null and restored.get("optionalLongs") == values \
		and restored.get("optionalNamedLongs") == names and restored.get("optionalIndexedLongs") == indices
	var cleaned := DirAccess.remove_absolute(path) == OK
	print("EXTENSION_NULLABLE_LONG_COLLECTIONS defaults=", defaults and reverted, " detached=", detached, " methods=", methods,
		" rejected=", rejected, " released=", released, " persisted=", persisted, " cleaned=", cleaned)
	_check(defaults and reverted and detached and methods and rejected and released and persisted and cleaned,
		"nullable Long collection methods or exports lost exact integers, NIL or atomic writes")

func _nullable_double_collections() -> void:
	var resource := Resource.new()
	resource.set_script(load("res://scripts/kotlin_resource_lifecycle.kt"))
	var expected_list: Array[Variant] = [null, -1.25, 2.5e-4]
	var expected_names: Dictionary[String, Variant] = {"unset": null, "half": 0.5}
	var initial_list: Array = resource.get("optionalDoubles")
	var initial_names: Dictionary = resource.get("optionalNamedDoubles")
	var initial_empty: Dictionary = resource.get("optionalEmptyDoubles")
	var revert: Dictionary = resource.property_get_revert("optionalNamedDoubles")
	var defaults: bool = initial_list == expected_list and not initial_list.is_typed() \
		and initial_names == expected_names and initial_names.get_typed_key_builtin() == TYPE_STRING \
		and not initial_names.is_typed_value() and initial_empty.is_empty() \
		and initial_empty.get_typed_key_builtin() == TYPE_STRING and not initial_empty.is_typed_value() \
		and revert == expected_names and resource.property_get_revert("optionalDoubles") == expected_list
	initial_list.clear()
	revert.clear()
	var detached: bool = resource.get("optionalDoubles") == expected_list \
		and resource.property_get_revert("optionalNamedDoubles") == expected_names
	var precise := 1.0000000000009095
	var fractional := -1.2345678901234567
	var values: Array[Variant] = [null, precise, fractional, null]
	var names: Dictionary[String, Variant] = {"unset": null, "precise": precise, "fractional": fractional}
	resource.set("optionalDoubles", values)
	resource.set("optionalNamedDoubles", names)
	var named_answer: Variant = resource.call("kotlin_nullable_double_names", resource.get("optionalNamedDoubles"))
	var methods: bool = resource.call("kotlin_nullable_doubles", resource.get("optionalDoubles")) == [null, fractional, precise, null] \
		and named_answer == names and named_answer.get_typed_key_builtin() == TYPE_STRING and not named_answer.is_typed_value()
	var target := Resource.new()
	var target_id := target.get_instance_id()
	var before := _invalid_argument_count()
	var huge := 9007199254740993
	var wrong_list: Variant = resource.callv("kotlin_nullable_doubles", [[null, precise, huge]])
	var wrong_names: Variant = resource.callv("kotlin_nullable_double_names", [{"unset": null, "wrong": target}])
	resource.set("optionalDoubles", [null, precise, huge])
	resource.set("optionalNamedDoubles", {"unset": null, "wrong": target})
	resource.set("optionalNamedDoubles", {"unset": null, 1: precise})
	var rejected: bool = wrong_list == null and wrong_names == null and _invalid_argument_count() == before + 2 \
		and resource.get("optionalDoubles") == values and resource.get("optionalNamedDoubles") == names
	target = null
	var released := not is_instance_id_valid(target_id)
	var path := "user://p5-251-nullable-double-collections-%d.tres" % OS.get_process_id()
	var saved := ResourceSaver.save(resource, path) == OK
	var restored := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE) if saved else null
	var persisted: bool = restored != null and restored.get("optionalDoubles") == values \
		and restored.get("optionalNamedDoubles") == names
	var cleaned := DirAccess.remove_absolute(path) == OK
	print("EXTENSION_NULLABLE_DOUBLE_COLLECTIONS defaults=", defaults, " detached=", detached, " methods=", methods,
		" rejected=", rejected, " released=", released, " persisted=", persisted, " cleaned=", cleaned)
	_check(defaults and detached and methods and rejected and released and persisted and cleaned,
		"nullable Double collection lost exact FLOAT values, NIL or strict writes")

func _int_key_nullable_double_collections() -> void:
	var resource := Resource.new()
	resource.set_script(load("res://scripts/kotlin_resource_lifecycle.kt"))
	var expected: Dictionary[int, Variant] = {-7: null, 0: 1.25e-3}
	var seeded: Dictionary = resource.get("optionalIndexedDoubles")
	var empty: Dictionary = resource.get("optionalEmptyIndexedDoubles")
	var revert: Dictionary = resource.property_get_revert("optionalIndexedDoubles")
	var defaults := seeded == expected and seeded.has(-7) and empty.is_empty() and revert == expected
	for item in [seeded, empty, revert, resource.property_get_revert("optionalEmptyIndexedDoubles")]:
		defaults = defaults and item.get_typed_key_builtin() == TYPE_INT and not item.is_typed_value()
	seeded.clear()
	revert.erase(-7)
	var detached: bool = resource.get("optionalIndexedDoubles") == expected \
		and resource.property_get_revert("optionalIndexedDoubles") == expected
	var low := -9223372036854775807 - 1
	var high := 9223372036854775807
	var precise := 1.0000000000009095
	var fractional := -1.2345678901234567
	var values: Dictionary[int, Variant] = {low: null, high: precise, 0: fractional}
	resource.set("optionalIndexedDoubles", values)
	resource.set("optionalEmptyIndexedDoubles", values)
	var answer: Variant = resource.call("kotlin_nullable_double_indices", resource.get("optionalIndexedDoubles"))
	var empty_answer: Variant = resource.call("kotlin_nullable_double_indices", {})
	var methods: bool = answer == values and answer.get_typed_key_builtin() == TYPE_INT and not answer.is_typed_value() \
		and empty_answer.is_empty() and empty_answer.get_typed_key_builtin() == TYPE_INT and not empty_answer.is_typed_value()
	var target := Resource.new()
	var target_id := target.get_instance_id()
	var before := _invalid_argument_count()
	var huge := 9007199254740993
	var wrong: Variant = resource.callv("kotlin_nullable_double_indices", [{low: null, high: huge}])
	resource.set("optionalIndexedDoubles", {low: null, high: huge})
	resource.set("optionalIndexedDoubles", {low: null, 1.5: precise})
	resource.set("optionalIndexedDoubles", {low: null, high: target})
	var rejected: bool = wrong == null and _invalid_argument_count() == before + 1 \
		and resource.get("optionalIndexedDoubles") == values
	target = null
	var released := not is_instance_id_valid(target_id)
	var path := "user://p5-252-int-key-double-%d.tres" % OS.get_process_id()
	var saved := ResourceSaver.save(resource, path) == OK
	var restored := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE) if saved else null
	var persisted: bool = restored != null and restored.get("optionalIndexedDoubles") == values \
		and restored.get("optionalEmptyIndexedDoubles") == values and restored.property_get_revert("optionalIndexedDoubles") == expected
	var cleaned := DirAccess.remove_absolute(path) == OK
	print("EXTENSION_INT_KEY_NULLABLE_DOUBLE_MAP defaults=", defaults, " detached=", detached, " methods=", methods,
		" rejected=", rejected, " released=", released, " persisted=", persisted, " cleaned=", cleaned)
	_check(defaults and detached and methods and rejected and released and persisted and cleaned,
		"nullable Double dictionary lost exact key/value types, NIL or atomic writes")

func _nullable_boolean_collections() -> void:
	var resource := Resource.new()
	resource.set_script(load("res://scripts/kotlin_resource_lifecycle.kt"))
	var expected_list: Array[Variant] = [null, false, true]
	var expected_names: Dictionary[String, Variant] = {"unset": null, "off": false}
	var initial_list: Array = resource.get("optionalBooleans")
	var initial_names: Dictionary = resource.get("optionalNamedBooleans")
	var initial_indices: Dictionary = resource.get("optionalIndexedBooleans")
	var revert: Dictionary = resource.property_get_revert("optionalNamedBooleans")
	var defaults: bool = initial_list == expected_list and not initial_list.is_typed() \
		and initial_names == expected_names and initial_names.has("unset") and initial_names.get_typed_key_builtin() == TYPE_STRING \
		and not initial_names.is_typed_value() and initial_indices.is_empty() \
		and initial_indices.get_typed_key_builtin() == TYPE_INT and not initial_indices.is_typed_value() \
		and revert == expected_names and resource.property_get_revert("optionalBooleans") == expected_list
	initial_list.clear()
	revert.erase("unset")
	var detached: bool = resource.get("optionalBooleans") == expected_list \
		and resource.property_get_revert("optionalNamedBooleans") == expected_names
	var low := -9223372036854775807 - 1
	var high := 9223372036854775807
	var values: Array[Variant] = [null, false, true, null]
	var names: Dictionary[String, Variant] = {"unset": null, "off": false, "on": true}
	var indices: Dictionary[int, Variant] = {low: null, high: false, 0: true}
	resource.set("optionalBooleans", values)
	resource.set("optionalNamedBooleans", names)
	resource.set("optionalIndexedBooleans", indices)
	var named_answer: Variant = resource.call("kotlin_nullable_boolean_names", resource.get("optionalNamedBooleans"))
	var indexed_answer: Variant = resource.call("kotlin_nullable_boolean_indices", resource.get("optionalIndexedBooleans"))
	var methods: bool = resource.call("kotlin_nullable_booleans", resource.get("optionalBooleans")) == [null, true, false, null] \
		and named_answer == names and named_answer.get_typed_key_builtin() == TYPE_STRING and not named_answer.is_typed_value() \
		and indexed_answer == indices and indexed_answer.get_typed_key_builtin() == TYPE_INT and not indexed_answer.is_typed_value()
	var target := Resource.new()
	var target_id := target.get_instance_id()
	var before := _invalid_argument_count()
	var wrong_list: Variant = resource.callv("kotlin_nullable_booleans", [[null, false, 0]])
	var wrong_names: Variant = resource.callv("kotlin_nullable_boolean_names", [{"unset": null, "wrong": target}])
	var wrong_indices: Variant = resource.callv("kotlin_nullable_boolean_indices", [{low: null, 1.5: false}])
	resource.set("optionalBooleans", [null, false, 0])
	resource.set("optionalNamedBooleans", {"unset": null, "wrong": target})
	resource.set("optionalIndexedBooleans", {low: null, 1.5: false})
	var rejected: bool = wrong_list == null and wrong_names == null and wrong_indices == null \
		and _invalid_argument_count() == before + 3 and resource.get("optionalBooleans") == values \
		and resource.get("optionalNamedBooleans") == names and resource.get("optionalIndexedBooleans") == indices
	target = null
	var released := not is_instance_id_valid(target_id)
	var path := "user://p5-253-nullable-boolean-%d.tres" % OS.get_process_id()
	var saved := ResourceSaver.save(resource, path) == OK
	var restored := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE) if saved else null
	var persisted: bool = restored != null and restored.get("optionalBooleans") == values \
		and restored.get("optionalNamedBooleans") == names and restored.get("optionalIndexedBooleans") == indices
	var cleaned := DirAccess.remove_absolute(path) == OK
	print("EXTENSION_NULLABLE_BOOLEAN_COLLECTIONS defaults=", defaults, " detached=", detached, " methods=", methods,
		" rejected=", rejected, " released=", released, " persisted=", persisted, " cleaned=", cleaned)
	_check(defaults and detached and methods and rejected and released and persisted and cleaned,
		"nullable Boolean collections lost false/NIL, exact keys, atomic writes or persistence")

func _nullable_string_collections() -> void:
	var resource := Resource.new()
	resource.set_script(load("res://scripts/kotlin_resource_lifecycle.kt"))
	var text := "猫\n🎮"
	var expected_list: Array[Variant] = [null, "", text]
	var expected_names: Dictionary[String, Variant] = {"unset": null, "empty": ""}
	var initial_list: Array = resource.get("optionalStrings")
	var initial_names: Dictionary = resource.get("optionalNamedStrings")
	var initial_indices: Dictionary = resource.get("optionalIndexedStrings")
	var revert: Dictionary = resource.property_get_revert("optionalNamedStrings")
	var defaults: bool = initial_list == expected_list and not initial_list.is_typed() \
		and initial_names == expected_names and initial_names.has("unset") and not initial_names.has("missing") \
		and initial_names.get_typed_key_builtin() == TYPE_STRING and not initial_names.is_typed_value() \
		and initial_indices.is_empty() and initial_indices.get_typed_key_builtin() == TYPE_INT \
		and not initial_indices.is_typed_value() and revert == expected_names \
		and resource.property_get_revert("optionalStrings") == expected_list
	initial_list.clear()
	revert.erase("unset")
	var detached: bool = resource.get("optionalStrings") == expected_list \
		and resource.property_get_revert("optionalNamedStrings") == expected_names
	var low := -9223372036854775807 - 1
	var high := 9223372036854775807
	var values: Array[Variant] = [null, "", text, null]
	var names: Dictionary[String, Variant] = {"unset": null, "empty": "", "text": text}
	var indices: Dictionary[int, Variant] = {low: null, high: "", 0: text}
	resource.set("optionalStrings", values)
	resource.set("optionalNamedStrings", names)
	resource.set("optionalIndexedStrings", indices)
	var named_answer: Variant = resource.call("kotlin_nullable_string_names", resource.get("optionalNamedStrings"))
	var indexed_answer: Variant = resource.call("kotlin_nullable_string_indices", resource.get("optionalIndexedStrings"))
	var methods: bool = resource.call("kotlin_nullable_strings", resource.get("optionalStrings")) == [null, text, "", null] \
		and named_answer == names and named_answer.get_typed_key_builtin() == TYPE_STRING and not named_answer.is_typed_value() \
		and indexed_answer == indices and indexed_answer.get_typed_key_builtin() == TYPE_INT and not indexed_answer.is_typed_value()
	var string_name_answer: Variant = resource.call("kotlin_nullable_strings", [null, &"猫"])
	var normalized: bool = string_name_answer is Array and string_name_answer == ["猫", null] \
		and typeof(string_name_answer[0]) == TYPE_STRING
	var target := Resource.new()
	var target_id := target.get_instance_id()
	var before := _invalid_argument_count()
	var wrong_list: Variant = resource.callv("kotlin_nullable_strings", [[null, "", 0]])
	var wrong_names: Variant = resource.callv("kotlin_nullable_string_names", [{"unset": null, "wrong": target}])
	var wrong_indices: Variant = resource.callv("kotlin_nullable_string_indices", [{low: null, 1.5: ""}])
	resource.set("optionalStrings", [null, "", 0])
	resource.set("optionalNamedStrings", {"unset": null, "wrong": target})
	resource.set("optionalIndexedStrings", {low: null, 1.5: ""})
	var rejected: bool = wrong_list == null and wrong_names == null and wrong_indices == null \
		and _invalid_argument_count() == before + 3 and resource.get("optionalStrings") == values \
		and resource.get("optionalNamedStrings") == names and resource.get("optionalIndexedStrings") == indices
	target = null
	var released := not is_instance_id_valid(target_id)
	var path := "user://p5-254-nullable-string-%d.tres" % OS.get_process_id()
	var saved := ResourceSaver.save(resource, path) == OK
	var restored := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE) if saved else null
	var persisted: bool = restored != null and restored.get("optionalStrings") == values \
		and restored.get("optionalNamedStrings") == names and restored.get("optionalIndexedStrings") == indices
	var cleaned := DirAccess.remove_absolute(path) == OK
	print("EXTENSION_NULLABLE_STRING_COLLECTIONS defaults=", defaults, " detached=", detached, " methods=", methods,
		" normalized=", normalized, " rejected=", rejected, " released=", released, " persisted=", persisted, " cleaned=", cleaned)
	_check(defaults and detached and methods and normalized and rejected and released and persisted and cleaned,
		"nullable String collections lost empty/NIL, Unicode, exact keys, atomic writes or persistence")

func _nullable_string_name_collections() -> void:
	var resource := Resource.new()
	resource.set_script(load("res://scripts/kotlin_resource_lifecycle.kt"))
	var name := &"猫🎮"
	var expected_list: Array[Variant] = [null, &"", name]
	var expected_names: Dictionary[String, Variant] = {"unset": null, "empty": &""}
	var initial_list: Array = resource.get("optionalStringNames")
	var initial_names: Dictionary = resource.get("optionalNamedStringNames")
	var initial_indices: Dictionary = resource.get("optionalIndexedStringNames")
	var revert: Dictionary = resource.property_get_revert("optionalNamedStringNames")
	var defaults: bool = initial_list == expected_list and not initial_list.is_typed() and typeof(initial_list[1]) == TYPE_STRING_NAME \
		and initial_names == expected_names and initial_names.has("unset") and not initial_names.has("missing") \
		and typeof(initial_names["empty"]) == TYPE_STRING_NAME and initial_names.get_typed_key_builtin() == TYPE_STRING \
		and not initial_names.is_typed_value() and initial_indices.is_empty() and initial_indices.get_typed_key_builtin() == TYPE_INT \
		and not initial_indices.is_typed_value() and revert == expected_names and typeof(revert["empty"]) == TYPE_STRING_NAME \
		and resource.property_get_revert("optionalStringNames") == expected_list
	initial_list.clear()
	revert.erase("unset")
	var detached: bool = resource.get("optionalStringNames") == expected_list \
		and resource.property_get_revert("optionalNamedStringNames") == expected_names
	var low := -9223372036854775807 - 1
	var high := 9223372036854775807
	var values: Array[Variant] = [null, &"", name, null]
	var names: Dictionary[String, Variant] = {"unset": null, "empty": &"", "name": name}
	var indices: Dictionary[int, Variant] = {low: null, high: &"", 0: name}
	resource.set("optionalStringNames", values)
	resource.set("optionalNamedStringNames", names)
	resource.set("optionalIndexedStringNames", indices)
	var list_answer: Variant = resource.call("kotlin_nullable_string_names_list", [null, "", "猫🎮", null])
	var named_answer: Variant = resource.call("kotlin_nullable_string_name_values", resource.get("optionalNamedStringNames"))
	var indexed_answer: Variant = resource.call("kotlin_nullable_string_name_indices", resource.get("optionalIndexedStringNames"))
	var methods: bool = list_answer == [null, name, &"", null] \
		and typeof(list_answer[1]) == TYPE_STRING_NAME and typeof(list_answer[2]) == TYPE_STRING_NAME \
		and named_answer == names and named_answer.get_typed_key_builtin() == TYPE_STRING and not named_answer.is_typed_value() \
		and typeof(named_answer["empty"]) == TYPE_STRING_NAME \
		and indexed_answer == indices and indexed_answer.get_typed_key_builtin() == TYPE_INT and not indexed_answer.is_typed_value() \
		and typeof(indexed_answer[high]) == TYPE_STRING_NAME
	var target := Resource.new()
	var target_id := target.get_instance_id()
	var before := _invalid_argument_count()
	var wrong_list: Variant = resource.callv("kotlin_nullable_string_names_list", [[null, &"", 0]])
	var wrong_names: Variant = resource.callv("kotlin_nullable_string_name_values", [{"unset": null, "wrong": target}])
	var wrong_indices: Variant = resource.callv("kotlin_nullable_string_name_indices", [{low: null, 1.5: &""}])
	resource.set("optionalStringNames", [null, &"", 0])
	resource.set("optionalNamedStringNames", {"unset": null, "wrong": target})
	resource.set("optionalIndexedStringNames", {low: null, 1.5: &""})
	var rejected: bool = wrong_list == null and wrong_names == null and wrong_indices == null \
		and _invalid_argument_count() == before + 3 and resource.get("optionalStringNames") == values \
		and resource.get("optionalNamedStringNames") == names and resource.get("optionalIndexedStringNames") == indices
	target = null
	var released := not is_instance_id_valid(target_id)
	var path := "user://p5-255-nullable-string-name-%d.tres" % OS.get_process_id()
	var saved := ResourceSaver.save(resource, path) == OK
	var restored := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE) if saved else null
	var persisted: bool = restored != null and restored.get("optionalStringNames") == values \
		and restored.get("optionalNamedStringNames") == names and restored.get("optionalIndexedStringNames") == indices \
		and typeof(restored.get("optionalStringNames")[1]) == TYPE_STRING_NAME \
		and typeof(restored.get("optionalNamedStringNames")["empty"]) == TYPE_STRING_NAME \
		and typeof(restored.get("optionalIndexedStringNames")[high]) == TYPE_STRING_NAME
	var cleaned := DirAccess.remove_absolute(path) == OK
	print("EXTENSION_NULLABLE_STRING_NAME_COLLECTIONS defaults=", defaults, " detached=", detached, " methods=", methods,
		" rejected=", rejected, " released=", released, " persisted=", persisted, " cleaned=", cleaned)
	_check(defaults and detached and methods and rejected and released and persisted and cleaned,
		"nullable StringName collections lost element types, empty/NIL, atomic writes or persistence")

func _nullable_node_path_collections() -> void:
	var resource := Resource.new()
	resource.set_script(load("res://scripts/kotlin_resource_lifecycle.kt"))
	var name := ^"/猫/🎮:属性"
	var expected_list: Array[Variant] = [null, ^"", name]
	var expected_names: Dictionary[String, Variant] = {"unset": null, "empty": ^""}
	var initial_list: Array = resource.get("optionalNodePaths")
	var initial_names: Dictionary = resource.get("optionalNamedNodePaths")
	var initial_indices: Dictionary = resource.get("optionalIndexedNodePaths")
	var revert: Dictionary = resource.property_get_revert("optionalNamedNodePaths")
	var defaults: bool = initial_list == expected_list and not initial_list.is_typed() and typeof(initial_list[1]) == TYPE_NODE_PATH \
		and initial_names == expected_names and initial_names.has("unset") and not initial_names.has("missing") \
		and typeof(initial_names["empty"]) == TYPE_NODE_PATH and initial_names.get_typed_key_builtin() == TYPE_STRING \
		and not initial_names.is_typed_value() and initial_indices.is_empty() and initial_indices.get_typed_key_builtin() == TYPE_INT \
		and not initial_indices.is_typed_value() and revert == expected_names and typeof(revert["empty"]) == TYPE_NODE_PATH \
		and resource.property_get_revert("optionalNodePaths") == expected_list
	initial_list.clear()
	revert.erase("unset")
	var detached: bool = resource.get("optionalNodePaths") == expected_list \
		and resource.property_get_revert("optionalNamedNodePaths") == expected_names
	var low := -9223372036854775807 - 1
	var high := 9223372036854775807
	var values: Array[Variant] = [null, ^"", name, ^"/"]
	var names: Dictionary[String, Variant] = {"unset": null, "empty": ^"", "name": name}
	var indices: Dictionary[int, Variant] = {low: null, high: ^"", 0: name}
	resource.set("optionalNodePaths", values)
	resource.set("optionalNamedNodePaths", names)
	resource.set("optionalIndexedNodePaths", indices)
	var list_answer: Variant = resource.call("kotlin_nullable_node_paths", values)
	var named_answer: Variant = resource.call("kotlin_nullable_node_path_names", resource.get("optionalNamedNodePaths"))
	var indexed_answer: Variant = resource.call("kotlin_nullable_node_path_indices", resource.get("optionalIndexedNodePaths"))
	var methods: bool = list_answer == [^"/", name, ^"", null] \
		and typeof(list_answer[1]) == TYPE_NODE_PATH and typeof(list_answer[2]) == TYPE_NODE_PATH \
		and named_answer == names and named_answer.get_typed_key_builtin() == TYPE_STRING and not named_answer.is_typed_value() \
		and typeof(named_answer["empty"]) == TYPE_NODE_PATH \
		and indexed_answer == indices and indexed_answer.get_typed_key_builtin() == TYPE_INT and not indexed_answer.is_typed_value() \
		and typeof(indexed_answer[high]) == TYPE_NODE_PATH
	var target := Resource.new()
	var target_id := target.get_instance_id()
	var before := _invalid_argument_count()
	var wrong_list: Variant = resource.callv("kotlin_nullable_node_paths", [[null, ^"", "/plain/string"]])
	var wrong_names: Variant = resource.callv("kotlin_nullable_node_path_names", [{"unset": null, "wrong": target}])
	var wrong_indices: Variant = resource.callv("kotlin_nullable_node_path_indices", [{low: null, 1.5: ^""}])
	resource.set("optionalNodePaths", [null, ^"", "/plain/string"])
	resource.set("optionalNamedNodePaths", {"unset": null, "wrong": target})
	resource.set("optionalIndexedNodePaths", {low: null, 1.5: ^""})
	var rejected: bool = wrong_list == null and wrong_names == null and wrong_indices == null \
		and _invalid_argument_count() == before + 3 and resource.get("optionalNodePaths") == values \
		and resource.get("optionalNamedNodePaths") == names and resource.get("optionalIndexedNodePaths") == indices
	target = null
	var released := not is_instance_id_valid(target_id)
	var path := "user://p5-259-nullable-node-path-%d.tres" % OS.get_process_id()
	var saved := ResourceSaver.save(resource, path) == OK
	var restored := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE) if saved else null
	var persisted: bool = restored != null and restored.get("optionalNodePaths") == values \
		and restored.get("optionalNamedNodePaths") == names and restored.get("optionalIndexedNodePaths") == indices \
		and typeof(restored.get("optionalNodePaths")[1]) == TYPE_NODE_PATH \
		and typeof(restored.get("optionalNamedNodePaths")["empty"]) == TYPE_NODE_PATH \
		and typeof(restored.get("optionalIndexedNodePaths")[high]) == TYPE_NODE_PATH
	var cleaned := DirAccess.remove_absolute(path) == OK
	print("EXTENSION_NULLABLE_NODE_PATH_COLLECTIONS defaults=", defaults, " detached=", detached, " methods=", methods,
		" rejected=", rejected, " released=", released, " persisted=", persisted, " cleaned=", cleaned)
	_check(defaults and detached and methods and rejected and released and persisted and cleaned,
		"nullable NodePath collections lost element types, empty/NIL, atomic writes or persistence")

func _nullable_vector2_collections() -> void:
	var resource := Resource.new()
	resource.set_script(load("res://scripts/kotlin_resource_lifecycle.kt"))
	var name := Vector2(-1.25, 2.5)
	var expected_list: Array[Variant] = [null, Vector2.ZERO, name]
	var expected_names: Dictionary[String, Variant] = {"unset": null, "empty": Vector2.ZERO}
	var initial_list: Array = resource.get("optionalVector2s")
	var initial_names: Dictionary = resource.get("optionalNamedVector2s")
	var initial_indices: Dictionary = resource.get("optionalIndexedVector2s")
	var revert: Dictionary = resource.property_get_revert("optionalNamedVector2s")
	var defaults: bool = initial_list == expected_list and not initial_list.is_typed() and typeof(initial_list[1]) == TYPE_VECTOR2 \
		and initial_names == expected_names and initial_names.has("unset") and not initial_names.has("missing") \
		and typeof(initial_names["empty"]) == TYPE_VECTOR2 and initial_names.get_typed_key_builtin() == TYPE_STRING \
		and not initial_names.is_typed_value() and initial_indices.is_empty() and initial_indices.get_typed_key_builtin() == TYPE_INT \
		and not initial_indices.is_typed_value() and revert == expected_names and typeof(revert["empty"]) == TYPE_VECTOR2 \
		and resource.property_get_revert("optionalVector2s") == expected_list
	initial_list.clear()
	revert.erase("unset")
	var detached: bool = resource.get("optionalVector2s") == expected_list \
		and resource.property_get_revert("optionalNamedVector2s") == expected_names
	var low := -9223372036854775807 - 1
	var high := 9223372036854775807
	var values: Array[Variant] = [null, Vector2.ZERO, name, Vector2(8.5, -0.25)]
	var names: Dictionary[String, Variant] = {"unset": null, "empty": Vector2.ZERO, "name": name}
	var indices: Dictionary[int, Variant] = {low: null, high: Vector2.ZERO, 0: name}
	resource.set("optionalVector2s", values)
	resource.set("optionalNamedVector2s", names)
	resource.set("optionalIndexedVector2s", indices)
	var list_answer: Variant = resource.call("kotlin_nullable_vector2s", values)
	var named_answer: Variant = resource.call("kotlin_nullable_vector2_names", resource.get("optionalNamedVector2s"))
	var indexed_answer: Variant = resource.call("kotlin_nullable_vector2_indices", resource.get("optionalIndexedVector2s"))
	var methods: bool = list_answer == [Vector2(8.5, -0.25), name, Vector2.ZERO, null] \
		and typeof(list_answer[1]) == TYPE_VECTOR2 and typeof(list_answer[2]) == TYPE_VECTOR2 \
		and named_answer == names and named_answer.get_typed_key_builtin() == TYPE_STRING and not named_answer.is_typed_value() \
		and typeof(named_answer["empty"]) == TYPE_VECTOR2 \
		and indexed_answer == indices and indexed_answer.get_typed_key_builtin() == TYPE_INT and not indexed_answer.is_typed_value() \
		and typeof(indexed_answer[high]) == TYPE_VECTOR2
	var target := Resource.new()
	var target_id := target.get_instance_id()
	var before := _invalid_argument_count()
	var wrong_list: Variant = resource.callv("kotlin_nullable_vector2s", [[null, Vector2.ZERO, Vector2i(3, 4)]])
	var wrong_names: Variant = resource.callv("kotlin_nullable_vector2_names", [{"unset": null, "wrong": target}])
	var wrong_indices: Variant = resource.callv("kotlin_nullable_vector2_indices", [{low: null, 1.5: Vector2.ZERO}])
	resource.set("optionalVector2s", [null, Vector2.ZERO, Vector2i(3, 4)])
	resource.set("optionalNamedVector2s", {"unset": null, "wrong": target})
	resource.set("optionalIndexedVector2s", {low: null, 1.5: Vector2.ZERO})
	var rejected: bool = wrong_list == null and wrong_names == null and wrong_indices == null \
		and _invalid_argument_count() == before + 3 and resource.get("optionalVector2s") == values \
		and resource.get("optionalNamedVector2s") == names and resource.get("optionalIndexedVector2s") == indices
	target = null
	var released := not is_instance_id_valid(target_id)
	var path := "user://p5-260-nullable-vector2-%d.tres" % OS.get_process_id()
	var saved := ResourceSaver.save(resource, path) == OK
	var restored := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE) if saved else null
	var persisted: bool = restored != null and restored.get("optionalVector2s") == values \
		and restored.get("optionalNamedVector2s") == names and restored.get("optionalIndexedVector2s") == indices \
		and typeof(restored.get("optionalVector2s")[1]) == TYPE_VECTOR2 \
		and typeof(restored.get("optionalNamedVector2s")["empty"]) == TYPE_VECTOR2 \
		and typeof(restored.get("optionalIndexedVector2s")[high]) == TYPE_VECTOR2
	var cleaned := DirAccess.remove_absolute(path) == OK
	print("EXTENSION_NULLABLE_VECTOR2_COLLECTIONS defaults=", defaults, " detached=", detached, " methods=", methods,
		" rejected=", rejected, " released=", released, " persisted=", persisted, " cleaned=", cleaned)
	_check(defaults and detached and methods and rejected and released and persisted and cleaned,
		"nullable Vector2 collections lost element types, zero/NIL, atomic writes or persistence")

func _nullable_vector2i_collections() -> void:
	var resource := Resource.new()
	resource.set_script(load("res://scripts/kotlin_resource_lifecycle.kt"))
	var name := Vector2i(-2147483648, 2147483647)
	var expected_list: Array[Variant] = [null, Vector2i.ZERO, name]
	var expected_names: Dictionary[String, Variant] = {"unset": null, "empty": Vector2i.ZERO}
	var initial_list: Array = resource.get("optionalVector2is")
	var initial_names: Dictionary = resource.get("optionalNamedVector2is")
	var initial_indices: Dictionary = resource.get("optionalIndexedVector2is")
	var revert: Dictionary = resource.property_get_revert("optionalNamedVector2is")
	var defaults: bool = initial_list == expected_list and not initial_list.is_typed() and typeof(initial_list[1]) == TYPE_VECTOR2I \
		and initial_names == expected_names and initial_names.has("unset") and not initial_names.has("missing") \
		and typeof(initial_names["empty"]) == TYPE_VECTOR2I and initial_names.get_typed_key_builtin() == TYPE_STRING \
		and not initial_names.is_typed_value() and initial_indices.is_empty() and initial_indices.get_typed_key_builtin() == TYPE_INT \
		and not initial_indices.is_typed_value() and revert == expected_names and typeof(revert["empty"]) == TYPE_VECTOR2I \
		and resource.property_get_revert("optionalVector2is") == expected_list
	initial_list.clear()
	revert.erase("unset")
	var detached: bool = resource.get("optionalVector2is") == expected_list \
		and resource.property_get_revert("optionalNamedVector2is") == expected_names
	var low := -9223372036854775807 - 1
	var high := 9223372036854775807
	var values: Array[Variant] = [null, Vector2i.ZERO, name, Vector2i(2147483647, -2147483648)]
	var names: Dictionary[String, Variant] = {"unset": null, "empty": Vector2i.ZERO, "name": name}
	var indices: Dictionary[int, Variant] = {low: null, high: Vector2i.ZERO, 0: name}
	resource.set("optionalVector2is", values)
	resource.set("optionalNamedVector2is", names)
	resource.set("optionalIndexedVector2is", indices)
	var list_answer: Variant = resource.call("kotlin_nullable_vector2is", values)
	var named_answer: Variant = resource.call("kotlin_nullable_vector2i_names", resource.get("optionalNamedVector2is"))
	var indexed_answer: Variant = resource.call("kotlin_nullable_vector2i_indices", resource.get("optionalIndexedVector2is"))
	var methods: bool = list_answer == [Vector2i(2147483647, -2147483648), name, Vector2i.ZERO, null] \
		and typeof(list_answer[1]) == TYPE_VECTOR2I and typeof(list_answer[2]) == TYPE_VECTOR2I \
		and named_answer == names and named_answer.get_typed_key_builtin() == TYPE_STRING and not named_answer.is_typed_value() \
		and typeof(named_answer["empty"]) == TYPE_VECTOR2I \
		and indexed_answer == indices and indexed_answer.get_typed_key_builtin() == TYPE_INT and not indexed_answer.is_typed_value() \
		and typeof(indexed_answer[high]) == TYPE_VECTOR2I
	var target := Resource.new()
	var target_id := target.get_instance_id()
	var before := _invalid_argument_count()
	var wrong_list: Variant = resource.callv("kotlin_nullable_vector2is", [[null, Vector2i.ZERO, Vector2(3.0, 4.0)]])
	var wrong_names: Variant = resource.callv("kotlin_nullable_vector2i_names", [{"unset": null, "wrong": target}])
	var wrong_indices: Variant = resource.callv("kotlin_nullable_vector2i_indices", [{low: null, 1.5: Vector2i.ZERO}])
	resource.set("optionalVector2is", [null, Vector2i.ZERO, Vector2(3.0, 4.0)])
	resource.set("optionalNamedVector2is", {"unset": null, "wrong": target})
	resource.set("optionalIndexedVector2is", {low: null, 1.5: Vector2i.ZERO})
	var rejected: bool = wrong_list == null and wrong_names == null and wrong_indices == null \
		and _invalid_argument_count() == before + 3 and resource.get("optionalVector2is") == values \
		and resource.get("optionalNamedVector2is") == names and resource.get("optionalIndexedVector2is") == indices
	target = null
	var released := not is_instance_id_valid(target_id)
	var path := "user://p5-261-nullable-vector2i-%d.tres" % OS.get_process_id()
	var saved := ResourceSaver.save(resource, path) == OK
	var restored := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE) if saved else null
	var persisted: bool = restored != null and restored.get("optionalVector2is") == values \
		and restored.get("optionalNamedVector2is") == names and restored.get("optionalIndexedVector2is") == indices \
		and typeof(restored.get("optionalVector2is")[1]) == TYPE_VECTOR2I \
		and typeof(restored.get("optionalNamedVector2is")["empty"]) == TYPE_VECTOR2I \
		and typeof(restored.get("optionalIndexedVector2is")[high]) == TYPE_VECTOR2I
	var cleaned := DirAccess.remove_absolute(path) == OK
	print("EXTENSION_NULLABLE_VECTOR2I_COLLECTIONS defaults=", defaults, " detached=", detached, " methods=", methods,
		" rejected=", rejected, " released=", released, " persisted=", persisted, " cleaned=", cleaned)
	_check(defaults and detached and methods and rejected and released and persisted and cleaned,
		"nullable Vector2i collections lost element types, zero/NIL, atomic writes or persistence")

func _gltf_import_node() -> void:
	var extension := GLTFDocumentExtension.new()
	extension.set_script(load("res://scripts/kotlin_gltf_extension.kt"))
	var extras := {"marker": "GltfHook", "payload": [true, null, {"score": 2.5}]}
	var input := {
		"asset": {"version": "2.0"}, "scene": 0, "scenes": [{"nodes": [0]}],
		"extensionsUsed": ["EXT_kotlin_probe"], "nodes": [{"name": "PlainNode", "extras": extras}]
	}
	GLTFDocument.register_gltf_document_extension(extension, true)
	var exact := _generate_gltf_marker(input, "GltfHook")
	input["extensionsUsed"] = []
	var gated := _generate_gltf_marker(input, "PlainNode")
	GLTFDocument.unregister_gltf_document_extension(extension)
	input["extensionsUsed"] = ["EXT_kotlin_probe"]
	var unregistered := _generate_gltf_marker(input, "PlainNode")

	var state := GLTFState.new()
	var gltf_node := GLTFNode.new()
	var node := Node.new()
	var id := node.get_instance_id()
	var direct: Variant = extension.call("_import_node", state, gltf_node, {"extras": extras}, node)
	extras["marker"] = "Changed"
	extras["payload"][2]["score"] = -1.0
	var detached: bool = direct == OK and node.name == &"GltfHook" and extension.call("kotlin_snapshot_marker") == "GltfHook"
	var cycle := []
	cycle.append(cycle)
	var too_many := []
	too_many.resize(4096)
	var before := _invalid_argument_count()
	var refused := true
	for bad in [{&"bad": null}, {"bad": NAN}, {"bad": cycle}, {"bad": too_many}, {"bad": node}]:
		refused = extension.callv("_import_node", [state, gltf_node, bad, node]) == null and refused
	cycle.clear()
	refused = refused and _invalid_argument_count() == before + 5 and node.name == &"GltfHook"
	node.free()
	var cleaned := not is_instance_id_valid(id)
	print("EXTENSION_GLTF_IMPORT_NODE exact=", exact, " gated=", gated, " unregistered=", unregistered,
		" detached=", detached, " refused=", refused, " cleaned=", cleaned)
	_check(exact and gated and unregistered and detached and refused and cleaned,
		"glTF node virtual lost JSON, registration, detached values, refusal or cleanup")

func _generate_gltf_marker(input: Dictionary, expected: String) -> bool:
	var state := GLTFState.new()
	var document := GLTFDocument.new()
	if document.append_from_buffer(JSON.stringify(input).to_utf8_buffer(), "res://fixture.gltf", state) != OK:
		return false
	var node := document.generate_scene(state)
	if node == null:
		return false
	var matched := node.name == expected or node.has_node(expected)
	var id := node.get_instance_id()
	node.free()
	return matched and not is_instance_id_valid(id)

func _gltf_parse_node_extensions() -> void:
	var extension := GLTFDocumentExtension.new()
	extension.set_script(load("res://scripts/kotlin_gltf_extension.kt"))
	var original := Vector3(1.0, 2.0, 3.0)
	var offset := Vector3(4.5, -2.0, 1.25)
	var payload := {"enabled": true, "offset": [4.5, -2.0, 1.25]}
	var extensions := {"EXT_kotlin_probe": payload}
	var input := {"asset": {"version": "2.0"}, "scene": 0, "scenes": [{"nodes": [0]}],
		"extensionsUsed": ["EXT_kotlin_probe"], "nodes": [{"name": "TransformProbe", "translation": [1.0, 2.0, 3.0],
			"extensions": extensions}]}
	GLTFDocument.register_gltf_document_extension(extension, true)
	var exact := _generate_gltf_position(input, offset)
	payload["enabled"] = false
	var gated := _generate_gltf_position(input, original)
	payload["enabled"] = true
	GLTFDocument.unregister_gltf_document_extension(extension)
	var unregistered := _generate_gltf_position(input, original)

	var state := GLTFState.new()
	var gltf_node := GLTFNode.new()
	var id := gltf_node.get_instance_id()
	var direct: Variant = extension.call("_parse_node_extensions", state, gltf_node, extensions)
	payload["offset"][0] = -100.0
	var detached: bool = (direct == OK and gltf_node.position == offset
		and extension.call("kotlin_extension_snapshot_position") == offset)
	var cycle := {}
	cycle["cycle"] = cycle
	var too_many := []
	too_many.resize(4096)
	var non_json_object := Node.new()
	var before := _invalid_argument_count()
	var refused := true
	for bad in [{&"bad": null}, {"bad": INF}, {"bad": cycle}, {"bad": too_many}, {"bad": non_json_object}]:
		refused = extension.callv("_parse_node_extensions", [state, gltf_node, bad]) == null and refused
	cycle.clear()
	refused = refused and _invalid_argument_count() == before + 5 and gltf_node.position == offset
	var object_id := non_json_object.get_instance_id()
	non_json_object.free()
	gltf_node = null
	var cleaned := not is_instance_id_valid(id) and not is_instance_id_valid(object_id)
	print("EXTENSION_GLTF_PARSE_NODE_EXTENSIONS exact=", exact, " gated=", gated, " unregistered=", unregistered,
		" detached=", detached, " refused=", refused, " cleaned=", cleaned)
	_check(exact and gated and unregistered and detached and refused and cleaned,
		"glTF parse-node extension lost transform, registration, detached values, refusal or cleanup")

func _generate_gltf_position(input: Dictionary, expected: Vector3) -> bool:
	var state := GLTFState.new()
	var document := GLTFDocument.new()
	if document.append_from_buffer(JSON.stringify(input).to_utf8_buffer(), "res://fixture.gltf", state) != OK:
		return false
	var root := document.generate_scene(state)
	if root == null:
		return false
	var node := root as Node3D if root.name == &"TransformProbe" else root.get_node_or_null("TransformProbe") as Node3D
	var matched := node != null and node.position == expected and state.get_nodes()[0].position == expected
	var id := root.get_instance_id()
	root.free()
	return matched and not is_instance_id_valid(id)

func _gltf_parse_texture_json() -> void:
	var extension := GLTFDocumentExtension.new()
	extension.set_script(load("res://scripts/kotlin_gltf_extension.kt"))
	var payload := {"enabled": true, "replacement": 1.0}
	var texture_json := {"source": 0, "extensions": {"EXT_kotlin_probe": payload}}
	var input := {"asset": {"version": "2.0"}, "scene": 0, "scenes": [{"nodes": [0]}], "nodes": [{"name": "Plain"}],
		"extensionsUsed": ["EXT_kotlin_probe"], "images": [{"uri": _gltf_pixel_uri(Color.RED)}, {"uri": _gltf_pixel_uri(Color.BLUE)}],
		"textures": [texture_json]}
	GLTFDocument.register_gltf_document_extension(extension, true)
	var exact := _gltf_texture_source(input) == 1
	payload["enabled"] = false
	var gated := _gltf_texture_source(input) == 0
	GLTFDocument.unregister_gltf_document_extension(extension)
	payload["enabled"] = true
	var unregistered := _gltf_texture_source(input) == 0

	var state := GLTFState.new()
	var texture := GLTFTexture.new()
	var id := texture.get_instance_id()
	var direct: Variant = extension.call("_parse_texture_json", state, texture_json, texture)
	payload["replacement"] = 0.0
	var detached: bool = (direct == OK and texture.src_image == 1
		and extension.call("kotlin_texture_snapshot_source") == 1)
	var cycle := {}
	cycle["cycle"] = cycle
	var too_many := []
	too_many.resize(4096)
	var non_json_object := Node.new()
	var before := _invalid_argument_count()
	var refused := true
	for bad in [{&"bad": null}, {"bad": NAN}, {"bad": cycle}, {"bad": too_many}, {"bad": non_json_object}]:
		refused = extension.callv("_parse_texture_json", [state, bad, texture]) == null and refused
	cycle.clear()
	refused = refused and _invalid_argument_count() == before + 5 and texture.src_image == 1
	var object_id := non_json_object.get_instance_id()
	non_json_object.free()
	texture = null
	var cleaned := not is_instance_id_valid(id) and not is_instance_id_valid(object_id)
	print("EXTENSION_GLTF_PARSE_TEXTURE_JSON exact=", exact, " gated=", gated, " unregistered=", unregistered,
		" detached=", detached, " refused=", refused, " cleaned=", cleaned)
	_check(exact and gated and unregistered and detached and refused and cleaned,
		"glTF parse-texture callback lost pixel, registration, detached values, refusal or cleanup")

func _gltf_pixel_uri(color: Color) -> String:
	var image := Image.create_empty(1, 1, false, Image.FORMAT_RGBA8)
	image.fill(color)
	return "data:image/png;base64," + Marshalls.raw_to_base64(image.save_png_to_buffer())

func _gltf_texture_source(input: Dictionary) -> int:
	var state := GLTFState.new()
	var document := GLTFDocument.new()
	if document.append_from_buffer(JSON.stringify(input).to_utf8_buffer(), "res://fixture.gltf", state) != OK:
		return -1
	var textures := state.get_textures()
	var images := state.get_images()
	if textures.size() != 1 or images.size() != 2:
		return -1
	var source: int = textures[0].src_image
	if source < 0 or source >= images.size():
		return -1
	var expected := Color.RED if source == 0 else Color.BLUE
	return source if images[source].get_image().get_pixel(0, 0) == expected else -1

func _bounded_long_rows() -> void:
	var resource := Resource.new()
	resource.set_script(load("res://scripts/kotlin_resource_lifecycle.kt"))
	var low := -9223372036854775807 - 1
	var high := 9223372036854775807
	var shared: Array[int] = [low, high]
	var rows: Array[Array] = [shared, [], [17], shared]
	var returned: Variant = resource.call("kotlin_long_rows", rows)
	var empty: Variant = resource.call("kotlin_long_rows", [])
	var exact: bool = (returned == [[low, high], [17], [], [low, high]]
		and returned.get_typed_builtin() == TYPE_ARRAY and empty.is_empty() and empty.get_typed_builtin() == TYPE_ARRAY)
	for row in returned:
		exact = exact and row.get_typed_builtin() == TYPE_INT
	returned[0][0] = 99
	var detached: bool = shared[0] == low and returned[3][0] == low
	var bounded_row := []
	bounded_row.resize(256)
	bounded_row.fill(high)
	var bounded_rows := []
	bounded_rows.resize(256)
	bounded_rows.fill([])
	bounded_rows[0] = bounded_row
	var at_limit: Variant = resource.call("kotlin_long_rows", bounded_rows)
	var limits: bool = (at_limit.size() == 256 and at_limit.back() == bounded_row
		and resource.call("kotlin_oversized_long_rows") == null)
	bounded_rows[0] = []
	bounded_rows.append([])
	bounded_row.append(low)
	var cycle := []
	cycle.append(cycle)
	var before := _invalid_argument_count()
	var refused := true
	for bad in [[0], [PackedInt64Array([0])], [[1.0]], [[null]], cycle, [bounded_row], bounded_rows]:
		refused = resource.callv("kotlin_long_rows", [bad]) == null and refused
	cycle.clear()
	refused = refused and _invalid_argument_count() == before + 7
	print("EXTENSION_BOUNDED_LONG_ROWS exact=", exact, " detached=", detached, " limits=", limits, " refused=", refused)
	_check(exact and detached and limits and refused, "nested Long rows lost shape, isolation, limits or refusal")

func _bounded_nullable_long_rows() -> void:
	var resource := Resource.new()
	resource.set_script(load("res://scripts/kotlin_resource_lifecycle.kt"))
	var low := -9223372036854775807 - 1
	var high := 9223372036854775807
	var shared := [low, null, high]
	var strict: Array[int] = [0]
	var rows: Array[Array] = [shared, [], strict, shared]
	var returned: Variant = resource.call("kotlin_nullable_long_rows", rows)
	var empty: Variant = resource.call("kotlin_nullable_long_rows", [])
	var exact: bool = (returned is Array and empty is Array
		and returned == [[low, null, high], [0], [], [low, null, high]]
		and returned.get_typed_builtin() == TYPE_ARRAY and empty.is_empty()
		and empty.get_typed_builtin() == TYPE_ARRAY)
	var detached := false
	if exact:
		for row in returned:
			exact = exact and row.get_typed_builtin() == TYPE_NIL
		returned[0][1] = 99
		detached = shared[1] == null and returned[3][1] == null
	var bounded_row := []
	bounded_row.resize(256)
	bounded_row[255] = high
	var bounded_rows := []
	bounded_rows.resize(256)
	bounded_rows.fill([])
	bounded_rows[0] = bounded_row
	var at_limit: Variant = resource.call("kotlin_nullable_long_rows", bounded_rows)
	var limits: bool = (at_limit is Array and at_limit.size() == 256 and at_limit.back() == bounded_row
		and resource.call("kotlin_oversized_nullable_long_rows") == null)
	bounded_rows[0] = []
	bounded_rows.append([])
	bounded_row.append(low)
	var cycle := []
	cycle.append(cycle)
	var before := _invalid_argument_count()
	var refused := true
	for bad in [[null], [PackedInt64Array([0])], [[1.0]], [[true]], cycle, [bounded_row], bounded_rows]:
		refused = resource.callv("kotlin_nullable_long_rows", [bad]) == null and refused
	cycle.clear()
	refused = refused and _invalid_argument_count() == before + 7
	print("EXTENSION_BOUNDED_NULLABLE_LONG_ROWS exact=", exact, " detached=", detached,
		" limits=", limits, " refused=", refused)
	_check(exact and detached and limits and refused,
		"nested nullable Long rows lost shape, isolation, limits or refusal")

func _bounded_nullable_string_rows() -> void:
	var resource := Resource.new()
	resource.set_script(load("res://scripts/kotlin_resource_lifecycle.kt"))
	var left := "行🎮\nfirst"
	var right := ""
	var shared := [left, null, right]
	var strict: Array[String] = ["typed"]
	var rows: Array[Array] = [shared, [], strict, shared]
	var returned: Variant = resource.call("kotlin_nullable_string_rows", rows)
	var empty: Variant = resource.call("kotlin_nullable_string_rows", [])
	var exact: bool = (returned is Array and empty is Array
		and returned == [[left, null, right], ["typed"], [], [left, null, right]]
		and returned.get_typed_builtin() == TYPE_ARRAY and empty.is_empty()
		and empty.get_typed_builtin() == TYPE_ARRAY)
	var detached := false
	if exact:
		for row in returned:
			exact = exact and row.get_typed_builtin() == TYPE_NIL
		returned[0][1] = "changed"
		detached = shared[1] == null and returned[3][1] == null
	var bounded_row := []
	bounded_row.resize(256)
	bounded_row[255] = right
	var bounded_rows := []
	bounded_rows.resize(256)
	bounded_rows.fill([])
	bounded_rows[0] = bounded_row
	var at_limit: Variant = resource.call("kotlin_nullable_string_rows", bounded_rows)
	var limits: bool = (at_limit is Array and at_limit.size() == 256 and at_limit.back() == bounded_row
		and resource.call("kotlin_oversized_nullable_string_rows") == null)
	bounded_rows[0] = []
	bounded_rows.append([])
	bounded_row.append(left)
	var cycle := []
	cycle.append(cycle)
	var before := _invalid_argument_count()
	var refused := true
	for bad in [[null], [PackedStringArray(["packed"])], [[&"name"]], [[1]], cycle, [bounded_row], bounded_rows]:
		refused = resource.callv("kotlin_nullable_string_rows", [bad]) == null and refused
	cycle.clear()
	refused = refused and _invalid_argument_count() == before + 7
	print("EXTENSION_BOUNDED_NULLABLE_STRING_ROWS exact=", exact, " detached=", detached,
		" limits=", limits, " refused=", refused)
	_check(exact and detached and limits and refused,
		"nested nullable String rows lost shape, isolation, limits or refusal")

func _bounded_nullable_boolean_rows() -> void:
	var resource := Resource.new()
	resource.set_script(load("res://scripts/kotlin_resource_lifecycle.kt"))
	var left := false
	var right := true
	var shared := [left, null, right]
	var strict: Array[bool] = [true]
	var rows: Array[Array] = [shared, [], strict, shared]
	var returned: Variant = resource.call("kotlin_nullable_boolean_rows", rows)
	var empty: Variant = resource.call("kotlin_nullable_boolean_rows", [])
	var exact: bool = (returned is Array and empty is Array
		and returned == [[left, null, right], [true], [], [left, null, right]]
		and typeof(returned[0][0]) == TYPE_BOOL and typeof(returned[0][1]) == TYPE_NIL
		and returned.get_typed_builtin() == TYPE_ARRAY and empty.is_empty()
		and empty.get_typed_builtin() == TYPE_ARRAY)
	var detached := false
	if exact:
		for row in returned:
			exact = exact and row.get_typed_builtin() == TYPE_NIL
		returned[0][1] = false
		detached = shared[1] == null and returned[3][1] == null
	var bounded_row := []
	bounded_row.resize(256)
	bounded_row[255] = right
	var bounded_rows := []
	bounded_rows.resize(256)
	bounded_rows.fill([])
	bounded_rows[0] = bounded_row
	var at_limit: Variant = resource.call("kotlin_nullable_boolean_rows", bounded_rows)
	var limits: bool = (at_limit is Array and at_limit.size() == 256 and at_limit.back() == bounded_row
		and resource.call("kotlin_oversized_nullable_boolean_rows") == null)
	bounded_rows[0] = []
	bounded_rows.append([])
	bounded_row.append(left)
	var cycle := []
	cycle.append(cycle)
	var before := _invalid_argument_count()
	var refused := true
	for bad in [[null], [PackedByteArray([0])], [["false"]], [[0]], cycle, [bounded_row], bounded_rows]:
		refused = resource.callv("kotlin_nullable_boolean_rows", [bad]) == null and refused
	cycle.clear()
	refused = refused and _invalid_argument_count() == before + 7
	print("EXTENSION_BOUNDED_NULLABLE_BOOLEAN_ROWS exact=", exact, " detached=", detached,
		" limits=", limits, " refused=", refused)
	_check(exact and detached and limits and refused,
		"nested nullable Boolean rows lost shape, isolation, limits or refusal")

func _exact_int64_row_map_metadata() -> void:
	var resource := Resource.new()
	resource.set_script(load("res://scripts/kotlin_resource_lifecycle.kt"))
	var expected := {"editableNamedLongRowMap": "godot_kotlin:nullable_int64_string_row_map",
		"editableIndexedLongRowMap": "godot_kotlin:nullable_int64_key_row_map"}
	for info in resource.get_property_list():
		if info.name in expected and info.hint_string == expected[info.name] and (int(info.usage) & (PROPERTY_USAGE_STORAGE | PROPERTY_USAGE_EDITOR)) == PROPERTY_USAGE_STORAGE:
			expected.erase(info.name)
	var storage_only := expected.is_empty()
	print("EXTENSION_EXACT_INT64_ROW_MAPS storage_only=", storage_only)
	_check(storage_only, "nullable Int64 row-map Inspector opt-in changed storage metadata")

func _bounded_nullable_long_row_map() -> void:
	var resource := Resource.new()
	resource.set_script(load("res://scripts/kotlin_resource_lifecycle.kt"))
	var name := &"editableNamedLongRowMap"
	var low := -9223372036854775807 - 1
	var high := 9223372036854775807
	var shared := [low, null, high]
	var rows: Dictionary[String, Array] = {"": [], "行🎮": shared, "alias": shared}
	var returned: Variant = resource.call("kotlin_nullable_long_row_map", rows)
	var empty: Variant = resource.call("kotlin_nullable_long_row_map", {})
	var exact: bool = (returned is Dictionary and empty is Dictionary
		and returned == {"": [], "行🎮": [high, null, low], "alias": [high, null, low]}
		and empty.is_empty() and empty.get_typed_key_builtin() == TYPE_STRING
		and empty.get_typed_value_builtin() == TYPE_ARRAY and _typed_long_row_map_shape(returned))
	var detached := false
	if exact:
		returned["行🎮"][1] = 99
		detached = shared[1] == null and returned["alias"][1] == null
	var bounded_row := []
	bounded_row.resize(256)
	bounded_row[255] = high
	var bounded_rows := {}
	for i in range(256):
		bounded_rows[str(i)] = []
	bounded_rows["0"] = bounded_row
	var at_limit: Variant = resource.call("kotlin_nullable_long_row_map", bounded_rows)
	var limits: bool = (at_limit is Dictionary and at_limit.size() == 256 and at_limit["0"][0] == high
		and resource.call("kotlin_oversized_nullable_long_row_map") == null)
	resource.set(name, bounded_rows)
	var storage_limits: bool = resource.get(name) == bounded_rows
	bounded_rows["0"] = []
	bounded_rows["256"] = []
	bounded_row.append(low)
	var cycle := []
	cycle.append(cycle)
	var bad_rows: Array = [{&"name": [null]}, {0: [null]}, {"name": null}, {"name": PackedInt64Array([0])},
		{"name": [1.0]}, {"name": [true]}, {"name": cycle}, {"name": bounded_row}, bounded_rows]
	var before := _invalid_argument_count()
	var refused := true
	for bad in bad_rows:
		refused = resource.callv("kotlin_nullable_long_row_map", [bad]) == null and refused
	refused = refused and _invalid_argument_count() == before + bad_rows.size()
	print("EXTENSION_BOUNDED_NULLABLE_LONG_ROW_MAP exact=", exact, " detached=", detached,
		" limits=", limits, " refused=", refused)
	_check(exact and detached and limits and refused, "nested nullable Long row map lost types, isolation, limits or refusal")

	var expected := {"行🎮": [-17, null, high], "": []}
	var revert: Variant = resource.property_get_revert(name)
	var defaults: bool = (resource.property_can_revert(name) and revert == expected
		and _typed_long_row_map_shape(revert))
	if defaults:
		revert["行🎮"][1] = 99
		defaults = resource.property_get_revert(name) == expected
	resource.set(name, rows)
	shared[1] = 99
	var stored: Variant = resource.get(name)
	var stored_exact := {"": [], "行🎮": [low, null, high], "alias": [low, null, high]}
	var storage_detached := false
	if stored == stored_exact:
		stored["行🎮"][1] = 42
		storage_detached = stored["alias"][1] == null and resource.get(name) == stored_exact
	var storage_refused := true
	for bad in bad_rows:
		resource.set(name, bad)
		storage_refused = storage_refused and resource.get(name) == stored_exact
	cycle.clear()
	var path := "user://p5-270-bounded-nullable-long-row-map-%d.tres" % OS.get_process_id()
	var saved := ResourceSaver.save(resource, path) == OK
	var loaded := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE) if saved else null
	var from_disk: Variant = loaded.get(name) if loaded != null else null
	var persisted: bool = (from_disk == stored_exact and _typed_long_row_map_shape(from_disk)
		and typeof(from_disk["行🎮"][0]) == TYPE_INT and typeof(from_disk["行🎮"][1]) == TYPE_NIL)
	var cleaned := saved and DirAccess.remove_absolute(path) == OK
	print("EXTENSION_BOUNDED_NULLABLE_LONG_ROW_MAP_STORAGE defaults=", defaults, " detached=", storage_detached,
		" limits=", storage_limits, " refused=", storage_refused, " persisted=", persisted, " cleaned=", cleaned)
	_check(defaults and storage_detached and storage_limits and storage_refused and persisted and cleaned,
		"storage-only nullable Long row map lost default, isolation, limits, refusal or persistence")

func _bounded_int_key_nullable_long_row_map() -> void:
	var resource := Resource.new()
	resource.set_script(load("res://scripts/kotlin_resource_lifecycle.kt"))
	var name := &"editableIndexedLongRowMap"
	var low := -9223372036854775807 - 1
	var high := 9223372036854775807
	var shared := [low, null, high]
	var adjacent := 9007199254740992
	var rows: Dictionary[int, Array] = {low: [], high: [0], adjacent: shared, adjacent + 1: shared}
	var returned: Variant = resource.call("kotlin_int_key_nullable_long_row_map", rows)
	var empty: Variant = resource.call("kotlin_int_key_nullable_long_row_map", {})
	var exact: bool = (returned is Dictionary and empty is Dictionary
		and returned == {low: [], high: [0], adjacent: [high, null, low], adjacent + 1: [high, null, low]}
		and empty.is_empty() and empty.get_typed_key_builtin() == TYPE_INT
		and empty.get_typed_value_builtin() == TYPE_ARRAY and _typed_long_row_map_shape(returned, TYPE_INT))
	var detached := false
	if exact:
		returned[adjacent][1] = 99
		detached = shared[1] == null and returned[adjacent + 1][1] == null
	var bounded_row := []
	bounded_row.resize(256)
	bounded_row[255] = high
	var bounded_rows := {}
	for i in range(256):
		bounded_rows[i] = []
	bounded_rows[0] = bounded_row
	var at_limit: Variant = resource.call("kotlin_int_key_nullable_long_row_map", bounded_rows)
	var limits: bool = (at_limit is Dictionary and at_limit.size() == 256 and at_limit[0][0] == high
		and resource.call("kotlin_oversized_int_key_nullable_long_row_map") == null)
	resource.set(name, bounded_rows)
	var storage_limits: bool = resource.get(name) == bounded_rows
	bounded_rows[0] = []
	bounded_rows[256] = []
	bounded_row.append(low)
	var cycle := []
	cycle.append(cycle)
	var bad_rows: Array = [{"0": [null]}, {1.0: [null]}, {0: null}, {0: PackedInt64Array([0])},
		{0: [1.0]}, {0: [true]}, {0: cycle}, {0: bounded_row}, bounded_rows]
	var before := _invalid_argument_count()
	var refused := true
	for bad in bad_rows:
		refused = resource.callv("kotlin_int_key_nullable_long_row_map", [bad]) == null and refused
	refused = refused and _invalid_argument_count() == before + bad_rows.size()
	print("EXTENSION_BOUNDED_INT_KEY_NULLABLE_LONG_ROW_MAP exact=", exact, " detached=", detached,
		" limits=", limits, " refused=", refused)
	_check(exact and detached and limits and refused, "nested nullable Long row map lost types, isolation, limits or refusal")

	var expected := {-17: [-17, null, high], 0: []}
	var revert: Variant = resource.property_get_revert(name)
	var defaults: bool = (resource.property_can_revert(name) and revert == expected
		and _typed_long_row_map_shape(revert, TYPE_INT))
	if defaults:
		revert[-17][1] = 99
		defaults = resource.property_get_revert(name) == expected
	resource.set(name, rows)
	shared[1] = 99
	var stored: Variant = resource.get(name)
	var stored_exact := {low: [], high: [0], adjacent: [low, null, high], adjacent + 1: [low, null, high]}
	var storage_detached := false
	if stored == stored_exact:
		stored[adjacent][1] = 42
		storage_detached = stored[adjacent + 1][1] == null and resource.get(name) == stored_exact
	var storage_refused := true
	for bad in bad_rows:
		resource.set(name, bad)
		storage_refused = storage_refused and resource.get(name) == stored_exact
	cycle.clear()
	var path := "user://p5-271-bounded-int-key-nullable-long-row-map-%d.tres" % OS.get_process_id()
	var saved := ResourceSaver.save(resource, path) == OK
	var loaded := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE) if saved else null
	var from_disk: Variant = loaded.get(name) if loaded != null else null
	var persisted: bool = (from_disk == stored_exact and _typed_long_row_map_shape(from_disk, TYPE_INT)
		and typeof(from_disk[adjacent][0]) == TYPE_INT and typeof(from_disk[adjacent][1]) == TYPE_NIL)
	var cleaned := saved and DirAccess.remove_absolute(path) == OK
	print("EXTENSION_BOUNDED_INT_KEY_NULLABLE_LONG_ROW_MAP_STORAGE defaults=", defaults, " detached=", storage_detached,
		" limits=", storage_limits, " refused=", storage_refused, " persisted=", persisted, " cleaned=", cleaned)
	_check(defaults and storage_detached and storage_limits and storage_refused and persisted and cleaned,
		"storage-only nullable Long row map lost default, isolation, limits, refusal or persistence")

func _nonnull_scalar_rows() -> void:
	var resource := Resource.new()
	resource.set_script(load("res://scripts/kotlin_resource_lifecycle.kt"))
	var storage := true
	for name in [&"booleanRowStorage", &"packedStringRowStorage"]:
		var found := false
		for info in resource.get_property_list():
			if info.name == name:
				var hint := "godot_kotlin:nonnull_boolean_rows" if name == &"booleanRowStorage" else "godot_kotlin:packed_string_rows"
				found = ((int(info.usage) & (PROPERTY_USAGE_STORAGE | PROPERTY_USAGE_EDITOR)) == PROPERTY_USAGE_STORAGE
					and info.hint_string == hint)
		storage = storage and found
	var boolean_default := [[true, false], []]
	var string_default: Array[PackedStringArray] = [PackedStringArray(["行🎮", ""]), PackedStringArray()]
	var defaults: bool = resource.property_get_revert("booleanRowStorage") == boolean_default and resource.property_get_revert("packedStringRowStorage") == string_default
	var shared := [true, false]
	var booleans := [shared, shared, []]
	var boolean_expected := [[true, false], [true, false], []]
	var boolean_result: Variant = resource.call("kotlin_boolean_rows", booleans)
	var exact: bool = (boolean_result == [[], [true, false], [true, false]] and boolean_result.get_typed_builtin() == TYPE_ARRAY
		and boolean_result[1].get_typed_builtin() == TYPE_BOOL)
	boolean_result[1][0] = false
	var detached: bool = shared[0] and boolean_result[2][0]
	resource.set("booleanRowStorage", booleans)
	shared[0] = false
	detached = detached and resource.get("booleanRowStorage") == boolean_expected
	var packed := PackedStringArray(["猫🎮", "quote\"\nnext", ""])
	var strings: Array[PackedStringArray] = [packed, packed, PackedStringArray()]
	var string_expected: Array[PackedStringArray] = [packed.duplicate(), packed.duplicate(), PackedStringArray()]
	var string_result: Variant = resource.call("kotlin_packed_string_rows", strings)
	var packed_abi: bool = string_result == [PackedStringArray(), packed, packed] and string_result.get_typed_builtin() == TYPE_PACKED_STRING_ARRAY and string_result[1] is PackedStringArray
	string_result[1][0] = "changed"
	detached = detached and string_result[2][0] == "猫🎮" and packed[0] == "猫🎮"
	resource.set("packedStringRowStorage", strings)
	packed[0] = "source changed"
	var snapshot: Variant = resource.get("packedStringRowStorage")
	snapshot[0][0] = "snapshot changed"
	detached = detached and snapshot[1][0] == "猫🎮" and resource.get("packedStringRowStorage") == string_expected
	var before := _invalid_argument_count()
	var refused: bool = (resource.callv("kotlin_boolean_rows", [[[null]]]) == null
		and resource.callv("kotlin_boolean_rows", [[[0]]]) == null
		and resource.callv("kotlin_packed_string_rows", [[["wrong shape"]]]) == null
		and _invalid_argument_count() == before + 3)
	for bad in [[[null]], [[1]], [null], [PackedByteArray([1])]]:
		resource.set("booleanRowStorage", bad)
		refused = refused and resource.get("booleanRowStorage") == boolean_expected
	for bad in [[["wrong shape"]], [null], [PackedByteArray([1])]]:
		resource.set("packedStringRowStorage", bad)
		refused = refused and resource.get("packedStringRowStorage") == string_expected
	var boolean_row := []
	boolean_row.resize(256)
	boolean_row.fill(true)
	var strings_row := PackedStringArray()
	strings_row.resize(256)
	strings_row.fill("行🎮")
	var string_limit: Array[PackedStringArray] = [strings_row]
	resource.set("booleanRowStorage", [boolean_row])
	resource.set("packedStringRowStorage", string_limit)
	var limits: bool = resource.get("booleanRowStorage") == [boolean_row] and resource.get("packedStringRowStorage") == string_limit
	boolean_row.append(false)
	strings_row.append("over")
	var too_long: Array[PackedStringArray] = [strings_row]
	resource.set("booleanRowStorage", [boolean_row])
	resource.set("packedStringRowStorage", too_long)
	limits = limits and resource.get("booleanRowStorage")[0].size() == 256 and resource.get("packedStringRowStorage")[0].size() == 256
	resource.set("booleanRowStorage", boolean_expected)
	resource.set("packedStringRowStorage", string_expected)
	var path := "user://p5-288-nonnull-scalar-rows-%d.tres" % OS.get_process_id()
	var saved := ResourceSaver.save(resource, path) == OK
	var loaded := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE) if saved else null
	var persisted: bool = (loaded != null and loaded.get("booleanRowStorage") == boolean_expected
		and loaded.get("packedStringRowStorage") == string_expected and loaded.get("packedStringRowStorage").get_typed_builtin() == TYPE_PACKED_STRING_ARRAY)
	var cleaned := saved and DirAccess.remove_absolute(path) == OK
	print("EXTENSION_NONNULL_SCALAR_ROWS storage_only=", storage, " defaults=", defaults, " exact=", exact,
		" packed_abi=", packed_abi, " detached=", detached, " limits=", limits, " refused=", refused, " persisted=", persisted, " cleaned=", cleaned)
	_check(storage and defaults and exact and packed_abi and detached and limits and refused and persisted and cleaned,
		"nonnullable Boolean rows or packed String row storage lost shape, isolation, limits, refusal or persistence")

func _bounded_boolean_row_maps() -> void:
	var resource := Resource.new()
	resource.set_script(load("res://scripts/kotlin_resource_lifecycle.kt"))
	var adjacent := 9007199254740992
	var high := 9223372036854775807
	var low := -9223372036854775807 - 1
	var cases := [
		["namedBooleanRows", "kotlin_named_boolean_rows", TYPE_STRING, false, "行🎮", "alias", "", &"wrong", ""],
		["namedNullableBooleanRows", "kotlin_named_nullable_boolean_rows", TYPE_STRING, true, "行🎮", "alias", "", &"wrong", ""],
		["indexedBooleanRows", "kotlin_indexed_boolean_rows", TYPE_INT, false, adjacent + 1, adjacent, 0, "wrong", ""],
		["indexedNullableBooleanRows", "kotlin_indexed_nullable_boolean_rows", TYPE_INT, true, adjacent + 1, adjacent, 0, "wrong", ""],
		# P5-296 — Inspector-enabled spellings of the same four types: same methods, same writers, different hint.
		["editableNamedNonnullBooleanRowMap", "kotlin_named_boolean_rows", TYPE_STRING, false, "行🎮", "alias", "", &"wrong",
			"godot_kotlin:nonnull_boolean_string_row_map"],
		["editableNamedBooleanRowMap", "kotlin_named_nullable_boolean_rows", TYPE_STRING, true, "行🎮", "alias", "", &"wrong",
			"godot_kotlin:nullable_boolean_string_row_map"],
		["editableIndexedNonnullBooleanRowMap", "kotlin_indexed_boolean_rows", TYPE_INT, false, adjacent + 1, adjacent, 0, "wrong",
			"godot_kotlin:nonnull_boolean_key_row_map"],
		["editableIndexedBooleanRowMap", "kotlin_indexed_nullable_boolean_rows", TYPE_INT, true, adjacent + 1, adjacent, 0, "wrong",
			"godot_kotlin:nullable_boolean_key_row_map"],
	]
	var storage := true
	var defaults := true
	var exact := true
	var detached := true
	var bounds := true
	var refused := true
	var before := _invalid_argument_count()
	var refusals := 0
	var expected_saved := {}
	for row_case in cases:
		var name: String = row_case[0]
		var method: String = row_case[1]
		var key_type: int = row_case[2]
		var nullable: bool = row_case[3]
		var key: Variant = row_case[4]
		var alias: Variant = row_case[5]
		var empty_key: Variant = row_case[6]
		var wrong_key: Variant = row_case[7]
		var inspector_hint: String = row_case[8]
		var row_type := TYPE_NIL if nullable else TYPE_BOOL
		var initial := {key: [true, null, false] if nullable else [true, false], empty_key: []}
		var meta_found := false
		for info in resource.get_property_list():
			if info.name == name:
				var hint := "int;Array" if key_type == TYPE_INT else "String;Array"
				meta_found = (info.type == TYPE_DICTIONARY
					and info.hint == (PROPERTY_HINT_DICTIONARY_TYPE if inspector_hint.is_empty() else PROPERTY_HINT_NONE)
					and info.hint_string == (hint if inspector_hint.is_empty() else inspector_hint)
					and (int(info.usage) & (PROPERTY_USAGE_STORAGE | PROPERTY_USAGE_EDITOR)) == PROPERTY_USAGE_STORAGE)
		storage = storage and meta_found
		var revert: Dictionary = resource.property_get_revert(name)
		defaults = defaults and revert == initial and _typed_long_row_map_shape(revert, key_type, row_type)
		var shared := [false, null, true] if nullable else [false, true]
		var input := {key: shared, alias: shared, empty_key: []}
		if key_type == TYPE_INT:
			input[high] = [true]
			input[low] = [false]
		var expected := input.duplicate(true)
		var reversed := {}
		for entry_key in expected:
			var row: Array = expected[entry_key].duplicate()
			row.reverse()
			reversed[entry_key] = row
		var returned: Dictionary = resource.call(method, input)
		var empty: Dictionary = resource.call(method, {})
		exact = (exact and returned == reversed and _typed_long_row_map_shape(returned, key_type, row_type)
			and empty.is_empty() and _typed_long_row_map_shape(empty, key_type, row_type))
		returned[key][0] = false
		resource.set(name, input)
		shared[0] = true
		var snapshot: Dictionary = resource.get(name)
		snapshot[key][0] = true
		detached = (detached and returned[alias][0] == true and snapshot[alias][0] == false
			and resource.get(name) == expected)
		var row_at_limit := []
		row_at_limit.resize(256)
		row_at_limit.fill(false)
		var at_limit := {}
		for index in 256:
			var boundary_key: Variant = index if key_type == TYPE_INT else str(index)
			at_limit[boundary_key] = row_at_limit if index == 255 else []
		var limit_result: Dictionary = resource.call(method, at_limit)
		bounds = bounds and limit_result == at_limit and _typed_long_row_map_shape(limit_result, key_type, row_type)
		var extra_key: Variant = 256 if key_type == TYPE_INT else "256"
		at_limit[extra_key] = []
		row_at_limit = row_at_limit.duplicate()
		row_at_limit.append(false)
		var wrong_cell: Variant = 0 if nullable else null
		var wrong_argument := {key: [true], alias: [wrong_cell]}
		var wrong_key_argument := {key: [true], wrong_key: [false]}
		# Same Kotlin methods as the stock spellings: re-refusing would only add ERROR lines to the pinned count.
		if inspector_hint.is_empty():
			refused = resource.callv(method, [wrong_argument]) == null and refused
			refused = resource.callv(method, [wrong_key_argument]) == null and refused
			refusals += 2
		var cycle := []
		cycle.append(cycle)
		for bad in [wrong_argument, wrong_key_argument, {key: [1]}, {key: [1.0]}, {key: null},
				{key: PackedByteArray([1])}, {key: cycle}, {key: row_at_limit}, at_limit]:
			resource.set(name, bad)
			refused = refused and resource.get(name) == expected
		cycle.clear()
		expected_saved[name] = [expected, key_type, row_type]
	refused = refused and _invalid_argument_count() == before + refusals
	bounds = (bounds and resource.call("kotlin_oversized_named_boolean_rows") == null
		and resource.call("kotlin_oversized_indexed_nullable_boolean_rows") == null)
	var path := "user://p5-294-boolean-row-maps-%d.tres" % OS.get_process_id()
	var saved := ResourceSaver.save(resource, path) == OK
	var loaded := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE) if saved else null
	var persisted: bool = loaded != null
	for name in expected_saved:
		if not persisted:
			break
		var value: Dictionary = loaded.get(name)
		var entry: Array = expected_saved[name]
		persisted = value == entry[0] and _typed_long_row_map_shape(value, entry[1], entry[2])
	var cleaned := saved and DirAccess.remove_absolute(path) == OK
	print("EXTENSION_BOOLEAN_ROW_MAPS storage_only=", storage, " defaults=", defaults, " exact=", exact,
		" detached=", detached, " bounds=", bounds, " refused=", refused, " persisted=", persisted, " cleaned=", cleaned)
	_check(storage and defaults and exact and detached and bounds and refused and persisted and cleaned,
		"Boolean row maps lost types, detached ownership, refusal, bounds or storage")

func _bounded_string_row_maps() -> void:
	var resource := Resource.new()
	var original: WeakRef = weakref(resource)
	resource.set_script(load("res://scripts/kotlin_resource_lifecycle.kt"))
	var adjacent := 9007199254740992
	var cases := [
		["editableNamedStringRowMap", "kotlin_named_string_row_map", false, false],
		["editableNamedNullableStringRowMap", "kotlin_named_nullable_string_row_map", false, true],
		["editableIndexedStringRowMap", "kotlin_indexed_string_row_map", true, false],
		["editableIndexedNullableStringRowMap", "kotlin_indexed_nullable_string_row_map", true, true],
		["editableEnumStringRowMap", "kotlin_enum_string_row_map", true, false, ERR_BUSY],
		["editableEnumNullableStringRowMap", "kotlin_enum_nullable_string_row_map", true, true, ERR_BUSY],
		["editableFlagsStringRowMap", "kotlin_flags_string_row_map", true, false, ImageFormatLoader.FLAG_CONVERT_COLORS, ImageFormatLoader.FLAG_FORCE_LINEAR],
		["editableFlagsNullableStringRowMap", "kotlin_flags_nullable_string_row_map", true, true, ImageFormatLoader.FLAG_CONVERT_COLORS, ImageFormatLoader.FLAG_FORCE_LINEAR],
	]
	var exact := true
	var detached := true
	var refused := true
	var bounded := true
	var expected_saved := {}
	for row_case in cases:
		var name: String = row_case[0]
		var method: String = row_case[1]
		var integer_keys: bool = row_case[2]
		var nullable: bool = row_case[3]
		var key: Variant = adjacent + 1 if integer_keys else "行🎮"
		var other: Variant = adjacent if integer_keys else "a:\"雪\\\n"
		var empty_key: Variant = 0 if integer_keys else ""
		var bad_key: Variant = "invalid" if integer_keys else &"invalid"
		var key_type := TYPE_INT if integer_keys else TYPE_STRING
		var cell_type := TYPE_NIL if nullable else TYPE_STRING
		var default_cells := ["é", null, "☃"] if nullable else ["é", "☃"]
		var default_key: Variant = row_case[4] if row_case.size() >= 5 else key
		var default_empty: Variant = row_case[5] if row_case.size() == 6 else empty_key
		var initial := {default_key: default_cells, default_empty: []}
		var defaults: Variant = resource.property_get_revert(name)
		exact = exact and defaults == initial and _typed_long_row_map_shape(defaults, key_type, cell_type)
		var shared := ["", null, "a:\"雪\\\n"] if nullable else ["", "a:\"雪\\\n"]
		var input := {key: shared, other: shared, empty_key: []}
		var expected := input.duplicate(true)
		var reversed := shared.duplicate()
		reversed.reverse()
		var returned: Variant = resource.call(method, input)
		var empty: Variant = resource.call(method, {})
		exact = (exact and returned == {key: reversed, other: reversed, empty_key: []}
			and _typed_long_row_map_shape(returned, key_type, cell_type)
			and empty is Dictionary and empty.is_empty() and _typed_long_row_map_shape(empty, key_type, cell_type))
		if not returned is Dictionary:
			continue
		returned[key][0] = "mutated return"
		resource.set(name, input)
		shared[0] = "mutated input"
		var snapshot: Dictionary = resource.get(name)
		snapshot[key][0] = "mutated property"
		detached = (detached and returned[other][0] == reversed[0] and snapshot[other][0] == ""
			and resource.get(name) == expected)
		var max_row := []
		max_row.resize(256)
		max_row.fill("limit")
		var max_map := {}
		for index in range(256):
			max_map[index if integer_keys else str(index)] = max_row if index == 255 else []
		bounded = bounded and resource.call(method, max_map) == max_map
		max_map[256 if integer_keys else "256"] = []
		var oversized_row := max_row.duplicate()
		oversized_row.append("")
		for bad in [{key: ["valid"], other: [1]}, {key: [&"wrong"]}, {bad_key: ["wrong"]},
				{key: PackedStringArray(["wrong"])}, {key: null}, {key: oversized_row}, max_map]:
			resource.set(name, bad)
			refused = refused and resource.get(name) == expected
		if not nullable:
			resource.set(name, {key: ["valid"], other: [null]})
			refused = refused and resource.get(name) == expected
		expected_saved[name] = [expected, key_type, cell_type]
	bounded = bounded and resource.call("kotlin_string_row_map_oversized") == null
	refused = refused and resource.call("kotlin_string_row_map_contains_nul") == null
	var path := "user://kotlin-string-row-maps-%d.tres" % OS.get_process_id()
	var saved := ResourceSaver.save(resource, path) == OK
	var loaded := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE) if saved else null
	var persisted := loaded != null and expected_saved.size() == cases.size()
	for name in expected_saved:
		if not persisted:
			break
		var stored: Variant = loaded.get(name)
		var entry: Array = expected_saved[name]
		persisted = stored == entry[0] and _typed_long_row_map_shape(stored, entry[1], entry[2])
	var loaded_ref: WeakRef = weakref(loaded)
	resource = null
	loaded = null
	var cleaned := (saved and DirAccess.remove_absolute(path) == OK and original.get_ref() == null
		and loaded_ref.get_ref() == null)
	print("EXTENSION_STRING_ROW_MAPS exact=", exact, " detached=", detached, " bounded=", bounded,
		" refused=", refused, " persisted=", persisted, " cleaned=", cleaned)
	_check(exact and detached and bounded and refused and persisted and cleaned,
		"String row maps lost type, detached copies, bounds, refusal, persistence or cleanup")

func _bounded_enum_row_maps(nullable_cells: bool = true) -> void:
	var resource := Resource.new()
	resource.set_script(load("res://scripts/kotlin_resource_lifecycle.kt"))
	var mask := ImageFormatLoader.FLAG_CONVERT_COLORS | ImageFormatLoader.FLAG_FORCE_LINEAR
	var adjacent := 9007199254740992
	var high := 9223372036854775807
	var low := -9223372036854775807 - 1
	var cases := [
		["editableNamedErrorRowMap", "emptyNamedErrorRows", "kotlin_echo_named_error_rows", TYPE_STRING,
			"行🎮", "alias", "", ERR_BUSY, ERR_UNAVAILABLE, {&"wrong": [null]}],
		["editableIndexedFlagRowMap", "emptyIndexedFlagRows", "kotlin_echo_indexed_flag_rows", TYPE_INT,
			adjacent + 1, adjacent, 0, mask, high, {"wrong": [null]}],
	]
	if not nullable_cells:
		cases = [
			["editableNamedNonnullErrorRowMap", "emptyNamedNonnullErrorRowMap", "kotlin_echo_named_nonnull_error_rows", TYPE_STRING,
				"行🎮", "alias", "", ERR_BUSY, ERR_UNAVAILABLE, {&"wrong": [ERR_BUSY]}],
			["editableIndexedNonnullFlagRowMap", "emptyIndexedNonnullFlagRowMap", "kotlin_echo_indexed_nonnull_flag_rows", TYPE_INT,
				adjacent + 1, adjacent, 0, mask, high, {"wrong": [mask]}],
		]
	var row_type := TYPE_NIL if nullable_cells else TYPE_INT
	var storage := true
	var defaults := true
	var exact := true
	var detached := true
	var limits := true
	var refused := true
	var before := _invalid_argument_count()
	var expected_saved := {}
	for row_case in cases:
		var name: String = row_case[0]
		var empty_name: String = row_case[1]
		var method: String = row_case[2]
		var key_type: int = row_case[3]
		var key: Variant = row_case[4]
		var alias: Variant = row_case[5]
		var empty_key: Variant = row_case[6]
		var initial := {key: [row_case[7], null] if nullable_cells else [row_case[7]], empty_key: []}
		var meta_found := false
		for info in resource.get_property_list():
			if info.name == name:
				var nullability := "nullable" if nullable_cells else "nonnull"
				var key_kind := "key" if key_type == TYPE_INT else "string"
				var expected_hint := "godot_kotlin:%s_int64_%s_row_map" % [nullability, key_kind]
				meta_found = (info.hint_string == expected_hint
					and (int(info.usage) & (PROPERTY_USAGE_STORAGE | PROPERTY_USAGE_EDITOR)) == PROPERTY_USAGE_STORAGE)
		storage = storage and meta_found
		var revert: Dictionary = resource.property_get_revert(name)
		var empty_default: Dictionary = resource.property_get_revert(empty_name)
		defaults = (defaults and revert == initial and _typed_long_row_map_shape(revert, key_type, row_type)
			and empty_default.is_empty() and _typed_long_row_map_shape(empty_default, key_type, row_type))
		var shared := [row_case[8], null, low] if nullable_cells else [row_case[8], low]
		var shared_cell: Variant = shared[1]
		var input := {key: shared, alias: shared, empty_key: []}
		var expected := {key: shared.duplicate(), alias: shared.duplicate(), empty_key: []}
		var returned: Dictionary = resource.call(method, input)
		var empty_result: Dictionary = resource.call(method, {})
		exact = (exact and returned == expected and _typed_long_row_map_shape(returned, key_type, row_type)
			and empty_result.is_empty() and _typed_long_row_map_shape(empty_result, key_type, row_type))
		returned[key][1] = 99
		resource.set(name, input)
		shared[1] = 42
		var snapshot: Dictionary = resource.get(name)
		snapshot[key][1] = 7
		detached = detached and returned[alias][1] == shared_cell and snapshot[alias][1] == shared_cell and resource.get(name) == expected
		var invalid_argument: Dictionary = row_case[9] if nullable_cells else {key: [null]}
		refused = resource.callv(method, [invalid_argument]) == null and refused
		var long_row := []
		long_row.resize(256)
		if not nullable_cells:
			long_row.fill(0)
		long_row[255] = high
		var at_limit: Dictionary = resource.call(method, {key: long_row})
		limits = limits and at_limit.get(key) == long_row
		long_row.append(low)
		var cycle := []
		cycle.append(cycle)
		var invalid_rows: Array = [row_case[9], {key: [true]}, {key: [1.0]}, {key: null}, {key: cycle}, {key: long_row}]
		if not nullable_cells:
			invalid_rows.append({key: [null]})
		for bad in invalid_rows:
			resource.set(name, bad)
			refused = refused and resource.get(name) == expected
		cycle.clear()
		expected_saved[name] = expected
	refused = refused and _invalid_argument_count() == before + 2
	var read_cells := "kotlin_enum_row_map_cells" if nullable_cells else "kotlin_nonnull_enum_row_map_cells"
	exact = exact and resource.call(read_cells) == "%d;%d" % [ERR_UNAVAILABLE, high]
	var path := "user://p5-293-enum-row-maps-%d-%d.tres" % [OS.get_process_id(), int(nullable_cells)]
	var saved := ResourceSaver.save(resource, path) == OK
	var loaded := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE) if saved else null
	var persisted: bool = loaded != null
	for name in expected_saved:
		if not persisted:
			break
		var value: Dictionary = loaded.get(name)
		var key_type := TYPE_INT if name.begins_with("editableIndexed") else TYPE_STRING
		persisted = value == expected_saved[name] and _typed_long_row_map_shape(value, key_type, row_type)
	var cleaned := saved and DirAccess.remove_absolute(path) == OK
	var marker := "EXTENSION_NULLABLE_ENUM_ROW_MAPS" if nullable_cells else "EXTENSION_NONNULL_ENUM_ROW_MAPS"
	print(marker, " storage_only=", storage, " defaults=", defaults, " exact=", exact,
		" detached=", detached, " limits=", limits, " refused=", refused, " persisted=", persisted, " cleaned=", cleaned)
	_check(storage and defaults and exact and detached and limits and refused and persisted and cleaned,
		"generated enum row maps lost types, detached ownership, refusal, limits or storage")

func _typed_long_row_map_shape(value: Dictionary, key_type: int = TYPE_STRING, row_type: int = TYPE_NIL) -> bool:
	if value.get_typed_key_builtin() != key_type or value.get_typed_value_builtin() != TYPE_ARRAY:
		return false
	for row in value.values():
		if row.get_typed_builtin() != row_type:
			return false
	return true

func _bounded_long_row_map() -> void:
	var resource := Resource.new()
	resource.set_script(load("res://scripts/kotlin_resource_lifecycle.kt"))
	var low := -9223372036854775807 - 1
	var high := 9223372036854775807
	var shared: Array[int] = [low, high]
	var rows: Dictionary[String, Array] = {"": [], "行🎮": shared, "alias": shared}
	var returned: Variant = resource.call("kotlin_long_row_map", rows)
	var empty: Variant = resource.call("kotlin_long_row_map", {})
	var exact: bool = (returned == {"": [], "行🎮": [high, low], "alias": [high, low]}
		and returned.get_typed_key_builtin() == TYPE_STRING and returned.get_typed_value_builtin() == TYPE_ARRAY
		and empty.is_empty() and empty.get_typed_key_builtin() == TYPE_STRING and empty.get_typed_value_builtin() == TYPE_ARRAY)
	for row in returned.values():
		exact = exact and row.get_typed_builtin() == TYPE_INT
	returned["行🎮"][0] = 99
	var detached: bool = shared == [low, high] and returned["alias"] == [high, low]
	var bounded_row := []
	bounded_row.resize(256)
	bounded_row.fill(high)
	var bounded_rows := {}
	for i in range(256):
		bounded_rows[str(i)] = []
	bounded_rows["0"] = bounded_row
	var at_limit: Variant = resource.call("kotlin_long_row_map", bounded_rows)
	var limits: bool = (at_limit.size() == 256 and at_limit["0"] == bounded_row
		and resource.call("kotlin_oversized_long_row_map") == null)
	bounded_rows["0"] = []
	bounded_rows["256"] = []
	bounded_row.append(low)
	var cycle := []
	cycle.append(cycle)
	var before := _invalid_argument_count()
	var refused := true
	for bad in [{&"name": []}, {1: []}, {"row": null}, {"row": PackedInt64Array([0])},
		{"row": [1.0]}, {"row": cycle}, {"row": bounded_row}, bounded_rows]:
		refused = resource.callv("kotlin_long_row_map", [bad]) == null and refused
	cycle.clear()
	refused = refused and _invalid_argument_count() == before + 8
	print("EXTENSION_BOUNDED_LONG_ROW_MAP exact=", exact, " detached=", detached, " limits=", limits, " refused=", refused)
	_check(exact and detached and limits and refused, "nested Long row map lost shape, isolation, limits or refusal")

func _bounded_int_key_long_row_map() -> void:
	var resource := Resource.new()
	resource.set_script(load("res://scripts/kotlin_resource_lifecycle.kt"))
	var low := -9223372036854775807 - 1
	var high := 9223372036854775807
	var adjacent := 9007199254740992
	var shared: Array[int] = [low, high]
	var rows: Dictionary[int, Array] = {low: [], high: [adjacent], adjacent: shared, adjacent + 1: shared}
	var returned: Variant = resource.call("kotlin_int_key_long_row_map", rows)
	var empty: Variant = resource.call("kotlin_int_key_long_row_map", {})
	var exact: bool = (returned == {low: [], high: [adjacent], adjacent: [high, low], adjacent + 1: [high, low]}
		and returned.get_typed_key_builtin() == TYPE_INT and returned.get_typed_value_builtin() == TYPE_ARRAY
		and empty.is_empty() and empty.get_typed_key_builtin() == TYPE_INT and empty.get_typed_value_builtin() == TYPE_ARRAY)
	for row in returned.values():
		exact = exact and row.get_typed_builtin() == TYPE_INT
	returned[adjacent][0] = 99
	var detached: bool = shared == [low, high] and returned[adjacent + 1] == [high, low]
	var bounded_row := []
	bounded_row.resize(256)
	bounded_row.fill(high)
	var bounded_rows := {}
	for i in range(256):
		bounded_rows[i] = []
	bounded_rows[0] = bounded_row
	var at_limit: Variant = resource.call("kotlin_int_key_long_row_map", bounded_rows)
	var limits: bool = (at_limit.size() == 256 and at_limit[0] == bounded_row
		and resource.call("kotlin_oversized_int_key_long_row_map") == null)
	bounded_rows[0] = []
	bounded_rows[256] = []
	bounded_row.append(low)
	var cycle := []
	cycle.append(cycle)
	var before := _invalid_argument_count()
	var refused := true
	for bad in [{"0": []}, {1.0: []}, {true: []}, {0: null}, {0: PackedInt64Array([0])},
		{0: [1.0]}, {0: cycle}, {0: bounded_row}, bounded_rows]:
		refused = resource.callv("kotlin_int_key_long_row_map", [bad]) == null and refused
	cycle.clear()
	refused = refused and _invalid_argument_count() == before + 9
	print("EXTENSION_BOUNDED_INT_KEY_LONG_ROW_MAP exact=", exact, " detached=", detached, " limits=", limits, " refused=", refused)
	_check(exact and detached and limits and refused, "nested Long row map lost Int64 keys, isolation, limits or refusal")

func _nonnull_int64_row_inspector_metadata() -> void:
	var resource := Resource.new()
	resource.set_script(load("res://scripts/kotlin_resource_lifecycle.kt"))
	var expected := {"editableLongRows": "godot_kotlin:nonnull_int64_rows",
		"editableNamedNonnullLongRowMap": "godot_kotlin:nonnull_int64_string_row_map",
		"editableIndexedNonnullLongRowMap": "godot_kotlin:nonnull_int64_key_row_map"}
	for info in resource.get_property_list():
		if info.name in expected and info.hint_string == expected[info.name] and (int(info.usage) & (PROPERTY_USAGE_STORAGE | PROPERTY_USAGE_EDITOR)) == PROPERTY_USAGE_STORAGE:
			expected.erase(info.name)
	var storage_only := expected.is_empty()
	print("EXTENSION_EXACT_INT64_NONNULL_ROWS storage_only=", storage_only)
	_check(storage_only, "nonnullable Int64 Inspector opt-in changed storage metadata")

func _bounded_long_row_storage() -> void:
	var resource := Resource.new()
	resource.set_script(load("res://scripts/kotlin_resource_lifecycle.kt"))
	var initial: Array = resource.get("editableLongRows")
	var revert: Array = resource.property_get_revert("editableLongRows")
	var expected := [[-17, 9223372036854775807], []]
	var defaults: bool = (initial == expected and revert == expected and initial.get_typed_builtin() == TYPE_ARRAY
		and initial[0].get_typed_builtin() == TYPE_INT and initial[1].get_typed_builtin() == TYPE_INT)
	initial[0][0] = 99
	revert[0].clear()
	var detached: bool = resource.get("editableLongRows") == expected and resource.property_get_revert("editableLongRows") == expected
	var low := -9223372036854775807 - 1
	var high := 9223372036854775807
	var shared := [low, high]
	var input_rows := [shared, [], shared]
	resource.set("editableLongRows", input_rows)
	shared[0] = 99
	var stored: Array = resource.get("editableLongRows")
	stored[0][0] = 42
	var exact := [[low, high], [], [low, high]]
	detached = detached and resource.get("editableLongRows") == exact and stored[2] == [low, high]
	var long_row := []
	long_row.resize(257)
	long_row.fill(0)
	var too_many_rows := []
	too_many_rows.resize(257)
	too_many_rows.fill([])
	var cycle := []
	cycle.append(cycle)
	var refused := true
	for bad in [null, [0], [PackedInt64Array([0])], [[1.0]], [[null]], cycle, [long_row], too_many_rows]:
		resource.set("editableLongRows", bad)
		refused = refused and resource.get("editableLongRows") == exact
	cycle.clear()
	var path := "user://p5-265-bounded-long-row-storage-%d.tres" % OS.get_process_id()
	var saved := ResourceSaver.save(resource, path) == OK
	var loaded := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE) if saved else null
	var from_disk: Variant = loaded.get("editableLongRows") if loaded != null else null
	var persisted: bool = (from_disk == exact and from_disk.get_typed_builtin() == TYPE_ARRAY
		and from_disk[0].get_typed_builtin() == TYPE_INT and from_disk[1].get_typed_builtin() == TYPE_INT)
	var cleaned := DirAccess.remove_absolute(path) == OK
	print("EXTENSION_BOUNDED_LONG_ROW_STORAGE defaults=", defaults, " detached=", detached, " refused=", refused,
		" persisted=", persisted, " cleaned=", cleaned)
	_check(defaults and detached and refused and persisted and cleaned, "storage-only Long rows lost type, isolation, refusal or persistence")

func _bounded_nullable_long_row_storage() -> void:
	var resource := Resource.new()
	resource.set_script(load("res://scripts/kotlin_resource_lifecycle.kt"))
	var name := &"nullableLongRowStorage"
	var low := -9223372036854775807 - 1
	var high := 9223372036854775807
	var expected := [[-17, null, high], []]
	var initial: Variant = resource.get(name)
	var revert: Variant = resource.property_get_revert(name)
	var defaults: bool = (initial is Array and revert is Array and initial == expected and revert == expected
		and initial.get_typed_builtin() == TYPE_ARRAY and initial[0].get_typed_builtin() == TYPE_NIL
		and initial[1].get_typed_builtin() == TYPE_NIL and resource.property_can_revert(name))
	var detached := false
	if defaults:
		initial[0][1] = 99
		revert[0].clear()
		detached = resource.get(name) == expected and resource.property_get_revert(name) == expected
	var bounded_row := []
	bounded_row.resize(256)
	bounded_row[255] = high
	var bounded_rows := []
	bounded_rows.resize(256)
	bounded_rows.fill([])
	bounded_rows[0] = bounded_row
	resource.set(name, bounded_rows)
	var limits: bool = resource.get(name) == bounded_rows
	bounded_rows[0] = []
	bounded_rows.append([])
	bounded_row.append(low)
	var shared := [low, null, high]
	resource.set(name, [shared, [], shared])
	shared[1] = 99
	var stored: Variant = resource.get(name)
	var exact := [[low, null, high], [], [low, null, high]]
	if stored == exact:
		stored[0][1] = 42
		detached = detached and resource.get(name) == exact and stored[2] == [low, null, high]
	else:
		detached = false
	var cycle := []
	cycle.append(cycle)
	var refused := true
	for bad in [null, [null], [PackedInt64Array([0])], [[1.0]], [[true]], cycle, [bounded_row], bounded_rows]:
		resource.set(name, bad)
		refused = refused and resource.get(name) == exact
	cycle.clear()
	var path := "user://p5-269-bounded-nullable-long-row-storage-%d.tres" % OS.get_process_id()
	var saved := ResourceSaver.save(resource, path) == OK
	var loaded := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE) if saved else null
	var from_disk: Variant = loaded.get(name) if loaded != null else null
	var persisted: bool = (from_disk is Array and from_disk == exact and from_disk.get_typed_builtin() == TYPE_ARRAY
		and from_disk[0].get_typed_builtin() == TYPE_NIL and from_disk[1].get_typed_builtin() == TYPE_NIL
		and typeof(from_disk[0][0]) == TYPE_INT and typeof(from_disk[0][1]) == TYPE_NIL)
	var cleaned := saved and DirAccess.remove_absolute(path) == OK
	print("EXTENSION_BOUNDED_NULLABLE_LONG_ROW_STORAGE defaults=", defaults, " detached=", detached, " limits=", limits,
		" refused=", refused, " persisted=", persisted, " cleaned=", cleaned)
	_check(defaults and detached and limits and refused and persisted and cleaned,
		"storage-only nullable Long rows lost type, isolation, limits, refusal or persistence")

func _bounded_nullable_string_row_storage() -> void:
	var resource := Resource.new()
	resource.set_script(load("res://scripts/kotlin_resource_lifecycle.kt"))
	var name := &"nullableStringRowStorage"
	var left := "行🎮\nfirst"
	var right := ""
	var expected := [["行🎮", null, ""], []]
	var initial: Variant = resource.get(name)
	var revert: Variant = resource.property_get_revert(name)
	var defaults: bool = (initial is Array and revert is Array and initial == expected and revert == expected
		and initial.get_typed_builtin() == TYPE_ARRAY and initial[0].get_typed_builtin() == TYPE_NIL
		and initial[1].get_typed_builtin() == TYPE_NIL and resource.property_can_revert(name))
	var detached := false
	if defaults:
		initial[0][1] = "changed"
		revert[0].clear()
		detached = resource.get(name) == expected and resource.property_get_revert(name) == expected
	var bounded_row := []
	bounded_row.resize(256)
	bounded_row[255] = right
	var bounded_rows := []
	bounded_rows.resize(256)
	bounded_rows.fill([])
	bounded_rows[0] = bounded_row
	resource.set(name, bounded_rows)
	var limits: bool = resource.get(name) == bounded_rows
	bounded_rows[0] = []
	bounded_rows.append([])
	bounded_row.append(left)
	var shared := [left, null, right]
	resource.set(name, [shared, [], shared])
	shared[1] = "changed"
	var stored: Variant = resource.get(name)
	var exact := [[left, null, right], [], [left, null, right]]
	if stored == exact:
		stored[0][1] = "changed output"
		detached = detached and resource.get(name) == exact and stored[2] == [left, null, right]
	else:
		detached = false
	var cycle := []
	cycle.append(cycle)
	var refused := true
	for bad in [null, [null], [PackedStringArray(["packed"])], [[&"name"]], [[1]], cycle, [bounded_row], bounded_rows]:
		resource.set(name, bad)
		refused = refused and resource.get(name) == exact
	cycle.clear()
	var path := "user://p5-272-bounded-nullable-string-row-storage-%d.tres" % OS.get_process_id()
	var saved := ResourceSaver.save(resource, path) == OK
	var loaded := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE) if saved else null
	var from_disk: Variant = loaded.get(name) if loaded != null else null
	var persisted: bool = (from_disk is Array and from_disk == exact and from_disk.get_typed_builtin() == TYPE_ARRAY
		and from_disk[0].get_typed_builtin() == TYPE_NIL and from_disk[1].get_typed_builtin() == TYPE_NIL
		and typeof(from_disk[0][0]) == TYPE_STRING and typeof(from_disk[0][1]) == TYPE_NIL)
	var cleaned := saved and DirAccess.remove_absolute(path) == OK
	print("EXTENSION_BOUNDED_NULLABLE_STRING_ROW_STORAGE defaults=", defaults, " detached=", detached, " limits=", limits,
		" refused=", refused, " persisted=", persisted, " cleaned=", cleaned)
	_check(defaults and detached and limits and refused and persisted and cleaned,
		"storage-only nullable String rows lost type, isolation, limits, refusal or persistence")

func _bounded_nullable_boolean_row_storage() -> void:
	var resource := Resource.new()
	resource.set_script(load("res://scripts/kotlin_resource_lifecycle.kt"))
	var name := &"nullableBooleanRowStorage"
	var left := false
	var right := true
	var expected := [[true, null, false], []]
	var initial: Variant = resource.get(name)
	var revert: Variant = resource.property_get_revert(name)
	var defaults: bool = (initial is Array and revert is Array and initial == expected and revert == expected
		and initial.get_typed_builtin() == TYPE_ARRAY and initial[0].get_typed_builtin() == TYPE_NIL
		and initial[1].get_typed_builtin() == TYPE_NIL and resource.property_can_revert(name))
	var detached := false
	if defaults:
		initial[0][1] = false
		revert[0].clear()
		detached = resource.get(name) == expected and resource.property_get_revert(name) == expected
	var bounded_row := []
	bounded_row.resize(256)
	bounded_row[255] = right
	var bounded_rows := []
	bounded_rows.resize(256)
	bounded_rows.fill([])
	bounded_rows[0] = bounded_row
	resource.set(name, bounded_rows)
	var limits: bool = resource.get(name) == bounded_rows
	bounded_rows[0] = []
	bounded_rows.append([])
	bounded_row.append(left)
	var shared := [left, null, right]
	resource.set(name, [shared, [], shared])
	shared[1] = false
	var stored: Variant = resource.get(name)
	var exact := [[left, null, right], [], [left, null, right]]
	if stored == exact:
		stored[0][1] = true
		detached = detached and resource.get(name) == exact and stored[2] == [left, null, right]
	else:
		detached = false
	var cycle := []
	cycle.append(cycle)
	var refused := true
	for bad in [null, [null], [PackedByteArray([0])], [["false"]], [[0]], cycle, [bounded_row], bounded_rows]:
		resource.set(name, bad)
		refused = refused and resource.get(name) == exact
	cycle.clear()
	var path := "user://p5-273-bounded-nullable-boolean-row-storage-%d.tres" % OS.get_process_id()
	var saved := ResourceSaver.save(resource, path) == OK
	var loaded := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE) if saved else null
	var from_disk: Variant = loaded.get(name) if loaded != null else null
	var persisted: bool = (from_disk is Array and from_disk == exact and from_disk.get_typed_builtin() == TYPE_ARRAY
		and from_disk[0].get_typed_builtin() == TYPE_NIL and from_disk[1].get_typed_builtin() == TYPE_NIL
		and typeof(from_disk[0][0]) == TYPE_BOOL and typeof(from_disk[0][1]) == TYPE_NIL)
	var cleaned := saved and DirAccess.remove_absolute(path) == OK
	print("EXTENSION_BOUNDED_NULLABLE_BOOLEAN_ROW_STORAGE defaults=", defaults, " detached=", detached, " limits=", limits,
		" refused=", refused, " persisted=", persisted, " cleaned=", cleaned)
	_check(defaults and detached and limits and refused and persisted and cleaned,
		"storage-only nullable Boolean rows lost type, isolation, limits, refusal or persistence")

func _bounded_named_long_row_storage() -> void:
	var resource := Resource.new()
	resource.set_script(load("res://scripts/kotlin_resource_lifecycle.kt"))
	var initial: Dictionary = resource.get("editableNamedNonnullLongRowMap")
	var revert: Dictionary = resource.property_get_revert("editableNamedNonnullLongRowMap")
	var expected := {"行🎮": [-17, 9223372036854775807], "": []}
	var defaults: bool = (initial == expected and revert == expected and initial.get_typed_key_builtin() == TYPE_STRING
		and initial.get_typed_value_builtin() == TYPE_ARRAY and initial["行🎮"].get_typed_builtin() == TYPE_INT
		and initial[""].get_typed_builtin() == TYPE_INT)
	initial["行🎮"][0] = 99
	revert["行🎮"].clear()
	var detached: bool = (resource.get("editableNamedNonnullLongRowMap") == expected
		and resource.property_get_revert("editableNamedNonnullLongRowMap") == expected)
	var low := -9223372036854775807 - 1
	var high := 9223372036854775807
	var shared := [low, high]
	var input_rows := {"行🎮": shared, "": [], "alias": shared}
	resource.set("editableNamedNonnullLongRowMap", input_rows)
	shared[0] = 99
	var stored: Dictionary = resource.get("editableNamedNonnullLongRowMap")
	stored["行🎮"][0] = 42
	var exact := {"行🎮": [low, high], "": [], "alias": [low, high]}
	detached = detached and resource.get("editableNamedNonnullLongRowMap") == exact and stored["alias"] == [low, high]
	var long_row := []
	long_row.resize(257)
	long_row.fill(0)
	var too_many_rows := {}
	for i in range(257):
		too_many_rows[str(i)] = []
	var cycle := []
	cycle.append(cycle)
	var refused := true
	for bad in [null, {&"name": []}, {1: []}, {"row": null}, {"row": PackedInt64Array([0])},
		{"row": [1.0]}, {"row": cycle}, {"row": long_row}, too_many_rows]:
		resource.set("editableNamedNonnullLongRowMap", bad)
		refused = refused and resource.get("editableNamedNonnullLongRowMap") == exact
	cycle.clear()
	var path := "user://p5-266-bounded-named-long-row-storage-%d.tres" % OS.get_process_id()
	var saved := ResourceSaver.save(resource, path) == OK
	var loaded := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE) if saved else null
	var from_disk: Variant = loaded.get("editableNamedNonnullLongRowMap") if loaded != null else null
	var persisted: bool = (from_disk == exact and from_disk.get_typed_key_builtin() == TYPE_STRING
		and from_disk.get_typed_value_builtin() == TYPE_ARRAY and from_disk["行🎮"].get_typed_builtin() == TYPE_INT
		and from_disk[""].get_typed_builtin() == TYPE_INT)
	var cleaned := DirAccess.remove_absolute(path) == OK
	print("EXTENSION_BOUNDED_NAMED_LONG_ROW_STORAGE defaults=", defaults, " detached=", detached, " refused=", refused,
		" persisted=", persisted, " cleaned=", cleaned)
	_check(defaults and detached and refused and persisted and cleaned, "storage-only String-keyed rows lost type, isolation, refusal or persistence")

func _bounded_int_key_long_row_storage() -> void:
	var resource := Resource.new()
	resource.set_script(load("res://scripts/kotlin_resource_lifecycle.kt"))
	var initial: Dictionary = resource.get("editableIndexedNonnullLongRowMap")
	var revert: Dictionary = resource.property_get_revert("editableIndexedNonnullLongRowMap")
	var expected := {-17: [-17, 9223372036854775807], 0: []}
	var defaults: bool = (initial == expected and revert == expected and initial.get_typed_key_builtin() == TYPE_INT
		and initial.get_typed_value_builtin() == TYPE_ARRAY and initial[-17].get_typed_builtin() == TYPE_INT
		and initial[0].get_typed_builtin() == TYPE_INT)
	initial[-17][0] = 99
	revert[-17].clear()
	var detached: bool = (resource.get("editableIndexedNonnullLongRowMap") == expected
		and resource.property_get_revert("editableIndexedNonnullLongRowMap") == expected)
	var low := -9223372036854775807 - 1
	var high := 9223372036854775807
	var adjacent := 9007199254740992
	var shared := [low, high]
	var input_rows := {low: [], high: [high], adjacent: shared, adjacent + 1: shared}
	resource.set("editableIndexedNonnullLongRowMap", input_rows)
	shared[0] = 99
	var stored: Dictionary = resource.get("editableIndexedNonnullLongRowMap")
	stored[adjacent][0] = 42
	var exact := {low: [], high: [high], adjacent: [low, high], adjacent + 1: [low, high]}
	detached = detached and resource.get("editableIndexedNonnullLongRowMap") == exact and stored[adjacent + 1] == [low, high]
	var long_row := []
	long_row.resize(257)
	long_row.fill(0)
	var too_many_rows := {}
	for i in range(257):
		too_many_rows[i] = []
	var cycle := []
	cycle.append(cycle)
	var refused := true
	for bad in [null, {"0": []}, {1.0: []}, {true: []}, {0: null}, {0: PackedInt64Array([0])},
		{0: [1.0]}, {0: cycle}, {0: long_row}, too_many_rows]:
		resource.set("editableIndexedNonnullLongRowMap", bad)
		refused = refused and resource.get("editableIndexedNonnullLongRowMap") == exact
	cycle.clear()
	var path := "user://p5-267-bounded-int-key-long-row-storage-%d.tres" % OS.get_process_id()
	var saved := ResourceSaver.save(resource, path) == OK
	var loaded := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE) if saved else null
	var from_disk: Variant = loaded.get("editableIndexedNonnullLongRowMap") if loaded != null else null
	var persisted: bool = (from_disk == exact and from_disk.get_typed_key_builtin() == TYPE_INT
		and from_disk.get_typed_value_builtin() == TYPE_ARRAY and from_disk[adjacent + 1].get_typed_builtin() == TYPE_INT
		and from_disk[low].get_typed_builtin() == TYPE_INT)
	var cleaned := DirAccess.remove_absolute(path) == OK
	print("EXTENSION_BOUNDED_INT_KEY_LONG_ROW_STORAGE defaults=", defaults, " detached=", detached, " refused=", refused,
		" persisted=", persisted, " cleaned=", cleaned)
	_check(defaults and detached and refused and persisted and cleaned, "storage-only Int64-keyed rows lost type, isolation, refusal or persistence")

func _nullable_narrow_int_collections() -> void:
	var resource := Resource.new()
	resource.set_script(load("res://scripts/kotlin_resource_lifecycle.kt"))
	var low := -2147483648
	var high := 2147483647
	var min_key := -9223372036854775807 - 1
	var max_key := 9223372036854775807
	var expected_list: Array[Variant] = [null, low, high]
	var expected_names: Dictionary[String, Variant] = {"unset": null, "max": high}
	var initial_list: Array = resource.get("optionalInts")
	var initial_names: Dictionary = resource.get("optionalNamedInts")
	var initial_indices: Dictionary = resource.get("optionalIndexedInts")
	var revert: Dictionary = resource.property_get_revert("optionalNamedInts")
	var defaults: bool = initial_list == expected_list and not initial_list.is_typed() \
		and initial_names == expected_names and initial_names.has("unset") and initial_names.get_typed_key_builtin() == TYPE_STRING \
		and not initial_names.is_typed_value() and initial_indices.is_empty() \
		and initial_indices.get_typed_key_builtin() == TYPE_INT and not initial_indices.is_typed_value() \
		and revert == expected_names and resource.property_get_revert("optionalInts") == expected_list
	initial_list.clear()
	revert.erase("unset")
	var detached: bool = resource.get("optionalInts") == expected_list \
		and resource.property_get_revert("optionalNamedInts") == expected_names
	var values: Array[Variant] = [null, high, low, null]
	var names: Dictionary[String, Variant] = {"unset": null, "min": low, "max": high}
	var indices: Dictionary[int, Variant] = {min_key: null, max_key: low, 0: high}
	resource.set("optionalInts", values)
	resource.set("optionalNamedInts", names)
	resource.set("optionalIndexedInts", indices)
	var named_answer: Variant = resource.call("kotlin_nullable_int_names", resource.get("optionalNamedInts"))
	var indexed_answer: Variant = resource.call("kotlin_nullable_int_indices", resource.get("optionalIndexedInts"))
	var methods: bool = resource.call("kotlin_nullable_ints", resource.get("optionalInts")) == [null, low, high, null] \
		and named_answer == names and indexed_answer == indices and indexed_answer.get_typed_key_builtin() == TYPE_INT
	var target := Resource.new()
	var target_id := target.get_instance_id()
	var before := _invalid_argument_count()
	var wrong_list: Variant = resource.callv("kotlin_nullable_ints", [[null, low, high + 1]])
	var wrong_names: Variant = resource.callv("kotlin_nullable_int_names", [{"unset": null, "low": low - 1}])
	var wrong_indices: Variant = resource.callv("kotlin_nullable_int_indices", [{min_key: null, max_key: target}])
	resource.set("optionalInts", [null, low, high + 1])
	resource.set("optionalNamedInts", {"unset": null, "low": low - 1})
	resource.set("optionalIndexedInts", {min_key: null, max_key: target})
	resource.set("optionalIndexedInts", {min_key: null, max_key: high + 1})
	resource.set("optionalIndexedInts", {min_key: null, max_key: 2.0})
	var rejected: bool = wrong_list == null and wrong_names == null and wrong_indices == null \
		and _invalid_argument_count() == before + 3 and resource.get("optionalInts") == values \
		and resource.get("optionalNamedInts") == names and resource.get("optionalIndexedInts") == indices
	target = null
	var released := not is_instance_id_valid(target_id)
	var path := "user://p5-256-nullable-narrow-int-%d.tres" % OS.get_process_id()
	var saved := ResourceSaver.save(resource, path) == OK
	var restored := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE) if saved else null
	var persisted: bool = restored != null and restored.get("optionalInts") == values \
		and restored.get("optionalNamedInts") == names and restored.get("optionalIndexedInts") == indices
	var cleaned := DirAccess.remove_absolute(path) == OK
	print("EXTENSION_NULLABLE_NARROW_INT_COLLECTIONS defaults=", defaults, " detached=", detached, " methods=", methods,
		" rejected=", rejected, " released=", released, " persisted=", persisted, " cleaned=", cleaned)
	_check(defaults and detached and methods and rejected and released and persisted and cleaned,
		"nullable Int collections lost NIL, signed bounds, strict refusal or persistence")

func _nullable_narrow_integer_collections(prefix: String, low: int, high: int) -> void:
	var resource := Resource.new()
	resource.set_script(load("res://scripts/kotlin_resource_lifecycle.kt"))
	var kind := prefix.to_lower()
	var list_property := "optional%ss" % prefix
	var named_property := "optionalNamed%ss" % prefix
	var indexed_property := "optionalIndexed%ss" % prefix
	var list_method := "kotlin_nullable_%ss" % kind
	var named_method := "kotlin_nullable_%s_names" % kind
	var indexed_method := "kotlin_nullable_%s_indices" % kind
	var min_key := -9223372036854775807 - 1
	var max_key := 9223372036854775807
	var expected_list: Array[Variant] = [null, low, high]
	var expected_names: Dictionary[String, Variant] = {"unset": null, "max": high}
	var initial_list: Array = resource.get(list_property)
	var initial_names: Dictionary = resource.get(named_property)
	var initial_indices: Dictionary = resource.get(indexed_property)
	var revert: Dictionary = resource.property_get_revert(named_property)
	var defaults: bool = initial_list == expected_list and not initial_list.is_typed() \
		and initial_names == expected_names and initial_names.get_typed_key_builtin() == TYPE_STRING \
		and not initial_names.is_typed_value() and initial_indices.is_empty() \
		and initial_indices.get_typed_key_builtin() == TYPE_INT and not initial_indices.is_typed_value() \
		and revert == expected_names and resource.property_get_revert(list_property) == expected_list
	initial_list.clear()
	revert.erase("unset")
	var detached: bool = resource.get(list_property) == expected_list and resource.property_get_revert(named_property) == expected_names
	var values: Array[Variant] = [null, high, low, null]
	var names: Dictionary[String, Variant] = {"unset": null, "min": low, "max": high}
	var indices: Dictionary[int, Variant] = {min_key: null, max_key: low, 0: high}
	resource.set(list_property, values)
	resource.set(named_property, names)
	resource.set(indexed_property, indices)
	var indexed_answer: Variant = resource.call(indexed_method, resource.get(indexed_property))
	var methods: bool = resource.call(list_method, resource.get(list_property)) == [null, low, high, null] \
		and resource.call(named_method, resource.get(named_property)) == names and indexed_answer == indices \
		and indexed_answer.get_typed_key_builtin() == TYPE_INT and not indexed_answer.is_typed_value()
	var target := Resource.new()
	var target_id := target.get_instance_id()
	var before := _invalid_argument_count()
	var wrong_list: Variant = resource.callv(list_method, [[null, low, high + 1]])
	var wrong_names: Variant = resource.callv(named_method, [{"unset": null, "low": low - 1}])
	var wrong_indices: Variant = resource.callv(indexed_method, [{min_key: null, max_key: high + 1}])
	resource.set(list_property, [null, low, high + 1])
	resource.set(named_property, {"unset": null, "low": low - 1})
	resource.set(indexed_property, {min_key: null, max_key: high + 1})
	resource.set(indexed_property, {min_key: null, max_key: target})
	resource.set(indexed_property, {min_key: null, max_key: 2.0})
	var rejected: bool = wrong_list == null and wrong_names == null and wrong_indices == null \
		and _invalid_argument_count() == before + 3 and resource.get(list_property) == values \
		and resource.get(named_property) == names and resource.get(indexed_property) == indices
	target = null
	var released := not is_instance_id_valid(target_id)
	var path := "user://p5-258-nullable-%s-%d.tres" % [kind, OS.get_process_id()]
	var saved := ResourceSaver.save(resource, path) == OK
	var restored := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE) if saved else null
	var persisted: bool = restored != null and restored.get(list_property) == values \
		and restored.get(named_property) == names and restored.get(indexed_property) == indices
	var cleaned := DirAccess.remove_absolute(path) == OK
	var marker := "EXTENSION_NULLABLE_UNSIGNED_COLLECTIONS" if low == 0 else "EXTENSION_NULLABLE_SMALL_SIGNED_COLLECTIONS"
	print(marker, " kind=", kind, " defaults=", defaults, " detached=", detached, " methods=", methods,
		" rejected=", rejected, " released=", released, " persisted=", persisted, " cleaned=", cleaned)
	_check(defaults and detached and methods and rejected and released and persisted and cleaned,
		"nullable %s collections lost NIL, bounds, strict refusal or persistence" % kind)

func _enum_resource() -> void:
	_int_key_enum_exports()
	_string_key_nullable_enum_export()
	_nullable_enum_list_export()
	_nullable_integer_collections()
	_exact_int64_export_runtime()
	_exact_int64_map_export_runtime()
	_exact_int64_key_map_export_runtime()
	_exact_nonnull_int64_key_map_runtime()
	_exact_nonnull_lists_and_string_maps_runtime()
	_exact_int64_rows_export_runtime()
	_exact_int64_enum_export_runtime()
	_exact_int64_enum_map_export_runtime()
	_exact_int64_enum_key_map_export_runtime()
	_generated_enum_keys_runtime()
	_generated_enum_and_flag_rows_runtime()
	_exact_int64_enum_rows_export_runtime()
	_nonnull_enum_rows_export_runtime()
	_nullable_value_rows_export_runtime()
	_nullable_double_collections()
	_int_key_nullable_double_collections()
	_nullable_boolean_collections()
	_nullable_string_collections()
	_nullable_string_name_collections()
	_nullable_node_path_collections()
	_nullable_vector2_collections()
	_nullable_vector2i_collections()
	_gltf_import_node()
	_gltf_parse_node_extensions()
	_gltf_parse_texture_json()
	_bounded_long_rows()
	_bounded_nullable_long_rows()
	_bounded_nullable_string_rows()
	_bounded_nullable_boolean_rows()
	_bounded_long_row_map()
	_exact_int64_row_map_metadata()
	_bounded_nullable_long_row_map()
	_bounded_int_key_nullable_long_row_map()
	_bounded_boolean_row_maps()
	_bounded_string_row_maps()
	_bounded_enum_row_maps()
	_bounded_enum_row_maps(false)
	_nonnull_scalar_rows()
	_bounded_int_key_long_row_map()
	_nonnull_int64_row_inspector_metadata()
	_bounded_long_row_storage()
	_bounded_nullable_long_row_storage()
	_bounded_nullable_string_row_storage()
	_bounded_nullable_boolean_row_storage()
	_bounded_named_long_row_storage()
	_bounded_int_key_long_row_storage()
	_nullable_narrow_int_collections()
	_nullable_narrow_integer_collections("Short", -32768, 32767)
	_nullable_narrow_integer_collections("Byte", -128, 127)
	_nullable_narrow_integer_collections("UByte", 0, 255)
	_nullable_narrow_integer_collections("UShort", 0, 65535)
	_nullable_narrow_integer_collections("UInt", 0, 4294967295)
	var resource := Resource.new()
	resource.set_script(load("res://scripts/kotlin_resource_lifecycle.kt"))
	var negative := -(1 << 44) | 3
	var large := (1 << 58) | 5
	_nullable_enum_collections(resource, negative, large)
	_int_key_flag_collection(resource)
	_int_key_nullable_flag_collection(resource)
	var errors: Array[int] = [ERR_BUSY, large, negative]
	var reversed: Variant = resource.call("kotlin_reverse_errors", errors)
	var masks: Dictionary[String, int] = {"negative": negative, "wide": large}
	var copied: Variant = resource.call("kotlin_echo_flag_map", masks)
	var collections_ok: bool = reversed == [negative, large, ERR_BUSY] and copied == masks \
		and resource.call("kotlin_reverse_errors", []) == [] and resource.call("kotlin_echo_flag_map", {}) == {}
	var before := _invalid_argument_count()
	var wrong_list: Variant = resource.callv("kotlin_reverse_errors", [[ERR_BUSY, "invalid"]])
	var wrong_map: Variant = resource.callv("kotlin_echo_flag_map", [{"valid": negative, "wrong": 1.5}])
	var collections_refused: bool = wrong_list == null and wrong_map == null and _invalid_argument_count() == before + 2

	var expected_errors: Array[int] = [ERR_BUSY, ERR_UNAVAILABLE]
	var expected_mask := ImageFormatLoader.FLAG_CONVERT_COLORS | ImageFormatLoader.FLAG_FORCE_LINEAR
	var expected_flags: Dictionary[String, int] = {"disk": expected_mask, "editor": ImageFormatLoader.FLAG_CONVERT_COLORS}
	var expected_masks: Array[int] = [expected_mask, ImageFormatLoader.FLAG_FORCE_LINEAR]
	var mask_override: Array[int] = [negative, large]
	var seeded_masks: Array = resource.get("importMasks")
	var default_masks: Array = resource.property_get_revert("importMasks")
	var masks_seeded := seeded_masks == expected_masks and seeded_masks.get_typed_builtin() == TYPE_INT
	var masks_reverted := default_masks == expected_masks and default_masks.get_typed_builtin() == TYPE_INT
	seeded_masks.clear()
	default_masks.clear()
	var masks_detached: bool = resource.get("importMasks") == expected_masks \
		and resource.property_get_revert("importMasks") == expected_masks
	var seeded_errors: Array = resource.get("preferredErrors")
	var seeded_flags: Dictionary = resource.get("importFlags")
	var seeded := seeded_errors == expected_errors and seeded_errors.get_typed_builtin() == TYPE_INT \
		and seeded_flags == expected_flags and seeded_flags.get_typed_key_builtin() == TYPE_STRING \
		and seeded_flags.get_typed_value_builtin() == TYPE_INT
	var default_errors: Array = resource.property_get_revert("preferredErrors")
	var default_flags: Dictionary = resource.property_get_revert("importFlags")
	var literal_revert := default_errors == expected_errors and default_flags == expected_flags
	default_errors.clear()
	default_flags.clear()
	var defaults_detached: bool = resource.property_get_revert("preferredErrors") == expected_errors \
		and resource.property_get_revert("importFlags") == expected_flags
	resource.set("preferredErrors", errors)
	resource.set("importMasks", mask_override)
	resource.set("importMasks", [large, null])
	resource.set("importFlags", masks)
	resource.set("importFlags", {"valid": large, "invalid": null})
	var masks_rejected: bool = resource.get("importMasks") == mask_override and resource.get("importFlags") == masks

	var empty := _typed_enum_collections(resource, [], {})
	var revert_errors: Array = resource.property_get_revert("loadErrors")
	var revert_flags: Dictionary = resource.property_get_revert("imageFlagSets")
	var typed_revert := revert_errors.is_empty() and revert_errors.get_typed_builtin() == TYPE_INT \
		and revert_flags.is_empty() and revert_flags.get_typed_key_builtin() == TYPE_STRING \
		and revert_flags.get_typed_value_builtin() == TYPE_INT
	var optional: bool = resource.call("kotlin_optional_errors") == null \
		and resource.call("kotlin_optional_errors", null) == null \
		and resource.call("kotlin_optional_errors", []) == [] \
		and resource.call("kotlin_optional_errors", errors) == errors
	resource.set("loadErrors", errors)
	resource.set("imageFlagSets", masks)
	resource.set("loadErrors", [0, false])
	resource.set("imageFlagSets", {"valid": large, "invalid": null})
	var collection_writes := _typed_enum_collections(resource, errors, masks)
	var exported_errors: Array = resource.get("loadErrors")
	var exported_flags: Dictionary = resource.get("imageFlagSets")
	exported_errors.clear()
	exported_flags.clear()
	var copied_on_read := _typed_enum_collections(resource, errors, masks)

	var bitfield_seeded: bool = resource.get("imageFlags") == expected_mask
	var initial: bool = resource.get("loadError") == ERR_BUSY and bitfield_seeded
	var reverted: bool = resource.property_can_revert("loadError") and resource.property_get_revert("loadError") == ERR_BUSY \
		and resource.property_can_revert("imageFlags") and resource.property_get_revert("imageFlags") == expected_mask
	resource.set("loadError", ERR_UNAVAILABLE)
	resource.set("imageFlags", large)
	resource.set("loadError", "invalid")
	resource.set("imageFlags", 1.5)
	var invalid_preserved: bool = resource.get("loadError") == ERR_UNAVAILABLE and resource.get("imageFlags") == large
	var path := "user://p5-234-enum-runtime-%d.tres" % OS.get_process_id()
	var id := resource.get_instance_id()
	var saved := ResourceSaver.save(resource, path) == OK
	resource = null
	var released := not is_instance_id_valid(id)
	var restored := ResourceLoader.load(path, "", ResourceLoader.CACHE_MODE_IGNORE) if saved else null
	var persisted: bool = restored != null and restored.get("loadError") == ERR_UNAVAILABLE and restored.get("imageFlags") == large
	var collection_persisted := restored != null and _typed_enum_collections(restored, errors, masks)
	var bitfield_revert: bool = restored != null and restored.property_get_revert("imageFlags") == expected_mask
	var literal_persisted: bool = restored != null and restored.get("preferredErrors") == errors \
		and restored.get("importFlags") == masks \
		and restored.property_get_revert("preferredErrors") == expected_errors \
		and restored.property_get_revert("importFlags") == expected_flags
	var masks_persisted: bool = restored != null and restored.get("importMasks") == mask_override \
		and restored.property_get_revert("importMasks") == expected_masks
	restored = null
	var cleaned := DirAccess.remove_absolute(path) == OK
	print("EXTENSION_BITFIELD_EXPORT_DEFAULT combined=", bitfield_seeded, " revert=", bitfield_revert, " persisted=", persisted)
	_check(bitfield_seeded and bitfield_revert and persisted, "combined bitfield default or stored override differed")
	print("EXTENSION_ENUM_RESOURCE collections=", collections_ok, " rejected=", collections_refused,
		" defaults=", initial, " revert=", reverted, " writes=", invalid_preserved,
		" persisted=", persisted, " released=", released, " cleaned=", cleaned)
	_check(collections_ok and collections_refused and initial and reverted and invalid_preserved and persisted and released and cleaned,
		"enum collections or scalar exports failed strict conversion or full-width storage")
	print("EXTENSION_ENUM_COLLECTION_EXPORTS empty=", empty, " revert=", typed_revert, " optional=", optional,
		" writes=", collection_writes, " detached=", copied_on_read, " persisted=", collection_persisted)
	_check(empty and typed_revert and optional and collection_writes and copied_on_read and collection_persisted,
		"typed enum collection exports lost their values, typing, detached reads, or nullable boundary")
	print("EXTENSION_ENUM_COLLECTION_DEFAULTS seeded=", seeded, " revert=", literal_revert,
		" detached=", defaults_detached, " persisted=", literal_persisted)
	_check(seeded and literal_revert and defaults_detached and literal_persisted,
		"named enum collection defaults lost their seed, revert, detached read or persisted override")
	print("EXTENSION_BITFIELD_COLLECTION_DEFAULTS seeded=", masks_seeded and seeded, " revert=", masks_reverted and literal_revert,
		" detached=", masks_detached and defaults_detached, " rejected=", masks_rejected,
		" persisted=", masks_persisted and literal_persisted, " cleaned=", cleaned)
	_check(masks_seeded and masks_reverted and masks_detached and masks_rejected and masks_persisted and cleaned,
		"combined bitfield collection defaults lost their type, rejected write or stored override")

func _resource_lifecycle() -> void:
	var resource := Resource.new()
	resource.set_script(load("res://scripts/kotlin_resource_lifecycle.kt"))
	resource.resource_local_to_scene = true
	var root := Node.new()
	root.set_meta("local_resource", resource)
	var scene := PackedScene.new()
	var packed := scene.pack(root) == OK
	root.free()
	var instance := scene.instantiate()
	var local := instance.get_meta("local_resource") as Resource if instance != null else null
	var setup: bool = local != null and local != resource and local.get_local_scene() == instance \
		and local.call("kotlin_scene_id") == instance.get_instance_id()
	var rid := PhysicsServer2D.circle_shape_create()
	var native_rid := false
	var reset := false
	var path := false
	var local_id := 0
	if local != null:
		local_id = local.get_instance_id()
		local.call("kotlin_set_rid", rid)
		native_rid = rid.is_valid() and local.get_rid() == rid
		local.call("kotlin_set_rid", RID())
		local.reset_state()
		reset = local.call("kotlin_reset_count") == 1 and resource.call("kotlin_reset_count") == 0
		local.set_path_cache("res://virtual_resource_cache")
		path = local.resource_path == "res://virtual_resource_cache" \
			and local.call("kotlin_cached_path") == "res://virtual_resource_cache"
		local.set_path_cache("")
	PhysicsServer2D.free_rid(rid)
	if instance != null:
		instance.free()
	local = null
	var released := local_id != 0 and not is_instance_id_valid(local_id)
	print("EXTENSION_RESOURCE packed=", packed, " setup=", setup, " rid=", native_rid,
		" reset=", reset, " path=", path, " released=", released)
	_check(packed and setup and native_rid and reset and path and released,
		"Resource callbacks did not dispatch or the localized copy outlived the scene")

func _ready() -> void:
	await _run()
	print("EXTENSION_RESULT failures=", failures)
	preload("res://scene/probe_result.gd").finish(get_tree(), "extension_virtuals_probe", failures)

func _run() -> void:
	# StyleBox
	var style := StyleBox.new()
	style.set_script(load("res://scripts/kotlin_style_box.kt"))
	var panel := Panel.new()
	panel.size = Vector2(80, 40)
	panel.add_theme_stylebox_override("panel", style)
	add_child(panel)
	var holder := PanelContainer.new()
	holder.add_theme_stylebox_override("panel", style)
	add_child(holder)
	await _frames(3)
	var minimum: Vector2 = holder.get_combined_minimum_size()
	var mask := [style.test_mask(Vector2(10, 5), Rect2(0, 0, 80, 40)), style.test_mask(Vector2(70, 5), Rect2(0, 0, 80, 40))]
	var plain := StyleBox.new()
	var sstate := str(style.call("kotlin_state"))
	print("EXTENSION_STYLE ", sstate, " minimum=", minimum, " mask=", mask, " plain=", plain.get_minimum_size(), "/", plain.test_mask(Vector2(70, 5), Rect2(0, 0, 80, 40)))
	_check(sstate == "script=KotlinStyleBox draws=true rects=30x20,80x40 canvas=true minimum=true", "Panel's draw / the minimum size did not reach the Kotlin StyleBox: %s" % sstate)
	_check(minimum == Vector2(30, 20) and mask == [true, false], "the StyleBox answers read %s %s" % [minimum, mask])
	_check(plain.get_minimum_size() == Vector2.ZERO and plain.test_mask(Vector2(70, 5), Rect2(0, 0, 80, 40)), "an unscripted StyleBox answered differently")
	panel.free()
	holder.free()
	# RichTextEffect — the Kotlin effect and a GDScript twin on the same three tagged glyphs, and a fresh Kotlin effect
	# on text without its tag (the negative: no glyph reaches it).
	var fx := RichTextEffect.new()
	fx.set_script(load("res://scripts/kotlin_char_fx.kt"))
	var twin: RichTextEffect = load("res://scene/gd_char_fx.gd").new()
	var idle := RichTextEffect.new()
	idle.set_script(load("res://scripts/kotlin_char_fx.kt"))
	var labels := []
	for pair in [[fx, "plain [kfx]abc[/kfx]"], [twin, "plain [gfx]abc[/gfx]"], [idle, "no tag here"]]:
		var rich := RichTextLabel.new()
		rich.bbcode_enabled = true
		rich.size = Vector2(300, 60)
		rich.custom_effects = [pair[0]]
		rich.text = pair[1]
		add_child(rich)
		labels.append(rich)
	await _frames(4)
	var fstate := str(fx.call("kotlin_state"))
	var istate := str(idle.call("kotlin_state"))
	print("EXTENSION_FX ", fstate, " gdscript_max_index=", twin.max_index, " untagged=", istate, " effect_bbcode=", fx.get("bbcode"))
	_check(fstate == "script=KotlinCharFx glyphs=true max_index=%d" % twin.max_index and twin.max_index >= 0,
		"RichTextLabel's draw handed the Kotlin effect %s, the GDScript twin max_index=%d" % [fstate, twin.max_index])
	_check(istate == "script=KotlinCharFx glyphs=false max_index=-1", "text without the tag reached the effect: %s" % istate)
	for rich in labels:
		rich.free()
	# Control._get_cursor_shape
	var cursor := Control.new()
	cursor.set_script(load("res://scripts/cursor_control.kt"))
	cursor.position = Vector2(0, 200)
	cursor.size = Vector2(50, 50)
	cursor.mouse_filter = Control.MOUSE_FILTER_STOP
	add_child(cursor)
	await _frames(1)
	var motion := InputEventMouseMotion.new()
	motion.position = Vector2(10, 210)
	motion.global_position = Vector2(10, 210)
	await _push(motion)
	var cstate := str(cursor.call("kotlin_state"))
	var native_answer: int = cursor.get_cursor_shape(Vector2(1, 1))
	print("EXTENSION_CURSOR ", cstate, " native=", native_answer)
	_check(cstate.begins_with("script=CursorControl asks=true ") and native_answer == Control.CURSOR_POINTING_HAND, "the cursor shape was not asked of Kotlin: %s / %d" % [cstate, native_answer])
	cursor.free()
	# SubViewportContainer._propagate_input_event
	var gate := SubViewportContainer.new()
	gate.set_script(load("res://scripts/gate_container.kt"))
	gate.position = Vector2(300, 0)
	gate.size = Vector2(100, 100)
	gate.stretch = true
	var sub := SubViewport.new()
	sub.size = Vector2i(100, 100)
	gate.add_child(sub)
	var receiver := Control.new()
	receiver.size = Vector2(100, 100)
	receiver.mouse_filter = Control.MOUSE_FILTER_STOP
	sub.add_child(receiver)
	var presses := [0]
	receiver.gui_input.connect(func(e): if e is InputEventMouseButton and e.pressed: presses[0] += 1)
	add_child(gate)
	await _frames(2)
	var rounds := []
	for open in [true, false]:
		if not open:
			gate.call("kotlin_close")
		for down in [true, false]:
			var click := InputEventMouseButton.new()
			click.button_index = MOUSE_BUTTON_LEFT
			click.pressed = down
			click.position = Vector2(320, 20)
			click.global_position = Vector2(320, 20)
			await _push(click)
		rounds.append(presses[0])
	var gstate := str(gate.call("kotlin_state"))
	print("EXTENSION_GATE ", gstate, " presses_after_open=", rounds[0], " after_closed=", rounds[1])
	_check(rounds == [1, 1] and not gstate.contains("asks=0 "), "the gate answered %s with presses %s (open lets one through, closed none)" % [gstate, str(rounds)])
	gate.free()
	# AnimationRootNode._process
	var root := AnimationRootNode.new()
	root.set_script(load("res://scripts/kotlin_anim_node.kt"))
	var player := AnimationPlayer.new()
	var library := AnimationLibrary.new()
	library.add_animation("idle", Animation.new())
	player.add_animation_library("", library)
	add_child(player)
	var tree := AnimationTree.new()
	tree.tree_root = root
	add_child(tree)
	tree.anim_player = tree.get_path_to(player)
	tree.active = true
	await _frames(5)
	var astate := str(root.call("kotlin_state"))
	print("EXTENSION_ANIM ", astate)
	_check(astate == "script=KotlinAnimNode processed=true", "the AnimationTree did not process the Kotlin root node: %s" % astate)
	tree.free()
	player.free()
	_astar_routes()
	_packed_virtuals()
	await _graph_ports()
	_multiplayer_dispatch()
	_image_loader()
	_audio_stream_parameters()
	_packed_animation_and_xr()
	_resource_lifecycle()
	_enum_resource()
