using Godot;

public partial class GraphPortResourcesReference : Node
{
    public void clear_icons(GraphNode node)
    {
        node.SetSlotCustomIconLeft(0, null);
        node.SetSlotCustomIconRight(0, null);
    }

    public bool metadata_cycle(GraphNode node, long leftId, long rightId)
    {
        using var leftValue = node.GetSlotMetadataLeft(0);
        using var left = leftValue.AsGodotDictionary();
        using var leftAssetValue = left["asset"];
        using var repeatValue = left["repeat"];
        using var rightAssetValue = node.GetSlotMetadataRight(0);
        using var weights = left["weights"];
        var leftAsset = leftAssetValue.AsGodotObject();
        var rightAsset = rightAssetValue.AsGodotObject();
        node.SetSlotMetadataLeft(0, default);
        node.SetSlotMetadataRight(0, default);
        using var emptyLeft = node.GetSlotMetadataLeft(0);
        using var emptyRight = node.GetSlotMetadataRight(0);
        return leftAsset != null && rightAsset != null && leftAsset == repeatValue.AsGodotObject()
            && leftAsset.GetInstanceId() == (ulong)leftId && rightAsset.GetInstanceId() == (ulong)rightId
            && weights.VariantType == Variant.Type.PackedFloat32Array
            && System.MemoryExtensions.SequenceEqual<float>(weights.AsFloat32Array(), new[] { 0.5f, 2f })
            && emptyLeft.VariantType == Variant.Type.Nil && emptyRight.VariantType == Variant.Type.Nil;
    }

    public void settle_managed_references()
    {
        System.GC.Collect();
        System.GC.WaitForPendingFinalizers();
    }
}
