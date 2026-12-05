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

    public bool install_payloads(OptionButton source, OptionButton target)
    {
        using Variant first = source.GetItemMetadata(0);
        using Variant second = source.GetItemMetadata(1);
        target.SetItemMetadata(0, first);
        target.GetPopup().SetItemMetadata(1, second);
        return true;
    }

    public bool selected_payload(OptionButton button, long expected)
    {
        using Variant selection = button.GetSelectedMetadata();
        using var root = selection.AsGodotDictionary();
        using var revisionKey = new StringName("revision");
        using var assetKey = new StringName("asset");
        using var detailKey = new StringName("detail");
        using Variant revision = root[revisionKey];
        using Variant assetValue = root[assetKey];
        using Variant detailValue = root[detailKey];
        using var detail = detailValue.AsGodotDictionary();
        using Variant alias = detail[9L];
        using Variant bytes = detail[-4L];
        var asset = assetValue.AsGodotObject();
        return asset is Gradient && asset == alias.AsGodotObject() && revision.AsInt64() == expected &&
            bytes.VariantType == Variant.Type.PackedByteArray &&
            System.MemoryExtensions.SequenceEqual<byte>(bytes.AsByteArray(), new byte[] { 0, 128, 255 });
    }

    public void clear_payloads(OptionButton button)
    {
        button.SetItemMetadata(0, default);
        button.GetPopup().SetItemMetadata(1, default);
    }

    public void settle_managed_references()
    {
        System.GC.Collect();
        System.GC.WaitForPendingFinalizers();
    }
}
