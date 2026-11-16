// C# counterpart of binding/src/scripts/kotlin/input_store.kt (P5-333, matrix 1.8 输入).
//
// The measured C# mechanism, pinned to the locked 4.8-beta2 checkout (modules/mono/editor/bindings_generator.cpp)
// and to the shipped GodotSharp.dll read offline with System.Reflection.Metadata:
//   * Input/InputMap are `public static partial class` with baseType System.Object and NO constructors
//     (:2182-2194, :3896-3897), plus `static Godot.InputInstance Singleton { get; }` (:2316-2334, suffix "Instance"
//     at :90, registration at :4443-4453). All 99 public Input methods and all 14 InputMap methods are static.
//   * scalar widths come from the dump's `meta` slot, not the declared type: int32 -> int (:3716), char32 -> long
//     (:3737-3738), float -> float (:3745-3757). Measured here: `float GetActionStrength`, `float GetAxis`,
//     `int GetJoyAxis(int device, …)`, `long Unicode`, `int Channel`, `float Factor`, `int Device`.
//   * a typed ARRAY return keeps the plain builtin element (:4095-4097, INSERT_INT_TYPE at :4794):
//     `Array<int> GetConnectedJoypads()`, `Array<StringName> GetActions()`, `Array<InputEvent> ActionGetEvents(…)`.
//     A PACKED array is a different mechanism (INSERT_ARRAY at :4979): `int[] GetJoyTouchpadFingers(int, int)`.
//   * the enum-suffix rule (:4351-4357) renames Input.MouseMode to `Input.MouseModeEnum` because it collides with
//     the MouseMode property; pascal_to_pascal_case (naming_utils.cpp:145-190) renames InputEventMIDI to
//     `InputEventMidi` and MIDIMessage to `MidiMessage`; _determine_enum_prefix/_apply_prefix_to_enum_constants
//     (:1457-1525) turn KEY_0 into `Key.Key0` (the digit rule at :1504-1512) and MIDI_MESSAGE_NOTE_ON into
//     `MidiMessage.NoteOn`. Kotlin keeps Key.KEY_0 / MIDIMessage.NOTE_ON, so every enum crosses this driver as an
//     INTEGER and is rebuilt with `(Key)v` / `(MidiMessage)v` here and `Key(v)` / `MIDIMessage(v)` there.
//   * InputEventWithModifiers is not instantiable, so its constructor is `internal` (:2365) and C# cannot build
//     one; the modifier surface is exercised through InputEventKey, exactly as in Kotlin.
//   * the five input virtuals are `public virtual` (:3082-3091) over the engine's GDVIRTUAL1 declarations
//     (scene/main/node.h:441-444, scene/gui/control.h:501). The ENGINE turns input processing on at
//     NOTIFICATION_READY for each overridden virtual (scene/main/node.cpp:255-270); neither binding does it.
//
// Every engine-owned value is handed IN by scene/input_probe.gd from GDScript's own Input/InputMap globals and its
// own InputEvent twins, so no cell embeds an absolute id, a translated string or a language-specific spelling.
using Godot;
using Godot.Collections;

public partial class InputStore : Control
{
    private long inputs, shortcuts, unhandledKeys, unhandled, guiClicks, lastKey;
    private long keyCasts, modCasts, midiCasts, guiKeyCasts, guiButtonCasts;

    public override void _Input(InputEvent @event)
    {
        if (@event is InputEventKey key)
        {
            keyCasts += 1;
            if (key.Pressed)
            {
                inputs += 1;
                lastKey = (long)key.Keycode;
            }
        }
        if (@event is InputEventWithModifiers) modCasts += 1;
        if (@event is InputEventMidi) midiCasts += 1;
    }

    public override void _ShortcutInput(InputEvent @event)
    {
        if (@event is InputEventKey { Pressed: true }) shortcuts += 1;
    }

