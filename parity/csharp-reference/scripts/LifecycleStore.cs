// C# counterpart of binding/src/scripts/kotlin/lifecycle_store.kt (P5-17): engine virtuals by override.
using System.Collections.Generic;
using Godot;

public partial class LifecycleStore : Node2D
{
    private readonly List<long> notes = new();
    private long inputs, unhandled, unhandledKeys, shortcuts, lastKey, draws;

    public override void _Notification(int what)
    {
        if (what == 9001 || what == 13 || what == 10 || what == 11) notes.Add(what);
    }

    public override void _Input(InputEvent @event)
    {
        if (@event is InputEventKey key && key.Pressed)
        {
            inputs += 1;
            lastKey = (long)key.Keycode;
        }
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

    public override void _Draw() => draws += 1;

    public string kotlin_state() =>
        $"script=LifecycleStore notes={string.Join(",", notes)} inputs={inputs} shortcuts={shortcuts} unhandled_keys={unhandledKeys} " +
        $"unhandled={unhandled} key={lastKey} draws={draws}";
}
