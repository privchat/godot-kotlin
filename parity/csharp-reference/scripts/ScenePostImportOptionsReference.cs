using Godot;
using System;

[Tool]
public partial class ScenePostImportOptionsReference : EditorScenePostImportPlugin
{
    private const string Mode = "rpost/layout";
    private const string Active = "rpost/enabled";

    public override void _GetImportOptions(string path)
    {
        if (!path.EndsWith("post-valid.gltf", StringComparison.Ordinal)) return;
        AddImportOptionAdvanced(Variant.Type.Int, Mode, 0L, PropertyHint.Enum, "Basic,Wide");
        AddImportOptionAdvanced(Variant.Type.Bool, Active, true);
    }

    public override void _PostProcess(Node scene)
    {
        if (scene.Name != "PostValid") return;
        scene.SetMeta("schema_layout", GetOptionValue(Mode));
        scene.SetMeta("schema_enabled", GetOptionValue(Active));
    }
}
