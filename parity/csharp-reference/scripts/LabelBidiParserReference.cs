using Godot;
using Godot.Collections;
using System.Text;

public partial class LabelBidiParserReference : Label
{
    private long _calls;
    private string _received = "";

    public override Array<Vector3I> _StructuredTextParser(Array args, string text)
    {
        _calls++;
        bool reorder = args.Count == 1 && args[0].AsInt64() == 1;
        _received = $"{text}:{(reorder ? "true" : "false")}";
        int end = 0;
        foreach (Rune _ in text.EnumerateRunes())
            end++;
        const int leftToRight = (int)TextServer.Direction.Ltr;
        if (reorder && text == "abc 😀 אבג\u200B")
            return new Array<Vector3I> { new(0, end, (int)TextServer.Direction.Rtl) };
        if (reorder && text == "ABC DEF\u200B")
            return new Array<Vector3I> { new(4, end, leftToRight), new(0, 4, leftToRight) };
        return end == 0 ? new Array<Vector3I>() : new Array<Vector3I> { new(0, end, leftToRight) };
    }

    public long kotlin_calls() => _calls;

    public string kotlin_received() => _received;
}
