using Godot;
using Godot.Collections;

public partial class GroupedPaths3DReference : Resource
{
    [Export]
    public Dictionary<string, Array<Vector3[]>> groupedPaths { get; set; } = new();
    private Dictionary<StringName, Array<Vector3[]>> _namedPaths = new();

    [Export]
    public Dictionary<StringName, Array<Vector3[]>> namedPaths
    {
        get => CopyNamed(_namedPaths);
        set => _namedPaths = CopyNamed(value);
    }

    public Dictionary<StringName, Array<Vector3[]>> echo_named(Dictionary<StringName, Array<Vector3[]>> input) =>
        CopyNamed(input);

    public bool apply_named(Curve3D curve, StringName name, int index)
    {
        if (!_namedPaths.TryGetValue(name, out var rows) || index < 0 || index >= rows.Count)
            return false;
        curve.ClearPoints();
        foreach (var point in rows[index])
            curve.AddPoint(point);
        return true;
    }

    private static Dictionary<StringName, Array<Vector3[]>> CopyNamed(Dictionary<StringName, Array<Vector3[]>> source)
    {
        var result = new Dictionary<StringName, Array<Vector3[]>>();
        foreach (var (name, rows) in source)
        {
            var copied = new Array<Vector3[]>();
            foreach (var row in rows)
                copied.Add((Vector3[])row.Clone());
            result.Add(name, copied);
        }
        return result;
    }
}
