extends Node

# P5-333 — matrix 1.8 (输入) parity, run in BOTH the Kotlin project and the official C# reference project by
# parity/csharp_reference.py, which swaps res://scripts/input_store.kt -> res://scripts/InputStore.cs and compares
# every INPUT_ line.
#
# The C# baseline column said "全 + 事件类型化", a document inference. The measurement pins what each language's
# typed input surface actually reaches:
#   * C# emits Input/InputMap as `public static partial class` with no base class and a lazily fetched
#     `Singleton` of type `<Name>Instance` (modules/mono/editor/bindings_generator.cpp:2182-2194, :2316-2334,
#     :4443-4453); every method is static (:3082-3089) and every property is static (:2775-2789). Kotlin emits one
#     `object Input : GodotObject()` holding the real engine id. INPUT_SINGLETON is the cell that measures whether
#     the two shapes reach the SAME engine object.
#   * C# scalar widths come from the dump's `meta` slot (:3707-3757): int32 -> int, char32 -> long, float -> float.
#     Kotlin reads Long/Double everywhere. INPUT_WIDTH measures the difference behaviourally with float32-exact
#     values; the declaration census itself lives in logs/qoder-parity/p5333-inventory.log (102 scalar slots,
#     98 differing in width, 4 the same width under a different spelling).
#   * a typed ARRAY return keeps the plain builtin element (:4095-4097, :4794) — `Array<int> GetConnectedJoypads()`,
#     `Array<StringName> GetActions()`, `Array<InputEvent> ActionGetEvents(…)` — while a PACKED array is a different
#     mechanism (:4979) and becomes `int[] GetJoyTouchpadFingers(int, int)`. Kotlin spells the first three
#     List<Long> / List<Any?> / List<InputEvent?> and the last List<Long>.
#   * the enum-suffix rule (:4351-4357) renames Input.MouseMode to Input.MouseModeEnum because it collides with the
#     MouseMode property; pascal_to_pascal_case (naming_utils.cpp:145-190) renames InputEventMIDI -> InputEventMidi
#     and MIDIMessage -> MidiMessage; the prefix rule (:1457-1525) turns KEY_0 into Key.Key0 but MIDI_MESSAGE_NOTE_ON
#     into MidiMessage.NoteOn. 235 of the 300 constants in the ten reachable enums are spelled differently, so
#     EVERY enum value crosses this driver as an INTEGER handed in from GDScript and is rebuilt with the language's
#     own value class / cast. No cell embeds a constant name.
#   * the five input virtuals are `public virtual` in C# (:3082-3091) over the engine's GDVIRTUAL1 declarations
#     (scene/main/node.h:441-444, scene/gui/control.h:501). INPUT PROCESSING IS THE ENGINE'S, not the binding's:
#     scene/main/node.cpp:255-270 turns set_process_input / shortcut / unhandled / unhandled_key on at
#     NOTIFICATION_READY for each virtual the script instance overrides. INPUT_INJECT counts what arrives.
#
# There is no GDScript twin class here: the driver's OWN Input/InputMap reads and its OWN InputEvent twins are the
# language-neutral witness. Every engine-computed value (instance ids, as_text strings, modifier masks, action
# descriptions, strengths, the joypad answers, mouseMode/cursorShape) is read in GDScript and handed IN.
#
# Headless facts this driver depends on, read from the engine source rather than guessed:
#   * Input.get_joy_name is NON-const (core/input/input.cpp:627-630) and HashMap's non-const operator[] inserts a
#     default entry for a missing key (core/templates/hash_map.h:572-580), while get_joy_guid/get_joy_info ERR_FAIL
#     when the device is absent (input.cpp:2408-2416). So get_joy_name(0) runs FIRST here and in the store; the
#     inserted entry has connected=false, so the pad list stays empty and no engine error is printed.
#   * DisplayServerHeadless leaves mouse_set_mode/cursor_set_shape empty (servers/display/display_server_headless.h:
#     164-174), so INPUT_FLAGS reads mouseMode/cursorShape and only writes the three emulate/ignore booleans.
#   * InputMap's mutators ERR_FAIL on a missing action (core/input/input_map.cpp:118-256) and
#     load_from_project_settings (:325-357) clears the whole map, so the action cell uses a temporary action of its
#     own and never reloads the project settings.
#   * Viewport::push_input runs _input -> GUI -> _unhandled_input in that order (scene/main/viewport.cpp:3568-3580),
#     and headless the local-coordinates form is the one that picks a control (measured in game_probe.gd's H group),
#     so INPUT_GUI pushes with `true`.
#
# Every cell below must hold in BOTH languages and increments `failures` when it does not.

