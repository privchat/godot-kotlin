using System.Globalization;
using System.Linq;
using Godot;
using Godot.Collections;

public partial class ULongRowsReference : Resource
{
    [Export]
    public Dictionary<string, Array<ulong>> namedRows { get; set; } = new();

    public Dictionary<string, Array<ulong>> echo_named_rows(Dictionary<string, Array<ulong>> input)
    {
        var result = new Dictionary<string, Array<ulong>>();
        foreach (var entry in input)
        {
            var row = new Array<ulong>();
            foreach (ulong cell in entry.Value)
                row.Add(cell);
            result.Add(entry.Key, row);
        }
        return result;
    }

    public string describe_named_rows() => string.Join(",", namedRows["values"].Select(
        cell => cell.ToString(CultureInfo.InvariantCulture)));
}
