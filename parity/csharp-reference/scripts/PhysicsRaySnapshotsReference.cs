using Godot;

public partial class PhysicsRaySnapshotsReference : Resource
{
    private readonly record struct Hit2D(Vector2 Position, Vector2 Normal, long Id, long Rid, long Shape);
    private readonly record struct Hit3D(Vector3 Position, Vector3 Normal, long Id, long Rid, long Shape, long Face);

    private Hit2D? _first2D;
    private Hit3D? _first3D;

    public Variant ray_2d(PhysicsDirectSpaceState2D space, PhysicsRayQueryParameters2D parameters,
        PhysicsIntersectRayResult2D result, bool remember)
    {
        if (!parameters.From.IsFinite() || !parameters.To.IsFinite() || parameters.From == parameters.To ||
            !space.IntersectRayInto(parameters, result))
            return default;
        var hit = new Hit2D(result.GetPosition(), result.GetNormal(), unchecked((long)result.GetColliderId()),
            (long)result.GetColliderRid().Id, result.GetColliderShape());
        if (remember)
            _first2D = hit;
        return Pack(hit);
    }

    public Variant ray_3d(PhysicsDirectSpaceState3D space, PhysicsRayQueryParameters3D parameters,
        PhysicsIntersectRayResult3D result, bool remember)
    {
        if (!parameters.From.IsFinite() || !parameters.To.IsFinite() || parameters.From == parameters.To ||
            !space.IntersectRayInto(parameters, result))
            return default;
        var hit = new Hit3D(result.GetPosition(), result.GetNormal(), unchecked((long)result.GetColliderId()),
            (long)result.GetColliderRid().Id, result.GetColliderShape(), result.GetColliderFaceIndex());
        if (remember)
            _first3D = hit;
        return Pack(hit);
    }

    public long[] old_2d() => _first2D is Hit2D hit ? Pack(hit) : System.Array.Empty<long>();
    public long[] old_3d() => _first3D is Hit3D hit ? Pack(hit) : System.Array.Empty<long>();
    public Vector2 position_2d() => _first2D?.Position ?? default;
    public Vector2 normal_2d() => _first2D?.Normal ?? default;
    public Vector3 position_3d() => _first3D?.Position ?? default;
    public Vector3 normal_3d() => _first3D?.Normal ?? default;
    public long live_count() =>
        (_first2D is Hit2D hit2 && GodotObject.IsInstanceIdValid((ulong)hit2.Id) ? 1 : 0) +
        (_first3D is Hit3D hit3 && GodotObject.IsInstanceIdValid((ulong)hit3.Id) ? 1 : 0);

    private static long[] Pack(Hit2D hit) => new[] { hit.Id, hit.Rid, hit.Shape };
    private static long[] Pack(Hit3D hit) => new[] { hit.Id, hit.Rid, hit.Shape, hit.Face };
}
