using Godot;

[Tool]
public partial class ProbeCustomTypeReference : EditorPlugin
{
    public void register_type(string name, Script script, Texture2D icon)
    {
        AddCustomType(name, "Node2D", script, icon);
        // The registry owns its own reference. Release this temporary managed icon wrapper.
        icon?.Dispose();
    }

    public void unregister_type(string name) => RemoveCustomType(name);
}
