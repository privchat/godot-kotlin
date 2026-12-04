using Godot;

[Tool]
public partial class InspectorPropertyDetachReference : Node
{
    public void bind_target(EditorProperty row, GodotObject target, StringName property) =>
        row.SetObjectAndProperty(target, property);

    public void clear_target(EditorProperty row)
    {
        var previous = row.GetEditedObject();
        using var empty = new StringName();
        row.SetObjectAndProperty(null, empty);
        // Drop the fixture's managed wrapper while the caller's native references remain valid.
        if (previous is RefCounted resource)
            resource.Dispose();
    }

    public void bind_layout(EditorProperty row, Control control)
    {
        row.SetBottomEditor(control);
        row.SetLabelReference(control);
    }

    public void clear_layout(EditorProperty row)
    {
        row.SetBottomEditor(null);
        row.SetLabelReference(null);
    }
}
