extends Node

# P5-334 — matrix 1.5 (动画) parity, run in BOTH the Kotlin project and the official C# reference project by
# parity/csharp_reference.py, which swaps res://scripts/animation_store.kt -> res://scripts/AnimationStore.cs and
# compares every ANIM_ line.
#
# The C# baseline column said "全 ClassDB 面", a document inference. The measurement pins what each language's
# animation surface actually reaches (census: logs/qoder-parity/p5334-inventory.log, 33 classes / 580 members /
# 570 generated / 10 skipped):
#   * the ten skipped members are ALL authoring virtuals. C# emits them `public virtual` with a `return default`
#     body (modules/mono/editor/bindings_generator.cpp:3080-3113); Kotlin emits nothing. They are not callable
#     engine methods on either side: GDVIRTUAL_BIND (core/object/object.h:142) routes through
#     ClassDB::add_virtual_method (core/object/class_db.cpp:1667-1696), which sets METHOD_FLAG_VIRTUAL and pushes
#     into classes[].virtual_methods — NEVER the MethodBind table. So Object::has_method (object.cpp:738-758) and
#     Object::callp (:902-906) both miss them, and get_method_list lists them only under DEBUG_ENABLED
#     (class_db.cpp:926-949). ANIM_VIRTUAL therefore compares the REGISTRATION predicates, which ARE bound Object
#     methods on both sides, and the declaration gap stays a named gap of this row.
#   * six answers are `typedarray::StringName` — C# Array<StringName>, Kotlin List<Any?> with the element type
#     erased (the P5-332(b) gap, witnessed six times here). Four are PACKED arrays: C# string[] / float[],
#     Kotlin List<String> / List<Double>.
#   * scalar widths come from the dump's `meta` slot (:3697-3757): 241 of the 320 two-language slots differ.
#     ANIM_WIDTH measures the eight named slots behaviourally with 0.1, which is NOT float32-exact.
#   * 147 constants across 27 reachable enum types are spelled differently in the two languages (10 `Enum`
#     suffixes, 4 cross-class name collisions, Kotlin's Error -> GodotError rename). ANIM_ENUM prints the ENGINE
#     integer for every one of them under its ENGINE name, so no cell embeds a language-specific spelling.
#   * 41 methods carry a compat hash, giving C# 15 extra overloads and 4 same-arity type pairs
#     (StringName vs string, AnimationRootNode vs AnimationNode). ANIM_COMPAT calls the CURRENT signature
#     explicitly on both sides so the same engine hash is exercised.
#
# There is no GDScript twin CLASS here: each cell builds its own rig in GDScript, reads the ENGINE's answers, and
# the store builds the same rig independently. Cells whose answers are integers, booleans or engine strings
# compare the store's whole answer text against the twin's; cells whose answers are engine-computed floats hand
# the twin's value IN and the store answers with a boolean, so no float formatting ever enters a criterion.
#
# Headless facts this driver depends on, measured in logs/qoder-parity/p5334-mechanics-scratch{2,3,4}.log:
#   * AnimationPlayer.get_section_start_time/get_section_end_time/has_section ERR_FAIL with "AnimationPlayer has
#     no current animation." when nothing is playing (animation_player.cpp:758/771/776, archived as
#     p5334-mechanics-section-red.log), so every section read happens AFTER a play().
#   * AnimationPlayer.play_section's FIRST argument is the animation NAME (the dump's argument order), not a time.
#   * AnimationNode.is_process_testing / get_processing_animation_tree_instance_id ERR_FAIL_NULL on
#     tls_process_state outside a process pass (animation_tree.cpp:393/398), and get_parameter/set_parameter need
#     the same state. Neither is called here.
#   * AnimationNodeBlendSpace2D WARNs when a blend point has an empty name (animation_blend_space_2d.cpp:75) and
#     add_triangle ERR_FAILs on a duplicate when auto_triangles already built it (:290), so auto_triangles is
#     turned OFF first and every point is named.
#   * AnimationNodeExtension.is_looping/get_remaining_time ERR_FAIL unless the array has EXACTLY six floats
#     (animation_node_extension.cpp:48-77): [length, position, delta, loop_mode, will_end, is_infinity].
#   * a method track resolves its path against the mixer's root_node (animation_mixer.cpp:730-733, :901-912), so
#     path "." with root_node ".." targets the store itself and the call is synchronous under
#     ANIMATION_CALLBACK_MODE_METHOD_IMMEDIATE (:1721-1730).
#   * each cell frees its own rig: Godot auto-renames a second "Target"/"Player"/"Tree", which would break the
#     NodePath("Target:position") / NodePath("../Player") resolution the later cells depend on.
#
# Out of scope, named rather than silently dropped: audio tracks (headless has no audio driver), real device
# playback timing (the criterion uses manual advance()), root motion on a moving skeleton, AnimationNodeExtension
# authoring (the virtual is refused in Kotlin), movie-maker mode, and the Tween family's own members.
# ANIMATION_CALLBACK_MODE_METHOD_DEFERRED is exercised as a property round-trip only: delivering a deferred call
# would need a frame boundary inside a synchronous cell, and the queued callable would outlive the freed rig.

const STORE_PATH := "res://scripts/animation_store.kt"

var failures := 0
var store: Node = null
var method_hits := 0
var method_arg := 0

func _check(condition: bool, detail: String) -> void:
	if not condition:
		failures += 1
		print("ANIM_FAIL ", detail)

func _same(answer: String, expected: String, label: String) -> void:
	_check(answer == expected, "%s: got %s want %s" % [label, answer, expected])

func anim_target(v: int) -> void:
	method_hits += 1
	method_arg = v

func _ready() -> void:
	print("ANIM_BEGIN godot=", Engine.get_version_info().get("string", "?"))
	var store_res = load(STORE_PATH)
	_check(store_res != null, "the animation script resource did not load")
	if store_res == null:
		print("ANIM_RESULT failures=", failures)
		preload("res://scene/probe_result.gd").finish(get_tree(), "animation_probe", failures)
		return
	store = Node.new()
	store.name = "Store"
	store.set_script(store_res)
	add_child(store)
	await get_tree().process_frame
	_resource()
	_interpolate()
	_library()
	_player()
	_advance()
	_method()
	_tree()
	_state_machine()
	_blend()
	_sprite()
	_enum()
	_width()
	_compat()
	_virtual()
	remove_child(store)
	store.free()
	print("ANIM_RESULT failures=", failures)
	preload("res://scene/probe_result.gd").finish(get_tree(), "animation_probe", failures)