    public override void _UnhandledKeyInput(InputEvent @event)
    {
        if (@event is InputEventKey { Pressed: true }) unhandledKeys += 1;
    }

    public override void _UnhandledInput(InputEvent @event)
    {
        if (@event is InputEventKey { Pressed: true }) unhandled += 1;
    }

    public override void _GuiInput(InputEvent @event)
    {
        if (@event is InputEventMouseButton button)
        {
            guiButtonCasts += 1;
            if (button.Pressed) guiClicks += 1;
        }
        if (@event is InputEventKey) guiKeyCasts += 1;
    }

    public string kotlin_reset()
    {
        inputs = shortcuts = unhandledKeys = unhandled = guiClicks = lastKey = 0;
        keyCasts = modCasts = midiCasts = guiKeyCasts = guiButtonCasts = 0;
        return "reset";
    }

    public string kotlin_state() => $"script=InputStore inputs={inputs} gui={guiClicks}";

    public string kotlin_singleton(long inputId, long mapId, bool uiAccept, bool accumulated)
    {
        bool before = Input.UseAccumulatedInput;
        Input.UseAccumulatedInput = !before;
        bool wrote = Input.UseAccumulatedInput == !before;
        Input.UseAccumulatedInput = before;
        bool restored = Input.UseAccumulatedInput == before;
        return "reach=" + KFormat.B((long)Input.Singleton.GetInstanceId() == inputId
                && (long)InputMap.Singleton.GetInstanceId() == mapId)
            + " action=" + KFormat.B(InputMap.HasAction("ui_accept") == uiAccept)
            + " prop=" + KFormat.B(before == accumulated)
            + " wrote=" + KFormat.B(wrote) + " restored=" + KFormat.B(restored)
            + " chan=" + KFormat.B(Input.IsUsingAccumulatedInput() == before);
    }

    public string kotlin_key(long code, long physical, long unicode, long location,
        string text, string ktext, string ptext, string ltext, long withMods, long physWithMods)
    {
        var key = new InputEventKey();
        key.Keycode = (Key)code;
        key.PhysicalKeycode = (Key)physical;
        key.KeyLabel = (Key)code;
        key.Unicode = unicode;
        key.Location = (KeyLocation)location;
        key.Echo = true;
        key.Pressed = true;
        key.Device = 3;
        string answer = "code=" + KFormat.B((long)key.Keycode == code)
            + " physical=" + KFormat.B((long)key.PhysicalKeycode == physical)
            + " label=" + KFormat.B((long)key.KeyLabel == code)
            + " unicode=" + KFormat.B(key.Unicode == unicode)
            + " location=" + KFormat.B((long)key.Location == location)
            + " echo=" + KFormat.B(key.Echo)
            + " pressed=" + KFormat.B(key.Pressed)
            + " device=" + KFormat.B(key.Device == 3)
            + " text=" + KFormat.B(key.AsText() == text)
            + " ktext=" + KFormat.B(key.AsTextKeycode() == ktext)
            + " ptext=" + KFormat.B(key.AsTextPhysicalKeycode() == ptext)
            + " ltext=" + KFormat.B(key.AsTextLocation() == ltext)
            + " mods=" + KFormat.B((long)key.GetKeycodeWithModifiers() == withMods)
            + " pmods=" + KFormat.B((long)key.GetPhysicalKeycodeWithModifiers() == physWithMods)
            + " lmods=" + KFormat.B((long)key.GetKeyLabelWithModifiers() == withMods)
            + " chan=" + KFormat.B((long)key.GetKeycode() == code && (long)key.GetPhysicalKeycode() == physical
                && (long)key.GetKeyLabel() == code && key.GetUnicode() == unicode
                && (long)key.GetLocation() == location && key.IsEcho() && key.IsPressed() && key.GetDevice() == 3)
            + " released=" + KFormat.B(key.IsReleased())
            + " actiontype=" + KFormat.B(key.IsActionType());
        key.Dispose();
        return answer;
    }

