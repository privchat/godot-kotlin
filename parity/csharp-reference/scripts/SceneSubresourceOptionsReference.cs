using Godot;

[Tool]
public partial class SceneSubresourceOptionsReference : EditorScenePostImportPlugin
{
    private const int NodeCategory = 0;
    private const int MeshNodeCategory = 1;
    private const int MaterialCategory = 3;
    private const int AnimationCategory = 4;
    private const int AnimationNodeCategory = 5;
    private const string Score = "author/score";
    private const string Hidden = "author/hidden";
    private const string Roughness = "author/roughness";
    private const string Speed = "author/player_speed";
    private const string ClipStep = "author/clip_step";

    public override void _GetInternalImportOptions(int category)
    {
        switch (category)
        {
            case NodeCategory:
                AddImportOption(Score, 13L);
                break;
            case MeshNodeCategory:
                AddImportOption(Hidden, false);
                break;
            case MaterialCategory:
                AddImportOptionAdvanced(Variant.Type.Float, Roughness, 0.25, PropertyHint.Range, "0,1,0.01");
                break;
            case AnimationNodeCategory:
                AddImportOption(Speed, 1.25);
                break;
            case AnimationCategory:
                AddImportOptionAdvanced(Variant.Type.Float, ClipStep, 0.2, PropertyHint.Range, "0.01,1,0.01");
                break;
        }
    }

    public override void _InternalProcess(int category, Node root, Node node, Resource resource)
    {
        if (root?.Name != "ImportRoot")
            return;
        if (category == NodeCategory && node != null && resource == null &&
            (node.Name == "Target" || node.Name == "Sibling"))
        {
            var score = GetOptionValue(Score);
            if (score.VariantType == Variant.Type.Int && score.AsInt64() >= 0)
                node.SetMeta("author_score", score);
        }
        else if (category == MeshNodeCategory && node is Node3D mesh && mesh.Name == "MeshNode")
        {
            var hidden = GetOptionValue(Hidden);
            if (hidden.VariantType == Variant.Type.Bool)
                mesh.Visible = !hidden.AsBool();
        }
        else if (category == MaterialCategory && resource is StandardMaterial3D material)
        {
            var amount = GetOptionValue(Roughness);
            if (amount.VariantType == Variant.Type.Float && amount.AsDouble() is >= 0.0 and <= 1.0)
                material.Roughness = (float)amount.AsDouble();
        }
        else if (category == AnimationNodeCategory && node is AnimationPlayer player)
        {
            var speed = GetOptionValue(Speed);
            if (speed.VariantType == Variant.Type.Float && speed.AsDouble() is >= 0.1 and <= 4.0)
                player.SpeedScale = (float)speed.AsDouble();
        }
        else if (category == AnimationCategory && resource is Animation clip)
        {
            var step = GetOptionValue(ClipStep);
            if (step.VariantType == Variant.Type.Float && step.AsDouble() is >= 0.01 and <= 1.0)
                clip.Step = (float)step.AsDouble();
        }
    }

    public void dispose_reference() => Dispose();
}
