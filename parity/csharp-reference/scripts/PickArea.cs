// C# counterpart of binding/src/scripts/kotlin/pick_area.kt (P5-129).
using System.Collections.Generic;
using Godot;

public partial class PickArea : Area2D
{
    private long picks;
    private long lastShape = -1;
    private bool viewportSeen;
    private readonly List<string> shapeEvents = new();

    public override void _MouseShapeEnter(int shapeIdx) => shapeEvents.Add($"enter:{shapeIdx}");

    public override void _MouseShapeExit(int shapeIdx) => shapeEvents.Add($"exit:{shapeIdx}");

    public string kotlin_shape_events() => string.Join(",", shapeEvents);

    public override void _InputEvent(Viewport viewport, InputEvent @event, int shapeIdx)
    {
        if (@event is not InputEventMouseButton press || !press.Pressed) return;
        picks++;
        lastShape = shapeIdx;
        viewportSeen = viewport != null && viewport.GetInstanceId() != 0;
    }

    public string kotlin_state() => $"script=PickArea picks={picks} shape={lastShape} viewport={KFormat.B(viewportSeen)}";
}
