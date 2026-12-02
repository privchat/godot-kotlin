using Godot;
using Godot.Collections;

public partial class PathKeyedNavigationTilesReference : Resource
{
    private Dictionary<NodePath, Vector3[]> _vertices = new();
    private Dictionary<NodePath, Array<int[]>> _polygons = new();

    [Export]
    public Dictionary<NodePath, Vector3[]> tileVertices
    {
        get => CopyVertices(_vertices);
        set => _vertices = CopyVertices(value);
    }

    [Export]
    public Dictionary<NodePath, Array<int[]>> tilePolygons
    {
        get => CopyPolygons(_polygons);
        set => _polygons = CopyPolygons(value);
    }

    public Dictionary<NodePath, Vector3[]> echo_tileVertices(Dictionary<NodePath, Vector3[]> input) => CopyVertices(input);
    public Dictionary<NodePath, Array<int[]>> echo_tilePolygons(Dictionary<NodePath, Array<int[]>> input) => CopyPolygons(input);

    public bool apply_tile(Node root, NodePath path)
    {
        var text = path.ToString();
        if (text.Length == 0 || text.StartsWith('/') || text.Contains(':') ||
            System.Array.IndexOf(text.Split('/'), "..") >= 0)
            return false;
        var region = root.GetNodeOrNull<NavigationRegion3D>(path);
        if (region == null || !_vertices.TryGetValue(path, out var points) ||
            !_polygons.TryGetValue(path, out var faces) || points.Length < 3 || faces.Count == 0)
            return false;
        foreach (var face in faces)
        {
            var indices = new System.Collections.Generic.HashSet<int>();
            if (face.Length < 3)
                return false;
            foreach (var index in face)
            {
                if (index < 0 || index >= points.Length || !indices.Add(index))
                    return false;
            }
        }

        using var mesh = new NavigationMesh();
        mesh.Vertices = points;
        foreach (var face in faces)
            mesh.AddPolygon(face);
        region.NavigationMesh = mesh;
        return true;
    }

    private static Dictionary<NodePath, Vector3[]> CopyVertices(Dictionary<NodePath, Vector3[]> source)
    {
        var result = new Dictionary<NodePath, Vector3[]>();
        foreach (var (path, row) in source)
            result[path] = (Vector3[])row.Clone();
        return result;
    }

    private static Dictionary<NodePath, Array<int[]>> CopyPolygons(Dictionary<NodePath, Array<int[]>> source)
    {
        var result = new Dictionary<NodePath, Array<int[]>>();
        foreach (var (path, rows) in source)
        {
            var copy = new Array<int[]>();
            foreach (var row in rows)
                copy.Add((int[])row.Clone());
            result[path] = copy;
        }
        return result;
    }
}
