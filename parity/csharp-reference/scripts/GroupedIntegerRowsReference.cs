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
        var ids = rows[row];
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
        var indices = rows[row];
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

    private static Dictionary<string, Array<T>> CopyRows<[MustBeVariant] T>(Dictionary<string, Array<T>> input)
    {
        var copy = new Dictionary<string, Array<T>>();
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
