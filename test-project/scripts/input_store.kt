// P5-333 — matrix 1.8 输入: the Input/InputMap singletons, the 16 InputEvent classes, the ten enums they reach and
// the four input virtuals, driven from Kotlin through the generated engine API.
//
// The C# baseline column said "全 + 事件类型化", a document inference. The measured C# mechanism (locked 4.8-beta2
// checkout, modules/mono/editor/bindings_generator.cpp, and the shipped GodotSharp.dll read offline):
//   * Input/InputMap are `public static partial class` with NO base class (:2182-2194) plus a lazily fetched
//     `Singleton` of type `<Name>Instance` (:2316-2334, suffix at :90, registration at :4443-4453). Every method is
//     `public static` (:3082-3089) and every property is static (:2775-2789). Kotlin instead emits one
//     `object Input : GodotObject()` holding the real engine id.
//   * scalar widths come from the dump's `meta`, not from the declared type: `_get_int_type_name_from_meta`
//     (:3707-3743) maps int32 -> int and char32 -> long, `_get_float_type_name_from_meta` (:3745-3757) maps
//     float -> float. So C# reads `float GetActionStrength`, `int GetJoyAxis(int device, …)`, `long Unicode`,
//     `int Channel`, while Kotlin reads Double/Long everywhere. kotlin_width is the cell that measures it.
//   * a typed ARRAY return keeps the PLAIN builtin element (:4095-4097 + INSERT_INT_TYPE at :4794), so
//     `Array<int> GetConnectedJoypads()` — not Array<long>. A PACKED array is a different mechanism
//     (INSERT_ARRAY at :4979), so `int[] GetJoyTouchpadFingers(int, int)`. Kotlin spells both List<Long>.
//   * `Input.MouseMode` collides with the MouseMode PROPERTY, so the enum-suffix rule (:4351-4357) renames the TYPE
//     to `Input.MouseModeEnum`; `InputEventMIDI` and `MIDIMessage` go through pascal_to_pascal_case
//     (naming_utils.cpp:145-190) and become `InputEventMidi` / `MidiMessage`. Enum constants lose the shared prefix
//     and become PascalCase (:5087, :5113-5124), with the digit rule (:1504-1512) keeping `Key.Key0`.
//   * the five input virtuals are `public virtual` on Node/Control (:3082-3091, engine GDVIRTUAL1 at
//     scene/main/node.h:441-444 and scene/gui/control.h:501). INPUT PROCESSING IS THE ENGINE'S: node.cpp:255-270
//     turns set_process_input/shortcut/unhandled/unhandled_key on at NOTIFICATION_READY for each virtual the script
//     instance overrides. Neither binding does it.
//
// Every value the engine owns is handed IN by scene/input_probe.gd, which reads it through GDScript's own Input /
// InputMap globals and its own InputEvent twins, so no cell embeds an absolute id, a translated string or a
// language-specific enum spelling. Enum values cross as INTEGERS and are rebuilt with the language's own value
// class / cast, which is what lets one driver survive the 235 constant-naming differences and the 1 type rename.
//
// Headless facts the cells depend on, all read from the engine source rather than guessed:
//   * Input::get_joy_name is NON-const (core/input/input.cpp:627-630) and HashMap's non-const operator[] INSERTS a
//     default entry for a missing key (core/templates/hash_map.h:572-580). get_joy_guid/get_joy_info instead
//     ERR_FAIL when the device is absent (input.cpp:2408-2416), so getJoyName(0) must run FIRST — the driver does
//     the same in GDScript. The inserted entry has connected=false, so the pad list stays empty.
//   * DisplayServerHeadless leaves mouse_set_mode/cursor_set_shape EMPTY (servers/display/display_server_headless.h:
//     164-174) and does not override the getters, so mouseMode/cursorShape are READ only here.
//   * InputMap's every mutator ERR_FAILs on a missing action (core/input/input_map.cpp:118-256), so each call below
//     targets an action this store just added; load_from_project_settings (:325-357) clears the whole map and is
//     therefore not exercised.
//   * one event object per parse: the engine warns that re-parsing the same object in a frame is unsafe
//     (input.cpp:1648), so kotlin_inject builds a fresh InputEventKey for each edge.
package test.project

import godot.api.*
import godot.scripting.Godot
import godot.scripting.StringName
import godot.scripting.Vector2

