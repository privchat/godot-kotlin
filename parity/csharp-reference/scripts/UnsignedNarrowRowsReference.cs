using Godot;
using Godot.Collections;

public partial class UnsignedNarrowRowsReference : Resource
{
    [Export] public Dictionary<ulong, Array<sbyte>> byteRows = new()
    {
        { ulong.MaxValue, new Array<sbyte> { sbyte.MaxValue } },
        { 0, new Array<sbyte>() },
    };

    [Export] public Dictionary<ulong, Array<byte>> uByteRows = new()
    {
        { ulong.MaxValue, new Array<byte> { byte.MaxValue } },
        { 0, new Array<byte>() },
    };

    [Export] public Dictionary<ulong, Array<short>> shortRows = new()
    {
        { ulong.MaxValue, new Array<short> { short.MaxValue } },
        { 0, new Array<short>() },
    };

    [Export] public Dictionary<ulong, Array<ushort>> uShortRows = new()
    {
        { ulong.MaxValue, new Array<ushort> { ushort.MaxValue } },
        { 0, new Array<ushort>() },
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

    public Dictionary<ulong, Array<sbyte>> echo_byteRows(Dictionary<ulong, Array<sbyte>> input) => CopyRows(input);
    public Array<sbyte> lookup_byteRows(ulong key) => byteRows.TryGetValue(key, out var row) ? row : new Array<sbyte>();
    public Dictionary<ulong, Array<byte>> echo_uByteRows(Dictionary<ulong, Array<byte>> input) => CopyRows(input);
    public Array<byte> lookup_uByteRows(ulong key) => uByteRows.TryGetValue(key, out var row) ? row : new Array<byte>();
    public Dictionary<ulong, Array<short>> echo_shortRows(Dictionary<ulong, Array<short>> input) => CopyRows(input);
    public Array<short> lookup_shortRows(ulong key) => shortRows.TryGetValue(key, out var row) ? row : new Array<short>();
    public Dictionary<ulong, Array<ushort>> echo_uShortRows(Dictionary<ulong, Array<ushort>> input) => CopyRows(input);
    public Array<ushort> lookup_uShortRows(ulong key) => uShortRows.TryGetValue(key, out var row) ? row : new Array<ushort>();
}
