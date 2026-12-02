using Godot;
using System.Collections.Generic;

[Tool]
public partial class RelocatableDockReference : EditorDock
{
    private readonly List<string> _events = new();
    public override void _UpdateLayoutAndSlot(int layout, int slot) => _events.Add($"{slot}:{layout}");
    public string native_trail() => string.Join(",", _events);
}
