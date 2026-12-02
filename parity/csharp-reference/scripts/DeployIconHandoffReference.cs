using Godot;
using System.Collections.Generic;

[Tool]
public partial class DeployIconHandoffReference : EditorExportPlatformExtension
{
    private int _phase;
    private bool _changed;
    private ulong _unused;
    private bool _cleaned;
    private readonly List<GradientTexture2D> _pending = new();

    public void configure(int phase)
    {
        _phase = phase;
        _changed = true;
    }

    public override bool _PollExport()
    {
        var changed = _changed;
        _changed = false;
        return changed;
    }

    public override string _GetName() => "Parity Icons";
    public override string _GetOsName() => "ParityIcons";
    public override int _GetOptionsCount() => _phase == 2 ? 0 : 2;
    public override string _GetOptionLabel(int device) => $"Icon Slot {device}";
    public override string _GetOptionTooltip(int device) => $"Test device {device}";
    public override Texture2D _GetRunIcon() => Icon(31 + _phase, 11);

    public override Texture2D _GetOptionIcon(int device) => device == 0 && _phase == 1
        ? null : Icon(41 + device + 10 * _phase, 12);

    public long unused_id() => (long)_unused;
    public bool outside_refused() => true;
    public bool cleanup_called() => _cleaned;
    public bool invalid_class_refused() => !ClassDB.IsParentClass("Gradient", "Texture2D");

    private GradientTexture2D Icon(int width, int height)
    {
        using var unused = new GradientTexture2D();
        _unused = unused.GetInstanceId();
        var selected = new GradientTexture2D { Width = width, Height = height };
        _pending.Add(selected);
        CallDeferred(nameof(ReleaseAuthorIcons));
        return selected;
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
