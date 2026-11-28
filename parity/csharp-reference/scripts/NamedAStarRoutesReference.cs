using Godot;
using Godot.Collections;
using System.Linq;

public partial class NamedAStarRoutesReference : Resource
{
    private Dictionary<string, long[]> _routes = new();

    [Export]
    public Dictionary<string, long[]> namedRoutes
    {
        get => CopyRoutes(_routes);
        set => _routes = CopyRoutes(value);
    }

    public Dictionary<string, long[]> echo_routes(Dictionary<string, long[]> input) => CopyRoutes(input);

    public bool connect_route(AStar2D graph, string name)
    {
        if (!_routes.TryGetValue(name, out var ids) || ids.Length < 2 || ids.Distinct().Count() != ids.Length ||
            ids.Any(id => id < 0 || !graph.HasPoint(id) || graph.IsPointDisabled(id)))
            return false;
        for (var index = 1; index < ids.Length; index++)
            graph.ConnectPoints(ids[index - 1], ids[index], bidirectional: false);
        return true;
    }

    private static Dictionary<string, long[]> CopyRoutes(Dictionary<string, long[]> input)
    {
        var copy = new Dictionary<string, long[]>();
        foreach (var entry in input)
            copy.Add(entry.Key, (long[])entry.Value.Clone());
        return copy;
    }
}
