using Godot;
using Godot.Collections;

public partial class NamedPaths2DReference : Resource
{
    private Dictionary<string, Vector2[]> _paths = new();

    [Export]
    public Dictionary<string, Vector2[]> namedPaths
    {
        get => CopyPaths(_paths);
        set => _paths = CopyPaths(value);
    }

    public Dictionary<string, Vector2[]> echo_paths(Dictionary<string, Vector2[]> input) => CopyPaths(input);

    public bool apply_path(Curve2D target, string name)
    {
        if (!_paths.TryGetValue(name, out var path))
            return false;
        target.ClearPoints();
        foreach (var point in path)
            target.AddPoint(point);
        return true;
    }

    public long edit_geometry(Curve scalar, Curve2D path2d, Curve3D path3d, Line2D line, Polygon2D polygon)
    {
        scalar.AddPoint(Vector2.Zero);
        scalar.SetPointValue(0, 0.75f);
        scalar.BakeResolution = 32;
        path2d.AddPoint(Vector2.Zero);
        path2d.AddPoint(new Vector2(3, 4));
        path2d.SetPointPosition(1, new Vector2(6, 8));
        path3d.AddPoint(Vector3.Zero);
        path3d.SetPointPosition(0, new Vector3(1, 2, 3));
        line.AddPoint(Vector2.Zero);
        line.AddPoint(Vector2.One);
        line.RoundPrecision = 6;
        polygon.InternalVertexCount = 1;
        long result = 0;
        if (scalar.PointCount == 1 && scalar.GetPointPosition(0).Y == 0.75f && scalar.BakeResolution == 32) result += 1;
        if (path2d.PointCount == 2 && path2d.GetPointPosition(1) == new Vector2(6, 8)) result += 2;
        if (path3d.PointCount == 1 && path3d.GetPointPosition(0) == new Vector3(1, 2, 3)) result += 4;
        if (line.GetPointCount() == 2 && line.GetPointPosition(1) == Vector2.One && line.RoundPrecision == 6) result += 8;
        if (polygon.InternalVertexCount == 1 && polygon.Polygon.Length == 4) result += 16;
        return result;
    }

    private static Dictionary<string, Vector2[]> CopyPaths(Dictionary<string, Vector2[]> input)
    {
        var copy = new Dictionary<string, Vector2[]>();
        foreach (var entry in input)
            copy.Add(entry.Key, (Vector2[])entry.Value.Clone());
        return copy;
    }
}
