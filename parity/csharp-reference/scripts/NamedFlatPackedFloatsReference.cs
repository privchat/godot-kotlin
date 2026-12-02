using Godot;
using Godot.Collections;

public partial class NamedFlatPackedFloatsReference : Resource
{
    private Dictionary<StringName, float[]> _blendWeights = new();
    private Dictionary<StringName, double[]> _minima = new();
    private Dictionary<StringName, double[]> _maxima = new();

    [Export]
    public Dictionary<StringName, float[]> blendWeights
    {
        get => Copy(_blendWeights);
        set => _blendWeights = Copy(value);
    }

    [Export]
    public Dictionary<StringName, double[]> minima
    {
        get => Copy(_minima);
        set => _minima = Copy(value);
    }

    [Export]
    public Dictionary<StringName, double[]> maxima
    {
        get => Copy(_maxima);
        set => _maxima = Copy(value);
    }

    public Dictionary<StringName, float[]> echo_blendWeights(Dictionary<StringName, float[]> input) => Copy(input);
    public Dictionary<StringName, double[]> echo_minima(Dictionary<StringName, double[]> input) => Copy(input);
    public Dictionary<StringName, double[]> echo_maxima(Dictionary<StringName, double[]> input) => Copy(input);

    public bool apply_profile(GltfMesh mesh, GltfAccessor accessor, StringName name)
    {
        if (!_blendWeights.TryGetValue(name, out var weights) ||
            !_minima.TryGetValue(name, out var lower) ||
            !_maxima.TryGetValue(name, out var upper) ||
            lower.Length == 0 || lower.Length != upper.Length)
            return false;
        for (int index = 0; index < lower.Length; index++)
        {
            if (lower[index] > upper[index])
                return false;
        }
        mesh.BlendWeights = weights;
        accessor.Min = lower;
        accessor.Max = upper;
        return true;
    }

    private static Dictionary<StringName, float[]> Copy(Dictionary<StringName, float[]> source)
    {
        var result = new Dictionary<StringName, float[]>();
        foreach (var (name, row) in source)
            result[name] = (float[])row.Clone();
        return result;
    }

    private static Dictionary<StringName, double[]> Copy(Dictionary<StringName, double[]> source)
    {
        var result = new Dictionary<StringName, double[]>();
        foreach (var (name, row) in source)
            result[name] = (double[])row.Clone();
        return result;
    }
}