# --- the shared rig -------------------------------------------------------------------------------------------
# Target/Player/Tree are children of THIS node, root_node ".." resolves to it, and the value track drives
# Target:position. With a tree, the state machine holds walk/idle AnimationNodeAnimation nodes and one
# walk -> idle transition (xfade 0.25, AT_END, ENABLED).
func _rig(with_tree: bool) -> Dictionary:
	var target := Node2D.new()
	target.name = "Target"
	add_child(target)
	var anim := Animation.new()
	anim.length = 2.0
	var vt := anim.add_track(Animation.TYPE_VALUE)
	anim.track_set_path(vt, NodePath("Target:position"))
	anim.track_insert_key(vt, 0.0, Vector2.ZERO)
	anim.track_insert_key(vt, 2.0, Vector2(20, 40))
	var lib := AnimationLibrary.new()
	lib.add_animation(&"run", anim)
	var player := AnimationPlayer.new()
	player.name = "Player"
	add_child(player)
	player.add_animation_library(&"", lib)
	player.root_node = NodePath("..")
	player.deterministic = true
	player.callback_mode_process = AnimationMixer.ANIMATION_CALLBACK_MODE_PROCESS_MANUAL
	var tree: AnimationTree = null
	var sm: AnimationNodeStateMachine = null
	if with_tree:
		sm = AnimationNodeStateMachine.new()
		var na := AnimationNodeAnimation.new()
		na.animation = &"run"
		sm.add_node(&"walk", na, Vector2(10, 20))
		var nb := AnimationNodeAnimation.new()
		nb.animation = &"run"
		sm.add_node(&"idle", nb, Vector2(30, 40))
		var tr := AnimationNodeStateMachineTransition.new()
		tr.xfade_time = 0.25
		tr.switch_mode = AnimationNodeStateMachineTransition.SWITCH_MODE_AT_END
		tr.advance_mode = AnimationNodeStateMachineTransition.ADVANCE_MODE_ENABLED
		sm.add_transition(&"walk", &"idle", tr)
		tree = AnimationTree.new()
		tree.name = "Tree"
		add_child(tree)
		tree.tree_root = sm
		tree.anim_player = NodePath("../Player")
		tree.active = true
		tree.deterministic = true
		tree.callback_mode_process = AnimationMixer.ANIMATION_CALLBACK_MODE_PROCESS_MANUAL
	return {"target": target, "anim": anim, "lib": lib, "player": player, "tree": tree, "sm": sm, "vt": vt}

func _unrig(r: Dictionary) -> void:
	if r.tree != null:
		r.tree.active = false
		r.tree.free()
	r.player.free()
	r.target.free()

func _j(items) -> String:
	var parts: PackedStringArray = []
	for item in items:
		parts.append(String(item))
	return ",".join(parts)

func _order(a: Animation) -> String:
	var parts: PackedStringArray = []
	for i in a.get_track_count():
		parts.append(String(a.track_get_path(i)))
	return ",".join(parts)

# --- 1.5 Animation: the resource surface, track surgery, keys and markers --------------------------------------
func _resource() -> void:
	var a := Animation.new()
	a.length = 2.0
	a.step = 0.25
	a.loop_mode = Animation.LOOP_LINEAR
	var t := a.add_track(Animation.TYPE_VALUE)
	a.track_set_path(t, NodePath("Target:position"))
	a.track_insert_key(t, 0.0, Vector2.ZERO)
	a.track_insert_key(t, 2.0, Vector2(20, 40))
	var t2 := a.add_track(Animation.TYPE_VALUE, 0)
	a.track_set_path(t2, NodePath("Target:rotation"))
	var o1 := _order(a)
	# track_move_up swaps with idx+1 and track_move_down with idx-1 (animation.cpp:4020-4034), and each is a
	# no-op at its own boundary — so the indices below are the ones that actually move a track.
	a.track_move_down(1)
	var o2 := _order(a)
	a.track_move_up(0)
	var o3 := _order(a)
	a.track_move_to(1, 0)
	var o4 := _order(a)
	a.track_swap(0, 1)
	var o5 := _order(a)
	a.track_set_enabled(1, false)
	a.track_set_imported(1, true)
	a.track_set_key_value(1, 1, Vector2(15, 30))
	a.track_set_key_time(1, 1, 1.5)
	a.track_set_key_transition(1, 1, 2.0)
	var found := a.track_find_key(1, 1.5, Animation.FIND_MODE_EXACT)
	a.track_set_interpolation_type(1, Animation.INTERPOLATION_LINEAR)
	a.track_set_interpolation_loop_wrap(1, true)
	a.value_track_set_update_mode(1, Animation.UPDATE_DISCRETE)
	# Every readback is captured BEFORE the destructive tail: remove_track/clear would leave index 1 out of
	# bounds and the engine would answer false instead of the value the cell means to witness.
	var length_ok := a.length == 2.0
	var step_ok := a.step == 0.25
	var loop := a.loop_mode
	var type := a.track_get_type(1)
	var path := String(a.track_get_path(1))
	var find := a.find_track(NodePath("Target:position"), Animation.TYPE_VALUE)
	var enabled := a.track_is_enabled(1)
	var imported := a.track_is_imported(1)
	var keys := a.track_get_key_count(1)
	var keyval: bool = a.track_get_key_value(1, 1) == Vector2(15, 30)
	var keytime := a.track_get_key_time(1, 1) == 1.5
	var trans := a.track_get_key_transition(1, 1) == 2.0
	var interp := a.track_get_interpolation_type(1)
	var wrap := a.track_get_interpolation_loop_wrap(1)
	var update := a.value_track_get_update_mode(1)
	a.track_remove_key_at_time(1, 1.5)
	var after_time := a.track_get_key_count(1)
	a.track_remove_key(1, 0)
	var after_key := a.track_get_key_count(1)
	a.add_marker(&"start", 0.5)
	a.add_marker(&"mid", 1.0)
	a.set_marker_color(&"mid", Color(1, 0, 0, 1))
	var marker := a.has_marker(&"mid")
	var at := a.get_marker_at_time(1.0)
	var next := a.get_next_marker(0.5)
	var prev := a.get_prev_marker(1.0)
	var mtime := a.get_marker_time(&"mid") == 1.0
	var names1 := _j(a.get_marker_names())
	var color := a.get_marker_color(&"mid") == Color(1, 0, 0, 1)
	a.remove_marker(&"start")
	var names2 := _j(a.get_marker_names())
	var tracks := a.get_track_count()
	a.remove_track(0)
	var removed := a.get_track_count()
	a.clear()
	var expected := "len=%s step=%s loop=%d tracks=%d type=%d path=%s find=%d" % [
		length_ok, step_ok, loop, tracks, type, path, find]
	expected += " o1=%s o2=%s o3=%s o4=%s o5=%s" % [o1, o2, o3, o4, o5]
	expected += " enabled=%s imported=%s keys=%d keyval=%s keytime=%s trans=%s findkey=%d" % [
		enabled, imported, keys, keyval, keytime, trans, found]
	expected += " interp=%d wrap=%s update=%d aftertime=%d afterkey=%d" % [
		interp, wrap, update, after_time, after_key]
	expected += " marker=%s at=%s next=%s prev=%s mtime=%s names=%s color=%s names2=%s" % [
		marker, at, next, prev, mtime, names1, color, names2]
	expected += " removed=%d cleared=%d" % [removed, a.get_track_count()]
	_same(str(store.call("kotlin_resource")), expected, "the Animation resource surface differs from the engine's own")
	print("ANIM_RESOURCE ", expected)

