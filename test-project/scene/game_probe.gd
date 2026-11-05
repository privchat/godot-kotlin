extends Node

# (P2-13 adds D–I below: save/load, input, animation, audio, UI click, room change.)
# P2-11 — the first game-path acceptance (NEXT_TODO P2 item 70): physics, a trigger signal and a collision, with real
# physics frames. Level: a Kotlin-scripted CharacterBody2D at x=0 (20×20) moving right at 240 px/s, an Area2D
# trigger at x=100, a StaticBody2D wall whose left face is at x=190. After the frames the body must have passed the
# trigger (the Kotlin closure heard `body_entered` exactly once) and be resting against the wall.

var failures := 0

func _ready() -> void:
	print("GAME_BEGIN godot=", Engine.get_version_info().get("string", "?"))
	var script = ResourceLoader.load("res://scripts/runner.kt")
	_check(script != null, "A", "runner.kt did not load")
	if script == null:
		_finish()
		return
	var wall := StaticBody2D.new()
	wall.name = "Wall"
	wall.position = Vector2(200, 0)
	wall.add_child(_shape(Vector2(20, 400)))
	add_child(wall)
	var area := Area2D.new()
	area.name = "Trigger"
	area.position = Vector2(100, 0)
	area.add_child(_shape(Vector2(20, 400)))
	add_child(area)
	var runner := CharacterBody2D.new()
	runner.name = "Runner"
	runner.add_child(_shape(Vector2(20, 20)))
	runner.set_script(script)
	add_child(runner)
	# Negative control (dev.py does not set it): a stationary runner must fail every outcome check below.
	if OS.get_environment("GODOT_KOTLIN_GAME_NEGATIVE") == "1":
		runner.set("speed", 0.0)
	var connection = runner.call("kotlin_watch", area)
	_check(int(connection) > 0, "A", "kotlin_watch answered %s" % str(connection))
	for i in 120:
		await get_tree().physics_frame
	var state := str(runner.call("kotlin_state"))
	print("GAME_STATE=", state)
	_check(state.contains("frames=") and int(state.split("frames=")[1].split(" ")[0]) >= 100, "B",
		"the Kotlin _physics_process ran too few times: %s" % state)
	_check(runner.position.x > 170.0 and runner.position.x <= 181.0, "B",
		"the body stopped at x=%s, expected against the wall face (180)" % runner.position.x)
	_check(state.contains("wall=true") and state.contains("collisions_seen=true"), "B", "no wall contact was reported: %s" % state)
	_check(state.ends_with("entered=Runner;"), "C", "the trigger was heard as '%s', expected exactly one Runner" % state)
	runner.queue_free()
	area.queue_free()
	wall.queue_free()
	await get_tree().process_frame
	await _level_paths()
	await _three_d()
	await _devices_and_ui()
	_files()
	_finish()

# K (P2-17): joypad state, a screen touch, a laid-out form, and three singletons — every value compared with the
# engine's own answer for the same thing.
func _devices_and_ui() -> void:
	var level_script = ResourceLoader.load("res://scripts/level_store.kt")
	var level := Node.new()
	level.name = "Devices"
	level.set_script(level_script)
	add_child(level)
	var pads := str(level.call("kotlin_joypad"))
	_check(pads == "button=true axis=-0.5" and Input.is_joy_button_pressed(0, JOY_BUTTON_A)
			and is_equal_approx(Input.get_joy_axis(0, JOY_AXIS_LEFT_X), -0.5), "K", "joypad answered %s" % pads)
	var ui := CanvasLayer.new()
	ui.name = "TouchUi"
	add_child(ui)
	# The touch is asserted where the engine delivers it: Viewport sends a ScreenTouch to the control under the finger
	# (scene/main/viewport.cpp:2233-2255) on every platform. Whether a *Button* then counts it as a press depends on
	# BaseButton's `get_viewport_transform().xform(get_viewport_rect()).has_point(local)` test
	# (scene/gui/base_button.cpp:73), which mixes spaces and was measured to hold on desktop headless and Android
	# release but not on the iOS simulator or Android debug — an engine-side, per-build difference recorded in TODO.
	var pad := Control.new()
	pad.name = "TouchPad"
	pad.position = Vector2(10, 10)
	pad.size = Vector2(120, 40)
	ui.add_child(pad)
	var edges := []
	pad.gui_input.connect(func(event):
		if event is InputEventScreenTouch:
			edges.append("down" if event.pressed else "up"))
	await get_tree().process_frame
	level.call("kotlin_touch", pad, Vector2(40, 25), true)
	await get_tree().process_frame
	level.call("kotlin_touch", pad, Vector2(40, 25), false)
	await get_tree().process_frame
	print("GAME_TOUCH edges=", edges, " platform=", OS.get_name(), " debug=", OS.is_debug_build())
	_check(edges == ["down", "up"], "K", "the injected touch reached the control as %s, expected [down, up]" % str(edges))
	var form_parent := Control.new()
	form_parent.name = "FormParent"
	form_parent.size = Vector2(300, 400)
	ui.add_child(form_parent)
	var form := str(level.call("kotlin_ui", form_parent))
	_check(form == "ratio=0.25 text=kotlin checked=true color=Color(r=0.0, g=0.5, b=1.0, a=1.0) children=4", "K",
		"the form answered %s" % form)
	await get_tree().process_frame
	var box = form_parent.get_node_or_null("Form")
	_check(box is VBoxContainer and box.get_child(1).position.y > box.get_child(0).position.y
			and box.get_node("Swatch").size.y >= 12.0, "K", "the VBoxContainer did not lay its children out: %s" % str(box))
	var singles := str(level.call("kotlin_singletons"))
	_check(singles == "name=%s buses_ok=true display=%s" % [ProjectSettings.get_setting("application/config/name"), DisplayServer.get_name()],
		"K", "the singletons answered %s" % singles)
	level.queue_free()
	ui.queue_free()
	await get_tree().process_frame

