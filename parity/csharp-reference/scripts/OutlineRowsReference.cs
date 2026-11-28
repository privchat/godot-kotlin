using Godot;
using Godot.Collections;

public partial class OutlineRowsReference : Resource
{
    [Export] public Array<Vector2[]> outlines = new();

    private Dictionary<string, Vector3[]> routes = new();
    private Dictionary<string, Color[]> palettes = new();

    [Export]
    public Dictionary<string, Color[]> namedPalettes
    {
        get => CopyPackedMap(palettes);
        set => palettes = CopyPackedMap(value);
    }

    [Export]
    public Dictionary<string, Vector3[]> namedRoutes
    {
        get => CopyPackedMap(routes);
        set => routes = CopyPackedMap(value);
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

    public Dictionary<string, Vector3[]> echo_routes(Dictionary<string, Vector3[]> input) => CopyPackedMap(input);

    private static Dictionary<string, Vector3[]> CopyPackedMap(Dictionary<string, Vector3[]> input)
    {
        var copy = new Dictionary<string, Vector3[]>();
        foreach (var entry in input)
            copy.Add(entry.Key, (Vector3[])entry.Value.Clone());
        return copy;
    }

    private static Dictionary<string, Color[]> CopyPackedMap(Dictionary<string, Color[]> input)
    {
        var copy = new Dictionary<string, Color[]>();
        foreach (var entry in input)
            copy.Add(entry.Key, (Color[])entry.Value.Clone());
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

    public Dictionary<string, Color[]> echo_palettes(Dictionary<string, Color[]> input) => CopyPackedMap(input);

    public bool apply_palette(Gradient target, string name)
    {
        if (!palettes.TryGetValue(name, out var palette) || palette.Length < 2 || palette.Length != target.GetPointCount())
            return false;
        target.Colors = palette;
        return true;
    }
}
