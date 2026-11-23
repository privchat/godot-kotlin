using System.Text;
using Godot;
using Godot.Collections;

[Tool]
public partial class ExportPluginOptionsReference : EditorExportPlugin
{
    private const string Enabled = "publication/enabled";
    private const string Title = "publication/title";
    private const string Lock = "publication/lock";

    public override string _GetName() => "Publication Options Plugin";
    public override bool _SupportsPlatform(EditorExportPlatform platform) => platform?.HasMeta("publication_options_fixture") == true;

    public override Array<Dictionary> _GetExportOptions(EditorExportPlatform platform)
    {
        if (!_SupportsPlatform(platform))
            return new();
        return new()
        {
            MakeOption(Enabled, Variant.Type.Bool, false, true),
            MakeOption(Title, Variant.Type.String, "", false),
            MakeOption(Lock, Variant.Type.Bool, false, true),
        };
    }

    private static Dictionary MakeOption(string name, Variant.Type type, Variant value, bool updates) => new()
    {
        ["option"] = new Dictionary { ["name"] = new StringName(name), ["type"] = (long)type },
        ["default_value"] = value,
        ["update_visibility"] = updates,
    };

    public override Dictionary _GetExportOptionsOverrides(EditorExportPlatform platform) =>
        _SupportsPlatform(platform) && GetOption(Lock).AsBool()
            ? new Dictionary { [Enabled] = true, [Title] = "锁定 β" }
            : new Dictionary();

    public override bool _GetExportOptionVisibility(EditorExportPlatform platform, string option) =>
        option != Title || IsEnabled();

    public override string _GetExportOptionWarning(EditorExportPlatform platform, string option) =>
        option == Title && IsEnabled() && string.IsNullOrEmpty(ReadTitle()) ? "Set a publication title." : "";

    public override string[] _GetExportFeatures(EditorExportPlatform platform, bool debug) =>
        _SupportsPlatform(platform) ? new[] { "publication_" + Mode(debug) } : System.Array.Empty<string>();

    public override void _ExportBegin(string[] features, bool debug, string path, uint flags)
    {
        var title = ReadTitle();
        if (IsEnabled() && !string.IsNullOrEmpty(title))
            AddFile("res://publication/options.txt", Encoding.UTF8.GetBytes(Mode(debug) + ":" + title), false);
    }

    public void dispose_reference() => Dispose();

    private static string Mode(bool debug) => debug ? "debug" : "release";

    private bool IsEnabled()
    {
        var value = GetOption(Enabled);
        return value.VariantType == Variant.Type.Bool && value.AsBool();
    }

    private string ReadTitle()
    {
        var value = GetOption(Title);
        return value.VariantType == Variant.Type.String ? value.AsString() : "";
    }
}
