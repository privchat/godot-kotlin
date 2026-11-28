using System.Collections.Generic;
using System.Linq;
using Godot;

public partial class PhysicsShapeSnapshotsReference : Resource
{
    private readonly record struct Hit(long Id, long Rid, long Shape);

    private List<Hit> _first2D = new();
    private List<Hit> _first3D = new();

    public Variant shape_2d(PhysicsDirectSpaceState2D space, PhysicsShapeQueryParameters2D parameters,
        PhysicsIntersectShapeResult2D result, bool remember)
    {
        if (!parameters.ShapeRid.IsValid)
            return default;
        var hits = new List<Hit>();
        if (space.IntersectShapeInto(parameters, result))
            for (var i = 0; i < result.GetIntersectionCount(); i++)
                hits.Add(new Hit(unchecked((long)result.GetColliderId(i)), (long)result.GetColliderRid(i).Id,
                    result.GetColliderShape(i)));
        if (remember)
            _first2D = hits;
        return Pack(hits);
    }

    public Variant shape_3d(PhysicsDirectSpaceState3D space, PhysicsShapeQueryParameters3D parameters,
        PhysicsIntersectShapeResult3D result, bool remember)
    {
        if (!parameters.ShapeRid.IsValid)
            return default;
        var hits = new List<Hit>();
        if (space.IntersectShapeInto(parameters, result))
            for (var i = 0; i < result.GetIntersectionCount(); i++)
                hits.Add(new Hit(unchecked((long)result.GetColliderId(i)), (long)result.GetColliderRid(i).Id,
                    result.GetColliderShape(i)));
        if (remember)
            _first3D = hits;
        return Pack(hits);
    }

    public long[] old_2d() => Pack(_first2D);
    public long[] old_3d() => Pack(_first3D);
    public long live_count() => _first2D.Concat(_first3D).Count(hit => GodotObject.IsInstanceIdValid((ulong)hit.Id));

    private static long[] Pack(List<Hit> hits) =>
        hits.OrderBy(hit => hit.Id).SelectMany(hit => new[] { hit.Id, hit.Rid, hit.Shape }).ToArray();
}
