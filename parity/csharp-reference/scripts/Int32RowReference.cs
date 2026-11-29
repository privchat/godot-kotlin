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

    [Export] public Array<Array<sbyte>> strictByte { get; set; } = new();
    public Array<Array<sbyte>> echo_strictByte(Array<Array<sbyte>> input) => input.Duplicate(true);

    [Export] public Array<Array<Variant>> nullableByte { get; set; } = new();
    public Array<Array<Variant>> echo_nullableByte(Array<Array<Variant>> input) => input.Duplicate(true);

    [Export] public Array<Array<byte>> strictUByte { get; set; } = new();
    public Array<Array<byte>> echo_strictUByte(Array<Array<byte>> input) => input.Duplicate(true);

    [Export] public Array<Array<Variant>> nullableUByte { get; set; } = new();
    public Array<Array<Variant>> echo_nullableUByte(Array<Array<Variant>> input) => input.Duplicate(true);

    [Export] public Array<Array<short>> strictShort { get; set; } = new();
    public Array<Array<short>> echo_strictShort(Array<Array<short>> input) => input.Duplicate(true);

    [Export] public Array<Array<Variant>> nullableShort { get; set; } = new();
    public Array<Array<Variant>> echo_nullableShort(Array<Array<Variant>> input) => input.Duplicate(true);

    [Export] public Array<Array<ushort>> strictUShort { get; set; } = new();
    public Array<Array<ushort>> echo_strictUShort(Array<Array<ushort>> input) => input.Duplicate(true);

    [Export] public Array<Array<Variant>> nullableUShort { get; set; } = new();
    public Array<Array<Variant>> echo_nullableUShort(Array<Array<Variant>> input) => input.Duplicate(true);

    [Export] public Array<Array<uint>> strictUInt { get; set; } = new();
    public Array<Array<uint>> echo_strictUInt(Array<Array<uint>> input) => input.Duplicate(true);

    [Export] public Array<Array<Variant>> nullableUInt { get; set; } = new();
    public Array<Array<Variant>> echo_nullableUInt(Array<Array<Variant>> input) => input.Duplicate(true);

    [Export] public Dictionary<sbyte, long> requiredByteKeys { get; set; } = new() { [sbyte.MinValue] = -1L };
    public Dictionary<sbyte, long> echo_requiredByteKeys(Dictionary<sbyte, long> input) => input.Duplicate();

    [Export] public Dictionary<sbyte, Variant> optionalByteKeys { get; set; } = new() { [sbyte.MinValue] = default };
    public Dictionary<sbyte, Variant> echo_optionalByteKeys(Dictionary<sbyte, Variant> input) => input.Duplicate();

    [Export] public Dictionary<byte, long> requiredUByteKeys { get; set; } = new() { [byte.MaxValue] = -1L };
    public Dictionary<byte, long> echo_requiredUByteKeys(Dictionary<byte, long> input) => input.Duplicate();

    [Export] public Dictionary<byte, Variant> optionalUByteKeys { get; set; } = new() { [byte.MaxValue] = default };
    public Dictionary<byte, Variant> echo_optionalUByteKeys(Dictionary<byte, Variant> input) => input.Duplicate();

    [Export] public Dictionary<short, long> requiredShortKeys { get; set; } = new() { [short.MinValue] = -1L };
    public Dictionary<short, long> echo_requiredShortKeys(Dictionary<short, long> input) => input.Duplicate();

    [Export] public Dictionary<short, Variant> optionalShortKeys { get; set; } = new() { [short.MinValue] = default };
    public Dictionary<short, Variant> echo_optionalShortKeys(Dictionary<short, Variant> input) => input.Duplicate();

    [Export] public Dictionary<ushort, long> requiredUShortKeys { get; set; } = new() { [ushort.MaxValue] = -1L };
    public Dictionary<ushort, long> echo_requiredUShortKeys(Dictionary<ushort, long> input) => input.Duplicate();

    [Export] public Dictionary<ushort, Variant> optionalUShortKeys { get; set; } = new() { [ushort.MaxValue] = default };
    public Dictionary<ushort, Variant> echo_optionalUShortKeys(Dictionary<ushort, Variant> input) => input.Duplicate();

    [Export] public Dictionary<int, long> requiredIntKeys { get; set; } = new() { [int.MinValue] = -1L };
    public Dictionary<int, long> echo_requiredIntKeys(Dictionary<int, long> input) => input.Duplicate();

    [Export] public Dictionary<int, Variant> optionalIntKeys { get; set; } = new() { [int.MinValue] = default };
    public Dictionary<int, Variant> echo_optionalIntKeys(Dictionary<int, Variant> input) => input.Duplicate();

    [Export] public Dictionary<uint, long> requiredUIntKeys { get; set; } = new() { [uint.MaxValue] = -1L };
    public Dictionary<uint, long> echo_requiredUIntKeys(Dictionary<uint, long> input) => input.Duplicate();

    [Export] public Dictionary<uint, Variant> optionalUIntKeys { get; set; } = new() { [uint.MaxValue] = default };
    public Dictionary<uint, Variant> echo_optionalUIntKeys(Dictionary<uint, Variant> input) => input.Duplicate();

    [Export] public Dictionary<ulong, long> requiredULongKeys { get; set; } = new() { [ulong.MaxValue] = -1L };
    public Dictionary<ulong, long> echo_requiredULongKeys(Dictionary<ulong, long> input) => input.Duplicate();

    [Export] public Dictionary<ulong, Variant> optionalULongKeys { get; set; } = new() { [ulong.MaxValue] = default };
    public Dictionary<ulong, Variant> echo_optionalULongKeys(Dictionary<ulong, Variant> input) => input.Duplicate();
}
