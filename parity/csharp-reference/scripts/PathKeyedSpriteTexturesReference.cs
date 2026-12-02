using Godot;
using Godot.Collections;

public partial class PathKeyedSpriteTexturesReference : Resource
{
    private Dictionary<NodePath, Texture2D> _textures = new();

    [Export]
    public Dictionary<NodePath, Texture2D> textures
    {
        get => Copy(_textures);
        set => _textures = Copy(value);
    }

    public Dictionary<NodePath, Texture2D> echo_textures(Dictionary<NodePath, Texture2D> input) => Copy(input);

    public Dictionary<NodePath, Texture2D> echo_required(Dictionary<NodePath, Texture2D> input) => Copy(input);

    public void replace_textures(Dictionary<NodePath, Texture2D> input) => textures = input;

    public bool apply_textures(Node root)
    {
        if (_textures.Count == 0)
            return false;
        var resolved = new System.Collections.Generic.HashSet<ulong>();
        var plan = new System.Collections.Generic.List<(Node, Texture2D)>();
        foreach (var (path, texture) in _textures)
        {
            var text = path.ToString();
            if (text.Length == 0 || text.StartsWith('/') || text.Contains(':') ||
                System.Array.IndexOf(text.Split('/'), "..") >= 0)
                return false;
            var target = root.GetNodeOrNull(path);
            if ((target is not Sprite2D && target is not TextureRect) || !resolved.Add(target.GetInstanceId()))
                return false;
            plan.Add((target, texture));
        }
        foreach (var (target, texture) in plan)
        {
            if (target is Sprite2D sprite)
                sprite.Texture = texture;
            else if (target is TextureRect icon)
                icon.Texture = texture;
        }
        return true;
    }

    private static Dictionary<NodePath, Texture2D> Copy(Dictionary<NodePath, Texture2D> source)
    {
        var result = new Dictionary<NodePath, Texture2D>();
        foreach (var (path, texture) in source)
            result[path] = texture;
        return result;
    }
}
