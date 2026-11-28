using Godot;
using Godot.Collections;

public partial class OutlineRowsReference : Resource
{
    [Export] public Array<Vector2[]> outlines = new();

    private Dictionary<string, Vector3[]> routes = new();

    [Export]
    public Dictionary<string, Vector3[]> namedRoutes
    {
        get => CopyRoutes(routes);
        set => routes = CopyRoutes(value);
    }

    public Array<Vector2[]> echo_outlines(Array<Vector2[]> values)
    {
        var copy = new Array<Vector2[]>();
        foreach (var outline in values)
            copy.Add((Vector2[])outline.Clone());
        return copy;
    }

    public void apply_outlines(NavigationMeshSourceGeometryData2D target)
    {
        target.SetTraversableOutlines(outlines);
    }

    public Dictionary<string, Vector3[]> echo_routes(Dictionary<string, Vector3[]> input) => CopyRoutes(input);

    private static Dictionary<string, Vector3[]> CopyRoutes(Dictionary<string, Vector3[]> input)
    {
        var copy = new Dictionary<string, Vector3[]>();
        foreach (var entry in input)
            copy.Add(entry.Key, (Vector3[])entry.Value.Clone());
        return copy;
    }

    public bool apply_route(Curve3D target, string name)
    {
        if (!routes.TryGetValue(name, out var route))
            return false;
        target.ClearPoints();
        foreach (var point in route)
            target.AddPoint(point);
        return true;
    }

}
