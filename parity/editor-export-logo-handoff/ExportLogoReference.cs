using Godot;
using System.Collections.Generic;

[Tool]
public partial class ExportLogoReference : EditorExportPlatformExtension
{
    private int _phase;
    private bool _cleaned;
    private readonly List<GradientTexture2D> _pending = new();

    public void configure(int phase) => _phase = phase;
    public bool cleanup_called() => _cleaned;
    public override string _GetName() => "Parity Export Logo";
    public override string _GetOsName() => "ParityExportLogo";

    public override Texture2D _GetLogo()
    {
        if (_phase == 2)
            return null;
        var icon = new GradientTexture2D { Width = 31 + _phase, Height = 11 + _phase };
        _pending.Add(icon);
        CallDeferred(nameof(ReleaseAuthorIcons));
        return icon;
    }

    private void ReleaseAuthorIcons()
    {
        foreach (var icon in _pending)
            icon.Dispose();
        _pending.Clear();
    }

    public override void _Cleanup()
    {
        ReleaseAuthorIcons();
        _cleaned = true;
    }
}
