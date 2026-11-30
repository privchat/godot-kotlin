using Godot;
using Godot.Collections;

public partial class GroupedGeometryReference : Resource
{
    private Dictionary<string, Array<Vector2[]>> _outlines = new();
    private Dictionary<string, Array<Vector4[]>> _tangents = new();

    [Export]
    public Dictionary<string, Array<Vector2[]>> groupedOutlines
    {
        get => Copy(_outlines);
        set => _outlines = Copy(value);
    }

    [Export]
    public Dictionary<string, Array<Vector4[]>> groupedTangents
    {
        get => Copy(_tangents);
        set => _tangents = Copy(value);
    }

    public Dictionary<string, Array<Vector2[]>> echo_outlines(Dictionary<string, Array<Vector2[]>> input) => Copy(input);
    public Dictionary<string, Array<Vector4[]>> echo_tangents(Dictionary<string, Array<Vector4[]>> input) => Copy(input);

    private static Dictionary<string, Array<T>> Copy<[MustBeVariant] T>(Dictionary<string, Array<T>> groups)
    {
        // The binary resource loader can restore a nested typed array as an untyped array.
        // Rebuild each row list so the public property has the same shape after either format.
        var copy = new Dictionary<string, Array<T>>();
        foreach (var (name, rows) in groups)
        {
            var packed = new Array<T>();
            foreach (var row in rows)
                packed.Add(row);
            copy[name] = packed;
        }
        return copy;
    }
}
