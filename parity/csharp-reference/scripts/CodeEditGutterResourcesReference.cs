using Godot;

public partial class CodeEditGutterResourcesReference : Node
{
    public void clear_icon(CodeEdit editor, int line, int gutter) => editor.SetLineGutterIcon(line, gutter, null);

    public bool metadata_cycle(CodeEdit editor, int line, int gutter, long diagnosticId)
    {
        using var value = editor.GetLineGutterMetadata(line, gutter);
        using var metadata = value.AsGodotDictionary();
        using var detail = metadata["detail"];
        using var repeat = metadata["repeat"];
        using var range = metadata["range"];
        editor.SetLineGutterMetadata(line, gutter, default);
        using var empty = editor.GetLineGutterMetadata(line, gutter);
        var diagnostic = detail.AsGodotObject();
        return diagnostic != null && diagnostic.GetInstanceId() == (ulong)diagnosticId
            && diagnostic == repeat.AsGodotObject() && range.VariantType == Variant.Type.PackedInt32Array
            && System.MemoryExtensions.SequenceEqual<int>(range.AsInt32Array(), new[] { 2, 8 })
            && empty.VariantType == Variant.Type.Nil;
    }

    public void settle_managed_references()
    {
        System.GC.Collect();
        System.GC.WaitForPendingFinalizers();
    }
}