    public string kotlin_modifiers(long code, long mask, bool cmdOrCtrl, long withMods)
    {
        var key = new InputEventKey();
        key.Keycode = (Key)code;
        key.ShiftPressed = true;
        key.CtrlPressed = true;
        key.AltPressed = false;
        key.MetaPressed = false;
        key.CommandOrControlAutoremap = false;
        InputEvent untyped = key;
        string answer = "shift=" + KFormat.B(key.ShiftPressed)
            + " ctrl=" + KFormat.B(key.CtrlPressed)
            + " alt=" + KFormat.B(!key.AltPressed)
            + " meta=" + KFormat.B(!key.MetaPressed)
            + " autoremap=" + KFormat.B(!key.CommandOrControlAutoremap)
            + " mask=" + KFormat.B((long)key.GetModifiersMask() == mask)
            + " cmd=" + KFormat.B(key.IsCommandOrControlPressed() == cmdOrCtrl)
            + " mods=" + KFormat.B((long)key.GetKeycodeWithModifiers() == withMods)
            + " chan=" + KFormat.B(key.IsShiftPressed() && key.IsCtrlPressed() && !key.IsAltPressed()
                && !key.IsMetaPressed() && !key.IsCommandOrControlAutoremap())
            + " upcast=" + KFormat.B(untyped is InputEventWithModifiers)
            + " wrongcast=" + KFormat.B(!(untyped is InputEventMidi));
        key.Dispose();
        return answer;
    }

    public string kotlin_mouse(long button, long mask, string text, bool match, bool matchLoose, bool accum)
    {
        var click = new InputEventMouseButton();
        click.ButtonIndex = (MouseButton)button;
        click.Position = new Vector2(10f, 20f);
        click.GlobalPosition = new Vector2(30f, 40f);
        click.ButtonMask = (MouseButtonMask)mask;
        click.DoubleClick = true;
        click.Factor = 0.5f;
        click.Pressed = true;
        click.Canceled = false;
        var motion = new InputEventMouseMotion();
        motion.Relative = new Vector2(1.5f, -2.5f);
        motion.Velocity = new Vector2(3f, 4f);
        motion.ScreenRelative = new Vector2(5f, 6f);
        motion.ScreenVelocity = new Vector2(7f, 8f);
        motion.Tilt = new Vector2(0.25f, -0.5f);
        motion.Pressure = 0.5f;
        motion.PenInverted = true;
        var twin = new InputEventMouseButton();
        twin.ButtonIndex = (MouseButton)button;
        twin.Position = new Vector2(10f, 20f);
        twin.GlobalPosition = new Vector2(30f, 40f);
        twin.ButtonMask = (MouseButtonMask)mask;
        twin.DoubleClick = true;
        twin.Factor = 0.5f;
        twin.Pressed = true;
        twin.Canceled = false;
        string answer = "index=" + KFormat.B((long)click.ButtonIndex == button)
            + " pos=" + KFormat.B(click.Position == new Vector2(10f, 20f))
            + " global=" + KFormat.B(click.GlobalPosition == new Vector2(30f, 40f))
            + " mask=" + KFormat.B((long)click.ButtonMask == mask)
            + " double=" + KFormat.B(click.DoubleClick)
            + " factor=" + KFormat.B((double)click.Factor == 0.5)
            + " pressed=" + KFormat.B(click.Pressed)
            + " canceled=" + KFormat.B(!click.Canceled)
            + " text=" + KFormat.B(click.AsText() == text)
            + " match=" + KFormat.B(click.IsMatch(twin, true) == match)
            + " matchloose=" + KFormat.B(click.IsMatch(twin, false) == matchLoose)
            + " rel=" + KFormat.B(motion.Relative == new Vector2(1.5f, -2.5f))
            + " vel=" + KFormat.B(motion.Velocity == new Vector2(3f, 4f))
            + " srel=" + KFormat.B(motion.ScreenRelative == new Vector2(5f, 6f))
            + " svel=" + KFormat.B(motion.ScreenVelocity == new Vector2(7f, 8f))
            + " tilt=" + KFormat.B(motion.Tilt == new Vector2(0.25f, -0.5f))
            + " pressure=" + KFormat.B((double)motion.Pressure == 0.5)
            + " inverted=" + KFormat.B(motion.PenInverted)
            + " chan=" + KFormat.B((long)click.GetButtonIndex() == button
                && click.GetPosition() == new Vector2(10f, 20f)
                && click.GetGlobalPosition() == new Vector2(30f, 40f)
                && (long)click.GetButtonMask() == mask && click.IsDoubleClick()
                && (double)click.GetFactor() == 0.5
                && motion.GetRelative() == new Vector2(1.5f, -2.5f)
                && motion.GetVelocity() == new Vector2(3f, 4f)
                && motion.GetScreenRelative() == new Vector2(5f, 6f)
                && motion.GetScreenVelocity() == new Vector2(7f, 8f)
                && motion.GetTilt() == new Vector2(0.25f, -0.5f)
                && (double)motion.GetPressure() == 0.5 && motion.GetPenInverted())
            + " accum=" + KFormat.B(click.Accumulate(twin) == accum);
        twin.Dispose();
        motion.Dispose();
        click.Dispose();
        return answer;
    }

