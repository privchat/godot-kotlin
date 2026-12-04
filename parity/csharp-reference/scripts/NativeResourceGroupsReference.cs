using Godot;
using Godot.Collections;

[Tool]
public partial class NativeResourceGroupsReference : Resource
{
    private Dictionary<NodePath, Dictionary<StringName, AnimationLibrary>> _animations = new();
    private Dictionary<StringName, Dictionary<NodePath, AudioStream>> _streams = new();
    private Dictionary<StringName, Dictionary<StringName, StyleBox>> _skins = new();
    private Dictionary<string, Dictionary<string, Font>> _fonts = new();
    private Dictionary<NodePath, Dictionary<NodePath, PackedScene>> _scenes = new();

    [Export]
    public Dictionary<NodePath, Dictionary<StringName, AnimationLibrary>> animations
    {
        get => Copy(_animations);
        set => _animations = Copy(value);
    }

    [Export]
    public Dictionary<StringName, Dictionary<NodePath, AudioStream>> streams
    {
        get => Copy(_streams);
        set => _streams = Copy(value);
    }

    [Export]
    public Dictionary<StringName, Dictionary<StringName, StyleBox>> skins
    {
        get => Copy(_skins);
        set => _skins = Copy(value);
    }

    [Export]
    public Dictionary<string, Dictionary<string, Font>> fonts
    {
        get => Copy(_fonts);
        set => _fonts = Copy(value);
    }

    [Export]
    public Dictionary<NodePath, Dictionary<NodePath, PackedScene>> scenes
    {
        get => Copy(_scenes);
        set => _scenes = Copy(value);
    }

    public Dictionary<NodePath, Dictionary<StringName, AnimationLibrary>> echo_animations(Dictionary<NodePath, Dictionary<StringName, AnimationLibrary>> value) => Copy(value);
    public Dictionary<StringName, Dictionary<NodePath, AudioStream>> echo_streams(Dictionary<StringName, Dictionary<NodePath, AudioStream>> value) => Copy(value);
    public Dictionary<StringName, Dictionary<StringName, StyleBox>> echo_skins(Dictionary<StringName, Dictionary<StringName, StyleBox>> value) => Copy(value);
    public Dictionary<string, Dictionary<string, Font>> echo_fonts(Dictionary<string, Dictionary<string, Font>> value) => Copy(value);
    public Dictionary<NodePath, Dictionary<string, Font>> echo_path_fonts(Dictionary<NodePath, Dictionary<string, Font>> value) => Copy(value);
    public Dictionary<string, Dictionary<StringName, Font>> echo_named_fonts(Dictionary<string, Dictionary<StringName, Font>> value) => Copy(value);
    public Dictionary<NodePath, Dictionary<NodePath, PackedScene>> echo_scenes(Dictionary<NodePath, Dictionary<NodePath, PackedScene>> value) => Copy(value);

    public void replace_animations(Dictionary<NodePath, Dictionary<StringName, AnimationLibrary>> value) => animations = value;
    public void replace_streams(Dictionary<StringName, Dictionary<NodePath, AudioStream>> value) => streams = value;
    public void replace_skins(Dictionary<StringName, Dictionary<StringName, StyleBox>> value) => skins = value;
    public void replace_fonts(Dictionary<string, Dictionary<string, Font>> value) => fonts = value;
    public void replace_scenes(Dictionary<NodePath, Dictionary<NodePath, PackedScene>> value) => scenes = value;

    public bool apply_animations(Node root)
    {
        foreach (var (path, group) in _animations)
        {
            if (root.GetNodeOrNull(path) is not AnimationPlayer player)
                return false;
            foreach (var (name, library) in group)
            {
                if (player.HasAnimationLibrary(name)) player.RemoveAnimationLibrary(name);
                if (library != null && player.AddAnimationLibrary(name, library) != Error.Ok) return false;
            }
        }
        return true;
    }

    public bool apply_streams(Node root, StringName mode)
    {
        if (!_streams.TryGetValue(mode, out var group))
            return false;
        foreach (var (path, stream) in group)
        {
            if (root.GetNodeOrNull(path) is not AudioStreamPlayer player)
                return false;
            player.Stream = stream;
            if (stream != null) player.Play();
        }
        return true;
    }

    public bool apply_skins(Theme theme)
    {
        foreach (var (type, group) in _skins)
            foreach (var (name, box) in group) theme.SetStylebox(name, type, box);
        return true;
    }

    public bool apply_fonts(Theme theme)
    {
        foreach (var (type, group) in _fonts)
            foreach (var (name, font) in group)
            {
                if (font != null) theme.SetFont(name, type, font);
                else if (theme.HasFont(name, type)) theme.ClearFont(name, type);
            }
        return true;
    }

    public bool apply_scenes(Node root)
    {
        foreach (var (path, group) in _scenes)
        {
            var parent = root.GetNodeOrNull(path);
            if (parent == null)
                return false;
            foreach (var (slot, scene) in group)
            {
                var target = parent.GetNodeOrNull(slot);
                if (target == null)
                    return false;
                target.AddChild(scene.Instantiate());
            }
        }
        return true;
    }

    public override void _ValidateProperty(Dictionary property)
    {
        // GodotSharp infers the outer dictionary only. Pass the child editor its schema.
        var hint = (string)property["name"] switch
        {
            "animations" => "22:;27/23:21:;24/17:AnimationLibrary",
            "streams" => "21:;27/23:22:;24/17:AudioStream",
            "skins" => "21:;27/23:21:;24/17:StyleBox",
            "fonts" => "4:;27/23:4:;24/17:Font",
            "scenes" => "22:;27/23:22:;24/17:PackedScene",
            _ => null,
        };
        if (hint != null)
        {
            property["hint"] = (int)PropertyHint.TypeString;
            property["hint_string"] = hint;
        }
    }

    private static Dictionary<K, Dictionary<L, V>> Copy<[MustBeVariant] K, [MustBeVariant] L, [MustBeVariant] V>(
        Dictionary<K, Dictionary<L, V>> source)
    {
        var result = new Dictionary<K, Dictionary<L, V>>();
        foreach (var (key, group) in source)
        {
            var child = new Dictionary<L, V>();
            foreach (var (name, value) in group) child[name] = value;
            result[key] = child;
        }
        return result;
    }
}
