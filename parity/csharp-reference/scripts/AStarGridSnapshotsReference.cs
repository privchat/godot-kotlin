using Godot;
using System.Collections.Generic;

public partial class AStarGridSnapshotsReference : Resource
{
    private const int MaxSnapshotPoints = 4096;
    private readonly record struct Point(Vector2I Id, Vector2 Position, bool Solid, double Weight);
    private List<Point> _points = new();

    private static bool End(Rect2I region, out Vector2I end)
    {
        var x = (long)region.Position.X + region.Size.X;
        var y = (long)region.Position.Y + region.Size.Y;
        end = default;
        if (region.Size.X < 0 || region.Size.Y < 0 || x > int.MaxValue || y > int.MaxValue)
            return false;
        end = new Vector2I((int)x, (int)y);
        return true;
    }

    private static List<Point> Read(AStarGrid2D grid, Rect2I selection, out bool budgetRefused)
    {
        budgetRefused = false;
        if (!End(selection, out var end) || grid.IsDirty())
            return null;
        var region = grid.Region;
        if (!End(region, out var gridEnd))
            return null;
        var origin = new Vector2I(System.Math.Max(selection.Position.X, region.Position.X),
            System.Math.Max(selection.Position.Y, region.Position.Y));
        var right = System.Math.Min(end.X, gridEnd.X);
        var bottom = System.Math.Min(end.Y, gridEnd.Y);
        if (right <= origin.X || bottom <= origin.Y)
            return new();
        var clipped = new Rect2I(origin, new Vector2I(right - origin.X, bottom - origin.Y));
        var width = clipped.Size.X;
        var count = (long)width * clipped.Size.Y;
        if (count > MaxSnapshotPoints)
        {
            budgetRefused = true;
            return null;
        }
        var records = grid.GetPointDataInRegion(clipped);
        if (records.Count != count)
            return null;
        var points = new List<Point>(records.Count);
        foreach (var row in records)
        {
            if (row.Count != 4 || row["id"].VariantType != Variant.Type.Vector2I ||
                row["position"].VariantType != Variant.Type.Vector2 || row["solid"].VariantType != Variant.Type.Bool ||
                row["weight_scale"].VariantType != Variant.Type.Float)
                return null;
            var id = row["id"].AsVector2I();
            var position = row["position"].AsVector2();
            var weight = row["weight_scale"].AsDouble();
            var expected = origin + new Vector2I(points.Count % width, points.Count / width);
            if (id != expected || !float.IsFinite(position.X) || !float.IsFinite(position.Y) ||
                !double.IsFinite(weight) || weight < 0.0)
                return null;
            points.Add(new Point(id, position, row["solid"].AsBool(), weight));
        }
        return points;
    }

    public bool capture_grid(AStarGrid2D grid, Rect2I selection)
    {
        var captured = Read(grid, selection, out _);
        if (captured == null)
            return false;
        _points = captured;
        return true;
    }

    public long query_count(AStarGrid2D grid, Rect2I selection) => Read(grid, selection, out _)?.Count ?? -1;

    public bool budget_refused(AStarGrid2D grid, Rect2I selection)
    {
        Read(grid, selection, out var budgetRefused);
        return budgetRefused;
    }

    public Godot.Collections.Array<string> point_rows()
    {
        var values = new Godot.Collections.Array<string>();
        foreach (var point in _points)
        {
            values.Add($"{point.Id.X},{point.Id.Y}:{(long)(point.Position.X * 2)},{(long)(point.Position.Y * 2)}:" +
                $"{(point.Solid ? 1 : 0)}:{(long)(point.Weight * 2)}");
        }
        return values;
    }

    public bool apply_grid(AStarGrid2D grid)
    {
        if (grid.IsDirty())
            return false;
        foreach (var point in _points)
            if (!grid.IsInBoundsv(point.Id) || grid.GetPointPosition(point.Id) != point.Position)
                return false;
        foreach (var point in _points)
        {
            grid.SetPointSolid(point.Id, point.Solid);
            grid.SetPointWeightScale(point.Id, (float)point.Weight);
        }
        return true;
    }

    public bool legacy_grid_rows(AStarGrid2D grid, Rect2I selection)
    {
        var values = grid.GetPointDataInRegion(selection);
        foreach (var row in values)
            if (row["id"].VariantType != Variant.Type.Vector2I || row["position"].VariantType != Variant.Type.Vector2 ||
                row["solid"].VariantType != Variant.Type.Bool || row["weight_scale"].VariantType != Variant.Type.Float)
                return false;
        return values.Count != 0;
    }
}
