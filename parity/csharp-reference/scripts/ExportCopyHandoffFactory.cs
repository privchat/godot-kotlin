using Godot;

[Tool]
public partial class ExportCopyHandoffFactory : Node
{
    public EditorExportPlugin CreateExporter() => new ExportCopyHandoffReference();
}
