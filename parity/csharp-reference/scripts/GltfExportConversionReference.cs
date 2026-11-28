using Godot;

public partial class GltfExportConversionReference : GltfDocumentExtension
{
    public override void _ConvertSceneNode(GltfState state, GltfNode gltfNode, Node sceneNode)
    {
        if (sceneNode.Name != "ConversionAnchor")
            return;

        Vector3 previous = gltfNode.Position;
        gltfNode.Position = new Vector3(11, previous.Y, previous.Z);
        GD.Print("GLTF_EXPORT_CONVERSION_CALLBACK converted");
    }

    public override Error _ExportPostConvert(GltfState state, Node root)
    {
        if (root.Name != "ExportRoot")
            return Error.Ok;

        foreach (GltfNode anchor in state.GetNodes())
        {
            if (anchor.OriginalName != "ConversionAnchor")
                continue;
            Vector3 previous = anchor.Position;
            if (previous.X != 11)
                return Error.InvalidData;
            anchor.Position = new Vector3(previous.X, 22, previous.Z);
            GD.Print("GLTF_EXPORT_CONVERSION_CALLBACK post");
            break;
        }
        return Error.Ok;
    }

    public override Error _ExportPreserialize(GltfState state)
    {
        foreach (GltfNode anchor in state.GetNodes())
        {
            if (anchor.OriginalName != "ConversionAnchor")
                continue;
            Vector3 previous = anchor.Position;
            if (previous.X != 11 || previous.Y != 22)
                return Error.InvalidData;
            anchor.Position = new Vector3(previous.X, previous.Y, 33);
            GD.Print("GLTF_EXPORT_CONVERSION_CALLBACK serialize");
            break;
        }
        return Error.Ok;
    }

    public void dispose_reference() => Dispose();
}