# --- 1.5 the engine's own interpolation, read not guessed ------------------------------------------------------
func _interpolate() -> void:
	var a := Animation.new()
	a.length = 2.0
	var pt := a.add_track(Animation.TYPE_POSITION_3D)
	a.track_set_path(pt, NodePath("Target:position"))
	a.position_track_insert_key(pt, 0.0, Vector3.ZERO)
	a.position_track_insert_key(pt, 2.0, Vector3(10, 20, 30))
	var rt := a.add_track(Animation.TYPE_ROTATION_3D)
	a.track_set_path(rt, NodePath("Target:rotation"))
	a.rotation_track_insert_key(rt, 0.0, Quaternion(0, 0, 0, 1))
	a.rotation_track_insert_key(rt, 2.0, Quaternion(0, 0, 1, 0))
	var st := a.add_track(Animation.TYPE_SCALE_3D)
	a.track_set_path(st, NodePath("Target:scale"))
	a.scale_track_insert_key(st, 0.0, Vector3(1, 1, 1))
	a.scale_track_insert_key(st, 2.0, Vector3(3, 3, 3))
	var bt := a.add_track(Animation.TYPE_BLEND_SHAPE)
	a.track_set_path(bt, NodePath("Target:shape"))
	a.blend_shape_track_insert_key(bt, 0.0, 0.0)
	a.blend_shape_track_insert_key(bt, 2.0, 1.0)
	var vt := a.add_track(Animation.TYPE_VALUE)
	a.track_set_path(vt, NodePath("Target:position"))
	a.track_insert_key(vt, 0.0, Vector2.ZERO)
	a.track_insert_key(vt, 2.0, Vector2(20, 40))
	var bz := a.add_track(Animation.TYPE_BEZIER)
	a.track_set_path(bz, NodePath("Target:custom"))
	a.bezier_track_insert_key(bz, 0.0, 0.0)
	a.bezier_track_insert_key(bz, 2.0, 10.0, Vector2(-0.25, 0), Vector2(0.25, 0))
	var pos := a.position_track_interpolate(pt, 1.0)
	var rot := a.rotation_track_interpolate(rt, 1.0)
	var scl := a.scale_track_interpolate(st, 1.0)
	var shape := a.blend_shape_track_interpolate(bt, 1.0)
	var value: Vector2 = a.value_track_interpolate(vt, 1.0, false)
	var bez := a.bezier_track_interpolate(bz, 1.0)
	var inh := a.bezier_track_get_key_in_handle(bz, 1)
	var outh := a.bezier_track_get_key_out_handle(bz, 1)
	var answer := str(store.call("kotlin_interpolate", pos.x, pos.y, pos.z, rot.x, rot.y, rot.z, rot.w,
		scl.x, scl.y, scl.z, shape, value.x, value.y, bez, inh.x, inh.y, outh.x, outh.y))
	_same(answer, "pos=true rot=true scale=true shape=true value=true bezier=true handles=true",
		"the engine's interpolation answers differ between the two languages")
	print("ANIM_INTERPOLATE ", answer)

# --- 1.5 AnimationLibrary and the mixer's library table --------------------------------------------------------
func _library() -> void:
	var a := Animation.new()
	a.length = 2.0
	var lib := AnimationLibrary.new()
	var err := lib.add_animation(&"run", a)
	var got := lib.get_animation(&"run")
	var list1 := _j(lib.get_animation_list())
	lib.rename_animation(&"run", &"dash")
	var list2 := _j(lib.get_animation_list())
	lib.add_animation(&"rest", a)
	var list3 := _j(lib.get_animation_list())
	lib.remove_animation(&"rest")
	var list4 := _j(lib.get_animation_list())
	var lib2 := AnimationLibrary.new()
	lib2.add_animation(&"walk", a)
	var player := AnimationPlayer.new()
	player.name = "Player"
	add_child(player)
	var adderr := player.add_animation_library(&"", lib)
	player.add_animation_library(&"extra", lib2)
	var liblist1 := _j(player.get_animation_library_list())
	player.rename_animation_library(&"extra", &"extra2")
	var liblist2 := _j(player.get_animation_library_list())
	var animlist := _j(player.get_animation_list())
	var find := player.find_animation(a)
	var findlib := player.find_animation_library(a)
	var haslib := player.has_animation_library(&"")
	var gotlib := player.get_animation_library(&"") != null
	var hasanim := player.has_animation(&"dash")
	var gotanim := player.get_animation(&"dash") != null
	player.remove_animation_library(&"extra2")
	var expected := "err=%d adderr=%d has=%s got=%s len=%s list=%s size=%d renamed=%s added=%s removed=%s" % [
		err, adderr, lib.has_animation(&"dash"), got != null, got.length == 2.0, list1,
		lib.get_animation_list_size(), list2, list3, list4]
	expected += " haslib=%s gotlib=%s liblist=%s librenamed=%s hasanim=%s gotanim=%s animlist=%s find=%s findlib=%s" % [
		haslib, gotlib, liblist1, liblist2, hasanim, gotanim, animlist, find, findlib]
	expected += " removedlib=%s libcount=%d" % [player.has_animation_library(&"extra2"), player.get_animation_library_list().size()]
	player.free()
	_same(str(store.call("kotlin_library")), expected, "the library table differs from the engine's own")
	print("ANIM_LIBRARY ", expected)

# --- 1.5 AnimationPlayer playback, queue, sections and capture -------------------------------------------------
func _player() -> void:
	var r := _rig(false)
	var p: AnimationPlayer = r.player
	var target: Node2D = r.target
	p.play(&"run")
	var length := p.current_animation_length
	p.queue(&"run")
	var queue := _j(p.get_queue())
	p.clear_queue()
	var cleared := p.get_queue().size()
	p.animation_set_next(&"run", &"run")
	var next := p.animation_get_next(&"run")
	p.set_blend_time(&"run", &"run", 0.25)
	p.set_default_blend_time(0.5)
	p.speed_scale = 2.0
	var playspeed := p.get_playing_speed()
	p.speed_scale = 1.0
	p.seek(0.5, true)
	var seekpos := p.current_animation_position
	var seekx := target.position.x
	var seeky := target.position.y
	p.pause()
	var paused := p.is_playing()
	var paused_active := p.is_animation_active()
	p.stop()
	var stopped := p.is_playing()
	var stopped_cur := p.current_animation
	p.play(&"run")
	p.set_section(0.25, 1.5)
	var has_section := p.has_section()
	var section_start := p.get_section_start_time()
	var section_end := p.get_section_end_time()
	p.play_section(&"run", 0.25, 1.5)
	var sectionpos := p.current_animation_position
	p.reset_section()
	var reset_section := p.has_section()
	p.play_backwards(&"run")
	var backpos := p.current_animation_position
	p.play(&"run")
	p.seek(1.0, true)
	p.play_with_capture(&"run", 0.5)
	var capturepos := p.current_animation_position
	p.playback_auto_capture = true
	p.playback_auto_capture_duration = -1.0
	var autocap := p.playback_auto_capture
	var autocap_dur := p.playback_auto_capture_duration
	p.playback_auto_capture = false
	# animation_player.cpp WARNs "Setting autoplay after the node has been added to the scene has no effect",
	# so the autoplay round-trip runs on a player that was never added.
	var ap := AnimationPlayer.new()
	ap.autoplay = &"run"
	var autoplay := ap.autoplay
	ap.autoplay = &""
	ap.free()
	p.current_animation = &"run"
	p.set_process_callback(AnimationPlayer.ANIMATION_PROCESS_MANUAL)
	p.set_method_call_mode(AnimationPlayer.ANIMATION_METHOD_CALL_IMMEDIATE)
	p.clear_cache_on_stop = true
	var expected := "playing=%s active=%s current=%s assigned=%s length=%s queue=%s cleared=%d next=%s" % [
		true, true, "run", "run", length == 2.0, queue, cleared, next]
	expected += " blend=%s default=%s playspeed=%s seekpos=%s seekx=%s seeky=%s" % [
		p.get_blend_time(&"run", &"run") == 0.25, p.get_default_blend_time() == 0.5,
		playspeed == 2.0, seekpos == 0.5, seekx == 5.0, seeky == 10.0]
	expected += " paused=%s pausedactive=%s stopped=%s stoppedcur=%s" % [paused, paused_active, stopped, stopped_cur]
	expected += " section=%s start=%s end=%s sectionpos=%s reset=%s backpos=%s capturepos=%s" % [
		has_section, section_start == 0.25, section_end == 1.5, true, reset_section, true, true]
	expected += " autocap=%s autocapdur=%s autoplay=%s typed=%s callback=%d methodmode=%d cache=%s" % [
		autocap, autocap_dur == -1.0, autoplay, p.current_animation, p.get_process_callback(),
		p.get_method_call_mode(), p.clear_cache_on_stop]
	_unrig(r)
	var answer := str(store.call("kotlin_player", length, playspeed, seekpos, seekx, seeky,
		sectionpos, backpos, capturepos))
	_same(answer, expected, "AnimationPlayer playback differs from the engine's own")
	print("ANIM_PLAYER ", answer)

