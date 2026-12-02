using Godot;
using System;
using System.Collections.Generic;

public partial class ShapeCastSnapshotsReference : Resource
{
    private readonly record struct Hit<T>(T Point, T Normal, T Velocity, long Id, Rid Rid, long Shape);
    private sealed record Snapshot<T>(double Safe, double Unsafe, List<Hit<T>> Contacts);
    private Snapshot<Vector2> _hit2;
    private Snapshot<Vector3> _hit3;

    private static bool MainThread() => OS.GetThreadCallerId() == OS.GetMainThreadId();

    private static Snapshot<T> Read<T>(Godot.Collections.Array cells, int count, bool hit, double safe, double upper,
        Variant.Type vectorType, Func<Variant, T> readVector, Func<T, bool> finite)
    {
        if (count < 0 || count > 256 || cells.Count != count || hit != (count != 0) ||
            !(safe >= 0 && safe <= upper && upper <= 1))
            return null;
        var contacts = new List<Hit<T>>(count);
        foreach (var item in cells)
        {
            if (item.VariantType != Variant.Type.Dictionary)
                return null;
            var record = item.AsGodotDictionary();
            if (record.Count != 7 || record["point"].VariantType != vectorType ||
                record["normal"].VariantType != vectorType || record["linear_velocity"].VariantType != vectorType ||
                record["rid"].VariantType != Variant.Type.Rid || record["collider_id"].VariantType != Variant.Type.Int ||
                record["shape"].VariantType != Variant.Type.Int ||
                record["collider"].VariantType is not (Variant.Type.Nil or Variant.Type.Object))
                return null;
            var point = readVector(record["point"]);
            var normal = readVector(record["normal"]);
            var velocity = readVector(record["linear_velocity"]);
            var rid = record["rid"].AsRid();
            var colliderId = record["collider_id"].AsInt64();
            var shape = record["shape"].AsInt64();
            if (!finite(point) || !finite(normal) || !finite(velocity) || !rid.IsValid || shape is < 0 or > int.MaxValue)
                return null;
            var collider = record["collider"].AsGodotObject();
            if (collider != null && (long)collider.GetInstanceId() != colliderId)
                return null;
            contacts.Add(new Hit<T>(point, normal, velocity, colliderId, rid, shape));
        }
        return new Snapshot<T>(safe, upper, contacts);
    }

    private static bool Valid(int capacity, float margin) => capacity is >= 1 and <= 256 && margin >= 0 && float.IsFinite(margin);

    private static Snapshot<Vector2> Read2(ShapeCast2D cast) =>
        Read(cast.GetCollisionResult(), cast.GetCollisionCount(), cast.IsColliding(), cast.GetClosestCollisionSafeFraction(),
            cast.GetClosestCollisionUnsafeFraction(), Variant.Type.Vector2, value => value.AsVector2(), value => value.IsFinite());

    private static Snapshot<Vector3> Read3(ShapeCast3D cast) =>
        Read(cast.GetCollisionResult(), cast.GetCollisionCount(), cast.IsColliding(), cast.GetClosestCollisionSafeFraction(),
            cast.GetClosestCollisionUnsafeFraction(), Variant.Type.Vector3, value => value.AsVector3(), value => value.IsFinite());

    public bool scan2(long id, bool refresh)
    {
        if (!MainThread() || InstanceFromId((ulong)id) is not ShapeCast2D cast || !IsInstanceValid(cast))
            return false;
        if (refresh)
        {
            if (!cast.IsInsideTree() || !Valid(cast.MaxResults, cast.Margin) || cast.Shape is not Shape2D shape ||
                !shape.GetRid().IsValid || !float.IsFinite(cast.GlobalTransform.Determinant()) ||
                cast.GlobalTransform.Determinant() == 0 || !(cast.GlobalTransform * cast.TargetPosition).IsFinite())
                return false;
            cast.ForceShapecastUpdate();
        }
        var result = Read2(cast);
        if (result == null)
            return false;
        _hit2 = result;
        return true;
    }

    public bool scan3(long id, bool refresh)
    {
        if (!MainThread() || InstanceFromId((ulong)id) is not ShapeCast3D cast || !IsInstanceValid(cast))
            return false;
        if (refresh)
        {
            if (!cast.IsInsideTree() || !Valid(cast.MaxResults, cast.Margin) || cast.Shape is not Shape3D shape ||
                !shape.GetRid().IsValid || !float.IsFinite(cast.GlobalTransform.Basis.Determinant()) ||
                cast.GlobalTransform.Basis.Determinant() == 0 || !(cast.GlobalTransform * cast.TargetPosition).IsFinite())
                return false;
            cast.ForceShapecastUpdate();
        }
        var result = Read3(cast);
        if (result == null)
            return false;
        _hit3 = result;
        return true;
    }

    private static Godot.Collections.Array<long> Measure<T>(Snapshot<T> snapshot)
    {
        var trace = new Godot.Collections.Array<long>();
        if (snapshot != null)
            foreach (var hit in snapshot.Contacts)
            {
                trace.Add(hit.Id);
                trace.Add((long)hit.Rid.Id);
                trace.Add(hit.Shape);
                trace.Add(IsInstanceIdValid((ulong)hit.Id) ? 1L : 0L);
            }
        return trace;
    }

    public Godot.Collections.Array<long> measure(long dimensions) => dimensions == 2 ? Measure(_hit2) : Measure(_hit3);
    public Vector2 motion(long dimensions) => dimensions == 2
        ? new Vector2((float)(_hit2?.Safe ?? -1), (float)(_hit2?.Unsafe ?? -1))
        : new Vector2((float)(_hit3?.Safe ?? -1), (float)(_hit3?.Unsafe ?? -1));

    private static bool Match<T>(Snapshot<T> old, Snapshot<T> current)
    {
        if (old == null || current == null || old.Contacts.Count != current.Contacts.Count)
            return false;
        for (var i = 0; i < old.Contacts.Count; i++)
            if (old.Contacts[i] != current.Contacts[i])
                return false;
        return true;
    }

    public bool match2(long id) => Match(_hit2, Read2((ShapeCast2D)InstanceFromId((ulong)id)));
    public bool match3(long id) => Match(_hit3, Read3((ShapeCast3D)InstanceFromId((ulong)id)));
}
