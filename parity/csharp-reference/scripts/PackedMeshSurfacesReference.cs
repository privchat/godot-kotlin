using Godot;

public partial class PackedMeshSurfacesReference : Node
{
    public bool write_packed_integers(StreamPeerBuffer stream, NavigationMesh navigation, GltfState gltf)
    {
        byte[] bytes = { 0, 127, 128, 255 };
        var written = stream.PutData(bytes) == Error.Ok;
        navigation.AddPolygon(new int[] { int.MinValue, 0, int.MaxValue });
        gltf.Buffers = new Godot.Collections.Array<byte[]> { System.Array.Empty<byte>(), bytes };
        return written;
    }

    public bool transfer(SurfaceTool tool, SurfaceTool replay, ImporterMesh importer, ArrayMesh target, long flags)
    {
        using var first = tool.CommitToArrays();
        tool.Clear();
        replay.CreateFromArrays(first);
        using var replayed = replay.CommitToArrays();
        replay.Clear();
        importer.AddSurface(Mesh.PrimitiveType.Triangles, replayed, name: "float-custom", flags: (ulong)flags);
        using var stored = importer.GetSurfaceArrays(0);
        using var baked = importer.GetMesh();
        if (baked == null || baked.GetSurfaceCount() != 1)
            return false;
        using var copied = baked.SurfaceGetArrays(0);
        var copiedFlags = baked.SurfaceGetFormat(0);
        importer.Clear();
        baked.ClearSurfaces();
        target.AddSurfaceFromArrays(Mesh.PrimitiveType.Triangles, copied, flags: copiedFlags);
        return CustomMatches(first) && CustomMatches(replayed) && CustomMatches(stored) && CustomMatches(copied);
    }

    public void settle_managed_references()
    {
        System.GC.Collect();
        System.GC.WaitForPendingFinalizers();
    }

    private static bool CustomMatches(Godot.Collections.Array slots)
    {
        using var custom = slots[(int)Mesh.ArrayType.Custom0];
        if (custom.VariantType != Variant.Type.PackedFloat32Array)
            return false;
        return System.MemoryExtensions.SequenceEqual<float>(custom.AsFloat32Array(), new[] { 0.25f, 0.5f, 1.5f, 2f, -0.5f, 4f });
    }
}
