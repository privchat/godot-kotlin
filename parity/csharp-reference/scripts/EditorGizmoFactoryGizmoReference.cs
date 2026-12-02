using Godot;

[Tool]
public partial class EditorGizmoFactoryGizmoReference : EditorNode3DGizmo
{
    private long _redraws;
    private double _scale;

    public override void _Redraw()
    {
        var node = GetNode3D();
        if (node == null) return;
        _scale = node.Scale.X;
        _redraws++;
    }

    public long redraw_count() => _redraws;
    public double observed_scale() => _scale;
}
