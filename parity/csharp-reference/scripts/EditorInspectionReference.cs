#nullable enable

using Godot;

[Tool]
public partial class EditorInspectionReference : EditorPlugin
{
    private static string? Tag(GodotObject? target)
    {
        const string Prefix = "ParityInspect:";
        if (target is not Resource resource || resource.GetClass() != "Resource" ||
            !resource.ResourceName.StartsWith(Prefix, System.StringComparison.Ordinal))
            return null;
        string tag = resource.ResourceName[Prefix.Length..];
        return tag is "A" or "B" or "refused" ? tag : null;
    }

    private static void Note(string key, string value)
    {
        var engine = Engine.Singleton;
        string before = engine.GetMeta(key).AsString();
        engine.SetMeta(key, before.Length == 0 ? value : $"{before};{value}");
    }

    public override bool _Handles(GodotObject target)
    {
        string? tag = Tag(target);
        if (tag == null)
            return false;
        Note("parity_inspection_handles", tag);
        return tag != "refused";
    }

    public override void _Edit(GodotObject target)
    {
        Note("parity_inspection_events", $"edit:{Tag(target) ?? "none"}");
        Engine.Singleton.SetMeta("parity_inspection_id", target?.GetInstanceId() ?? 0);
    }

    public override void _MakeVisible(bool visible) =>
        Note("parity_inspection_events", visible ? "show:true" : "show:false");
}
