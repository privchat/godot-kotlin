using Godot;
using Godot.Collections;

[Tool]
public partial class PriorityImporterFallback : EditorImportPlugin
{
    private string _label;
    protected long Mode { get; private set; }

    public void configure_priority(string importerLabel, long priorityMode)
    {
        _label = importerLabel;
        Mode = priorityMode;
    }

    public override string _GetImporterName() => $"priority.{_label}";
    public override string _GetVisibleName() => $"Priority {_label}";
    public override string[] _GetRecognizedExtensions() => new[] { "prioritydemo" };
    public override string _GetSaveExtension() => "res";
    public override string _GetResourceType() => "Resource";
    public override int _GetPresetCount() => 0;
    public override string _GetPresetName(int index) => "";
    public override Array<Dictionary> _GetImportOptions(string path, int preset) => new();
    public override bool _CanImportThreaded() => false;

    public override Error _Import(string sourceFile, string savePath, Dictionary options,
        Array<string> platformVariants, Array<string> generatedFiles)
    {
        using var resource = new Resource { ResourceName = $"{_label}:{FileAccess.GetFileAsString(sourceFile)}" };
        return ResourceSaver.Save(resource, $"{savePath}.res");
    }
}
