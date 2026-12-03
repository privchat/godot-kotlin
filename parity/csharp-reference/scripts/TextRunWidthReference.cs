using Godot;

public partial class TextRunWidthReference : TextServerExtension
{
    private Rid _shaped;
    private int _fontSize;
    private TextServer.Direction _direction = TextServer.Direction.Ltr;

    public void kotlin_reply(Rid shaped, int value)
    {
        _shaped = shaped;
        _fontSize = value;
    }

    public void kotlin_direction(int value) => _direction = (TextServer.Direction)value;

    public override TextServer.Direction _ShapedGetRunDirection(Rid shaped, long index) =>
        shaped.Equals(_shaped) && index == 4294967303L ? _direction : TextServer.Direction.Ltr;

    public override int _ShapedGetRunFontSize(Rid shaped, long index) =>
        shaped.Equals(_shaped) && index == 4294967303L ? _fontSize : 0;
}
