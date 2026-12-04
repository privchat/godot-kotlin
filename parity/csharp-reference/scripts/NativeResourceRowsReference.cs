using Godot;
using Godot.Collections;

[Tool]
public partial class NativeResourceRowsReference : Resource
{
    private Dictionary<NodePath, Array<AudioStream>> _playlists = new();
    private Dictionary<StringName, Array<Texture2D>> _textures = new();
    private Dictionary<NodePath, Array<Curve3D>> _paths = new();
    private Dictionary<string, Array<LabelSettings>> _labels = new();
    private Dictionary<StringName, Array<PackedScene>> _tiles = new();

    [Export] public Dictionary<NodePath, Array<AudioStream>> playlists
    {
        get => Copy(_playlists);
        set => _playlists = Copy(value);
    }
    [Export] public Dictionary<StringName, Array<Texture2D>> textures
    {
        get => Copy(_textures);
        set => _textures = Copy(value);
    }
    [Export] public Dictionary<NodePath, Array<Curve3D>> paths
    {
        get => Copy(_paths);
        set => _paths = Copy(value);
    }
    [Export] public Dictionary<string, Array<LabelSettings>> labels
    {
        get => Copy(_labels);
        set => _labels = Copy(value);
    }
    [Export] public Dictionary<StringName, Array<PackedScene>> tiles
    {
        get => Copy(_tiles);
        set => _tiles = Copy(value);
    }

    public Dictionary<NodePath, Array<AudioStream>> echo_playlists(Dictionary<NodePath, Array<AudioStream>> value) => Copy(value);
    public Dictionary<StringName, Array<Texture2D>> echo_textures(Dictionary<StringName, Array<Texture2D>> value) => Copy(value);
    public Dictionary<NodePath, Array<Curve3D>> echo_paths(Dictionary<NodePath, Array<Curve3D>> value) => Copy(value);
    public Dictionary<string, Array<LabelSettings>> echo_labels(Dictionary<string, Array<LabelSettings>> value) => Copy(value);
    public Dictionary<StringName, Array<PackedScene>> echo_tiles(Dictionary<StringName, Array<PackedScene>> value) => Copy(value);

    public void replace_playlists(Dictionary<NodePath, Array<AudioStream>> value) => playlists = value;
    public void replace_textures(Dictionary<StringName, Array<Texture2D>> value) => textures = value;
    public void replace_paths(Dictionary<NodePath, Array<Curve3D>> value) => paths = value;
    public void replace_labels(Dictionary<string, Array<LabelSettings>> value) => labels = value;
    public void replace_tiles(Dictionary<StringName, Array<PackedScene>> value) => tiles = value;

    public bool apply_playlists(Node root)
    {
        foreach (var (path, row) in _playlists)
        {
            if (root.GetNodeOrNull(path) is not AudioStreamPlayer player || row.Count > 64)
                return false;
            player.Stop();
            if (row.Count == 0)
            {
                player.Stream = null;
                continue;
            }
            var playlist = new AudioStreamPlaylist { StreamCount = row.Count };
            for (var index = 0; index < row.Count; ++index)
                if (row[index] != null) playlist.SetListStream(index, row[index]);
            player.Stream = playlist;
            player.Play();
        }
        return true;
    }

    public bool apply_textures(GltfState state, SpriteFrames frames, StringName name)
    {
        if (!_textures.TryGetValue(name, out var row))
            return false;
        state.Images = row;
        if (frames.HasAnimation(name)) frames.Clear(name);
        else frames.AddAnimation(name);
        for (var index = 0; index < row.Count; ++index) frames.AddFrame(name, row[index], index + 1);
        return true;
    }

    public bool apply_paths(Node root)
    {
        foreach (var (path, row) in _paths)
        {
            var parent = root.GetNodeOrNull(path);
            if (parent == null) return false;
            for (var index = 0; index < row.Count; ++index)
            {
                if (parent.GetNodeOrNull("Track" + index) is not Path3D track) return false;
                track.Curve = row[index];
            }
        }
        return true;
    }

    public bool apply_tiles(TileSetScenesCollectionSource source, StringName name)
    {
        if (!_tiles.TryGetValue(name, out var row))
            return false;
        for (var index = source.GetSceneTilesCount() - 1; index >= 0; --index)
            source.RemoveSceneTile(source.GetSceneTileId(index));
        for (var index = 0; index < row.Count; ++index)
            if (row[index] != null && source.CreateSceneTile(row[index], index) != index) return false;
        return true;
    }

    public bool apply_labels(Node root, string key)
    {
        if (!_labels.TryGetValue(key, out var row))
            return false;
        var targets = new Label[row.Count];
        for (var index = 0; index < row.Count; ++index)
        {
            if (root.GetNodeOrNull("Label" + index) is not Label label)
                return false;
            targets[index] = label;
        }
        for (var index = 0; index < targets.Length; ++index)
            targets[index].LabelSettings = row[index];
        return true;
    }

    public override void _ValidateProperty(Dictionary property)
    {
        var hint = (string)property["name"] switch
        {
            "playlists" => "22:;28/23:24/17:AudioStream",
            "textures" => "21:;28/23:24/17:Texture2D",
            "paths" => "22:;28/23:24/17:Curve3D",
            "labels" => "4:;28/23:24/17:LabelSettings",
            "tiles" => "21:;28/23:24/17:PackedScene",
            _ => null,
        };
        if (hint != null)
        {
            property["hint"] = (int)PropertyHint.TypeString;
            property["hint_string"] = hint;
        }
    }

    private static Dictionary<K, Array<V>> Copy<[MustBeVariant] K, [MustBeVariant] V>(Dictionary<K, Array<V>> input)
    {
        var result = new Dictionary<K, Array<V>>();
        foreach (var (key, row) in input)
        {
            var copy = new Array<V>();
            foreach (var value in row) copy.Add(value);
            result[key] = copy;
        }
        return result;
    }
}
