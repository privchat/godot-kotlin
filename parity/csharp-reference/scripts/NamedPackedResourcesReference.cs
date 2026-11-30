using Godot;
using Godot.Collections;

public partial class NamedPackedResourcesReference : Resource
{
    private Dictionary<StringName, Array<float[]>> _float32Groups = new();

    [Export]
    public Dictionary<StringName, Array<float[]>> float32Groups
    {
        get => CopyRows(_float32Groups);
        set => _float32Groups = CopyRows(value);
    }

    public Dictionary<StringName, Array<float[]>> echo_float32(Dictionary<StringName, Array<float[]>> input) =>
        CopyRows(input);

    private Dictionary<StringName, Array<double[]>> _float64Groups = new();

    [Export]
    public Dictionary<StringName, Array<double[]>> float64Groups
    {
        get => CopyRows(_float64Groups);
        set => _float64Groups = CopyRows(value);
    }

    public Dictionary<StringName, Array<double[]>> echo_float64(Dictionary<StringName, Array<double[]>> input) =>
        CopyRows(input);

    private Dictionary<StringName, Array<Vector2[]>> _vector2Groups = new();

    [Export]
    public Dictionary<StringName, Array<Vector2[]>> vector2Groups
    {
        get => CopyRows(_vector2Groups);
        set => _vector2Groups = CopyRows(value);
    }

    public Dictionary<StringName, Array<Vector2[]>> echo_vector2(Dictionary<StringName, Array<Vector2[]>> input) =>
        CopyRows(input);

    private Dictionary<StringName, Array<Vector4[]>> _vector4Groups = new();

    [Export]
    public Dictionary<StringName, Array<Vector4[]>> vector4Groups
    {
        get => CopyRows(_vector4Groups);
        set => _vector4Groups = CopyRows(value);
    }

    public Dictionary<StringName, Array<Vector4[]>> echo_vector4(Dictionary<StringName, Array<Vector4[]>> input) =>
        CopyRows(input);

    private Dictionary<StringName, Array<Color[]>> _colorGroups = new();

    [Export]
    public Dictionary<StringName, Array<Color[]>> colorGroups
    {
        get => CopyRows(_colorGroups);
        set => _colorGroups = CopyRows(value);
    }

    public Dictionary<StringName, Array<Color[]>> echo_color(Dictionary<StringName, Array<Color[]>> input) =>
        CopyRows(input);

    private Dictionary<StringName, Array<string[]>> _stringGroups = new();

    [Export]
    public Dictionary<StringName, Array<string[]>> stringGroups
    {
        get => CopyRows(_stringGroups);
        set => _stringGroups = CopyRows(value);
    }

    public Dictionary<StringName, Array<string[]>> echo_string(Dictionary<StringName, Array<string[]>> input) =>
        CopyRows(input);

    private static Dictionary<StringName, Array<T>> CopyRows<[MustBeVariant] T>(Dictionary<StringName, Array<T>> source)
    {
        var copy = new Dictionary<StringName, Array<T>>();
        foreach (var (name, rows) in source)
        {
            var packed = new Array<T>();
            foreach (var row in rows)
                packed.Add(row);
            copy.Add(name, packed);
        }
        return copy;
    }
}
