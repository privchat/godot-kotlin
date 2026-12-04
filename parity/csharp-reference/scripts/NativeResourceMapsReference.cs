using Godot;
using Godot.Collections;

public partial class NativeResourceMapsReference : Resource
{
    private Dictionary<StringName, StyleBox> _boxes = new();
    [Export] public Dictionary<StringName, StyleBox> boxes
    {
        get => Copy(_boxes);
        set => _boxes = Copy(value);
    }
    private Dictionary<NodePath, Shape2D> _shapes = new();
    [Export] public Dictionary<NodePath, Shape2D> shapes
    {
        get => Copy(_shapes);
        set => _shapes = Copy(value);
    }
    private Dictionary<StringName, PackedScene> _scenes = new();
    [Export] public Dictionary<StringName, PackedScene> scenes
    {
        get => Copy(_scenes);
        set => _scenes = Copy(value);
    }
    private Dictionary<string, Texture2D> _textures = new();
    [Export] public Dictionary<string, Texture2D> textures
    {
        get => Copy(_textures);
        set => _textures = Copy(value);
    }
    private Dictionary<NodePath, TileSet> _tiles = new();
    [Export] public Dictionary<NodePath, TileSet> tiles
    {
        get => Copy(_tiles);
        set => _tiles = Copy(value);
    }

    public Dictionary<StringName, StyleBox> echo_boxes(Dictionary<StringName, StyleBox> input) => Copy(input);
    public Dictionary<NodePath, Shape2D> echo_shapes(Dictionary<NodePath, Shape2D> input) => Copy(input);
    public Dictionary<StringName, PackedScene> echo_scenes(Dictionary<StringName, PackedScene> input) => Copy(input);
    public Dictionary<string, Texture2D> echo_textures(Dictionary<string, Texture2D> input) => Copy(input);
    public Dictionary<string, Texture2D> echo_required_textures(Dictionary<string, Texture2D> input) => Copy(input);
    public Dictionary<NodePath, TileSet> echo_tiles(Dictionary<NodePath, TileSet> input) => Copy(input);

    public void replace_boxes(Dictionary<StringName, StyleBox> input) => boxes = input;
    public void replace_shapes(Dictionary<NodePath, Shape2D> input) => shapes = input;
    public void replace_scenes(Dictionary<StringName, PackedScene> input) => scenes = input;
    public void replace_textures(Dictionary<string, Texture2D> input) => textures = input;
    public void replace_tiles(Dictionary<NodePath, TileSet> input) => tiles = input;

    public bool apply_theme(Theme theme)
    {
        var type = new StringName("Button");
        foreach (var (name, box) in boxes)
        {
            if (box == null) theme.ClearStylebox(name, type);
            else theme.SetStylebox(name, type, box);
        }
        return true;
    }

    public bool apply_shapes(Node root)
    {
        var changes = new System.Collections.Generic.List<(CollisionShape2D, Shape2D)>();
        foreach (var (path, shape) in shapes)
        {
            if (root.GetNodeOrNull(path) is not CollisionShape2D slot)
                return false;
            changes.Add((slot, shape));
        }
        foreach (var (slot, shape) in changes) slot.Shape = shape;
        return true;
    }

    public bool spawn_scene(Node parent, StringName name)
    {
        if (!scenes.TryGetValue(name, out var scene))
            return false;
        parent.AddChild(scene.Instantiate());
        return true;
    }

    public bool apply_texture(Sprite2D sprite, string key)
    {
        if (!_textures.TryGetValue(key, out var texture))
            return false;
        sprite.Texture = texture;
        return true;
    }

    public bool apply_tiles(Node root)
    {
        var changes = new System.Collections.Generic.List<(TileMapLayer, TileSet)>();
        foreach (var (path, tileSet) in tiles)
        {
            if (root.GetNodeOrNull(path) is not TileMapLayer layer)
                return false;
            changes.Add((layer, tileSet));
        }
        foreach (var (layer, tileSet) in changes)
        {
            layer.TileSet = tileSet;
            layer.SetCell(new Vector2I(2, 3), 7, Vector2I.Zero);
        }
        return true;
    }

    private static Dictionary<K, V> Copy<[MustBeVariant] K, [MustBeVariant] V>(Dictionary<K, V> input)
    {
        var result = new Dictionary<K, V>();
        foreach (var (key, value) in input) result[key] = value;
        return result;
    }
}