const STORE_PATH := "res://scripts/input_store.kt"

var failures := 0
var store: Control = null
var layer: CanvasLayer = null

func _check(condition: bool, detail: String) -> void:
	if not condition:
		failures += 1
		print("INPUT_FAIL ", detail)

func _ready() -> void:
	print("INPUT_BEGIN godot=", Engine.get_version_info().get("string", "?"))
	var store_res = load(STORE_PATH)
	_check(store_res != null, "the input script resource did not load")
	if store_res == null:
		print("INPUT_RESULT failures=", failures)
		preload("res://scene/probe_result.gd").finish(get_tree(), "input_probe", failures)
		return
	# A Control under a CanvasLayer, the shape game_probe.gd's H group measured headless. The rectangle stays EMPTY
	# until INPUT_GUI so no earlier injection can be picked by the GUI.
	layer = CanvasLayer.new()
	layer.name = "InputLayer"
	add_child(layer)
	store = Control.new()
	store.name = "Store"
	store.set_script(store_res)
	store.position = Vector2(10, 10)
	store.size = Vector2.ZERO
	store.mouse_filter = Control.MOUSE_FILTER_STOP
	layer.add_child(store)
	await get_tree().process_frame
	_singleton()
	_key()
	_modifiers()
	_mouse()
	_joypad_events()
	_joypad_state()
	_action_map()
	_action_state()
	_key_state()
	_enum()
	_midi()
	_width()
	_inject()
	await _gui()
	_flags()
	layer.remove_child(store)
	store.free()
	layer.free()
	print("INPUT_RESULT failures=", failures)
	preload("res://scene/probe_result.gd").finish(get_tree(), "input_probe", failures)

# --- 1.8 the typed singleton entry points and a static property round trip ---------------------------------------
func _singleton() -> void:
	var answer := str(store.call("kotlin_singleton", Input.get_instance_id(), InputMap.get_instance_id(),
		InputMap.has_action("ui_accept"), Input.use_accumulated_input))
	_check(answer == "reach=true action=true prop=true wrote=true restored=true chan=true",
		"the typed Input/InputMap entry points differ from the engine's own: %s" % answer)
	_check(Input.use_accumulated_input == Input.is_using_accumulated_input(),
		"the store left use_accumulated_input at %s" % Input.use_accumulated_input)
	print("INPUT_SINGLETON ", answer)

# --- 1.8 InputEventKey: every property, its accessor twin and the four as_text spellings --------------------------
func _key() -> void:
	var code := KEY_K
	var twin := InputEventKey.new()
	twin.keycode = code
	twin.physical_keycode = code
	twin.key_label = code
	twin.unicode = 107
	twin.location = KEY_LOCATION_LEFT
	twin.echo = true
	twin.pressed = true
	twin.device = 3
	var answer := str(store.call("kotlin_key", code, code, 107, KEY_LOCATION_LEFT,
		twin.as_text(), twin.as_text_keycode(), twin.as_text_physical_keycode(), twin.as_text_location(),
		twin.get_keycode_with_modifiers(), twin.get_physical_keycode_with_modifiers()))
	# actiontype=true is the engine's own constant: InputEventKey overrides is_action_type to return true
	# (core/input/input_event.h:193) while the InputEvent base returns false (input_event.cpp:111-113).
	_check(answer == "code=true physical=true label=true unicode=true location=true echo=true pressed=true device=true text=true ktext=true ptext=true ltext=true mods=true pmods=true lmods=true chan=true released=false actiontype=true",
		"the InputEventKey surface differs from the engine's own: %s" % answer)
	print("INPUT_KEY ", answer)

