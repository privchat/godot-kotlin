using Godot;
using Godot.Collections;

public partial class AnimationKeyDictionaryReference : AnimationPlayer
{
    private long _transformed;
    private bool _identity;

    public void set_identity(bool enabled) => _identity = enabled;
    public long transformed_count() => _transformed;

    public override Variant _PostProcessKeyValue(Animation animation, int track, Variant value, ulong objectId, int objectSubIdx)
    {
        if (value.VariantType == Variant.Type.Float)
            return value.AsDouble() * 2.0;
        if (value.VariantType != Variant.Type.Dictionary)
            return value;
        var data = value.AsGodotDictionary();
        if (!data.TryGetValue("title", out var title) || title.VariantType != Variant.Type.String
            || !data.TryGetValue("details", out var rawDetails) || rawDetails.VariantType != Variant.Type.Dictionary)
            return value;
        var details = rawDetails.AsGodotDictionary();
        if (!details.TryGetValue("tags", out var rawTags) || rawTags.VariantType != Variant.Type.Array
            || !details.TryGetValue("score", out var score) || score.VariantType != Variant.Type.Int)
            return value;
        _transformed++;
        if (_identity)
            return value;
        var tags = rawTags.AsGodotArray().Duplicate();
        tags.Add("visited");
        return new Dictionary { ["title"] = title, ["details"] = new Dictionary { ["tags"] = tags, ["score"] = score.AsInt64() + 1 } };
    }
}
