using Godot;
using Godot.Collections;

[Tool]
public partial class GltfExportSettingsReference : GltfDocumentExtension
{
    private long strength = 7;

    public override Variant _Get(StringName property) => property == "parity_strength" ? Variant.From(strength) : default;

    public override bool _Set(StringName property, Variant value)
    {
        if (property != "parity_strength" || value.VariantType != Variant.Type.Int || value.AsInt64() is < 0 or > 10)
            return false;
        strength = value.AsInt64();
        return true;
    }

    public override Array<Dictionary> _ExportGetPropertyList(Node rootNode) =>
        rootNode?.Name == "ExportPropertyWitness"
            ? new() { new() { ["name"] = "parity_strength", ["type"] = (int)Variant.Type.Int,
                ["hint"] = (int)PropertyHint.Range, ["hint_string"] = "0,10,1",
                ["usage"] = (int)PropertyUsageFlags.Editor } }
            : new();
}
