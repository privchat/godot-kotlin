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

    private bool _paintProbe;

    public void kotlin_enable_draw_rect_paint() => _paintProbe = true;

    public override void _Draw(Rid toCanvasItem, Rect2 rect)
    {
        if (!_paintProbe)
            return;
        RenderingServer.CanvasItemAddRect(toCanvasItem, new Rect2(rect.Position + new Vector2(3, 1), new Vector2(4, 2)), new Color(1, 0, 1));
        RenderingServer.CanvasItemAddRect(toCanvasItem, new Rect2(rect.Position + new Vector2(3, 5), new Vector2(4, 2)), new Color(0, 1, 1));
    }

    public long kotlin_draw_rect_calls() => _drawRectCalls;
    public bool kotlin_draw_rect_valid() => _positiveDrawRect;
}