class InputStore : Control() {
    var inputs = 0L
    var shortcuts = 0L
    var unhandledKeys = 0L
    var unhandled = 0L
    var guiClicks = 0L
    var lastKey = 0L
    var keyCasts = 0L
    var modCasts = 0L
    var midiCasts = 0L
    var guiKeyCasts = 0L
    var guiButtonCasts = 0L

    // The engine hands the virtual a BASE-typed InputEvent; the runtime class is the script's question to ask.
    fun _input(event: InputEvent) {
        val key = event.asInputEventKeyOrNull()
        if (key != null) {
            keyCasts += 1L
            if (key.pressed) {
                inputs += 1L
                lastKey = key.keycode.value
            }
        }
        if (event.asInputEventWithModifiersOrNull() != null) modCasts += 1L
        if (event.asInputEventMIDIOrNull() != null) midiCasts += 1L
    }

    fun _shortcut_input(event: InputEvent) {
        if (event.asInputEventKeyOrNull()?.pressed == true) shortcuts += 1L
    }

    fun _unhandled_key_input(event: InputEvent) {
        if (event.asInputEventKeyOrNull()?.pressed == true) unhandledKeys += 1L
    }

    fun _unhandled_input(event: InputEvent) {
        if (event.asInputEventKeyOrNull()?.pressed == true) unhandled += 1L
    }

    fun _gui_input(event: InputEvent) {
        val button = event.asInputEventMouseButtonOrNull()
        if (button != null) {
            guiButtonCasts += 1L
            if (button.pressed) guiClicks += 1L
        }
        if (event.asInputEventKeyOrNull() != null) guiKeyCasts += 1L
    }

    fun kotlin_reset(): String {
        inputs = 0L
        shortcuts = 0L
        unhandledKeys = 0L
        unhandled = 0L
        guiClicks = 0L
        lastKey = 0L
        keyCasts = 0L
        modCasts = 0L
        midiCasts = 0L
        guiKeyCasts = 0L
        guiButtonCasts = 0L
        return "reset"
    }

    // phase1l.gd sweeps every res://scripts/*.kt and calls kotlin_state(); a store without it fails regression-1l.
    fun kotlin_state(): String = "script=InputStore inputs=$inputs gui=$guiClicks"

    /** 1.8 — the typed singleton entry points hold the engine's own ids, and a static property round-trips. */
    fun kotlin_singleton(inputId: Long, mapId: Long, uiAccept: Boolean, accumulated: Boolean): String {
        val before = Input.useAccumulatedInput
        Input.useAccumulatedInput = !before
        val wrote = Input.useAccumulatedInput == !before
        Input.useAccumulatedInput = before
        val restored = Input.useAccumulatedInput == before
        return "reach=" + (Input.instanceId == inputId && InputMap.instanceId == mapId) +
            " action=" + (InputMap.hasAction(StringName("ui_accept")) == uiAccept) +
            " prop=" + (before == accumulated) +
            " wrote=" + wrote + " restored=" + restored +
            " chan=" + (Input.isUsingAccumulatedInput() == before)
    }

    /** 1.8 — InputEventKey: every property, its accessor twin, and the four as_text spellings. */
    fun kotlin_key(
        code: Long, physical: Long, unicode: Long, location: Long,
        text: String, ktext: String, ptext: String, ltext: String,
        withMods: Long, physWithMods: Long
    ): String {
        val held = Godot.instantiateRef("InputEventKey", this)
        val key = held.asInputEventKey()
        key.keycode = Key(code)
        key.physicalKeycode = Key(physical)
        key.keyLabel = Key(code)
        key.unicode = unicode
        key.location = KeyLocation(location)
        key.echo = true
        key.pressed = true
        key.device = 3L
        val answer = "code=" + (key.keycode.value == code) +
            " physical=" + (key.physicalKeycode.value == physical) +
            " label=" + (key.keyLabel.value == code) +
            " unicode=" + (key.unicode == unicode) +
            " location=" + (key.location.value == location) +
            " echo=" + key.echo +
            " pressed=" + key.pressed +
            " device=" + (key.device == 3L) +
            " text=" + (key.asText() == text) +
            " ktext=" + (key.asTextKeycode() == ktext) +
            " ptext=" + (key.asTextPhysicalKeycode() == ptext) +
            " ltext=" + (key.asTextLocation() == ltext) +
            " mods=" + (key.getKeycodeWithModifiers().value == withMods) +
            " pmods=" + (key.getPhysicalKeycodeWithModifiers().value == physWithMods) +
            " lmods=" + (key.getKeyLabelWithModifiers().value == withMods) +
            " chan=" + (key.getKeycode().value == code && key.getPhysicalKeycode().value == physical &&
                key.getKeyLabel().value == code && key.getUnicode() == unicode &&
                key.getLocation().value == location && key.isEcho() && key.isPressed() && key.getDevice() == 3L) +
            " released=" + key.isReleased() +
            " actiontype=" + key.isActionType()
        held.release()
        return answer
    }

