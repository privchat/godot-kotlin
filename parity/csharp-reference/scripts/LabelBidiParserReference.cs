using Godot;
using Godot.Collections;

public partial class LabelBidiParserReference : Label
{
    private long _calls;
    private string _received = "";

    public override Array<Vector3I> _StructuredTextParser(Array args, string text)
    {
        _calls++;
        bool reorder = args.Count == 1 && args[0].AsInt64() == 1;
        _received = $"{text}:{(reorder ? "true" : "false")}";
        const int leftToRight = (int)TextServer.Direction.Ltr;
        if (reorder && text == "ABC DEF\u200B")
            return new Array<Vector3I> { new(4, text.Length, leftToRight), new(0, 4, leftToRight) };
        return new Array<Vector3I> { new(0, text.Length, leftToRight) };
    }

    public long kotlin_calls() => _calls;

    public string kotlin_received() => _received;
}
