using Godot;

public partial class TextRunWidthReference : TextServerExtension
{
    private Rid _shaped;
    private int _fontSize;

    public void kotlin_reply(Rid shaped, int value)
    {
        _shaped = shaped;
        _fontSize = value;
    }

    public override int _ShapedGetRunFontSize(Rid shaped, long index) =>
        shaped.Equals(_shaped) && index == 4294967303L ? _fontSize : 0;
}
