extends Node

# P5-334 scratch 5: deliberately reproduce the section ERR_FAILs while stopped, so the driver's
# "play first" ordering constraint rests on an archived measurement rather than a withdrawn log.

func _ready() -> void:
	print("S5_BEGIN")
	var a := Animation.new()
	a.length = 2.0
	var lib := AnimationLibrary.new()
	lib.add_animation(&"run", a)
	var p := AnimationPlayer.new()
	add_child(p)
	p.add_animation_library(&"", lib)
	p.root_node = NodePath("..")
	p.deterministic = true
	p.callback_mode_process = AnimationMixer.ANIMATION_CALLBACK_MODE_PROCESS_MANUAL
	print("S5 playing=", p.is_playing(), " cur=", p.current_animation)
	p.set_section(0.25, 1.5)
	print("S5 section has=", p.has_section(), " start=", p.get_section_start_time(), " end=", p.get_section_end_time())
	p.play(&"run")
	p.set_section(0.25, 1.5)
	print("S5 whileplaying has=", p.has_section(), " start=", p.get_section_start_time(), " end=", p.get_section_end_time())
	p.stop()
	p.free()
	print("S5_END")
	get_tree().quit(0)