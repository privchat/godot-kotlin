using System;
using System.Text;
using Godot;
using Godot.Collections;

[Tool]
public partial class ExportPluginOptionsReference : EditorExportPlugin
{
    private const string Enabled = "publication/enabled";
    private const string Title = "publication/title";
    private const string Lock = "publication/lock";
    private const string Build = "publication/build_sequence";
    private const string Quality = "publication/quality";
    private const string Resolution = "publication/resolution";
    private const string Format = "publication/format";

    private const string Accent = "publication/accent";
    private const string Crop = "publication/crop";
    private const string Pose = "publication/pose";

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
            MakeOption(Build, Variant.Type.Int, 9007199254740993L, false),
            MakeOption(Quality, Variant.Type.Float, 0.25, false, PropertyHint.Range, "0.0,1.0,0.25"),
            MakeOption(Resolution, Variant.Type.Vector2I, new Vector2I(1280, 720), false),
            MakeOption(Format, Variant.Type.Int, 1L, false, PropertyHint.Enum, "Fast,Balanced,Compact"),
            MakeOption(Accent, Variant.Type.Color, new Color(1.5f, 0.25f, 0.5f), false),
            MakeOption(Crop, Variant.Type.Rect2I, new Rect2I(-2, 3, 4, 5), false),
            MakeOption(Pose, Variant.Type.Transform3D,
                new Transform3D(new Vector3(1, 0.25f, 0), new Vector3(0, 2, 0), new Vector3(0, 0, 3), new Vector3(2, -4, 6.25f)), false),
        };
    }

    private static Dictionary MakeOption(string name, Variant.Type type, Variant value, bool updates,
        PropertyHint hint = PropertyHint.None, string hintString = "") => new()
    {
        ["option"] = new Dictionary { ["name"] = new StringName(name), ["type"] = (long)type,
            ["hint"] = (long)hint, ["hint_string"] = hintString },
        ["default_value"] = value,
        ["update_visibility"] = updates,
    };

    public override Dictionary _GetExportOptionsOverrides(EditorExportPlatform platform) =>
        _SupportsPlatform(platform) && GetOption(Lock).AsBool()
            ? new Dictionary { [Enabled] = true, [Title] = "锁定 β", [Build] = 9223372036854775806L,
                [Quality] = 0.5, [Resolution] = new Vector2I(640, 360), [Format] = 0L,
                [Accent] = new Color(0.75f, 0.75f, 0.25f), [Crop] = new Rect2I(0, 1, 8, 2),
                [Pose] = new Transform3D(new Vector3(1, 0.5f, 0), new Vector3(0, 1, 0), new Vector3(0, 0, 1), new Vector3(1, 2, 8.5f)) }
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
        if (!IsEnabled() || string.IsNullOrEmpty(title))
            return;
        var build = GetOption(Build);
        var quality = GetOption(Quality);
        var resolution = GetOption(Resolution);
        var format = GetOption(Format);
        if (build.VariantType != Variant.Type.Int || quality.VariantType != Variant.Type.Float ||
            resolution.VariantType != Variant.Type.Vector2I || format.VariantType != Variant.Type.Int)
            return;
        var size = resolution.AsVector2I();
        if (build.AsInt64() < 0 || quality.AsDouble() is not (>= 0 and <= 1) ||
            size.X <= 0 || size.Y <= 0 || format.AsInt64() is not (>= 0 and <= 2))
            return;
        var value = FormattableString.Invariant(
            $"{Mode(debug)}:{title}|{build.AsInt64()}|{(int)(quality.AsDouble() * 100)}|{size.X}x{size.Y}|{format.AsInt64()}");
        var accent = GetOption(Accent);
        var cropValue = GetOption(Crop);
        var poseValue = GetOption(Pose);
        if (accent.VariantType != Variant.Type.Color || cropValue.VariantType != Variant.Type.Rect2I ||
            poseValue.VariantType != Variant.Type.Transform3D)
            return;
        var crop = cropValue.AsRect2I();
        var pose = poseValue.AsTransform3D();
        var details = FormattableString.Invariant(
            $"|{(int)(accent.AsColor().R * 100)}|{crop.Position.X},{crop.Position.Y}/{crop.Size.X}x{crop.Size.Y}|{(int)(pose.Basis.X.Y * 100)},{(int)(pose.Origin.Z * 100)}");
        AddFile("res://publication/options.txt", Encoding.UTF8.GetBytes(value + details), false);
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
