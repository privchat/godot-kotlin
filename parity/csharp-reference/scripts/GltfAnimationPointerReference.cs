using System.Globalization;
using Godot;
using Godot.Collections;

public partial class GltfAnimationPointerReference : GltfDocumentExtension
{
    private readonly System.Collections.Generic.List<GltfObjectModelProperty> mappings = new();
    private readonly System.Collections.Generic.HashSet<GltfState> states = new();

    public override GltfObjectModelProperty _ExportObjectModelProperty(
        GltfState state, NodePath path, Node node, int index, GodotObject target, int depth)
    {
        states.Add(state);
        if (node is not Camera3D || target != node || path.GetSubNameCount() != 1 || path.GetSubName(0) != "h_offset"
            || depth != 0 || index < 0)
            return null;
        var mapping = NewMapping();
        mapping.JsonPointers = new Array<string[]>
        {
            new[] { "nodes", index.ToString(CultureInfo.InvariantCulture), "extras", "horizontal_offset" },
        };
        return mapping;
    }

    public override GltfObjectModelProperty _ImportObjectModelProperty(
        GltfState state, string[] split, Array<NodePath> partialPaths)
    {
        states.Add(state);
        if (split.Length != 4 || split[0] != "nodes" || !long.TryParse(split[1], out long index) || index < 0
            || split[2] != "extras" || split[3] != "horizontal_offset" || partialPaths.Count != 1)
            return null;
        using NodePath partial = partialPaths[0];
        if (partial.IsEmpty)
            return null;
        var mapping = NewMapping();
        mapping.AppendPathToProperty(partial, "h_offset");
        return mapping;
    }

    public Array<long> release_pointer_mappings()
    {
        // These short-lived GLTFState instances cache imported mappings.
        foreach (var state in states)
            state.Dispose();
        states.Clear();
        var ids = new Array<long>();
        foreach (var mapping in mappings)
        {
            ids.Add((long)mapping.GetInstanceId());
            mapping.Dispose();
        }
        mappings.Clear();
        return ids;
    }

    public void ReleaseManagedReference() => Dispose();

    private GltfObjectModelProperty NewMapping()
    {
        var mapping = new GltfObjectModelProperty();
        mapping.SetTypes(Variant.Type.Float, GltfObjectModelProperty.GltfObjectModelType.Float);
        mappings.Add(mapping);
        return mapping;
    }
}
