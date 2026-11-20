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

        var draft = json.TryGetValue("extras", out var previous)
            ? previous.AsGodotDictionary().Duplicate(deep: true)
            : new Dictionary();
        draft["kotlin_export_marker"] = json["name"];
        draft["kotlin_export_enabled"] = true;
        _lastDraft = draft;

        var name = node.Name.ToString();
        if (name == "GltfExportCancelled")
            return Error.Skip;
        if (name == "GltfExportInvalid")
            draft["bad_number"] = double.NaN;
        if (name == "GltfExportTooMany")
        {
            for (var i = 0; i < 4097; i++)
                draft["field_" + i] = false;
        }

        if (draft.Count > 4096)
            return Error.InvalidData;
        foreach (var value in draft.Values)
        {
            if (value.VariantType == Variant.Type.Float && !double.IsFinite(value.AsDouble()))
                return Error.InvalidData;
        }
        json["extras"] = draft.Duplicate(deep: true);
        return Error.Ok;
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

    public void ReleaseManagedReference() => Dispose();
}
