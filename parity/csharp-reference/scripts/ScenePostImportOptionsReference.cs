using Godot;
using System;

[Tool]
public partial class ScenePostImportOptionsReference : EditorScenePostImportPlugin
{
    private const string Mode = "rpost/layout";
    private const string Active = "rpost/enabled";

    private static System.Collections.Generic.Dictionary<string, Variant> MathDefaults() => new()
    {
        ["offset"] = new Vector2(0.25f, -0.5f),
        ["extent"] = new Vector2I(2, 3),
        ["direction"] = new Vector3(-1, 0.5f, 0.25f),
        ["anchor"] = new Vector3I(int.MinValue, 0, int.MaxValue),
        ["region"] = new Rect2I(1, 2, 3, 4),
        ["tint"] = Colors.Red,
    };

    public override void _GetImportOptions(string path)
    {
        if (!path.EndsWith("post-valid.gltf", StringComparison.Ordinal)) return;
        AddImportOptionAdvanced(Variant.Type.Int, Mode, 0L, PropertyHint.Enum, "Basic,Wide");
        AddImportOptionAdvanced(Variant.Type.Bool, Active, true);
        foreach (var (key, value) in MathDefaults())
            AddImportOptionAdvanced(value.VariantType, "rpost/" + key, value);
    }

    public override void _PostProcess(Node scene)
    {
        if (scene.Name != "PostValid") return;
        scene.SetMeta("schema_layout", GetOptionValue(Mode));
        scene.SetMeta("schema_enabled", GetOptionValue(Active));
        foreach (var key in MathDefaults().Keys)
            scene.SetMeta("schema_" + key, GetOptionValue("rpost/" + key));
    }
}