# --- 1.5 deterministic manual advance --------------------------------------------------------------------------
func _advance() -> void:
	var r := _rig(false)
	var p: AnimationPlayer = r.player
	var target: Node2D = r.target
	p.play(&"run")
	p.advance(1.0)
	var x1 := target.position.x
	var y1 := target.position.y
	var pos1 := p.current_animation_position
	p.advance(0.5)
	var x2 := target.position.x
	var y2 := target.position.y
	var pos2 := p.current_animation_position
	p.audio_max_polyphony = 32
	p.callback_mode_discrete = AnimationMixer.ANIMATION_CALLBACK_MODE_DISCRETE_RECESSIVE
	p.callback_mode_method = AnimationMixer.ANIMATION_CALLBACK_MODE_METHOD_DEFERRED
	p.reset_on_save = true
	p.root_motion_local = false
	var expected := "pos=%s pos2=%s cur=%s active=%s det=%s reset=%s local=%s poly=%d discrete=%d method=%d roottrack=%s root=%s" % [
		x1 == 10.0 and y1 == 20.0, x2 == 15.0 and y2 == 30.0, pos1 == 1.0 and pos2 == 1.5,
		p.active, p.deterministic, p.reset_on_save, p.root_motion_local, p.audio_max_polyphony,
		p.callback_mode_discrete, p.callback_mode_method, p.root_motion_track, p.root_node]
	_unrig(r)
	var answer := str(store.call("kotlin_advance", x1, y1, pos1, x2, y2, pos2))
	_same(answer, expected, "manual deterministic advance differs from the engine's own")
	print("ANIM_ADVANCE ", answer)

# --- 1.5 a method track calling back into the script instance --------------------------------------------------
func _method() -> void:
	var r := _rig(false)
	var a: Animation = r.anim
	var p: AnimationPlayer = r.player
	var mt := a.add_track(Animation.TYPE_METHOD)
	a.track_set_path(mt, NodePath("."))
	a.track_insert_key(mt, 0.5, {"method": "anim_target", "args": [42]})
	p.callback_mode_method = AnimationMixer.ANIMATION_CALLBACK_MODE_METHOD_IMMEDIATE
	method_hits = 0
	method_arg = 0
	p.play(&"run")
	p.advance(1.0)
	var expected := "hits=%d arg=%d name=%s params=%d param=%s mode=%d" % [
		method_hits, method_arg, a.method_track_get_name(mt, 0) == "anim_target",
		a.method_track_get_params(mt, 0).size(), a.method_track_get_params(mt, 0)[0] == 42,
		p.callback_mode_method]
	_unrig(r)
	var answer := str(store.call("kotlin_method"))
	_same(answer, expected, "the method track dispatch differs from the engine's own")
	print("ANIM_METHOD ", answer)

# --- 1.5 AnimationTree -----------------------------------------------------------------------------------------
func _tree() -> void:
	var r := _rig(true)
	var tree: AnimationTree = r.tree
	var target: Node2D = r.target
	var root = tree.tree_root
	tree.advance_expression_base_node = NodePath(".")
	tree.set_process_callback(AnimationTree.ANIMATION_PROCESS_MANUAL)
	tree.advance(0.5)
	var x := target.position.x
	var y := target.position.y
	var expected := "root=%s class=%s player=%s exprbase=%s callback=%d active=%s det=%s moved=%s" % [
		root != null, root.get_class(), tree.anim_player, tree.advance_expression_base_node,
		tree.get_process_callback(), tree.active, tree.deterministic, x == 0.0 and y == 0.0]
	_unrig(r)
	var answer := str(store.call("kotlin_tree", x, y))
	_same(answer, expected, "AnimationTree differs from the engine's own")
	print("ANIM_TREE ", answer)