    public string kotlin_joypad_events(long button, long axis)
    {
        var pad = new InputEventJoypadButton();
        pad.Device = 0;
        pad.ButtonIndex = (JoyButton)button;
        pad.Pressed = true;
        pad.Pressure = 0.5f;
        var motion = new InputEventJoypadMotion();
        motion.Device = 0;
        motion.Axis = (JoyAxis)axis;
        motion.AxisValue = -0.5f;
        string answer = "button=" + KFormat.B((long)pad.ButtonIndex == button)
            + " pressed=" + KFormat.B(pad.Pressed)
            + " pressure=" + KFormat.B((double)pad.Pressure == 0.5)
            + " device=" + KFormat.B(pad.Device == 0)
            + " axis=" + KFormat.B((long)motion.Axis == axis)
            + " value=" + KFormat.B((double)motion.AxisValue == -0.5)
            + " mdevice=" + KFormat.B(motion.Device == 0)
            + " chan=" + KFormat.B((long)pad.GetButtonIndex() == button && (double)pad.GetPressure() == 0.5
                && pad.IsPressed() && (long)motion.GetAxis() == axis
                && (double)motion.GetAxisValue() == -0.5 && motion.GetDevice() == 0);
        pad.Dispose();
        motion.Dispose();
        return answer;
    }

    public string kotlin_joypad_state(long connected, bool known, double axisValue, string name,
        long infoSize, string guid, long fingers)
    {
        // get_joy_name first: it is non-const and inserts joy_names[0], which keeps guid/info from ERR_FAILing.
        string joyName = Input.GetJoyName(0);
        return "connected=" + KFormat.B(Input.GetConnectedJoypads().Count == connected)
            + " known=" + KFormat.B(Input.IsJoyKnown(0) == known)
            + " axis=" + KFormat.B((double)Input.GetJoyAxis(0, JoyAxis.LeftX) == axisValue)
            + " name=" + KFormat.B(joyName == name)
            + " info=" + KFormat.B(Input.GetJoyInfo(0).Count == infoSize)
            + " guid=" + KFormat.B(Input.GetJoyGuid(0) == guid)
            + " fingers=" + KFormat.B(Input.GetJoyTouchpadFingers(0, 0).Length == fingers);
    }

