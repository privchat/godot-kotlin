using Godot;
using System;
using System.Linq;

public partial class PhysicsBodyMotionSnapshotsReference : Resource
{
    private sealed record Snapshot(double[] Data, long[] Identities);
    private Snapshot? _first2D;

    public Variant query_2d(PhysicsBody2D body, PhysicsTestMotionParameters2D parameters,
        PhysicsTestMotionResult2D result, bool remember)
    {
        if (!body.IsInsideTree() || !double.IsFinite(parameters.Margin) || !parameters.Motion.IsFinite())
            return default;
        var pose = parameters.From;
        if (!pose.X.IsFinite() || !pose.Y.IsFinite() || !pose.Origin.IsFinite())
            return default;
        var rid = body.GetRid();
        if (!rid.IsValid || !PhysicsServer2D.BodyGetSpace(rid).IsValid)
            return default;
        var hit = PhysicsServer2D.BodyTestMotion(rid, parameters, result);
        var slots = Enumerable.Range(0, hit ? 1 : 0);
        var data = Coordinates(result.GetTravel()).Concat(Coordinates(result.GetRemainder())).Concat(new[] {
            hit ? (double)result.GetCollisionSafeFraction() : -1.0, hit ? (double)result.GetCollisionUnsafeFraction() : -1.0,
        }).Concat(slots.SelectMany(index => Coordinates(result.GetCollisionPoint())
            .Concat(Coordinates(result.GetCollisionNormal())).Concat(Coordinates(result.GetColliderVelocity()))
            .Append(result.GetCollisionDepth()))).ToArray();
        var ids = slots.SelectMany(index => new[] {
            (long)result.GetColliderId(), (long)result.GetColliderRid().Id,
            result.GetColliderShape(), result.GetCollisionLocalShape(),
        }).ToArray();
        if (remember)
            _first2D = new Snapshot(data, ids);
        return data;
    }

    public double[] old_data_2d() => _first2D?.Data ?? Array.Empty<double>();
    public long[] old_ids_2d() => _first2D?.Identities ?? Array.Empty<long>();
    private static double[] Coordinates(Vector2 value) => new double[] { value.X, value.Y };

    private Snapshot? _first3D;

    public Variant query_3d(PhysicsBody3D body, PhysicsTestMotionParameters3D parameters,
        PhysicsTestMotionResult3D result, bool remember)
    {
        if (!body.IsInsideTree() || !double.IsFinite(parameters.Margin) || !parameters.Motion.IsFinite() || parameters.MaxCollisions is < 1 or > 32)
            return default;
        var pose = parameters.From;
        if (!pose.Basis.X.IsFinite() || !pose.Basis.Y.IsFinite() || !pose.Basis.Z.IsFinite() || !pose.Origin.IsFinite())
            return default;
        var rid = body.GetRid();
        if (!rid.IsValid || !PhysicsServer3D.BodyGetSpace(rid).IsValid)
            return default;
        var hit = PhysicsServer3D.BodyTestMotion(rid, parameters, result);
        var slots = Enumerable.Range(0, hit ? result.GetCollisionCount() : 0);
        var data = Coordinates(result.GetTravel()).Concat(Coordinates(result.GetRemainder())).Concat(new[] {
            hit ? (double)result.GetCollisionSafeFraction() : -1.0, hit ? (double)result.GetCollisionUnsafeFraction() : -1.0,
        }).Concat(slots.SelectMany(index => Coordinates(result.GetCollisionPoint(index))
            .Concat(Coordinates(result.GetCollisionNormal(index))).Concat(Coordinates(result.GetColliderVelocity(index)))
            .Append(result.GetCollisionDepth(index)))).ToArray();
        var ids = slots.SelectMany(index => new[] {
            (long)result.GetColliderId(index), (long)result.GetColliderRid(index).Id,
            result.GetColliderShape(index), result.GetCollisionLocalShape(index),
        }).ToArray();
        if (remember)
            _first3D = new Snapshot(data, ids);
        return data;
    }

    public double[] old_data_3d() => _first3D?.Data ?? Array.Empty<double>();
    public long[] old_ids_3d() => _first3D?.Identities ?? Array.Empty<long>();
    private static double[] Coordinates(Vector3 value) => new double[] { value.X, value.Y, value.Z };

    public long live_count() => old_ids_2d().Chunk(4).Concat(old_ids_3d().Chunk(4))
        .Count(row => GodotObject.IsInstanceIdValid((ulong)row[0]));
}
