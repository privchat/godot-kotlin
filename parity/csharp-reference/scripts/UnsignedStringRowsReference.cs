using Godot;
using Godot.Collections;

public partial class UnsignedStringRowsReference : Resource
{
    [Export] public Dictionary<ulong, Array<string>> text = new() { { 0, new Array<string>() } };

    public Dictionary<ulong, Array<string>> echo_text(Dictionary<ulong, Array<string>> input)
    {
        var copy = new Dictionary<ulong, Array<string>>();
        foreach (var pair in input)
        {
            var row = new Array<string>();
            foreach (string value in pair.Value)
                row.Add(value);
            copy.Add(pair.Key, row);
        }
        return copy;
    }

    public Array<string> lookup_text(ulong key) => text.TryGetValue(key, out var row) ? row : null;
}
