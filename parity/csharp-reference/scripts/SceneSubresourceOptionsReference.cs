using Godot;

[Tool]
public partial class SceneSubresourceOptionsReference : EditorScenePostImportPlugin
{
    private const int NodeCategory = 0;
    private const int MeshNodeCategory = 1;
    private const int MaterialCategory = 3;
    private const string Score = "author/score";
    private const string Hidden = "author/hidden";
    private const string Roughness = "author/roughness";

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
    }

    public void dispose_reference() => Dispose();
}
