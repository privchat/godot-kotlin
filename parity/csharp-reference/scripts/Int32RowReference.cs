using Godot;
using Godot.Collections;

public partial class Int32RowReference : Resource
{
    [Export] public Array<Array<int>> rows = new() { new Array<int> { int.MinValue, int.MaxValue }, new Array<int>() };

    [Export] public Dictionary<ulong, Array<int>> unsignedRows =
        new() { { ulong.MaxValue, new Array<int> { int.MinValue, int.MaxValue } } };

    public Dictionary<ulong, Array<int>> echo_unsigned_rows(Dictionary<ulong, Array<int>> input)
    {
        var copy = new Dictionary<ulong, Array<int>>();
        foreach (var pair in input)
        {
            var detached = new Array<int>();
            foreach (int value in pair.Value)
                detached.Add(value);
            copy.Add(pair.Key, detached);
        }
        return copy;
    }

    public Array<int> unsigned_lookup(ulong key) => unsignedRows.TryGetValue(key, out var row) ? row : null;

    public Array<Array<int>> echo_rows(Array<Array<int>> input)
    {
        var copy = new Array<Array<int>>();
        foreach (var row in input)
        {
            var detached = new Array<int>();
            foreach (int value in row)
                detached.Add(value);
            copy.Add(detached);
        }
        return copy;
    }
}
