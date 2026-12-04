using Godot;

public partial class OptionButtonResourcesReference : Node
{
    public void add_blank(OptionButton button) => button.AddIconItem(null, "Silent", 41);

    public void clear_icon(OptionButton button, int index) => button.SetItemIcon(index, null);

    public bool metadata_cycle(OptionButton button, long assetId, long fallbackId)
    {
        using var value = button.GetSelectedMetadata();
        using var selected = value.AsGodotDictionary();
        using var assetValue = selected["asset"];
        using var repeat = selected["repeat"];
        using var levels = selected["levels"];
        using var fallbackValue = button.GetItemMetadata(1);
        var asset = assetValue.AsGodotObject();
        var fallback = fallbackValue.AsGodotObject();
        button.SetItemMetadata(button.Selected, default);
        button.SetItemMetadata(1, default);
        using var emptySelected = button.GetSelectedMetadata();
        using var emptyFallback = button.GetItemMetadata(1);
        return asset != null && fallback != null && asset.GetInstanceId() == (ulong)assetId
            && fallback.GetInstanceId() == (ulong)fallbackId && asset == repeat.AsGodotObject()
            && levels.VariantType == Variant.Type.PackedInt32Array
            && System.MemoryExtensions.SequenceEqual<int>(levels.AsInt32Array(), new[] { 3, 9 })
            && emptySelected.VariantType == Variant.Type.Nil && emptyFallback.VariantType == Variant.Type.Nil;
    }

    public void settle_managed_references()
    {
        System.GC.Collect();
        System.GC.WaitForPendingFinalizers();
    }
}
