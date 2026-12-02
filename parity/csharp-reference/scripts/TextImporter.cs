using Godot;
using Godot.Collections;

[Tool]
public partial class TextImporter : EditorImportPlugin
{
    private string _extension = "kimp";
    private int _order;
    private int _version = 1;

    public void kotlin_set_import_metadata(string extension, int order, int version)
    {
        _extension = extension;
        _order = order;
        _version = version;
    }

    public override string _GetImporterName() => $"csharp.{_extension}";
    public override string _GetVisibleName() => "C# text";
    public override string[] _GetRecognizedExtensions() => new[] { _extension };
    public override string _GetSaveExtension() => "res";
    public override string _GetResourceType() => "Resource";
    private int _presetCount = 2;

    public void kotlin_set_preset_count(int count) => _presetCount = count;

    public override int _GetPresetCount() => _presetCount;
    public override string _GetPresetName(int index) => index == 1 ? "Shout" : "Plain";
    public override float _GetPriority() => 1.0f;
    public override int _GetImportOrder() => _order;
    public override int _GetFormatVersion() => _version;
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
        if (sourceFile == "res://editor_import_platform_output.kimp")
        {
            var windows = SaveResource("WINDOWS_ONLY", savePath + ".windows.res");
            if (windows != Error.Ok)
                return windows;
            var macos = SaveResource("MACOS_ONLY", savePath + ".macos.res");
            if (macos != Error.Ok)
                return macos;
            platformVariants.Add("windows");
            platformVariants.Add("macos");
            return Error.Ok;
        }

        string text = FileAccess.GetFileAsString(sourceFile).Trim();
        if (options["upper"].AsBool())
            text = text.ToUpperInvariant();
        text += options["suffix"].AsString();
        var saved = SaveResource(text, savePath + ".res");
        if (_extension != "kimp")
            GD.Print($"IMPORT_WIDTHS_VISIT {_extension}");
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

    private static Error SaveResource(string text, string path)
    {
        using var resource = new Resource { ResourceName = text };
        return ResourceSaver.Save(resource, path);
    }
}
