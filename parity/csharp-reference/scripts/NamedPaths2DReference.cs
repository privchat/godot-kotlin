using Godot;
using Godot.Collections;

public partial class NamedPaths2DReference : Resource
{
    private Dictionary<string, Vector2[]> _paths = new();

    [Export]
    public Dictionary<string, Vector2[]> namedPaths
    {
        get => CopyPaths(_paths);
        set => _paths = CopyPaths(value);
    }

    public Dictionary<string, Vector2[]> echo_paths(Dictionary<string, Vector2[]> input) => CopyPaths(input);

    public bool apply_path(Curve2D target, string name)
    {
        if (!_paths.TryGetValue(name, out var path))
            return false;
        target.ClearPoints();
        foreach (var point in path)
            target.AddPoint(point);
        return true;
    }

    private static Dictionary<string, Vector2[]> CopyPaths(Dictionary<string, Vector2[]> input)
    {
        var copy = new Dictionary<string, Vector2[]>();
        foreach (var entry in input)
            copy.Add(entry.Key, (Vector2[])entry.Value.Clone());
        return copy;
    }
}
