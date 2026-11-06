extends Node

# P5-159 — matrix 1.15: ClassDB extension points the earlier probes did not reach, each through its engine caller:
# a Kotlin StyleBox drawn by Panel and sized by PanelContainer (with the native test_mask asking it), a
# Kotlin RichTextEffect called per glyph while RichTextLabel draws, Control._get_cursor_shape asked by the viewport on
# a pointer move, SubViewportContainer._propagate_input_event gating a SubViewport's input, and a Kotlin
# AnimationRootNode processed by an AnimationTree. Each compares with the engine's own answer or with an unscripted
# twin (the negative), and everything is freed at the end.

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

func _ready() -> void:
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
	print("EXTENSION_RESULT failures=", failures)
	get_tree().quit(1 if failures > 0 else 0)
