using Godot;
using System;
using System.Linq;

public partial class PhysicsContactSnapshotsReference : Resource
{
    private readonly record struct Hit(long Id, long Rid, int Shape);
    private readonly record struct Pair<T>(T Queried, T Colliding);
    private readonly record struct Rest<T>(Hit Collider, T Point, T Normal, T Velocity);

    private Hit[] _firstPoint2D = Array.Empty<Hit>();
    private Pair<Vector2>[] _firstPairs2D = Array.Empty<Pair<Vector2>>();
    private Rest<Vector2>? _firstRest2D;

    public Variant point_2d(PhysicsDirectSpaceState2D space, PhysicsPointQueryParameters2D parameters,
        PhysicsIntersectPointResult2D result, bool remember)
    {
        if (!parameters.Position.IsFinite() || result.MaxIntersections <= 0)
            return default;
        var hits = space.IntersectPointInto(parameters, result)
            ? Enumerable.Range(0, result.GetIntersectionCount()).Select(i =>
                new Hit((long)result.GetColliderId(i), (long)result.GetColliderRid(i).Id, result.GetColliderShape(i))).ToArray()
            : Array.Empty<Hit>();
        if (remember)
            _firstPoint2D = hits;
        return HitValues(hits);
    }

    public Variant pairs_2d(PhysicsDirectSpaceState2D space, PhysicsShapeQueryParameters2D parameters,
        PhysicsCollideShapeResult2D result, bool remember)
    {
        if (!ValidShape(parameters) || result.MaxCollisions <= 0)
            return default;
        var pairs = space.CollideShapeInto(parameters, result)
            ? Enumerable.Range(0, result.GetCollisionCount()).Select(i => new Pair<Vector2>(
                result.GetPointOnQueriedShape(i), result.GetPointOnCollidingShape(i))).ToArray()
            : Array.Empty<Pair<Vector2>>();
        if (remember)
            _firstPairs2D = pairs;
        return PairValues(pairs);
    }

    public Variant rest_2d(PhysicsDirectSpaceState2D space, PhysicsShapeQueryParameters2D parameters,
        PhysicsGetRestInfoResult2D result, bool remember)
    {
        if (!ValidShape(parameters) || !space.GetRestInfoInto(parameters, result))
            return default;
        var rest = new Rest<Vector2>(new Hit((long)result.ColliderId, (long)result.ColliderRid.Id, result.ColliderShape),
            result.Point, result.Normal, result.ColliderVelocity);
        if (remember)
            _firstRest2D = rest;
        return HitValues(new[] { rest.Collider });
    }

    public long[] old_point_2d() => HitValues(_firstPoint2D);
    public double[] old_pairs_2d() => PairValues(_firstPairs2D);
    public long[] old_rest_2d() => _firstRest2D is Rest<Vector2> rest ? HitValues(new[] { rest.Collider }) : Array.Empty<long>();
    public double[] old_geometry_2d() => _firstRest2D is Rest<Vector2> rest
        ? CoordinateValues(rest.Point).Concat(CoordinateValues(rest.Normal)).Concat(CoordinateValues(rest.Velocity)).ToArray()
        : Array.Empty<double>();

    private static bool ValidShape(PhysicsShapeQueryParameters2D parameters) =>
        parameters.ShapeRid.IsValid && double.IsFinite(parameters.Margin) && parameters.Motion.IsFinite() &&
        parameters.Transform.X.IsFinite() && parameters.Transform.Y.IsFinite() &&
        parameters.Transform.Origin.IsFinite();

    private static double[] PairValues(Pair<Vector2>[] pairs) => pairs.SelectMany(pair =>
        CoordinateValues(pair.Queried).Concat(CoordinateValues(pair.Colliding))).ToArray();

    private static double[] CoordinateValues(Vector2 value) => new double[] { value.X, value.Y };

    private Hit[] _firstPoint3D = Array.Empty<Hit>();
    private Pair<Vector3>[] _firstPairs3D = Array.Empty<Pair<Vector3>>();
    private Rest<Vector3>? _firstRest3D;

