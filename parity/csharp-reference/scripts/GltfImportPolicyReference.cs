using Godot;

public partial class GltfImportPolicyReference : GltfDocumentExtension
{
    public override Error _ImportPostParse(GltfState state)
    {
        var nodes = state.GetNodes();
        foreach (GltfNode node in nodes)
        {
            if (node.OriginalName == "ForbiddenAsset")
            {
                GD.Print("GLTF_IMPORT_POLICY_CALLBACK reject");
                return Error.InvalidData;
            }
        }
        foreach (GltfNode node in nodes)
        {
            if (node.OriginalName == "SourceAsset")
                node.ResourceName = "ApprovedAsset";
        }
        GD.Print("GLTF_IMPORT_POLICY_CALLBACK allow");
        return Error.Ok;
    }

    public void dispose_reference() => Dispose();
}
