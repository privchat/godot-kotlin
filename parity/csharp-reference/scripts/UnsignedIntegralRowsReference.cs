using Godot;
using Godot.Collections;

public partial class UnsignedIntegralRowsReference : Resource
{
    [Export] public Dictionary<ulong, Array<long>> signed = new()
    {
        { ulong.MaxValue, new Array<long> { 9007199254740993 } },
        { 0, new Array<long>() },
    };

    [Export] public Dictionary<ulong, Array<uint>> bounded = new()
    {
        { ulong.MaxValue, new Array<uint> { uint.MaxValue } },
        { 0, new Array<uint>() },
    };

    private static Dictionary<ulong, Array<T>> CopyRows<[MustBeVariant] T>(Dictionary<ulong, Array<T>> input)
    {
        var copy = new Dictionary<ulong, Array<T>>();
        foreach (var pair in input)
        {
            var row = new Array<T>();
            foreach (T value in pair.Value)
                row.Add(value);
            copy.Add(pair.Key, row);
        }
        return copy;
    }

    public Dictionary<ulong, Array<long>> echo_signed(Dictionary<ulong, Array<long>> input) => CopyRows(input);
    public Dictionary<ulong, Array<uint>> echo_bounded(Dictionary<ulong, Array<uint>> input) => CopyRows(input);
    public Array<long> lookup_signed(ulong key) => signed.TryGetValue(key, out var row) ? row : new Array<long>();
    public Array<uint> lookup_bounded(ulong key) => bounded.TryGetValue(key, out var row) ? row : new Array<uint>();
}
