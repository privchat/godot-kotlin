using Godot;
using Array = Godot.Collections.Array;
using Dictionary = Godot.Collections.Dictionary;

public partial class SceneSnapshotOwner : Node
{
    private Resource? _property;
    private Dictionary _compound = new();
    private Array _binds = new();

    public bool capture(SceneState state, int node, int single, int nested, int scalar, int connection)
    {
        _property = state.GetNodePropertyValue(node, single).AsGodotObject() as Resource;
        _compound = state.GetNodePropertyValue(node, nested).AsGodotDictionary();
        _binds = state.GetConnectionBinds(connection);
        return state.GetNodePropertyValue(node, scalar).AsInt64() == 41 && still_readable();
    }

    public bool legacy_path(SceneState state, int node, int single, int connection) =>
        Named(state.GetNodePropertyValue(node, single), "prefab-shared") &&
        state.GetConnectionBinds(connection).Count == 3;

    private static bool Named(Variant value, string name) =>
        value.AsGodotObject() is Resource resource && resource.ResourceName == name;

    private static bool Packet(Variant value)
    {
        if (value.VariantType != Variant.Type.PackedByteArray)
            return false;
        var bytes = value.AsByteArray();
        return bytes.Length == 3 && bytes[0] == 6 && bytes[1] == 0 && bytes[2] == 255;
    }

    public bool still_readable()
    {
        var aliases = _compound["shared"].AsGodotArray();
        var packets = _compound["packets"].AsGodotArray();
        var numbers = packets[1].AsInt32Array();
        var bound = _binds[2].AsGodotDictionary();
        return _property?.ResourceName == "prefab-shared" &&
            _compound["route"].AsNodePath().ToString() == "Actor:position" &&
            aliases.Count == 2 && Named(aliases[0], "prefab-shared") &&
            aliases[0].AsGodotObject()!.GetInstanceId() == aliases[1].AsGodotObject()!.GetInstanceId() &&
            packets.Count == 2 && Packet(packets[0]) && packets[1].VariantType == Variant.Type.PackedInt32Array &&
            numbers.Length == 2 && numbers[0] == 9 && numbers[1] == -2 &&
            _binds.Count == 3 && Named(_binds[0], "prefab-shared") && Packet(_binds[1]) &&
            bound["offset"].AsInt64() == 5 && Named(bound["resource"], "prefab-binds");
    }

    public bool release_all()
    {
        _property = null;
        _compound = new Dictionary();
        _binds = new Array();
        return _compound.Count == 0 && _binds.Count == 0;
    }
}
