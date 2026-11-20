using Godot;
using Godot.Collections;

public partial class NestedInt64MapReference : Node2D
{
    private long _calls;

    public bool nested_int64_reference() => true;

    public Variant kotlin_exact_groups(Dictionary source)
    {
        if (source.Count > 256)
            return default;

        var result = new Dictionary();
        foreach (var entry in source)
        {
            if (entry.Key.VariantType != Variant.Type.String || entry.Value.VariantType != Variant.Type.Dictionary)
                return default;

            var group = entry.Value.AsGodotDictionary();
            if (group.Count > 256)
                return default;

            var copy = new Dictionary();
            foreach (var item in group)
            {
                if (item.Key.VariantType != Variant.Type.Int ||
                    item.Value.VariantType is not (Variant.Type.Int or Variant.Type.Nil))
                    return default;
                copy[item.Key] = item.Value;
            }
            result[entry.Key] = copy;
        }

        _calls++;
        return result;
    }

    public long kotlin_group_calls() => _calls;

    public Variant kotlin_oversized_groups()
    {
        var oversized = new Dictionary();
        for (var i = 0; i < 257; i++)
            oversized[i] = i;
        return kotlin_exact_groups(new Dictionary { ["oversized"] = oversized });
    }
}
