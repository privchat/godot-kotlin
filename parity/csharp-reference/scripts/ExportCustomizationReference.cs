using Godot;
using System;
using System.IO;

[Tool]
public partial class ExportCustomizationReference : EditorExportPlugin
{
    private Resource _lastMade;
    private long _madeCount;
    private string _mode = "one";

    private static void Note(string value)
    {
        string path = OS.GetEnvironment("GODOT_KOTLIN_PIPELINE_LOG");
        if (path.Length > 0)
            File.AppendAllText(path, "customize:" + value + "\n");
    }

    public override string _GetName()
    {
        Note("name");
        return "KotlinExportCustomization";
    }

    public override bool _BeginCustomizeResources(EditorExportPlatform platform, string[] features)
    {
        _mode = OS.GetEnvironment("GODOT_KOTLIN_CUSTOMIZATION_MODE");
        if (string.IsNullOrWhiteSpace(_mode))
            _mode = "one";
        if ((_mode != "one" && _mode != "two") || _lastMade != null)
            throw new InvalidOperationException("Unexpected customization mode or retained resource.");
        _madeCount = 0;
        Note($"resources:begin:{_mode}");
        return true;
    }

    public override bool _BeginCustomizeScenes(EditorExportPlatform platform, string[] features)
    {
        Note($"scenes:begin:{_mode}");
        return true;
    }

    public override ulong _GetCustomizationConfigurationHash() =>
        _mode == "two" ? ulong.MaxValue : 0x80000000_FFFFFFFFUL;

    public override Resource _CustomizeResource(Resource resource, string path)
    {
        if (resource == null || resource.GetClass() != "Resource" || resource.ResourceName != "AuthorResource")
            return null;
        _lastMade?.Dispose();
        _lastMade = null;
        var copy = resource.Duplicate(true);
        if (copy == null)
            throw new InvalidOperationException("Resource duplication failed.");
        copy.ResourceName = $"ExportResource-{_mode}";
        _lastMade = copy;
        _madeCount++;
        Note($"resource:{_mode}:{path}");
        return copy;
    }

    public override Node _CustomizeScene(Node root, string path)
    {
        if (root == null || path != "res://customization/payload.tscn")
            return null;
        root.SetMeta("customized", $"ExportScene-{_mode}");
        Note($"scene:{_mode}:{path}");
        return root;
    }

    public override void _EndCustomizeResources()
    {
        _lastMade?.Dispose();
        _lastMade = null;
        Note($"resources:end:{_mode}:made={_madeCount}");
    }

    public override void _EndCustomizeScenes() => Note($"scenes:end:{_mode}");
}