# --- 1.8 the modifier surface, through InputEventKey because InputEventWithModifiers is not instantiable ----------
func _modifiers() -> void:
	var twin := InputEventKey.new()
	twin.keycode = KEY_K
	twin.shift_pressed = true
	twin.ctrl_pressed = true
	var answer := str(store.call("kotlin_modifiers", KEY_K, twin.get_modifiers_mask(),
		twin.is_command_or_control_pressed(), twin.get_keycode_with_modifiers()))
	_check(answer == "shift=true ctrl=true alt=true meta=true autoremap=true mask=true cmd=true mods=true chan=true upcast=true wrongcast=true",
		"the modifier surface differs from the engine's own: %s" % answer)
	print("INPUT_MODIFIERS ", answer)

# --- 1.8 the mouse button/motion surfaces, isMatch and accumulate -------------------------------------------------
func _mouse() -> void:
	var twin := InputEventMouseButton.new()
	twin.button_index = MOUSE_BUTTON_LEFT
	twin.position = Vector2(10, 20)
	twin.global_position = Vector2(30, 40)
	twin.button_mask = MOUSE_BUTTON_MASK_LEFT
	twin.double_click = true
	twin.factor = 0.5
	twin.pressed = true
	twin.canceled = false
	var other := twin.duplicate()
	# as_text and is_match are read BEFORE accumulate, which mutates the receiver (it adds the factor).
	var text := twin.as_text()
	var exact := twin.is_match(other, true)
	var loose := twin.is_match(other, false)
	var accum := twin.accumulate(other)
	var answer := str(store.call("kotlin_mouse", MOUSE_BUTTON_LEFT, MOUSE_BUTTON_MASK_LEFT, text, exact, loose, accum))
	_check(answer == "index=true pos=true global=true mask=true double=true factor=true pressed=true canceled=true text=true match=true matchloose=true rel=true vel=true srel=true svel=true tilt=true pressure=true inverted=true chan=true accum=true",
		"the mouse surface differs from the engine's own: %s" % answer)
	print("INPUT_MOUSE ", answer)

# --- 1.8 the joypad event classes: construction and round trip ----------------------------------------------------
func _joypad_events() -> void:
	var answer := str(store.call("kotlin_joypad_events", JOY_BUTTON_A, JOY_AXIS_LEFT_X))
	_check(answer == "button=true pressed=true pressure=true device=true axis=true value=true mdevice=true chan=true",
		"the joypad event surface differs from the engine's own: %s" % answer)
	print("INPUT_JOYPAD_EVENTS ", answer)

# --- 1.8 the headless joypad state: no pad, so the empty/zero answers are the measurement -------------------------
func _joypad_state() -> void:
	# get_joy_name FIRST — see the header. Without it get_joy_guid/get_joy_info print an engine error in headless.
	var joy_name := Input.get_joy_name(0)
	var answer := str(store.call("kotlin_joypad_state", Input.get_connected_joypads().size(),
		Input.is_joy_known(0), Input.get_joy_axis(0, JOY_AXIS_LEFT_X), joy_name,
		Input.get_joy_info(0).size(), Input.get_joy_guid(0), Input.get_joy_touchpad_fingers(0, 0).size()))
	_check(answer == "connected=true known=true axis=true name=true info=true guid=true fingers=true",
		"the headless joypad state differs from the engine's own: %s" % answer)
	print("INPUT_JOYPAD_STATE ", answer)

# --- 1.8 the whole InputMap action lifecycle on a temporary action of the driver's own ----------------------------
func _action_map() -> void:
	var action := "input_probe_twin"
	var baseline := InputMap.get_actions().size()
	InputMap.add_action(action, 0.5)
	var dz := InputMap.action_get_deadzone(action)
	InputMap.action_set_deadzone(action, 0.25)
	var dz2 := InputMap.action_get_deadzone(action)
	var bound := InputEventKey.new()
	bound.keycode = KEY_K
	bound.physical_keycode = KEY_K
	bound.pressed = true
	InputMap.action_add_event(action, bound)
	var has_event := InputMap.action_has_event(action, bound)
	var events_size := InputMap.action_get_events(action).size()
	# A SECOND identically configured event: action_add_event normalizes device 0 to DEVICE_ID_KEYBOARD
	# (input_map.cpp:203-215), so the stored object itself would not answer the same question.
	var probe := InputEventKey.new()
	probe.keycode = KEY_K
	probe.physical_keycode = KEY_K
	probe.pressed = true
	var loose := InputMap.event_is_action(probe, action, false)
	var exact := InputMap.event_is_action(probe, action, true)
	var desc := InputMap.get_action_description(action)
	var size := InputMap.get_actions().size()
	InputMap.action_erase_event(action, bound)
	InputMap.action_erase_events(action)
	InputMap.erase_action(action)
	var answer := str(store.call("kotlin_action_map", baseline, dz, dz2, desc, events_size,
		has_event, loose, exact, size, KEY_K))
	_check(answer == "has=true dz=true dz2=true added=true events=true hasevent=true isaction=true exact=true desc=true size=true contains=true erased=true cleared=true gone=true back=true",
		"the InputMap lifecycle differs from the engine's own: %s" % answer)
	_check(InputMap.get_actions().size() == baseline,
		"the store left the action map at %s want=%s" % [InputMap.get_actions().size(), baseline])
	print("INPUT_ACTION_MAP ", answer)

