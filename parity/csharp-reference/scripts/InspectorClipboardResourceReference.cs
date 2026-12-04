using Godot;

[Tool]
public partial class InspectorClipboardResourceReference : Node
{
    private Resource _held;

    public long copy_value()
    {
        release_value();
        using Variant copied = EditorInspector.GetPropertyClipboard();
        _held = copied.VariantType == Variant.Type.Object ? copied.AsGodotObject() as Resource : null;
        return _held is not null ? (long)_held.GetInstanceId() : 0;
    }

    public long copied_tag() => _held?.GetMeta("clip_tag").AsInt64() ?? -1;

    public bool paste_value(EditorProperty row)
    {
        var property = row.GetEditedProperty();
        if (_held is null || property != "mesh" || row.IsReadOnly())
            return false;
        row.EmitChanged(property, _held);
        return true;
    }

    public void release_value()
    {
        _held?.Dispose();
        _held = null;
    }

    public bool refuses_non_resource()
    {
        using Variant copied = EditorInspector.GetPropertyClipboard();
        if (copied.VariantType != Variant.Type.Object)
            return true;
        GodotObject value = copied.AsGodotObject();
        bool refused = value is not Resource;
        if (value is RefCounted reference)
            reference.Dispose();
        return refused;
    }

    public override void _ExitTree() => release_value();
}
