using System;
using Godot;

public partial class ProjectedObstructions3DReference : Resource
{
    private Godot.Collections.Array _saved;

    public bool replace_all(NavigationMeshSourceGeometryData3D target, Vector3[] solid, Vector3[] carved, Vector3[] high)
    {
        if ((long)solid.Length + carved.Length + high.Length > 4096 ||
            !Valid(solid, -1, 3) || !Valid(carved, -1, 3) || !Valid(high, 5, 2))
            return false;
        target.ClearProjectedObstructions();
        target.AddProjectedObstruction(solid, -1, 3, false);
        target.AddProjectedObstruction(carved, -1, 3, true);
        target.AddProjectedObstruction(high, 5, 2, false);
        return true;
    }

    public bool reject_late(NavigationMeshSourceGeometryData3D target, Vector3[] good, Vector3[] bad, double elevation, double height)
    {
        if ((long)good.Length + bad.Length > 4096 || !Valid(good, 0, 1) || !Valid(bad, elevation, height))
            return true;
        target.ClearProjectedObstructions();
        target.AddProjectedObstruction(good, 0, 1, false);
        target.AddProjectedObstruction(bad, (float)elevation, (float)height, true);
        return false;
    }

    public bool remember(NavigationMeshSourceGeometryData3D target)
    {
        _saved = target.GetProjectedObstructions();
        return _saved.Count == 3;
    }

    public bool matches(NavigationMeshSourceGeometryData3D target)
    {
        var current = target.GetProjectedObstructions();
        if (_saved == null || current.Count != _saved.Count)
            return false;
        for (var index = 0; index < current.Count; index++)
        {
            var row = current[index].AsGodotDictionary();
            var saved = _saved[index].AsGodotDictionary();
            if (row["version"].AsInt64() != saved["version"].AsInt64() || row["elevation"].AsDouble() != saved["elevation"].AsDouble() ||
                row["height"].AsDouble() != saved["height"].AsDouble() || row["carve"].AsBool() != saved["carve"].AsBool() ||
                !row["vertices"].AsFloat32Array().AsSpan().SequenceEqual(saved["vertices"].AsFloat32Array()))
                return false;
        }
        return true;
    }

    public bool saved_complete() => _saved?.Count == 3 &&
        _saved[0].AsGodotDictionary()["elevation"].AsDouble() == -1 &&
        _saved[1].AsGodotDictionary()["carve"].AsBool() &&
        _saved[2].AsGodotDictionary()["height"].AsDouble() == 2;

    public bool clear(NavigationMeshSourceGeometryData3D target)
    {
        target.ClearProjectedObstructions();
        return target.GetProjectedObstructions().Count == 0;
    }

    private static bool Valid(Vector3[] points, double elevation, double height)
    {
        if (points.Length < 3 || !(elevation >= -1e12 && elevation <= 1e12 && height >= 0 && height <= 1e12))
            return false;
        foreach (var point in points)
            if (!(point.X >= -1e12 && point.X <= 1e12 && point.Y >= -1e12 && point.Y <= 1e12 &&
                  point.Z >= -1e12 && point.Z <= 1e12))
                return false;
        var origin = points[0];
        double area = 0;
        for (var index = 1; index < points.Length - 1; index++)
        {
            var a = points[index];
            var b = points[index + 1];
            area += (a.X - (double)origin.X) * (b.Z - (double)origin.Z) -
                (a.Z - (double)origin.Z) * (b.X - (double)origin.X);
        }
        return area != 0;
    }
}
