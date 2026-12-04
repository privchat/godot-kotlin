using Godot;
using Godot.Collections;

public partial class CsgMeshOwnershipReference : Node
{
    private readonly Array[] _captured = new Array[3];

    public bool capture_first(CsgShape3D shape, CsgShape3D child)
    {
        var first = _captured[0] = shape.GetMeshes();
        var again = _captured[1] = shape.GetMeshes();
        using var childRows = child.GetMeshes();
        if (first.Count != 2 || again.Count != 2 || childRows.Count != 0)
            return false;
        using var firstTransform = first[0];
        using var againTransform = again[0];
        return firstTransform.AsTransform3D() == Transform3D.Identity &&
            againTransform.AsTransform3D() == Transform3D.Identity &&
            MeshAt(first) == MeshAt(again) && MeshAt(first) == shape.BakeStaticMesh();
    }

    public bool capture_rebuilt(CsgShape3D shape)
    {
        var rebuilt = _captured[2] = shape.GetMeshes();
        if (rebuilt.Count != 2)
            return false;
        using var transform = rebuilt[0];
        return transform.AsTransform3D() == Transform3D.Identity && MeshAt(rebuilt) != MeshAt(_captured[1]);
    }

    public bool check_held(long firstId, long nextId)
    {
        var first = MeshAt(_captured[0]);
        var again = MeshAt(_captured[1]);
        var next = MeshAt(_captured[2]);
        return (long)first.GetInstanceId() == firstId && (long)again.GetInstanceId() == firstId &&
            (long)next.GetInstanceId() == nextId && first.GetAabb().Size.X == 4.0f && next.GetAabb().Size.X == 6.0f;
    }

    public void release_slot(long slot)
    {
        _captured[slot]?.Dispose();
        _captured[slot] = null;
    }

    public override void _ExitTree()
    {
        for (var slot = 0; slot < _captured.Length; slot++)
            release_slot(slot);
    }

    private static ArrayMesh MeshAt(Array placement)
    {
        using var value = placement[1];
        return value.As<ArrayMesh>();
    }
}
