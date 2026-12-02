using Godot;

public partial class ControlMaximumSizeReference : Control
{
    private Vector2 _limits = new(48.0f, 32.0f);

    public void configure(double width, double height) => _limits = new(Axis(width), Axis(height));

    public override Vector2 _GetMaximumSize() => _limits;

    private static float Axis(double value)
    {
        var native = (float)value;
        return float.IsFinite(native) ? native : -1.0f;
    }
}