    /**
     * 1.8 — the modifier surface, exercised THROUGH InputEventKey: InputEventWithModifiers is not instantiable
     * (is_instantiable=false in the dump), so C# gives it an internal constructor and cannot build one at all.
     * The upcast is the untyped GodotObject route, which is the same question C#'s `is` pattern asks.
     */
    fun kotlin_modifiers(code: Long, mask: Long, cmdOrCtrl: Boolean, withMods: Long): String {
        val held = Godot.instantiateRef("InputEventKey", this)
        val key = held.asInputEventKey()
        key.keycode = Key(code)
        key.shiftPressed = true
        key.ctrlPressed = true
        key.altPressed = false
        key.metaPressed = false
        key.commandOrControlAutoremap = false
        val untyped = Godot.objectOf(key.instanceId)
        val answer = "shift=" + key.shiftPressed +
            " ctrl=" + key.ctrlPressed +
            " alt=" + !key.altPressed +
            " meta=" + !key.metaPressed +
            " autoremap=" + !key.commandOrControlAutoremap +
            " mask=" + (key.getModifiersMask().value == mask) +
            " cmd=" + (key.isCommandOrControlPressed() == cmdOrCtrl) +
            " mods=" + (key.getKeycodeWithModifiers().value == withMods) +
            " chan=" + (key.isShiftPressed() && key.isCtrlPressed() && !key.isAltPressed() &&
                !key.isMetaPressed() && !key.isCommandOrControlAutoremap()) +
            " upcast=" + (untyped.asInputEventWithModifiersOrNull() != null) +
            " wrongcast=" + (untyped.asInputEventMIDIOrNull() == null)
        held.release()
        return answer
    }

    /** 1.8 — the mouse button and motion surfaces, plus isMatch/accumulate against a second identical event. */
    fun kotlin_mouse(
        button: Long, mask: Long, text: String,
        match: Boolean, matchLoose: Boolean, accum: Boolean
    ): String {
        val held = Godot.instantiateRef("InputEventMouseButton", this)
        val click = held.asInputEventMouseButton()
        click.buttonIndex = MouseButton(button)
        click.position = Vector2(10.0, 20.0)
        click.globalPosition = Vector2(30.0, 40.0)
        click.buttonMask = MouseButtonMask(mask)
        click.doubleClick = true
        click.factor = 0.5
        click.pressed = true
        click.canceled = false
        val motionHeld = Godot.instantiateRef("InputEventMouseMotion", this)
        val motion = motionHeld.asInputEventMouseMotion()
        motion.relative = Vector2(1.5, -2.5)
        motion.velocity = Vector2(3.0, 4.0)
        motion.screenRelative = Vector2(5.0, 6.0)
        motion.screenVelocity = Vector2(7.0, 8.0)
        motion.tilt = Vector2(0.25, -0.5)
        motion.pressure = 0.5
        motion.penInverted = true
        val twinHeld = Godot.instantiateRef("InputEventMouseButton", this)
        val twin = twinHeld.asInputEventMouseButton()
        twin.buttonIndex = MouseButton(button)
        twin.position = Vector2(10.0, 20.0)
        twin.globalPosition = Vector2(30.0, 40.0)
        twin.buttonMask = MouseButtonMask(mask)
        twin.doubleClick = true
        twin.factor = 0.5
        twin.pressed = true
        twin.canceled = false
        // accumulate mutates the receiver (it adds the factor), so it runs after every read.
        val answer = "index=" + (click.buttonIndex.value == button) +
            " pos=" + (click.position == Vector2(10.0, 20.0)) +
            " global=" + (click.globalPosition == Vector2(30.0, 40.0)) +
            " mask=" + (click.buttonMask.value == mask) +
            " double=" + click.doubleClick +
            " factor=" + (click.factor == 0.5) +
            " pressed=" + click.pressed +
            " canceled=" + !click.canceled +
            " text=" + (click.asText() == text) +
            " match=" + (click.isMatch(twin, true) == match) +
            " matchloose=" + (click.isMatch(twin, false) == matchLoose) +
            " rel=" + (motion.relative == Vector2(1.5, -2.5)) +
            " vel=" + (motion.velocity == Vector2(3.0, 4.0)) +
            " srel=" + (motion.screenRelative == Vector2(5.0, 6.0)) +
            " svel=" + (motion.screenVelocity == Vector2(7.0, 8.0)) +
            " tilt=" + (motion.tilt == Vector2(0.25, -0.5)) +
            " pressure=" + (motion.pressure == 0.5) +
            " inverted=" + motion.penInverted +
            " chan=" + (click.getButtonIndex().value == button && click.getPosition() == Vector2(10.0, 20.0) &&
                click.getGlobalPosition() == Vector2(30.0, 40.0) && click.getButtonMask().value == mask &&
                click.isDoubleClick() && click.getFactor() == 0.5 &&
                motion.getRelative() == Vector2(1.5, -2.5) && motion.getVelocity() == Vector2(3.0, 4.0) &&
                motion.getScreenRelative() == Vector2(5.0, 6.0) && motion.getScreenVelocity() == Vector2(7.0, 8.0) &&
                motion.getTilt() == Vector2(0.25, -0.5) && motion.getPressure() == 0.5 && motion.getPenInverted()) +
            " accum=" + (click.accumulate(twin) == accum)
        twinHeld.release()
        motionHeld.release()
        held.release()
        return answer
    }

