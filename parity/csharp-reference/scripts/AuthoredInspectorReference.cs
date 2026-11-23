using Godot;

[Tool]
public partial class AuthoredInspectorReference : EditorInspectorPlugin
{
    public override bool _CanHandle(GodotObject target) => target.HasMeta("authored_inspector_target");

    public override void _ParseCategory(GodotObject target, string category)
    {
        if (category == "Node")
            AddCustomControl(new Label { Name = "AuthoredNodeCategory", Text = "Category: " + category });
    }

    public override void _ParseGroup(GodotObject target, string group)
    {
        if (group == "Authored Values")
            AddCustomControl(new Label { Name = "AuthoredGroup", Text = "Group: " + group });
    }

    public override bool _ParseProperty(GodotObject target, Variant.Type type, string name, PropertyHint hintType,
        string hintString, PropertyUsageFlags usageFlags, bool wide)
    {
        if (type != Variant.Type.Int || name is not ("score" or "frozen"))
            return false;
        AddPropertyEditor(name, new AuthoredInspectorRowReference());
        return true;
    }

    public void dispose_reference() => Dispose();
}
