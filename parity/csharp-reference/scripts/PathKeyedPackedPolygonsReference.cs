using Godot;
using Godot.Collections;

public partial class PathKeyedPackedPolygonsReference : Resource
{
    private Dictionary<NodePath, Vector2[]> _outlines = new();
    private Dictionary<NodePath, Color[]> _vertexColors = new();

    [Export]
    public Dictionary<NodePath, Vector2[]> outlines
    {
        get => Copy(_outlines);
        set => _outlines = Copy(value);
    }

    [Export]
    public Dictionary<NodePath, Color[]> vertexColors
    {
        get => Copy(_vertexColors);
        set => _vertexColors = Copy(value);
    }

    public Dictionary<NodePath, Vector2[]> echo_outlines(Dictionary<NodePath, Vector2[]> input) => Copy(input);
    public Dictionary<NodePath, Color[]> echo_vertexColors(Dictionary<NodePath, Color[]> input) => Copy(input);

    public bool apply_polygons(Node root)
    {
        if (_outlines.Count == 0 || _outlines.Count != _vertexColors.Count)
            return false;
        var resolved = new System.Collections.Generic.HashSet<ulong>();
        var staged = new System.Collections.Generic.List<(Polygon2D Target, Vector2[] Outline, Color[] Colors)>();
        foreach (var (path, outline) in _outlines)
        {
            string text = path.ToString();
            if (text.Length == 0 || text.StartsWith('/') || text.Contains(':') ||
                System.Array.IndexOf(text.Split('/'), "..") >= 0)
                return false;
            var target = root.GetNodeOrNull<Polygon2D>(path);
            if (target == null || !_vertexColors.TryGetValue(path, out var colors) ||
                !resolved.Add(target.GetInstanceId()) || outline.Length < 3 ||
                (colors.Length != 0 && colors.Length != outline.Length))
                return false;
            staged.Add((target, outline, colors));
        }
        foreach (var (target, outline, colors) in staged)
        {
            target.Polygon = outline;
            target.VertexColors = colors;
        }
        return true;
    }

    private static Dictionary<NodePath, Vector2[]> Copy(Dictionary<NodePath, Vector2[]> source)
    {
        var result = new Dictionary<NodePath, Vector2[]>();
        foreach (var (path, row) in source)
            result[path] = (Vector2[])row.Clone();
        return result;
    }

    private static Dictionary<NodePath, Color[]> Copy(Dictionary<NodePath, Color[]> source)
    {
        var result = new Dictionary<NodePath, Color[]>();
        foreach (var (path, row) in source)
            result[path] = (Color[])row.Clone();
        return result;
    }
}