# --- 1.8 the action state machine on a built-in action ------------------------------------------------------------
func _action_state() -> void:
	var action := "ui_right"
	Input.action_press(action, 0.5)
	var pressed := Input.is_action_pressed(action)
	var just := Input.is_action_just_pressed(action)
	var strength := Input.get_action_strength(action)
	var raw := Input.get_action_raw_strength(action)
	var anything := Input.is_anything_pressed()
	Input.action_release(action)
	var released := not Input.is_action_pressed(action)
	var just_rel := Input.is_action_just_released(action)
	var after := Input.get_action_strength(action)
	var answer := str(store.call("kotlin_action_state", action, pressed, just, strength, raw,
		anything, released, just_rel, after))
	_check(answer == "pressed=true just=true strength=true raw=true anything=true released=true justrel=true after=true",
		"the action state machine differs from the engine's own: %s" % answer)
	print("INPUT_ACTION_STATE ", answer)

# --- 1.8 the key/mouse state after a real injection through Input.parse_input_event -------------------------------
func _key_state() -> void:
	var code := KEY_P
	var down := InputEventKey.new()
	down.keycode = code
	down.physical_keycode = code
	down.pressed = true
	Input.parse_input_event(down)
	var click := InputEventMouseButton.new()
	click.button_index = MOUSE_BUTTON_LEFT
	click.button_mask = MOUSE_BUTTON_MASK_LEFT
	click.pressed = true
	# Far outside the store's (still empty) rectangle, so the GUI cannot pick it.
	click.position = Vector2(900, 900)
	click.global_position = Vector2(900, 900)
	Input.parse_input_event(click)
	Input.flush_buffered_events()
	var answer := str(store.call("kotlin_key_state", code, Input.is_key_pressed(code),
		Input.is_physical_key_pressed(code), Input.is_mouse_button_pressed(MOUSE_BUTTON_LEFT)))
	_check(answer == "key=true physical=true mouse=true",
		"the injected key/mouse state differs from the engine's own: %s" % answer)
	print("INPUT_KEY_STATE ", answer)
	# A duplicate is a NEW object: re-parsing the same one in a frame is what input.cpp:1648 warns about.
	var up := down.duplicate()
	up.pressed = false
	Input.parse_input_event(up)
	var release := click.duplicate()
	release.pressed = false
	release.button_mask = 0
	Input.parse_input_event(release)
	Input.flush_buffered_events()

# --- 1.8 the ten enums' engine integers and the bitfield algebra --------------------------------------------------
func _enum() -> void:
	var answer := str(store.call("kotlin_enum", KEY_0,
		MOUSE_BUTTON_MASK_LEFT | MOUSE_BUTTON_MASK_RIGHT,
		KEY_MASK_SHIFT | KEY_MASK_CTRL, JOY_BUTTON_INVALID, MIDI_MESSAGE_NOTE_ON,
		Input.get_mouse_mode(), Input.get_current_cursor_shape()))
	_check(answer == "key0=true mask=true contains=true modmask=true joybutton=true joyaxis=true midi=true mousemode=true cursor=true modeprop=true",
		"the enum integers differ from the engine's own: %s" % answer)
	print("INPUT_ENUM ", answer)

