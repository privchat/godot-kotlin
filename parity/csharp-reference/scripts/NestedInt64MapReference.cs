using Godot;
using Godot.Collections;

public partial class NestedInt64MapReference : Node2D
{
    private long _calls;

    public bool nested_int64_reference() => true;

    public Variant kotlin_exact_groups(Dictionary source) => CopyGroups(source, Variant.Type.String, true, true);

    public Variant kotlin_named_int64_groups(Dictionary source) => CopyGroups(source, Variant.Type.String, false, false);

    public Variant kotlin_indexed_nullable_int64_groups(Dictionary source) => CopyGroups(source, Variant.Type.Int, true, false);

    public Variant kotlin_indexed_int64_groups(Dictionary source) => CopyGroups(source, Variant.Type.Int, false, false);

    private Variant CopyGroups(Dictionary source, Variant.Type keyType, bool nullable, bool count)
    {
        if (source.Count > 256)
            return default;

        var result = new Dictionary();
        foreach (var entry in source)
        {
            if (entry.Key.VariantType != keyType || entry.Value.VariantType != Variant.Type.Dictionary)
                return default;

            var group = entry.Value.AsGodotDictionary();
            if (group.Count > 256)
                return default;

            var copy = new Dictionary();
            foreach (var item in group)
            {
                if (item.Key.VariantType != Variant.Type.Int ||
                    !(item.Value.VariantType == Variant.Type.Int || (nullable && item.Value.VariantType == Variant.Type.Nil)))
                    return default;
                copy[item.Key] = item.Value;
            }
            result[entry.Key] = copy;
        }

        if (count)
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
