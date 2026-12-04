using Godot;
using System.Collections.Generic;

[Tool]
public partial class AdvancedSceneOptionsReference : EditorScenePostImportPlugin
{
    private const int NodeCategory = 0;
    private const string Enabled = "author/advanced_enabled";
    private const string Score = "author/advanced_score";
    private bool _refreshed;
    private int _schemaMode;

    public bool kotlin_refresh_seen() => _refreshed;
    public void set_schema_mode(int mode) => _schemaMode = mode;

    private readonly record struct Option(string Name, Variant Default, PropertyHint Hint, string HintString, long Usage = 6);

    public override void _GetInternalImportOptions(int category)
    {
        if (category != NodeCategory)
            return;
        var enabled = new Option(Enabled, false, PropertyHint.None, "");
        var score = new Option(Score, 13L, PropertyHint.Range, "0,100,1");
        Option[] rows = _schemaMode switch {
            1 => new[] { enabled, score, enabled },
            2 => new[] { enabled, score with { Usage = 2_147_483_648L } },
            _ => new[] { enabled, score },
        };
        var names = new HashSet<string>();
        foreach (var row in rows)
            if (!names.Add(row.Name) || row.Usage is < 0 or > int.MaxValue)
                return;
        foreach (var row in rows)
            AddImportOptionAdvanced(row.Default.VariantType, row.Name, row.Default, row.Hint, row.HintString, (int)row.Usage);
    }

    public override Variant _GetInternalOptionVisibility(int category, bool forAnimation, string option)
    {
        if (_schemaMode != 0 || category != NodeCategory || forAnimation || option != Score)
            return default;
        return GetOptionValue(Enabled).AsBool();
    }

    public override Variant _GetInternalOptionUpdateViewRequired(int category, string option)
    {
        if (_schemaMode != 0 || category != NodeCategory || option != Enabled)
            return default;
        _refreshed = GetOptionValue(Enabled).AsBool();
        return true;
    }

    public override void _InternalProcess(int category, Node root, Node node, Resource resource)
    {
        if (_schemaMode != 0 || category != NodeCategory || root?.Name != "ImportRoot" ||
            node == null || node.Name != "Target" || resource != null)
            return;
        if (!GetOptionValue(Enabled).AsBool())
            return;
        var score = GetOptionValue(Score);
        if (score.VariantType == Variant.Type.Int)
            node.SetMeta("author_advanced_score", score);
    }
}
