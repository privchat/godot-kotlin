using Godot;

public partial class StyleBoxDrawRectReference : StyleBox
{
    private long _drawRectCalls;
    private bool _positiveDrawRect = true;

    public override Rect2 _GetDrawRect(Rect2 rect)
    {
        _drawRectCalls++;
        _positiveDrawRect &= rect.Size.X > 0 && rect.Size.Y > 0;
        return new Rect2(rect.Position, new Vector2(rect.Size.X, rect.Size.Y + 7));
    }

    private Vector2 _minimumSize = new(30, 20);

    public void kotlin_set_minimum(double x, double y) => _minimumSize = new((float)x, (float)y);

    public override Vector2 _GetMinimumSize() => _minimumSize;

    public override void _Draw(Rid toCanvasItem, Rect2 rect) { }

    public long kotlin_draw_rect_calls() => _drawRectCalls;
    public bool kotlin_draw_rect_valid() => _positiveDrawRect;
}