    /** 1.8 — the joypad event classes: construction and round trip only, no injection. */
    fun kotlin_joypad_events(button: Long, axis: Long): String {
        val buttonHeld = Godot.instantiateRef("InputEventJoypadButton", this)
        val pad = buttonHeld.asInputEventJoypadButton()
        pad.device = 0L
        pad.buttonIndex = JoyButton(button)
        pad.pressed = true
        pad.pressure = 0.5
        val motionHeld = Godot.instantiateRef("InputEventJoypadMotion", this)
        val motion = motionHeld.asInputEventJoypadMotion()
        motion.device = 0L
        motion.axis = JoyAxis(axis)
        motion.axisValue = -0.5
        val answer = "button=" + (pad.buttonIndex.value == button) +
            " pressed=" + pad.pressed +
            " pressure=" + (pad.pressure == 0.5) +
            " device=" + (pad.device == 0L) +
            " axis=" + (motion.axis.value == axis) +
            " value=" + (motion.axisValue == -0.5) +
            " mdevice=" + (motion.device == 0L) +
            " chan=" + (pad.getButtonIndex().value == button && pad.getPressure() == 0.5 && pad.isPressed() &&
                motion.getAxis().value == axis && motion.getAxisValue() == -0.5 && motion.getDevice() == 0L)
        buttonHeld.release()
        motionHeld.release()
        return answer
    }

    /**
     * 1.8 — the headless joypad state: no pad is connected, so the empty/zero answers ARE the measurement.
     * getJoyName runs first because it silently inserts joy_names[0] (see the header), which is what keeps
     * getJoyGuid/getJoyInfo from ERR_FAILing.
     */
    fun kotlin_joypad_state(
        connected: Long, known: Boolean, axisValue: Double, name: String,
        infoSize: Long, guid: String, fingers: Long
    ): String {
        val joyName = Input.getJoyName(0L)
        return "connected=" + (Input.getConnectedJoypads().size.toLong() == connected) +
            " known=" + (Input.isJoyKnown(0L) == known) +
            " axis=" + (Input.getJoyAxis(0L, JoyAxis.LEFT_X) == axisValue) +
            " name=" + (joyName == name) +
            " info=" + (Input.getJoyInfo(0L).size.toLong() == infoSize) +
            " guid=" + (Input.getJoyGuid(0L) == guid) +
            " fingers=" + (Input.getJoyTouchpadFingers(0L, 0L).size.toLong() == fingers)
    }