# --- 1.5 the state machine graph and its playback --------------------------------------------------------------
func _state_machine() -> void:
	var r := _rig(true)
	var tree: AnimationTree = r.tree
	var sm: AnimationNodeStateMachine = r.sm
	var pb: AnimationNodeStateMachinePlayback = tree.get("parameters/playback")
	pb.start(&"walk")
	tree.advance(0.5)
	var pos1 := pb.get_current_play_position()
	var len1 := pb.get_current_length()
	var travel1 := _j(pb.get_travel_path())
	var node1 := pb.get_current_node()
	var playing1 := pb.is_playing()
	pb.travel(&"idle")
	tree.advance(0.5)
	var travel2 := _j(pb.get_travel_path())
	var pos2 := pb.get_current_play_position()
	var fadelen := pb.get_fading_length()
	var fadepos := pb.get_fading_position()
	var fadenode := pb.get_fading_from_node()
	pb.stop()
	var stopped := pb.is_playing()
	pb.start(&"walk", false)
	tree.advance(0.25)
	var pos3 := pb.get_current_play_position()
	pb.next()
	var list1 := _j(sm.get_node_list())
	var walk = sm.get_node(&"walk")
	var name1 := sm.get_node_name(walk)
	var has1 := sm.has_node(&"walk")
	sm.rename_node(&"idle", &"rest")
	var list2 := _j(sm.get_node_list())
	sm.set_node_position(&"walk", Vector2(50, 60))
	var moved := sm.get_node_position(&"walk") == Vector2(50, 60)
	var replacement := AnimationNodeAnimation.new()
	replacement.animation = &"run"
	sm.replace_node(&"rest", replacement)
	var replaced := sm.has_node(&"rest")
	var trcount := sm.get_transition_count()
	var trfrom := sm.get_transition_from(0)
	var trto := sm.get_transition_to(0)
	var tr = sm.get_transition(0)
	tr.xfade_time = 0.25
	tr.priority = 2
	tr.switch_mode = AnimationNodeStateMachineTransition.SWITCH_MODE_AT_END
	tr.advance_mode = AnimationNodeStateMachineTransition.ADVANCE_MODE_AUTO
	tr.advance_condition = &"go"
	tr.advance_expression = "x > 1"
	tr.break_loop_at_end = true
	tr.reset = false
	var trprops := "xfade=%s prio=%d switch=%d advance=%d cond=%s expr=%s break=%s reset=%s" % [
		tr.xfade_time == 0.25, tr.priority, tr.switch_mode, tr.advance_mode, tr.advance_condition,
		tr.advance_expression, tr.break_loop_at_end, tr.reset]
	sm.remove_transition(&"walk", &"rest")
	var trremoved := sm.get_transition_count()
	sm.remove_node(&"rest")
	var list3 := _j(sm.get_node_list())
	sm.state_machine_type = AnimationNodeStateMachine.STATE_MACHINE_TYPE_NESTED
	sm.allow_transition_to_self = true
	sm.reset_ends = true
	sm.graph_offset = Vector2(5, 5)
	var expected := "node=%s playing=%s pos1=%s len1=%s travel1=%s travel2=%s pos2=%s fadelen=%s fadepos=%s fadenode=%s" % [
		node1, playing1, true, len1 == 2.0, travel1, travel2, true, fadelen == 0.0,
		fadepos == 0.0, fadenode]
	expected += " stopped=%s pos3=%s list1=%s has=%s name=%s list2=%s moved=%s replaced=%s" % [
		stopped, true, list1, has1, name1, list2, moved, replaced]
	expected += " trcount=%d from=%s to=%s %s trremoved=%d list3=%s type=%d self=%s ends=%s offset=%s" % [
		trcount, trfrom, trto, trprops, trremoved, list3, sm.state_machine_type,
		sm.allow_transition_to_self, sm.reset_ends, sm.graph_offset == Vector2(5, 5)]
	_unrig(r)
	var answer := str(store.call("kotlin_state_machine", pos1, len1, pos2, fadelen, fadepos, pos3))
	_same(answer, expected, "the state machine graph/playback differs from the engine's own")
	print("ANIM_STATE_MACHINE ", answer)

# --- 1.5 the blend graph, the authoring nodes and the extension statics ----------------------------------------
func _blend() -> void:
	var bt := AnimationNodeBlendTree.new()
	var na := AnimationNodeAnimation.new()
	na.animation = &"run"
	bt.add_node(&"anim", na, Vector2(10, 20))
	bt.connect_node(&"output", 0, &"anim")
	var btlist1 := _j(bt.get_node_list())
	var downcast = bt.get_node(&"anim")
	bt.disconnect_node(&"output", 0)
	bt.rename_node(&"anim", &"clip")
	bt.set_node_position(&"clip", Vector2(50, 60))
	var btclippos := bt.get_node_position(&"clip") == Vector2(50, 60)
	var btlist2 := _j(bt.get_node_list())
	bt.graph_offset = Vector2(1, 2)
	bt.remove_node(&"clip")
	na.play_mode = AnimationNodeAnimation.PLAY_MODE_BACKWARD
	na.advance_on_start = true
	na.use_custom_timeline = true
	na.timeline_length = 3.0
	na.stretch_time_scale = true
	na.start_offset = 0.5
	na.loop_mode = Animation.LOOP_PINGPONG
	var os := AnimationNodeOneShot.new()
	os.mix_mode = AnimationNodeOneShot.MIX_MODE_ADD
	os.fadein_time = 0.25
	os.fadeout_time = 0.5
	os.break_loop_at_end = true
	os.abort_on_reset = true
	os.autorestart = true
	os.autorestart_delay = 1.0
	os.autorestart_random_delay = 0.5
	var tr := AnimationNodeTransition.new()
	tr.input_count = 2
	tr.xfade_time = 0.25
	tr.allow_transition_to_self = false
	tr.set_input_reset(0, true)
	tr.set_input_break_loop_at_end(0, true)
	tr.set_input_as_auto_advance(0, true)
	var b1 := AnimationNodeBlendSpace1D.new()
	b1.min_space = -1.0
	b1.max_space = 1.0
	b1.snap = 0.1
	b1.value_label = "value"
	b1.blend_mode = AnimationNodeBlendSpace1D.BLEND_MODE_DISCRETE
	b1.sync = true
	b1.sync_mode = AnimationNodeBlendSpace1D.SYNC_MODE_INDEPENDENT
	b1.cyclic_length = 2.0
	var nb := AnimationNodeAnimation.new()
	nb.animation = &"run"
	b1.add_blend_point(na, 0.0, -1, &"p0")
	b1.add_blend_point(nb, 1.0, -1, &"p1")
	var b1count := b1.get_blend_point_count()
	var b1pos := b1.get_blend_point_position(0)
	var b1name := b1.get_blend_point_name(0)
	var b1find := b1.find_blend_point_by_name(&"p1")
	b1.reorder_blend_point(0, 1)
	var b1reordered := b1.get_blend_point_name(0)
	b1.set_blend_point_position(0, 0.5)
	b1.set_blend_point_name(0, &"q")
	b1.set_blend_point_node(0, na)
	b1.remove_blend_point(1)
	var b1after := b1.get_blend_point_count()
	var b1snap := b1.snap
	var b2 := AnimationNodeBlendSpace2D.new()
	b2.auto_triangles = false
	b2.min_space = Vector2(-1, -1)
	b2.max_space = Vector2(1, 1)
	b2.snap = Vector2(0.1, 0.1)
	b2.x_label = "x"
	b2.y_label = "y"
	var nc := AnimationNodeAnimation.new()
	nc.animation = &"run"
	b2.add_blend_point(na, Vector2(0, 0), -1, &"a")
	b2.add_blend_point(nb, Vector2(1, 0), -1, &"b")
	b2.add_blend_point(nc, Vector2(0, 1), -1, &"c")
	var b2count := b2.get_blend_point_count()
	b2.add_triangle(0, 1, 2)
	var b2tri := b2.get_triangle_count()
	var b2point := b2.get_triangle_point(0, 1)
	b2.remove_triangle(0)
	var b2aftertri := b2.get_triangle_count()
	b2.remove_blend_point(2)
	var b2after := b2.get_blend_point_count()
	var b2snap := b2.snap
	var ts := AnimationNodeTimeScale.new()
	var added := ts.add_input("in")
	var tscount := ts.get_input_count()
	var renamed := ts.set_input_name(0, "renamed")
	var tsname := ts.get_input_name(0)
	var tsfind := ts.find_input("renamed")
	ts.remove_input(0)
	var tsafter := ts.get_input_count()
	ts.set_filter_path(NodePath("Target:position"), true)
	var tsfiltered := ts.is_path_filtered(NodePath("Target:position"))
	var tsfilters := _j(ts.filters)
	var seek := AnimationNodeTimeSeek.new()
	seek.explicit_elapse = true
	var add2 := AnimationNodeAdd2.new()
	var blend2 := AnimationNodeBlend2.new()
	var sub2 := AnimationNodeSub2.new()
	var info := [2.0, 0.5, 0.0, 1.0, 0.0, 0.0]
	var looping := AnimationNodeExtension.is_looping(info)
	var remain_break := AnimationNodeExtension.get_remaining_time(info, true)
	var remain_loop := AnimationNodeExtension.get_remaining_time(info, false)
	var expected := "btlist1=%s downcast=%s btlist2=%s bthas=%s btremoved=%s btpos=%s btoffset=%s" % [
		btlist1, downcast.get_class(), btlist2, bt.has_node(&"output"), bt.has_node(&"clip"),
		btclippos, bt.graph_offset == Vector2(1, 2)]
	expected += " anim=%s playmode=%d advance=%s custom=%s timeline=%s stretch=%s offset=%s loop=%d" % [
		na.animation, na.play_mode, na.advance_on_start, na.use_custom_timeline, na.timeline_length == 3.0,
		na.stretch_time_scale, na.start_offset == 0.5, na.loop_mode]
	expected += " mix=%d fadein=%s fadeout=%s break=%s abort=%s auto=%s delay=%s rand=%s" % [
		os.mix_mode, os.fadein_time == 0.25, os.fadeout_time == 0.5, os.break_loop_at_end, os.abort_on_reset,
		os.autorestart, os.autorestart_delay == 1.0, os.autorestart_random_delay == 0.5]
	expected += " inputs=%d xfade=%s self=%s reset=%s loopbreak=%s autoadv=%s" % [
		tr.input_count, tr.xfade_time == 0.25, tr.allow_transition_to_self, tr.is_input_reset(0),
		tr.is_input_loop_broken_at_end(0), tr.is_input_set_as_auto_advance(0)]
	expected += " b1count=%d b1pos=%s b1name=%s b1find=%d b1reordered=%s b1after=%d b1snap=%s" % [
		b1count, b1pos == 0.0, b1name, b1find, b1reordered, b1after, true]
	expected += " b1min=%s b1max=%s b1label=%s b1blend=%d b1sync=%s b1syncmode=%d b1cyclic=%s" % [
		b1.min_space == -1.0, b1.max_space == 1.0, b1.value_label, b1.blend_mode, b1.sync, b1.sync_mode,
		b1.cyclic_length == 2.0]
	expected += " b2count=%d b2tri=%d b2point=%d b2aftertri=%d b2after=%d b2snap=%s b2auto=%s" % [
		b2count, b2tri, b2point, b2aftertri, b2after, b2snap == Vector2(0.1, 0.1), b2.auto_triangles]
	expected += " b2min=%s b2max=%s b2x=%s b2y=%s" % [
		b2.min_space == Vector2(-1, -1), b2.max_space == Vector2(1, 1), b2.x_label, b2.y_label]
	expected += " tsadd=%s tscount=%d tsrename=%s tsname=%s tsfind=%d tsafter=%d tsfiltered=%s tsfilters=%s" % [
		added, tscount, renamed, tsname, tsfind, tsafter, tsfiltered, tsfilters]
	expected += " seek=%s seekclass=%s add2=%d blend2=%d sub2=%d" % [
		seek.explicit_elapse, seek.get_class(), add2.get_input_count(), blend2.get_input_count(),
		sub2.get_input_count()]
	expected += " looping=%s remainbreak=%s remainloop=%s" % [looping, true, true]
	var answer := str(store.call("kotlin_blend", b1snap, b2snap.x, b2snap.y, remain_break, remain_loop))
	_same(answer, expected, "the blend graph and authoring nodes differ from the engine's own")
	print("ANIM_BLEND ", answer)

