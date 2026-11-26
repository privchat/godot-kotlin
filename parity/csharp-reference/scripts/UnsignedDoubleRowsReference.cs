using Godot;
using Godot.Collections;

public partial class UnsignedDoubleRowsReference : Resource
{
    [Export] public Dictionary<ulong, Array<double>> unsignedDoubleRows = new()
    {
        { ulong.MaxValue, new Array<double> { 1.0000000000000002 } },
        { 0UL, new Array<double>() },
    };

    public Array<double> unsigned_double_lookup(long key) => unsignedDoubleRows[unchecked((ulong)key)];

    public Dictionary<ulong, Array<double>> kotlin_unsigned_double_rows(Dictionary<ulong, Array<double>> values)
    {
        var result = new Dictionary<ulong, Array<double>>();
        foreach (var row in values)
        {
            var reversed = new Array<double>();
            for (int index = row.Value.Count - 1; index >= 0; index--)
                reversed.Add(row.Value[index]);
            result.Add(row.Key, reversed);
        }
        return result;
    }
}