    /**
     * 1.8 — the whole InputMap action lifecycle on a temporary action of this store's own. actionGetEvents hands
     * back OWNED references (the P2-3 owner rule), so every element is released; getActions is still erased
     * (List<Any?>) where C# declares Array<StringName>, which is the P5-332 remainder this row witnesses.
     */
    fun kotlin_action_map(
        baseline: Long, deadzone: Double, deadzone2: Double, description: String, eventsSize: Long,
        hasEvent: Boolean, isAction: Boolean, isActionExact: Boolean, actionsSize: Long, code: Long
    ): String {
        val action = StringName("input_probe_shared")
        val added = !InputMap.hasAction(action)
        InputMap.addAction(action, 0.5)
        val has = InputMap.hasAction(action)
        val dz = InputMap.actionGetDeadzone(action)
        InputMap.actionSetDeadzone(action, 0.25)
        val dz2 = InputMap.actionGetDeadzone(action)
        val held = Godot.instantiateRef("InputEventKey", this)
        val key = held.asInputEventKey()
        key.keycode = Key(code)
        key.physicalKeycode = Key(code)
        key.pressed = true
        InputMap.actionAddEvent(action, key)
        val hasEv = InputMap.actionHasEvent(action, key)
        val events = InputMap.actionGetEvents(this, action)
        val evSize = events.size.toLong()
        for (element in events) element?.release()
        // A SECOND, identically configured event: action_add_event normalizes device 0 to DEVICE_ID_KEYBOARD
        // (input_map.cpp:203-215), so asking about the stored object itself would not measure the same question
        // the GDScript twin asks about its own fresh probe.
        val probeHeld = Godot.instantiateRef("InputEventKey", this)
        val probe = probeHeld.asInputEventKey()
        probe.keycode = Key(code)
        probe.physicalKeycode = Key(code)
        probe.pressed = true
        val loose = InputMap.eventIsAction(probe, action, false)
        val exact = InputMap.eventIsAction(probe, action, true)
        val desc = InputMap.getActionDescription(action)
        val actions = InputMap.getActions()
        val size = actions.size.toLong()
        var contains = false
        for (element in actions) {
            if (element.toString() == "input_probe_shared") contains = true
        }
        InputMap.actionEraseEvent(action, key)
        val erased = !InputMap.actionHasEvent(action, key)
        InputMap.actionEraseEvents(action)
        val cleared = InputMap.actionGetEvents(this, action).isEmpty()
        InputMap.eraseAction(action)
        val gone = !InputMap.hasAction(action)
        probeHeld.release()
        held.release()
        val back = InputMap.getActions().size.toLong()
        return "has=" + has +
            " dz=" + (dz == deadzone) +
            " dz2=" + (dz2 == deadzone2) +
            " added=" + added +
            " events=" + (evSize == eventsSize) +
            " hasevent=" + (hasEv == hasEvent) +
            " isaction=" + (loose == isAction) +
            " exact=" + (exact == isActionExact) +
            " desc=" + (desc == description) +
            " size=" + (size == actionsSize) +
            " contains=" + contains +
            " erased=" + erased +
            " cleared=" + cleared +
            " gone=" + gone +
            " back=" + (back == baseline)
    }

    /** 1.8 — the action state machine on a built-in action, press and release inside one call. */
    fun kotlin_action_state(
        action: String, pressed: Boolean, justPressed: Boolean, strength: Double, raw: Double,
        anything: Boolean, released: Boolean, justReleased: Boolean, afterStrength: Double
    ): String {
        val name = StringName(action)
        Input.actionPress(name, 0.5)
        val isPressed = Input.isActionPressed(name)
        val just = Input.isActionJustPressed(name)
        val held = Input.getActionStrength(name)
        val rawHeld = Input.getActionRawStrength(name)
        val any = Input.isAnythingPressed()
        Input.actionRelease(name)
        val isReleased = !Input.isActionPressed(name)
        val justRel = Input.isActionJustReleased(name)
        val after = Input.getActionStrength(name)
        return "pressed=" + (isPressed == pressed) +
            " just=" + (just == justPressed) +
            " strength=" + (held == strength) +
            " raw=" + (rawHeld == raw) +
            " anything=" + (any == anything) +
            " released=" + (isReleased == released) +
            " justrel=" + (justRel == justReleased) +
            " after=" + (after == afterStrength)
    }

    /** 1.8 — the key/mouse button state the driver injected through Input.parse_input_event. */
    fun kotlin_key_state(code: Long, down: Boolean, physicalDown: Boolean, mouseDown: Boolean): String =
        "key=" + (Input.isKeyPressed(Key(code)) == down) +
            " physical=" + (Input.isPhysicalKeyPressed(Key(code)) == physicalDown) +
            " mouse=" + (Input.isMouseButtonPressed(MouseButton.LEFT) == mouseDown)

