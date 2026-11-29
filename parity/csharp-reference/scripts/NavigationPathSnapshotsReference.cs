using System;
using Godot;
using System.Linq;

public partial class NavigationPathSnapshotsReference : Resource
{
    private record Path(int Count, double Length, int[] Types, Rid[] Rids, long[] Owners);
    private Path _saved2D;
    private Path _saved3D;

    public long query_2d(NavigationPathQueryParameters2D parameters, NavigationPathQueryResult2D result, bool remember)
    {
        var map = parameters.Map;
        if (!map.IsValid || !NavigationServer2D.GetMaps().Contains(map) || NavigationServer2D.MapGetIterationId(map) == 0 ||
            !parameters.StartPosition.IsFinite() || !parameters.TargetPosition.IsFinite())
            return 0;
        NavigationServer2D.QueryPath(parameters, result);
        var path = new Path(result.Path.Length, result.PathLength, result.PathTypes, result.PathRids.ToArray(), result.PathOwnerIds);
        if (remember)
            _saved2D = path;
        return Classify(path);
    }

    public long query_3d(NavigationPathQueryParameters3D parameters, NavigationPathQueryResult3D result, bool remember)
    {
        var map = parameters.Map;
        if (!map.IsValid || !NavigationServer3D.GetMaps().Contains(map) || NavigationServer3D.MapGetIterationId(map) == 0 ||
            !parameters.StartPosition.IsFinite() || !parameters.TargetPosition.IsFinite())
            return 0;
        NavigationServer3D.QueryPath(parameters, result);
        var path = new Path(result.Path.Length, result.PathLength, result.PathTypes, result.PathRids.ToArray(), result.PathOwnerIds);
        if (remember)
            _saved3D = path;
        return Classify(path);
    }

    public bool saved_paths_alive() => HasLink(_saved2D) && HasLink(_saved3D);

    private static bool HasLink(Path path) =>
        path != null && path.Count >= 4 && path.Length > 0 &&
        path.Types.Contains(1) && path.Owners.Contains(902L) && path.Rids.Length == path.Count &&
        path.Rids.All(rid => rid.IsValid);

    private static long Classify(Path path)
    {
        if (path.Count == 0 && path.Length == 0)
            return 1;
        if (HasLink(path))
            return 2;
        if (path.Types.Contains(1) && path.Rids.Length == 0 && path.Owners.Contains(902L))
            return 3;
        if (path.Types.Length == 0 && path.Rids.Length == 0 && path.Owners.Length == 0)
            return 4;
        return -1;
    }
}
