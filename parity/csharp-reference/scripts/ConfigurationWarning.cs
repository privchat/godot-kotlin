using Godot;

[Tool]
public partial class ConfigurationWarning : Node2D
{
    [Export] public string label { get; set; } = "from-scene";

    private long _warningAsks;

    public long kotlin_warning_asks() => _warningAsks;

    public override string[] _GetConfigurationWarnings()
    {
        _warningAsks++;
        return label == "edited" ? new[] { "C# warning: label is edited" } : System.Array.Empty<string>();
    }
}