    /**
     * 1.8 — the ten enums' engine integers and the bitfield algebra. Every line compares INTEGERS handed in from
     * GDScript, so the 235 constant-naming differences and the MidiMessage type rename cannot break the cell.
     */
    fun kotlin_enum(
        key0: Long, maskLeftRight: Long, modShiftCtrl: Long, joyInvalid: Long,
        midiNoteOn: Long, mouseMode: Long, cursorShape: Long
    ): String =
        "key0=" + (Key.KEY_0.value == key0) +
            " mask=" + ((MouseButtonMask.LEFT or MouseButtonMask.RIGHT).value == maskLeftRight) +
            " contains=" + (MouseButtonMask.LEFT in (MouseButtonMask.LEFT or MouseButtonMask.RIGHT)) +
            " modmask=" + ((KeyModifierMask.MASK_SHIFT or KeyModifierMask.MASK_CTRL).value == modShiftCtrl) +
            " joybutton=" + (JoyButton.INVALID.value == joyInvalid) +
            " joyaxis=" + (JoyAxis.INVALID.value == joyInvalid) +
            " midi=" + (MIDIMessage.NOTE_ON.value == midiNoteOn) +
            " mousemode=" + (Input.getMouseMode().value == mouseMode) +
            " cursor=" + (Input.getCurrentCursorShape().value == cursorShape) +
            " modeprop=" + (Input.mouseMode.value == mouseMode)

    /** 1.8 — InputEventMIDI (C# InputEventMidi): all eight properties and the engine's own as_text override. */
    fun kotlin_midi(message: Long, text: String): String {
        val held = Godot.instantiateRef("InputEventMIDI", this)
        val midi = held.asInputEventMIDI()
        midi.message = MIDIMessage(message)
        midi.channel = 1L
        midi.pitch = 60L
        midi.velocity = 100L
        midi.instrument = 2L
        midi.pressure = 64L
        midi.controllerNumber = 7L
        midi.controllerValue = 127L
        val answer = "message=" + (midi.message.value == message) +
            " channel=" + (midi.channel == 1L) +
            " pitch=" + (midi.pitch == 60L) +
            " velocity=" + (midi.velocity == 100L) +
            " instrument=" + (midi.instrument == 2L) +
            " pressure=" + (midi.pressure == 64L) +
            " cnumber=" + (midi.controllerNumber == 7L) +
            " cvalue=" + (midi.controllerValue == 127L) +
            " text=" + (midi.asText() == text) +
            " chan=" + (midi.getMessage().value == message && midi.getChannel() == 1L && midi.getPitch() == 60L &&
                midi.getVelocity() == 100L && midi.getInstrument() == 2L && midi.getPressure() == 64L &&
                midi.getControllerNumber() == 7L && midi.getControllerValue() == 127L)
        held.release()
        return answer
    }

    /**
     * 1.8 — the meta-driven scalar widths, measured behaviourally with values exact in float32: C# reads float/int
     * where Kotlin reads Double/Long. unicode is the char32 slot where BOTH are 64-bit, channel the int32 slot
     * where they differ, and getJoyTouchpadFingers the packed-array mechanism (int[] vs List<Long>).
     */
    fun kotlin_width(
        strength: Double, raw: Double, axis: Double, vector: Vector2,
        fingers: Long, unicode: Long, channel: Long, factor: Double
    ): String {
        val action = StringName("ui_right")
        Input.actionPress(action, 0.5)
        val heldStrength = Input.getActionStrength(action)
        val heldRaw = Input.getActionRawStrength(action)
        val heldAxis = Input.getAxis(StringName("ui_left"), action)
        val heldVector = Input.getVector(StringName("ui_left"), action, StringName("ui_up"), StringName("ui_down"), 0.0)
        Input.actionRelease(action)
        val heldFingers = Input.getJoyTouchpadFingers(0L, 0L).size.toLong()
        val keyHeld = Godot.instantiateRef("InputEventKey", this)
        val key = keyHeld.asInputEventKey()
        key.unicode = 107L
        val heldUnicode = key.unicode
        keyHeld.release()
        val midiHeld = Godot.instantiateRef("InputEventMIDI", this)
        val midi = midiHeld.asInputEventMIDI()
        midi.channel = 7L
        val heldChannel = midi.channel
        midiHeld.release()
        val buttonHeld = Godot.instantiateRef("InputEventMouseButton", this)
        val button = buttonHeld.asInputEventMouseButton()
        button.factor = 0.5
        val heldFactor = button.factor
        buttonHeld.release()
        return "strength=" + (heldStrength == strength) +
            " raw=" + (heldRaw == raw) +
            " axis=" + (heldAxis == axis) +
            " vector=" + (heldVector == vector) +
            " fingers=" + (heldFingers == fingers) +
            " unicode=" + (heldUnicode == unicode) +
            " channel=" + (heldChannel == channel) +
            " factor=" + (heldFactor == factor)
    }

