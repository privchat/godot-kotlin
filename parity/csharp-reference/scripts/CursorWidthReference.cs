using Godot;

public partial class CursorWidthReference : Control
{
    private int _cursor;

    public void kotlin_reply(int cursor) => _cursor = cursor;

    public override int _GetCursorShape(Vector2 atPosition) =>
        atPosition.X == 5.0f && atPosition.Y == 7.0f ? _cursor : 16;
}
