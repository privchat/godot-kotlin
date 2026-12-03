using Godot;
using Godot.Collections;

public partial class NamedWeightProfilesReference : Resource
{
    [Export]
    public Dictionary<StringName, Dictionary<long, double>> weights { get; set; } = new();

    [Export]
    public Dictionary<StringName, Dictionary<long, Variant>> optionalWeights { get; set; } = new();

    [Export]
    public Dictionary<long, Dictionary<long, double>> indexedWeights { get; set; } = new()
    {
        { 9007199254740993, new() { { -9007199254740993, 0.5 } } },
    };

    [Export]
    public Dictionary<long, Dictionary<long, Variant>> optionalIndexedWeights { get; set; } = new();

    [Export]
    public Dictionary<string, Dictionary<long, double>> textWeights { get; set; } = new()
    {
        { "读取:🚀", new() { { 9007199254740993, 0.5 } } },
    };

    [Export]
    public Dictionary<string, Dictionary<long, Variant>> optionalTextWeights { get; set; } = new();

    [Export]
    public Dictionary<long, Dictionary<long, int>> indexedIntegerWeights { get; set; } = new()
    {
        { 9007199254740993, new() { { -9007199254740993, int.MinValue } } },
    };

    [Export]
    public Dictionary<long, Dictionary<long, Variant>> optionalIndexedIntegerWeights { get; set; } = new();

    public Variant echo_weights(Dictionary rows) =>
        TryCopy(rows, false, out var result) ? Variant.From(result) : default;
    public Variant echo_optional_weights(Dictionary rows) =>
        TryCopy(rows, true, out var result) ? Variant.From(result) : default;

    private static bool TryCopy(Dictionary rows, bool nullable, out Dictionary result)
    {
        result = new Dictionary();
        if (rows.Count > 256)
            return false;

        foreach (var (name, groupValue) in rows)
        {
            if (name.VariantType != Variant.Type.StringName || groupValue.VariantType != Variant.Type.Dictionary)
                return false;
            var group = groupValue.AsGodotDictionary();
            if (group.Count > 256)
                return false;
            var copied = new Dictionary();
            foreach (var (id, value) in group)
            {
                if (id.VariantType != Variant.Type.Int ||
                    !(nullable && value.VariantType == Variant.Type.Nil ||
                      value.VariantType == Variant.Type.Float && double.IsFinite(value.AsDouble())))
                    return false;
                copied[id] = value;
            }
            result[name] = copied;
        }

        return true;
    }

    public bool apply_weights(AStar2D graph, StringName name)
    {
        if (!optionalWeights.TryGetValue(name, out var cells))
            return false;
        foreach (var (id, value) in cells)
        {
            if (!graph.HasPoint(id))
                return false;
            if (value.VariantType == Variant.Type.Nil)
                continue;
            if (value.VariantType != Variant.Type.Float || !float.IsFinite((float)value.AsDouble()) || value.AsDouble() < 0)
                return false;
        }

        foreach (var (id, value) in cells)
            if (value.VariantType != Variant.Type.Nil)
                graph.SetPointWeightScale(id, (float)value.AsDouble());
        return true;
    }
}
