using Godot;
using Godot.Collections;

public partial class GltfNodeExportReference : GltfDocumentExtension
{
    private Dictionary _lastDraft;

    public override Error _ExportPreflight(GltfState state, Node root) =>
        root.Name.ToString().StartsWith("GltfExport", System.StringComparison.Ordinal) ? Error.Ok : Error.Skip;

    public override Error _ExportNode(GltfState state, GltfNode gltfNode, Dictionary json, Node node)
    {
        if (node == null)
            return Error.Ok;

        var draft = json["extras"].AsGodotDictionary().Duplicate(deep: true);
        draft["kotlin_export_marker"] = json["name"];
        draft["kotlin_export_enabled"] = true;
        _lastDraft = draft;

        return node.Name.ToString() switch
        {
            "GltfExportCancelled" => Error.Skip,
            "GltfExportInvalid" or "GltfExportTooMany" => Error.InvalidData,
            _ => Commit(json, draft)
        };
    }

    public override Error _ExportPost(GltfState state)
    {
        if (_lastDraft != null)
        {
            _lastDraft["late_write"] = true;
            _lastDraft = null;
        }
        return Error.Ok;
    }

    private static Error Commit(Dictionary json, Dictionary draft)
    {
        json["extras"] = draft.Duplicate(deep: true);
        return Error.Ok;
    }

    public void ReleaseManagedReference() => Dispose();
}