    public Variant point_3d(PhysicsDirectSpaceState3D space, PhysicsPointQueryParameters3D parameters,
        PhysicsIntersectPointResult3D result, bool remember)
    {
        if (!parameters.Position.IsFinite() || result.MaxIntersections <= 0)
            return default;
        var hits = space.IntersectPointInto(parameters, result)
            ? Enumerable.Range(0, result.GetIntersectionCount()).Select(i =>
                new Hit((long)result.GetColliderId(i), (long)result.GetColliderRid(i).Id, result.GetColliderShape(i))).ToArray()
            : Array.Empty<Hit>();
        if (remember)
            _firstPoint3D = hits;
        return HitValues(hits);
    }

    public Variant pairs_3d(PhysicsDirectSpaceState3D space, PhysicsShapeQueryParameters3D parameters,
        PhysicsCollideShapeResult3D result, bool remember)
    {
        if (!ValidShape(parameters) || result.MaxCollisions <= 0)
            return default;
        var pairs = space.CollideShapeInto(parameters, result)
            ? Enumerable.Range(0, result.GetCollisionCount()).Select(i => new Pair<Vector3>(
                result.GetPointOnQueriedShape(i), result.GetPointOnCollidingShape(i))).ToArray()
            : Array.Empty<Pair<Vector3>>();
        if (remember)
            _firstPairs3D = pairs;
        return PairValues(pairs);
    }

    public Variant rest_3d(PhysicsDirectSpaceState3D space, PhysicsShapeQueryParameters3D parameters,
        PhysicsGetRestInfoResult3D result, bool remember)
    {
        if (!ValidShape(parameters) || !space.GetRestInfoInto(parameters, result))
            return default;
        var rest = new Rest<Vector3>(new Hit((long)result.ColliderId, (long)result.ColliderRid.Id, result.ColliderShape),
            result.Point, result.Normal, result.ColliderVelocity);
        if (remember)
            _firstRest3D = rest;
        return HitValues(new[] { rest.Collider });
    }

    public long[] old_point_3d() => HitValues(_firstPoint3D);
    public double[] old_pairs_3d() => PairValues(_firstPairs3D);
    public long[] old_rest_3d() => _firstRest3D is Rest<Vector3> rest ? HitValues(new[] { rest.Collider }) : Array.Empty<long>();
    public double[] old_geometry_3d() => _firstRest3D is Rest<Vector3> rest
        ? CoordinateValues(rest.Point).Concat(CoordinateValues(rest.Normal)).Concat(CoordinateValues(rest.Velocity)).ToArray()
        : Array.Empty<double>();

    private static bool ValidShape(PhysicsShapeQueryParameters3D parameters) =>
        parameters.ShapeRid.IsValid && double.IsFinite(parameters.Margin) && parameters.Motion.IsFinite() &&
        parameters.Transform.Basis.X.IsFinite() && parameters.Transform.Basis.Y.IsFinite() && parameters.Transform.Basis.Z.IsFinite() &&
        parameters.Transform.Origin.IsFinite();

    private static double[] PairValues(Pair<Vector3>[] pairs) => pairs.SelectMany(pair =>
        CoordinateValues(pair.Queried).Concat(CoordinateValues(pair.Colliding))).ToArray();

    private static double[] CoordinateValues(Vector3 value) => new double[] { value.X, value.Y, value.Z };
    public long live_count() => _firstPoint2D.Concat(_firstPoint3D)
        .Concat(new[] { _firstRest2D?.Collider, _firstRest3D?.Collider }.OfType<Hit>())
        .Count(hit => GodotObject.IsInstanceIdValid((ulong)hit.Id));

    private static long[] HitValues(Hit[] hits) => hits.OrderBy(hit => hit.Id)
        .SelectMany(hit => new[] { hit.Id, hit.Rid, hit.Shape }).ToArray();
}
