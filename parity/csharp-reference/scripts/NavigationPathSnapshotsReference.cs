using System;
using Godot;
using System.Linq;

public partial class NavigationPathSnapshotsReference : Resource
{
    private record Path(int Count, double Length, int[] Types, Rid[] Rids, long[] Owners);
    private Path _saved2D;
    private Path _saved3D;

    public bool navigation_widths_2d(NavigationPathQueryParameters2D parameters, Rid map, Rid region, Rid link) =>
        CheckNavigationWidths(
            value => parameters.NavigationLayers = value, () => parameters.NavigationLayers,
            value => NavigationServer2D.RegionSetNavigationLayers(region, value), () => NavigationServer2D.RegionGetNavigationLayers(region),
            value => NavigationServer2D.LinkSetNavigationLayers(link, value), () => NavigationServer2D.LinkGetNavigationLayers(link),
            () => NavigationServer2D.MapForceUpdate(map), value => NavigationServer2D.RegionGetConnectionPathwayStart(region, value));

    public bool navigation_widths_3d(NavigationPathQueryParameters3D parameters, Rid map, Rid region, Rid link) =>
        CheckNavigationWidths(
            value => parameters.NavigationLayers = value, () => parameters.NavigationLayers,
            value => NavigationServer3D.RegionSetNavigationLayers(region, value), () => NavigationServer3D.RegionGetNavigationLayers(region),
            value => NavigationServer3D.LinkSetNavigationLayers(link, value), () => NavigationServer3D.LinkGetNavigationLayers(link),
            () => NavigationServer3D.MapForceUpdate(map), value => NavigationServer3D.RegionGetConnectionPathwayStart(region, value));

    private static bool CheckNavigationWidths(
        Action<uint> setQuery, Func<uint> getQuery, Action<uint> setRegion, Func<uint> getRegion,
        Action<uint> setLink, Func<uint> getLink, Action synchronize, Action<int> readConnection)
    {
        var overflow = 1L << 32;
        var previous = (Query: getQuery(), Region: getRegion(), Link: getLink());
        bool Preserved() => getQuery() == uint.MaxValue && getRegion() == uint.MaxValue && getLink() == uint.MaxValue;
        try
        {
            setQuery(uint.MaxValue);
            setRegion(uint.MaxValue);
            setLink(uint.MaxValue);
            synchronize();
            var valid = Preserved();
            var unsignedRefused = RefusesOverflow(() => setRegion(checked((uint)overflow)));
            var signedRefused = RefusesOverflow(() => readConnection(checked((int)overflow)));
            synchronize();
            return valid && unsignedRefused && signedRefused && Preserved();
        }
        finally
        {
            setQuery(previous.Query);
            setRegion(previous.Region);
            setLink(previous.Link);
            synchronize();
        }
    }

    private static bool RefusesOverflow(Action action)
    {
        try
        {
            action();
            return false;
        }
        catch (OverflowException)
        {
            return true;
        }
    }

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
