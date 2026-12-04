using Godot;

[Tool]
public partial class EditorInspectorClearReference : EditorPlugin
{
    public void inspect_target(GodotObject target, bool inspectorOnly) =>
        EditorInterface.Singleton.InspectObject(target, "", inspectorOnly);

    public void edit_target(EditorInspector inspector, GodotObject target) => inspector.Edit(target);

    public void edit_node_target(Node target) => EditorInterface.Singleton.EditNode(target);
}
