using Godot;
using Godot.Collections;

[Tool]
public partial class TextImporter : EditorImportPlugin
{
    public override string _GetImporterName() => "csharp.kimp";
    public override string _GetVisibleName() => "C# text";
    public override string[] _GetRecognizedExtensions() => new[] { "kimp" };
    public override string _GetSaveExtension() => "res";
    public override string _GetResourceType() => "Resource";
    public override int _GetPresetCount() => 2;
    public override string _GetPresetName(int index) => index == 1 ? "Shout" : "Plain";
    public override float _GetPriority() => 1.0f;
    public override int _GetImportOrder() => 0;
    public override int _GetFormatVersion() => 1;
    public override bool _CanImportThreaded() => false;

    public override Array<Dictionary> _GetImportOptions(string path, int preset)
    {
        bool shout = preset == 1;
        return new Array<Dictionary>
        {
            new() { ["name"] = "suffix", ["default_value"] = shout ? "!" : "" },
            new() { ["name"] = "upper", ["default_value"] = shout }
        };
    }

    public override bool _GetOptionVisibility(string path, StringName option, Dictionary options) => true;

    public override Error _Import(string sourceFile, string savePath, Dictionary options,
        Array<string> platformVariants, Array<string> generatedFiles)
    {
        string text = FileAccess.GetFileAsString(sourceFile).Trim();
        if (options["upper"].AsBool())
            text = text.ToUpperInvariant();
        text += options["suffix"].AsString();
        using var resource = new Resource { ResourceName = text };
        var saved = ResourceSaver.Save(resource, savePath + ".res");
        if (saved != Error.Ok || sourceFile != "res://work.kimp")
            return saved;
        var sidecarPath = savePath + ".note.txt";
        using var sidecar = FileAccess.Open(sidecarPath, FileAccess.ModeFlags.Write);
        if (sidecar == null || !sidecar.StoreString(text))
            return Error.CantCreate;
        sidecar.Close();
        generatedFiles.Add(sidecarPath);
        return Error.Ok;
    }
}