# J (P2-16): the 3D path. A box body at y=3 falls onto a floor whose top is at y=0 (box half height 0.5, so it rests at
# y≈0.5), through an Area3D trigger spanning y∈[1, 2].
func _three_d() -> void:
	var script = ResourceLoader.load("res://scripts/runner3d.kt")
	_check(script != null, "J", "runner3d.kt did not load")
	if script == null:
		return
	var world := Node3D.new()
	world.name = "World3D"
	add_child(world)
	var floor := StaticBody3D.new()
	floor.name = "Floor"
	floor.position = Vector3(0, -0.5, 0)
	floor.add_child(_box(Vector3(10, 1, 10)))
	world.add_child(floor)
	var trigger := Area3D.new()
	trigger.name = "Trigger3D"
	trigger.position = Vector3(0, 1.5, 0)
	trigger.add_child(_box(Vector3(4, 1, 4)))
	world.add_child(trigger)
	var body := CharacterBody3D.new()
	body.name = "Faller"
	body.position = Vector3(0, 3, 0)
	body.add_child(_box(Vector3(1, 1, 1)))
	body.set_script(script)
	world.add_child(body)
	body.call("kotlin_watch", trigger)
	for i in 180:
		await get_tree().physics_frame
	var state := str(body.call("kotlin_state"))
	print("GAME_3D=", state)
	_check(state.contains("floor=true"), "J", "the body is not on the floor: %s" % state)
	_check(abs(body.position.y - 0.5) < 0.05, "J", "the body rests at y=%s, expected ≈0.5" % body.position.y)
	_check(state.ends_with("entered=Faller;"), "J", "the 3D trigger was heard as %s" % state)
	world.queue_free()
	await get_tree().process_frame

func _box(size: Vector3) -> CollisionShape3D:
	var shape := CollisionShape3D.new()
	var box := BoxShape3D.new()
	box.size = size
	shape.shape = box
	return shape

