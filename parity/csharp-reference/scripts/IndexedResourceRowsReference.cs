using Godot;
using Godot.Collections;

[Tool]
public partial class IndexedResourceRowsReference : Resource
{
    private Dictionary<long, Array<Mesh>> _alternatives = new();
    private Dictionary<long, Array<Mesh>> _requiredMeshes = new();

    private Dictionary<int, Array<Mesh>> _inspectorMeshes = new();
    private Dictionary<int, Array<Mesh>> _inspectorRequired = new();

    [Export] public Dictionary<int, Array<Mesh>> inspectorMeshes
    {
        get => Copy(_inspectorMeshes);
        set => _inspectorMeshes = Copy(value);
    }
    [Export] public Dictionary<int, Array<Mesh>> inspectorRequired
    {
        get => Copy(_inspectorRequired);
        set => _inspectorRequired = Copy(value);
    }

    [Export] public Dictionary<long, Array<Mesh>> alternatives
    {
        get => Copy(_alternatives);
        set => _alternatives = Copy(value);
    }
    [Export] public Dictionary<long, Array<Mesh>> requiredMeshes
    {
        get => Copy(_requiredMeshes);
        set => _requiredMeshes = Copy(value);
    }

    public Dictionary<int, Array<Mesh>> echo_inspector(Dictionary<int, Array<Mesh>> value) => Copy(value);
    public Dictionary<long, Array<Mesh>> echo_alternatives(Dictionary<long, Array<Mesh>> value) => Copy(value);
    public Dictionary<long, Array<Mesh>> echo_required(Dictionary<long, Array<Mesh>> value) => Copy(value);
    public void replace_alternatives(Dictionary<long, Array<Mesh>> value) => alternatives = value;

    public bool apply_variant(MeshLibrary library, long id, long slot)
    {
        if (id < 0 || id > int.MaxValue || slot < 0 || !_alternatives.TryGetValue(id, out var row) ||
            slot >= row.Count || row[(int)slot] is not Mesh selected || System.Array.IndexOf(library.GetItemList(), (int)id) < 0)
            return false;
        library.SetItemMesh((int)id, selected);
        return true;
    }

    public override void _ValidateProperty(Dictionary property)
    {
        if ((string)property["name"] is "inspectorMeshes" or "inspectorRequired")
        {
            property["hint"] = (int)PropertyHint.TypeString;
            property["hint_string"] = "2:;28/23:24/17:Mesh";
        }
    }

    private static Dictionary<TKey, Array<Mesh>> Copy<[MustBeVariant] TKey>(Dictionary<TKey, Array<Mesh>> input)
    {
        var result = new Dictionary<TKey, Array<Mesh>>();
        foreach (var (key, row) in input)
        {
            var values = new Array<Mesh>();
            foreach (var value in row) values.Add(value);
            result[key] = values;
        }
        return result;
    }
}
