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

    public override Vector2 _GetMinimumSize() => new(30, 20);

    public override void _Draw(Rid toCanvasItem, Rect2 rect) { }

    public long kotlin_draw_rect_calls() => _drawRectCalls;
    public bool kotlin_draw_rect_valid() => _positiveDrawRect;
}
