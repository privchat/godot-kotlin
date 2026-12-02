using Godot;
using Godot.Collections;
using System;
using System.Collections.Generic;

[Tool]
public partial class SceneFormatImportOptionsReference : EditorSceneFormatImporter
{
    private const string Mode = "r156/layout";
    private const string Label = "r156/label";
    private long _visible;
    private long _hidden;
    private long _calls;

    public override string[] _GetExtensions() => new[] { "r156scene" };

    private readonly record struct Option(string Name, Variant Value, PropertyHint Hint, string HintString, long Usage = 6);

    public override void _GetImportOptions(string path)
    {
        if (path.Length > 0 && !path.EndsWith(".r156scene", StringComparison.Ordinal)) return;
        var layout = new Option(Mode, 0L, PropertyHint.Enum, "Basic,Wide");
        using var marker = new StringName("装配");
        var label = new Option(Label, marker, PropertyHint.None, "");
        Option[] options = path.EndsWith("duplicate.r156scene", StringComparison.Ordinal) ? new[] { layout, label, layout } :
            path.EndsWith("wide_flags.r156scene", StringComparison.Ordinal) ? new[] { layout, label with { Usage = 2_147_483_648L } } :
            new[] { layout, label };
        var names = new HashSet<string>();
        foreach (var option in options)
            if (!names.Add(option.Name) || option.Usage < 0 || option.Usage > int.MaxValue) return;
        foreach (var option in options)
            AddImportOptionAdvanced(option.Value.VariantType, option.Name, option.Value, option.Hint, option.HintString, (int)option.Usage);
    }

    public override Variant _GetOptionVisibility(string path, bool forAnimation, string option)
    {
        if (!path.EndsWith(".r156scene", StringComparison.Ordinal) || forAnimation || option != Label) return default;
        if (path.EndsWith("hidden.r156scene", StringComparison.Ordinal))
        {
            _hidden++;
            return false;
        }
        _visible++;
        return true;
    }

    public override GodotObject _ImportScene(string path, uint flags, Dictionary options)
    {
        _calls++;
        var root = new Node3D();
        bool haveMode = options.TryGetValue(new StringName(Mode), out var mode);
        bool haveLabel = options.TryGetValue(new StringName(Label), out var label);
        root.Name = !haveMode && !haveLabel ? "NoOptions" : haveMode && mode.AsInt64() == 0 ? "BasicScene" :
            haveMode && mode.AsInt64() == 1 ? "WideScene" : "IncompleteScene";
        if (haveLabel && label.VariantType == Variant.Type.StringName)
        {
            using var name = label.AsStringName();
            var child = new Node3D { Name = name };
            root.AddChild(child);
            child.Owner = root;
        }
        return root;
    }

    public long visible_count() => _visible;
    public long hidden_count() => _hidden;
    public long import_calls() => _calls;
}