# --- 1.5 SpriteFrames and the animated sprites -----------------------------------------------------------------
func _sprite() -> void:
	var sf := SpriteFrames.new()
	sf.add_animation(&"run")
	sf.set_animation_speed(&"run", 8.0)
	sf.set_animation_loop(&"run", true)
	sf.set_animation_loop_mode(&"run", SpriteFrames.LOOP_LINEAR)
	var img := Image.create(4, 4, false, Image.FORMAT_RGBA8)
	var tex := ImageTexture.create_from_image(img)
	sf.add_frame(&"run", tex, 0.5)
	var speed := sf.get_animation_speed(&"run")
	var dur1 := sf.get_frame_duration(&"run", 0)
	var names1 := _j(sf.get_animation_names())
	var sp2 := AnimatedSprite2D.new()
	sp2.sprite_frames = sf
	sp2.animation = &"run"
	sp2.centered = false
	sp2.offset = Vector2(1, 2)
	sp2.flip_h = true
	sp2.flip_v = true
	sp2.speed_scale = 2.0
	sp2.play(&"run")
	var playspeed2 := sp2.get_playing_speed()
	var playing2 := sp2.is_playing()
	var frame2 := sp2.frame
	sp2.set_frame_and_progress(0, 0.5)
	var progress2 := sp2.frame_progress
	sp2.pause()
	var paused2 := sp2.is_playing()
	sp2.stop()
	var stopped2 := sp2.is_playing()
	sp2.play_backwards(&"run")
	var back2 := sp2.is_playing()
	var sp3 := AnimatedSprite3D.new()
	sp3.sprite_frames = sf
	sp3.animation = &"run"
	sp3.play(&"run")
	var playspeed3 := sp3.get_playing_speed()
	var expected := "names=%s speed=%s loop=%s mode=%d frames=%d dur=%s tex=%s" % [
		names1, speed == 8.0, sf.get_animation_loop(&"run"), sf.get_animation_loop_mode(&"run"),
		sf.get_frame_count(&"run"), dur1 == 0.5, sf.get_frame_texture(&"run", 0) != null]
	expected += " sp2playing=%s sp2frame=%d sp2speed=%s sp2progress=%s sp2centered=%s sp2offset=%s sp2fliph=%s sp2flipv=%s sp2autoplay=%s" % [
		playing2, frame2, playspeed2 == 2.0, progress2 == 0.5, sp2.centered, sp2.offset == Vector2(1, 2),
		sp2.flip_h, sp2.flip_v, sp2.autoplay]
	expected += " sp2paused=%s sp2stopped=%s sp2back=%s sp3class=%s sp3playing=%s sp3frame=%d sp3speed=%s" % [
		paused2, stopped2, back2, sp3.get_class(), sp3.is_playing(), sp3.frame, playspeed3 == 1.0]
	sp3.free()
	sp2.free()
	sf.set_frame(&"run", 0, tex, 0.25)
	var dur2 := sf.get_frame_duration(&"run", 0)
	sf.duplicate_animation(&"run", &"copy")
	var names2 := _j(sf.get_animation_names())
	sf.remove_animation(&"copy")
	var names3 := _j(sf.get_animation_names())
	sf.rename_animation(&"run", &"dash")
	var names4 := _j(sf.get_animation_names())
	sf.remove_frame(&"dash", 0)
	var afterremove := sf.get_frame_count(&"dash")
	sf.clear(&"dash")
	var afterclear := sf.get_frame_count(&"dash")
	sf.clear_all()
	var names5 := _j(sf.get_animation_names())
	expected += " dur2=%s dup=%s removed=%s renamed=%s afterremove=%d afterclear=%d clearall=%s" % [
		dur2 == 0.25, names2, names3, names4, afterremove, afterclear, names5]
	var answer := str(store.call("kotlin_sprite", speed, dur1, playspeed2, progress2, playspeed3, dur2))
	_same(answer, expected, "SpriteFrames and the animated sprites differ from the engine's own")
	print("ANIM_SPRITE ", answer)

