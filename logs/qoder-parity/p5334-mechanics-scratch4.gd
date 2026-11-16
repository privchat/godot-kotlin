extends Node

# P5-334 scratch 4: tree playback with the library intact, plus the resource/sprite tail.
# Deleted after the answers are read; not a committed probe.

func _ready() -> void:
	print("S4_BEGIN")
	var a1 := Animation.new()
	a1.length = 2.0
	var t1 := a1.add_track(Animation.TYPE_VALUE)
	a1.track_set_path(t1, NodePath("Target:position"))
	a1.track_insert_key(t1, 0.0, Vector2(0, 0))
	a1.track_insert_key(t1, 2.0, Vector2(20, 40))
	var lib := AnimationLibrary.new()
	print("S4 libadd=", lib.add_animation(&"run", a1))
	var target := Node2D.new()
	target.name = "Target"
	add_child(target)
	var player := AnimationPlayer.new()
	player.name = "Player"
	add_child(player)
	player.add_animation_library(&"", lib)
	player.root_node = NodePath("..")
	player.deterministic = true
	player.callback_mode_process = AnimationMixer.ANIMATION_CALLBACK_MODE_PROCESS_MANUAL
	var tree := AnimationTree.new()
	tree.name = "Tree"
	add_child(tree)
	var sm := AnimationNodeStateMachine.new()
	var na := AnimationNodeAnimation.new()
	na.animation = &"run"
	sm.add_node(&"walk", na, Vector2(10, 20))
	var na2 := AnimationNodeAnimation.new()
	na2.animation = &"run"
	sm.add_node(&"idle", na2, Vector2(30, 40))
	var tr := AnimationNodeStateMachineTransition.new()
	tr.xfade_time = 0.25
	tr.switch_mode = AnimationNodeStateMachineTransition.SWITCH_MODE_AT_END
	tr.advance_mode = AnimationNodeStateMachineTransition.ADVANCE_MODE_ENABLED
	sm.add_transition(&"walk", &"idle", tr)
	tree.tree_root = sm
	tree.anim_player = NodePath("../Player")
	tree.active = true
	tree.deterministic = true
	tree.callback_mode_process = AnimationMixer.ANIMATION_CALLBACK_MODE_PROCESS_MANUAL
	var pb = tree.get("parameters/playback")
	pb.start(&"walk")
	tree.advance(0.5)
	print("S4 pb node=", pb.get_current_node(), " playing=", pb.is_playing(), " pos=", pb.get_current_play_position(),
		" len=", pb.get_current_length(), " travel=", pb.get_travel_path(),
		" fadelen=", pb.get_fading_from_length(), " fadepos=", pb.get_fading_from_play_position(),
		" fadelength=", pb.get_fading_length(), " fadeposition=", pb.get_fading_position(),
		" fadenode=", pb.get_fading_from_node(), " target=", target.position)
	pb.travel(&"idle")
	print("S4 travel path=", pb.get_travel_path())
	tree.advance(0.5)
	print("S4 after travel node=", pb.get_current_node(), " pos=", pb.get_current_play_position(),
		" len=", pb.get_current_length(), " travel=", pb.get_travel_path())
	pb.stop()
	print("S4 stopped playing=", pb.is_playing(), " node=", pb.get_current_node())
	pb.start(&"walk", false)
	tree.advance(0.25)
	print("S4 restart pos=", pb.get_current_play_position(), " treeparam=", tree.get("parameters/walk/current_position"))
	print("S4 filters type=", sm.filters.get_typed_builtin(), " ", na.filters)
	na.filter_enabled = true
	na.set_filter_path(NodePath("Target:position"), true)
	print("S4 na filters=", na.filters, " typeof=", typeof(na.filters[0]) if na.filters.size() > 0 else -1,
		" filtered=", na.is_path_filtered(NodePath("Target:position")))

	# one shot / transition / state machine transition
	var os := AnimationNodeOneShot.new()
	os.fadein_time = 0.25
	os.fadeout_time = 0.5
	os.mix_mode = AnimationNodeOneShot.MIX_MODE_BLEND
	os.autorestart = true
	os.autorestart_delay = 1.0
	os.autorestart_random_delay = 0.5
	os.break_loop_at_end = true
	os.abort_on_reset = true
	print("S4 os in=", os.fadein_time, " out=", os.fadeout_time, " mix=", os.mix_mode,
		" auto=", os.has_autorestart(), " delay=", os.autorestart_delay, " rand=", os.autorestart_random_delay,
		" break=", os.is_loop_broken_at_end(), " abort=", os.is_aborted_on_reset(),
		" setin=", os.get_fadein_time())
	var trn := AnimationNodeTransition.new()
	trn.input_count = 2
	trn.xfade_time = 0.25
	trn.set_input_reset(0, true)
	trn.set_input_as_auto_advance(1, true)
	trn.set_input_break_loop_at_end(0, true)
	print("S4 tr count=", trn.input_count, " xfade=", trn.xfade_time, " reset=", trn.is_input_reset(0),
		" auto=", trn.is_input_set_as_auto_advance(1), " break=", trn.is_input_loop_broken_at_end(0),
		" self=", trn.allow_transition_to_self)
	var smt := AnimationNodeStateMachineTransition.new()
	smt.xfade_time = 0.25
	smt.priority = 2
	smt.switch_mode = AnimationNodeStateMachineTransition.SWITCH_MODE_AT_END
	smt.advance_mode = AnimationNodeStateMachineTransition.ADVANCE_MODE_AUTO
	smt.advance_condition = &"go"
	smt.advance_expression = "x > 1"
	smt.break_loop_at_end = true
	smt.reset = false
	print("S4 smt xfade=", smt.xfade_time, " prio=", smt.priority, " switch=", smt.switch_mode,
		" advance=", smt.advance_mode, " cond=", smt.advance_condition, " expr=", smt.advance_expression,
		" break=", smt.break_loop_at_end, " reset=", smt.reset)

	# markers + bezier + rotation/scale/blendshape/position tracks
	var a2 := Animation.new()
	a2.length = 2.0
	a2.add_marker(&"start", 0.0)
	a2.add_marker(&"mid", 1.0)
	a2.set_marker_color(&"mid", Color(1, 0, 0, 1))
	print("S4 markers names=", a2.get_marker_names(), " at=", a2.get_marker_at_time(1.0),
		" next=", a2.get_next_marker(0.0), " prev=", a2.get_prev_marker(2.0),
		" time=", a2.get_marker_time(&"mid"), " color=", a2.get_marker_color(&"mid"),
		" has=", a2.has_marker(&"mid"))
	a2.remove_marker(&"start")
	print("S4 markers after=", a2.get_marker_names())
	var bz := a2.add_track(Animation.TYPE_BEZIER)
	a2.bezier_track_insert_key(bz, 0.0, 0.0, Vector2(-0.25, 0), Vector2(0.25, 0))
	a2.bezier_track_insert_key(bz, 2.0, 10.0, Vector2(-0.25, 0), Vector2(0.25, 0))
	print("S4 bezier val=", a2.bezier_track_interpolate(bz, 1.0), " in=", a2.bezier_track_get_key_in_handle(bz, 0),
		" out=", a2.bezier_track_get_key_out_handle(bz, 1), " keyval=", a2.bezier_track_get_key_value(bz, 1))
	var rt := a2.add_track(Animation.TYPE_ROTATION_3D)
	a2.rotation_track_insert_key(rt, 0.0, Quaternion(0, 0, 0, 1))
	a2.rotation_track_insert_key(rt, 2.0, Quaternion(0, 0, 1, 0))
	print("S4 rot=", a2.rotation_track_interpolate(rt, 1.0))
	var st := a2.add_track(Animation.TYPE_SCALE_3D)
	a2.scale_track_insert_key(st, 0.0, Vector3(1, 1, 1))
	a2.scale_track_insert_key(st, 2.0, Vector3(3, 3, 3))
	print("S4 scale=", a2.scale_track_interpolate(st, 1.0))
	var bs := a2.add_track(Animation.TYPE_BLEND_SHAPE)
	a2.blend_shape_track_insert_key(bs, 0.0, 0.0)
	a2.blend_shape_track_insert_key(bs, 2.0, 1.0)
	print("S4 blendshape=", a2.blend_shape_track_interpolate(bs, 1.0))
	var pt := a2.add_track(Animation.TYPE_POSITION_3D)
	a2.position_track_insert_key(pt, 0.0, Vector3(0, 0, 0))
	a2.position_track_insert_key(pt, 2.0, Vector3(10, 20, 30))
	print("S4 pos=", a2.position_track_interpolate(pt, 1.0), " tracks=", a2.get_track_count(),
		" type=", a2.track_get_type(pt))

	# sprite frames + animated sprite 2d/3d
	var sf := SpriteFrames.new()
	sf.add_animation(&"run")
	var img := Image.create(4, 4, false, Image.FORMAT_RGBA8)
	var tex := ImageTexture.create_from_image(img)
	sf.add_frame(&"run", tex, 0.5)
	sf.set_animation_speed(&"run", 8.0)
	sf.set_animation_loop(&"run", true)
	sf.set_animation_loop_mode(&"run", SpriteFrames.LOOP_LINEAR)
	print("S4 sf names=", sf.get_animation_names(), " speed=", sf.get_animation_speed(&"run"),
		" frames=", sf.get_frame_count(&"run"), " dur=", sf.get_frame_duration(&"run", 0),
		" tex=", sf.get_frame_texture(&"run", 0) != null, " loop=", sf.get_animation_loop(&"run"),
		" mode=", sf.get_animation_loop_mode(&"run"), " anims=", sf.animations)
	sf.set_frame(&"run", 0, tex, 0.25)
	print("S4 sf setframe dur=", sf.get_frame_duration(&"run", 0))
	sf.duplicate_animation(&"run", &"copy")
	sf.rename_animation(&"copy", &"copy2")
	print("S4 sf dup names=", sf.get_animation_names())
	sf.remove_frame(&"copy2", 0)
	sf.clear(&"copy2")
	sf.remove_animation(&"copy2")
	print("S4 sf after names=", sf.get_animation_names(), " frames=", sf.get_frame_count(&"run"))
	var sp2 := AnimatedSprite2D.new()
	sp2.sprite_frames = sf
	sp2.animation = &"run"
	sp2.frame = 0
	sp2.speed_scale = 2.0
	sp2.centered = false
	sp2.offset = Vector2(1, 2)
	sp2.flip_h = true
	sp2.play(&"run")
	print("S4 sp2 playing=", sp2.is_playing(), " frame=", sp2.frame, " speed=", sp2.speed_scale,
		" progress=", sp2.frame_progress, " centered=", sp2.centered, " offset=", sp2.offset,
		" flip=", sp2.flip_h, " autoplay=", sp2.autoplay)
	sp2.set_frame_and_progress(0, 0.5)
	print("S4 sp2 setfp frame=", sp2.frame, " progress=", sp2.frame_progress)
	sp2.pause()
	print("S4 sp2 paused=", sp2.is_playing())
	sp2.play_backwards(&"run")
	sp2.stop()
	print("S4 sp2 stopped=", sp2.is_playing())
	var sp3 := AnimatedSprite3D.new()
	sp3.sprite_frames = sf
	sp3.animation = &"run"
	sp3.play(&"run")
	print("S4 sp3 class=", sp3.get_class(), " anim=", sp3.animation, " playing=", sp3.is_playing(),
		" frame=", sp3.frame, " speed=", sp3.speed_scale)
	sp3.stop()
	sp3.free()
	sp2.free()
	sf.clear_all()
	print("S4 sf clearall=", sf.get_animation_names().size())
	tree.active = false
	player.free()
	tree.free()
	target.free()
	print("S4_END")
	get_tree().quit(0)