    /**
     * 1.8 — injection through Input.parseInputEvent + flushBufferedEvents, and the four virtuals the ENGINE turned
     * on at NOTIFICATION_READY (node.cpp:255-270). The counters are reset first because earlier cells also inject.
     */
    fun kotlin_inject(keycode: Long, expectedDown: Boolean, expectedUp: Boolean): String {
        kotlin_reset()
        val down = sendKey(keycode, true)
        val up = !sendKey(keycode, false)
        return "down=" + (down == expectedDown) +
            " up=" + (up == expectedUp) +
            " inputs=" + inputs +
            " shortcuts=" + shortcuts +
            " unhandledkeys=" + unhandledKeys +
            " unhandled=" + unhandled +
            " key=" + lastKey +
            " keycasts=" + keyCasts +
            " modcasts=" + modCasts +
            " midicasts=" + midiCasts
    }

    private fun sendKey(keycode: Long, pressed: Boolean): Boolean {
        val held = Godot.instantiateRef("InputEventKey", this)
        val key = held.asInputEventKey()
        key.keycode = Key(keycode)
        key.physicalKeycode = Key(keycode)
        key.pressed = pressed
        Input.parseInputEvent(key)
        Input.flushBufferedEvents()
        held.release()
        return Input.isKeyPressed(Key(keycode))
    }

    /** 1.8 — what the viewport's own GUI picking delivered to _gui_input (the driver pushes the two edges). */
    fun kotlin_gui(): String = "clicks=" + guiClicks + " keycast=" + guiKeyCasts + " buttoncast=" + guiButtonCasts

    /**
     * 1.8 — the three emulate/ignore boolean properties: read, flip, read back, restore, and the accessor channel
     * agrees. mouseMode and the cursor shape are READ only: a headless DisplayServer's setters are empty overrides.
     */
    fun kotlin_flags(mouseMode: Long, cursorShape: Long): String {
        val mouseBefore = Input.emulateMouseFromTouch
        Input.emulateMouseFromTouch = !mouseBefore
        val mouseWrote = Input.emulateMouseFromTouch == !mouseBefore
        Input.emulateMouseFromTouch = mouseBefore
        val mouseRestored = Input.emulateMouseFromTouch == mouseBefore
        val touchBefore = Input.emulateTouchFromMouse
        Input.emulateTouchFromMouse = !touchBefore
        val touchWrote = Input.emulateTouchFromMouse == !touchBefore
        Input.emulateTouchFromMouse = touchBefore
        val touchRestored = Input.emulateTouchFromMouse == touchBefore
        val ignoreBefore = Input.ignoreJoypadOnUnfocusedApplication
        Input.ignoreJoypadOnUnfocusedApplication = !ignoreBefore
        val ignoreWrote = Input.ignoreJoypadOnUnfocusedApplication == !ignoreBefore
        Input.ignoreJoypadOnUnfocusedApplication = ignoreBefore
        val ignoreRestored = Input.ignoreJoypadOnUnfocusedApplication == ignoreBefore
        return "mousemode=" + (Input.mouseMode.value == mouseMode) +
            " modechan=" + (Input.getMouseMode().value == mouseMode) +
            " cursor=" + (Input.getCurrentCursorShape().value == cursorShape) +
            " mousefromtouch=" + (mouseWrote && mouseRestored && Input.isEmulatingMouseFromTouch() == mouseBefore) +
            " touchfrommouse=" + (touchWrote && touchRestored && Input.isEmulatingTouchFromMouse() == touchBefore) +
            " ignorejoypad=" + (ignoreWrote && ignoreRestored &&
                Input.isIgnoringJoypadOnUnfocusedApplication() == ignoreBefore)
    }
}