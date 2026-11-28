using Godot;
using Godot.Collections;

public partial class ProjectedObstructionsReference : Resource
{
    public bool replace_pair(NavigationMeshSourceGeometryData2D target, Vector2[] solid, Vector2[] carved)
    {
        if (solid.Length + (long)carved.Length > 4096 || !Valid(solid) || !Valid(carved))
            return false;
        target.SetProjectedObstructions(new Array { Obstruction(solid, false), Obstruction(carved, true) });
        return true;
    }

    public bool clear(NavigationMeshSourceGeometryData2D target)
    {
        target.SetProjectedObstructions(new Array());
        return true;
    }

    public bool matches(NavigationMeshSourceGeometryData2D target, Vector2[] solid, Vector2[] carved)
    {
        var rows = target.GetProjectedObstructions();
        return rows.Count == 2 &&
            Matches(rows[0].AsGodotDictionary(), solid, false) &&
            Matches(rows[1].AsGodotDictionary(), carved, true);
    }

    private static bool Matches(Dictionary row, Vector2[] points, bool carve)
    {
        if (row.Count != 3 || row["version"].AsInt64() != 1 || row["carve"].AsBool() != carve)
            return false;
        var xy = row["vertices"].AsFloat32Array();
        if (xy.Length != points.Length * 2)
            return false;
        for (var i = 0; i < points.Length; i++)
            if (xy[i * 2] != points[i].X || xy[i * 2 + 1] != points[i].Y)
                return false;
        return true;
    }

    private static Dictionary Obstruction(Vector2[] points, bool carve)
    {
        var xy = new float[points.Length * 2];
        for (var i = 0; i < points.Length; i++)
        {
            xy[i * 2] = points[i].X;
            xy[i * 2 + 1] = points[i].Y;
        }
        return new Dictionary { ["version"] = 1, ["vertices"] = xy, ["carve"] = carve };
    }

    private static bool Valid(Vector2[] points)
    {
        if (points.Length < 3)
            return false;
        foreach (var point in points)
            if (!float.IsFinite(point.X) || !float.IsFinite(point.Y) ||
                System.Math.Abs(point.X) > 1e12 || System.Math.Abs(point.Y) > 1e12)
                return false;
        var origin = points[0];
        double twiceArea = 0;
        for (var i = 1; i < points.Length - 1; i++)
        {
            var a = points[i];
            var b = points[i + 1];
            twiceArea += (a.X - (double)origin.X) * (b.Y - (double)origin.Y) -
                (a.Y - (double)origin.Y) * (b.X - (double)origin.X);
        }
        return twiceArea != 0;
    }
}
