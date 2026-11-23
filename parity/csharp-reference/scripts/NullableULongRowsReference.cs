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

    public string describe_rows() => string.Join(";", rows.Select(Row));
    public string describe_named_rows() => string.Join(";", namedRows.Keys.OrderBy(key => key)
        .Select(key => key + ":" + Row(namedRows[key])));
    public string describe_keyed_rows() => string.Join(";", keyedRows.Keys.OrderBy(key => key)
        .Select(key => key.ToString(CultureInfo.InvariantCulture) + ":" + Row(keyedRows[key])));

    public void dispose_reference() => Dispose();
}
