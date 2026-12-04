using Godot;

public partial class PhysicsShapeDataReference : Node
{
    public bool transfer(Rid source2d, Rid target2d, Rid source3d, Rid target3d)
    {
        using var polygon = PhysicsServer2D.ShapeGetData(source2d);
        using var terrain = PhysicsServer3D.ShapeGetData(source3d);
        using var fields = terrain.AsGodotDictionary();
        using var heights = fields["heights"];
        using var width = fields["width"];
        using var depth = fields["depth"];
        if (polygon.VariantType != Variant.Type.PackedVector2Array || polygon.AsVector2Array().Length != 4 ||
            heights.VariantType != Variant.Type.PackedFloat32Array || heights.AsFloat32Array().Length != 9 ||
            width.AsInt32() != 3 || depth.AsInt32() != 3)
            return false;
        PhysicsServer2D.ShapeSetData(target2d, polygon);
        PhysicsServer3D.ShapeSetData(target3d, terrain);
        using var polygonCopy = PhysicsServer2D.ShapeGetData(target2d);
        using var terrainCopy = PhysicsServer3D.ShapeGetData(target3d);
        using var copyFields = terrainCopy.AsGodotDictionary();
        using var copyHeights = copyFields["heights"];
        return polygonCopy.VariantType == Variant.Type.PackedVector2Array &&
            copyHeights.VariantType == Variant.Type.PackedFloat32Array &&
            System.MemoryExtensions.SequenceEqual<Vector2>(polygon.AsVector2Array(), polygonCopy.AsVector2Array()) &&
            System.MemoryExtensions.SequenceEqual<float>(heights.AsFloat32Array(), copyHeights.AsFloat32Array());
    }
}