    public string kotlin_action_map(long baseline, double deadzone, double deadzone2, string description,
        long eventsSize, bool hasEvent, bool isAction, bool isActionExact, long actionsSize, long code)
    {
        StringName action = "input_probe_shared";
        bool added = !InputMap.HasAction(action);
        InputMap.AddAction(action, 0.5f);
        bool has = InputMap.HasAction(action);
        double dz = InputMap.ActionGetDeadzone(action);
        InputMap.ActionSetDeadzone(action, 0.25f);
        double dz2 = InputMap.ActionGetDeadzone(action);
        var key = new InputEventKey();
        key.Keycode = (Key)code;
        key.PhysicalKeycode = (Key)code;
        key.Pressed = true;
        InputMap.ActionAddEvent(action, key);
        bool hasEv = InputMap.ActionHasEvent(action, key);
        Array<InputEvent> events = InputMap.ActionGetEvents(action);
        long evSize = events.Count;
        var probe = new InputEventKey();
        probe.Keycode = (Key)code;
        probe.PhysicalKeycode = (Key)code;
        probe.Pressed = true;
        bool loose = InputMap.EventIsAction(probe, action, false);
        bool exact = InputMap.EventIsAction(probe, action, true);
        string desc = InputMap.GetActionDescription(action);
        Array<StringName> actions = InputMap.GetActions();
        long size = actions.Count;
        bool contains = false;
        foreach (StringName element in actions)
        {
            if ((string)element == "input_probe_shared") contains = true;
        }
        InputMap.ActionEraseEvent(action, key);
        bool erased = !InputMap.ActionHasEvent(action, key);
        InputMap.ActionEraseEvents(action);
        bool cleared = InputMap.ActionGetEvents(action).Count == 0;
        InputMap.EraseAction(action);
        bool gone = !InputMap.HasAction(action);
        probe.Dispose();
        key.Dispose();
        long back = InputMap.GetActions().Count;
        return "has=" + KFormat.B(has)
            + " dz=" + KFormat.B(dz == deadzone)
            + " dz2=" + KFormat.B(dz2 == deadzone2)
            + " added=" + KFormat.B(added)
            + " events=" + KFormat.B(evSize == eventsSize)
            + " hasevent=" + KFormat.B(hasEv == hasEvent)
            + " isaction=" + KFormat.B(loose == isAction)
            + " exact=" + KFormat.B(exact == isActionExact)
            + " desc=" + KFormat.B(desc == description)
            + " size=" + KFormat.B(size == actionsSize)
            + " contains=" + KFormat.B(contains)
            + " erased=" + KFormat.B(erased)
            + " cleared=" + KFormat.B(cleared)
            + " gone=" + KFormat.B(gone)
            + " back=" + KFormat.B(back == baseline);
    }

    public string kotlin_action_state(string action, bool pressed, bool justPressed, double strength, double raw,
        bool anything, bool released, bool justReleased, double afterStrength)
    {
        StringName name = action;
        Input.ActionPress(name, 0.5f);
        bool isPressed = Input.IsActionPressed(name);
        bool just = Input.IsActionJustPressed(name);
        double held = Input.GetActionStrength(name);
        double heldRaw = Input.GetActionRawStrength(name);
        bool any = Input.IsAnythingPressed();
        Input.ActionRelease(name);
        bool isReleased = !Input.IsActionPressed(name);
        bool justRel = Input.IsActionJustReleased(name);
        double after = Input.GetActionStrength(name);
        return "pressed=" + KFormat.B(isPressed == pressed)
            + " just=" + KFormat.B(just == justPressed)
            + " strength=" + KFormat.B(held == strength)
            + " raw=" + KFormat.B(heldRaw == raw)
            + " anything=" + KFormat.B(any == anything)
            + " released=" + KFormat.B(isReleased == released)
            + " justrel=" + KFormat.B(justRel == justReleased)
            + " after=" + KFormat.B(after == afterStrength);
    }