# --- 1.5 every reachable enum's ENGINE integers ----------------------------------------------------------------
func _enum() -> void:
	var expected := ""
	expected += "Animation.TrackType=%s" % _ints([Animation.TYPE_VALUE, Animation.TYPE_POSITION_3D,
		Animation.TYPE_ROTATION_3D, Animation.TYPE_SCALE_3D, Animation.TYPE_BLEND_SHAPE, Animation.TYPE_METHOD,
		Animation.TYPE_BEZIER, Animation.TYPE_AUDIO, Animation.TYPE_ANIMATION])
	expected += "|Animation.InterpolationType=%s" % _ints([Animation.INTERPOLATION_NEAREST,
		Animation.INTERPOLATION_LINEAR, Animation.INTERPOLATION_CUBIC, Animation.INTERPOLATION_LINEAR_ANGLE,
		Animation.INTERPOLATION_CUBIC_ANGLE, Animation.INTERPOLATION_MAKIMA, Animation.INTERPOLATION_MAKIMA_ANGLE])
	expected += "|Animation.UpdateMode=%s" % _ints([Animation.UPDATE_CONTINUOUS, Animation.UPDATE_DISCRETE,
		Animation.UPDATE_CAPTURE])
	expected += "|Animation.LoopMode=%s" % _ints([Animation.LOOP_NONE, Animation.LOOP_LINEAR, Animation.LOOP_PINGPONG])
	expected += "|Animation.LoopedFlag=%s" % _ints([Animation.LOOPED_FLAG_NONE, Animation.LOOPED_FLAG_END,
		Animation.LOOPED_FLAG_START])
	expected += "|Animation.FindMode=%s" % _ints([Animation.FIND_MODE_NEAREST, Animation.FIND_MODE_APPROX,
		Animation.FIND_MODE_EXACT])
	expected += "|AnimationMixer.AnimationCallbackModeProcess=%s" % _ints([
		AnimationMixer.ANIMATION_CALLBACK_MODE_PROCESS_PHYSICS, AnimationMixer.ANIMATION_CALLBACK_MODE_PROCESS_IDLE,
		AnimationMixer.ANIMATION_CALLBACK_MODE_PROCESS_MANUAL])
	expected += "|AnimationMixer.AnimationCallbackModeMethod=%s" % _ints([
		AnimationMixer.ANIMATION_CALLBACK_MODE_METHOD_DEFERRED, AnimationMixer.ANIMATION_CALLBACK_MODE_METHOD_IMMEDIATE])
	expected += "|AnimationMixer.AnimationCallbackModeDiscrete=%s" % _ints([
		AnimationMixer.ANIMATION_CALLBACK_MODE_DISCRETE_DOMINANT, AnimationMixer.ANIMATION_CALLBACK_MODE_DISCRETE_RECESSIVE,
		AnimationMixer.ANIMATION_CALLBACK_MODE_DISCRETE_FORCE_CONTINUOUS])
	expected += "|AnimationNode.FilterAction=%s" % _ints([AnimationNode.FILTER_IGNORE, AnimationNode.FILTER_PASS,
		AnimationNode.FILTER_STOP, AnimationNode.FILTER_BLEND])
	expected += "|AnimationNodeAnimation.PlayMode=%s" % _ints([AnimationNodeAnimation.PLAY_MODE_FORWARD,
		AnimationNodeAnimation.PLAY_MODE_BACKWARD])
	expected += "|AnimationNodeBlendSpace1D.BlendMode=%s" % _ints([AnimationNodeBlendSpace1D.BLEND_MODE_INTERPOLATED,
		AnimationNodeBlendSpace1D.BLEND_MODE_DISCRETE, AnimationNodeBlendSpace1D.BLEND_MODE_DISCRETE_CARRY])
	expected += "|AnimationNodeBlendSpace1D.SyncMode=%s" % _ints([AnimationNodeBlendSpace1D.SYNC_MODE_NONE,
		AnimationNodeBlendSpace1D.SYNC_MODE_INDEPENDENT, AnimationNodeBlendSpace1D.SYNC_MODE_CYCLIC_MUTABLE,
		AnimationNodeBlendSpace1D.SYNC_MODE_CYCLIC_CONSTANT])
	expected += "|AnimationNodeBlendSpace2D.BlendMode=%s" % _ints([AnimationNodeBlendSpace2D.BLEND_MODE_INTERPOLATED,
		AnimationNodeBlendSpace2D.BLEND_MODE_DISCRETE, AnimationNodeBlendSpace2D.BLEND_MODE_DISCRETE_CARRY])
	expected += "|AnimationNodeBlendSpace2D.SyncMode=%s" % _ints([AnimationNodeBlendSpace2D.SYNC_MODE_NONE,
		AnimationNodeBlendSpace2D.SYNC_MODE_INDEPENDENT, AnimationNodeBlendSpace2D.SYNC_MODE_CYCLIC_MUTABLE,
		AnimationNodeBlendSpace2D.SYNC_MODE_CYCLIC_CONSTANT])
	expected += "|AnimationNodeOneShot.OneShotRequest=%s" % _ints([AnimationNodeOneShot.ONE_SHOT_REQUEST_NONE,
		AnimationNodeOneShot.ONE_SHOT_REQUEST_FIRE, AnimationNodeOneShot.ONE_SHOT_REQUEST_ABORT,
		AnimationNodeOneShot.ONE_SHOT_REQUEST_FADE_OUT])
	expected += "|AnimationNodeOneShot.MixMode=%s" % _ints([AnimationNodeOneShot.MIX_MODE_BLEND,
		AnimationNodeOneShot.MIX_MODE_ADD])
	expected += "|AnimationNodeStateMachine.StateMachineType=%s" % _ints([
		AnimationNodeStateMachine.STATE_MACHINE_TYPE_ROOT, AnimationNodeStateMachine.STATE_MACHINE_TYPE_NESTED,
		AnimationNodeStateMachine.STATE_MACHINE_TYPE_GROUPED])
	expected += "|AnimationNodeStateMachineTransition.SwitchMode=%s" % _ints([
		AnimationNodeStateMachineTransition.SWITCH_MODE_IMMEDIATE, AnimationNodeStateMachineTransition.SWITCH_MODE_SYNC,
		AnimationNodeStateMachineTransition.SWITCH_MODE_AT_END])
	expected += "|AnimationNodeStateMachineTransition.AdvanceMode=%s" % _ints([
		AnimationNodeStateMachineTransition.ADVANCE_MODE_DISABLED, AnimationNodeStateMachineTransition.ADVANCE_MODE_ENABLED,
		AnimationNodeStateMachineTransition.ADVANCE_MODE_AUTO])
	expected += "|AnimationPlayer.AnimationProcessCallback=%s" % _ints([AnimationPlayer.ANIMATION_PROCESS_PHYSICS,
		AnimationPlayer.ANIMATION_PROCESS_IDLE, AnimationPlayer.ANIMATION_PROCESS_MANUAL])
	expected += "|AnimationPlayer.AnimationMethodCallMode=%s" % _ints([AnimationPlayer.ANIMATION_METHOD_CALL_DEFERRED,
		AnimationPlayer.ANIMATION_METHOD_CALL_IMMEDIATE])
	expected += "|AnimationTree.AnimationProcessCallback=%s" % _ints([AnimationTree.ANIMATION_PROCESS_PHYSICS,
		AnimationTree.ANIMATION_PROCESS_IDLE, AnimationTree.ANIMATION_PROCESS_MANUAL])
	expected += "|SpriteFrames.LoopMode=%s" % _ints([SpriteFrames.LOOP_NONE, SpriteFrames.LOOP_LINEAR,
		SpriteFrames.LOOP_PINGPONG])
	expected += "|Error=%s" % _ints([OK, ERR_UNAVAILABLE])
	expected += "|Tween.TransitionType=%s" % _ints([Tween.TRANS_LINEAR])
	expected += "|Tween.EaseType=%s" % _ints([Tween.EASE_IN_OUT])
	_same(str(store.call("kotlin_enum")), expected, "the enum integers differ from the engine's own")
	print("ANIM_ENUM ", expected)

