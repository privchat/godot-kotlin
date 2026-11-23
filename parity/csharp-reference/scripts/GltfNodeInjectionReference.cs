using Godot;

public partial class GltfNodeInjectionReference : GltfDocumentExtension
{
    public override Error _ImportPreGenerate(GltfState state)
    {
        var nodes = state.GetNodes();
        if (nodes.Count != 1 || nodes[0].OriginalName != "InjectAnchor")
            return Error.Ok;

        using var injected = new GltfNode
        {
            ResourceName = "InjectedChild",
            OriginalName = "InjectedChild",
            Position = new Vector3(5, 6, 7),
        };
        injected.SetMeta("author_injected", true);
        return state.AppendGltfNode(injected, null, 0) == 1 ? Error.Ok : Error.InvalidData;
    }

    public void dispose_reference() => Dispose();
}
