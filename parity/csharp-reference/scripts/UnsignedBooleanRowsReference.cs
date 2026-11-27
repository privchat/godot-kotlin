using Godot;
using Godot.Collections;

public partial class UnsignedBooleanRowsReference : Resource
{
    [Export] public Dictionary<ulong, Array<bool>> flags = new() { { 0, new Array<bool>() } };

    public Dictionary<ulong, Array<bool>> echo_flags(Dictionary<ulong, Array<bool>> input)
    {
        var copy = new Dictionary<ulong, Array<bool>>();
        foreach (var pair in input)
        {
            var row = new Array<bool>();
            foreach (bool value in pair.Value)
                row.Add(value);
            copy.Add(pair.Key, row);
        }
        return copy;
    }

    public Array<bool> lookup_flags(ulong key) => flags.TryGetValue(key, out var row) ? row : null;
}
