using Godot;

public partial class PackedMorphTransferReference : Node
{
    public bool transfer(ArrayMesh source, ArrayMesh target)
    {
        using var importer = ImporterMesh.FromMesh(source);
        var shapes = source.SurfaceGetBlendShapeArrays(0);
        var serverShapes = RenderingServer.MeshSurfaceGetBlendShapeArrays(source.GetRid(), 0);
        using var firstImport = importer.GetSurfaceBlendShapeArrays(0, 0);
        using var secondImport = importer.GetSurfaceBlendShapeArrays(0, 1);
        using var vertices = source.SurfaceGetArrays(0);
        var flags = source.SurfaceGetFormat(0);
        using var first = shapes[0];
        using var second = shapes[1];
        using var firstServer = serverShapes[0];
        using var secondServer = serverShapes[1];
        if (shapes.Count != 2 || serverShapes.Count != 2 || !Same(first, firstImport) ||
            !Same(second, secondImport) || !Same(first, firstServer) || !Same(second, secondServer))
            return false;
        target.AddBlendShape(source.GetBlendShapeName(0));
        target.AddBlendShape(source.GetBlendShapeName(1));
        importer.Clear();
        source.ClearSurfaces();
        target.AddSurfaceFromArrays(Mesh.PrimitiveType.Triangles, vertices, blendShapes: shapes, flags: flags);
        var copied = target.SurfaceGetBlendShapeArrays(0);
        using var copiedFirst = copied[0];
        using var copiedSecond = copied[1];
        return copied.Count == 2 && Same(first, copiedFirst) && Same(second, copiedSecond);
    }

    private static bool Same(Godot.Collections.Array first, Godot.Collections.Array second)
    {
        if (first.Count != (int)Mesh.ArrayType.Max || second.Count != first.Count)
            return false;
        for (int i = 0; i < first.Count; i++)
        {
            using var a = first[i];
            using var b = second[i];
            if (a.VariantType != b.VariantType)
                return false;
            switch (a.VariantType)
            {
                case Variant.Type.Nil:
                    break;
                case Variant.Type.PackedVector3Array:
                    if (!System.MemoryExtensions.SequenceEqual<Vector3>(a.AsVector3Array(), b.AsVector3Array()))
                        return false;
                    break;
                case Variant.Type.PackedFloat32Array:
                    if (!System.MemoryExtensions.SequenceEqual<float>(a.AsFloat32Array(), b.AsFloat32Array()))
                        return false;
                    break;
                default:
                    return false;
            }
        }
        using var positions = first[(int)Mesh.ArrayType.Vertex];
        using var normals = first[(int)Mesh.ArrayType.Normal];
        using var tangents = first[(int)Mesh.ArrayType.Tangent];
        return positions.VariantType == Variant.Type.PackedVector3Array && normals.VariantType == Variant.Type.PackedVector3Array
            && tangents.VariantType == Variant.Type.PackedFloat32Array;
    }

    public void settle_managed_references()
    {
        System.GC.Collect();
        System.GC.WaitForPendingFinalizers();
    }
}
