using System.Globalization;
using System.Linq;
using Godot;
using Godot.Collections;

public partial class NullableULongRowsReference : Resource
{
    [Export]
    public Array<Array<Variant>> rows { get; set; } = new() { new() { default, ulong.MaxValue }, new() };

    [Export]
    public Dictionary<string, Array<Variant>> namedRows { get; set; } = new()
    {
        ["default"] = new() { 1UL << 63, default },
    };

    [Export]
    public Dictionary<ulong, Array<Variant>> keyedRows { get; set; } = new()
    {
        [0] = new() { default, 0UL },
        [ulong.MaxValue] = new() { 1UL << 63, default },
    };

    [Export]
    public Dictionary<long, Array<ulong>> signedRows { get; set; } = new()
    {
        [long.MinValue + 1] = new() { ulong.MaxValue },
        [-1] = new() { 0 },
    };

    [Export]
    public Dictionary<long, Array<Variant>> signedNullableRows { get; set; } = new()
    {
        [long.MinValue + 1] = new() { default },
        [-1] = new() { 1UL << 63, default },
    };

    [Export] public Array<Variant> flatBits { get; set; } = new();

    public Array<Variant> reverse_bits(Array<Variant> values) => new(Enumerable.Reverse(values));
    public string describe_bits() => Row(flatBits);

    private static string Row(Array<Variant> row) => string.Join(",", row.Select(cell =>
        cell.VariantType == Variant.Type.Nil ? "null" : cell.AsUInt64().ToString(CultureInfo.InvariantCulture)));

    public Array<Array<Variant>> echo_rows(Array<Array<Variant>> value) =>
        new(value.Select(row => row.Duplicate()));

    public Dictionary<string, Array<Variant>> echo_named_rows(Dictionary<string, Array<Variant>> value)
    {
        var result = new Dictionary<string, Array<Variant>>();
        foreach (var entry in value)
            result.Add(entry.Key, entry.Value.Duplicate());
        return result;
    }

    public Dictionary<ulong, Array<Variant>> echo_keyed_rows(Dictionary<ulong, Array<Variant>> value)
    {
        var result = new Dictionary<ulong, Array<Variant>>();
        foreach (var entry in value)
            result.Add(entry.Key, entry.Value.Duplicate());
        return result;
    }

    public Dictionary<long, Array<ulong>> echo_signed_rows(Dictionary<long, Array<ulong>> value)
    {
        var result = new Dictionary<long, Array<ulong>>();
        foreach (var entry in value)
            result.Add(entry.Key, entry.Value.Duplicate());
        return result;
    }

    public Dictionary<long, Array<Variant>> echo_signed_nullable_rows(Dictionary<long, Array<Variant>> value)
    {
        var result = new Dictionary<long, Array<Variant>>();
        foreach (var entry in value)
            result.Add(entry.Key, entry.Value.Duplicate());
        return result;
    }

    public string describe_signed_rows() => string.Join(";", signedRows.Keys.OrderBy(key => key)
        .Select(key => key.ToString(CultureInfo.InvariantCulture) + ":" +
            string.Join(",", signedRows[key].Select(cell => cell.ToString(CultureInfo.InvariantCulture)))));

    public string describe_signed_nullable_rows() => string.Join(";", signedNullableRows.Keys.OrderBy(key => key)
        .Select(key => key.ToString(CultureInfo.InvariantCulture) + ":" + Row(signedNullableRows[key])));

    public string describe_rows() => string.Join(";", rows.Select(Row));
    public string describe_named_rows() => string.Join(";", namedRows.Keys.OrderBy(key => key)
        .Select(key => key + ":" + Row(namedRows[key])));
    public string describe_keyed_rows() => string.Join(";", keyedRows.Keys.OrderBy(key => key)
        .Select(key => key.ToString(CultureInfo.InvariantCulture) + ":" + Row(keyedRows[key])));

    public void dispose_reference() => Dispose();
}
