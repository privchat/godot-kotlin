// C# counterpart of binding/src/scripts/kotlin/control_virtuals.kt: Control virtuals reached by the engine's callers.
using Godot;

public partial class ControlVirtuals : Control
{
    private long sizeAsks, tooltipAsks, pointAsks, clicks;
    private string lastPoint = "";
    private long dragAsks, dropChecks;
    private string dropped = "";
    private bool acceptDrops = true;

    private Vector2 _minimumSize = new(40, 30);

    public void kotlin_set_minimum(double x, double y) => _minimumSize = new((float)x, (float)y);

    public override Vector2 _GetMinimumSize()
    {
        sizeAsks++;
        return _minimumSize;
    }

    public override string _GetTooltip(Vector2 atPosition)
    {
        tooltipAsks++;
        return $"kotlin tip at {(long)atPosition.X},{(long)atPosition.Y}";
    }

    public override bool _HasPoint(Vector2 point)
    {
        pointAsks++;
        var inside = point.X >= 0 && point.X <= 100 && point.Y >= 0 && point.Y <= 100;
        lastPoint = $"{KFormat.D(point.X)},{KFormat.D(point.Y)}={KFormat.B(inside)}";
        return inside;
    }

    public override void _GuiInput(InputEvent @event)
    {
        if (@event is InputEventMouseButton { Pressed: true }) clicks++;
    }

    // Match ControlVirtuals.dragPixel for subpixel transform noise at integral coordinates.
    private static long DragPixel(double value)
    {
        double nearest = System.Math.Round(value);
        return (long)(System.Math.Abs(value - nearest) <= 0.0001 ? nearest : value);
    }

    public override Variant _GetDragData(Vector2 atPosition)
    {
        dragAsks++;
        return $"payload@{DragPixel(atPosition.X)},{DragPixel(atPosition.Y)}";
    }

    public override bool _CanDropData(Vector2 atPosition, Variant data)
    {
        dropChecks++;
        return acceptDrops && data.VariantType == Variant.Type.String;
    }

    public override void _DropData(Vector2 atPosition, Variant data)
    {
        dropped = $"{data.AsString()}->{DragPixel(atPosition.X)},{DragPixel(atPosition.Y)}";
    }

    public string kotlin_refuse_drops()
    {
        acceptDrops = false;
        return "refusing";
    }

    public string kotlin_drag_state() => $"drag={dragAsks} checks={dropChecks} dropped={dropped}";

    public string kotlin_state() =>
        $"script=ControlVirtuals size={sizeAsks} tooltip={tooltipAsks} point={pointAsks} clicks={clicks} last={lastPoint}";
}
