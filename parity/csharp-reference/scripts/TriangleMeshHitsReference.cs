using Godot;

public partial class TriangleMeshHitsReference : Node
{
    private (Vector3 Position, Vector3 Normal, int FaceIndex)? _first;
    private (Vector3 Position, Vector3 Normal, int FaceIndex)? _second;

    private static (Vector3 Position, Vector3 Normal, int FaceIndex)? ReadHit(Godot.Collections.Dictionary result)
    {
        if (!result.TryGetValue("position", out var position) || position.VariantType != Variant.Type.Vector3 ||
            !result.TryGetValue("normal", out var normal) || normal.VariantType != Variant.Type.Vector3 ||
            !result.TryGetValue("face_index", out var face) || face.VariantType != Variant.Type.Int)
            return null;
        return (position.AsVector3(), normal.AsVector3(), face.AsInt32());
    }

    public bool read_hits(TriangleMesh mesh)
    {
        using var ray = mesh.IntersectRay(new Vector3(.25f, .25f, 3), new Vector3(0, 0, -1));
        using var segment = mesh.IntersectSegment(new Vector3(4.25f, .25f, 3), new Vector3(4.25f, .25f, -1));
        _first = ReadHit(ray);
        _second = ReadHit(segment);
        return original_hits();
    }

    public bool original_hits() =>
        _first == (new Vector3(.25f, .25f, 0), new Vector3(0, 0, 1), 0) &&
        _second == (new Vector3(4.25f, .25f, 0), new Vector3(0, 0, 1), 1);

    public bool miss(TriangleMesh mesh)
    {
        using var ray = mesh.IntersectRay(new Vector3(.25f, .25f, 3), new Vector3(0, 0, -1));
        using var segment = mesh.IntersectSegment(new Vector3(4.25f, .25f, 3), new Vector3(4.25f, .25f, -1));
        return ReadHit(ray) == null && ReadHit(segment) == null;
    }
}
