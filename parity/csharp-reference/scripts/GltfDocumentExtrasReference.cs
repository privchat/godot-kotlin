using Godot;
using Godot.Collections;

public partial class GltfDocumentExtrasReference : GltfDocumentExtension
{
    public void ReleaseManagedReference() => Dispose();

    public override Error _ExportPost(GltfState state)
    {
        var rawMode = state.GetAdditionalData("fixture_mode");
        if (rawMode.VariantType != Variant.Type.Int)
            return Error.Ok;

        var mode = rawMode.AsInt64();
        var json = state.Json;
        var staged = new Dictionary();
        if (json.TryGetValue("extras", out var existing))
        {
            if (existing.VariantType != Variant.Type.Dictionary)
            {
                state.SetAdditionalData("fixture_status", (long)Error.InvalidData);
                return Error.Ok;
            }
            staged = existing.AsGodotDictionary().Duplicate(deep: true);
        }
        if (staged.TryGetValue("keep", out var keep) && keep.VariantType == Variant.Type.String)
            state.SetAdditionalData("fixture_previous", keep);
        staged["label"] = "地形🎮";
        staged["replace"] = 2.5;
        staged["enabled"] = true;
        staged["metadata"] = new Dictionary { ["channels"] = new Array { "base", default(Variant), true } };
        if (mode == 2)
            staged["invalid"] = double.NaN;
        if (mode == 3)
            for (var i = 0; i < 4097; i++)
                staged["entry" + i] = i;
        var status = mode == 1 ? Error.Skip : Error.Ok;
        if (staged.Count > 4096)
            status = Error.InvalidData;
        foreach (var value in staged.Values)
            if (value.VariantType == Variant.Type.Float && !double.IsFinite(value.AsDouble()))
                status = Error.InvalidData;
        if (status == Error.Ok)
        {
            json["extras"] = staged.Duplicate(deep: true);
            state.Json = json;
        }
        staged["late"] = true;
        state.SetAdditionalData("fixture_status", (long)status);
        return Error.Ok;
    }
}
