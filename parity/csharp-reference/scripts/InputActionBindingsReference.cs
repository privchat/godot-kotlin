using Godot;
using System.Collections.Generic;
using System.Linq;

public partial class InputActionBindingsReference : Resource
{
    private const int MaxBindings = 256;
    private List<InputEvent> _captured = new();
    private double _deadzone = -1;

    private static bool MainThread() => OS.GetThreadCallerId() == OS.GetMainThreadId();
    private static bool ValidAction(StringName action) => action.ToString().Length != 0 && !action.ToString().Contains('\0');

    private static bool ValidKey(Key key) => (ulong)key <= 0x1ffffffUL;
    private static bool ValidBinding(InputEvent input)
    {
        if (!IsInstanceValid(input) || input.Device < -1 || input.GetScript().VariantType != Variant.Type.Nil)
            return false;
        return input switch
        {
            InputEventKey key => ValidKey(key.Keycode) && ValidKey(key.PhysicalKeycode) && ValidKey(key.KeyLabel)
                && (long)key.Location is >= 0 and <= 2 && key.IsMatch(key, true),
            InputEventMouseButton mouse => (long)mouse.ButtonIndex is >= 1 and <= 9 && float.IsFinite(mouse.Factor),
            InputEventJoypadButton button => (long)button.ButtonIndex is >= 0 and <= 127,
            InputEventJoypadMotion axis => (long)axis.Axis is >= 0 and <= 9 && axis.AxisValue is >= -1 and <= 1
                && axis.AxisValue != 0,
            _ => false,
        };
    }

    private static List<InputEvent> Copy(IEnumerable<InputEvent> events, bool installing)
    {
        var copies = new List<InputEvent>();
        foreach (var input in events)
        {
            if (copies.Count == MaxBindings || !ValidBinding(input) || input.Duplicate() is not InputEvent copy)
            {
                foreach (var staged in copies)
                    staged.Dispose();
                return null;
            }
            if (installing && copy.Device == 0)
            {
                if (copy is InputEventKey)
                    copy.Device = 16;
                if (copy is InputEventMouseButton)
                    copy.Device = 32;
            }
            if (installing && copies.Any(previous =>
                    (previous.Device == -1 || previous.Device == copy.Device) && previous.IsMatch(copy, true)))
            {
                copy.Dispose();
                foreach (var staged in copies)
                    staged.Dispose();
                return null;
            }
            copies.Add(copy);
        }
        return copies;
    }

    private static bool Install(StringName action, double deadzone, IEnumerable<InputEvent> events)
    {
        if (!MainThread() || !ValidAction(action) || !(deadzone >= 0 && deadzone <= 1)
            || !InputMap.HasAction(action) || Input.IsActionPressed(action))
            return false;
        var copies = Copy(events, true);
        if (copies == null)
            return false;
        try
        {
            if (!InputMap.HasAction(action) || Input.IsActionPressed(action))
                return false;
            InputMap.ActionEraseEvents(action);
            InputMap.ActionSetDeadzone(action, (float)deadzone);
            foreach (var copy in copies)
                InputMap.ActionAddEvent(action, copy);
            return true;
        }
        finally
        {
            foreach (var copy in copies)
                copy.Dispose();
        }
    }

    public Godot.Collections.Array<StringName> action_names() => InputMap.GetActions();

    public bool capture_action(StringName action)
    {
        if (!MainThread() || !ValidAction(action) || !InputMap.HasAction(action))
            return false;
        var deadzone = InputMap.ActionGetDeadzone(action);
        if (!(deadzone >= 0 && deadzone <= 1))
            return false;
        var copies = Copy(InputMap.ActionGetEvents(action), false);
        if (copies == null)
            return false;
        clear_capture();
        _captured = copies;
        _deadzone = deadzone;
        return true;
    }

    public Godot.Collections.Array<long> captured_ids() =>
        new(_captured.Select(input => (long)input.GetInstanceId()));

    public double captured_deadzone() => _deadzone;

    public bool install_saved(StringName action) => Install(action, _deadzone, _captured);

    public bool install_pair(StringName action, double deadzone, InputEvent first, InputEvent second) =>
        Install(action, deadzone, new[] { first, second });

    public bool clear_action(StringName action) => Install(action, 0.25, new List<InputEvent>());

    public void clear_capture()
    {
        foreach (var input in _captured)
            input.Dispose();
        _captured.Clear();
        _deadzone = -1;
    }

    public bool legacy_match(StringName action) =>
        InputMap.GetActions().Contains(action) && InputMap.ActionGetEvents(action).Count != 0;
}
