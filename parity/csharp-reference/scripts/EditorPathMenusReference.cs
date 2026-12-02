using Godot;
using Godot.Collections;

[Tool]
public partial class EditorPathMenusReference : EditorContextMenuPlugin
{
    private string _listing = "";
    private string _activation = "";
    private long _calls;

    private static string Describe(Dictionary<StringName, Variant> data)
    {
        if (data.Count == 1 && data.TryGetValue(new StringName("selected_scene"), out var scene) &&
            scene.VariantType == Variant.Type.String) return $"scene:{scene.AsString()}";
        if (data.Count == 2 && data.TryGetValue(new StringName("base_directory"), out var directory) &&
            data.TryGetValue(new StringName("needs_prefix"), out var prefix) &&
            directory.VariantType == Variant.Type.String && prefix.VariantType == Variant.Type.Bool)
            return $"create:{directory.AsString()}:{prefix.AsBool().ToString().ToLowerInvariant()}";
        if (data.Count == 2 && data.TryGetValue(new StringName("path"), out var path) &&
            data.TryGetValue(new StringName("selected_resource"), out var value) && path.VariantType == Variant.Type.String)
            return $"document:{path.AsString()}:{(value.AsGodotObject() as Resource)?.ResourcePath ?? ""}";
        return "";
    }

    public override void _GetMenuOptions(Dictionary<StringName, Variant> data)
    {
        _listing = Describe(data);
        if (_listing.Length == 0) return;
        ulong id = GetInstanceId();
        AddContextMenuItem("Inspect editor path", Callable.From<Dictionary<StringName, Variant>>(payload =>
        {
            if (IsInstanceIdValid(id) && InstanceFromId(id) is EditorPathMenusReference owner)
            {
                owner._activation = Describe(payload);
                owner._calls++;
            }
        }));
    }

    public string listed_context() => _listing;
    public string activated_context() => _activation;
    public long action_calls() => _calls;
}
