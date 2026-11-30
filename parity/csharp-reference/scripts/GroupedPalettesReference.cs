using Godot;
using Godot.Collections;

public partial class GroupedPalettesReference : Resource
{
    private Dictionary<string, Array<Color[]>> _groups = new();

    [Export]
    public Dictionary<string, Array<Color[]>> palettes
    {
        get => Copy(_groups);
        set => _groups = Copy(value);
    }

    public Dictionary<string, Array<Color[]>> echo_palettes(Dictionary<string, Array<Color[]>> input) => Copy(input);

    public bool apply_palette(Gradient gradient, string group, int index)
    {
        if (!_groups.TryGetValue(group, out var rows) || index < 0 || index >= rows.Count)
            return false;
        var colors = rows[index];
        if (colors.Length < 2 || colors.Length != gradient.GetPointCount())
            return false;
        gradient.Colors = colors;
        return true;
    }

    private static Dictionary<string, Array<Color[]>> Copy(Dictionary<string, Array<Color[]>> groups)
    {
        var copy = new Dictionary<string, Array<Color[]>>();
        foreach (var (name, rows) in groups)
        {
            var packed = new Array<Color[]>();
            foreach (var row in rows)
                packed.Add((Color[])row.Clone());
            copy[name] = packed;
        }
        return copy;
    }
}
