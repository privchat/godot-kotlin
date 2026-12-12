using Godot;
using Godot.Collections;

public partial class StructuredTextServerReference : TextServerExtension
{
    private int _calls;

    public override Array<Vector3I> _ParseStructuredText(StructuredTextParser parserType, Array args, string text)
    {
        _calls++;
        if (parserType == StructuredTextParser.Custom && text == "A😀אב" && args.Count == 1 && args[0].AsInt64() == 7)
            return new Array<Vector3I>() { new(2, 4, (int)Direction.Rtl), new(0, 2, (int)Direction.Ltr) };
        return new Array<Vector3I>();
    }

    public int authored_calls() => _calls;

    public Array<Vector3I> through_public()
    {
        using var args = new Array { 7 };
        return ParseStructuredText(StructuredTextParser.Custom, args, "A😀אב");
    }

    public void ReleaseManagedReference() => Dispose();
}