    public string kotlin_key_state(long code, bool down, bool physicalDown, bool mouseDown) =>
        "key=" + KFormat.B(Input.IsKeyPressed((Key)code) == down)
        + " physical=" + KFormat.B(Input.IsPhysicalKeyPressed((Key)code) == physicalDown)
        + " mouse=" + KFormat.B(Input.IsMouseButtonPressed(MouseButton.Left) == mouseDown);

    public string kotlin_enum(long key0, long maskLeftRight, long modShiftCtrl, long joyInvalid,
        long midiNoteOn, long mouseMode, long cursorShape) =>
        "key0=" + KFormat.B((long)Key.Key0 == key0)
        + " mask=" + KFormat.B((long)(MouseButtonMask.Left | MouseButtonMask.Right) == maskLeftRight)
        + " contains=" + KFormat.B((MouseButtonMask.Left | MouseButtonMask.Right).HasFlag(MouseButtonMask.Left))
        + " modmask=" + KFormat.B((long)(KeyModifierMask.MaskShift | KeyModifierMask.MaskCtrl) == modShiftCtrl)
        + " joybutton=" + KFormat.B((long)JoyButton.Invalid == joyInvalid)
        + " joyaxis=" + KFormat.B((long)JoyAxis.Invalid == joyInvalid)
        + " midi=" + KFormat.B((long)MidiMessage.NoteOn == midiNoteOn)
        + " mousemode=" + KFormat.B((long)Input.GetMouseMode() == mouseMode)
        + " cursor=" + KFormat.B((long)Input.GetCurrentCursorShape() == cursorShape)
        + " modeprop=" + KFormat.B((long)Input.MouseMode == mouseMode);

    public string kotlin_midi(long message, string text)
    {
        var midi = new InputEventMidi();
        midi.Message = (MidiMessage)message;
        midi.Channel = 1;
        midi.Pitch = 60;
        midi.Velocity = 100;
        midi.Instrument = 2;
        midi.Pressure = 64;
        midi.ControllerNumber = 7;
        midi.ControllerValue = 127;
        string answer = "message=" + KFormat.B((long)midi.Message == message)
            + " channel=" + KFormat.B(midi.Channel == 1)
            + " pitch=" + KFormat.B(midi.Pitch == 60)
            + " velocity=" + KFormat.B(midi.Velocity == 100)
            + " instrument=" + KFormat.B(midi.Instrument == 2)
            + " pressure=" + KFormat.B(midi.Pressure == 64)
            + " cnumber=" + KFormat.B(midi.ControllerNumber == 7)
            + " cvalue=" + KFormat.B(midi.ControllerValue == 127)
            + " text=" + KFormat.B(midi.AsText() == text)
            + " chan=" + KFormat.B((long)midi.GetMessage() == message && midi.GetChannel() == 1
                && midi.GetPitch() == 60 && midi.GetVelocity() == 100 && midi.GetInstrument() == 2
                && midi.GetPressure() == 64 && midi.GetControllerNumber() == 7 && midi.GetControllerValue() == 127);
        midi.Dispose();
        return answer;
    }

    public string kotlin_width(double strength, double raw, double axis, Vector2 vector,
        long fingers, long unicode, long channel, double factor)
    {
        StringName action = "ui_right";
        Input.ActionPress(action, 0.5f);
        double heldStrength = Input.GetActionStrength(action);
        double heldRaw = Input.GetActionRawStrength(action);
        double heldAxis = Input.GetAxis("ui_left", action);
        Vector2 heldVector = Input.GetVector("ui_left", action, "ui_up", "ui_down", 0f);
        Input.ActionRelease(action);
        long heldFingers = Input.GetJoyTouchpadFingers(0, 0).Length;
        var key = new InputEventKey();
        key.Unicode = 107;
        long heldUnicode = key.Unicode;
        key.Dispose();
        var midi = new InputEventMidi();
        midi.Channel = (int)channel;
        long heldChannel = midi.Channel;
        midi.Dispose();
        var button = new InputEventMouseButton();
        button.Factor = (float)factor;
        double heldFactor = button.Factor;
        button.Dispose();
        return "strength=" + KFormat.B(heldStrength == strength)
            + " raw=" + KFormat.B(heldRaw == raw)
            + " axis=" + KFormat.B(heldAxis == axis)
            + " vector=" + KFormat.B(heldVector == vector)
            + " fingers=" + KFormat.B(heldFingers == fingers)
            + " unicode=" + KFormat.B(heldUnicode == unicode)
            + " channel=" + KFormat.B(heldChannel == channel)
            + " factor=" + KFormat.B(heldFactor == factor);
    }