func _ints(values: Array) -> String:
	var parts: PackedStringArray = []
	for v in values:
		parts.append(str(v))
	return ",".join(parts)

# --- 1.5 the meta-driven scalar widths, measured with a value that is NOT float32-exact ------------------------
func _width() -> void:
	var r := _rig(false)
	var a: Animation = r.anim
	var p: AnimationPlayer = r.player
	a.length = 0.1
	a.step = 0.1
	var t := a.add_track(Animation.TYPE_VALUE)
	a.track_set_path(t, NodePath("Target:scale"))
	a.track_insert_key(t, 0.1, Vector2.ZERO)
	a.track_set_key_transition(t, 0, 0.1)
	var length := a.length
	var step := a.step
	var keytime := a.track_get_key_time(t, 0)
	var keytrans := a.track_get_key_transition(t, 0)
	p.play(&"run")
	p.speed_scale = 0.1
	p.seek(0.1, true)
	var speedscale := p.speed_scale
	var playspeed := p.get_playing_speed()
	var position := p.current_animation_position
	var sf := SpriteFrames.new()
	sf.add_animation(&"run")
	sf.set_animation_speed(&"run", 0.1)
	var framespeed := sf.get_animation_speed(&"run")
	var narrowed := step != 0.1 and keytrans != 0.1 and speedscale != 0.1 and playspeed != 0.1
	var wide := length == 0.1 and keytime == 0.1 and position == 0.1 and framespeed == 0.1
	var expected := "length=true step=true keytime=true keytrans=true speedscale=true playspeed=true position=true framespeed=true narrowed=%s wide=%s idx=%d count=%d" % [
		narrowed, wide, a.track_find_key(t, 0.1, Animation.FIND_MODE_NEAREST), a.track_get_key_count(t)]
	_unrig(r)
	var answer := str(store.call("kotlin_width", length, step, keytime, keytrans, speedscale, playspeed,
		position, framespeed))
	_same(answer, expected, "the meta-driven scalar widths differ from the engine's own")
	print("ANIM_WIDTH ", answer)

# --- 1.5 the CURRENT signatures, called explicitly so both languages bind the same engine hash ------------------
func _compat() -> void:
	var r := _rig(true)
	var a: Animation = r.anim
	var p: AnimationPlayer = r.player
	var tree: AnimationTree = r.tree
	var sm: AnimationNodeStateMachine = r.sm
	var vt: int = r.vt
	p.play(&"run")
	p.seek(0.5, true, false)
	var seekpos := p.current_animation_position
	p.current_animation = StringName("run")
	p.assigned_animation = StringName("run")
	var ap := AnimationPlayer.new()
	ap.autoplay = StringName("run")
	var autoplay := ap.autoplay
	ap.autoplay = StringName("")
	ap.free()
	var value: Vector2 = a.value_track_interpolate(vt, 1.0, false)
	var bz := a.add_track(Animation.TYPE_BEZIER)
	a.track_set_path(bz, NodePath("Target:custom"))
	a.bezier_track_insert_key(bz, 0.0, 0.0)
	var key := a.bezier_track_insert_key(bz, 2.0, 10.0, Vector2(-0.25, 0), Vector2(0.25, 0))
	var inh := a.bezier_track_get_key_in_handle(bz, key)
	var found := a.track_find_key(vt, 2.0, Animation.FIND_MODE_EXACT, false, false)
	var na := AnimationNodeAnimation.new()
	na.animation = &"run"
	var b1 := AnimationNodeBlendSpace1D.new()
	b1.add_blend_point(na, 0.0, -1, StringName("p0"))
	var b2 := AnimationNodeBlendSpace2D.new()
	b2.auto_triangles = false
	b2.add_blend_point(na, Vector2(0, 0), -1, StringName("a"))
	var bt := AnimationNodeBlendTree.new()
	bt.add_node(&"anim", na, Vector2(10, 20))
	sm.add_node(&"extra", na, Vector2(10, 20))
	tree.tree_root = sm
	var pb: AnimationNodeStateMachinePlayback = tree.get("parameters/playback")
	pb.start(&"walk")
	pb.travel(&"idle", true)
	var travel := _j(pb.get_travel_path())
	var expected := "seekpos=%s typed=%s assigned=%s autoplay=%s value=%s bezierkey=%d handle=%s find=%d" % [
		seekpos == 0.5, p.current_animation, p.assigned_animation, autoplay,
		value == Vector2(10, 20), key, inh == Vector2(-0.25, 0), found]
	expected += " b1count=%d b1name=%s b2count=%d bthas=%s smhas=%s rootclass=%s travel=%s" % [
		b1.get_blend_point_count(), b1.get_blend_point_name(0), b2.get_blend_point_count(),
		bt.has_node(&"anim"), sm.has_node(&"extra"), tree.tree_root.get_class(), travel]
	_unrig(r)
	var answer := str(store.call("kotlin_compat", seekpos, value.x, value.y))
	_same(answer, expected, "the current-signature calls differ from the engine's own")
	print("ANIM_COMPAT ", answer)

# --- 1.5 the engine's REGISTRATION of the authoring virtuals ---------------------------------------------------
func _virtual() -> void:
	var node := AnimationNodeTimeScale.new()
	var ext := AnimationNodeExtension.new()
	var player := AnimationPlayer.new()
	var names := ["_get_caption", "_get_child_by_name", "_get_child_nodes", "_get_parameter_default_value",
		"_get_parameter_list", "_has_filter", "_is_parameter_read_only", "_process"]
	var parts: PackedStringArray = []
	for n in names:
		parts.append(_registration(node, n))
	var expected := "|".join(parts)
	expected += "|ext:" + _registration(ext, "_process_animation_node")
	expected += "|mixer:" + _registration(player, "_post_process_key_value")
	player.free()
	_same(str(store.call("kotlin_virtual")), expected, "the virtual registration predicates differ from the engine's own")
	print("ANIM_VIRTUAL ", expected)

func _registration(obj: Object, method: String) -> String:
	var listed := 0
	var flags := -1
	for m in obj.get_method_list():
		if String(m["name"]) == method:
			listed += 1
			flags = m["flags"]
	return "%s:%s:%d:%d" % [method, obj.has_method(method), listed, flags]