# --- 1.8 InputEventMIDI (C# InputEventMidi) and the engine's own as_text override ---------------------------------
func _midi() -> void:
	var twin := InputEventMIDI.new()
	twin.message = MIDI_MESSAGE_NOTE_ON
	twin.channel = 1
	twin.pitch = 60
	twin.velocity = 100
	twin.instrument = 2
	twin.pressure = 64
	twin.controller_number = 7
	twin.controller_value = 127
	var answer := str(store.call("kotlin_midi", MIDI_MESSAGE_NOTE_ON, twin.as_text()))
	_check(answer == "message=true channel=true pitch=true velocity=true instrument=true pressure=true cnumber=true cvalue=true text=true chan=true",
		"the MIDI surface differs from the engine's own: %s" % answer)
	print("INPUT_MIDI ", answer)

# --- 1.8 the meta-driven scalar widths, with values exact in float32 ----------------------------------------------
func _width() -> void:
	Input.action_press("ui_right", 0.5)
	var strength := Input.get_action_strength("ui_right")
	var raw := Input.get_action_raw_strength("ui_right")
	var axis := Input.get_axis("ui_left", "ui_right")
	var vector := Input.get_vector("ui_left", "ui_right", "ui_up", "ui_down", 0.0)
	Input.action_release("ui_right")
	var key := InputEventKey.new()
	key.unicode = 107
	var midi := InputEventMIDI.new()
	midi.channel = 7
	var button := InputEventMouseButton.new()
	button.factor = 0.5
	var answer := str(store.call("kotlin_width", strength, raw, axis, vector,
		Input.get_joy_touchpad_fingers(0, 0).size(), key.unicode, midi.channel, button.factor))
	_check(answer == "strength=true raw=true axis=true vector=true fingers=true unicode=true channel=true factor=true",
		"the scalar widths differ from the engine's own: %s" % answer)
	print("INPUT_WIDTH ", answer)

# --- 1.8 injection into the four virtuals the ENGINE turned on at NOTIFICATION_READY ------------------------------
func _inject() -> void:
	var code := KEY_K
	var down := InputEventKey.new()
	down.keycode = code
	down.physical_keycode = code
	down.pressed = true
	Input.parse_input_event(down)
	Input.flush_buffered_events()
	var expected_down := Input.is_key_pressed(code)
	var up := down.duplicate()
	up.pressed = false
	Input.parse_input_event(up)
	Input.flush_buffered_events()
	var expected_up := not Input.is_key_pressed(code)
	var answer := str(store.call("kotlin_inject", code, expected_down, expected_up))
	_check(answer == "down=true up=true inputs=1 shortcuts=1 unhandledkeys=1 unhandled=1 key=%d keycasts=2 modcasts=2 midicasts=0" % code,
		"the injected key did not reach the four virtuals once each: %s" % answer)
	_check(store.is_processing_input() and store.is_processing_unhandled_input()
		and store.is_processing_unhandled_key_input() and store.is_processing_shortcut_input(),
		"the engine did not turn input processing on for the declared virtuals")
	print("INPUT_INJECT ", answer)

# --- 1.8 the viewport's own GUI picking delivers _gui_input -------------------------------------------------------
func _gui() -> void:
	store.call("kotlin_reset")
	store.size = Vector2(120, 40)
	await get_tree().process_frame
	for down in [true, false]:
		var edge := InputEventMouseButton.new()
		edge.button_index = MOUSE_BUTTON_LEFT
		edge.position = Vector2(40, 25)
		edge.global_position = Vector2(40, 25)
		edge.pressed = down
		if down:
			edge.button_mask = MOUSE_BUTTON_MASK_LEFT
		# Local coordinates: headless the default path maps through a window transform that is not there, and plain
		# GDScript measures the same — push_input(e) presses nothing, push_input(e, true) presses once.
		get_viewport().push_input(edge, true)
		await get_tree().process_frame
	var answer := str(store.call("kotlin_gui"))
	_check(answer == "clicks=1 keycast=0 buttoncast=2",
		"the viewport's GUI picking did not deliver both edges to _gui_input: %s" % answer)
	print("INPUT_GUI ", answer)

# --- 1.8 the emulate/ignore booleans round-trip; mouseMode and the cursor shape are READ only ---------------------
func _flags() -> void:
	var answer := str(store.call("kotlin_flags", Input.get_mouse_mode(), Input.get_current_cursor_shape()))
	_check(answer == "mousemode=true modechan=true cursor=true mousefromtouch=true touchfrommouse=true ignorejoypad=true",
		"the Input flag surface differs from the engine's own: %s" % answer)
	print("INPUT_FLAGS ", answer)