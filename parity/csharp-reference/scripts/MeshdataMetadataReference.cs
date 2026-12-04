using Godot;

public partial class MeshdataMetadataReference : Node
{
    public bool edit(MeshDataTool tool, ArrayMesh mesh, long vertexId, long edgeId, long faceId)
    {
        using var vertexValue = tool.GetVertexMeta(0);
        using var vertex = vertexValue.AsGodotDictionary();
        using var edgeValue = tool.GetEdgeMeta(0);
        using var faceValue = tool.GetFaceMeta(0);
        using var face = faceValue.AsGodotArray();
        using var vertexAssetValue = vertex["asset"];
        using var duplicateValue = vertex["repeat"];
        using var faceAssetValue = face[0];
        using var offsets = vertex["offsets"];
        using var indices = face[1];
        using var empty = face[2];
        using var vertexAsset = vertexAssetValue.AsGodotObject();
        using var edgeAsset = edgeValue.AsGodotObject();
        using var faceAsset = faceAssetValue.AsGodotObject();

        tool.SetVertex(0, new Vector3(-1, 0, 0));
        bool committed = tool.CommitToSurface(mesh) == Error.Ok;
        tool.Clear();
        return committed && tool.GetVertexCount() == 0 && vertexAsset != null &&
            edgeAsset != null && faceAsset != null && vertexAsset == duplicateValue.AsGodotObject()
            && vertexAsset.GetInstanceId() == (ulong)vertexId && edgeAsset.GetInstanceId() == (ulong)edgeId
            && faceAsset.GetInstanceId() == (ulong)faceId && offsets.VariantType == Variant.Type.PackedVector3Array
            && System.MemoryExtensions.SequenceEqual<Vector3>(offsets.AsVector3Array(), new[] { new Vector3(2, 3, 4) })
            && indices.VariantType == Variant.Type.PackedInt32Array
            && System.MemoryExtensions.SequenceEqual<int>(indices.AsInt32Array(), new[] { 0, 1, 2 })
            && empty.VariantType == Variant.Type.Nil;
    }

    public void settle_managed_references()
    {
        System.GC.Collect();
        System.GC.WaitForPendingFinalizers();
    }
}
