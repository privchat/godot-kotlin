using Godot;
using Godot.Collections;
using System.Linq;

public partial class GroupedIntegerRowsReference : Resource
{
    private Dictionary<string, Array<long[]>> _routes = new();

    [Export]
    public Dictionary<string, Array<long[]>> namedRoutes
    {
        get => CopyRows(_routes);
        set => _routes = CopyRows(value);
    }

    public Dictionary<string, Array<long[]>> echo_routes(Dictionary<string, Array<long[]>> input) => CopyRows(input);

    public bool connect_route(AStar2D graph, string name, int row)
    {
        if (!_routes.TryGetValue(name, out var rows) || row < 0 || row >= rows.Count)
            return false;
        return ConnectIds(graph, rows[row]);
    }

    private static bool ConnectIds(AStar2D graph, long[] ids)
    {
        if (ids.Length < 2 || ids.Distinct().Count() != ids.Length ||
            ids.Any(id => id < 0 || !graph.HasPoint(id) || graph.IsPointDisabled(id)))
            return false;
        for (var index = 1; index < ids.Length; index++)
            graph.ConnectPoints(ids[index - 1], ids[index], bidirectional: false);
        return true;
    }

    private Dictionary<string, Array<int[]>> _sets = new();

    [Export]
    public Dictionary<string, Array<int[]>> namedIndices
    {
        get => CopyRows(_sets);
        set => _sets = CopyRows(value);
    }

    public Dictionary<string, Array<int[]>> echo_indices(Dictionary<string, Array<int[]>> input) => CopyRows(input);

    public bool apply_indices(ArrayMesh mesh, string name, int row)
    {
        if (!_sets.TryGetValue(name, out var rows) || row < 0 || row >= rows.Count)
            return false;
        return ApplyIndices(mesh, rows[row]);
    }

    private static bool ApplyIndices(ArrayMesh mesh, int[] indices)
    {
        var vertices = new[] { new Vector3(0, 0, 0), new Vector3(3, 0, 0), new Vector3(3, 2, 0), new Vector3(0, 2, 0) };
        if (indices.Length == 0 || indices.Length % 3 != 0 || indices.Any(i => i < 0 || i >= vertices.Length))
            return false;
        var arrays = new Array();
        arrays.Resize((int)Mesh.ArrayType.Max);
        arrays[(int)Mesh.ArrayType.Vertex] = vertices;
        arrays[(int)Mesh.ArrayType.Index] = indices;
        var before = mesh.GetSurfaceCount();
        mesh.AddSurfaceFromArrays(Mesh.PrimitiveType.Triangles, arrays);
        return mesh.GetSurfaceCount() == before + 1;
    }

    private Dictionary<StringName, Array<long[]>> _routeNames = new();
    private Dictionary<StringName, Array<int[]>> _indexNames = new();

    [Export]
    public Dictionary<StringName, Array<long[]>> routeNames
    {
        get => CopyRows(_routeNames);
        set => _routeNames = CopyRows(value);
    }

    [Export]
    public Dictionary<StringName, Array<int[]>> indexNames
    {
        get => CopyRows(_indexNames);
        set => _indexNames = CopyRows(value);
    }

    public Dictionary<StringName, Array<long[]>> echo_route_names(Dictionary<StringName, Array<long[]>> input) =>
        CopyRows(input);

    public Dictionary<StringName, Array<int[]>> echo_index_names(Dictionary<StringName, Array<int[]>> input) =>
        CopyRows(input);

    public bool connect_route_name(AStar2D graph, StringName name, int row) =>
        _routeNames.TryGetValue(name, out var rows) && row >= 0 && row < rows.Count && ConnectIds(graph, rows[row]);

    public bool apply_index_name(ArrayMesh mesh, StringName name, int row) =>
        _indexNames.TryGetValue(name, out var rows) && row >= 0 && row < rows.Count && ApplyIndices(mesh, rows[row]);

    private static Dictionary<TKey, Array<T>> CopyRows<[MustBeVariant] TKey, [MustBeVariant] T>(
        Dictionary<TKey, Array<T>> input)
    {
        var copy = new Dictionary<TKey, Array<T>>();
        foreach (var (name, rows) in input)
        {
            var packed = new Array<T>();
            foreach (var row in rows)
                packed.Add(row);
            copy[name] = packed;
        }
        return copy;
    }
}
