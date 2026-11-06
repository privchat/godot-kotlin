// C# counterpart of binding/src/scripts/kotlin/pick_area.kt (P5-129).
using Godot;

public partial class PickArea : Area2D
{
    private long picks;
    private long lastShape = -1;
    private bool viewportSeen;

    public override void _InputEvent(Viewport viewport, InputEvent @event, int shapeIdx)
    {
        if (@event is not InputEventMouseButton press || !press.Pressed) return;
        picks++;
        lastShape = shapeIdx;
        viewportSeen = viewport != null && viewport.GetInstanceId() != 0;
    }

    public string kotlin_state() => $"script=PickArea picks={picks} shape={lastShape} viewport={KFormat.B(viewportSeen)}";
}
