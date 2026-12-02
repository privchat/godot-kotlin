using Godot;

[Tool]
public partial class AdvancedSceneOptionsReference : EditorScenePostImportPlugin
{
    private const int NodeCategory = 0;
    private const string Enabled = "author/advanced_enabled";
    private const string Score = "author/advanced_score";
    private bool _refreshed;

    public bool kotlin_refresh_seen() => _refreshed;

    public override void _GetInternalImportOptions(int category)
    {
        if (category != NodeCategory)
            return;
        AddImportOption(Enabled, false);
        AddImportOption(Score, 13L);
    }

    public override Variant _GetInternalOptionVisibility(int category, bool forAnimation, string option)
    {
        if (category != NodeCategory || forAnimation || option != Score)
            return default;
        return GetOptionValue(Enabled).AsBool();
    }

    public override Variant _GetInternalOptionUpdateViewRequired(int category, string option)
    {
        if (category != NodeCategory || option != Enabled)
            return default;
        _refreshed = GetOptionValue(Enabled).AsBool();
        return true;
    }

    public override void _InternalProcess(int category, Node root, Node node, Resource resource)
    {
        if (category != NodeCategory || root?.Name != "ImportRoot" ||
            node == null || node.Name != "Target" || resource != null)
            return;
        if (!GetOptionValue(Enabled).AsBool())
            return;
        var score = GetOptionValue(Score);
        if (score.VariantType == Variant.Type.Int)
            node.SetMeta("author_advanced_score", score);
    }
}
