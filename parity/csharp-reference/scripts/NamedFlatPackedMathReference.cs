using Godot;
using Godot.Collections;

public partial class NamedFlatPackedMathReference : Resource
{
    private Dictionary<StringName, Vector2[]> _outlines = new();

    [Export]
    public Dictionary<StringName, Vector2[]> outlines
    {
        get => CopyVector2(_outlines);
        set => _outlines = CopyVector2(value);
    }

    public Dictionary<StringName, Vector2[]> echo_outlines(Dictionary<StringName, Vector2[]> input) => CopyVector2(input);

    private Dictionary<StringName, Vector3[]> _routes = new();

    [Export]
    public Dictionary<StringName, Vector3[]> routes
    {
        get => CopyVector3(_routes);
        set => _routes = CopyVector3(value);
    }

    public Dictionary<StringName, Vector3[]> echo_routes(Dictionary<StringName, Vector3[]> input) => CopyVector3(input);

    private Dictionary<StringName, Vector4[]> _tangents = new();

    [Export]
    public Dictionary<StringName, Vector4[]> tangents
    {
        get => CopyVector4(_tangents);
        set => _tangents = CopyVector4(value);
    }

    public Dictionary<StringName, Vector4[]> echo_tangents(Dictionary<StringName, Vector4[]> input) => CopyVector4(input);

    private Dictionary<StringName, Color[]> _palettes = new();

    [Export]
    public Dictionary<StringName, Color[]> palettes
    {
        get => CopyColor(_palettes);
        set => _palettes = CopyColor(value);
    }

    public Dictionary<StringName, Color[]> echo_palettes(Dictionary<StringName, Color[]> input) => CopyColor(input);

    public bool apply_route(Curve3D curve, StringName name)
    {
        if (!_routes.TryGetValue(name, out var route))
            return false;
        curve.ClearPoints();
        foreach (var point in route)
            curve.AddPoint(point);
        return true;
    }

    public bool apply_palette(Gradient gradient, StringName name)
    {
        if (!_palettes.TryGetValue(name, out var palette) || palette.Length != gradient.GetPointCount())
            return false;
        gradient.Colors = palette;
        return true;
    }

    private static Dictionary<StringName, Vector2[]> CopyVector2(Dictionary<StringName, Vector2[]> source)
    {
        var result = new Dictionary<StringName, Vector2[]>();
        foreach (var (name, row) in source)
            result[name] = (Vector2[])row.Clone();
        return result;
    }

    private static Dictionary<StringName, Vector3[]> CopyVector3(Dictionary<StringName, Vector3[]> source)
    {
        var result = new Dictionary<StringName, Vector3[]>();
        foreach (var (name, row) in source)
            result[name] = (Vector3[])row.Clone();
        return result;
    }

    private static Dictionary<StringName, Vector4[]> CopyVector4(Dictionary<StringName, Vector4[]> source)
    {
        var result = new Dictionary<StringName, Vector4[]>();
        foreach (var (name, row) in source)
            result[name] = (Vector4[])row.Clone();
        return result;
    }

    private static Dictionary<StringName, Color[]> CopyColor(Dictionary<StringName, Color[]> source)
    {
        var result = new Dictionary<StringName, Color[]>();
        foreach (var (name, row) in source)
            result[name] = (Color[])row.Clone();
        return result;
    }
}