    public string kotlin_inject(long keycode, bool expectedDown, bool expectedUp)
    {
        kotlin_reset();
        bool down = SendKey(keycode, true);
        bool up = !SendKey(keycode, false);
        return "down=" + KFormat.B(down == expectedDown)
            + " up=" + KFormat.B(up == expectedUp)
            + " inputs=" + inputs
            + " shortcuts=" + shortcuts
            + " unhandledkeys=" + unhandledKeys
            + " unhandled=" + unhandled
            + " key=" + lastKey
            + " keycasts=" + keyCasts
            + " modcasts=" + modCasts
            + " midicasts=" + midiCasts;
    }

    private bool SendKey(long keycode, bool pressed)
    {
        var key = new InputEventKey();
        key.Keycode = (Key)keycode;
        key.PhysicalKeycode = (Key)keycode;
        key.Pressed = pressed;
        Input.ParseInputEvent(key);
        Input.FlushBufferedEvents();
        key.Dispose();
        return Input.IsKeyPressed((Key)keycode);
    }

    public string kotlin_gui() => "clicks=" + guiClicks + " keycast=" + guiKeyCasts + " buttoncast=" + guiButtonCasts;

    public string kotlin_flags(long mouseMode, long cursorShape)
    {
        bool mouseBefore = Input.EmulateMouseFromTouch;
        Input.EmulateMouseFromTouch = !mouseBefore;
        bool mouseWrote = Input.EmulateMouseFromTouch == !mouseBefore;
        Input.EmulateMouseFromTouch = mouseBefore;
        bool mouseRestored = Input.EmulateMouseFromTouch == mouseBefore;
        bool touchBefore = Input.EmulateTouchFromMouse;
        Input.EmulateTouchFromMouse = !touchBefore;
        bool touchWrote = Input.EmulateTouchFromMouse == !touchBefore;
        Input.EmulateTouchFromMouse = touchBefore;
        bool touchRestored = Input.EmulateTouchFromMouse == touchBefore;
        bool ignoreBefore = Input.IgnoreJoypadOnUnfocusedApplication;
        Input.IgnoreJoypadOnUnfocusedApplication = !ignoreBefore;
        bool ignoreWrote = Input.IgnoreJoypadOnUnfocusedApplication == !ignoreBefore;
        Input.IgnoreJoypadOnUnfocusedApplication = ignoreBefore;
        bool ignoreRestored = Input.IgnoreJoypadOnUnfocusedApplication == ignoreBefore;
        return "mousemode=" + KFormat.B((long)Input.MouseMode == mouseMode)
            + " modechan=" + KFormat.B((long)Input.GetMouseMode() == mouseMode)
            + " cursor=" + KFormat.B((long)Input.GetCurrentCursorShape() == cursorShape)
            + " mousefromtouch=" + KFormat.B(mouseWrote && mouseRestored && Input.IsEmulatingMouseFromTouch() == mouseBefore)
            + " touchfrommouse=" + KFormat.B(touchWrote && touchRestored && Input.IsEmulatingTouchFromMouse() == touchBefore)
            + " ignorejoypad=" + KFormat.B(ignoreWrote && ignoreRestored
                && Input.IsIgnoringJoypadOnUnfocusedApplication() == ignoreBefore);
    }
}