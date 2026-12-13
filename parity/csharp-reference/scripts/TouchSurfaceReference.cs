using Godot;

public partial class TouchSurfaceReference : Control
{
    private int calls;
    private int finger = -1;
    private string phase = "";
    private Vector2 point, delta, raw;

    public override void _GuiInput(InputEvent input)
    {
        if (input is InputEventScreenTouch touch)
        {
            finger = touch.Index;
            point = touch.Position;
            phase = touch.Canceled ? "cancel" : touch.Pressed ? "down" : "up";
        }
        else if (input is InputEventScreenDrag drag)
        {
            finger = drag.Index;
            point = drag.Position;
            delta = drag.Relative;
            raw = drag.ScreenRelative;
            phase = "drag";
        }
        else
        {
            return;
        }
        calls++;
    }

    public string touch_state() => $"{calls}:{finger}:{phase}";
    public Vector2 touch_point() => point;
    public Vector2 touch_delta() => delta;
    public Vector2 touch_raw() => raw;
}
