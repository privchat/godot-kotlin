using System.Globalization;
using System.Linq;
using Godot;
using Godot.Collections;

public partial class ULongKeyRowsReference : Resource
{
    [Export]
    public Dictionary<ulong, Array<ulong>> keyedRows { get; set; } = new()
    {
        [0UL] = new() { 0UL },
        [ulong.MaxValue] = new() { 1UL << 63 },
    };

    public Dictionary<ulong, Array<ulong>> echo_keyed_rows(Dictionary<ulong, Array<ulong>> input)
    {
        var result = new Dictionary<ulong, Array<ulong>>();
        foreach (var entry in input)
            result.Add(entry.Key, entry.Value.Duplicate());
        return result;
    }

    public string describe_keyed_rows() => string.Join(";", keyedRows.Keys.OrderBy(key => key)
        .Select(key => key.ToString(CultureInfo.InvariantCulture) + ":" +
            string.Join(",", keyedRows[key].Select(cell => cell.ToString(CultureInfo.InvariantCulture)))));
}