# D–I (P2-13): the rest of item 70, driven by level_store.kt through the generated engine API.
func _level_paths() -> void:
	var level_script = ResourceLoader.load("res://scripts/level_store.kt")
	_check(level_script != null, "D", "level_store.kt did not load")
	if level_script == null:
		return
	var level := Node.new()
	level.name = "Level"
	level.set_script(level_script)
	add_child(level)

	# D: save a resource to user:// and load it back, bypassing the cache.
	var saved := str(level.call("kotlin_save_load", "checkpoint-3"))
	_check(saved == "saved=0 name=checkpoint-3 distinct=true owns=true", "D", "save/load answered %s" % saved)
	var on_disk = ResourceLoader.load("user://kotlin_level_save.tres", "", ResourceLoader.CACHE_MODE_IGNORE)
	_check(on_disk != null and on_disk.resource_name == "checkpoint-3", "D", "the engine reads the saved file as %s" % str(on_disk))

	# E: an input action pressed and released, and a key event injected through Input.parse_input_event.
	var input := str(level.call("kotlin_input"))
	_check(input == "action=true/true key=true/true", "E", "input answered %s" % input)

	# F: an animation built here, played from Kotlin; the animated property has moved after some frames.
	var mover := Node2D.new()
	mover.name = "Mover"
	add_child(mover)
	var anim_player := AnimationPlayer.new()
	anim_player.name = "MoverAnim"
	mover.add_child(anim_player)
	var animation := Animation.new()
	animation.length = 1.0
	var track := animation.add_track(Animation.TYPE_VALUE)
	animation.track_set_path(track, NodePath(".:position"))
	animation.track_insert_key(track, 0.0, Vector2(0, 0))
	animation.track_insert_key(track, 1.0, Vector2(100, 0))
	var library := AnimationLibrary.new()
	library.add_animation("slide", animation)
	anim_player.add_animation_library("", library)
	var played := str(level.call("kotlin_play", anim_player, "slide"))
	_check(played == "playing=true current=slide", "F", "play answered %s" % played)
	for i in 20:
		await get_tree().process_frame
	_check(mover.position.x > 0.0, "F", "the animation did not move its target (x=%s)" % mover.position.x)

	# G: audio playing (a generator stream, which any audio driver — including the dummy one — accepts).
	var audio := AudioStreamPlayer.new()
	audio.name = "Beeper"
	audio.stream = AudioStreamGenerator.new()
	add_child(audio)
	var sound := str(level.call("kotlin_audio", audio))
	_check(sound == "playing=true" and audio.playing, "G", "audio answered %s (engine playing=%s)" % [sound, audio.playing])

	# H: a UI button pressed by a real left-click pushed through the viewport, heard by a Kotlin closure.
	var ui := CanvasLayer.new()
	ui.name = "Ui"
	add_child(ui)
	var button := Button.new()
	button.name = "Start"
	button.position = Vector2(10, 10)
	button.size = Vector2(120, 40)
	button.text = "Start"
	ui.add_child(button)
	await get_tree().process_frame
	var presses = level.call("kotlin_click", button, Vector2(40, 25))
	_check(int(presses) == 1, "H", "the button was pressed %s time(s) by the injected click" % str(presses))

	# I: change rooms — instance one scene, then replace it with another.
	var rooms := Node.new()
	rooms.name = "Rooms"
	add_child(rooms)
	var first := str(level.call("kotlin_enter_room", rooms, "res://scene/room_a.tscn"))
	_check(first == "room=RoomA children=2", "I", "entering room A answered %s" % first)
	var second := str(level.call("kotlin_enter_room", rooms, "res://scene/room_b.tscn"))
	await get_tree().process_frame
	_check(second == "room=RoomB children=1", "I", "entering room B answered %s" % second)
	_check(rooms.get_child_count() == 1 and rooms.get_child(0).name == "RoomB", "I",
		"after the change the rooms node holds %s" % str(rooms.get_children()))

	# Engine attribution, measured in plain GDScript (no Kotlin involved): under the headless Dummy audio driver a
	# stream that has played leaves its playback (AudioStreamGenerator + AudioStreamGeneratorPlayback, or the WAV
	# pair) registered with AudioServer, and freeing the player leaks both at exit in most runs — stop() alone is
	# not enough. stop(), clearing the stream and letting ~60 frames pass is what retires it (3/3 runs clean).
	audio.stop()
	audio.stream = null
	for i in 60:
		await get_tree().process_frame
	for node in [level, mover, audio, ui, rooms]:
		node.queue_free()
	await get_tree().process_frame

func _shape(size: Vector2) -> CollisionShape2D:
	var shape := CollisionShape2D.new()
	var rect := RectangleShape2D.new()
	rect.size = size
	shape.shape = rect
	return shape

func _finish() -> void:
	print("GAME_RESULT failures=", failures)
	preload("res://scene/probe_result.gd").finish(get_tree(), "game_probe", failures)

func _check(condition: bool, case: String, detail: String) -> void:
	if not condition:
		failures += 1
		print("GAME_FAIL ", case, ": ", detail)

# L (P5-5): files and directories from Kotlin through the generated FileAccess/DirAccess; GDScript checks the same
# path independently afterwards.
func _files() -> void:
	var level = Node.new()
	level.set_script(load("res://scripts/level_store.kt"))
	add_child(level)
	var dir := "user://kotlin_files_probe"
	var answer := str(level.call("kotlin_files", dir))
	print("GAME_FILES ", answer)
	_check(answer == "made=0 text=alpha|beta first=alpha length=10 listed=[notes.txt] existed=true removed=0 gone=true", "L",
		"files answered %s" % answer)
	_check(DirAccess.dir_exists_absolute(dir) and not FileAccess.file_exists(dir + "/notes.txt"), "L",
		"GDScript sees the directory %s and the file %s" % [DirAccess.dir_exists_absolute(dir), FileAccess.file_exists(dir + "/notes.txt")])
	DirAccess.remove_absolute(dir)
	level.queue_free()
