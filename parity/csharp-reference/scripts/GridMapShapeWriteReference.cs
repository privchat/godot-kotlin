using Godot;
using Godot.Collections;

public partial class GridMapShapeWriteReference : Node
{
    public bool put_two(MeshLibrary library, long id, Shape3D first, Transform3D firstTransform,
        Shape3D second, Transform3D secondTransform)
    {
        using var firstValue = Variant.From(first);
        using var firstPlacement = Variant.From(firstTransform);
        using var secondValue = Variant.From(second);
        using var secondPlacement = Variant.From(secondTransform);
        using var shapes = new Array { firstValue, firstPlacement, secondValue, secondPlacement };
        library.SetItemShapes((int)id, shapes);
        return true;
    }

    public bool put_one(MeshLibrary library, long id, Shape3D shape, Transform3D transform)
    {
        using var shapeValue = Variant.From(shape);
        using var placement = Variant.From(transform);
        using var shapes = new Array { shapeValue, placement };
        library.SetItemShapes((int)id, shapes);
        return true;
    }

    public bool clear_item(MeshLibrary library, long id)
    {
        using var shapes = new Array();
        library.SetItemShapes((int)id, shapes);
        return true;
    }

    public void settle_managed_references()
    {
        System.GC.Collect();
        System.GC.WaitForPendingFinalizers();
    }
}
