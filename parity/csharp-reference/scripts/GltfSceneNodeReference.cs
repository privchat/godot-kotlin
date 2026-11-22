using Godot;

public partial class GltfSceneNodeReference : GltfDocumentExtension
{
    public override Node3D _GenerateSceneNode(GltfState state, GltfNode gltfNode, Node sceneParent)
    {
        if (gltfNode.OriginalName != "AuthoredMarker")
            return null;

        var marker = new Marker3D();
        marker.SetMeta("authored_context", sceneParent == null ? "root" : "child");
        return marker;
    }

    public override Error _ImportPost(GltfState state, Node root)
    {
        if (root == null)
            return Error.InvalidParameter;

        root.SetMeta("imported_children", root.GetChildCount());
        return Error.Ok;
    }

    public void dispose_reference() => Dispose();
}
