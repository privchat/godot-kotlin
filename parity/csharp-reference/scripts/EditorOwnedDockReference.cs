using Godot;

[Tool]
public partial class EditorOwnedDockReference : EditorPlugin
{
    private const string DockTitle = "ParityOwnedDock";
    private EditorDock _dock;

    public override void _EnterTree()
    {
        var dock = new EditorDock
        {
            Title = DockTitle,
            DefaultSlot = EditorDock.DockSlot.MainScreen,
            AvailableLayouts = EditorDock.DockLayout.MainScreen,
        };
        var label = new Label { Name = "ParityOwnedDockLabel", Text = "Owned by plugin" };
        dock.AddChild(label);
        AddDock(dock);
        _dock = dock;
        Engine.Singleton.SetMeta("parity_owned_dock", dock.GetInstanceId());
        Engine.Singleton.SetMeta("parity_owned_label", label.GetInstanceId());
    }

    public override void _ExitTree()
    {
        if (_dock == null)
            return;
        RemoveDock(_dock);
        Engine.Singleton.SetMeta("parity_owned_detached", EditorInterface.Singleton.GetDockByName(DockTitle) == null);
        _dock.Free();
        _dock = null;
    }
}
