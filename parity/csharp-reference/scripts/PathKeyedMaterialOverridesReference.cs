using Godot;
using Godot.Collections;

public partial class PathKeyedMaterialOverridesReference : Resource
{
    private Dictionary<NodePath, Material> _overrides = new();

    [Export]
    public Dictionary<NodePath, Material> overrides
    {
        get => Copy(_overrides);
        set => _overrides = Copy(value);
    }

    public Dictionary<NodePath, Material> echo_overrides(Dictionary<NodePath, Material> input) => Copy(input);

    public Dictionary<NodePath, Material> echo_required(Dictionary<NodePath, Material> input) => Copy(input);

    public void replace_overrides(Dictionary<NodePath, Material> input) => overrides = input;

    public bool apply_overrides(Node root)
    {
        if (_overrides.Count == 0)
            return false;
        var resolved = new System.Collections.Generic.HashSet<ulong>();
        var plan = new System.Collections.Generic.List<(GeometryInstance3D, Material)>();
        foreach (var (path, material) in _overrides)
        {
            var text = path.ToString();
            if (text.Length == 0 || text.StartsWith('/') || text.Contains(':') ||
                System.Array.IndexOf(text.Split('/'), "..") >= 0)
                return false;
            var target = root.GetNodeOrNull<GeometryInstance3D>(path);
            if (target == null || !resolved.Add(target.GetInstanceId()))
                return false;
            plan.Add((target, material));
        }
        foreach (var (target, material) in plan)
            target.MaterialOverride = material;
        return true;
    }

    private static Dictionary<NodePath, Material> Copy(Dictionary<NodePath, Material> source)
    {
        var result = new Dictionary<NodePath, Material>();
        foreach (var (path, material) in source)
            result[path] = material;
        return result;
    }
}
