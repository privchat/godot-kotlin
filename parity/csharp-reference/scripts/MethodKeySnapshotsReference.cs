using Godot;

public partial class MethodKeySnapshotsReference : Node
{
    public bool transfer(Animation source, Animation target, long expectedId)
    {
        using var raw = source.TrackGetKeyValue(0, 0);
        using var fields = raw.AsGodotDictionary();
        using var name = fields["method"];
        using var argumentValue = fields["args"];
        using var arguments = argumentValue.AsGodotArray();
        using var first = arguments[0];
        using var metadata = first.AsGodotDictionary();
        using var assetValue = metadata["asset"];
        using var repeat = metadata["repeat"];
        using var bytes = metadata["channels"];
        using var levels = arguments[1];
        using var optional = arguments[2];
        using var asset = assetValue.AsGodotObject();
        var time = source.TrackGetKeyTime(0, 0);
        var transition = source.TrackGetKeyTransition(0, 0);
        source.TrackRemoveKey(0, 0);
        return time == 0.25 && transition == 0.75f && name.VariantType == Variant.Type.StringName &&
            name.AsStringName() == "collect" && bytes.VariantType == Variant.Type.PackedByteArray &&
            levels.VariantType == Variant.Type.PackedFloat64Array && optional.VariantType == Variant.Type.Nil &&
            asset != null && asset.GetInstanceId() == (ulong)expectedId && asset == repeat.AsGodotObject() &&
            target.TrackInsertKey(0, time, raw, transition) == 0;
    }

    public void settle_managed_references()
    {
        System.GC.Collect();
        System.GC.WaitForPendingFinalizers();
    }
}
