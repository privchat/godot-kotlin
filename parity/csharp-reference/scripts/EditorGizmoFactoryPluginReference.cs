using Godot;

[Tool]
public partial class EditorGizmoFactoryPluginReference : EditorNode3DGizmoPlugin
{
    private bool _preparedBeforeAttach = true;
    private bool _wrongRefused;
    private bool _replayed;
    private ulong _canceled;
    private ulong _abandoned;
    private long _calls;
    private bool _inFactory;

    public override string _GetGizmoName() => "Factory witness";
    public override int _GetPriority() => -100;

    public override EditorNode3DGizmo _CreateGizmo(Node3D node)
    {
        _calls++;
        _inFactory = true;
        try { return Create(node.Name.ToString()); }
        finally { _inFactory = false; }
    }

    private EditorNode3DGizmo Create(string name)
    {
        switch (name)
        {
            case "ValidA":
            case "ValidB":
                var gizmo = Prepare();
                _preparedBeforeAttach &= gizmo.GetNode3D() == null;
                return gizmo;
            case "Canceled":
                using (var canceled = Prepare()) _canceled = canceled.GetInstanceId();
                return null;
            case "Abandoned":
                using (var abandoned = Prepare()) _abandoned = abandoned.GetInstanceId();
                return null;
            case "Replay":
                _replayed = _abandoned != 0 && !IsInstanceIdValid(_abandoned);
                return null;
            case "Wrong":
                var script = GD.Load<Script>("res://scripts/EditorGizmoFactoryPluginReference.cs");
                _wrongRefused = script != null && !ClassDB.IsParentClass(script.GetInstanceBaseType(), "EditorNode3DGizmo");
                return null;
            default:
                return null;
        }
    }

    public bool setup_before_attach() => _preparedBeforeAttach;
    public bool preparation_refused() => _wrongRefused && _replayed && _canceled != 0 && _abandoned != 0 &&
        !IsInstanceIdValid(_canceled) && !IsInstanceIdValid(_abandoned);
    private EditorGizmoFactoryGizmoReference Prepare() => _inFactory ? new EditorGizmoFactoryGizmoReference() : null;
    public bool out_of_scope() => Prepare() == null;
    public long factory_calls() => _calls;

    // The native plugin destructor removes attached gizmos from the edited node tree.
    public void dispose_on_main_thread() => Dispose();
}
