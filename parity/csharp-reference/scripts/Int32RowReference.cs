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

    [Export] public Dictionary<sbyte, sbyte> requiredByteToByte { get; set; } = new();
    public Dictionary<sbyte, sbyte> echo_requiredByteToByte(Dictionary<sbyte, sbyte> input) => input.Duplicate();

    [Export] public Dictionary<sbyte, Variant> optionalByteToByte { get; set; } = new();
    public Dictionary<sbyte, Variant> echo_optionalByteToByte(Dictionary<sbyte, Variant> input) => input.Duplicate();

    [Export] public Dictionary<sbyte, byte> requiredByteToUByte { get; set; } = new();
    public Dictionary<sbyte, byte> echo_requiredByteToUByte(Dictionary<sbyte, byte> input) => input.Duplicate();

    [Export] public Dictionary<sbyte, Variant> optionalByteToUByte { get; set; } = new();
    public Dictionary<sbyte, Variant> echo_optionalByteToUByte(Dictionary<sbyte, Variant> input) => input.Duplicate();

    [Export] public Dictionary<sbyte, short> requiredByteToShort { get; set; } = new();
    public Dictionary<sbyte, short> echo_requiredByteToShort(Dictionary<sbyte, short> input) => input.Duplicate();

    [Export] public Dictionary<sbyte, Variant> optionalByteToShort { get; set; } = new();
    public Dictionary<sbyte, Variant> echo_optionalByteToShort(Dictionary<sbyte, Variant> input) => input.Duplicate();

    [Export] public Dictionary<sbyte, ushort> requiredByteToUShort { get; set; } = new();
    public Dictionary<sbyte, ushort> echo_requiredByteToUShort(Dictionary<sbyte, ushort> input) => input.Duplicate();

    [Export] public Dictionary<sbyte, Variant> optionalByteToUShort { get; set; } = new();
    public Dictionary<sbyte, Variant> echo_optionalByteToUShort(Dictionary<sbyte, Variant> input) => input.Duplicate();

    [Export] public Dictionary<sbyte, int> requiredByteToInt { get; set; } = new();
    public Dictionary<sbyte, int> echo_requiredByteToInt(Dictionary<sbyte, int> input) => input.Duplicate();

    [Export] public Dictionary<sbyte, Variant> optionalByteToInt { get; set; } = new();
    public Dictionary<sbyte, Variant> echo_optionalByteToInt(Dictionary<sbyte, Variant> input) => input.Duplicate();

    [Export] public Dictionary<sbyte, uint> requiredByteToUInt { get; set; } = new();
    public Dictionary<sbyte, uint> echo_requiredByteToUInt(Dictionary<sbyte, uint> input) => input.Duplicate();

    [Export] public Dictionary<sbyte, Variant> optionalByteToUInt { get; set; } = new();
    public Dictionary<sbyte, Variant> echo_optionalByteToUInt(Dictionary<sbyte, Variant> input) => input.Duplicate();

    [Export] public Dictionary<sbyte, ulong> requiredByteToULong { get; set; } = new();
    public Dictionary<sbyte, ulong> echo_requiredByteToULong(Dictionary<sbyte, ulong> input) => input.Duplicate();

    [Export] public Dictionary<sbyte, Variant> optionalByteToULong { get; set; } = new();
    public Dictionary<sbyte, Variant> echo_optionalByteToULong(Dictionary<sbyte, Variant> input) => input.Duplicate();

    [Export] public Dictionary<byte, sbyte> requiredUByteToByte { get; set; } = new();
    public Dictionary<byte, sbyte> echo_requiredUByteToByte(Dictionary<byte, sbyte> input) => input.Duplicate();

    [Export] public Dictionary<byte, Variant> optionalUByteToByte { get; set; } = new();
    public Dictionary<byte, Variant> echo_optionalUByteToByte(Dictionary<byte, Variant> input) => input.Duplicate();

    [Export] public Dictionary<byte, byte> requiredUByteToUByte { get; set; } = new();
    public Dictionary<byte, byte> echo_requiredUByteToUByte(Dictionary<byte, byte> input) => input.Duplicate();

    [Export] public Dictionary<byte, Variant> optionalUByteToUByte { get; set; } = new();
    public Dictionary<byte, Variant> echo_optionalUByteToUByte(Dictionary<byte, Variant> input) => input.Duplicate();

    [Export] public Dictionary<byte, short> requiredUByteToShort { get; set; } = new();
    public Dictionary<byte, short> echo_requiredUByteToShort(Dictionary<byte, short> input) => input.Duplicate();

    [Export] public Dictionary<byte, Variant> optionalUByteToShort { get; set; } = new();
    public Dictionary<byte, Variant> echo_optionalUByteToShort(Dictionary<byte, Variant> input) => input.Duplicate();

    [Export] public Dictionary<byte, ushort> requiredUByteToUShort { get; set; } = new();
    public Dictionary<byte, ushort> echo_requiredUByteToUShort(Dictionary<byte, ushort> input) => input.Duplicate();

    [Export] public Dictionary<byte, Variant> optionalUByteToUShort { get; set; } = new();
    public Dictionary<byte, Variant> echo_optionalUByteToUShort(Dictionary<byte, Variant> input) => input.Duplicate();

    [Export] public Dictionary<byte, int> requiredUByteToInt { get; set; } = new();
    public Dictionary<byte, int> echo_requiredUByteToInt(Dictionary<byte, int> input) => input.Duplicate();

    [Export] public Dictionary<byte, Variant> optionalUByteToInt { get; set; } = new();
    public Dictionary<byte, Variant> echo_optionalUByteToInt(Dictionary<byte, Variant> input) => input.Duplicate();

    [Export] public Dictionary<byte, uint> requiredUByteToUInt { get; set; } = new();
    public Dictionary<byte, uint> echo_requiredUByteToUInt(Dictionary<byte, uint> input) => input.Duplicate();

    [Export] public Dictionary<byte, Variant> optionalUByteToUInt { get; set; } = new();
    public Dictionary<byte, Variant> echo_optionalUByteToUInt(Dictionary<byte, Variant> input) => input.Duplicate();

    [Export] public Dictionary<byte, ulong> requiredUByteToULong { get; set; } = new();
    public Dictionary<byte, ulong> echo_requiredUByteToULong(Dictionary<byte, ulong> input) => input.Duplicate();

    [Export] public Dictionary<byte, Variant> optionalUByteToULong { get; set; } = new();
    public Dictionary<byte, Variant> echo_optionalUByteToULong(Dictionary<byte, Variant> input) => input.Duplicate();

    [Export] public Dictionary<short, sbyte> requiredShortToByte { get; set; } = new();
    public Dictionary<short, sbyte> echo_requiredShortToByte(Dictionary<short, sbyte> input) => input.Duplicate();

    [Export] public Dictionary<short, Variant> optionalShortToByte { get; set; } = new();
    public Dictionary<short, Variant> echo_optionalShortToByte(Dictionary<short, Variant> input) => input.Duplicate();

    [Export] public Dictionary<short, byte> requiredShortToUByte { get; set; } = new();
    public Dictionary<short, byte> echo_requiredShortToUByte(Dictionary<short, byte> input) => input.Duplicate();

    [Export] public Dictionary<short, Variant> optionalShortToUByte { get; set; } = new();
    public Dictionary<short, Variant> echo_optionalShortToUByte(Dictionary<short, Variant> input) => input.Duplicate();

    [Export] public Dictionary<short, short> requiredShortToShort { get; set; } = new();
    public Dictionary<short, short> echo_requiredShortToShort(Dictionary<short, short> input) => input.Duplicate();

    [Export] public Dictionary<short, Variant> optionalShortToShort { get; set; } = new();
    public Dictionary<short, Variant> echo_optionalShortToShort(Dictionary<short, Variant> input) => input.Duplicate();

    [Export] public Dictionary<short, ushort> requiredShortToUShort { get; set; } = new();
    public Dictionary<short, ushort> echo_requiredShortToUShort(Dictionary<short, ushort> input) => input.Duplicate();

    [Export] public Dictionary<short, Variant> optionalShortToUShort { get; set; } = new();
    public Dictionary<short, Variant> echo_optionalShortToUShort(Dictionary<short, Variant> input) => input.Duplicate();

    [Export] public Dictionary<short, int> requiredShortToInt { get; set; } = new();
    public Dictionary<short, int> echo_requiredShortToInt(Dictionary<short, int> input) => input.Duplicate();

    [Export] public Dictionary<short, Variant> optionalShortToInt { get; set; } = new();
    public Dictionary<short, Variant> echo_optionalShortToInt(Dictionary<short, Variant> input) => input.Duplicate();

    [Export] public Dictionary<short, uint> requiredShortToUInt { get; set; } = new();
    public Dictionary<short, uint> echo_requiredShortToUInt(Dictionary<short, uint> input) => input.Duplicate();

    [Export] public Dictionary<short, Variant> optionalShortToUInt { get; set; } = new();
    public Dictionary<short, Variant> echo_optionalShortToUInt(Dictionary<short, Variant> input) => input.Duplicate();

    [Export] public Dictionary<short, ulong> requiredShortToULong { get; set; } = new();
    public Dictionary<short, ulong> echo_requiredShortToULong(Dictionary<short, ulong> input) => input.Duplicate();

    [Export] public Dictionary<short, Variant> optionalShortToULong { get; set; } = new();
    public Dictionary<short, Variant> echo_optionalShortToULong(Dictionary<short, Variant> input) => input.Duplicate();

    [Export] public Dictionary<ushort, sbyte> requiredUShortToByte { get; set; } = new();
    public Dictionary<ushort, sbyte> echo_requiredUShortToByte(Dictionary<ushort, sbyte> input) => input.Duplicate();

    [Export] public Dictionary<ushort, Variant> optionalUShortToByte { get; set; } = new();
    public Dictionary<ushort, Variant> echo_optionalUShortToByte(Dictionary<ushort, Variant> input) => input.Duplicate();

    [Export] public Dictionary<ushort, byte> requiredUShortToUByte { get; set; } = new();
    public Dictionary<ushort, byte> echo_requiredUShortToUByte(Dictionary<ushort, byte> input) => input.Duplicate();

    [Export] public Dictionary<ushort, Variant> optionalUShortToUByte { get; set; } = new();
    public Dictionary<ushort, Variant> echo_optionalUShortToUByte(Dictionary<ushort, Variant> input) => input.Duplicate();

    [Export] public Dictionary<ushort, short> requiredUShortToShort { get; set; } = new();
    public Dictionary<ushort, short> echo_requiredUShortToShort(Dictionary<ushort, short> input) => input.Duplicate();

    [Export] public Dictionary<ushort, Variant> optionalUShortToShort { get; set; } = new();
    public Dictionary<ushort, Variant> echo_optionalUShortToShort(Dictionary<ushort, Variant> input) => input.Duplicate();

    [Export] public Dictionary<ushort, ushort> requiredUShortToUShort { get; set; } = new();
    public Dictionary<ushort, ushort> echo_requiredUShortToUShort(Dictionary<ushort, ushort> input) => input.Duplicate();

    [Export] public Dictionary<ushort, Variant> optionalUShortToUShort { get; set; } = new();
    public Dictionary<ushort, Variant> echo_optionalUShortToUShort(Dictionary<ushort, Variant> input) => input.Duplicate();

    [Export] public Dictionary<ushort, int> requiredUShortToInt { get; set; } = new();
    public Dictionary<ushort, int> echo_requiredUShortToInt(Dictionary<ushort, int> input) => input.Duplicate();

    [Export] public Dictionary<ushort, Variant> optionalUShortToInt { get; set; } = new();
    public Dictionary<ushort, Variant> echo_optionalUShortToInt(Dictionary<ushort, Variant> input) => input.Duplicate();

    [Export] public Dictionary<ushort, uint> requiredUShortToUInt { get; set; } = new();
    public Dictionary<ushort, uint> echo_requiredUShortToUInt(Dictionary<ushort, uint> input) => input.Duplicate();

    [Export] public Dictionary<ushort, Variant> optionalUShortToUInt { get; set; } = new();
    public Dictionary<ushort, Variant> echo_optionalUShortToUInt(Dictionary<ushort, Variant> input) => input.Duplicate();

    [Export] public Dictionary<ushort, ulong> requiredUShortToULong { get; set; } = new();
    public Dictionary<ushort, ulong> echo_requiredUShortToULong(Dictionary<ushort, ulong> input) => input.Duplicate();

    [Export] public Dictionary<ushort, Variant> optionalUShortToULong { get; set; } = new();
    public Dictionary<ushort, Variant> echo_optionalUShortToULong(Dictionary<ushort, Variant> input) => input.Duplicate();

    [Export] public Dictionary<int, sbyte> requiredIntToByte { get; set; } = new();
    public Dictionary<int, sbyte> echo_requiredIntToByte(Dictionary<int, sbyte> input) => input.Duplicate();

    [Export] public Dictionary<int, Variant> optionalIntToByte { get; set; } = new();
    public Dictionary<int, Variant> echo_optionalIntToByte(Dictionary<int, Variant> input) => input.Duplicate();

    [Export] public Dictionary<int, byte> requiredIntToUByte { get; set; } = new();
    public Dictionary<int, byte> echo_requiredIntToUByte(Dictionary<int, byte> input) => input.Duplicate();

    [Export] public Dictionary<int, Variant> optionalIntToUByte { get; set; } = new();
    public Dictionary<int, Variant> echo_optionalIntToUByte(Dictionary<int, Variant> input) => input.Duplicate();

    [Export] public Dictionary<int, short> requiredIntToShort { get; set; } = new();
    public Dictionary<int, short> echo_requiredIntToShort(Dictionary<int, short> input) => input.Duplicate();

    [Export] public Dictionary<int, Variant> optionalIntToShort { get; set; } = new();
    public Dictionary<int, Variant> echo_optionalIntToShort(Dictionary<int, Variant> input) => input.Duplicate();

    [Export] public Dictionary<int, ushort> requiredIntToUShort { get; set; } = new();
    public Dictionary<int, ushort> echo_requiredIntToUShort(Dictionary<int, ushort> input) => input.Duplicate();

    [Export] public Dictionary<int, Variant> optionalIntToUShort { get; set; } = new();
    public Dictionary<int, Variant> echo_optionalIntToUShort(Dictionary<int, Variant> input) => input.Duplicate();

    [Export] public Dictionary<int, int> requiredIntToInt { get; set; } = new();
    public Dictionary<int, int> echo_requiredIntToInt(Dictionary<int, int> input) => input.Duplicate();

    [Export] public Dictionary<int, Variant> optionalIntToInt { get; set; } = new();
    public Dictionary<int, Variant> echo_optionalIntToInt(Dictionary<int, Variant> input) => input.Duplicate();

    [Export] public Dictionary<int, uint> requiredIntToUInt { get; set; } = new();
    public Dictionary<int, uint> echo_requiredIntToUInt(Dictionary<int, uint> input) => input.Duplicate();

    [Export] public Dictionary<int, Variant> optionalIntToUInt { get; set; } = new();
    public Dictionary<int, Variant> echo_optionalIntToUInt(Dictionary<int, Variant> input) => input.Duplicate();

    [Export] public Dictionary<int, ulong> requiredIntToULong { get; set; } = new();
    public Dictionary<int, ulong> echo_requiredIntToULong(Dictionary<int, ulong> input) => input.Duplicate();

    [Export] public Dictionary<int, Variant> optionalIntToULong { get; set; } = new();
    public Dictionary<int, Variant> echo_optionalIntToULong(Dictionary<int, Variant> input) => input.Duplicate();

    [Export] public Dictionary<uint, sbyte> requiredUIntToByte { get; set; } = new();
    public Dictionary<uint, sbyte> echo_requiredUIntToByte(Dictionary<uint, sbyte> input) => input.Duplicate();

    [Export] public Dictionary<uint, Variant> optionalUIntToByte { get; set; } = new();
    public Dictionary<uint, Variant> echo_optionalUIntToByte(Dictionary<uint, Variant> input) => input.Duplicate();

    [Export] public Dictionary<uint, byte> requiredUIntToUByte { get; set; } = new();
    public Dictionary<uint, byte> echo_requiredUIntToUByte(Dictionary<uint, byte> input) => input.Duplicate();

    [Export] public Dictionary<uint, Variant> optionalUIntToUByte { get; set; } = new();
    public Dictionary<uint, Variant> echo_optionalUIntToUByte(Dictionary<uint, Variant> input) => input.Duplicate();

    [Export] public Dictionary<uint, short> requiredUIntToShort { get; set; } = new();
    public Dictionary<uint, short> echo_requiredUIntToShort(Dictionary<uint, short> input) => input.Duplicate();

    [Export] public Dictionary<uint, Variant> optionalUIntToShort { get; set; } = new();
    public Dictionary<uint, Variant> echo_optionalUIntToShort(Dictionary<uint, Variant> input) => input.Duplicate();

    [Export] public Dictionary<uint, ushort> requiredUIntToUShort { get; set; } = new();
    public Dictionary<uint, ushort> echo_requiredUIntToUShort(Dictionary<uint, ushort> input) => input.Duplicate();

    [Export] public Dictionary<uint, Variant> optionalUIntToUShort { get; set; } = new();
    public Dictionary<uint, Variant> echo_optionalUIntToUShort(Dictionary<uint, Variant> input) => input.Duplicate();

    [Export] public Dictionary<uint, int> requiredUIntToInt { get; set; } = new();
    public Dictionary<uint, int> echo_requiredUIntToInt(Dictionary<uint, int> input) => input.Duplicate();

    [Export] public Dictionary<uint, Variant> optionalUIntToInt { get; set; } = new();
    public Dictionary<uint, Variant> echo_optionalUIntToInt(Dictionary<uint, Variant> input) => input.Duplicate();

    [Export] public Dictionary<uint, uint> requiredUIntToUInt { get; set; } = new();
    public Dictionary<uint, uint> echo_requiredUIntToUInt(Dictionary<uint, uint> input) => input.Duplicate();

    [Export] public Dictionary<uint, Variant> optionalUIntToUInt { get; set; } = new();
    public Dictionary<uint, Variant> echo_optionalUIntToUInt(Dictionary<uint, Variant> input) => input.Duplicate();

    [Export] public Dictionary<uint, ulong> requiredUIntToULong { get; set; } = new();
    public Dictionary<uint, ulong> echo_requiredUIntToULong(Dictionary<uint, ulong> input) => input.Duplicate();

    [Export] public Dictionary<uint, Variant> optionalUIntToULong { get; set; } = new();
    public Dictionary<uint, Variant> echo_optionalUIntToULong(Dictionary<uint, Variant> input) => input.Duplicate();

    [Export] public Dictionary<ulong, sbyte> requiredULongToByte { get; set; } = new();
    public Dictionary<ulong, sbyte> echo_requiredULongToByte(Dictionary<ulong, sbyte> input) => input.Duplicate();

    [Export] public Dictionary<ulong, Variant> optionalULongToByte { get; set; } = new();
    public Dictionary<ulong, Variant> echo_optionalULongToByte(Dictionary<ulong, Variant> input) => input.Duplicate();

    [Export] public Dictionary<ulong, byte> requiredULongToUByte { get; set; } = new();
    public Dictionary<ulong, byte> echo_requiredULongToUByte(Dictionary<ulong, byte> input) => input.Duplicate();

    [Export] public Dictionary<ulong, Variant> optionalULongToUByte { get; set; } = new();
    public Dictionary<ulong, Variant> echo_optionalULongToUByte(Dictionary<ulong, Variant> input) => input.Duplicate();

    [Export] public Dictionary<ulong, short> requiredULongToShort { get; set; } = new();
    public Dictionary<ulong, short> echo_requiredULongToShort(Dictionary<ulong, short> input) => input.Duplicate();

    [Export] public Dictionary<ulong, Variant> optionalULongToShort { get; set; } = new();
    public Dictionary<ulong, Variant> echo_optionalULongToShort(Dictionary<ulong, Variant> input) => input.Duplicate();

    [Export] public Dictionary<ulong, ushort> requiredULongToUShort { get; set; } = new();
    public Dictionary<ulong, ushort> echo_requiredULongToUShort(Dictionary<ulong, ushort> input) => input.Duplicate();

    [Export] public Dictionary<ulong, Variant> optionalULongToUShort { get; set; } = new();
    public Dictionary<ulong, Variant> echo_optionalULongToUShort(Dictionary<ulong, Variant> input) => input.Duplicate();

    [Export] public Dictionary<ulong, int> requiredULongToInt { get; set; } = new();
    public Dictionary<ulong, int> echo_requiredULongToInt(Dictionary<ulong, int> input) => input.Duplicate();

    [Export] public Dictionary<ulong, Variant> optionalULongToInt { get; set; } = new();
    public Dictionary<ulong, Variant> echo_optionalULongToInt(Dictionary<ulong, Variant> input) => input.Duplicate();

    [Export] public Dictionary<ulong, uint> requiredULongToUInt { get; set; } = new();
    public Dictionary<ulong, uint> echo_requiredULongToUInt(Dictionary<ulong, uint> input) => input.Duplicate();

    [Export] public Dictionary<ulong, Variant> optionalULongToUInt { get; set; } = new();
    public Dictionary<ulong, Variant> echo_optionalULongToUInt(Dictionary<ulong, Variant> input) => input.Duplicate();

    [Export] public Dictionary<ulong, ulong> requiredULongToULong { get; set; } = new();
    public Dictionary<ulong, ulong> echo_requiredULongToULong(Dictionary<ulong, ulong> input) => input.Duplicate();

    [Export] public Dictionary<ulong, Variant> optionalULongToULong { get; set; } = new();
    public Dictionary<ulong, Variant> echo_optionalULongToULong(Dictionary<ulong, Variant> input) => input.Duplicate();

    [Export] public Dictionary<long, sbyte> requiredLongToByte { get; set; } = new();
    public Dictionary<long, sbyte> echo_requiredLongToByte(Dictionary<long, sbyte> input) => input.Duplicate();

    [Export] public Dictionary<long, byte> requiredLongToUByte { get; set; } = new();
    public Dictionary<long, byte> echo_requiredLongToUByte(Dictionary<long, byte> input) => input.Duplicate();

    [Export] public Dictionary<long, short> requiredLongToShort { get; set; } = new();
    public Dictionary<long, short> echo_requiredLongToShort(Dictionary<long, short> input) => input.Duplicate();

    [Export] public Dictionary<long, ushort> requiredLongToUShort { get; set; } = new();
    public Dictionary<long, ushort> echo_requiredLongToUShort(Dictionary<long, ushort> input) => input.Duplicate();

    [Export] public Dictionary<long, int> requiredLongToInt { get; set; } = new();
    public Dictionary<long, int> echo_requiredLongToInt(Dictionary<long, int> input) => input.Duplicate();

    [Export] public Dictionary<long, uint> requiredLongToUInt { get; set; } = new();
    public Dictionary<long, uint> echo_requiredLongToUInt(Dictionary<long, uint> input) => input.Duplicate();

    [Export] public Dictionary<long, ulong> requiredLongToULong { get; set; } = new();
    public Dictionary<long, ulong> echo_requiredLongToULong(Dictionary<long, ulong> input) => input.Duplicate();
}
